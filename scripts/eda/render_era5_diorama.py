"""Render a 4-stage progressive 3D isometric animated diorama for ERA5 multi-layer observations.

Each stage produces a seamless looping animated GIF (`680x460`, 48 frames @ 55 ms)
on `#112031` cosmic navy background:
  1. Surface & Ocean (`s9_diorama_1_surface.gif`): 3D island with weather station,
     offshore weather rig, and a research ship sailing continuously around them.
  2. Mid-Troposphere (`s9_diorama_2_balloon.gif`): adds clouds + ascending weather balloon.
  3. Upper-Troposphere (`s9_diorama_3_plane.gif`): adds swept-wing aircraft flying across with contrail + scan beams.
  4. Orbit (`s9_diorama_4_satellite.gif`): adds orbiting satellite sweeping a live scan cone across the 3D column.
"""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw

OUT_W, OUT_H = 680, 460
SCALE = 2  # Render at 2x (1360x920) then LANCZOS-downsample for razor-sharp anti-aliasing
W, H = OUT_W * SCALE, OUT_H * SCALE

CX = 340.0 * SCALE
BASE_Y = 352.0 * SCALE
HW = 116.0 * SCALE
HH = 42.0 * SCALE

Z_BASE = 0.0
Z_MID = 82.0 * SCALE
Z_UPPER = 164.0 * SCALE
Z_TOP = 242.0 * SCALE

BG_RGBA = (17, 32, 49, 255)  # #112031


def iso3d(u: float, v: float, z: float = 0.0) -> tuple[float, float]:
    """Map grid coordinates `(u, v in [-1, 1], height z)` to supersampled screen pixels."""
    return CX + (u - v) * HW, BASE_Y + (u + v) * HH - z


def _poly(draw: ImageDraw.ImageDraw, pts: list[tuple[float, float]], fill=None, outline=None, width: int = 2) -> None:
    draw.polygon(pts, fill=fill)
    if outline is not None:
        draw.line(pts + [pts[0]], fill=outline, width=width, joint="curve")


def _draw_dashed_line(
    draw: ImageDraw.ImageDraw,
    p0: tuple[float, float],
    p1: tuple[float, float],
    fill: tuple[int, int, int, int],
    width: int,
    dash_len: float = 14.0,
    gap_len: float = 10.0,
) -> None:
    dx = p1[0] - p0[0]
    dy = p1[1] - p0[1]
    dist = math.hypot(dx, dy)
    if dist < 1e-3:
        return
    ux, uy = dx / dist, dy / dist
    cur = 0.0
    while cur < dist:
        nxt = min(dist, cur + dash_len)
        draw.line(
            [(p0[0] + ux * cur, p0[1] + uy * cur), (p0[0] + ux * nxt, p0[1] + uy * nxt)],
            fill=fill,
            width=width,
        )
        cur = nxt + gap_len


