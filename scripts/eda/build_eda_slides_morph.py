"""Build the 16-slide cinematic Morph + PowerPoint Animation deck (`GlobalAirBench_EDA_v4_ERA5_Morph.pptx`).

Builds the 8-slide streamlined v5 EDA deck directly in memory from `global_air_quality_v5.parquet`,
inserts 8 dark-stage cinematic slides (Slides 3..10) right after Slide 2:
  Slide 3: Earth makes one clockwise turn, revealing all 456 OpenAQ positions at the center line, then stops on Europe.
  Slide 4: Morph globe left -> hide callout -> what real OpenAQ stations measure (6 cols: station_id, lat, lon, datetime_utc, pm25, pm10)
  Slide 5: Morph dotted globe to center, then wrap the ERA5 mesh while the globe turns.
  Slide 6: Introduce 10 ERA5 variables with one animated globe illustration per click.
  Slide 7: Morph into the high-resolution globe and frame the Warsaw grid cell (52.25°N, 21.00°E).
  Slide 8: Reveal the atmospheric layers in four clicks, from the surface upwards.
  Slide 9: Living instrument animation — 5 sensors fly/glide in, stop at altitude, and shoot directional beams onto points in the 3D column
  Slide 10: Morph 5 sensor badges & cell into 4D-Var synthesis & final 1-row output record

Remaining streamlined v5 slides (formerly 3..8) become Slides 11..16 (`11 / 16` .. `16 / 16`).
"""

from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import sys
from copy import copy
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np
import pyarrow.parquet as pq
from lxml import etree
from PIL import Image, ImageChops, ImageDraw
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import build_eda_slides as bes  # noqa: E402
from embed_era5_motion import embed_era5_motion  # noqa: E402
from embed_warsaw_tilt_frames import embed_warsaw_tilt_frames  # noqa: E402
import render_era5_diorama as red  # noqa: E402
import render_warsaw_approach as warsaw  # noqa: E402
import render_warsaw_cell_tilt as cell_tilt  # noqa: E402

TOTAL_SLIDES_OUT = 16
bes.TOTAL_SLIDES = TOTAL_SLIDES_OUT

OUT_PPTX = bes.BUILD_DIR / "GlobalAirBench_EDA_v4_ERA5_Morph.pptx"
GEOJSON_PATH = bes.SOURCE_ASSETS_DIR / "world_countries_110m.geojson"
ICONS_DIR = bes.BUILD_DIR / "media"
PLACEMENTS_JSON = ICONS_DIR / "icon_placements.json"
ANIMATIONS_JSON = ICONS_DIR / "animations.json"
PS1_SCRIPT = SCRIPT_DIR / "apply_morph_and_icons.ps1"

# Standard colors & dark cosmic stage palette
C_WHITE = bes.C_WHITE
C_NAVY = bes.C_NAVY
C_TEAL = bes.C_TEAL
C_TEAL_LIGHT = bes.C_TEAL_LIGHT

C_DARK_BG = RGBColor(17, 32, 49)         # #112031
C_CARD_DARK = RGBColor(25, 45, 69)       # #192D45
C_CARD_DARK_ALT = RGBColor(32, 57, 86)   # #203956
C_CARD_HIGHLIGHT = RGBColor(21, 61, 79)  # #153D4F
C_BORDER_DARK = RGBColor(46, 82, 118)    # #2E5276
C_SUB_LIGHT = RGBColor(183, 207, 224)    # #B7CFE0
C_MUTED_LIGHT = RGBColor(133, 163, 189)  # #85A3BD
C_CORAL = RGBColor(255, 138, 92)         # #FF8A5C
C_GOLD = RGBColor(255, 209, 102)         # #FFD166
C_ICE = RGBColor(188, 231, 245)          # #BCE7F5

# PowerPoint COM Animation Constants (verified via Microsoft.Office.Interop.PowerPoint)
ANIM_APPEAR = 1
ANIM_FLY = 2
ANIM_FADE = 10
ANIM_WIPE = 22
ANIM_ZOOM = 23
ANIM_FLOAT = 30

TRIG_CLICK = 1
TRIG_WITH_PREV = 2

DIR_UP = 1
DIR_RIGHT = 2
DIR_DOWN = 3
DIR_LEFT = 4
DIR_BOTTOM = 11
DIR_TOP_LEFT = 12

# Shared 3D globe geometry centered on Europe / Warsaw, Poland
GLOBE_IMG_PX = 480
GLOBE_CX = 240.0
GLOBE_CY = 240.0
GLOBE_R = 212.0
GLOBE_TILT_DEG = 35.0    # Tilts Northern Hemisphere forward so Europe sits prominently front-center
GLOBE_LON0_DEG = 16.0    # Central Europe longitude
SLIDE3_FRAME_MS = 50
SLIDE3_SPIN_MS = 12_800
SLIDE3_HANDOFF_MS = SLIDE3_SPIN_MS + 250
SLIDE5_FRAME_MS = 40
SLIDE5_HANDOFF_MS = 7_800
SLIDE7_MORPH_MS = 1_070
SLIDE7_GLOBE_SIZE = 14.5
SLIDE7_REVEAL_DELAY = 6.58
SLIDE7_TITLE_DELAY = 6.65
SLIDE7_SECTION = "03 · Ô LƯỚI ERA5"
SLIDE7_TITLE = "Ô lưới ERA5 tại Warsaw"
SLIDE3_CAPTION = "457 trạm quan trắc OpenAQ tại 456 vị trí"
SLIDE3_NOTES = (
    "Mỗi chấm đánh dấu một vị trí quan trắc trong bộ dữ liệu OpenAQ. "
    "Hai trạm ở Quito dùng chung một tọa độ.\n"
    "Trạm Warsaw, Ba Lan, là một ví dụ về phép đo trực tiếp tại mặt đất."
)
SLIDE5_CAPTION = "Lưới khí tượng ERA5 phủ toàn cầu"
SLIDE5_NOTES = (
    "ERA5 cung cấp các biến khí tượng trên lưới vĩ độ và kinh độ.\n"
    "Vị trí trạm Warsaw minh họa cách đối chiếu tọa độ trạm với lưới ERA5."
)

FOCUS_LAT, FOCUS_LON = warsaw.STATION_LAT, warsaw.STATION_LON
CELL_LAT_MIN, CELL_LAT_MAX = 51.0, 54.0
CELL_LON_MIN, CELL_LON_MAX = 19.5, 22.5
CELL_CENTER_LAT = 52.5
CELL_CENTER_LON = 21.0


# ---------------------------------------------------------------------------
# Globe Math & Station Loading
# ---------------------------------------------------------------------------
def _build_land_mask(width: int = 1440, height: int = 720) -> np.ndarray:
    """Rasterize world country polygons onto an equirectangular boolean mask."""
    if not GEOJSON_PATH.exists():
        raise FileNotFoundError(f"Missing GeoJSON at {GEOJSON_PATH}")
    data = json.loads(GEOJSON_PATH.read_text(encoding="utf-8"))
    img = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(img)

    def _draw_ring(ring: list[list[float]]) -> None:
        if len(ring) < 3:
            return
        pts = [((lon + 180.0) / 360.0 * width, (90.0 - lat) / 180.0 * height) for lon, lat in ring]
        draw.polygon(pts, fill=255)

    for feat in data.get("features", []):
        geom = feat.get("geometry") or {}
        gtype = geom.get("type")
        coords = geom.get("coordinates", [])
        if gtype == "Polygon" and coords:
            _draw_ring(coords[0])
        elif gtype == "MultiPolygon":
            for poly in coords:
                if poly:
                    _draw_ring(poly[0])
    return np.asarray(img) > 127


def _project_sphere_point(lat_deg: float, lon_deg: float, lon0_deg: float = GLOBE_LON0_DEG,
                          tilt_deg: float = GLOBE_TILT_DEG) -> tuple[float, float, float]:
    """Project a geographic coordinate onto the visible globe."""
    lat = math.radians(lat_deg)
    dlon = math.radians(lon_deg - lon0_deg)
    xe = math.cos(lat) * math.sin(dlon)
    ye = math.sin(lat)
    ze = math.cos(lat) * math.cos(dlon)

    tilt = math.radians(tilt_deg)
    ct, st = math.cos(tilt), math.sin(tilt)
    xc = xe
    yc = ye * ct - ze * st
    zc = ye * st + ze * ct
    return GLOBE_CX + GLOBE_R * xc, GLOBE_CY - GLOBE_R * yc, zc


def _load_unique_stations() -> list[tuple[float, float]]:
    """Load exact measurement coordinates, collapsing stations at the same location."""
    fields = ["latitude", "longitude"]
    points = pq.read_table(bes.PARQUET_PATH, columns=fields).group_by(fields).aggregate([])
    return sorted(zip(points["latitude"].to_pylist(), points["longitude"].to_pylist()))


