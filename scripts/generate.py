"""Generate 2D plans and isometric 3D views for 5 living/dining room layout proposals.

Room dimensions taken from the user's floor plan:
- Main rectangle: 8.70 m wide x 4.99 m tall
- Niche on the left wall: 1.50 m deep x 2.68 m tall, starting 0.74 m from the top
- Entrance alcove protrudes bottom-left (~1.32 m x 0.94 m extension)
- Sliding glass doors on the bottom-right (3 panels ~0.97 m each)
- Entry door 1.50 m wide on the alcove

Origin (0,0) is at the top-left corner of the main rectangle.
+x to the right, +y down (SVG convention).
"""

from __future__ import annotations

import math
import os
from dataclasses import dataclass, field
from typing import Iterable

# ---------- Geometry constants ----------

OUT_DIR = os.path.join(os.path.dirname(__file__), "..", "layouts")
os.makedirs(OUT_DIR, exist_ok=True)

ROOM_W = 8.70
ROOM_H = 4.99
NICHE_DEPTH = 1.50
NICHE_TOP = 0.74
NICHE_BOTTOM = 0.74 + 2.68  # = 3.42
ALCOVE_W = 1.32
ALCOVE_EXTRA_H = 0.94  # how far the alcove extends below the main room
LEFT_WALL_BOTTOM = ROOM_H - ALCOVE_EXTRA_H  # 4.05

# Room outline (interior perimeter, traversed clockwise)
ROOM_OUTLINE = [
    (0.0, 0.0),
    (ROOM_W, 0.0),
    (ROOM_W, ROOM_H),
    (-ALCOVE_W, ROOM_H),
    (-ALCOVE_W, LEFT_WALL_BOTTOM),
    (0.0, LEFT_WALL_BOTTOM),
    (0.0, NICHE_BOTTOM),
    (NICHE_DEPTH, NICHE_BOTTOM),
    (NICHE_DEPTH, NICHE_TOP),
    (0.0, NICHE_TOP),
]

# ---------- SVG canvas ----------

SCALE_2D = 55       # px per meter for the plan view
SCALE_ISO = 42      # px per meter for the isometric view
MARGIN = 60
COS30 = math.cos(math.radians(30))
SIN30 = math.sin(math.radians(30))

PLAN_OFFSET_X = MARGIN + ALCOVE_W * SCALE_2D   # leaves room for the alcove on the left
PLAN_OFFSET_Y = MARGIN
PLAN_W = ROOM_W * SCALE_2D + ALCOVE_W * SCALE_2D + 2 * MARGIN
PLAN_H = ROOM_H * SCALE_2D + 2 * MARGIN

# Isometric canvas: room footprint projected
ISO_OFFSET_X = MARGIN + (ALCOVE_W + ROOM_H) * SCALE_ISO * COS30
ISO_OFFSET_Y = MARGIN + 60   # leaves room for vertical height above
ISO_W = (ROOM_W + ROOM_H + ALCOVE_W) * SCALE_ISO * COS30 + 2 * MARGIN
ISO_H = (ROOM_W + ROOM_H + ALCOVE_W) * SCALE_ISO * SIN30 + 2 * MARGIN + 80

WALL_HEIGHT = 1.4  # meters, used for isometric (shorter than reality so we can see inside)

# ---------- Coordinate helpers ----------

def plan_xy(x: float, y: float) -> tuple[float, float]:
    return (PLAN_OFFSET_X + x * SCALE_2D, PLAN_OFFSET_Y + y * SCALE_2D)

def iso_xy(x: float, y: float, z: float = 0.0) -> tuple[float, float]:
    """Isometric projection. +z goes UP on screen."""
    ix = (x - y) * SCALE_ISO * COS30
    iy = (x + y) * SCALE_ISO * SIN30 - z * SCALE_ISO
    return (ISO_OFFSET_X + ix, ISO_OFFSET_Y + iy)

# ---------- Furniture model ----------