def _draw_stage_1_surface(base_img: Image.Image, t: float) -> Image.Image:
    """Layer 1 (`z=0`): Animated ocean, 3D island + weather station, offshore rig, and sailing ship."""
    img = base_img.copy()
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    # 3D Ocean slab corners + 3D extruded front lips
    p_top = iso3d(-1.0, -1.0, Z_BASE)
    p_right = iso3d(1.0, -1.0, Z_BASE)
    p_bot = iso3d(1.0, 1.0, Z_BASE)
    p_left = iso3d(-1.0, 1.0, Z_BASE)
    lip = 13.0 * SCALE

    _poly(
        d,
        [p_left, p_bot, (p_bot[0], p_bot[1] + lip), (p_left[0], p_left[1] + lip)],
        fill=(18, 60, 82, 255),
        outline=(255, 209, 102, 230),
        width=2 * SCALE,
    )
    _poly(
        d,
        [p_bot, p_right, (p_right[0], p_right[1] + lip), (p_bot[0], p_bot[1] + lip)],
        fill=(12, 42, 60, 255),
        outline=(255, 209, 102, 230),
        width=2 * SCALE,
    )
    _poly(d, [p_top, p_right, p_bot, p_left], fill=(20, 78, 108, 245))

    # Ocean sub-grid + scrolling wave shimmer lines
    for k in (-0.5, 0.0, 0.5):
        d.line([iso3d(k, -1.0, 0), iso3d(k, 1.0, 0)], fill=(116, 213, 232, 65), width=SCALE)
        d.line([iso3d(-1.0, k, 0), iso3d(1.0, k, 0)], fill=(116, 213, 232, 65), width=SCALE)

    for w_idx in range(6):
        wu = -0.82 + ((w_idx * 0.34 + t * 0.45) % 1.64)
        wv = -0.75 + (w_idx * 0.29) % 1.50
        if -0.62 <= wu <= 0.14 and -0.52 <= wv <= 0.22:
            continue
        wa = iso3d(wu - 0.10, wv, 0.5 * SCALE)
        wb = iso3d(wu + 0.10, wv, 0.5 * SCALE)
        d.line([wa, wb], fill=(165, 232, 248, 115), width=max(2, SCALE))

    # 3D Island (left-back quadrant: u in [-0.58, 0.10], v in [-0.46, 0.22])
    island_uv = [
        (-0.56, -0.22),
        (-0.42, -0.44),
        (-0.14, -0.46),
        (0.08, -0.28),
        (0.10, -0.02),
        (-0.06, 0.18),
        (-0.34, 0.20),
        (-0.55, 0.04),
    ]
    beach_pts = [iso3d(u, v, 2 * SCALE) for u, v in island_uv]
    _poly(d, beach_pts, fill=(214, 190, 134, 240), outline=(255, 236, 178, 220), width=max(2, SCALE))

    green_pts = [iso3d(u * 0.84 - 0.04, v * 0.84 - 0.02, 7 * SCALE) for u, v in island_uv]
    _poly(d, green_pts, fill=(54, 152, 116, 255), outline=(94, 198, 154, 240), width=max(2, SCALE))

    hill_pts = [iso3d(-0.38, -0.18, 10 * SCALE), iso3d(-0.16, -0.26, 12 * SCALE), iso3d(-0.08, -0.04, 10 * SCALE), iso3d(-0.28, 0.02, 9 * SCALE)]
    _poly(d, hill_pts, fill=(72, 175, 132, 255))

    # Ground Weather Station on Island (`u=-0.24, v=-0.10, z=9`)
    st_base = iso3d(-0.24, -0.10, 9 * SCALE)
    st_top = iso3d(-0.24, -0.10, 34 * SCALE)
    # Expanding radar/signal rings on island
    for r_off in (0.0, 0.5):
        ph = (t * 1.5 + r_off) % 1.0
        rr = (8 + ph * 26) * SCALE
        ra = int(200 * (1.0 - ph))
        d.ellipse(
            (st_base[0] - rr, st_base[1] - rr * 0.48, st_base[0] + rr, st_base[1] + rr * 0.48),
            outline=(255, 138, 92, ra),
            width=max(2, SCALE),
        )
    # Station mast & white Stevenson shelter box
    d.line([st_base, st_top], fill=(240, 248, 255, 255), width=2 * SCALE)
    d.line([(st_top[0] - 9 * SCALE, st_top[1] + 5 * SCALE), (st_top[0] + 9 * SCALE, st_top[1] + 5 * SCALE)], fill=(240, 248, 255, 255), width=max(2, SCALE))
    cup_dx = 8.5 * math.cos(t * 4.0 * math.pi) * SCALE
    d.ellipse((st_top[0] - cup_dx - 2.5 * SCALE, st_top[1] + 2.5 * SCALE, st_top[0] - cup_dx + 2.5 * SCALE, st_top[1] + 7.5 * SCALE), fill=(255, 138, 92, 255))
    d.ellipse((st_top[0] + cup_dx - 2.5 * SCALE, st_top[1] + 2.5 * SCALE, st_top[0] + cup_dx + 2.5 * SCALE, st_top[1] + 7.5 * SCALE), fill=(255, 138, 92, 255))
    sbx, sby = st_base[0] + 10 * SCALE, st_base[1] - 6 * SCALE
    d.rectangle((sbx - 7 * SCALE, sby - 7 * SCALE, sbx + 7 * SCALE, sby + 4 * SCALE), fill=(245, 250, 255, 255), outline=(22, 125, 141, 255), width=max(2, SCALE))

    # Offshore Rig (`u=0.38, v=-0.26`) with concentric sea ripples & blinking beacon
    rig_u, rig_v = 0.38, -0.26
    rig_center = iso3d(rig_u, rig_v, 0)
    ph_rig = (t * 2.0) % 1.0
    rr_sea = (12 + ph_rig * 22) * SCALE
    d.ellipse(
        (rig_center[0] - rr_sea, rig_center[1] - rr_sea * 0.45, rig_center[0] + rr_sea, rig_center[1] + rr_sea * 0.45),
        outline=(116, 213, 232, int(190 * (1.0 - ph_rig))),
        width=max(2, SCALE),
    )
    for du, dv in [(-0.08, -0.08), (0.08, -0.08), (0.08, 0.08), (-0.08, 0.08)]:
        p0 = iso3d(rig_u + du, rig_v + dv, 0)
        p1 = iso3d(rig_u + du, rig_v + dv, 16 * SCALE)
        d.line([p0, p1], fill=(168, 192, 212, 240), width=2 * SCALE)
    deck_pts = [
        iso3d(rig_u - 0.11, rig_v - 0.11, 16 * SCALE),
        iso3d(rig_u + 0.11, rig_v - 0.11, 16 * SCALE),
        iso3d(rig_u + 0.11, rig_v + 0.11, 16 * SCALE),
        iso3d(rig_u - 0.11, rig_v + 0.11, 16 * SCALE),
    ]
    _poly(d, deck_pts, fill=(46, 74, 102, 255), outline=(255, 209, 102, 255), width=max(2, SCALE))
    rm0 = iso3d(rig_u, rig_v, 18 * SCALE)
    rm1 = iso3d(rig_u, rig_v, 36 * SCALE)
    d.line([rm0, rm1], fill=(235, 245, 255, 255), width=2 * SCALE)
    beacon_r = (3.5 + 2.0 * math.sin(t * 4.0 * math.pi)) * SCALE
    d.ellipse((rm1[0] - beacon_r, rm1[1] - beacon_r, rm1[0] + beacon_r, rm1[1] + beacon_r), fill=(255, 195, 70, 245))

    # Sailing Research Ship looping smoothly around island + offshore rig (`t in [0, 1)`)
    def ship_uv(tau: float) -> tuple[float, float]:
        ang = 2.0 * math.pi * tau
        return 0.02 + 0.78 * math.cos(ang), 0.04 + 0.72 * math.sin(ang)

    # Trailing V-wake dots behind ship
    for lag, alpha_w, rad_w in [(0.025, 190, 4.5), (0.05, 130, 7.0), (0.075, 75, 9.5)]:
        wu, wv = ship_uv((t - lag) % 1.0)
        wp = iso3d(wu, wv, 1.5 * SCALE)
        r_s = rad_w * SCALE
        d.ellipse((wp[0] - r_s, wp[1] - r_s * 0.45, wp[0] + r_s, wp[1] + r_s * 0.45), outline=(220, 248, 255, alpha_w), width=max(2, SCALE))

    su, sv = ship_uv(t)
    su2, sv2 = ship_uv((t + 0.01) % 1.0)
    sp = iso3d(su, sv, 3.0 * SCALE)
    sp2 = iso3d(su2, sv2, 3.0 * SCALE)
    hx, hy = sp2[0] - sp[0], sp2[1] - sp[1]
    hlen = max(1e-3, math.hypot(hx, hy))
    fx, fy = hx / hlen, hy / hlen
    px_n, py_n = -fy, fx

    bow = (sp[0] + fx * 18 * SCALE, sp[1] + fy * 18 * SCALE)
    stern_l = (sp[0] - fx * 15 * SCALE + px_n * 7.5 * SCALE, sp[1] - fy * 15 * SCALE + py_n * 7.5 * SCALE)
    stern_r = (sp[0] - fx * 15 * SCALE - px_n * 7.5 * SCALE, sp[1] - fy * 15 * SCALE - py_n * 7.5 * SCALE)
    mid_l = (sp[0] + fx * 3 * SCALE + px_n * 7.5 * SCALE, sp[1] + fy * 3 * SCALE + py_n * 7.5 * SCALE)
    mid_r = (sp[0] + fx * 3 * SCALE - px_n * 7.5 * SCALE, sp[1] + fy * 3 * SCALE - py_n * 7.5 * SCALE)
    _poly(d, [bow, mid_r, stern_r, stern_l, mid_l], fill=(248, 252, 255, 255), outline=(22, 125, 141, 255), width=max(2, SCALE))
    # Cabin + sensor mast on ship
    cab = (sp[0] - fx * 4 * SCALE, sp[1] - fy * 4 * SCALE - 5 * SCALE)
    d.rectangle((cab[0] - 6 * SCALE, cab[1] - 4 * SCALE, cab[0] + 6 * SCALE, cab[1] + 4 * SCALE), fill=(255, 138, 92, 255), outline=(255, 255, 255, 255), width=SCALE)
    d.line([cab, (cab[0], cab[1] - 11 * SCALE)], fill=(255, 255, 255, 255), width=max(2, SCALE))
    d.ellipse((cab[0] - 2.5 * SCALE, cab[1] - 13 * SCALE, cab[0] + 2.5 * SCALE, cab[1] - 8 * SCALE), fill=(116, 213, 232, 255))

    # Crisp golden outer perimeter of the surface cell on top of sea/waves
    _poly(d, [p_top, p_right, p_bot, p_left], fill=None, outline=(255, 209, 102, 245), width=2 * SCALE)

    return Image.alpha_composite(img, ov)


