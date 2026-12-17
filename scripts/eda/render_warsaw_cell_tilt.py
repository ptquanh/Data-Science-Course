"""Animate the marked satellite footprint into the existing ERA5 slab drawing."""

import math
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageColor, ImageDraw

from render_warsaw_approach import FINAL_SPAN, SAMPLE_AREA_KM2, TARGET_LAT, eased


ASSET = "warsaw_cell_tilt.gif"
DURATION = 1.72
SLIDE_SIZE = (40 / 3, 7.5)
CELL_BOX = (3.46, 2.02, 6.40, 3.90)
SIZE = (1280, 720)
NAVY = (17, 32, 49)
GOLD = (255, 209, 102)


def sample_size():
    return 1000 * math.sqrt(SAMPLE_AREA_KM2) / math.cos(math.radians(TARGET_LAT)) * SLIDE_SIZE[0] / FINAL_SPAN


def color_mix(a, b, u):
    return tuple(round(x + (y-x) * u) for x, y in zip(a, b))


def render(assets: Path):
    with Image.open(assets / "warsaw_approach_still.jpg") as original:
        satellite = original.convert("RGB").resize(SIZE, Image.Resampling.LANCZOS)
    width, height = SIZE
    side = sample_size() * width / SLIDE_SIZE[0]
    origin = np.array([[(width-side)/2, (height-side)/2], [(width+side)/2, (height-side)/2],
                       [(width+side)/2, (height+side)/2], [(width-side)/2, (height+side)/2]],
                      dtype=np.float32)
    x, y, w, h = CELL_BOX
    x, y = x * width / SLIDE_SIZE[0], y * height / SLIDE_SIZE[1]
    w, h = w * width / SLIDE_SIZE[0], h * height / SLIDE_SIZE[1]
    scale = np.array([w/460, h/280])
    target = np.array([[230, 42], [420, 130], [230, 218], [40, 130]]) * scale + [x, y]
    tex = np.asarray(satellite)
    dark = Image.new("RGB", SIZE, NAVY)
    slab_fill = color_mix(NAVY, (22, 125, 141), .45)
    frames = []

    for i in range(43):
        u = i / 42
        pose = eased(u, 0, 1)
        quad = origin + (target - origin) * pose
        geometry = [tuple(p) for p in quad]
        depth = 18 * scale[1] * eased(u, .20, .90)
        background = Image.blend(satellite, dark, eased(u, .04, .68))
        if depth > 0.8:
            draw = ImageDraw.Draw(background)
            for j, k, fill in ((3, 2, "#3C3222"), (2, 1, "#292216")):
                side_wall = [geometry[j], geometry[k], (quad[k, 0], quad[k, 1] + depth),
                             (quad[j, 0], quad[j, 1] + depth)]
                draw.polygon(side_wall, fill=fill)
                draw.line(side_wall + [side_wall[0]], fill=GOLD, width=3, joint="curve")
        if u < .79:
            transform = cv2.getPerspectiveTransform(origin, quad.astype(np.float32))
            patch = Image.fromarray(cv2.warpPerspective(tex, transform, SIZE))
            surface = Image.blend(patch, Image.new("RGB", SIZE, slab_fill), eased(u, .12, .79))
        else:
            surface = Image.new("RGB", SIZE, slab_fill)
        mask = Image.new("L", SIZE)
        ImageDraw.Draw(mask).polygon(geometry, fill=255)
        background.paste(surface, (0, 0), mask)
        draw = ImageDraw.Draw(background)
        rim = color_mix((255, 255, 255), GOLD, eased(u, .12, .62))
        draw.line(geometry + [geometry[0]], fill=rim, width=round(2 + 2 * pose), joint="curve")
        grid = color_mix(slab_fill, (148, 161, 130), eased(u, .39, .84))
        for t in (.25, .50, .75):
            for a, b, c, d in ((0, 1, 3, 2), (0, 3, 1, 2)):
                start, end = quad[a] * (1-t) + quad[b]*t, quad[c]*(1-t) + quad[d]*t
                if t == .50 and u < .43:
                    cyan = (116, 213, 232) if b == 3 else (190, 229, 245)
                    draw.line((tuple(start), tuple(end)), fill=color_mix(cyan, grid, eased(u, .05, .43)),
                              width=2)
                elif u >= .38:
                    draw.line((tuple(start), tuple(end)), fill=grid, width=2)
        dot = eased(u, .61, .94)
        if dot > 0:
            cx, cy = quad.mean(axis=0)
            radius = 8 * scale[0] * dot
            halo = radius * 2
            draw.ellipse((cx-halo, cy-halo, cx+halo, cy+halo), fill=color_mix(slab_fill, GOLD, .35))
            draw.ellipse((cx-radius, cy-radius, cx+radius, cy+radius), fill=(255, 138, 92),
                         outline=(255, 243, 196), width=3)
        frames.append(background.quantize(colors=160))
    frames[0].save(assets / ASSET, save_all=True, append_images=frames[1:],
                   duration=[40]*42+[520], disposal=1, optimize=True)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assets", type=Path)
    render(parser.parse_args().assets)