def _precompute_sphere_arrays(size: int = GLOBE_IMG_PX) -> dict[str, np.ndarray]:
    """Precompute 3D sphere shading, latitude, relative longitude, and anti-aliased edge masks."""
    mask_width = 1440 if size == GLOBE_IMG_PX else size * 4
    mask = _build_land_mask(mask_width, mask_width // 2)
    mh, mw = mask.shape

    dtype = np.float64 if size == GLOBE_IMG_PX else np.float32
    y_idx, x_idx = np.mgrid[0:size, 0:size].astype(dtype)
    radius = GLOBE_R * size / GLOBE_IMG_PX
    nx = (x_idx + 0.5 - size / 2) / radius
    ny = -(y_idx + 0.5 - size / 2) / radius
    r2 = nx * nx + ny * ny

    inside = r2 <= 1.0
    nz = np.zeros_like(r2)
    nz[inside] = np.sqrt(1.0 - r2[inside])

    tilt = math.radians(GLOBE_TILT_DEG)
    ct, st = math.cos(tilt), math.sin(tilt)
    xe = nx
    ye = ny * ct + nz * st
    ze = -ny * st + nz * ct

    lat_deg = np.degrees(np.arcsin(np.clip(ye, -1.0, 1.0)))
    dlon_deg = np.degrees(np.arctan2(xe, ze))

    lx, ly, lz = -0.38, 0.34, 0.86
    lnorm = math.sqrt(lx * lx + ly * ly + lz * lz)
    diff = np.clip(nx * (lx / lnorm) + ny * (ly / lnorm) + nz * (lz / lnorm), 0.0, 1.0)
    shade = 0.36 + 0.64 * diff

    rim = np.clip(1.0 - nz, 0.0, 1.0) ** 3.0
    r_px = np.sqrt(r2) * GLOBE_R
    alpha = np.clip((GLOBE_R + 0.8 - r_px) / 1.6, 0.0, 1.0)
    halo = np.clip(1.0 - np.abs(r_px - GLOBE_R) / 7.5, 0.0, 1.0) * (~inside) * 0.55

    rim_rgb = np.array([116.0, 213.0, 232.0])
    bg_rgb = np.array([17.0, 32.0, 49.0])
    base_canvas = np.empty((size, size, 3), dtype=np.float32)
    base_canvas[:, :, :] = bg_rgb[None, None, :]
    halo_3 = halo[:, :, None]
    base_canvas = base_canvas * (1.0 - halo_3) + rim_rgb[None, None, :] * halo_3

    lat_in = lat_deg[inside]
    my = np.clip(((90.0 - lat_in) / 180.0 * mh).astype(np.int32), 0, mh - 1)
    cos_lat_in = np.maximum(np.cos(np.radians(lat_in)), 0.18)

    return {
        "mask": mask,
        "mh": mh,
        "mw": mw,
        "inside": inside,
        "lat_in": lat_in,
        "cos_lat_in": cos_lat_in,
        "camera_coords": (nx[inside], ny[inside], nz[inside]),
        "dlon_in": dlon_deg[inside],
        "my": my,
        "shade_in": shade[inside][:, None],
        "rim_in": rim[inside][:, None],
        "alpha_in": alpha[inside][:, None],
        "alpha": alpha,
        "halo": halo,
        "base_canvas": base_canvas,
    }


def _render_base_earth_rgb(sp: dict, lon0_deg: float, tilt_deg: float = GLOBE_TILT_DEG) -> np.ndarray:
    """Render 3D shaded Earth RGB buffer at central longitude `lon0_deg` (natural polar continents, no oval cap)."""
    ocean_rgb = np.array([18.0, 56.0, 86.0])
    land_rgb = np.array([58.0, 158.0, 144.0])
    rim_rgb = np.array([116.0, 213.0, 232.0])

    dlon, my = sp["dlon_in"], sp["my"]
    if tilt_deg != GLOBE_TILT_DEG:
        nx, ny, nz = sp["camera_coords"]
        tilt = math.radians(tilt_deg)
        ct, st = math.cos(tilt), math.sin(tilt)
        latitude = np.degrees(np.arcsin(np.clip(ny * ct + nz * st, -1.0, 1.0)))
        dlon = np.degrees(np.arctan2(nx, -ny * st + nz * ct))
        my = np.clip(((90.0 - latitude) / 180.0 * sp["mh"]).astype(np.int32), 0, sp["mh"] - 1)
    lon_pos = (dlon + lon0_deg + 180.0) % 360.0
    mx = np.clip((lon_pos / 360.0 * sp["mw"]).astype(np.int32), 0, sp["mw"] - 1)
    is_land = sp["mask"][my, mx][:, None]

    albedo = np.where(is_land, land_rgb, ocean_rgb)
    lit = np.clip(albedo * sp["shade_in"] + rim_rgb * (0.42 * sp["rim_in"]), 0.0, 255.0)
    return lit


def _draw_station_dot(draw, px: float, py: float, opacity: float, halo_radius: float = 5.8, scale: float = 1) -> None:
    for radius, color in ((halo_radius, (255, 138, 92, 115)), (3.2, (255, 138, 92, 235)), (1.5, (255, 245, 210, 255))):
        r = radius * scale
        draw.ellipse((px - r, py - r, px + r, py + r), fill=(*color[:3], round(color[3] * opacity)))


def _draw_stations_on_rgba(
    rgba_img: Image.Image,
    stations: list[tuple[float, float, float]],
    lon0_deg: float,
    reveal_progress: float = 1.0,
    highlight_warsaw: bool = True,
) -> Image.Image:
    """Composite station dots (progressively revealed when `reveal_progress < 1.0`) onto RGBA globe."""
    scale = rgba_img.width / GLOBE_IMG_PX
    overlay = Image.new("RGBA", rgba_img.size)
    odraw = ImageDraw.Draw(overlay)

    for slat, slon, r_frac in stations:
        if r_frac > reveal_progress:
            continue
        px, py, pz = _project_sphere_point(slat, slon, lon0_deg)
        if pz <= 0.06:
            continue
        just_appeared = (reveal_progress - r_frac) < 0.06 and reveal_progress < 1.0
        halo_r = 8.5 if just_appeared else 5.8
        _draw_station_dot(odraw, px * scale, py * scale, 1.0, halo_r, scale)

    if highlight_warsaw and reveal_progress >= 0.99:
        wx, wy, wz = _project_sphere_point(FOCUS_LAT, FOCUS_LON, lon0_deg)
        if wz > 0.06:
            wx, wy = wx * scale, wy * scale
            outer, inner = 8.5 * scale, 4.5 * scale
            odraw.ellipse((wx - outer, wy - outer, wx + outer, wy + outer), fill=(255, 209, 102, 135))
            odraw.ellipse((wx - inner, wy - inner, wx + inner, wy + inner), fill=(255, 209, 102, 255), outline=(255, 255, 255, 255), width=round(scale))

    return Image.alpha_composite(rgba_img, overlay)


# ---------------------------------------------------------------------------
# Step 1 Generators: 360-Reveal GIF, Grid-Wrap+Spin GIF, Single Cell & Guides
# ---------------------------------------------------------------------------
def _slide3_camera(u: float) -> tuple[float, float]:
    """Ramp up from rest, cruise, then ramp down to rest at the initial meridian."""
    ramp = 0.20

    def ramp_distance(t: float) -> float:
        ratio = t / ramp
        return ramp * (ratio**3 - 0.5 * ratio**4)

    if u < ramp:
        distance = ramp_distance(u)
    elif u > 1 - ramp:
        distance = 1 - ramp - ramp_distance(1 - u)
    else:
        distance = u - ramp / 2
    lon0 = (GLOBE_LON0_DEG + 360 * distance / (1 - ramp)) % 360
    # Expose the southernmost sites before returning to the Warsaw view.
    tilt = GLOBE_TILT_DEG - 12 * math.sin(math.pi * u) ** 2
    return lon0, tilt


def _slide3_reveal_frames(positions: np.ndarray) -> np.ndarray:
    """Find each visible right-to-left crossing of the on-screen center line."""
    horizontal = positions[:, :, 0] - GLOBE_CX
    visible = positions[:, :, 2] > 0.06
    crosses = (horizontal[:-1] > 0) & (horizontal[1:] <= 0) & visible[1:]
    at_center = np.isclose(horizontal[0], 0) & visible[0]
    crossings = np.vstack((at_center, crosses))
    if not crossings.any(axis=0).all():
        raise ValueError("Every station position must cross the visible center line")
    return crossings.argmax(axis=0)


def generate_slide3_reveal_gif_and_png(sp: dict, stations_raw: list[tuple[float, float]], gif_path: Path, png_path: Path) -> None:
    """Render one slow pass with station dots locked to their real positions."""
    frame_count = SLIDE3_SPIN_MS // SLIDE3_FRAME_MS
    views = [_slide3_camera(k / (frame_count - 1)) for k in range(frame_count)]
    positions = np.array([
        [_project_sphere_point(lat, lon, lon0, tilt) for lat, lon in stations_raw]
        for lon0, tilt in views
    ])
    starts = _slide3_reveal_frames(positions)
    inside, alpha_in = sp["inside"], sp["alpha_in"]
    globe_mask = Image.fromarray((sp["alpha"] * 255).astype(np.uint8))
    frames = []
    for k, ((lon0, tilt), projected) in enumerate(zip(views, positions)):
        frame_rgb = sp["base_canvas"].copy()
        frame_rgb[inside] = frame_rgb[inside] * (1.0 - alpha_in) + _render_base_earth_rgb(sp, lon0, tilt) * alpha_in
        sky = Image.fromarray(np.clip(frame_rgb, 0, 255).astype(np.uint8)).convert("RGBA")
        overlay = Image.new("RGBA", sky.size)
        draw = ImageDraw.Draw(overlay)
        for index in np.flatnonzero((starts <= k) & (projected[:, 2] > 0.06)):
            px, py, _ = projected[index]
            age = k - starts[index]
            _draw_station_dot(draw, px, py, 1.0, halo_radius=5.8 + max(0, 5 - age))
        overlay.putalpha(ImageChops.multiply(overlay.getchannel("A"), globe_mask))
        rgb = Image.alpha_composite(sky, overlay).convert("RGB")
        frames.append(rgb.quantize(colors=192))

    frame_rgb = sp["base_canvas"].copy()
    frame_rgb[inside] = frame_rgb[inside] * (1.0 - alpha_in) + _render_base_earth_rgb(sp, GLOBE_LON0_DEG) * alpha_in
    still_base = Image.fromarray(np.clip(frame_rgb, 0, 255).astype(np.uint8)).convert("RGBA")
    still_base.putalpha(Image.fromarray((np.maximum(sp["alpha"], sp["halo"]) * 255).astype(np.uint8)))
    still = _draw_stations_on_rgba(still_base, [(lat, lon, 0.0) for lat, lon in stations_raw], GLOBE_LON0_DEG)
    still.save(png_path)
    backdrop = Image.new("RGBA", still.size, (17, 32, 49, 255))
    frames.append(Image.alpha_composite(backdrop, still).convert("RGB").quantize(colors=192))
    # Omit the GIF repeat extension. PowerPoint also hides this layer after the hold begins.
    durations = [SLIDE3_FRAME_MS] * frame_count + [1500]
    frames[0].save(gif_path, save_all=True, append_images=frames[1:], duration=durations, disposal=2)


def _render_era5_globe(sp: dict, stations, lon0: float, frontier: float, transparent: bool = False) -> Image.Image:
    """Render the grid on the part of the sphere already covered by the mesh."""
    inside = sp["inside"]
    lat_in = sp["lat_in"]
    cos_lat_in = sp["cos_lat_in"]
    dlon_in = sp["dlon_in"]
    alpha_in = sp["alpha_in"]
    base_canvas = sp["base_canvas"]

    cyan_line_rgb = np.array([116.0, 213.0, 232.0])
    fine_line_rgb = np.array([225.0, 245.0, 252.0])
    gold_fill_rgb = np.array([255.0, 168.0, 76.0])
    gold_edge_rgb = np.array([255.0, 232.0, 130.0])

    lit = _render_base_earth_rgb(sp, lon0)
    lon_geo = ((dlon_in + lon0 + 180.0) % 360.0) - 180.0
    dist_lat = np.abs(((lat_in + 1.5) % 3.0) - 1.5)
    dist_lon = np.abs((lon_geo % 3.0) - 1.5) * cos_lat_in
    wrapped = lat_in >= frontier
    fine = wrapped * np.clip((0.29 - np.minimum(dist_lat, dist_lon)) / 0.14, 0, 1)
    dist_lat15 = np.abs(((lat_in + 7.5) % 15.0) - 7.5)
    dist_lon15 = np.abs(((lon_geo - 1.5 + 7.5) % 15.0) - 7.5) * cos_lat_in
    major = wrapped * np.clip((0.36 - np.minimum(dist_lat15, dist_lon15)) / 0.18, 0, 1)
    scan = np.maximum(0.0, 1.0 - np.abs(lat_in - frontier) / 3.0) * (abs(frontier) < 90)
    for weight, color in ((fine * 0.40, fine_line_rgb), (major * 0.55, cyan_line_rgb), (scan * 0.65, cyan_line_rgb)):
        weight = weight[:, None]
        lit = lit * (1 - weight) + color * weight
    in_cell = wrapped & (np.abs(lat_in - CELL_CENTER_LAT) < 0.40) & (np.abs(lon_geo - CELL_CENTER_LON) < 0.40)
    lit = np.where(in_cell[:, None], lit * 0.38 + gold_fill_rgb * 0.28 + gold_edge_rgb * 0.34, lit)
    frame_rgb = base_canvas.copy()
    frame_rgb[inside] = frame_rgb[inside] * (1.0 - alpha_in) + lit * alpha_in
    base = Image.fromarray(np.clip(frame_rgb, 0, 255).astype(np.uint8)).convert("RGBA")
    if transparent:
        halo = np.maximum(sp["alpha"], sp["halo"])
        base.putalpha(Image.fromarray((halo * 255).astype(np.uint8)))
    return _draw_stations_on_rgba(base, stations, lon0)


def generate_slide5_wrap_spin_gif_and_png(sp: dict, stations_raw: list[tuple[float, float]], gif_path: Path, png_path: Path) -> None:
    """Start still, then roll the grid and Earth together, ending on a high-resolution Warsaw view."""
    stations = [(lat, lon, 0.0) for lat, lon in stations_raw]
    n_roll = 180
    frames = []
    for k in range(n_roll + 1):
        u = k / n_roll
        progress = u * u * (3.0 - 2.0 * u)
        lon0 = GLOBE_LON0_DEG - 360 * progress
        frontier = 92.0 - 184.0 * progress
        if k == n_roll:
            lon0 = GLOBE_LON0_DEG
        frame = _render_era5_globe(sp, stations, lon0, frontier).convert("RGB")
        frames.append(frame.quantize(colors=192))
    durations = [360] + [SLIDE5_FRAME_MS] * (len(frames) - 2) + [1_500]
    frames[0].save(gif_path, save_all=True, append_images=frames[1:], duration=durations, optimize=True, disposal=2)
    high_res = _precompute_sphere_arrays(1920)
    _render_era5_globe(high_res, stations, GLOBE_LON0_DEG, -92.0, transparent=True).save(png_path)


def _generate_single_slab_svg(
    out_path: Path,
    fill: str,
    fill_op: float,
    stroke: str,
    sub_stroke: str,
    has_base_lip: bool = False,
    has_center_dot: bool = False,
    sub_n: int = 4,
) -> Path:
    """Create a 460x280 isometric single-grid-cell diamond slab SVG."""
    w, h = 460, 280
    cx, cy, hw, hh = 230.0, 130.0, 190.0, 88.0

    def iso(u: float, v: float) -> tuple[float, float]:
        du, dv = u - 0.5, v - 0.5
        return cx + (du - dv) * hw, cy + (du + dv) * hh

    p_top, p_right, p_bot, p_left = iso(0, 0), iso(1, 0), iso(1, 1), iso(0, 1)
    elems: list[str] = []

    if has_base_lip:
        lip = 18.0
        elems.append(
            f'<polygon points="{p_left[0]:.1f},{p_left[1]:.1f} {p_bot[0]:.1f},{p_bot[1]:.1f} '
            f'{p_bot[0]:.1f},{p_bot[1]+lip:.1f} {p_left[0]:.1f},{p_left[1]+lip:.1f}" '
            f'fill="#3C3222" stroke="{stroke}" stroke-width="2.0" stroke-linejoin="round"/>'
        )
        elems.append(
            f'<polygon points="{p_bot[0]:.1f},{p_bot[1]:.1f} {p_right[0]:.1f},{p_right[1]:.1f} '
            f'{p_right[0]:.1f},{p_right[1]+lip:.1f} {p_bot[0]:.1f},{p_bot[1]+lip:.1f}" '
            f'fill="#292216" stroke="{stroke}" stroke-width="2.0" stroke-linejoin="round"/>'
        )

    pts = f"{p_top[0]:.1f},{p_top[1]:.1f} {p_right[0]:.1f},{p_right[1]:.1f} {p_bot[0]:.1f},{p_bot[1]:.1f} {p_left[0]:.1f},{p_left[1]:.1f}"
    elems.append(f'<polygon points="{pts}" fill="{fill}" fill-opacity="{fill_op}" stroke="{stroke}" stroke-width="3.2" stroke-linejoin="round"/>')

    for k in range(1, sub_n):
        t = k / sub_n
        a, b = iso(t, 0.0), iso(t, 1.0)
        elems.append(f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" stroke="{sub_stroke}" stroke-width="1.3" stroke-opacity="0.48"/>')
        c, d = iso(0.0, t), iso(1.0, t)
        elems.append(f'<line x1="{c[0]:.1f}" y1="{c[1]:.1f}" x2="{d[0]:.1f}" y2="{d[1]:.1f}" stroke="{sub_stroke}" stroke-width="1.3" stroke-opacity="0.48"/>')

    if has_center_dot:
        elems.append(f'<circle cx="{cx:.0f}" cy="{cy:.0f}" r="16" fill="#FFD166" fill-opacity="0.35"/>')
        elems.append(f'<circle cx="{cx:.0f}" cy="{cy:.0f}" r="8" fill="#FF8A5C" stroke="#FFF3C4" stroke-width="2.5"/>')

    svg = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">\n'
        + "\n".join(elems)
        + "\n</svg>\n"
    )
    out_path.write_text(svg, encoding="utf-8")
    return out_path


def generate_layer_column_guides_svg(out_path: Path, dy: float, svg_h: int) -> Path:
    """Create vertical dashed corner guides locking all 4 isometric slabs corner-to-corner."""
    w = 460
    corners = [
        (230.0, 42.0, "#85A3BD", 1.8),
        (40.0, 130.0, "#74D5E8", 2.2),
        (420.0, 130.0, "#74D5E8", 2.2),
        (230.0, 218.0, "#FFD166", 2.5),
    ]
    lines = [
        f'<polygon points="40,130 230,218 230,{218+dy:.1f} 40,{130+dy:.1f}" fill="#74D5E8" fill-opacity="0.07"/>',
        f'<polygon points="230,218 420,130 420,{130+dy:.1f} 230,{218+dy:.1f}" fill="#167D8D" fill-opacity="0.10"/>',
    ]
    for x, y, col, sw in corners:
        lines.append(f'<line x1="{x:.1f}" y1="{y:.1f}" x2="{x:.1f}" y2="{y+dy:.1f}" stroke="{col}" stroke-width="{sw}" stroke-dasharray="7 5" stroke-linecap="round"/>')

    svg = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {svg_h}" width="{w}" height="{svg_h}">\n'
        + "\n".join(lines)
        + "\n</svg>\n"
    )
    out_path.write_text(svg, encoding="utf-8")
    return out_path


def _svg_wrap(inner: str) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96">\n'
        f"{inner}\n"
        "</svg>\n"
    )