def _draw_stage_2_balloon(img_s1: Image.Image, t: float) -> Image.Image:
    """Layer 2 (`z=82`): Translucent cyan slab, drifting clouds, and continuously rising weather balloon."""
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    # Vertical corner dashed guides from z=0 -> z=Z_MID
    for u, v, col in [(-1, -1, (133, 163, 189, 170)), (-1, 1, (116, 213, 232, 210)), (1, -1, (116, 213, 232, 210)), (1, 1, (255, 209, 102, 235))]:
        _draw_dashed_line(d, iso3d(u, v, 0), iso3d(u, v, Z_MID), fill=col, width=max(2, SCALE))

    # Mid-troposphere translucent grid plane
    pts_mid = [iso3d(-1, -1, Z_MID), iso3d(1, -1, Z_MID), iso3d(1, 1, Z_MID), iso3d(-1, 1, Z_MID)]
    _poly(d, pts_mid, fill=(22, 125, 141, 68), outline=(116, 213, 232, 225), width=2 * SCALE)
    for k in (-0.33, 0.33):
        d.line([iso3d(k, -1.0, Z_MID), iso3d(k, 1.0, Z_MID)], fill=(116, 213, 232, 95), width=SCALE)
        d.line([iso3d(-1.0, k, Z_MID), iso3d(1.0, k, Z_MID)], fill=(116, 213, 232, 95), width=SCALE)

    # Soft drifting clouds inside mid-troposphere
    for cu0, cv0, sc in [(-0.48, -0.35, 1.0), (0.35, 0.25, 0.85)]:
        cu = ((cu0 + 0.9 + t * 0.65) % 1.55) - 0.78
        cp = iso3d(cu, cv0, Z_MID + 6 * SCALE)
        for ox, oy, rx, ry in [(-14, 2, 14, 9), (0, -3, 18, 11), (14, 2, 13, 9)]:
            d.ellipse((cp[0] + (ox - rx) * sc * SCALE, cp[1] + (oy - ry) * sc * SCALE, cp[0] + (ox + rx) * sc * SCALE, cp[1] + (oy + ry) * sc * SCALE), fill=(225, 245, 255, 145))

    # Ascending Weather Balloon (`z = 22 -> 125`, smooth fade-in/out wrap for seamless loop)
    bu = 0.08 + 0.14 * math.sin(2.0 * math.pi * t)
    bv = 0.22 + 0.08 * math.cos(2.0 * math.pi * t)
    bz = (18.0 + 104.0 * t) * SCALE
    fade = min(1.0, t / 0.12, (1.0 - t) / 0.12)
    alpha_b = max(45, int(255 * fade))

    bp = iso3d(bu, bv, bz)
    target_pt = iso3d(bu, bv, 0.0)
    # Downward dashed radio telemetry beam onto surface
    _draw_dashed_line(d, (bp[0], bp[1] + 22 * SCALE), target_pt, fill=(116, 213, 232, int(210 * fade)), width=max(2, SCALE), dash_len=8 * SCALE, gap_len=7 * SCALE)
    d.ellipse((target_pt[0] - 5 * SCALE, target_pt[1] - 3 * SCALE, target_pt[0] + 5 * SCALE, target_pt[1] + 3 * SCALE), fill=(116, 213, 232, alpha_b))

    # Tether + yellow radiosonde box + coral/white striped balloon
    box_pt = (bp[0], bp[1] + 20 * SCALE)
    d.line([bp, box_pt], fill=(220, 240, 255, alpha_b), width=max(2, SCALE))
    d.rectangle((box_pt[0] - 4 * SCALE, box_pt[1] - 3 * SCALE, box_pt[0] + 4 * SCALE, box_pt[1] + 4 * SCALE), fill=(255, 209, 102, alpha_b))
    br = 13.0 * SCALE
    d.ellipse((bp[0] - br, bp[1] - br, bp[0] + br, bp[1] + br), fill=(250, 252, 255, alpha_b), outline=(255, 138, 92, alpha_b), width=2 * SCALE)
    d.chord((bp[0] - br * 0.55, bp[1] - br, bp[0] + br * 0.55, bp[1] + br), 270, 90, fill=(255, 138, 92, int(alpha_b * 0.85)))

    return Image.alpha_composite(img_s1, ov)


