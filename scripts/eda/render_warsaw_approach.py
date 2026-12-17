"""Render a georeferenced, north-up satellite approach to the Warsaw ERA5 cell."""

import argparse
import math
import shutil
import subprocess
from io import BytesIO
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import numpy as np
import cv2
from PIL import Image, ImageFilter


ENDPOINT = "https://tiles.maps.eox.at/wms"
SPANS = (3_400_000, 1_240_000, 440_000, 210_000, 100_000)
VIEWS = ("europe", "central", "regional", "intermediate", "local")
FRAME_RATE = 30
APPROACH_FRAMES = 204
FRAME_SIZE = (1920, 1080)
CAMERA_SIZE = (1600, 900)
FINAL_SPAN = 84_000
SAMPLE_AREA_KM2 = 31
CLOUD_TEXTURE = "warsaw_cloud.png"
EARTH_TEXTURE = "earth_blue_marble.jpg"
PLAYBACK_ASSET = "warsaw_earth_zoom.gif"
EARTH_URL = ("https://assets.science.nasa.gov/content/dam/science/esd/eo/images/bmng/"
             "bmng-topography-bathymetry/july/world.topo.bathy.200407.3x5400x2700.jpg")
EARTH_RADIUS = 6_378_137
START_HEIGHT = 6_300_000
TARGET_LAT, TARGET_LON = 52.25, 21.00
STATION_LAT, STATION_LON = 52.238607, 20.990778
FOCAL_RATIO = 0.82
ATTRIBUTION = (
    "NASA Earth Observatory · Sentinel-2 cloudless (s2maps.eu), EOX IT Services GmbH · "
    "Contains modified Copernicus Sentinel data 2016 & 2017"
)


def load_view(width_m, cache):
    if cache is not None and cache.exists():
        with Image.open(cache) as raster:
            return raster.convert("RGB")
    radius = 6_378_137
    x = radius * math.radians(21.00)
    y = radius * math.log(math.tan(math.pi / 4 + math.radians(52.25) / 2))
    half_w, half_h = width_m / 2, width_m * 9 / 32
    parameters = {
        "SERVICE": "WMS", "VERSION": "1.1.1", "REQUEST": "GetMap",
        "LAYERS": "s2cloudless_3857", "STYLES": "", "SRS": "EPSG:3857",
        "BBOX": ",".join(map(str, (x - half_w, y - half_h, x + half_w, y + half_h))),
        "WIDTH": 1920, "HEIGHT": 1080, "FORMAT": "image/jpeg",
    }
    request = Request(f"{ENDPOINT}?{urlencode(parameters)}", headers={"User-Agent": "GlobalAirBench presentation map"})
    with urlopen(request, timeout=35) as response, Image.open(BytesIO(response.read())) as raster:
        if raster.size != (1920, 1080):
            raise ValueError(f"Unexpected WMS image dimensions: {raster.size}")
        return raster.convert("RGB")


def crop_view(raster, source_span, camera_span, size):
    w, h = raster.size
    fraction = camera_span / source_span
    left, top = w * (1 - fraction) / 2, h * (1 - fraction) / 2
    box = left, top, w - left, h - top
    return raster.transform(size, Image.Transform.EXTENT, box, Image.Resampling.BICUBIC)


def smoothstep(u):
    return u * u * (3 - 2 * u)


def camera_view(views, span, size):
    frame = crop_view(views[0], SPANS[0], span, size)
    for raster, source_span in zip(views[1:], SPANS[1:]):
        if span <= source_span:
            factor = min(1.0, (1.0 - span / source_span) / 0.12)
            frame = Image.blend(frame, crop_view(raster, source_span, span, size), smoothstep(factor))
    return frame