def generate_all_visual_assets() -> dict[str, Path]:
    """Generate dynamic Europe-centered Earth GIFs/PNGs, 3D slab SVGs, and icons."""
    ICONS_DIR.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}

    sp = _precompute_sphere_arrays()
    stations_raw = _load_unique_stations()

    paths["earth_reveal_360.gif"] = ICONS_DIR / "earth_reveal_360.gif"
    paths["earth_eu_dots.png"] = ICONS_DIR / "earth_eu_dots.png"
    generate_slide3_reveal_gif_and_png(sp, stations_raw, paths["earth_reveal_360.gif"], paths["earth_eu_dots.png"])

    paths["earth_era5_grid_wrap_spin.gif"] = ICONS_DIR / "earth_era5_grid_wrap_spin.gif"
    paths["earth_eu_grid.png"] = ICONS_DIR / "earth_eu_grid.png"
    generate_slide5_wrap_spin_gif_and_png(_precompute_sphere_arrays(640), stations_raw, paths["earth_era5_grid_wrap_spin.gif"], paths["earth_eu_grid.png"])
    approach_assets = (warsaw.PLAYBACK_ASSET, "warsaw_approach_still.jpg")
    if not all((ICONS_DIR / name).exists() for name in approach_assets):
        warsaw.render(
            ICONS_DIR, globe_position=slide7_globe_position(), globe_inches=SLIDE7_GLOBE_SIZE,
            asset_dir=bes.SOURCE_ASSETS_DIR,
        )
    paths.update({name: ICONS_DIR / name for name in approach_assets})
    cell_tilt.render(ICONS_DIR)
    paths[cell_tilt.ASSET] = ICONS_DIR / cell_tilt.ASSET

    # Golden-rimmed Warsaw grid cell matching the highlighted yellow cell on Earth
    paths["single_cell_flat.svg"] = _generate_single_slab_svg(
        ICONS_DIR / "single_cell_flat.svg",
        fill="#167D8D",
        fill_op=0.45,
        stroke="#FFD166",
        sub_stroke="#FFE89C",
        has_base_lip=True,
        has_center_dot=True,
        sub_n=4,
    )
    paths["layer_slab_mid.svg"] = _generate_single_slab_svg(
        ICONS_DIR / "layer_slab_mid.svg", fill="#167D8D", fill_op=0.28, stroke="#74D5E8", sub_stroke="#74D5E8"
    )
    paths["layer_slab_upper.svg"] = _generate_single_slab_svg(
        ICONS_DIR / "layer_slab_upper.svg", fill="#74D5E8", fill_op=0.24, stroke="#BCE7F5", sub_stroke="#BCE7F5"
    )
    paths["layer_slab_top.svg"] = _generate_single_slab_svg(
        ICONS_DIR / "layer_slab_top.svg", fill="#BCE7F5", fill_op=0.20, stroke="#FFFFFF", sub_stroke="#FFFFFF"
    )
    # Slide 8 vertical guides (span = 3.45" * 109.5238 = 377.86 px)
    paths["layer_column_guides.svg"] = generate_layer_column_guides_svg(ICONS_DIR / "layer_column_guides.svg", dy=377.86, svg_h=658)
    # Slide 9 4-stage progressive 3D animated diorama GIFs (680x460, 48 frames)
    paths.update(red.generate_diorama_gifs(ICONS_DIR, n_frames=48))

    w, cyan, ice, coral, gold = "#FFFFFF", "#74D5E8", "#BCE7F5", "#FF8A5C", "#FFD166"
    icons: dict[str, str] = {
        "obs_satellite.svg": _svg_wrap(
            f'<g fill="none" stroke="{w}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round">'
            '<rect x="38" y="34" width="20" height="24" rx="4" transform="rotate(-35 48 46)"/>'
            '<polygon points="14,34 30,24 38,36 22,46"/>'
            '<polygon points="58,56 74,46 82,58 66,68"/>'
            '<path d="M26 62 A18 18 0 0 0 46 74"/><path d="M18 70 A28 28 0 0 0 48 84"/></g>'
        ),
        "obs_station.svg": _svg_wrap(
            f'<g fill="none" stroke="{w}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round">'
            '<line x1="48" y1="24" x2="48" y2="82"/><line x1="30" y1="82" x2="66" y2="82"/>'
            '<line x1="22" y1="42" x2="74" y2="42"/><circle cx="22" cy="42" r="5"/><circle cx="74" cy="42" r="5"/>'
            '<line x1="38" y1="62" x2="58" y2="62"/><path d="M35 22 A16 16 0 0 1 61 22"/><path d="M26 14 A28 28 0 0 1 70 14"/></g>'
        ),
        "obs_balloon.svg": _svg_wrap(
            f'<g fill="none" stroke="{w}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round">'
            '<circle cx="48" cy="34" r="21"/><path d="M40 16 C35 24, 35 44, 40 52"/><path d="M56 16 C61 24, 61 44, 56 52"/>'
            '<line x1="42" y1="54" x2="45" y2="70"/><line x1="54" y1="54" x2="51" y2="70"/><rect x="41" y="70" width="14" height="12" rx="3"/></g>'
        ),
        "obs_ship.svg": _svg_wrap(
            f'<g fill="none" stroke="{w}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round">'
            '<path d="M18 54 L78 54 L68 70 L28 70 Z"/><rect x="34" y="34" width="26" height="20" rx="3"/>'
            '<line x1="48" y1="20" x2="48" y2="34"/><path d="M14 82 Q26 76 38 82 T62 82 T82 82"/></g>'
        ),
        "obs_plane.svg": _svg_wrap(
            f'<g fill="{w}" stroke="{w}" stroke-width="4" stroke-linejoin="round">'
            '<path d="M80 18 C82 24, 77 32, 68 41 L58 50 L62 78 L54 83 L43 58 L30 68 L32 79 L25 83 L20 71 L8 66 L12 59 L23 61 L33 48 L8 37 L13 29 L41 33 L50 23 C59 14, 74 12, 80 18 Z"/></g>'
        ),
        "oaq_pin.svg": _svg_wrap(
            f'<g fill="none" stroke="{cyan}" stroke-width="5.5" stroke-linecap="round" stroke-linejoin="round">'
            '<path d="M48 82 C48 82, 74 56, 74 38 A26 26 0 1 0 22 38 C22 56, 48 82, 48 82 Z"/><circle cx="48" cy="38" r="9"/></g>'
        ),
        "oaq_clock.svg": _svg_wrap(
            f'<g fill="none" stroke="{cyan}" stroke-width="5.5" stroke-linecap="round" stroke-linejoin="round">'
            '<circle cx="48" cy="48" r="32"/><polyline points="48,28 48,48 64,56"/></g>'
        ),
        "oaq_pm25.svg": _svg_wrap(
            f'<g fill="{coral}" stroke="{coral}" stroke-width="2">'
            '<circle cx="32" cy="34" r="10"/><circle cx="62" cy="30" r="7"/><circle cx="52" cy="58" r="11"/><circle cx="28" cy="64" r="6"/><circle cx="72" cy="54" r="5"/></g>'
        ),
        "oaq_gas.svg": _svg_wrap(
            f'<g fill="none" stroke="{ice}" stroke-width="5.5" stroke-linecap="round" stroke-linejoin="round">'
            '<circle cx="32" cy="56" r="12"/><circle cx="62" cy="42" r="14"/><line x1="42" y1="50" x2="50" y2="47"/></g>'
        ),
        "dvar_temp.svg": _svg_wrap(
            f'<g fill="none" stroke="{cyan}" stroke-width="5.5" stroke-linecap="round" stroke-linejoin="round">'
            '<path d="M40 18 A8 8 0 0 1 56 18 V54 A15 15 0 1 1 40 54 Z"/><line x1="48" y1="34" x2="48" y2="62"/></g>'
            f'<circle cx="48" cy="66" r="6" fill="{cyan}"/>'
        ),
        "dvar_humidity.svg": _svg_wrap(
            f'<g fill="none" stroke="{cyan}" stroke-width="5.5" stroke-linecap="round" stroke-linejoin="round">'
            '<path d="M48 14 C32 34, 22 48, 22 60 A26 26 0 0 0 74 60 C74 48, 64 34, 48 14 Z"/><path d="M35 60 A13 13 0 0 0 48 73"/></g>'
        ),
        "dvar_wind.svg": _svg_wrap(
            f'<g fill="none" stroke="{cyan}" stroke-width="5.5" stroke-linecap="round" stroke-linejoin="round">'
            '<path d="M14 34 H62 C70 34, 74 28, 70 22 C66 17, 58 20, 58 26"/>'
            '<path d="M14 50 H74 C81 50, 84 44, 80 39"/>'
            '<path d="M14 66 H52 C59 66, 62 72, 58 77 C54 81, 47 79, 47 74"/></g>'
        ),
        "dvar_compass.svg": _svg_wrap(
            f'<g fill="none" stroke="{cyan}" stroke-width="5.5" stroke-linecap="round" stroke-linejoin="round">'
            '<circle cx="48" cy="48" r="32"/><polygon points="62,34 52,52 34,62 44,44"/></g>'
        ),
        "dvar_blh.svg": _svg_wrap(
            f'<g fill="none" stroke="{cyan}" stroke-width="5.5" stroke-linecap="round" stroke-linejoin="round">'
            '<line x1="16" y1="78" x2="80" y2="78"/><line x1="16" y1="22" x2="80" y2="22" stroke-dasharray="10 8"/>'
            '<line x1="48" y1="28" x2="48" y2="72"/><polyline points="38,38 48,28 58,38"/><polyline points="38,62 48,72 58,62"/></g>'
        ),
        "dvar_rain.svg": _svg_wrap(
            f'<g fill="none" stroke="{ice}" stroke-width="5.5" stroke-linecap="round" stroke-linejoin="round">'
            '<path d="M26 54 H70 A13 13 0 0 0 70 28 A18 18 0 0 0 36 24 A14 14 0 0 0 26 54 Z"/>'
            '<line x1="34" y1="64" x2="29" y2="78"/><line x1="50" y1="64" x2="45" y2="78"/><line x1="66" y1="64" x2="61" y2="78"/></g>'
        ),
        "dvar_pressure.svg": _svg_wrap(
            f'<g fill="none" stroke="{ice}" stroke-width="5.5" stroke-linecap="round" stroke-linejoin="round">'
            '<circle cx="48" cy="48" r="32"/><line x1="48" y1="48" x2="66" y2="32"/><path d="M26 62 A24 24 0 0 1 70 62"/></g>'
            f'<circle cx="48" cy="48" r="5" fill="{ice}"/>'
        ),
        "dvar_sun.svg": _svg_wrap(
            f'<g fill="none" stroke="{ice}" stroke-width="5.5" stroke-linecap="round" stroke-linejoin="round">'
            '<circle cx="48" cy="48" r="16"/><line x1="48" y1="14" x2="48" y2="23"/><line x1="48" y1="73" x2="48" y2="82"/>'
            '<line x1="14" y1="48" x2="23" y2="48"/><line x1="73" y1="48" x2="82" y2="48"/>'
            '<line x1="24" y1="24" x2="30" y2="30"/><line x1="66" y1="66" x2="72" y2="72"/>'
            '<line x1="72" y1="24" x2="66" y2="30"/><line x1="30" y1="66" x2="24" y2="72"/></g>'
        ),
        "dvar_cloud.svg": _svg_wrap(
            f'<g fill="none" stroke="{ice}" stroke-width="5.5" stroke-linecap="round" stroke-linejoin="round">'
            '<path d="M24 64 H70 A14 14 0 0 0 70 36 A20 20 0 0 0 32 32 A16 16 0 0 0 24 64 Z"/></g>'
        ),
        "dvar_elevation.svg": _svg_wrap(
            f'<g fill="none" stroke="{gold}" stroke-width="5.5" stroke-linecap="round" stroke-linejoin="round">'
            '<polyline points="12,72 38,30 56,58 66,44 84,72"/><line x1="12" y1="78" x2="84" y2="78"/></g>'
        ),
        "loop_clock.svg": _svg_wrap(
            f'<g fill="none" stroke="{cyan}" stroke-width="5.5" stroke-linecap="round" stroke-linejoin="round">'
            '<path d="M76 48 A28 28 0 1 1 66 26"/><polyline points="72,14 72,29 57,29"/><polyline points="48,34 48,49 60,55"/></g>'
        ),
        "icon_adjust.svg": _svg_wrap(
            f'<g fill="none" stroke="{gold}" stroke-width="5.5" stroke-linecap="round" stroke-linejoin="round">'
            '<line x1="16" y1="28" x2="80" y2="28"/><line x1="16" y1="48" x2="80" y2="48"/><line x1="16" y1="68" x2="80" y2="68"/></g>'
            f'<g fill="#192D45" stroke="{gold}" stroke-width="5"><circle cx="36" cy="28" r="7"/><circle cx="62" cy="48" r="7"/><circle cx="42" cy="68" r="7"/></g>'
        ),
        "icon_check_light.svg": _svg_wrap(
            f'<g fill="none" stroke="{cyan}" stroke-width="5.5" stroke-linecap="round" stroke-linejoin="round">'
            '<circle cx="48" cy="48" r="32"/><polyline points="32,49 43,60 65,36"/></g>'
        ),
    }

    for fname, content in icons.items():
        p = ICONS_DIR / fname
        p.write_text(content, encoding="utf-8")
        paths[fname] = p

    return paths


# ---------------------------------------------------------------------------
# Dark Stage Helpers & Animation Helper
# ---------------------------------------------------------------------------
def _init_dark_stage_chrome(slide, pill_text: str, slide_num: int, title_text: str | None = None) -> None:
    """Apply dark cosmic stage background, floating top-left phase pill, title, and footer."""
    bes.set_slide_bg(slide, C_DARK_BG)

    pill = bes.add_rect(
        slide,
        0.55,
        0.34,
        4.30,
        0.34,
        fill_color=C_CARD_DARK,
        line_color=C_BORDER_DARK,
        line_width_pt=0.85,
        shape_type=MSO_SHAPE.ROUNDED_RECTANGLE,
    )
    pill.adjustments[0] = 0.25
    bes.add_textbox(slide, 0.65, 0.34, 4.10, 0.34, pill_text, font_size=10.2, bold=True, color=C_TEAL_LIGHT, valign=MSO_ANCHOR.MIDDLE)

    bes.add_textbox(slide, 10.90, 0.34, 1.90, 0.32, "GlobalAirBench", font_size=10.0, bold=True, color=C_MUTED_LIGHT, align=PP_ALIGN.RIGHT, valign=MSO_ANCHOR.MIDDLE)

    if title_text:
        bes.add_textbox(slide, 0.55, 0.78, 12.23, 0.54, title_text, font_size=23.5, bold=True, color=C_WHITE, valign=MSO_ANCHOR.MIDDLE)

    bes.add_textbox(slide, 11.20, 7.08, 1.60, 0.26, f"{slide_num:02d} / {TOTAL_SLIDES_OUT:02d}", font_size=10.0, bold=False, color=C_MUTED_LIGHT, align=PP_ALIGN.RIGHT)


def _anim(
    anims: list[dict],
    slide_num: int,
    shape_name: str,
    effect: int,
    trigger: int,
    duration: float = 0.45,
    delay: float = 0.0,
    direction: int | None = None,
    decelerate: float | None = None,
    exit_effect: bool = False,
    motion: tuple[float, float] | None = None,
) -> None:
    anims.append(
        {
            "slide_num": slide_num,
            "shape_name": shape_name,
            "effect": effect,
            "trigger": trigger,
            "duration": duration,
            "delay": delay,
            "direction": direction,
            "decelerate": decelerate,
            "exit": exit_effect,
            "motion": motion,
        }
    )


def add_globe_motion_xml(slide, anims):
    """Add native motion paths to the weather cues and data pulses."""
    specs = {item["shape_name"]: item for item in anims if item["motion"]}
    if not specs:
        return
    p = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
    ids = {n.get("name"): n.get("id") for n in slide.iter(f"{p}cNvPr")}
    targets = {ids[name]: spec for name, spec in specs.items()}
    timing = slide.find(f"{p}timing")
    next_id = 1 + max(int(node.get("id")) for node in timing.iter(f"{p}cTn"))
    for effect in list(timing.iter(f"{p}cTn")):
        if effect.get("presetClass") != "entr":
            continue
        target = effect.find(f".//{p}spTgt")
        if target is None or target.get("spid") not in targets:
            continue
        sid = target.get("spid")
        spec = targets[sid]
        dx, dy = spec["motion"]
        children = effect.find(f"{p}childTnLst")
        fade = children.find(f"{p}animEffect/{p}cBhvr/{p}cTn")
        if fade is not None:
            fade.set("dur", "180")
        motion = etree.SubElement(children, f"{p}animMotion", origin="layout",
                                  path=f"M 0 0 L {dx:.6f} {dy:.6f} E", pathEditMode="relative")
        behavior = etree.SubElement(motion, f"{p}cBhvr", additive="base")
        etree.SubElement(behavior, f"{p}cTn", id=str(next_id), dur=str(round(spec["duration"] * 1000)),
                         fill="hold", accel="12000", decel="20000")
        next_id += 1
        target_element = etree.SubElement(behavior, f"{p}tgtEl")
        etree.SubElement(target_element, f"{p}spTgt", spid=sid)
        attributes = etree.SubElement(behavior, f"{p}attrNameLst")
        for axis in ("ppt_x", "ppt_y"):
            etree.SubElement(attributes, f"{p}attrName").text = axis


def finish_weather_motion(deck_path: Path, anims: list[dict]) -> None:
    from build_eda_insights import slide_parts, xml, xml_bytes

    with TemporaryDirectory(dir=deck_path.parent) as temporary:
        updated = Path(temporary) / deck_path.name
        with ZipFile(deck_path) as source, ZipFile(updated, "w") as output:
            parts = slide_parts(source)
            updated_parts = {}
            for number in (6, 10):
                part = parts[number - 1]
                slide = xml(source, part)
                add_globe_motion_xml(slide, [item for item in anims if item["slide_num"] == number])
                updated_parts[part] = xml_bytes(slide)
            for entry in source.infolist():
                content = updated_parts.get(entry.filename)
                if content is None:
                    content = source.read(entry)
                output.writestr(copy(entry), content)
        os.replace(updated, deck_path)