def _draw_stage_3_plane(img_s2: Image.Image, t: float) -> Image.Image:
    """Layer 3 (`z=164`): Upper-troposphere grid + swept-wing aircraft flying across with contrail + scan rays."""
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    for u, v, col in [(-1, -1, (133, 163, 189, 170)), (-1, 1, (188, 231, 245, 210)), (1, -1, (188, 231, 245, 210)), (1, 1, (255, 209, 102, 235))]:
        _draw_dashed_line(d, iso3d(u, v, Z_MID), iso3d(u, v, Z_UPPER), fill=col, width=max(2, SCALE))

    pts_up = [iso3d(-1, -1, Z_UPPER), iso3d(1, -1, Z_UPPER), iso3d(1, 1, Z_UPPER), iso3d(-1, 1, Z_UPPER)]
    _poly(d, pts_up, fill=(116, 213, 232, 54), outline=(188, 231, 245, 230), width=2 * SCALE)
    for k in (-0.33, 0.33):
        d.line([iso3d(k, -1.0, Z_UPPER), iso3d(k, 1.0, Z_UPPER)], fill=(188, 231, 245, 95), width=SCALE)
        d.line([iso3d(-1.0, k, Z_UPPER), iso3d(1.0, k, Z_UPPER)], fill=(188, 231, 245, 95), width=SCALE)

    # Airplane flying diagonally from upper-right (u=0.92, v=-0.76) -> lower-left (u=-0.92, v=0.68) at z=Z_UPPER+12
    def plane_uv(tau: float) -> tuple[float, float]:
        return 0.92 - 1.84 * tau, -0.76 + 1.44 * tau

    fade_p = min(1.0, t / 0.14, (1.0 - t) / 0.14)
    ap = max(0, int(255 * fade_p))
    if ap > 15:
        pu, pv = plane_uv(t)
        pp = iso3d(pu, pv, Z_UPPER + 14 * SCALE)

        # Trailing contrail segments
        for s_idx in range(1, 9):
            tau_prev = t - s_idx * 0.022
            if tau_prev < 0.0:
                continue
            cu, cv = plane_uv(tau_prev)
            cp = iso3d(cu, cv, Z_UPPER + 14 * SCALE)
            cu0, cv0 = plane_uv(max(0.0, tau_prev + 0.022))
            cp0 = iso3d(cu0, cv0, Z_UPPER + 14 * SCALE)
            ca = int(ap * (1.0 - s_idx / 9.5) * 0.7)
            d.line([cp0, cp], fill=(235, 248, 255, ca), width=2 * SCALE)

        # Downward measurement scan beam from airplane to Upper layer & Mid layer
        g_pt = iso3d(pu, pv, Z_UPPER)
        _draw_dashed_line(d, pp, g_pt, fill=(116, 213, 232, int(ap * 0.9)), width=max(2, SCALE), dash_len=7 * SCALE, gap_len=5 * SCALE)
        d.ellipse((g_pt[0] - 5 * SCALE, g_pt[1] - 3 * SCALE, g_pt[0] + 5 * SCALE, g_pt[1] + 3 * SCALE), fill=(255, 209, 102, ap))

        # Oriented swept-wing jet silhouette
        pu2, pv2 = plane_uv(min(1.0, t + 0.02))
        pp2 = iso3d(pu2, pv2, Z_UPPER + 14 * SCALE)
        dx, dy = pp2[0] - pp[0], pp2[1] - pp[1]
        dl = max(1e-3, math.hypot(dx, dy))
        fx, fy = dx / dl, dy / dl
        nx, ny = -fy, fx

        nose = (pp[0] + fx * 19 * SCALE, pp[1] + fy * 19 * SCALE)
        tail = (pp[0] - fx * 17 * SCALE, pp[1] - fy * 17 * SCALE)
        wing_l = (pp[0] - fx * 4 * SCALE + nx * 18 * SCALE, pp[1] - fy * 4 * SCALE + ny * 18 * SCALE)
        wing_r = (pp[0] - fx * 4 * SCALE - nx * 18 * SCALE, pp[1] - fy * 4 * SCALE - ny * 18 * SCALE)
        stab_l = (pp[0] - fx * 15 * SCALE + nx * 8 * SCALE, pp[1] - fy * 15 * SCALE + ny * 8 * SCALE)
        stab_r = (pp[0] - fx * 15 * SCALE - nx * 8 * SCALE, pp[1] - fy * 15 * SCALE - ny * 8 * SCALE)
        d.line([wing_l, (pp[0] + fx * 3 * SCALE, pp[1] + fy * 3 * SCALE), wing_r], fill=(245, 250, 255, ap), width=4 * SCALE)
        d.line([stab_l, (pp[0] - fx * 12 * SCALE, pp[1] - fy * 12 * SCALE), stab_r], fill=(188, 231, 245, ap), width=3 * SCALE)
        d.line([tail, nose], fill=(255, 255, 255, ap), width=4 * SCALE)
        d.ellipse((pp[0] - 3 * SCALE, pp[1] - 3 * SCALE, pp[0] + 3 * SCALE, pp[1] + 3 * SCALE), fill=(255, 138, 92, ap))

    return Image.alpha_composite(img_s2, ov)