def grade(raster, dim):
    """Keep the landscape readable while reserving contrast for the slide labels."""
    w, h = raster.size
    x = np.linspace(-1, 1, w, dtype=np.float32)[None, :]
    y = np.linspace(-1, 1, h, dtype=np.float32)[:, None]
    vignette = np.clip(1.0 - 0.15 * (x * x + y * y) - 0.20 * np.abs(y) ** 4, 0.48, 1.0)
    alpha = (1.0 - dim * vignette)[..., None]
    backdrop = np.array((13, 26, 40), dtype=np.float32)
    colors = np.asarray(raster, dtype=np.float32)
    return Image.fromarray((colors * (1.0 - alpha) + backdrop * alpha).astype(np.uint8))


def eased(u, start, end):
    return smoothstep(min(1.0, max(0.0, (u - start) / (end - start))))


def cloud_layer(cloud, size, zoom, drift_x, drift_y, opacity, blur):
    w, h = cloud.size
    cx, cy = w * (0.50 + drift_x), h * (0.50 + drift_y)
    half_w, half_h = w / (2 * zoom), h / (2 * zoom)
    layer = cloud.transform(size, Image.Transform.EXTENT,
                            (cx - half_w, cy - half_h, cx + half_w, cy + half_h),
                            Image.Resampling.BICUBIC)
    if blur:
        layer = layer.filter(ImageFilter.GaussianBlur(blur))
    layer.putalpha(layer.getchannel("A").point(lambda value: round(value * opacity)))
    return layer