@dataclass
class Box:
    x: float          # meters, top-left in plan
    y: float
    w: float          # width (along +x)
    d: float          # depth (along +y)
    h: float = 0.45   # height (for iso)
    label: str = ""
    fill: str = "#d8c9a8"
    stroke: str = "#7a6a4a"
    rounded: float = 0.04
    shape: str = "rect"  # rect, circle, ellipse
    rotation: float = 0.0  # plan rotation in degrees (around center)
    iso_skip: bool = False  # if True, skip in iso view (e.g. ceiling lamps)

    def center(self) -> tuple[float, float]:
        return (self.x + self.w / 2, self.y + self.d / 2)

    def plan_svg(self) -> str:
        cx, cy = self.center()
        sx, sy = plan_xy(self.x, self.y)
        ex, ey = plan_xy(self.x + self.w, self.y + self.d)
        ww = ex - sx
        hh = ey - sy
        if self.shape == "circle":
            r = min(ww, hh) / 2
            ccx, ccy = plan_xy(cx, cy)
            return (
                f'<circle cx="{ccx:.1f}" cy="{ccy:.1f}" r="{r:.1f}" '
                f'fill="{self.fill}" stroke="{self.stroke}" stroke-width="1.2" />'
            )
        if self.shape == "ellipse":
            ccx, ccy = plan_xy(cx, cy)
            return (
                f'<ellipse cx="{ccx:.1f}" cy="{ccy:.1f}" rx="{ww/2:.1f}" ry="{hh/2:.1f}" '
                f'fill="{self.fill}" stroke="{self.stroke}" stroke-width="1.2" />'
            )
        rx = self.rounded * SCALE_2D
        transform = ""
        if self.rotation:
            ccx, ccy = plan_xy(cx, cy)
            transform = f' transform="rotate({self.rotation} {ccx:.1f} {ccy:.1f})"'
        return (
            f'<rect x="{sx:.1f}" y="{sy:.1f}" width="{ww:.1f}" height="{hh:.1f}" '
            f'rx="{rx:.1f}" ry="{rx:.1f}" '
            f'fill="{self.fill}" stroke="{self.stroke}" stroke-width="1.2"{transform} />'
        )

    def plan_label(self) -> str:
        if not self.label:
            return ""
        cx, cy = self.center()
        px, py = plan_xy(cx, cy)
        return (
            f'<text x="{px:.1f}" y="{py:.1f}" font-size="9" fill="#3a2e1a" '
            f'text-anchor="middle" dominant-baseline="central" '
            f'font-family="ui-sans-serif,system-ui">{self.label}</text>'
        )

    def iso_svg(self) -> str:
        # Draw as a 3D box. Three visible faces: top, front (towards -y, i.e. away from viewer), right side (towards +x).
        # In our iso view: +x goes right-down, +y goes left-down. So "front" (visible) is the +y side, and "right" is the +x side.
        x0, y0, x1, y1 = self.x, self.y, self.x + self.w, self.y + self.d
        h = self.h

        def darken(hex_color: str, factor: float) -> str:
            hex_color = hex_color.lstrip("#")
            r = int(hex_color[0:2], 16)
            g = int(hex_color[2:4], 16)
            b = int(hex_color[4:6], 16)
            r = max(0, min(255, int(r * factor)))
            g = max(0, min(255, int(g * factor)))
            b = max(0, min(255, int(b * factor)))
            return f"#{r:02x}{g:02x}{b:02x}"

        top_fill = self.fill
        front_fill = darken(self.fill, 0.82)
        right_fill = darken(self.fill, 0.68)

        if self.shape in ("circle", "ellipse"):
            # Approximate by sampling the elliptical footprint and extruding it upwards.
            cx, cy = self.center()
            rx_m = self.w / 2
            ry_m = self.d / 2
            n = 24
            bottom_pts = []
            top_pts = []
            for i in range(n):
                a = 2 * math.pi * i / n
                px = cx + rx_m * math.cos(a)
                py = cy + ry_m * math.sin(a)
                bx, by = iso_xy(px, py, 0)
                tx, ty = iso_xy(px, py, h)
                bottom_pts.append((bx, by))
                top_pts.append((tx, ty))
            # Side polygons: pick the half facing the viewer (the +y half-arc, i.e. sin(a) > 0)
            side_parts = []
            for i in range(n):
                a = 2 * math.pi * i / n
                a2 = 2 * math.pi * (i + 1) / n
                if math.sin(a) + math.sin(a2) <= 0:  # back half — skip
                    continue
                b0 = bottom_pts[i]
                b1 = bottom_pts[(i + 1) % n]
                t1 = top_pts[(i + 1) % n]
                t0 = top_pts[i]
                side_parts.append(
                    f'<polygon points="{b0[0]:.1f},{b0[1]:.1f} {b1[0]:.1f},{b1[1]:.1f} '
                    f'{t1[0]:.1f},{t1[1]:.1f} {t0[0]:.1f},{t0[1]:.1f}" '
                    f'fill="{front_fill}" stroke="none" />'
                )
            top_poly_pts = " ".join(f"{p[0]:.1f},{p[1]:.1f}" for p in top_pts)
            top_poly = (
                f'<polygon points="{top_poly_pts}" fill="{top_fill}" stroke="{self.stroke}" stroke-width="0.8" />'
            )
            return "".join(side_parts) + top_poly

        # Box: define 8 corners
        p_blf = iso_xy(x0, y1, 0)   # bottom-left-front (toward viewer)
        p_brf = iso_xy(x1, y1, 0)   # bottom-right-front
        p_brb = iso_xy(x1, y0, 0)   # bottom-right-back
        p_blb = iso_xy(x0, y0, 0)   # bottom-left-back
        p_tlf = iso_xy(x0, y1, h)
        p_trf = iso_xy(x1, y1, h)
        p_trb = iso_xy(x1, y0, h)
        p_tlb = iso_xy(x0, y0, h)

        top = (
            f'<path d="M{p_tlf[0]:.1f},{p_tlf[1]:.1f} L{p_trf[0]:.1f},{p_trf[1]:.1f} '
            f'L{p_trb[0]:.1f},{p_trb[1]:.1f} L{p_tlb[0]:.1f},{p_tlb[1]:.1f} Z" '
            f'fill="{top_fill}" stroke="{self.stroke}" stroke-width="0.8" />'
        )
        # Front face (the +y side, closest to viewer)
        front = (
            f'<path d="M{p_blf[0]:.1f},{p_blf[1]:.1f} L{p_brf[0]:.1f},{p_brf[1]:.1f} '
            f'L{p_trf[0]:.1f},{p_trf[1]:.1f} L{p_tlf[0]:.1f},{p_tlf[1]:.1f} Z" '
            f'fill="{front_fill}" stroke="{self.stroke}" stroke-width="0.8" />'
        )
        # Right side face (+x side)
        right = (
            f'<path d="M{p_brf[0]:.1f},{p_brf[1]:.1f} L{p_brb[0]:.1f},{p_brb[1]:.1f} '
            f'L{p_trb[0]:.1f},{p_trb[1]:.1f} L{p_trf[0]:.1f},{p_trf[1]:.1f} Z" '
            f'fill="{right_fill}" stroke="{self.stroke}" stroke-width="0.8" />'
        )
        return front + right + top


# ---------- Room shell drawing ----------

WALL_FILL = "#2c2a26"
FLOOR_FILL = "#f4ede0"
FLOOR_FILL_ISO = "#ede4d2"
WALL_FILL_ISO = "#ddd2bb"
WALL_FILL_ISO_DARK = "#c9bfa6"