def _draw_stage_4_satellite(img_s3: Image.Image, t: float) -> Image.Image:
    """Layer 4 (`z=242`): Top boundary slab + orbiting satellite projecting a live sweeping scan cone."""
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    for u, v, col in [(-1, -1, (133, 163, 189, 170)), (-1, 1, (255, 255, 255, 195)), (1, -1, (255, 255, 255, 195)), (1, 1, (255, 209, 102, 235))]:
        _draw_dashed_line(d, iso3d(u, v, Z_UPPER), iso3d(u, v, Z_TOP), fill=col, width=max(2, SCALE))

    pts_top = [iso3d(-1, -1, Z_TOP), iso3d(1, -1, Z_TOP), iso3d(1, 1, Z_TOP), iso3d(-1, 1, Z_TOP)]
    _poly(d, pts_top, fill=(188, 231, 245, 44), outline=(255, 255, 255, 235), width=2 * SCALE)
    for k in (-0.33, 0.33):
        d.line([iso3d(k, -1.0, Z_TOP), iso3d(k, 1.0, Z_TOP)], fill=(255, 255, 255, 85), width=SCALE)
        d.line([iso3d(-1.0, k, Z_TOP), iso3d(1.0, k, Z_TOP)], fill=(255, 255, 255, 85), width=SCALE)

    # Orbiting Satellite smoothly gliding back-left -> front-right (`u = -0.68..+0.68`, sinusoidal orbit)
    su = -0.62 * math.cos(2.0 * math.pi * t)
    sv = -0.35 + 0.18 * math.sin(2.0 * math.pi * t)
    sat_p = iso3d(su, sv, Z_TOP + 22 * SCALE)

    # Live scanning beam cone sweeping over surface cell (`z=0`)
    scan_u = su * 0.90
    scan_v = sv + 0.25
    fp_pts = [
        iso3d(scan_u - 0.24, scan_v - 0.16, 2 * SCALE),
        iso3d(scan_u + 0.24, scan_v - 0.16, 2 * SCALE),
        iso3d(scan_u + 0.24, scan_v + 0.16, 2 * SCALE),
        iso3d(scan_u - 0.24, scan_v + 0.16, 2 * SCALE),
    ]
    d.polygon([sat_p, fp_pts[3], fp_pts[2]], fill=(255, 209, 102, 42))
    d.polygon([sat_p, fp_pts[0], fp_pts[1]], fill=(116, 213, 232, 28))
    _poly(d, fp_pts, fill=(255, 209, 102, 55), outline=(255, 209, 102, 200), width=max(2, SCALE))
    d.line([sat_p, fp_pts[2]], fill=(255, 209, 102, 130), width=SCALE)
    d.line([sat_p, fp_pts[3]], fill=(255, 209, 102, 130), width=SCALE)

    # Detailed 3D Satellite body + dual solar wing arrays
    sx, sy = sat_p
    _poly(
        d,
        [(sx - 28 * SCALE, sy - 6 * SCALE), (sx - 10 * SCALE, sy - 11 * SCALE), (sx - 8 * SCALE, sy - 1 * SCALE), (sx - 26 * SCALE, sy + 4 * SCALE)],
        fill=(32, 148, 184, 255),
        outline=(188, 231, 245, 255),
        width=max(2, SCALE),
    )
    _poly(
        d,
        [(sx + 10 * SCALE, sy - 16 * SCALE), (sx + 28 * SCALE, sy - 21 * SCALE), (sx + 30 * SCALE, sy - 11 * SCALE), (sx + 12 * SCALE, sy - 6 * SCALE)],
        fill=(32, 148, 184, 255),
        outline=(188, 231, 245, 255),
        width=max(2, SCALE),
    )
    d.rectangle((sx - 9 * SCALE, sy - 11 * SCALE, sx + 9 * SCALE, sy + 2 * SCALE), fill=(235, 242, 250, 255), outline=(255, 209, 102, 255), width=max(2, SCALE))
    d.ellipse((sx - 3.5 * SCALE, sy + 1 * SCALE, sx + 3.5 * SCALE, sy + 7 * SCALE), fill=(255, 209, 102, 255))

    return Image.alpha_composite(img_s3, ov)