def globe_view(globe, position, globe_inches):
    """Match the opening shot to the zoomed globe on slide 7."""
    slide_w, slide_h = 40 / 3, 7.5
    frame_size = (round(globe_inches * FRAME_SIZE[0] / slide_w),) * 2
    globe_scale = globe.resize(frame_size, Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", FRAME_SIZE, (17, 32, 49, 255))
    offset = (round(position[0] * FRAME_SIZE[0] / slide_w), round(position[1] * FRAME_SIZE[1] / slide_h))
    canvas.alpha_composite(globe_scale, offset)
    return canvas.convert("RGB")


class EarthCamera:
    """Project each viewport ray onto Earth and use the same coordinates for all imagery."""

    def __init__(self, marble, views):
        self.marble = np.asarray(marble)
        self.views = [np.asarray(view) for view in views]
        width, height = CAMERA_SIZE
        self.focal = width * FOCAL_RATIO
        self.x = (np.arange(width, dtype=np.float32)[None, :] - width / 2) / self.focal
        self.y = (height / 2 - np.arange(height, dtype=np.float32)[:, None]) / self.focal
        self.center_x = EARTH_RADIUS * math.radians(TARGET_LON)
        self.center_y = self.mercator_y(math.radians(TARGET_LAT))
        self.finish_height = FINAL_SPAN * self.focal / width * math.cos(math.radians(TARGET_LAT))

    @staticmethod
    def mercator_y(latitude):
        return EARTH_RADIUS * np.arcsinh(np.tan(latitude))

    @staticmethod
    def sample(raster, map_x, map_y):
        return cv2.remap(raster, map_x.astype(np.float32), map_y.astype(np.float32),
                         cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

    def coordinates(self, height, aim, roll):
        lat0 = math.radians(35 + (TARGET_LAT - 35) * aim)
        lon0 = math.radians(16 + (TARGET_LON - 16) * aim)
        sin_lat, cos_lat = math.sin(lat0), math.cos(lat0)
        point_lat = math.radians(TARGET_LAT)
        dlon = math.radians(TARGET_LON) - lon0
        dx = math.cos(point_lat) * math.sin(dlon)
        dy = math.sin(point_lat) * cos_lat - math.cos(point_lat) * math.cos(dlon) * sin_lat
        dz = math.sin(point_lat) * sin_lat + math.cos(point_lat) * math.cos(dlon) * cos_lat
        observer = 1.0 + height / EARTH_RADIUS
        cs, sn = math.cos(roll), math.sin(roll)
        ray_x = self.x * cs - self.y * sn + dx / (observer - dz)
        ray_y = self.x * sn + self.y * cs + dy / (observer - dz)
        c = observer**2 - 1
        limb = 1.0 - c * (ray_x * ray_x + ray_y * ray_y)
        hit = c / (observer + np.sqrt(np.maximum(0, limb)))
        x, y, z = hit * ray_x, hit * ray_y, observer - hit
        latitude = np.arcsin(np.clip(y * cos_lat + z * sin_lat, -1.0, 1.0))
        longitude = lon0 + np.arctan2(x, z * cos_lat - y * sin_lat)
        return latitude, longitude, limb

    def frame(self, height, aim, roll):
        latitude, longitude, limb = self.coordinates(height, aim, roll)
        w, h = CAMERA_SIZE
        footprint = height * w / self.focal / math.cos(math.radians(TARGET_LAT))
        visible = limb > 0
        lat = np.clip(latitude, -1.48, 1.48)
        mx = EARTH_RADIUS * longitude - self.center_x
        my = self.center_y - self.mercator_y(lat)
        chosen = next((i for i in range(len(SPANS)-1, -1, -1) if footprint < 0.86 * SPANS[i]), -1)

        def blue_marble():
            mh, mw = self.marble.shape[:2]
            base = self.sample(self.marble, ((longitude / (2 * math.pi) + 0.5) % 1.0) * (mw - 1),
                               (0.5 - latitude / math.pi) * (mh - 1)).astype(np.float32)
            # Keep a narrow blue atmospheric rim at the physical horizon.
            air = np.exp(-np.abs(limb) * 31)[..., None]
            space = np.array((6.0, 14.0, 25.0), dtype=np.float32)
            blue = np.array((33.0, 95.0, 145.0), dtype=np.float32)
            outside = space + air * blue * 0.48
            lit = base * (0.82 + 0.18 * np.sqrt(np.maximum(0, limb))[..., None]) + air * blue * 0.24
            return np.where(visible[..., None], lit, outside)

        def satellite(index):
            raster, span = self.views[index], SPANS[index]
            iw, ih = raster.shape[1], raster.shape[0]
            image = self.sample(raster, (mx / span + 0.5) * iw - 0.5,
                                (my / (span * 9 / 16) + 0.5) * ih - 0.5)
            return image.astype(np.float32)

        if chosen < 0:
            image = blue_marble()
        else:
            detail = satellite(chosen)
            fit = eased(1.0 - footprint / SPANS[chosen], 0.17, 0.38)
            if fit == 1:
                image = detail
            else:
                previous = satellite(chosen - 1) if chosen else blue_marble()
                image = previous * (1 - fit) + detail * fit
        return Image.fromarray(np.clip(image, 0, 255).astype(np.uint8)).resize(FRAME_SIZE, Image.Resampling.LANCZOS)


def closing_blur(frame, opacity):
    if opacity <= 0.02:
        return frame
    raster = np.asarray(frame)
    w, h = frame.size
    average = raster.astype(np.float32) * 0.50
    for offset in (-1.0, -0.5, 0.5, 1.0):
        s = 1.0 + offset * opacity * 0.038
        matrix = np.array(((s, 0, (1.0 - s) * w / 2), (0, s, (1.0 - s) * h / 2)), dtype=np.float32)
        average += cv2.warpAffine(raster, matrix, (w, h), borderMode=cv2.BORDER_REFLECT_101) * 0.125
    return Image.fromarray(average.astype(np.uint8))


def render(output, cache_dir=None, encoder="ffmpeg", globe_position=None, globe_inches=14.5, *, asset_dir=None):
    asset_dir = output if asset_dir is None else asset_dir
    views = [load_view(span, cache_dir / f"{label}.jpg" if cache_dir else None)
             for label, span in zip(VIEWS, SPANS)]
    with Image.open(asset_dir / CLOUD_TEXTURE) as asset:
        cloud = asset.convert("RGBA").resize(FRAME_SIZE, Image.Resampling.LANCZOS)
        far_cloud = cloud.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    with Image.open(output / "earth_eu_grid.png") as image:
        globe = image.convert("RGBA")
    earth_asset = asset_dir / EARTH_TEXTURE
    if not earth_asset.exists():
        earth_asset = output / EARTH_TEXTURE
    if not earth_asset.exists():
        with urlopen(EARTH_URL, timeout=35) as response:
            earth_asset.write_bytes(response.read())
    with Image.open(earth_asset) as earth:
        camera = EarthCamera(earth.convert("RGB"), views)
    if globe_position is None:
        raise ValueError("The first movie frame must match the slide's globe geometry")
    opening = globe_view(globe, globe_position, globe_inches)
    still = grade(camera_view(views, FINAL_SPAN, FRAME_SIZE), dim=0.75)
    opening.save(output / "warsaw_approach_poster.jpg", quality=95, subsampling=0)
    still.save(output / "warsaw_approach_still.jpg", quality=95, subsampling=0)
    ffmpeg = shutil.which(str(encoder))
    if not ffmpeg:
        raise FileNotFoundError(f"Cannot locate FFmpeg at {encoder}")
    command = [
        ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{FRAME_SIZE[0]}x{FRAME_SIZE[1]}", "-r", str(FRAME_RATE), "-i", "pipe:0", "-an",
        "-c:v", "libx264", "-preset", "fast", "-crf", "17", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(output / "warsaw_approach.mp4"),
    ]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as process:
        assert process.stdin is not None
        try:
            for i in range(APPROACH_FRAMES):
                u = i / (APPROACH_FRAMES - 1)
                if u >= 0.94:
                    frame = still
                else:
                    progress = eased(u, 0.025, 0.91)
                    height = START_HEIGHT * (camera.finish_height / START_HEIGHT) ** progress
                    roll = math.radians(8 * eased(u, 0.12, 0.48) - 8 * eased(u, 0.50, 0.88))
                    view = camera.frame(height, eased(u, 0.07, 0.33), roll)
                    if progress > 0.25:
                        view = grade(view, dim=1 - 0.25 * eased(progress, 0.25, 0.97))
                    startup = eased(u, 0.02, 0.12)
                    frame = Image.blend(opening, view, startup) if startup < 1 else view
                    motion = eased(u, 0.20, 0.39) * (1 - eased(u, 0.64, 0.84))
                    frame = closing_blur(frame, motion)
                    cloud_cover = 0.66 * eased(u, 0.25, 0.44) * (1 - eased(u, 0.49, 0.75))
                    if cloud_cover > 0:
                        frame = frame.convert("RGBA")
                        drift = eased(u, 0.24, 0.76)
                        frame = Image.alpha_composite(frame, cloud_layer(
                            far_cloud, FRAME_SIZE, 1.08 + 1.05 * drift, -0.024 * drift,
                            -0.10 * drift, 0.45 * cloud_cover, 2.4))
                        frame = Image.alpha_composite(frame, cloud_layer(
                            cloud, FRAME_SIZE, 1.08 + 2.45 * drift, 0.082 * drift,
                            0.04 * drift, 0.99 * cloud_cover, 1.2 + 3.0 * cloud_cover)).convert("RGB")
                    finish = eased(u, 0.85, 0.94)
                    if finish:
                        frame = Image.blend(frame, still, finish)
                process.stdin.write(frame.tobytes())
        finally:
            process.stdin.close()
        if process.wait() != 0:
            raise RuntimeError("Could not encode the Warsaw approach")
    subprocess.run([
        ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", str(output / "warsaw_approach.mp4"),
        "-filter_complex", "[0:v]fps=25,scale=1120:630:flags=lanczos,split[a][b];"
        "[a]palettegen=stats_mode=full:max_colors=192[p];[b][p]paletteuse=dither=bayer:bayer_scale=4",
        "-loop", "-1", str(output / PLAYBACK_ASSET),
    ], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--cache-dir", type=Path)
    parser.add_argument("--asset-dir", type=Path)
    parser.add_argument("--encoder", default="ffmpeg")
    parser.add_argument("--globe-left", type=float, required=True)
    parser.add_argument("--globe-top", type=float, required=True)
    args = parser.parse_args()
    render(args.output, args.cache_dir, args.encoder, (args.globe_left, args.globe_top), asset_dir=args.asset_dir)