def room_outline_path() -> str:
    cmds = []
    for i, (x, y) in enumerate(ROOM_OUTLINE):
        px, py = plan_xy(x, y)
        cmds.append(("M" if i == 0 else "L") + f"{px:.1f},{py:.1f}")
    cmds.append("Z")
    return " ".join(cmds)

def draw_room_plan() -> str:
    parts = []
    # Floor shape
    parts.append(
        f'<path d="{room_outline_path()}" fill="{FLOOR_FILL}" stroke="none" />'
    )
    # Wall outline (thick stroke for walls)
    parts.append(
        f'<path d="{room_outline_path()}" fill="none" stroke="{WALL_FILL}" '
        f'stroke-width="6" stroke-linejoin="miter" />'
    )

    # Entry door arc and opening
    door_x0 = -ALCOVE_W
    door_y = ROOM_H
    door_w = 1.50
    # Door opening on the bottom edge of the alcove
    door_sx, door_sy = plan_xy(door_x0 + 0.1, door_y)
    door_ex, door_ey = plan_xy(door_x0 + 0.1 + door_w, door_y)
    # Clear the wall under the door (white rectangle)
    parts.append(
        f'<line x1="{door_sx:.1f}" y1="{door_sy:.1f}" x2="{door_ex:.1f}" y2="{door_ey:.1f}" '
        f'stroke="{FLOOR_FILL}" stroke-width="7" />'
    )
    # Door leaf line
    leaf_end = plan_xy(door_x0 + 0.1, door_y - door_w)
    parts.append(
        f'<line x1="{door_sx:.1f}" y1="{door_sy:.1f}" x2="{leaf_end[0]:.1f}" y2="{leaf_end[1]:.1f}" '
        f'stroke="#6b6258" stroke-width="1.2" />'
    )
    # Door arc
    r = door_w * SCALE_2D
    parts.append(
        f'<path d="M{door_ex:.1f},{door_ey:.1f} A{r:.1f},{r:.1f} 0 0 0 '
        f'{leaf_end[0]:.1f},{leaf_end[1]:.1f}" fill="none" stroke="#6b6258" '
        f'stroke-width="0.8" stroke-dasharray="3 3" />'
    )

    # Sliding glass doors on the bottom-right (3 panels)
    # Located along the bottom wall, right segment (~4.99 m wide). Center around x=5.0 to x=8.0
    sd_y = ROOM_H
    sd_x0 = 4.50
    sd_x1 = 7.50
    sx, sy = plan_xy(sd_x0, sd_y)
    ex, ey = plan_xy(sd_x1, sd_y)
    parts.append(
        f'<line x1="{sx:.1f}" y1="{sy:.1f}" x2="{ex:.1f}" y2="{ey:.1f}" '
        f'stroke="{FLOOR_FILL}" stroke-width="7" />'
    )
    # Glass line
    parts.append(
        f'<line x1="{sx:.1f}" y1="{sy:.1f}" x2="{ex:.1f}" y2="{ey:.1f}" '
        f'stroke="#7aa6c2" stroke-width="2" />'
    )
    # Three panel divisions
    for i in (1, 2):
        px = sd_x0 + (sd_x1 - sd_x0) * i / 3
        pxp, pyp = plan_xy(px, sd_y)
        parts.append(
            f'<rect x="{pxp-2:.1f}" y="{pyp-3:.1f}" width="4" height="6" fill="#2c2a26" />'
        )

    return "".join(parts)


def draw_room_isometric() -> str:
    """Draw the floor and walls in isometric view."""
    parts = []
    # Floor: project the room outline
    floor_pts = []
    for (x, y) in ROOM_OUTLINE:
        fx, fy = iso_xy(x, y, 0)
        floor_pts.append(f"{fx:.1f},{fy:.1f}")
    parts.append(
        f'<polygon points="{" ".join(floor_pts)}" fill="{FLOOR_FILL_ISO}" '
        f'stroke="#a89a7b" stroke-width="0.8" />'
    )

    # Back wall (top edge of the main rectangle)
    back_segments = [
        # (x0, y0, x1, y1) along the perimeter that are "back" walls (against +y=0 edge or the niche)
        (0.0, 0.0, ROOM_W, 0.0),                # top wall
        (0.0, NICHE_TOP, NICHE_DEPTH, NICHE_TOP),       # niche top edge
        (NICHE_DEPTH, NICHE_TOP, NICHE_DEPTH, NICHE_BOTTOM),  # niche right side
        (NICHE_DEPTH, NICHE_BOTTOM, 0.0, NICHE_BOTTOM),       # niche bottom edge
    ]
    # Left wall segments (against x=0 or the alcove walls)
    left_segments = [
        (0.0, 0.0, 0.0, NICHE_TOP),
        (0.0, NICHE_BOTTOM, 0.0, LEFT_WALL_BOTTOM),
        (-ALCOVE_W, LEFT_WALL_BOTTOM, -ALCOVE_W, ROOM_H),
        (0.0, LEFT_WALL_BOTTOM, -ALCOVE_W, LEFT_WALL_BOTTOM),
    ]

    def wall_poly(x0, y0, x1, y1, fill=WALL_FILL_ISO):
        # Build a quad with base (x0,y0,0) - (x1,y1,0) and top at height
        b0 = iso_xy(x0, y0, 0)
        b1 = iso_xy(x1, y1, 0)
        t0 = iso_xy(x0, y0, WALL_HEIGHT)
        t1 = iso_xy(x1, y1, WALL_HEIGHT)
        return (
            f'<polygon points="{b0[0]:.1f},{b0[1]:.1f} {b1[0]:.1f},{b1[1]:.1f} '
            f'{t1[0]:.1f},{t1[1]:.1f} {t0[0]:.1f},{t0[1]:.1f}" '
            f'fill="{fill}" stroke="#8a7d62" stroke-width="0.7" />'
        )

    for seg in back_segments:
        parts.append(wall_poly(*seg, fill=WALL_FILL_ISO))
    for seg in left_segments:
        parts.append(wall_poly(*seg, fill=WALL_FILL_ISO_DARK))

    return "".join(parts)