def _finalize_p_frame(rgba: Image.Image) -> Image.Image:
    """Downsample 2x supersampled frame to 680x460 and convert cleanly to adaptive P mode."""
    small = rgba.resize((OUT_W, OUT_H), resample=Image.Resampling.LANCZOS).convert("RGB")
    return small.convert("P", palette=Image.Palette.ADAPTIVE, colors=160)


def generate_diorama_gifs(out_dir: Path, n_frames: int = 48) -> dict[str, Path]:
    """Generate the 4 progressive 3D animated diorama GIFs (bottom-to-top) and sample preview PNGs."""
    out_dir.mkdir(parents=True, exist_ok=True)
    base_img = Image.new("RGBA", (W, H), BG_RGBA)

    f1: list[Image.Image] = []
    f2: list[Image.Image] = []
    f3: list[Image.Image] = []
    f4: list[Image.Image] = []

    sample_0: Image.Image | None = None
    sample_24: Image.Image | None = None

    for k in range(n_frames):
        t = k / n_frames
        im1 = _draw_stage_1_surface(base_img, t)
        im2 = _draw_stage_2_balloon(im1, t)
        im3 = _draw_stage_3_plane(im2, t)
        im4 = _draw_stage_4_satellite(im3, t)

        f1.append(_finalize_p_frame(im1))
        f2.append(_finalize_p_frame(im2))
        f3.append(_finalize_p_frame(im3))
        f4.append(_finalize_p_frame(im4))

        if k == 0:
            sample_0 = im4.resize((OUT_W, OUT_H), resample=Image.Resampling.LANCZOS).convert("RGB")
        elif k == n_frames // 2:
            sample_24 = im4.resize((OUT_W, OUT_H), resample=Image.Resampling.LANCZOS).convert("RGB")

    paths = {
        "s9_diorama_1_surface.gif": out_dir / "s9_diorama_1_surface.gif",
        "s9_diorama_2_balloon.gif": out_dir / "s9_diorama_2_balloon.gif",
        "s9_diorama_3_plane.gif": out_dir / "s9_diorama_3_plane.gif",
        "s9_diorama_4_satellite.gif": out_dir / "s9_diorama_4_satellite.gif",
    }
    for key, flist in [
        ("s9_diorama_1_surface.gif", f1),
        ("s9_diorama_2_balloon.gif", f2),
        ("s9_diorama_3_plane.gif", f3),
        ("s9_diorama_4_satellite.gif", f4),
    ]:
        flist[0].save(
            paths[key],
            save_all=True,
            append_images=flist[1:],
            duration=55,
            loop=0,
            optimize=True,
            disposal=2,
        )

    preview_dir = out_dir / "diorama_previews"
    preview_dir.mkdir(parents=True, exist_ok=True)
    if sample_0 is not None:
        sample_0.save(preview_dir / "diorama_frame_00.png")
    if sample_24 is not None:
        sample_24.save(preview_dir / "diorama_frame_24.png")

    return paths