# ---------------------------------------------------------------------------
# Slides 3..10 (Europe Focus, Accurate Gridding, Instrument Flight & Beams)
# ---------------------------------------------------------------------------
def build_slide_03_globe_reveal_europe(prs: Presentation, assets: dict[str, Path], placements: list[dict], anims: list[dict]) -> None:
    """Reveal station locations during a slow globe rotation, then show Warsaw."""
    snum = 3
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _init_dark_stage_chrome(slide, "01 · QUAN TRẮC THỰC TẾ", snum, title_text=None)

    gx, gy, gsz = 3.74, 0.82, 5.85
    placements.append({"slide_num": snum, "name": "era5_s3_reveal_gif", "svg": str(assets["earth_reveal_360.gif"]), "left_in": gx, "top_in": gy, "width_in": gsz, "height_in": gsz})

    # Swap the GIF for the still matched by Morph on slide 4.
    handoff = SLIDE3_HANDOFF_MS / 1000
    placements.append({"slide_num": snum, "name": "!!cin_earth_eu_dots", "svg": str(assets["earth_eu_dots.png"]), "left_in": gx, "top_in": gy, "width_in": gsz, "height_in": gsz})
    _anim(anims, snum, "!!cin_earth_eu_dots", ANIM_APPEAR, TRIG_WITH_PREV, duration=0.01, delay=handoff)
    _anim(anims, snum, "era5_s3_reveal_gif", ANIM_APPEAR, TRIG_WITH_PREV, duration=0.01, delay=handoff, exit_effect=True)

    cap = bes.add_rect(slide, 2.85, 6.78, 7.64, 0.40, fill_color=C_CARD_DARK, line_color=C_BORDER_DARK, line_width_pt=0.9, shape_type=MSO_SHAPE.ROUNDED_RECTANGLE)
    cap.adjustments[0] = 0.28
    cap.name = "s3_dots_caption_bg"
    cap_txt = bes.add_textbox(slide, 2.95, 6.78, 7.44, 0.40, SLIDE3_CAPTION, font_size=11.8, bold=True, color=C_SUB_LIGHT, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    cap_txt.name = "s3_dots_caption_txt"

    # Click 1: Pulse ring + arrow callout directly onto Warsaw (52.24°N, 20.99°E)
    px, py, _ = _project_sphere_point(FOCUS_LAT, FOCUS_LON, GLOBE_LON0_DEG)
    sx = gx + (px / GLOBE_IMG_PX) * gsz
    sy = gy + (py / GLOBE_IMG_PX) * gsz

    ring = bes.add_rect(slide, sx - 0.16, sy - 0.16, 0.32, 0.32, fill_color=None, line_color=C_GOLD, line_width_pt=2.6, shape_type=MSO_SHAPE.OVAL)
    ring.name = "s3_callout_ring"
    _anim(anims, snum, "s3_callout_ring", ANIM_ZOOM, TRIG_CLICK, duration=0.35)

    box_x = 9.75
    conn = bes.add_rect(slide, sx + 0.16, sy - 0.025, max(0.4, box_x - (sx + 0.16)), 0.05, fill_color=C_GOLD)
    conn.name = "s3_callout_line"
    _anim(anims, snum, "s3_callout_line", ANIM_WIPE, TRIG_WITH_PREV, duration=0.35, delay=0.12, direction=DIR_RIGHT)

    cbox = bes.add_rect(slide, box_x, sy - 0.58, 3.16, 1.16, fill_color=C_CARD_DARK_ALT, line_color=C_GOLD, line_width_pt=1.5, shape_type=MSO_SHAPE.ROUNDED_RECTANGLE)
    cbox.adjustments[0] = 0.12
    cbox.name = "s3_callout_box"
    ctxt = bes.add_paragraphs(
        slide,
        box_x + 0.16,
        sy - 0.46,
        2.84,
        0.94,
        [("Trạm quan trắc Châu Âu", 13.5, True, C_GOLD), ("Warsaw, Ba Lan (52,24°N, 20,99°E)\nĐo trực tiếp tại mặt đất", 10.5, False, C_WHITE)],
        space_after_pt=4.0,
        line_spacing=1.18,
    )
    ctxt.name = "s3_callout_txt"
    _anim(anims, snum, "s3_callout_box", ANIM_FADE, TRIG_WITH_PREV, duration=0.40, delay=0.22)
    _anim(anims, snum, "s3_callout_txt", ANIM_FADE, TRIG_WITH_PREV, duration=0.40, delay=0.22)

    bes.add_notes(slide, SLIDE3_NOTES)


def build_slide_04_station_measures(prs: Presentation, assets: dict[str, Path], placements: list[dict], anims: list[dict]) -> None:
    """Slide 4: Morph globe left, hide callout, list the 6 real OpenAQ columns in v5."""
    snum = 4
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _init_dark_stage_chrome(slide, "01 · DỮ LIỆU TỪ TRẠM QUAN TRẮC", snum, title_text="Trạm quan trắc thực tế (OpenAQ) cung cấp những gì?")

    placements.append({"slide_num": snum, "name": "!!cin_earth_eu_dots", "svg": str(assets["earth_eu_dots.png"]), "left_in": 0.62, "top_in": 1.80, "width_in": 3.85, "height_in": 3.85})
    sub_g = bes.add_textbox(slide, 0.62, 5.76, 3.85, 0.42, "6 cột gốc đo & thu thập tại trạm", font_size=11.5, bold=True, color=C_TEAL_LIGHT, align=PP_ALIGN.CENTER)
    sub_g.name = "s4_globe_sub"
    _anim(anims, snum, "s4_globe_sub", ANIM_FADE, TRIG_WITH_PREV, duration=0.40)

    rx = 4.92
    h1 = bes.add_textbox(slide, rx, 1.48, 7.85, 0.34, "1. ĐỊNH DANH, VỊ TRÍ & THỜI GIAN ĐO (4 CỘT)", font_size=11.5, bold=True, color=C_TEAL_LIGHT)
    h1.name = "s4_h1"
    _anim(anims, snum, "s4_h1", ANIM_FADE, TRIG_CLICK, duration=0.30)

    mw, mh, mgap = 3.83, 0.92, 0.16
    meta_cards = [
        ("obs_station.svg", "Mã trạm (station_id)", "openaq-2872756"),
        ("oaq_pin.svg", "Vĩ độ (latitude)", "52,24° Bắc"),
        ("oaq_pin.svg", "Kinh độ (longitude)", "20,99° Đông"),
        ("oaq_clock.svg", "Giờ đo (datetime_utc)", "13/01/2025, 20:00 UTC"),
    ]
    for i, (svg, head, unit) in enumerate(meta_cards):
        r, col = divmod(i, 2)
        cx, cy = rx + col * (mw + mgap), 1.88 + r * (mh + 0.14)
        c = bes.add_rect(slide, cx, cy, mw, mh, fill_color=C_CARD_DARK, line_color=C_BORDER_DARK, line_width_pt=1.0, shape_type=MSO_SHAPE.ROUNDED_RECTANGLE)
        c.adjustments[0] = 0.12
        c.name = f"s4_meta_card_{i}"
        placements.append({"slide_num": snum, "name": f"s4_meta_ico_{i}", "svg": str(assets[svg]), "left_in": cx + 0.18, "top_in": cy + 0.20, "width_in": 0.52, "height_in": 0.52})
        t = bes.add_paragraphs(slide, cx + 0.84, cy + 0.16, mw - 0.94, 0.64, [(head, 12.8, True, C_WHITE), (unit, 10.2, False, C_SUB_LIGHT)], space_after_pt=2.0)
        t.name = f"s4_meta_txt_{i}"

    px, py, _ = _project_sphere_point(FOCUS_LAT, FOCUS_LON)
    sx, sy = 0.62 + px * 3.85 / GLOBE_IMG_PX, 1.80 + py * 3.85 / GLOBE_IMG_PX
    for axis, bounds, label, label_xy, color, direction, index, delay in (
        ("latitude", (0.95, sy - 0.012, 3.17, 0.024), "52,24°N", (1.02, sy - 0.31), C_TEAL_LIGHT, DIR_RIGHT, 1, 0.12),
        ("longitude", (sx - 0.012, 2.08, 0.024, 3.27), "20,99°E", (sx + 0.10, 2.05), C_ICE, DIR_DOWN, 2, 0.00),
    ):
        line = bes.add_rect(slide, *bounds, fill_color=color)
        line.name = f"s4_map_{axis}"
        tag = bes.add_textbox(slide, *label_xy, 0.93, 0.27, label, font_size=10.5, bold=True, color=color)
        tag.name = f"s4_map_{axis}_label"
        trigger = TRIG_WITH_PREV if index == 1 else TRIG_CLICK
        _anim(anims, snum, line.name, ANIM_WIPE, trigger, duration=0.42, delay=delay, direction=direction)
        for name in (tag.name, f"s4_meta_card_{index}", f"s4_meta_ico_{index}", f"s4_meta_txt_{index}"):
            _anim(anims, snum, name, ANIM_FADE, TRIG_WITH_PREV, duration=0.27, delay=delay + 0.36)

    station_ring = bes.add_rect(slide, sx - 0.145, sy - 0.145, 0.29, 0.29,
                                fill_color=None, line_color=C_GOLD, line_width_pt=2.5, shape_type=MSO_SHAPE.OVAL)
    station_ring.name = "s4_map_station_ring"
    _anim(anims, snum, station_ring.name, ANIM_ZOOM, TRIG_CLICK, duration=0.32)
    for name in ("s4_meta_card_0", "s4_meta_ico_0", "s4_meta_txt_0"):
        _anim(anims, snum, name, ANIM_FADE, TRIG_WITH_PREV, duration=0.28, delay=0.20)

    time_pulse = bes.add_rect(slide, sx - 0.29, sy - 0.29, 0.58, 0.58,
                              line_color=C_TEAL_LIGHT, line_width_pt=1.6, shape_type=MSO_SHAPE.OVAL)
    time_pulse.name = "s4_map_time_pulse"
    time_rule = bes.add_rect(slide, 9.75, 3.77, 2.65, 0.024, fill_color=C_TEAL_LIGHT)
    time_rule.name = "s4_time_rule"
    _anim(anims, snum, "s4_meta_card_3", ANIM_FADE, TRIG_CLICK, duration=0.28)
    _anim(anims, snum, time_pulse.name, ANIM_ZOOM, TRIG_WITH_PREV, duration=0.40)
    _anim(anims, snum, "s4_meta_ico_3", ANIM_ZOOM, TRIG_WITH_PREV, duration=0.30, delay=0.24)
    _anim(anims, snum, "s4_meta_txt_3", ANIM_WIPE, TRIG_WITH_PREV, duration=0.36, delay=0.35, direction=DIR_RIGHT)
    _anim(anims, snum, time_rule.name, ANIM_WIPE, TRIG_WITH_PREV, duration=0.36, delay=0.35, direction=DIR_RIGHT)
    _anim(anims, snum, time_pulse.name, ANIM_FADE, TRIG_WITH_PREV, duration=0.31, delay=0.42, exit_effect=True)
    add_station_wave(slide, anims, "s4_map_time_wave", sx, sy, 0.93, C_ICE, 0.16)

    h2 = bes.add_textbox(slide, rx, 4.04, 7.85, 0.34, "2. HAI CHỈ SỐ BỤI CÙNG GIỜ ĐO (µg/m³)", font_size=11.5, bold=True, color=C_CORAL)
    h2.name = "s4_h2"
    _anim(anims, snum, "s4_h2", ANIM_FADE, TRIG_CLICK, duration=0.30)

    poll_cards = [
        ("oaq_pm25.svg", "PM2.5", 59.300166, C_CORAL),
        ("oaq_pm25.svg", "PM10", 73.400500, C_TEAL_LIGHT),
    ]
    for i, (svg, head, value, color) in enumerate(poll_cards):
        cx, cy = rx + i * (mw + mgap), 4.44
        c = bes.add_rect(slide, cx, cy, mw, 1.24, fill_color=C_CARD_DARK, line_color=color, line_width_pt=1.1, shape_type=MSO_SHAPE.ROUNDED_RECTANGLE)
        c.adjustments[0] = 0.12
        c.name = f"s4_poll_card_{i}"
        placements.append({"slide_num": snum, "name": f"s4_poll_ico_{i}", "svg": str(assets[svg]), "left_in": cx + 0.18, "top_in": cy + 0.22, "width_in": 0.56, "height_in": 0.56})
        number = f"{value:.1f}".replace(".", ",")
        t = bes.add_textbox(slide, cx + 0.86, cy + 0.12, mw - 0.98, 0.28, head, font_size=12.0, bold=True, color=C_WHITE)
        t.name = f"s4_poll_txt_{i}"
        reading = bes.add_textbox(slide, cx + 0.86, cy + 0.40, 1.83, 0.44, number, font_size=21.0, bold=True, color=color)
        reading.name = f"s4_poll_value_{i}"
        track_width = mw - 0.44
        track = bes.add_rect(slide, cx + 0.22, cy + 0.94, track_width, 0.10, fill_color=C_BORDER_DARK)
        track.name = f"s4_poll_track_{i}"
        fill_width = track_width * value / 80
        bar = bes.add_rect(slide, cx + 0.22, cy + 0.94, fill_width, 0.10, fill_color=color)
        bar.name = f"s4_poll_bar_{i}"
        endpoint = bes.add_rect(slide, cx + 0.22 + fill_width - 0.065, cy + 0.925, 0.13, 0.13,
                                fill_color=color, line_color=C_WHITE, line_width_pt=0.7, shape_type=MSO_SHAPE.OVAL)
        endpoint.name = f"s4_poll_tip_{i}"
        delay = 0.12 + i * 0.90
        for name in (c.name, f"s4_poll_ico_{i}", track.name, t.name):
            _anim(anims, snum, name, ANIM_FADE, TRIG_WITH_PREV, duration=0.28, delay=delay)
        _anim(anims, snum, bar.name, ANIM_WIPE, TRIG_WITH_PREV, duration=0.43, delay=delay + 0.18, direction=DIR_RIGHT)
        _anim(anims, snum, endpoint.name, ANIM_ZOOM, TRIG_WITH_PREV, duration=0.20, delay=delay + 0.61)
        _anim(anims, snum, reading.name, ANIM_ZOOM, TRIG_WITH_PREV, duration=0.23, delay=delay + 0.61)
        add_station_wave(slide, anims, f"s4_map_pm_{i}", sx, sy, 0.73 + i * 0.18, color, delay + 0.23)

    gap_box = bes.add_rect(slide, rx, 5.92, 7.82, 0.68, fill_color=C_CARD_HIGHLIGHT, line_color=C_TEAL_LIGHT, line_width_pt=1.0, shape_type=MSO_SHAPE.ROUNDED_RECTANGLE)
    gap_box.adjustments[0] = 0.18
    gap_box.name = "s4_gap_box"
    gap_txt = bes.add_textbox(slide, rx + 0.20, 5.92, 7.42, 0.68, "Hạn chế: Rời rạc theo trạm, hay thiếu PM10 và bỏ trống đại dương → cần lưới ERA5 bổ sung 10 biến.", font_size=11.5, bold=True, color=C_WHITE, valign=MSO_ANCHOR.MIDDLE)
    gap_txt.name = "s4_gap_txt"
    _anim(anims, snum, "s4_gap_box", ANIM_FADE, TRIG_CLICK, duration=0.45)
    _anim(anims, snum, "s4_gap_txt", ANIM_FADE, TRIG_WITH_PREV, duration=0.45)


def add_station_wave(slide, anims, name, cx, cy, diameter, color, delay):
    ring = bes.add_rect(slide, cx - diameter / 2, cy - diameter / 2, diameter, diameter,
                        line_color=color, line_width_pt=2.0, shape_type=MSO_SHAPE.OVAL)
    ring.name = name
    _anim(anims, 4, name, ANIM_ZOOM, TRIG_WITH_PREV, duration=0.40, delay=delay)
    _anim(anims, 4, name, ANIM_FADE, TRIG_WITH_PREV, duration=0.26, delay=delay + 0.42, exit_effect=True)


def build_slide_05_wrap_and_spin_era5_grid(prs: Presentation, assets: dict[str, Path], placements: list[dict], anims: list[dict]) -> None:
    """Slide 5: Morph dotted globe center -> gradual ERA5 grid wrap -> co-rotate 360° -> pointer to exact yellow Warsaw cell."""
    snum = 5
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _init_dark_stage_chrome(slide, "02 · ÁP KHUNG LƯỚI ERA5", snum, title_text=None)

    gx, gy, gsz = 3.89, 0.98, 5.55
    placements.append({"slide_num": snum, "name": "!!cin_earth_eu_dots", "svg": str(assets["earth_eu_dots.png"]), "left_in": gx, "top_in": gy, "width_in": gsz, "height_in": gsz})

    # Click 1: Gradual mesh wrap from Pole to Pole + 3-rotation ease-out co-rotation (`earth_era5_grid_wrap_spin.gif`)
    placements.append({"slide_num": snum, "name": "era5_s5_wrap_gif", "svg": str(assets["earth_era5_grid_wrap_spin.gif"]), "left_in": gx, "top_in": gy, "width_in": gsz, "height_in": gsz})
    _anim(anims, snum, "era5_s5_wrap_gif", ANIM_FADE, TRIG_CLICK, duration=0.25)

    # Leave only the gridded still visible for the Morph into slide 6.
    handoff = SLIDE5_HANDOFF_MS / 1000
    placements.append({"slide_num": snum, "name": "!!cin_earth_eu_grid", "svg": str(assets["earth_eu_grid.png"]), "left_in": gx, "top_in": gy, "width_in": gsz, "height_in": gsz})
    _anim(anims, snum, "!!cin_earth_eu_grid", ANIM_APPEAR, TRIG_WITH_PREV, duration=0.01, delay=handoff)
    for layer in ("era5_s5_wrap_gif", "!!cin_earth_eu_dots"):
        _anim(anims, snum, layer, ANIM_APPEAR, TRIG_WITH_PREV, duration=0.01, delay=handoff, exit_effect=True)

    cap = bes.add_rect(slide, 2.75, 6.76, 7.84, 0.42, fill_color=C_CARD_DARK, line_color=C_TEAL_LIGHT, line_width_pt=1.0, shape_type=MSO_SHAPE.ROUNDED_RECTANGLE)
    cap.adjustments[0] = 0.28
    cap.name = "s5_grid_cap_bg"
    cap_t = bes.add_textbox(slide, 2.85, 6.76, 7.64, 0.42, SLIDE5_CAPTION, font_size=11.8, bold=True, color=C_TEAL_LIGHT, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    cap_t.name = "s5_grid_cap_txt"
    _anim(anims, snum, "s5_grid_cap_bg", ANIM_FADE, TRIG_WITH_PREV, duration=0.45)
    _anim(anims, snum, "s5_grid_cap_txt", ANIM_FADE, TRIG_WITH_PREV, duration=0.45)

    # Click 2: Callout pointing right onto exact right border of the yellow Warsaw cell [51..54°N, 19.5..22.5°E]
    px_r, py_r, _ = _project_sphere_point(CELL_CENTER_LAT, CELL_LON_MAX, GLOBE_LON0_DEG)
    sx = gx + (px_r / GLOBE_IMG_PX) * gsz
    sy = gy + (py_r / GLOBE_IMG_PX) * gsz

    box_x = 9.68
    conn = bes.add_rect(slide, sx, sy - 0.025, max(0.3, box_x - sx), 0.05, fill_color=C_GOLD)
    conn.name = "s5_callout_line"
    _anim(anims, snum, "s5_callout_line", ANIM_WIPE, TRIG_CLICK, duration=0.35, direction=DIR_RIGHT)

    cbox = bes.add_rect(slide, box_x, sy - 0.62, 3.22, 1.24, fill_color=C_CARD_DARK_ALT, line_color=C_GOLD, line_width_pt=1.5, shape_type=MSO_SHAPE.ROUNDED_RECTANGLE)
    cbox.adjustments[0] = 0.12
    cbox.name = "s5_callout_box"
    ctxt = bes.add_paragraphs(
        slide,
        box_x + 0.16,
        sy - 0.50,
        2.90,
        1.04,
        [("Ô lưới ERA5 tại Warsaw", 13.5, True, C_GOLD), ("52,25°N, 21,00°E · Chuẩn 0,25° (~31 km), 721 × 1.440 nút lưới", 10.6, False, C_WHITE)],
        space_after_pt=4.0,
        line_spacing=1.18,
    )
    ctxt.name = "s5_callout_txt"
    _anim(anims, snum, "s5_callout_box", ANIM_FADE, TRIG_WITH_PREV, duration=0.40, delay=0.18)
    _anim(anims, snum, "s5_callout_txt", ANIM_FADE, TRIG_WITH_PREV, duration=0.40, delay=0.18)

    bes.add_notes(slide, SLIDE5_NOTES)


def build_slide_06_era5_grid_provides(prs: Presentation, assets: dict[str, Path], placements: list[dict], anims: list[dict]) -> None:
    """Slide 6: Morph gridded globe left, place zoom seed dead-on Warsaw yellow cell, show 10 ERA5 vars."""
    snum = 6
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _init_dark_stage_chrome(slide, "02 · THÔNG TIN TỪ LƯỚI ERA5", snum, title_text="Lưới ERA5 cung cấp những thông tin gì?")

    gx, gy, gsz = 0.58, 1.92, 3.55
    placements.append({"slide_num": snum, "name": "!!cin_earth_eu_grid", "svg": str(assets["earth_eu_grid.png"]), "left_in": gx, "top_in": gy, "width_in": gsz, "height_in": gsz})

    # Clean golden highlight box right over Warsaw's yellow cell on Earth (NO mini 3D diamond clutter!)
    px_c, py_c, _ = _project_sphere_point(CELL_CENTER_LAT, CELL_CENTER_LON, GLOBE_LON0_DEG)
    sx_c = gx + (px_c / GLOBE_IMG_PX) * gsz
    sy_c = gy + (py_c / GLOBE_IMG_PX) * gsz
    hl_box = bes.add_rect(
        slide,
        sx_c - 0.09,
        sy_c - 0.09,
        0.18,
        0.18,
        fill_color=None,
        line_color=C_GOLD,
        line_width_pt=2.0,
        shape_type=MSO_SHAPE.RECTANGLE,
    )
    hl_box.name = "!!cin_warsaw_highlight"

    sub_g = bes.add_textbox(slide, gx, 5.60, gsz, 0.42, "Minh họa 10 biến khí tượng và địa hình", font_size=11.0, bold=True, color=C_TEAL_LIGHT, align=PP_ALIGN.CENTER)
    sub_g.name = "s6_globe_sub"
    _anim(anims, snum, "s6_globe_sub", ANIM_FADE, TRIG_WITH_PREV, duration=0.40)

    x0, tw, th, gx_gap = 4.46, 1.56, 1.88, 0.14
    row_ys = [1.80, 3.92]
    tiles = [
        ("dvar_temp.svg", "Nhiệt độ", "°C", C_TEAL_LIGHT),
        ("dvar_humidity.svg", "Độ ẩm", "%", C_TEAL_LIGHT),
        ("dvar_wind.svg", "Tốc độ gió", "m/s", C_TEAL_LIGHT),
        ("dvar_compass.svg", "Hướng gió", "Độ (°)", C_TEAL_LIGHT),
        ("dvar_blh.svg", "Lớp biên", "m", C_TEAL_LIGHT),
        ("dvar_rain.svg", "Lượng mưa", "mm", C_ICE),
        ("dvar_pressure.svg", "Áp suất", "hPa", C_ICE),
        ("dvar_sun.svg", "Bức xạ", "W/m²", C_ICE),
        ("dvar_cloud.svg", "Mây che phủ", "%", C_ICE),
        ("dvar_elevation.svg", "Độ cao", "m", C_GOLD),
    ]

    h1 = bes.add_textbox(slide, x0, 1.42, 8.30, 0.30, "KHÍ TƯỢNG PHÁT TÁN & LỚP BIÊN (HÀNG 1) + THỜI TIẾT & ĐỊA HÌNH (HÀNG 2)", font_size=10.5, bold=True, color=C_SUB_LIGHT)
    h1.name = "s6_hdr"
    _anim(anims, snum, "s6_hdr", ANIM_FADE, TRIG_WITH_PREV, duration=0.35)

    for i, (svg, name, unit, acc) in enumerate(tiles):
        r, c = divmod(i, 5)
        tx, ty = x0 + c * (tw + gx_gap), row_ys[r]
        card = bes.add_rect(slide, tx, ty, tw, th, fill_color=C_CARD_DARK, line_color=C_BORDER_DARK, line_width_pt=1.0, shape_type=MSO_SHAPE.ROUNDED_RECTANGLE)
        card.adjustments[0] = 0.10
        card.name = f"s6_tile_card_{i}"
        bar = bes.add_rect(slide, tx + 0.14, ty + 0.08, tw - 0.28, 0.05, fill_color=acc)
        bar.name = f"s6_tile_bar_{i}"
        placements.append({"slide_num": snum, "name": f"s6_tile_ico_{i}", "svg": str(assets[svg]), "left_in": tx + (tw - 0.56) / 2.0, "top_in": ty + 0.28, "width_in": 0.56, "height_in": 0.56})
        lbl = bes.add_paragraphs(slide, tx + 0.06, ty + 0.98, tw - 0.12, 0.72, [(name, 11.5, True, C_WHITE), (unit, 10.2, False, acc)], space_after_pt=4.0)
        for p in lbl.text_frame.paragraphs:
            p.alignment = PP_ALIGN.CENTER
        lbl.name = f"s6_tile_txt_{i}"

        _anim(anims, snum, f"s6_tile_card_{i}", ANIM_FLOAT, TRIG_CLICK, duration=0.38)
        _anim(anims, snum, f"s6_tile_bar_{i}", ANIM_FLOAT, TRIG_WITH_PREV, duration=0.38)
        _anim(anims, snum, f"s6_tile_ico_{i}", ANIM_FLOAT, TRIG_WITH_PREV, duration=0.38)
        _anim(anims, snum, f"s6_tile_txt_{i}", ANIM_FLOAT, TRIG_WITH_PREV, duration=0.38)
        add_era5_globe_cue(slide, anims, i)


def add_slide6_weather_streak(shapes, points, widths, color, opacity, *, curve=False):
    """Draw a tapered ribbon in slide coordinates."""
    if curve:
        upper, lower = [], []
        for index, ((x, y), width) in enumerate(zip(points, widths, strict=True)):
            x0, y0 = points[max(0, index - 1)]
            x1, y1 = points[min(len(points) - 1, index + 1)]
            length = math.hypot(x1 - x0, y1 - y0)
            nx, ny = -(y1 - y0) / length * width / 2, (x1 - x0) / length * width / 2
            upper.append((x + nx, y + ny))
            lower.append((x - nx, y - ny))
    else:
        dx, dy = points[-1][0] - points[0][0], points[-1][1] - points[0][1]
        length = math.hypot(dx, dy)
        normal_x, normal_y = -dy / length, dx / length
        upper = [(x + normal_x * width / 2, y + normal_y * width / 2) for (x, y), width in zip(points, widths)]
        lower = [(x - normal_x * width / 2, y - normal_y * width / 2) for (x, y), width in zip(points, widths)]
    polygon = [(round(x * 914400), round(y * 914400)) for x, y in upper + list(reversed(lower))]
    builder = shapes.build_freeform(*polygon[0])
    builder.add_line_segments(polygon[1:], close=True)
    streak = builder.convert_to_shape()
    streak.fill.solid()
    streak.fill.fore_color.rgb = RGBColor(*color)
    streak.line.fill.background()
    drawing = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
    fill_color = streak._element.find(f".//{drawing}solidFill/{drawing}srgbClr")
    etree.SubElement(fill_color, f"{drawing}alpha", val=str(opacity))


def add_slide6_wind_and_rain(slide, anims, index):
    wind = index == 2
    for wave in range(3):
        group = slide.shapes.add_group_shape()
        group.name = f"s6_globe_cue_{index}_{wave}"
        if wind:
            for lane in range(9):
                x = (lane % 3) * 3.76 - 0.35 + 0.31 * wave
                y = 0.59 + lane * 0.74 + (wave - 1) * 0.19
                length = 1.48 + ((lane + wave) % 4) * 0.27
                phase = 0.23 + 0.16 * (lane % 4)
                progress = [step / 20 for step in range(21)]
                points = [(x + t * length, y + 0.11 * math.sin((t + phase) * math.tau)) for t in progress]
                widths = [0.009 + 0.035 * math.sin(math.pi * t) for t in progress]
                add_slide6_weather_streak(group.shapes, points, widths, C_ICE, 32000 + 8500 * wave)
            shift, duration, delay = (4.78, -0.11), 1.28, 0.04 + wave * 0.14
        else:
            for lane in range(21):
                x = 0.48 + lane * 0.61 + 0.19 * (wave % 2)
                y = -0.48 + ((lane * 7 + wave * 3) % 17) * 0.41
                length = 0.22 + ((lane + wave * 2) % 5) * 0.063
                points = [(x, y), (x - 0.13 * length, y + length * 0.68),
                          (x - 0.19 * length, y + length)]
                add_slide6_weather_streak(group.shapes, points, (0.003, 0.027, 0.010),
                                         C_ICE, 42000 + ((lane + wave) % 4) * 9500)
            shift, duration, delay = (-0.52, 2.64), 0.94, 0.03 + wave * 0.19
        dx, dy = shift
        _anim(anims, 6, group.name, ANIM_FADE, TRIG_WITH_PREV,
              duration=duration, delay=delay, motion=(dx / bes.SLIDE_W, dy / bes.SLIDE_H))
        _anim(anims, 6, group.name, ANIM_FADE, TRIG_WITH_PREV,
              duration=0.22, delay=delay + duration - 0.18, exit_effect=True)


def add_slide6_atmosphere(slide, anims, index):
    cue = slide.shapes.add_group_shape()
    cue.name = f"s6_globe_cue_{index}_0"
    progress = [point / 40 for point in range(41)]

    if index == 0:  # Heat shimmer rising over the scene.
        for lane in range(14):
            x = 0.57 + 0.94 * lane
            y = 3.00 + ((lane * 7) % 9) * 0.44
            points = [(x + 0.18 * math.sin(t * math.tau + lane), y - (1.7 + 0.18 * (lane % 3)) * t)
                      for t in progress]
            widths = [0.005 + 0.07 * math.sin(math.pi * t) ** 2 for t in progress]
            add_slide6_weather_streak(cue.shapes, points, widths, C_CORAL if lane % 3 else C_GOLD, 45000)
        shift = (0.06, -0.95)
    elif index == 1:  # Pale condensation in low, drifting bands.
        for lane in range(12):
            x = -0.74 + (lane % 4) * 3.43
            y = 1.37 + (lane // 4) * 2.08 + (lane % 3) * 0.23
            points = [(x + 3.7 * t, y + 0.15 * math.sin(t * math.tau + lane)) for t in progress]
            for thickness, opacity in ((0.48, 11000), (0.30, 13500), (0.15, 17000)):
                widths = [0.008 + thickness * math.sin(math.pi * t) ** 2 for t in progress]
                add_slide6_weather_streak(cue.shapes, points, widths, C_TEAL_LIGHT, opacity)
        shift = (0.99, -0.31)
    elif index == 3:  # All vectors track the same bearing.
        for row in range(4):
            for column in range(6):
                x, y = 0.28 + 2.07 * column + 0.19 * (row % 2), 2.18 + 1.41 * row
                shaft = [(x, y), (x + 1.00, y - 0.59)]
                head = [(x + 0.70, y - 0.58), shaft[-1], (x + 0.85, y - 0.32)]
                add_slide6_weather_streak(cue.shapes, shaft, (0.012, 0.052), C_TEAL_LIGHT, 48000)
                add_slide6_weather_streak(cue.shapes, head, (0.023, 0.039, 0.023), C_ICE, 65000)
        shift = (1.24, -0.73)
    elif index == 4:  # A shallow layer sits between the surface and a rising top edge.
        for y, thickness, opacity in ((5.83, 0.06, 39000), (5.14, 0.95, 12000), (4.63, 0.105, 53000)):
            points = [(-0.69 + 14.69 * t, y + 0.21 * math.sin(t * math.tau - 0.6)) for t in progress]
            widths = [0.006 + thickness * math.sin(math.pi * t) for t in progress]
            add_slide6_weather_streak(cue.shapes, points, widths, C_TEAL_LIGHT, opacity)
        shift = (0, -0.61)
    elif index == 6:  # Offset isobars, with uneven spacing across the field.
        for cx, cy, scale in ((2.2, 3.52, 1.0), (10.6, 4.12, 0.92)):
            for ring, radius in enumerate((0.58, 1.04, 1.70, 2.62, 3.55)):
                points = []
                for t in progress:
                    angle = 6.22 * t
                    r = radius * scale * (1 + 0.10 * math.sin(angle * 3 + ring * 0.29))
                    points.append((cx + r * math.cos(angle), cy + 0.78 * r * math.sin(angle)))
                widths = [0.008 + 0.035 * math.sin(math.pi * t) ** 0.35 for t in progress]
                add_slide6_weather_streak(cue.shapes, points, widths, C_ICE, 52000 - ring * 4200, curve=True)
        shift = (0.25, 0.09)
    elif index == 7:  # Sunbeams fan across the slide.
        for ray in range(10):
            x0, y0 = 12.84 + 0.10 * ray, -0.32
            x1, y1 = -1.1 + 1.35 * ray, 5.30 + 0.31 * ray
            points = [(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t) for t in progress]
            for thickness, opacity in ((0.66, 8500), (0.34, 11000), (0.13, 13500)):
                widths = [0.012 + thickness * (0.25 + t) * math.sin(math.pi * t) ** 0.65 for t in progress]
                add_slide6_weather_streak(cue.shapes, points, widths, C_GOLD, opacity)
        shift = (-0.58, 0.52)
    elif index == 8:  # Drift the existing cloud texture over the slide.
        cloud = cue.shapes.add_picture(str(bes.SOURCE_ASSETS_DIR / "warsaw_cloud.png"), Inches(-1.40), Inches(-0.16),
                                       width=Inches(14.75))
        drawing = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
        etree.SubElement(cloud._element.find(f".//{drawing}blip"), f"{drawing}alphaModFix", amt="46000")
        shift = (1.56, 0.10)
    else:  # Layered terrain contours roll up from the lower edge.
        for ridge in range(8):
            points = []
            for t in progress:
                x = -0.63 + 14.52 * t
                profile = (0.62 * math.sin(13 * t + 0.18 * ridge)
                           + 0.33 * math.sin(32 * t - 0.22 * ridge)
                           + 0.14 * math.sin(71 * t + ridge * 0.20))
                points.append((x, 3.23 + ridge * 0.55 - 1.24 * profile))
            widths = [0.009 + 0.045 * math.sin(math.pi * t) ** 0.75 for t in progress]
            add_slide6_weather_streak(cue.shapes, points, widths, C_GOLD, 53000 - ridge * 3350)
        shift = (0.03, -0.51)

    dx, dy = shift
    _anim(anims, 6, cue.name, ANIM_FADE, TRIG_WITH_PREV,
          duration=1.32, delay=0.07, motion=(dx / bes.SLIDE_W, dy / bes.SLIDE_H))
    _anim(anims, 6, cue.name, ANIM_FADE, TRIG_WITH_PREV,
          duration=0.28, delay=1.23, exit_effect=True)


def add_era5_globe_cue(slide, anims, index):
    if index in (2, 5):
        add_slide6_wind_and_rain(slide, anims, index)
    else:
        add_slide6_atmosphere(slide, anims, index)


def build_slide_07_zoom_warsaw_cell(prs: Presentation, assets: dict[str, Path], placements: list[dict], anims: list[dict]) -> None:
    """Morph into the globe, then reveal the Warsaw grid cell."""
    snum = 7
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _init_dark_stage_chrome(slide, SLIDE7_SECTION, snum, title_text=SLIDE7_TITLE)
    title = next(shape for shape in slide.shapes if shape.has_text_frame and shape.text == SLIDE7_TITLE)
    title.name = "s7_title"
    for shape in list(slide.shapes):
        if shape.shape_id != title.shape_id:
            node = shape._element
            node.getparent().remove(node)

    gx, gy = slide7_globe_position()
    globe_name = "!!cin_earth_eu_grid"
    for name, filename in (("s7_satellite_still", "warsaw_approach_still.jpg"),
                           ("s7_satellite_flight", warsaw.PLAYBACK_ASSET)):
        placements.append({"slide_num": snum, "name": name, "svg": str(assets[filename]),
                           "left_in": 0, "top_in": 0, "width_in": 40 / 3,
                           "height_in": bes.SLIDE_H, "behind_content": True})
    placements.append({"slide_num": snum, "name": globe_name, "svg": str(assets["earth_eu_grid.png"]), "left_in": gx, "top_in": gy, "width_in": SLIDE7_GLOBE_SIZE, "height_in": SLIDE7_GLOBE_SIZE, "behind_content": True})
    placements.append({"slide_num": snum, "name": "!!cin_cell_focus", "svg": str(assets["single_cell_flat.svg"]), "left_in": 3.46, "top_in": 2.02, "width_in": 6.40, "height_in": 3.90})
    placements.append({"slide_num": snum, "name": "s7_cell_tilt", "svg": str(assets[cell_tilt.ASSET]),
                       "left_in": 0, "top_in": 0, "width_in": 40 / 3, "height_in": bes.SLIDE_H})
    credit = bes.add_textbox(slide, 0.56, 7.08, 10.35, 0.31, warsaw.ATTRIBUTION,
                            font_size=8.5, color=C_WHITE, valign=MSO_ANCHOR.MIDDLE)
    credit.name = "s7_satellite_credit"
    _anim(anims, snum, "s7_satellite_flight", ANIM_FADE, TRIG_WITH_PREV, duration=0.14)
    _anim(anims, snum, credit.name, ANIM_FADE, TRIG_WITH_PREV, duration=0.22, delay=0.72)
    _anim(anims, snum, globe_name, ANIM_APPEAR, TRIG_WITH_PREV, duration=0.01, delay=0.22, exit_effect=True)
    _anim(anims, snum, "s7_satellite_still", ANIM_APPEAR, TRIG_WITH_PREV, duration=0.01, delay=SLIDE7_REVEAL_DELAY)
    _anim(anims, snum, "s7_satellite_flight", ANIM_APPEAR, TRIG_WITH_PREV, duration=0.01, delay=SLIDE7_REVEAL_DELAY, exit_effect=True)
    _anim(anims, snum, "s7_title", ANIM_FADE, TRIG_WITH_PREV, duration=0.40, delay=SLIDE7_TITLE_DELAY)

    map_overlays = add_warsaw_reference_square(slide, anims)
    diagram_bg = bes.add_rect(slide, 0, 0, 40 / 3, bes.SLIDE_H, fill_color=C_DARK_BG)
    diagram_bg.name = "s7_diagram_background"
    _anim(anims, snum, "s7_cell_tilt", ANIM_APPEAR, TRIG_CLICK, duration=0.01)
    for name in ("s7_satellite_still", credit.name, *map_overlays):
        _anim(anims, snum, name, ANIM_APPEAR, TRIG_WITH_PREV, duration=0.01, delay=0.07, exit_effect=True)
    for name in (diagram_bg.name, "!!cin_cell_focus"):
        _anim(anims, snum, name, ANIM_APPEAR, TRIG_WITH_PREV, duration=0.01, delay=cell_tilt.DURATION)
    _anim(anims, snum, "s7_cell_tilt", ANIM_APPEAR, TRIG_WITH_PREV, duration=0.01,
          delay=cell_tilt.DURATION, exit_effect=True)
    text = bes.add_textbox(slide, 3.05, 6.26, 7.22, 0.50, "Cột khí quyển phía trên ô lưới",
                           font_size=13, bold=True, color=C_WHITE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    text.name = "s7_dim_bot_txt"
    _anim(anims, snum, text.name, ANIM_FADE, TRIG_WITH_PREV, duration=0.25, delay=cell_tilt.DURATION + 0.10)


def slide7_globe_position() -> tuple[float, float]:
    px, py, _ = _project_sphere_point(CELL_CENTER_LAT, CELL_CENTER_LON)
    # Align Warsaw on the zoomed globe with the center of the next exhibit.
    return 6.66 - px / GLOBE_IMG_PX * SLIDE7_GLOBE_SIZE, 3.97 - py / GLOBE_IMG_PX * SLIDE7_GLOBE_SIZE


def add_warsaw_reference_square(slide, anims):
    """Trace a 31 km² sample region on the north-up Mercator view."""
    width = 40 / 3
    cx, cy = width / 2, bes.SLIDE_H / 2
    # Local ground length increases by sec(latitude) under Web Mercator.
    side = cell_tilt.sample_size()
    left, top = cx - side / 2, cy - side / 2
    right, bottom = left + side, top + side
    thickness = 0.018
    overlays = []

    for index, (key, bounds, direction) in enumerate([
        ("top", (left, top, side + thickness, thickness), DIR_RIGHT),
        ("right", (right, top, thickness, side + thickness), DIR_DOWN),
        ("bottom", (left, bottom, side + thickness, thickness), DIR_LEFT),
        ("left", (left, top, thickness, side + thickness), DIR_UP),
    ]):
        edge = bes.add_rect(slide, *bounds, fill_color=C_WHITE)
        edge.name = f"s7_sample_edge_{key}"
        overlays.append(edge.name)
        trigger = TRIG_CLICK if index == 0 else TRIG_WITH_PREV
        _anim(anims, 7, edge.name, ANIM_WIPE, trigger, duration=0.22, delay=index * 0.18, direction=direction)

    labels = [
        ("area", cx - 1.18, bottom + 0.24, "Vùng khoanh khoảng 31 km²", C_GOLD, 0.70),
        ("lat", left - 2.27, cy - 0.18, "Vĩ độ 52,25°N", C_TEAL_LIGHT, 0.34),
        ("lon", cx - 1.18, top - 0.52, "Kinh độ 21,00°E", C_ICE, 0.86),
    ]
    def label(key):
        _, x, y, value, color, delay = next(item for item in labels if item[0] == key)
        w = 2.36 if key != "lat" else 2.10
        text = bes.add_textbox(slide, x + 0.04, y, w - 0.08, 0.37, value, font_size=11.0,
                               bold=True, color=color, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        text.name = f"s7_sample_{key}_text"
        overlays.append(text.name)
        _anim(anims, 7, text.name, ANIM_FADE, TRIG_WITH_PREV, duration=0.23, delay=delay)

    label("area")
    for key, bounds, color, direction, trigger, delay in [
        ("lat", (left + thickness, cy - 0.011, side - thickness, 0.022), C_TEAL_LIGHT, DIR_RIGHT, TRIG_CLICK, 0.0),
        ("lon", (cx - 0.011, top + thickness, 0.022, side - thickness), C_ICE, DIR_DOWN, TRIG_WITH_PREV, 0.52),
    ]:
        axis = bes.add_rect(slide, *bounds, fill_color=color)
        axis.name = f"s7_sample_axis_{key}"
        overlays.append(axis.name)
        _anim(anims, 7, axis.name, ANIM_WIPE, trigger, duration=0.39, delay=delay, direction=direction)
        label(key)
    return overlays


def build_slide_08_cell_vertical_layers(prs: Presentation, assets: dict[str, Path], placements: list[dict], anims: list[dict]) -> None:
    """Slide 8: Morph cell down to surface base -> split vertically into 137 atmospheric levels."""
    snum = 8
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _init_dark_stage_chrome(slide, "04 · CÁC TẦNG KHÍ QUYỂN TRONG 1 Ô LƯỚI", snum, title_text="Bên trong 1 ô lưới ERA5: Chia 137 tầng theo độ cao")

    sx, sw, sh = 2.35, 4.20, 2.5565
    placements.append({"slide_num": snum, "name": "!!cin_cell_focus", "svg": str(assets["single_cell_flat.svg"]), "left_in": sx, "top_in": 4.55, "width_in": sw, "height_in": sh})

    rx = 1.48
    r_line = bes.add_rect(slide, rx, 1.55, 0.035, 4.45, fill_color=C_TEAL_LIGHT)
    r_line.name = "s8_ruler_line"
    r_badge = bes.add_rect(slide, 0.48, 3.36, 1.32, 0.82, fill_color=C_CARD_DARK_ALT, line_color=C_TEAL_LIGHT, line_width_pt=1.4, shape_type=MSO_SHAPE.ROUNDED_RECTANGLE)
    r_badge.adjustments[0] = 0.18
    r_badge.name = "s8_ruler_badge"
    r_btxt = bes.add_paragraphs(slide, 0.52, 3.44, 1.24, 0.68, [("137 tầng", 14.0, True, C_WHITE), ("0 → 80 km", 11.0, True, C_TEAL_LIGHT)], space_after_pt=2.0)
    for p in r_btxt.text_frame.paragraphs:
        p.alignment = PP_ALIGN.CENTER
    r_btxt.name = "s8_ruler_btxt"

    lbl80 = bes.add_textbox(slide, 0.50, 1.45, 0.90, 0.30, "~80 km", font_size=11.0, bold=True, color=C_ICE, align=PP_ALIGN.RIGHT)
    lbl80.name = "s8_lbl_80"
    lbl0 = bes.add_textbox(slide, 0.50, 5.78, 0.90, 0.30, "0 km", font_size=11.0, bold=True, color=C_CORAL, align=PP_ALIGN.RIGHT)
    lbl0.name = "s8_lbl_0"

    _anim(anims, snum, "s8_ruler_line", ANIM_WIPE, TRIG_CLICK, duration=0.50, direction=DIR_UP)
    for nm in ("s8_ruler_badge", "s8_ruler_btxt", "s8_lbl_0", "s8_lbl_80"):
        _anim(anims, snum, nm, ANIM_FADE, TRIG_WITH_PREV, duration=0.40, delay=0.12)

    placements.append({"slide_num": snum, "name": "s8_pillars", "svg": str(assets["layer_column_guides.svg"]), "left_in": sx, "top_in": 1.10, "width_in": sw, "height_in": 6.008})
    placements.append({"slide_num": snum, "name": "s8_slab_mid", "svg": str(assets["layer_slab_mid.svg"]), "left_in": sx, "top_in": 3.40, "width_in": sw, "height_in": sh})
    placements.append({"slide_num": snum, "name": "s8_slab_upper", "svg": str(assets["layer_slab_upper.svg"]), "left_in": sx, "top_in": 2.25, "width_in": sw, "height_in": sh})
    placements.append({"slide_num": snum, "name": "s8_slab_top", "svg": str(assets["layer_slab_top.svg"]), "left_in": sx, "top_in": 1.10, "width_in": sw, "height_in": sh})

    tx, tw, th = 7.15, 5.62, 1.14
    tiers = [
        (1.62, C_WHITE, False, "4. Tầng bình lưu (~80 km · mức 137)", "Đỉnh mô hình khí quyển toàn cầu"),
        (2.94, C_ICE, False, "3. Đối lưu trên (~10–12 km)", "Hoàn lưu lớn & dòng tia trên cao"),
        (4.26, C_TEAL_LIGHT, False, "2. Đối lưu giữa (~3–5 km)", "Hình thành mây, độ ẩm & giáng thủy"),
        (5.58, C_CORAL, True, "1. Lớp biên & Bề mặt (0–2 km)", "Nhiệt 2m, gió 10m, BLH — lấy cho GlobalAirBench"),
    ]
    for idx, (ty, acc, is_surf, head, sub) in enumerate(tiers):
        card = bes.add_rect(slide, tx, ty, tw, th, fill_color=RGBColor(44, 38, 49) if is_surf else C_CARD_DARK, line_color=C_CORAL if is_surf else C_BORDER_DARK, line_width_pt=1.5 if is_surf else 1.0, shape_type=MSO_SHAPE.ROUNDED_RECTANGLE)
        card.adjustments[0] = 0.12
        card.name = f"s8_tier_card_{idx}"
        bar = bes.add_rect(slide, tx + 0.14, ty + 0.18, 0.08, th - 0.36, fill_color=acc)
        bar.name = f"s8_tier_bar_{idx}"
        txt = bes.add_paragraphs(slide, tx + 0.34, ty + 0.18, tw - 0.48, 0.80, [(head, 12.8, True, C_CORAL if is_surf else C_WHITE), (sub, 10.8, False, C_WHITE if is_surf else C_SUB_LIGHT)], space_after_pt=4.0)
        txt.name = f"s8_tier_txt_{idx}"

    # The base and the three slabs advance on separate clicks, from bottom to top.
    for nm in ("s8_tier_card_3", "s8_tier_bar_3", "s8_tier_txt_3"):
        _anim(anims, snum, nm, ANIM_FLOAT, TRIG_WITH_PREV, duration=0.40, delay=0.18)

    _anim(anims, snum, "s8_pillars", ANIM_FADE, TRIG_CLICK, duration=0.40)
    for tier_idx, slab_nm in [(2, "s8_slab_mid"), (1, "s8_slab_upper"), (0, "s8_slab_top")]:
        first_upper = tier_idx == 2
        d = 0.12 if first_upper else 0.0
        _anim(anims, snum, slab_nm, ANIM_FLOAT, TRIG_WITH_PREV if first_upper else TRIG_CLICK, duration=0.45, delay=d)
        _anim(anims, snum, f"s8_tier_card_{tier_idx}", ANIM_FLOAT, TRIG_WITH_PREV, duration=0.40, delay=d)
        _anim(anims, snum, f"s8_tier_bar_{tier_idx}", ANIM_FLOAT, TRIG_WITH_PREV, duration=0.40, delay=d)
        _anim(anims, snum, f"s8_tier_txt_{tier_idx}", ANIM_FLOAT, TRIG_WITH_PREV, duration=0.40, delay=d)


def build_slide_09_living_instruments_and_beams(prs: Presentation, assets: dict[str, Path], placements: list[dict], anims: list[dict]) -> None:
    """Slide 9: 4-stage live 3D isometric animated diorama progressing bottom -> top (Island/Rig/Ship -> Balloon -> Plane -> Satellite)."""
    snum = 9
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _init_dark_stage_chrome(slide, "05 · QUAN TRẮC ĐA TẦNG QUANH Ô LƯỚI", snum, title_text="Quan trắc đa tầng trong 1 ô lưới: Từ mặt biển đến quỹ đạo vệ tinh")

    # Left/Center stage: 4 progressive 3D animated diorama GIFs stacked cleanly (`680x460` aspect ratio)
    dx, dy, dw, dh = 0.52, 1.44, 7.78, 5.26
    diorama_stages = [
        ("s9_diorama_1", "s9_diorama_1_surface.gif", None),
        ("s9_diorama_2", "s9_diorama_2_balloon.gif", TRIG_CLICK),
        ("s9_diorama_3", "s9_diorama_3_plane.gif", TRIG_CLICK),
        ("s9_diorama_4", "s9_diorama_4_satellite.gif", TRIG_CLICK),
    ]
    for nm, gfile, trig in diorama_stages:
        placements.append({"slide_num": snum, "name": nm, "svg": str(assets[gfile]), "left_in": dx, "top_in": dy, "width_in": dw, "height_in": dh})

    # Bottom caption under diorama
    bot_note = bes.add_textbox(
        slide,
        dx,
        6.78,
        dw,
        0.30,
        "Mô phỏng 3D chuyển động thực: tàu chạy quanh đảo & giàn khoan → bóng thám không → máy bay → vệ tinh quét",
        font_size=10.0,
        bold=False,
        color=C_SUB_LIGHT,
        align=PP_ALIGN.CENTER,
    )
    bot_note.name = "s9_bot_note"

    # Right stage: 4 visual altitude cards ordered physically top -> bottom (`y=[1.52, 2.82, 4.12, 5.42]`),
    # triggered BOTTOM -> TOP synchronized cleanly with the diorama layers!
    rx, rw, rh = 8.54, 4.26, 1.14
    card_specs = [
        # tier_id, y, accent, dev_key, svg, bcol, head, sub, trig_click_idx
        ("surface", 5.42, C_CORAL, "station", "obs_station.svg", C_TEAL, "1. Mặt đất & Biển (0 m)", "Trạm trên đảo, giàn khoan & tàu chạy quanh biển", 0),
        ("balloon", 4.12, C_TEAL_LIGHT, "balloon", "obs_balloon.svg", C_TEAL, "2. Đối lưu giữa (~4 km)", "Bóng thám không bay lên đo ẩm, áp & nhiệt", 1),
        ("plane", 2.82, C_ICE, "plane", "obs_plane.svg", C_NAVY, "3. Đối lưu trên (~11 km)", "Máy bay bay ngang đo gió tia & nhiệt tầng cao", 2),
        ("sat", 1.52, C_GOLD, "sat", "obs_satellite.svg", C_NAVY, "4. Quỹ đạo (~80+ km)", "Vệ tinh bay quét bức xạ, mây & toàn cột dọc", 3),
    ]

    for idx, (tid, ty, acc, dev_key, svg, bcol, head, sub, click_idx) in enumerate(card_specs):
        card = bes.add_rect(
            slide,
            rx,
            ty,
            rw,
            rh,
            fill_color=RGBColor(44, 38, 49) if tid == "surface" else C_CARD_DARK,
            line_color=acc,
            line_width_pt=1.3 if tid in ("surface", "sat") else 1.0,
            shape_type=MSO_SHAPE.ROUNDED_RECTANGLE,
        )
        card.adjustments[0] = 0.12
        card.name = f"s9_tier_{tid}_card"

        bar = bes.add_rect(slide, rx + 0.12, ty + 0.18, 0.07, rh - 0.36, fill_color=acc)
        bar.name = f"s9_tier_{tid}_bar"

        bsz, isz = 0.60, 0.34
        bx, by = rx + 0.30, ty + (rh - bsz) / 2.0
        bg = bes.add_rect(slide, bx, by, bsz, bsz, fill_color=bcol, line_color=acc, line_width_pt=1.1, shape_type=MSO_SHAPE.OVAL)
        bg.name = f"!!dev_{dev_key}_bg"
        placements.append({"slide_num": snum, "name": f"!!dev_{dev_key}_ico", "svg": str(assets[svg]), "left_in": bx + (bsz - isz) / 2.0, "top_in": by + (bsz - isz) / 2.0, "width_in": isz, "height_in": isz})

        txt = bes.add_paragraphs(
            slide,
            rx + 1.04,
            ty + 0.16,
            rw - 1.18,
            0.84,
            [(head, 12.2, True, acc), (sub, 10.2, False, C_WHITE)],
            space_after_pt=3.0,
            line_spacing=1.16,
        )
        txt.name = f"s9_tier_{tid}_txt"

        # Click 1..3 reveals diorama stage AND its corresponding right card together!
        if click_idx > 0:
            d_nm = f"s9_diorama_{click_idx + 1}"
            _anim(anims, snum, d_nm, ANIM_FADE, TRIG_CLICK, duration=0.45)
            _anim(anims, snum, card.name, ANIM_FLOAT, TRIG_WITH_PREV, duration=0.40, delay=0.08)
            _anim(anims, snum, bar.name, ANIM_FLOAT, TRIG_WITH_PREV, duration=0.40, delay=0.08)
            _anim(anims, snum, bg.name, ANIM_FLOAT, TRIG_WITH_PREV, duration=0.40, delay=0.08)
            _anim(anims, snum, f"!!dev_{dev_key}_ico", ANIM_FLOAT, TRIG_WITH_PREV, duration=0.40, delay=0.08)
            _anim(anims, snum, txt.name, ANIM_FLOAT, TRIG_WITH_PREV, duration=0.40, delay=0.08)

    bes.add_notes(
        slide,
        "Slide 9 — Mô hình 3D chuyển động thực xuất hiện từ dưới thấp lên cao:\n"
        "- Mở slide: Bề mặt biển & hòn đảo sống động (trạm mặt đất phát sóng trên đảo, giàn khoan ngoài khơi, tàu nghiên cứu chạy vòng quanh đảo & giàn khoan kèm sóng nước).\n"
        "- Click 1: Tầng đối lưu giữa (~4 km) hiện ra với mây trôi và bóng thám không bay lên kèm tia tín hiệu.\n"
        "- Click 2: Tầng đối lưu trên (~11 km) hiện máy bay bay ngang qua để lại vệt khói và quét tia đo.\n"
        "- Click 3: Tầng quỹ đạo trên cùng hiện vệ tinh bay quét dải đo rộng khắp cột khí quyển.",
    )


def add_slide10_flow(slide, anims, stage):
    """Trace the input, assimilation steps, and output without adding clicks."""
    if stage == 1:
        for index, (y, delay, color) in enumerate(((2.87, 0.46, C_TEAL_LIGHT),
                                                  (3.97, 0.60, C_GOLD),
                                                  (5.07, 0.74, C_TEAL_LIGHT))):
            rule = bes.add_rect(slide, 4.89, y, 4.02, 0.022, fill_color=color)
            rule.name = f"s10_flow_step_{index}"
            _anim(anims, 10, rule.name, ANIM_WIPE, TRIG_WITH_PREV,
                  duration=0.31, delay=delay, direction=DIR_RIGHT)
        return

    x = 3.40 if stage == 0 else 9.44
    for index in range(3):
        pulse = bes.add_rect(slide, x, 3.321, 0.058, 0.058,
                             fill_color=C_WHITE, shape_type=MSO_SHAPE.OVAL)
        pulse.name = f"s10_flow_{stage}_{index}"
        delay = (0.52 if stage == 0 else 0.29) + index * 0.13
        _anim(anims, 10, pulse.name, ANIM_FADE, TRIG_WITH_PREV,
              duration=0.40, delay=delay, motion=(0.31 / bes.SLIDE_W, 0.0))
        _anim(anims, 10, pulse.name, ANIM_FADE, TRIG_WITH_PREV,
              duration=0.12, delay=delay + 0.39, exit_effect=True)
    if stage == 2:
        for index in range(6):
            mark = bes.add_rect(slide, 10.14, 2.80 + 0.54 * index, 0.025, 0.20,
                                fill_color=C_TEAL_LIGHT)
            mark.name = f"s10_flow_record_{index}"
            _anim(anims, 10, mark.name, ANIM_FADE, TRIG_WITH_PREV,
                  duration=0.18, delay=0.54 + index * 0.09)


def build_slide_10_cell_synthesis_and_output(prs: Presentation, assets: dict[str, Path], placements: list[dict], anims: list[dict]) -> None:
    """Slide 10: Morph 5 device badges + cell pedestal into 3-column 4D-Var synthesis & final output record."""
    snum = 10
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _init_dark_stage_chrome(slide, "06 · TỔNG HỢP TRONG 1 Ô LƯỚI", snum, title_text="Trong 1 ô lưới: Thu thập đo đạc → Điều chỉnh 4D-Var → Xuất dữ liệu")

    # Left Column: 5 Device badges MORPH cleanly from Slide 9! Cards & labels fade/float cleanly
    lx, lw = 0.52, 2.76
    h1 = bes.add_textbox(slide, lx, 1.44, lw, 0.30, "1. ĐO ĐẠC QUANH Ô LƯỚI", font_size=11.0, bold=True, color=C_GOLD)
    h1.name = "s10_h1"
    _anim(anims, snum, "s10_h1", ANIM_FADE, TRIG_CLICK, duration=0.30)

    obs_specs = [
        ("sat", "obs_satellite.svg", C_NAVY, "Vệ tinh (bức xạ, mây)"),
        ("station", "obs_station.svg", C_TEAL, "Trạm khí tượng mặt đất"),
        ("balloon", "obs_balloon.svg", C_TEAL, "Bóng thám không (cao độ)"),
        ("ship", "obs_ship.svg", C_NAVY, "Tàu & phao biển"),
        ("plane", "obs_plane.svg", C_NAVY, "Máy bay (gió, nhiệt cao)"),
    ]
    for i, (key, svg, bcol, lbl) in enumerate(obs_specs):
        oy = 1.82 + i * 0.72
        c = bes.add_rect(slide, lx, oy, lw, 0.62, fill_color=C_CARD_DARK, line_color=C_BORDER_DARK, line_width_pt=1.0, shape_type=MSO_SHAPE.ROUNDED_RECTANGLE)
        c.adjustments[0] = 0.14
        c.name = f"s10_obs_card_{i}"
        # `!!dev_*` arrive via Morph -> NO entrance anim on `!!dev_*`!
        bg = bes.add_rect(slide, lx + 0.10, oy + 0.10, 0.42, 0.42, fill_color=bcol, line_color=C_TEAL_LIGHT, line_width_pt=0.9, shape_type=MSO_SHAPE.OVAL)
        bg.name = f"!!dev_{key}_bg"
        placements.append({"slide_num": snum, "name": f"!!dev_{key}_ico", "svg": str(assets[svg]), "left_in": lx + 0.18, "top_in": oy + 0.18, "width_in": 0.26, "height_in": 0.26})

        t = bes.add_textbox(slide, lx + 0.60, oy, lw - 0.68, 0.62, lbl, font_size=10.2, bold=True, color=C_WHITE, valign=MSO_ANCHOR.MIDDLE)
        t.name = f"s10_obs_txt_{i}"
        d = i * 0.05
        _anim(anims, snum, f"s10_obs_card_{i}", ANIM_FADE, TRIG_WITH_PREV, duration=0.35, delay=d)
        _anim(anims, snum, f"s10_obs_txt_{i}", ANIM_FADE, TRIG_WITH_PREV, duration=0.35, delay=d)

    arr1 = bes.add_rect(slide, 3.38, 3.18, 0.42, 0.34, fill_color=C_GOLD, shape_type=MSO_SHAPE.RIGHT_ARROW)
    arr1.name = "s10_arr1"
    _anim(anims, snum, "s10_arr1", ANIM_WIPE, TRIG_WITH_PREV, duration=0.30, delay=0.22, direction=DIR_RIGHT)

    # Morphed single cell pedestal below center panel
    placements.append({"slide_num": snum, "name": "!!cin_cell_focus", "svg": str(assets["single_cell_flat.svg"]), "left_in": 5.38, "top_in": 5.44, "width_in": 2.46, "height_in": 1.49})
    ped_lbl = bes.add_textbox(slide, 4.90, 6.92, 3.42, 0.30, "Ô lưới 52,25°N, 21,00°E · Warsaw (137 tầng)", font_size=10.2, bold=True, color=C_TEAL_LIGHT, align=PP_ALIGN.CENTER)
    ped_lbl.name = "s10_ped_lbl"
    _anim(anims, snum, "s10_ped_lbl", ANIM_FADE, TRIG_WITH_PREV, duration=0.35)

    add_slide10_flow(slide, anims, 0)

    # Click 2: Center column (4D-Var synthesis & adjustment)
    cx, cw = 3.90, 5.42
    h2 = bes.add_textbox(slide, cx, 1.44, cw, 0.30, "2. TỔNG HỢP & ĐIỀU CHỈNH GIÁ TRỊ (4D-VAR 12H)", font_size=11.0, bold=True, color=C_TEAL_LIGHT)
    h2.name = "s10_h2"
    _anim(anims, snum, "s10_h2", ANIM_FADE, TRIG_CLICK, duration=0.30)

    cpanel = bes.add_rect(slide, cx, 1.82, cw, 3.52, fill_color=C_CARD_DARK, line_color=C_TEAL_LIGHT, line_width_pt=1.5, shape_type=MSO_SHAPE.ROUNDED_RECTANGLE)
    cpanel.adjustments[0] = 0.06
    cpanel.name = "s10_center_panel"
    _anim(anims, snum, "s10_center_panel", ANIM_FADE, TRIG_WITH_PREV, duration=0.35)

    steps_4dvar = [
        (2.00, "loop_clock.svg", "1. Dự báo nền (12h trước)", "Mô hình vật lý ước tính tại ô  →  11,4°C", C_CARD_DARK_ALT, C_BORDER_DARK, 0.08),
        (3.10, "icon_adjust.svg", "2. So khớp & Điều chỉnh", "Đối chiếu thực đo → chỉnh −0,6°C (cân bằng gió, ẩm)", C_CARD_DARK_ALT, C_GOLD, 0.22),
        (4.20, "icon_check_light.svg", "3. Giá trị tái lập tối ưu", "Khớp số đo thực tế + đúng vật lý  →  10,8°C", C_CARD_HIGHLIGHT, C_TEAL_LIGHT, 0.36),
    ]
    for i, (ry, svg, head, detail, bg, bcol, dly) in enumerate(steps_4dvar):
        sc = bes.add_rect(slide, cx + 0.18, ry, cw - 0.36, 0.96, fill_color=bg, line_color=bcol, line_width_pt=1.1, shape_type=MSO_SHAPE.ROUNDED_RECTANGLE)
        sc.adjustments[0] = 0.12
        sc.name = f"s10_step_card_{i}"
        placements.append({"slide_num": snum, "name": f"s10_step_ico_{i}", "svg": str(assets[svg]), "left_in": cx + 0.34, "top_in": ry + 0.22, "width_in": 0.50, "height_in": 0.50})
        st = bes.add_paragraphs(slide, cx + 0.98, ry + 0.14, cw - 1.26, 0.72, [(head, 12.2, True, C_WHITE), (detail, 10.3, False, C_GOLD if i == 1 else C_TEAL_LIGHT)], space_after_pt=3.0)
        st.name = f"s10_step_txt_{i}"
        _anim(anims, snum, f"s10_step_card_{i}", ANIM_FLOAT, TRIG_WITH_PREV, duration=0.38, delay=dly)
        _anim(anims, snum, f"s10_step_ico_{i}", ANIM_FLOAT, TRIG_WITH_PREV, duration=0.38, delay=dly)
        _anim(anims, snum, f"s10_step_txt_{i}", ANIM_FLOAT, TRIG_WITH_PREV, duration=0.38, delay=dly)

    add_slide10_flow(slide, anims, 1)

    # Click 3: Right column (Concrete synthesized record output)
    arr2 = bes.add_rect(slide, 9.42, 3.18, 0.42, 0.34, fill_color=C_TEAL_LIGHT, shape_type=MSO_SHAPE.RIGHT_ARROW)
    arr2.name = "s10_arr2"
    _anim(anims, snum, "s10_arr2", ANIM_WIPE, TRIG_CLICK, duration=0.30, direction=DIR_RIGHT)

    rx, rw = 9.94, 2.86
    h3 = bes.add_textbox(slide, rx, 1.44, rw, 0.30, "3. DỮ LIỆU TỔNG HỢP RA", font_size=11.0, bold=True, color=C_TEAL_LIGHT)
    h3.name = "s10_h3"
    _anim(anims, snum, "s10_h3", ANIM_FADE, TRIG_WITH_PREV, duration=0.30)

    out_card = bes.add_rect(slide, rx, 1.82, rw, 4.90, fill_color=C_CARD_HIGHLIGHT, line_color=C_TEAL_LIGHT, line_width_pt=1.5, shape_type=MSO_SHAPE.ROUNDED_RECTANGLE)
    out_card.adjustments[0] = 0.06
    out_card.name = "s10_out_card"
    _anim(anims, snum, "s10_out_card", ANIM_FLOAT, TRIG_WITH_PREV, duration=0.42, delay=0.10)

    out_hdr = bes.add_paragraphs(slide, rx + 0.16, 1.96, rw - 0.32, 0.64, [("1 dòng ERA5 · 03:00 UTC", 12.5, True, C_WHITE), ("Ô 52,25°N, 21,00°E", 10.2, True, C_TEAL_LIGHT)], space_after_pt=2.0)
    out_hdr.name = "s10_out_hdr"
    _anim(anims, snum, "s10_out_hdr", ANIM_FADE, TRIG_WITH_PREV, duration=0.35, delay=0.16)

    for i, row_txt in enumerate([
        "Nhiệt độ: 10,8°C",
        "Độ ẩm: 74%",
        "Gió: 3,4 m/s (245°)",
        "Lớp biên: 540 m",
        "Mưa: 0,0 mm · 1015 hPa",
        "+ Bức xạ, Mây, Độ cao",
    ]):
        ry = 2.68 + i * 0.54
        rp = bes.add_rect(slide, rx + 0.16, ry, rw - 0.32, 0.44, fill_color=C_CARD_DARK, line_color=C_BORDER_DARK, line_width_pt=0.8, shape_type=MSO_SHAPE.ROUNDED_RECTANGLE)
        rp.adjustments[0] = 0.18
        rp.name = f"s10_out_pill_{i}"
        rt = bes.add_textbox(slide, rx + 0.28, ry, rw - 0.56, 0.44, row_txt, font_size=10.5, bold=True, color=C_WHITE, valign=MSO_ANCHOR.MIDDLE)
        rt.name = f"s10_out_ptxt_{i}"
        d = 0.18 + i * 0.05
        _anim(anims, snum, f"s10_out_pill_{i}", ANIM_FLOAT, TRIG_WITH_PREV, duration=0.35, delay=d)
        _anim(anims, snum, f"s10_out_ptxt_{i}", ANIM_FLOAT, TRIG_WITH_PREV, duration=0.35, delay=d)

    out_foot = bes.add_rect(slide, rx + 0.16, 6.02, rw - 0.32, 0.52, fill_color=C_TEAL, shape_type=MSO_SHAPE.ROUNDED_RECTANGLE)
    out_foot.adjustments[0] = 0.20
    out_foot.name = "s10_out_foot"
    out_ft = bes.add_textbox(slide, rx + 0.22, 6.02, rw - 0.44, 0.52, "→ Nối sang trạm OpenAQ", font_size=11.0, bold=True, color=C_WHITE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    out_ft.name = "s10_out_ft"
    _anim(anims, snum, "s10_out_foot", ANIM_ZOOM, TRIG_WITH_PREV, duration=0.35, delay=0.45)
    _anim(anims, snum, "s10_out_ft", ANIM_FADE, TRIG_WITH_PREV, duration=0.35, delay=0.45)
    add_slide10_flow(slide, anims, 2)


# ---------------------------------------------------------------------------
# Morph Transition XML, Deck Reordering & PowerPoint COM Execution
# ---------------------------------------------------------------------------
def apply_morph_transition_xml(slide, duration_ms: int = 900) -> None:
    """Attach native PowerPoint Morph (byObject) transition with clean fade fallback."""
    ns_p = "http://schemas.openxmlformats.org/presentationml/2006/main"
    ns_mc = "http://schemas.openxmlformats.org/markup-compatibility/2006"
    ns_p14 = "http://schemas.microsoft.com/office/powerpoint/2010/main"
    ns_p159 = "http://schemas.microsoft.com/office/powerpoint/2015/09/main"

    sld = slide._element
    for child in list(sld):
        if child.tag in (f"{{{ns_p}}}transition", f"{{{ns_mc}}}AlternateContent"):
            sld.remove(child)

    alt = etree.fromstring(
        f'<mc:AlternateContent xmlns:mc="{ns_mc}" xmlns:p="{ns_p}" xmlns:p14="{ns_p14}" xmlns:p159="{ns_p159}">'
        '  <mc:Choice Requires="p159">'
        f'    <p:transition spd="med" p14:dur="{duration_ms}" advClick="1">'
        '      <p159:morph option="byObject"/>'
        "    </p:transition>"
        "  </mc:Choice>"
        "  <mc:Fallback>"
        f'    <p:transition spd="med" p14:dur="{duration_ms}" advClick="1">'
        "      <p:fade/>"
        "    </p:transition>"
        "  </mc:Fallback>"
        "</mc:AlternateContent>"
    )
    clr = sld.find(f"{{{ns_p}}}clrMapOvr")
    anchor = clr if clr is not None else sld.find(f"{{{ns_p}}}cSld")
    anchor.addnext(alt)


def _replace_text_preserve_format(shape, old_text: str, new_text: str) -> bool:
    """Replace `old_text` with `new_text` across runs in a text frame."""
    if not shape.has_text_frame:
        return False
    changed = False
    for p in shape.text_frame.paragraphs:
        for r in p.runs:
            if old_text in r.text:
                r.text = r.text.replace(old_text, new_text)
                changed = True
    return changed


def _resolve_writable_out_path() -> Path:
    """Return `OUT_PPTX` if writable; otherwise fall back to `GlobalAirBench_EDA_v4_ERA5_Morph_v2.pptx`."""
    try:
        if OUT_PPTX.exists():
            with OUT_PPTX.open("r+b"):
                pass
        return OUT_PPTX
    except PermissionError:
        alt = OUT_PPTX.with_stem(f"{OUT_PPTX.stem}_v2")
        print(f"Note: {OUT_PPTX.name} is open/locked in PowerPoint; writing updated deck to {alt.name}")
        return alt


def _collect_existing_assets() -> dict[str, Path]:
    """Reuse already generated assets in `ICONS_DIR`."""
    paths = {p.name: p for p in ICONS_DIR.iterdir() if p.is_file()}
    required = {
        "earth_reveal_360.gif", "earth_era5_grid_wrap_spin.gif", "s9_diorama_4_satellite.gif",
        "single_cell_flat.svg", warsaw.PLAYBACK_ASSET,
        "warsaw_approach_still.jpg", cell_tilt.ASSET,
    }
    if not required.issubset(paths.keys()):
        raise FileNotFoundError("Cached assets incomplete; run without --reuse-assets")
    return paths


def prepare_copied_deck(assets: dict[str, Path], out_pptx: Path) -> tuple[list[dict], list[dict]]:
    """Build the 8-slide streamlined v5 EDA deck directly from `global_air_quality_v5.parquet`,
    renumber Slides 3..8 to `11 / 16` .. `16 / 16`, insert 8 animated Morph slides (Slides 3..10),
    apply Morph XML on Slides 3..10, and write `icon_placements.json` & `animations.json`.
    """
    bes.TOTAL_SLIDES = TOTAL_SLIDES_OUT
    prs, _ = bes.build_base_v5_presentation()
    orig_count = len(prs.slides)
    if orig_count != 8:
        raise RuntimeError(f"Expected 8 base slides from build_base_v5_presentation(), got {orig_count}")

    n_added = 8
    for idx in range(2, orig_count):
        old_num = idx + 1
        new_num = old_num + n_added
        old_footer = f"{old_num:02d} / {TOTAL_SLIDES_OUT:02d}"
        new_footer = f"{new_num:02d} / {TOTAL_SLIDES_OUT:02d}"
        for shp in prs.slides[idx].shapes:
            _replace_text_preserve_format(shp, old_footer, new_footer)

    placements: list[dict] = []
    anims: list[dict] = []

    build_slide_03_globe_reveal_europe(prs, assets, placements, anims)
    build_slide_04_station_measures(prs, assets, placements, anims)
    build_slide_05_wrap_and_spin_era5_grid(prs, assets, placements, anims)
    build_slide_06_era5_grid_provides(prs, assets, placements, anims)
    build_slide_07_zoom_warsaw_cell(prs, assets, placements, anims)
    build_slide_08_cell_vertical_layers(prs, assets, placements, anims)
    build_slide_09_living_instruments_and_beams(prs, assets, placements, anims)
    build_slide_10_cell_synthesis_and_output(prs, assets, placements, anims)

    # Reorder: original 1..2, then appended 8..15, then original 3..8 (2..7)
    sld_id_lst = prs.slides._sldIdLst
    entries = list(sld_id_lst)
    new_order = entries[:2] + entries[8:16] + entries[2:8]
    for e in entries:
        sld_id_lst.remove(e)
    for e in new_order:
        sld_id_lst.append(e)

    # Morph on Slides 3..10 (0-based indices 2..9)
    for s_idx in range(2, 10):
        duration_ms = SLIDE7_MORPH_MS if s_idx == 6 else 900
        apply_morph_transition_xml(prs.slides[s_idx], duration_ms=duration_ms)

    prs.save(str(out_pptx))
    PLACEMENTS_JSON.write_text(json.dumps(placements, indent=2, ensure_ascii=False), encoding="utf-8")
    ANIMATIONS_JSON.write_text(json.dumps(anims, indent=2, ensure_ascii=False), encoding="utf-8")
    return placements, anims


def run_powerpoint_com_postprocess(out_pptx: Path) -> None:
    """Invoke PowerPoint COM script to embed media, apply animations, verify Morph, and export PNGs."""
    if not PS1_SCRIPT.exists():
        raise FileNotFoundError(f"PowerPoint script not found: {PS1_SCRIPT}")

    preview_dir = bes.BUILD_DIR / "previews"
    preview_dir.mkdir(parents=True, exist_ok=True)

    cmd = [
        "powershell",
        "-NoProfile",
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(PS1_SCRIPT),
        "-PptxPath",
        str(out_pptx),
        "-PlacementsJson",
        str(PLACEMENTS_JSON),
        "-AnimationsJson",
        str(ANIMATIONS_JSON),
        "-PreviewDir",
        str(preview_dir),
    ]
    res = subprocess.run(cmd, check=False, capture_output=True, text=True)
    if res.stdout:
        print(res.stdout.strip())
    if res.stderr:
        print(res.stderr.strip(), file=sys.stderr)
    if res.returncode != 0:
        raise RuntimeError(f"PowerPoint COM postprocess failed with exit code {res.returncode}")


def main() -> None:
    """Build the animated Morph deck, embed its media, and apply final walkthrough edits."""
    from polish_eda_walkthrough import polish_eda_walkthrough
    from refine_eda_motion import refine_eda_motion

    reuse = "--reuse-assets" in sys.argv[1:]
    assets = _collect_existing_assets() if reuse else generate_all_visual_assets()
    print(f"{'Reused' if reuse else 'Generated'} {len(assets)} visual assets in {ICONS_DIR}")

    out_pptx = _resolve_writable_out_path()
    placements, anims = prepare_copied_deck(assets, out_pptx)
    print(f"Prepared {TOTAL_SLIDES_OUT}-slide deck at {out_pptx} ({len(placements)} media, {len(anims)} animations)")

    run_powerpoint_com_postprocess(out_pptx)
    finish_weather_motion(out_pptx, anims)
    embed_warsaw_tilt_frames(out_pptx, ICONS_DIR)
    embed_era5_motion(out_pptx)
    refine_eda_motion(out_pptx)
    polish_eda_walkthrough(out_pptx)
    print("Completed PowerPoint COM embedding, animation sequencing, Morph verification, and PNG preview export.")


if __name__ == "__main__":
    main()