# ---------- Annotations ----------

def dim_label(x: float, y: float, text: str, plan=True, color="#5a4a30") -> str:
    px, py = plan_xy(x, y) if plan else (x, y)
    return (
        f'<text x="{px:.1f}" y="{py:.1f}" font-size="10" fill="{color}" '
        f'font-family="ui-sans-serif,system-ui" text-anchor="middle">{text}</text>'
    )


def title_text(svg_w: float, title: str, subtitle: str) -> str:
    return (
        f'<text x="{svg_w/2:.1f}" y="28" font-size="16" font-weight="600" '
        f'fill="#2c2a26" text-anchor="middle" '
        f'font-family="ui-sans-serif,system-ui">{title}</text>'
        f'<text x="{svg_w/2:.1f}" y="46" font-size="11" fill="#6b6258" text-anchor="middle" '
        f'font-family="ui-sans-serif,system-ui">{subtitle}</text>'
    )


def legend(items: list[tuple[str, str]], x: float, y: float) -> str:
    parts = []
    for i, (color, label) in enumerate(items):
        yy = y + i * 16
        parts.append(
            f'<rect x="{x:.1f}" y="{yy:.1f}" width="14" height="10" fill="{color}" '
            f'stroke="#7a6a4a" stroke-width="0.8" />'
        )
        parts.append(
            f'<text x="{x+22:.1f}" y="{yy+8.5:.1f}" font-size="10" fill="#3a2e1a" '
            f'font-family="ui-sans-serif,system-ui">{label}</text>'
        )
    return "".join(parts)


# ---------- Layout definitions ----------

# Color palette for furniture categories
C_TABLE = "#c9a37a"     # wood tones - tables
C_CHAIR = "#a98664"     # darker wood - chairs
C_SOFA = "#9bb0a3"      # sage - sofa
C_RUG = "#e8d7b8"       # light beige - rugs (used as base layer)
C_RUG2 = "#d9c69e"
C_TV = "#3a3a40"        # dark - TV unit
C_STORAGE = "#b59976"   # wood - storage/sideboard
C_ARMCHAIR = "#c79b8a"  # terracotta
C_PLANT = "#6b8d5b"
C_LAMP = "#e6c478"
C_DECOR = "#8a9aa8"

def chairs_around_rect_table(table: Box, n_sides=(2, 2, 0, 0), chair_size=0.45, label_chairs=False) -> list[Box]:
    """Place n_sides chairs around a rectangular table.
    n_sides: (top, bottom, left, right) — number of chairs on each side.
    """
    chairs = []
    t = chair_size
    gap = 0.05  # gap between table and chair
    top_n, bot_n, left_n, right_n = n_sides
    if top_n:
        spacing = table.w / (top_n + 1)
        for i in range(top_n):
            cx = table.x + spacing * (i + 1) - t / 2
            cy = table.y - gap - t
            chairs.append(Box(cx, cy, t, t, h=0.45, fill=C_CHAIR, label="" if not label_chairs else "C"))
    if bot_n:
        spacing = table.w / (bot_n + 1)
        for i in range(bot_n):
            cx = table.x + spacing * (i + 1) - t / 2
            cy = table.y + table.d + gap
            chairs.append(Box(cx, cy, t, t, h=0.45, fill=C_CHAIR))
    if left_n:
        spacing = table.d / (left_n + 1)
        for i in range(left_n):
            cy = table.y + spacing * (i + 1) - t / 2
            cx = table.x - gap - t
            chairs.append(Box(cx, cy, t, t, h=0.45, fill=C_CHAIR))
    if right_n:
        spacing = table.d / (right_n + 1)
        for i in range(right_n):
            cy = table.y + spacing * (i + 1) - t / 2
            cx = table.x + table.w + gap
            chairs.append(Box(cx, cy, t, t, h=0.45, fill=C_CHAIR))
    return chairs


def chairs_around_round_table(cx: float, cy: float, radius: float, n: int, chair_size=0.45) -> list[Box]:
    chairs = []
    for i in range(n):
        a = -math.pi / 2 + i * (2 * math.pi / n)
        chair_cx = cx + (radius + 0.32) * math.cos(a)
        chair_cy = cy + (radius + 0.32) * math.sin(a)
        chairs.append(
            Box(chair_cx - chair_size/2, chair_cy - chair_size/2, chair_size, chair_size,
                h=0.45, fill=C_CHAIR)
        )
    return chairs


# ----- Layout 1: Clássica -----

def layout_1() -> tuple[str, str, list[Box], list[tuple[Box, ...]], dict]:
    title = "Hipótese 1 — Clássica"
    subtitle = "Hall + sala de jantar à esquerda · Sala de estar à direita"
    items: list[Box] = []

    # Entrance/hall in the alcove
    items.append(Box(-ALCOVE_W + 0.05, 4.10, 0.80, 0.30, h=0.85, fill=C_STORAGE, label="Consola"))
    # Coat hook indication (small box on wall)
    items.append(Box(-ALCOVE_W + 0.05, 4.45, 0.30, 0.10, h=1.70, fill="#7a6a4a", label=""))

    # Rug under dining
    items.append(Box(0.30, 1.20, 3.20, 3.10, h=0.02, fill=C_RUG, label=""))

    # Dining table - rectangular 1.60 x 0.90, for 6
    table = Box(0.70, 1.95, 1.80, 0.95, h=0.74, fill=C_TABLE, label="Mesa jantar 1.80×0.95")
    items.append(table)
    items.extend(chairs_around_rect_table(table, n_sides=(2, 2, 1, 1)))

    # Sideboard inside niche
    items.append(Box(0.05, 0.85, 1.40, 0.45, h=0.85, fill=C_STORAGE, label="Aparador"))

    # Pendant indication (small circle over table)
    items.append(Box(table.x + table.w/2 - 0.20, table.y + table.d/2 - 0.20, 0.40, 0.40,
                     h=1.80, fill=C_LAMP, shape="circle", label="", iso_skip=True))

    # Living room (right side)
    # Big rug under sofa area
    items.append(Box(4.40, 0.80, 3.90, 3.60, h=0.02, fill=C_RUG2, label=""))

    # L-Sofa: main 2.80 wide along the top, chaise 1.00 going down (right side)
    items.append(Box(4.80, 0.95, 2.60, 0.90, h=0.85, fill=C_SOFA, label="Sofá 2.60"))
    items.append(Box(6.50, 1.85, 0.90, 1.50, h=0.85, fill=C_SOFA, label=""))

    # Coffee table
    items.append(Box(5.40, 2.30, 1.10, 0.65, h=0.40, fill=C_TABLE, label="Mesa de centro"))

    # TV unit on right wall (parallel to right wall, depth 0.40)
    items.append(Box(8.20, 1.70, 0.40, 2.20, h=0.45, fill=C_TV, label="TV"))

    # Armchair near balcony
    items.append(Box(4.80, 3.60, 0.85, 0.85, h=0.80, fill=C_ARMCHAIR, label="Poltrona"))

    # Plant
    items.append(Box(7.85, 0.30, 0.40, 0.40, h=1.20, fill=C_PLANT, shape="circle"))
    items.append(Box(7.85, 4.40, 0.40, 0.40, h=0.90, fill=C_PLANT, shape="circle"))

    info = {
        "title": title, "subtitle": subtitle,
        "notes": [
            "Mesa de jantar rectangular para 6 alinhada com o nicho.",
            "Aparador encastrado dentro do nicho aproveita os 1,50 m.",
            "Sofá em L com chaise virada à varanda; TV na parede direita.",
            "Hall pequeno mas funcional com consola + cabide.",
        ],
        "legend": [
            (C_TABLE, "Mesas / madeira"),
            (C_CHAIR, "Cadeiras"),
            (C_SOFA, "Sofá"),
            (C_ARMCHAIR, "Poltrona"),
            (C_STORAGE, "Arrumação"),
            (C_TV, "TV / electrónica"),
            (C_RUG, "Tapete"),
            (C_PLANT, "Vasos"),
        ],
    }
    return title, subtitle, items, [], info


# ----- Layout 2: Banco corrido no nicho -----

def layout_2() -> tuple[str, str, list[Box], list, dict]:
    title = "Hipótese 2 — Banco corrido no nicho"
    subtitle = "Banqueta integrada · mais espaço central · sofá paralelo à varanda"
    items: list[Box] = []

    # Hall in alcove — slim bench with storage
    items.append(Box(-ALCOVE_W + 0.05, 4.15, 1.10, 0.35, h=0.45, fill=C_STORAGE, label="Banco + arrumação"))

    # Rug under dining
    items.append(Box(0.20, 0.90, 3.40, 3.20, h=0.02, fill=C_RUG, label=""))

    # Banqueta corrida inside niche (depth ~0.55, length 2.50 across niche)
    items.append(Box(0.05, 0.85, 0.55, 2.55, h=0.45, fill=C_STORAGE, label="Banco corrido"))

    # Bench cushion atop
    items.append(Box(0.10, 0.90, 0.55, 2.55, h=0.50, fill="#cdb98e", label=""))

    # Dining table 1.80 x 0.85 placed in front of bench
    table = Box(0.75, 1.05, 1.80, 0.95, h=0.74, fill=C_TABLE, label="Mesa 1.80×0.95")
    items.append(table)
    # Chairs only on the front and ends (no chairs on bench side)
    items.extend(chairs_around_rect_table(table, n_sides=(0, 3, 1, 1)))

    # Pendant linear over table
    items.append(Box(0.95, 1.40, 1.40, 0.15, h=1.95, fill=C_LAMP, label="", iso_skip=True))

    # Living room
    items.append(Box(3.80, 0.70, 4.70, 3.80, h=0.02, fill=C_RUG2, label=""))

    # Sofa 2.80 parallel to balcony (sliding doors are bottom side, so sofa faces them)
    items.append(Box(4.50, 1.05, 3.00, 0.95, h=0.85, fill=C_SOFA, label="Sofá 3.00"))

    # Two armchairs facing sofa
    items.append(Box(4.40, 3.40, 0.85, 0.85, h=0.80, fill=C_ARMCHAIR, label="Poltrona"))
    items.append(Box(6.60, 3.40, 0.85, 0.85, h=0.80, fill=C_ARMCHAIR, label="Poltrona"))

    # Oval coffee table between sofa and armchairs
    items.append(Box(5.30, 2.30, 1.40, 0.85, h=0.40, fill=C_TABLE, label="Mesa centro", shape="ellipse"))

    # TV unit on right wall
    items.append(Box(8.20, 1.80, 0.40, 2.00, h=0.45, fill=C_TV, label="TV"))

    # Plant in corner
    items.append(Box(7.80, 0.35, 0.45, 0.45, h=1.40, fill=C_PLANT, shape="circle"))

    info = {
        "title": title, "subtitle": subtitle,
        "notes": [
            "Banco corrido estofado encastrado no nicho — banca 4-5 pessoas.",
            "Mesa pode receber 6-8 lugares; ganhas 60-80 cm de circulação.",
            "Sofá grande paralelo à varanda, com duas poltronas em frente.",
            "Hall reduzido a um banco baixo com arrumação interior.",
        ],
        "legend": [
            (C_TABLE, "Mesa / madeira"),
            (C_CHAIR, "Cadeiras"),
            (C_SOFA, "Sofá"),
            (C_ARMCHAIR, "Poltronas"),
            (C_STORAGE, "Banco / arrumação"),
            (C_TV, "TV"),
            (C_RUG, "Tapete"),
        ],
    }
    return title, subtitle, items, [], info


# ----- Layout 3: Mesa redonda central + zonas fluidas -----

def layout_3() -> tuple[str, str, list[Box], list, dict]:
    title = "Hipótese 3 — Mesa redonda central"
    subtitle = "Sofá como divisor · biblioteca no nicho · zonas fluidas"
    items: list[Box] = []

    # Hall — low bench with storage
    items.append(Box(-ALCOVE_W + 0.05, 4.10, 1.20, 0.40, h=0.45, fill=C_STORAGE, label="Banco hall"))

    # Bookshelf floor-to-ceiling inside niche
    items.append(Box(0.05, 0.78, 1.40, 2.60, h=2.50, fill=C_STORAGE, label="Biblioteca"))
    # Books indication
    for i in range(5):
        items.append(Box(0.15 + 0.0, 0.85 + i * 0.5, 1.25, 0.05, h=2.40, fill="#7a6a4a"))

    # Rug under dining (round)
    items.append(Box(1.70, 1.60, 2.80, 2.80, h=0.02, fill=C_RUG, shape="circle", label=""))

    # Round dining table Ø 1.30 m
    center_x, center_y = 3.10, 3.00
    radius = 0.65
    items.append(Box(center_x - radius, center_y - radius, 2 * radius, 2 * radius,
                     h=0.74, fill=C_TABLE, shape="circle", label="Mesa Ø1.30"))
    items.extend(chairs_around_round_table(center_x, center_y, radius, 6))

    # Pendant over round table
    items.append(Box(center_x - 0.25, center_y - 0.25, 0.50, 0.50, h=1.95, fill=C_LAMP, shape="circle", iso_skip=True))

    # Living: modular sofa 3.00 x 1.00 acting as DIVIDER (faces right, back to dining)
    items.append(Box(5.20, 0.50, 3.50, 4.00, h=0.02, fill=C_RUG2, label=""))
    items.append(Box(5.20, 1.90, 1.00, 2.50, h=0.85, fill=C_SOFA, label="Sofá modular"))  # vertical seat
    items.append(Box(5.20, 1.90, 3.00, 1.00, h=0.85, fill=C_SOFA, label=""))  # horizontal back

    # Coffee tables (two small ones)
    items.append(Box(6.40, 3.30, 0.60, 0.60, h=0.40, fill=C_TABLE, shape="circle"))
    items.append(Box(7.20, 3.40, 0.55, 0.55, h=0.40, fill=C_TABLE, shape="circle"))

    # TV on right wall
    items.append(Box(8.20, 1.50, 0.40, 2.40, h=0.45, fill=C_TV, label="TV"))

    # Armchair near balcony
    items.append(Box(7.40, 0.70, 0.85, 0.85, h=0.80, fill=C_ARMCHAIR, label="Poltrona"))
    items.append(Box(5.40, 0.70, 0.85, 0.85, h=0.80, fill=C_ARMCHAIR, label="Poltrona"))

    # Plant
    items.append(Box(8.10, 4.40, 0.45, 0.45, h=1.30, fill=C_PLANT, shape="circle"))

    info = {
        "title": title, "subtitle": subtitle,
        "notes": [
            "Mesa redonda Ø 1.30 para 6 — mais informal, circulação 360°.",
            "Biblioteca de chão ao tecto no nicho como peça forte.",
            "Sofá modular em L vira costas à zona de jantar, criando 'divisória' sem parede.",
            "Tapete redondo a delimitar a zona de refeições.",
        ],
        "legend": [
            (C_TABLE, "Mesa / madeira"),
            (C_CHAIR, "Cadeiras"),
            (C_SOFA, "Sofá modular"),
            (C_ARMCHAIR, "Poltronas"),
            (C_STORAGE, "Biblioteca / arrumação"),
            (C_TV, "TV"),
            (C_RUG, "Tapetes"),
        ],
    }
    return title, subtitle, items, [], info


# ----- Layout 4: Inverso (jantar à direita, junto à varanda) -----

def layout_4() -> tuple[str, str, list[Box], list, dict]:
    title = "Hipótese 4 — Inverso: jantar junto à varanda"
    subtitle = "Sala de estar à esquerda · jantar com luz natural · nicho como biblioteca"
    items: list[Box] = []

    # Hall — console + mirror
    items.append(Box(-ALCOVE_W + 0.05, 4.10, 0.85, 0.30, h=0.85, fill=C_STORAGE, label="Consola"))

    # Sala de estar (left/center)
    items.append(Box(0.30, 0.85, 4.50, 3.80, h=0.02, fill=C_RUG2, label=""))

    # L-Sofa wrapping the niche side, facing right
    # Main piece: along the top, 2.80 wide
    items.append(Box(1.80, 0.95, 2.60, 0.95, h=0.85, fill=C_SOFA, label="Sofá 2.60"))
    # Chaise extending down (left side)
    items.append(Box(1.80, 1.90, 0.95, 1.70, h=0.85, fill=C_SOFA, label=""))

    # Coffee table
    items.append(Box(2.85, 2.40, 1.20, 0.70, h=0.40, fill=C_TABLE, label="Mesa centro"))

    # Bookshelf floor-to-ceiling inside niche (acts as backdrop for sofa)
    items.append(Box(0.05, 0.78, 1.40, 2.60, h=2.50, fill=C_STORAGE, label="Biblioteca"))

    # TV / lareira bioetanol on bottom-left wall area (below niche), or use the wall between sofa & dining
    # Place TV on a low credenza in the lower area
    items.append(Box(0.30, 4.30, 2.20, 0.50, h=0.55, fill=C_TV, label="Painel TV / lareira"))

    # Armchair
    items.append(Box(3.80, 3.50, 0.90, 0.90, h=0.80, fill=C_ARMCHAIR, label="Poltrona"))

    # ----- Dining room (right, by sliding doors) -----
    items.append(Box(5.20, 0.70, 3.30, 3.80, h=0.02, fill=C_RUG, label=""))

    # Rectangular table 2.00 x 0.95 parallel to balcony
    table = Box(5.50, 2.20, 2.20, 0.95, h=0.74, fill=C_TABLE, label="Mesa 2.20×0.95")
    items.append(table)
    items.extend(chairs_around_rect_table(table, n_sides=(3, 3, 1, 1)))

    # Sideboard against top wall (right segment)
    items.append(Box(5.50, 0.18, 2.50, 0.45, h=0.90, fill=C_STORAGE, label="Aparador"))

    # Linear pendant over dining
    items.append(Box(5.70, 2.55, 1.80, 0.18, h=1.95, fill=C_LAMP, label="", iso_skip=True))

    # Plant near balcony
    items.append(Box(8.10, 4.30, 0.45, 0.45, h=1.30, fill=C_PLANT, shape="circle"))

    info = {
        "title": title, "subtitle": subtitle,
        "notes": [
            "Aposta forte: jantares com luz natural e acesso directo à varanda.",
            "Sala de estar mais intimista, sofá em L a abraçar o nicho.",
            "Biblioteca de chão ao tecto integra o nicho como cenário.",
            "Painel TV/lareira na parede inferior, alinhado com o sofá.",
        ],
        "legend": [
            (C_TABLE, "Mesa / madeira"),
            (C_CHAIR, "Cadeiras"),
            (C_SOFA, "Sofá em L"),
            (C_ARMCHAIR, "Poltrona"),
            (C_STORAGE, "Biblioteca / aparador"),
            (C_TV, "Painel TV"),
            (C_RUG, "Tapetes"),
        ],
    }
    return title, subtitle, items, [], info


# ----- Layout 5: Três zonas (leitura + jantar + estar) -----

def layout_5() -> tuple[str, str, list[Box], list, dict]:
    title = "Hipótese 5 — Três zonas"
    subtitle = "Canto de leitura · jantar oval · estar grande"
    items: list[Box] = []

    # Hall — narrow bench
    items.append(Box(-ALCOVE_W + 0.05, 4.10, 1.00, 0.30, h=0.45, fill=C_STORAGE, label="Banco hall"))

    # Reading nook near niche
    # Low bookshelf inside niche
    items.append(Box(0.05, 0.85, 0.40, 2.55, h=1.40, fill=C_STORAGE, label="Estante baixa"))
    # Reading rug
    items.append(Box(0.40, 1.40, 1.70, 1.80, h=0.02, fill=C_RUG, label=""))
    # Armchair
    items.append(Box(0.75, 1.70, 0.95, 0.95, h=0.85, fill=C_ARMCHAIR, label="Poltrona leitura"))
    # Floor lamp
    items.append(Box(0.70, 2.85, 0.30, 0.30, h=1.60, fill=C_LAMP, shape="circle", label="Cand."))
    # Side table
    items.append(Box(1.75, 1.90, 0.40, 0.40, h=0.55, fill=C_TABLE, shape="circle", label=""))

    # Dining (center)
    items.append(Box(2.50, 1.10, 3.20, 2.80, h=0.02, fill=C_RUG2, label=""))
    # Oval table 1.80 x 1.00 for 6
    table = Box(3.00, 1.90, 1.90, 1.00, h=0.74, fill=C_TABLE, label="Mesa oval 1.90×1.00", shape="ellipse")
    items.append(table)
    # Chairs around oval (treat like rect)
    items.extend(chairs_around_rect_table(table, n_sides=(2, 2, 1, 1)))

    # Sideboard on top wall (center)
    items.append(Box(2.90, 0.18, 2.20, 0.45, h=0.90, fill=C_STORAGE, label="Aparador"))

    # Pendant
    items.append(Box(3.50, 2.20, 0.90, 0.40, h=1.95, fill=C_LAMP, shape="ellipse", iso_skip=True))

    # Living (right)
    items.append(Box(5.90, 0.50, 2.70, 4.10, h=0.02, fill=C_RUG, label=""))

    # L-sofa
    items.append(Box(6.10, 1.80, 2.50, 0.95, h=0.85, fill=C_SOFA, label="Sofá L"))
    items.append(Box(6.10, 2.75, 0.95, 1.60, h=0.85, fill=C_SOFA, label=""))

    # Pouf instead of coffee table
    items.append(Box(7.10, 3.10, 0.80, 0.80, h=0.40, fill=C_RUG2, shape="ellipse", label="Pufe"))

    # TV on right wall
    items.append(Box(8.20, 2.00, 0.40, 2.00, h=0.45, fill=C_TV, label="TV"))

    # Plants
    items.append(Box(6.40, 0.70, 0.45, 0.45, h=1.30, fill=C_PLANT, shape="circle"))
    items.append(Box(8.05, 4.40, 0.40, 0.40, h=1.10, fill=C_PLANT, shape="circle"))

    info = {
        "title": title, "subtitle": subtitle,
        "notes": [
            "3 zonas em open space: leitura à esquerda, jantar ao centro, estar à direita.",
            "Tapetes diferentes definem cada zona sem necessidade de paredes.",
            "Mesa oval gera circulação fluida; ideal para receber 6.",
            "Pufe grande em vez de mesa de centro — mais flexível.",
        ],
        "legend": [
            (C_TABLE, "Mesa / madeira"),
            (C_CHAIR, "Cadeiras"),
            (C_SOFA, "Sofá em L"),
            (C_ARMCHAIR, "Poltrona leitura"),
            (C_STORAGE, "Estante / aparador"),
            (C_TV, "TV"),
            (C_RUG, "Tapetes"),
        ],
    }
    return title, subtitle, items, [], info


# ---------- SVG composition ----------

def render_layout_svg(items: list[Box], info: dict, out_path: str) -> None:
    # Layout: two panels stacked vertically — top is plan, bottom is iso
    panel_w = max(PLAN_W, ISO_W)
    plan_panel_h = PLAN_H + 30
    iso_panel_h = ISO_H + 60
    legend_h = 30 + 16 * len(info["legend"]) + 12 + 16 * len(info["notes"]) + 40
    total_h = 80 + plan_panel_h + iso_panel_h + legend_h

    parts = []
    parts.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {panel_w:.0f} {total_h:.0f}" '
        f'width="100%" preserveAspectRatio="xMidYMid meet">'
    )
    # Background
    parts.append(
        f'<rect x="0" y="0" width="{panel_w:.0f}" height="{total_h:.0f}" fill="#fbfaf6" />'
    )

    # Title block
    parts.append(title_text(panel_w, info["title"], info["subtitle"]))

    # Plan panel header
    parts.append(
        f'<text x="40" y="78" font-size="13" font-weight="600" fill="#2c2a26" '
        f'font-family="ui-sans-serif,system-ui">Planta 2D · escala 1:55 px/m</text>'
    )

    # ---- Plan view ----
    parts.append(f'<g transform="translate(0, 90)">')
    parts.append(draw_room_plan())
    # Items sorted by y so chairs draw above table edges
    for item in sorted(items, key=lambda b: (b.h, b.y)):
        parts.append(item.plan_svg())
    for item in items:
        if item.label:
            parts.append(item.plan_label())
    # Compass / orientation indicator
    cx, cy = PLAN_W - 70, 40
    parts.append(
        f'<g transform="translate({cx:.0f},{cy:.0f})">'
        f'<circle r="22" fill="#fbfaf6" stroke="#2c2a26" stroke-width="1" />'
        f'<text x="0" y="-10" font-size="10" text-anchor="middle" fill="#2c2a26" font-family="ui-sans-serif,system-ui">VARANDA</text>'
        f'<path d="M0,-2 L0,12 M-5,7 L0,14 L5,7" stroke="#2c2a26" stroke-width="1.2" fill="none" />'
        f'</g>'
    )
    # Compass at bottom indicating sliding doors
    parts.append(
        f'<text x="{plan_xy(6.0, ROOM_H + 0.45)[0]:.1f}" y="{plan_xy(6.0, ROOM_H + 0.45)[1]:.1f}" '
        f'font-size="9" fill="#5a7d92" font-family="ui-sans-serif,system-ui">varanda — envidraçado</text>'
    )
    # Entrance label
    parts.append(
        f'<text x="{plan_xy(-ALCOVE_W/2 - 0.05, ROOM_H + 0.45)[0]:.1f}" '
        f'y="{plan_xy(-ALCOVE_W/2, ROOM_H + 0.45)[1]:.1f}" '
        f'font-size="9" fill="#5a4a30" font-family="ui-sans-serif,system-ui">entrada</text>'
    )
    parts.append("</g>")

    # ---- Iso view ----
    iso_y_offset = 90 + PLAN_H + 30
    parts.append(
        f'<text x="40" y="{iso_y_offset - 8}" font-size="13" font-weight="600" fill="#2c2a26" '
        f'font-family="ui-sans-serif,system-ui">Vista isométrica (3D)</text>'
    )
    parts.append(f'<g transform="translate(0, {iso_y_offset:.0f})">')
    parts.append(draw_room_isometric())
    # Sort items by isometric depth (x + y) so further objects draw first
    for item in sorted(items, key=lambda b: (b.x + b.y)):
        if item.iso_skip:
            continue
        if item.h > 0.01:  # skip rugs in iso (already on floor)
            parts.append(item.iso_svg())
    parts.append("</g>")

    # ---- Legend + notes ----
    legend_y = iso_y_offset + ISO_H + 20
    parts.append(
        f'<text x="40" y="{legend_y}" font-size="13" font-weight="600" fill="#2c2a26" '
        f'font-family="ui-sans-serif,system-ui">Legenda</text>'
    )
    parts.append(legend(info["legend"], 40, legend_y + 10))

    notes_x = 280
    parts.append(
        f'<text x="{notes_x}" y="{legend_y}" font-size="13" font-weight="600" fill="#2c2a26" '
        f'font-family="ui-sans-serif,system-ui">Notas</text>'
    )
    for i, note in enumerate(info["notes"]):
        parts.append(
            f'<text x="{notes_x}" y="{legend_y + 18 + i * 18}" font-size="11" fill="#3a2e1a" '
            f'font-family="ui-sans-serif,system-ui">• {note}</text>'
        )

    parts.append("</svg>")

    with open(out_path, "w", encoding="utf-8") as f:
        f.write("".join(parts))


# ---------- Main ----------

LAYOUTS = [
    ("layout-1-classica.svg", layout_1),
    ("layout-2-banco-corrido.svg", layout_2),
    ("layout-3-mesa-redonda.svg", layout_3),
    ("layout-4-inverso.svg", layout_4),
    ("layout-5-tres-zonas.svg", layout_5),
]


def main() -> None:
    for filename, gen in LAYOUTS:
        title, subtitle, items, _, info = gen()
        path = os.path.join(OUT_DIR, filename)
        render_layout_svg(items, info, path)
        print(f"Generated {path} — {len(items)} elementos")


if __name__ == "__main__":
    main()
