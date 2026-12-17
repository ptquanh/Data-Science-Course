"""Render and embed short weather animations for the ERA5 presentation."""
from copy import copy, deepcopy
from io import BytesIO
from itertools import count
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED
import os

import numpy as np
from lxml import etree
from PIL import Image, ImageDraw

from build_eda_insights import OFFICE_REL, PACKAGE_REL, rels_part, slide_parts, xml, xml_bytes
from embed_warsaw_film import A, P


WIDTH, HEIGHT = 704, 396
INTERVAL, FRAME_COUNT = 48, 32
VARIABLES = (0, 1, 3, 4, 6, 7, 8, 9)
Y, X = np.mgrid[0:HEIGHT, 0:WIDTH].astype(np.float32)
X /= WIDTH
Y /= HEIGHT


def noise_field(seed):
    rng = np.random.default_rng(seed)
    values = np.zeros((HEIGHT + 144, WIDTH + 168), dtype=np.float32)
    for columns, rows, weight in ((7, 5, .48), (17, 10, .28), (31, 18, .15), (78, 42, .07), (143, 78, .02)):
        sample = Image.fromarray(rng.integers(0, 256, (rows, columns), dtype=np.uint8))
        values += weight * np.asarray(sample.resize((values.shape[1], values.shape[0]), Image.Resampling.BICUBIC)) / 255
    return values


def advect(field, u, v):
    # Fractional sampling avoids stepping across the screen a pixel at a time.
    i, j = int(u), int(v)
    a, b = u-i, v-j
    region = field[j:j+HEIGHT+1, i:i+WIDTH+1]
    return ((1-b) * ((1-a)*region[:-1, :-1] + a*region[:-1, 1:])
            + b * ((1-a)*region[1:, :-1] + a*region[1:, 1:]))


def smooth(lo, hi, value):
    fraction = np.clip((value-lo)/(hi-lo), 0, 1)
    return fraction * fraction * (3 - 2*fraction)


def rgba(color, coverage):
    frame = np.empty((HEIGHT, WIDTH, 4), dtype=np.uint8)
    frame[:,:,:3] = np.clip(color, 0, 255)
    frame[:,:,3] = (255 * np.clip(coverage, 0, 1)).astype(np.uint8)
    return Image.fromarray(frame)


def render_frame(variable, t, field, detail):
    envelope = smooth(0, .14, t) * (1 - smooth(.74, 1, t))
    drift = advect(field, 145-105*t, 33+21*t)
    finer = advect(detail, 36+85*t, 38+43*t)
    mixed = .77*drift + .23*finer

    if variable == 0:
        # Soft warm air plumes with moving, alternating bright and dark edges.
        phase = (42*X + 11*Y + 5*mixed + 2.1*np.sin(10*Y+4*X-6*t))
        plumes = smooth(.43, .68, mixed) * smooth(.05, .72, Y)
        shimmer = np.sin(phase)
        shade = np.stack((203 + 52*shimmer, 133 + 53*shimmer, 96 + 45*shimmer), axis=-1)
        return rgba(shade, envelope * plumes * (.10 + .32*np.abs(shimmer)**3))

    if variable == 1:
        # Low condensation fills hollows in thin bands, diffusing at the edges.
        base = .30+.55*Y + .11*np.sin(33*Y + 2*X - 3*t)
        vapor = smooth(.44, .71, .73*mixed + .27*base)
        vapor *= .43 + .57*smooth(.25, .84, Y)
        return rgba((195, 224, 233), envelope * vapor * .59)

    if variable == 3:
        # Direction is consistent across the wind field. Heads advance along fixed streamlines.
        image = Image.new("RGBA", (WIDTH, HEIGHT))
        draw = ImageDraw.Draw(image)
        for lane in range(13):
            y0 = .02 + .091*lane
            for segment in range(4):
                head = (segment * .31 + .023*(lane % 5) + .52*t) % 1.24 - .12
                tail = head - (.07 + .012*(lane % 4))
                coordinates = []
                for x in np.linspace(tail, head, 18):
                    y = y0 + .27 - .30*x + .020*np.sin(9*x+lane*.38)
                    coordinates.append((x*WIDTH, y*HEIGHT))
                for i, (start, end) in enumerate(zip(coordinates, coordinates[1:])):
                    draw.line((start,end), (177,226,246,int(envelope*(22 + 161*(i/16)**1.5))), width=1+(lane%3==0))
                x,y = coordinates[-1]
                draw.line(((x-7,y-2),(x,y),(x-4,y+5)), (212,244,250,int(envelope*169)), width=1)
        return image

    if variable == 4:
        # Vertical mixing rises into a moving cap, with quieter air just above.
        top = .77 - .31*smooth(.10, .74, t) + .041*np.sin(8*X + 5*mixed)
        air = smooth(-.018, .08, Y-top)*smooth(.98,.78,Y)*smooth(.31,.65,mixed)
        cap = np.exp(-((Y-top)/.018)**2)*(.29+.47*smooth(.27,.73,mixed))
        return rgba((135,217,232), envelope * (.47*air + .39*cap))

    if variable == 6:
        # Contours deform around two broad pressure systems.
        contours = np.zeros_like(X)
        for cx, cy, scale in ((.22, .48, 1), (.80,.54,.88)):
            dx, dy = (X-cx+.037*t), (Y-cy-.028*np.sin(t*4))
            distance = np.sqrt(dx**2 + (.69*dy)**2) / scale
            distance += .014*np.sin(26*Y + 8*X-.91*t) + .042*(mixed-.5)
            for radius in (.060,.101,.157,.223,.308):
                contour = np.exp(-((distance-radius)/.00155)**2)
                contours = np.maximum(contours, contour * (.66+.34*np.cos(38*distance+6*mixed)**2))
        return rgba((179,228,245), envelope * contours * .61)

    if variable == 7:
        # Soft shafts of scattered sunlight move as the atmospheric openings shift.
        angle = np.arctan2(Y+.19, 1.09-X)
        rays = np.zeros_like(X)
        for spoke in range(10):
            center = .28 + .143*spoke + .023*np.sin(3.3*t + spoke*.72)
            rays += np.exp(-((angle-center)/(.023+.008*(spoke%4)))**2) * (.55+.45*np.sin(1.3*t+spoke*.84)**2)
        length = np.hypot((1.09-X), .65*(Y+.19))
        grain = .40+.60*smooth(.28,.69,mixed)
        return rgba((255,222,161), envelope * np.clip(rays,0,1) * grain * (.64-.31*length))

    if variable == 8:
        # Two independently advected densities drive color, shadow, and coverage.
        clouds = smooth(.44, .68, mixed + .030*np.sin(12*X+7*Y-3*t))
        shadow = np.pad(clouds[:-3, :-8], ((3, 0), (8, 0)), mode='edge')
        highlight = smooth(-.020,.055, clouds-shadow)
        brightness = 116 + 110*highlight + 20*smooth(.32,.9,clouds)
        color = np.stack((brightness*.91, brightness*.96, brightness), axis=-1)
        return rgba(color, envelope*clouds*(.28 + .36*highlight))

    # Surface relief with moving oblique light and a rise from the lower part of the slide.
    crest = .85 - .40*smooth(.06,.71,t) + .073*np.sin(16*X+1.3*t) + .054*np.sin(45*X+2.3*mixed)
    hills = smooth(-.006,.020,Y-crest) * (1-smooth(.84,1.06,Y))
    height = .68*drift + .32*finer + .033*np.sin(64*X+30*Y+8*drift)
    normals = 12 * (height-np.roll(np.roll(height,2,axis=1),2,axis=0))
    light = np.clip(.61 + normals + .12*np.sin(1.9*t), .18, .89)
    iso = np.maximum(0,np.cos(180*height))**25
    color = np.stack((74 + 137*light, 88 + 121*light, 86 + 85*light), axis=-1)
    return rgba(color, envelope * hills * (.16 + .50*light + .18*iso))


def frames(variable):
    field, detail = noise_field(39+variable), noise_field(113+variable)
    for i in range(FRAME_COUNT):
        image = render_frame(variable, (i+1)/(FRAME_COUNT+1), field, detail)
        # Quantized alpha/RGB keeps each frame light enough for native PowerPoint sequencing.
        encoded = BytesIO()
        image.quantize(colors=144, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE).save(encoded, 'PNG')
        yield encoded.getvalue()


def animation_blocks(slide):
    return [group.find(f"./{P}cTn/{P}childTnLst/{P}par/{P}cTn/{P}childTnLst")
            for group in slide.find(f".//{P}cTn[@nodeType='mainSeq']/{P}childTnLst")]


def picture_and_templates(reference):
    group = animation_blocks(reference)[3]
    names = {n.get("id"):n.get("name") for n in reference.iter(P+"cNvPr")}
    blocks = [e for e in group if names[e.find(f".//{P}spTgt").get("spid")] == "s7_tilt_frame_00"]
    enter, leave = (next(e for e in blocks if e[0].get("presetClass") == phase) for phase in ("entr","exit"))
    props = next(n for n in reference.iter(P+"cNvPr") if n.get("name") == "s7_tilt_frame_00")
    return props.getparent().getparent(), enter, leave


def embed_era5_motion(deck, destination=None):
    destination = deck if destination is None else destination
    with TemporaryDirectory(dir=destination.parent) as folder:
        revised = Path(folder) / destination.name
        with ZipFile(deck) as original:
            parts = slide_parts(original)
            part = parts[5]
            relpart = rels_part(part)
            slide, rels = xml(original,part), xml(original,relpart)
            picture, show, hide = picture_and_templates(xml(original,parts[6]))
            tree = slide.find(f"./{P}cSld/{P}spTree")
            groups = animation_blocks(slide)
            names = {n.get("id"): n.get("name") for n in tree.iter(P+"cNvPr")}
            next_shape = count(max(map(int,names)) + 1)
            next_timing = count(1+max(int(n.get("id")) for n in slide.iter(P+"cTn")))
            images = {}
            dimensions = xml(original, 'ppt/presentation.xml').find(f'./{P}sldSz')
            image_link = f"{{{OFFICE_REL}}}embed"

            def event(template, sid, delay):
                block = deepcopy(template)
                root = block[0]
                root.set("nodeType","withEffect")
                root.find(f"./{P}stCondLst/{P}cond").set("delay",str(delay))
                for target in root.iter(P+"spTgt"):
                    target.set("spid",sid)
                for timing in root.iter(P+"cTn"):
                    timing.set("id",str(next(next_timing)))
                return block

            for variable in VARIABLES:
                group = groups[variable+1]
                target = next(sid for sid,name in names.items() if name == f"s6_globe_cue_{variable}_0")
                existing = next(n for n in tree.iter(P+"cNvPr") if n.get("id")==target)
                tree.remove(existing.getparent().getparent())
                for block in list(group):
                    if block.find(f".//{P}spTgt").get("spid") == target:
                        group.remove(block)
                builds = slide.find(f"{P}timing/{P}bldLst")
                if builds is not None:
                    for build in list(builds):
                        if build.get("spid") == target:
                            builds.remove(build)
                for index, payload in enumerate(frames(variable)):
                    filename = f"era5_motion_{variable:02}_{index:02}.png"
                    images[f"ppt/media/{filename}"] = payload
                    rid = f"rIdEra5Motion{variable:02}Frame{index:02}"
                    etree.SubElement(rels,f"{{{PACKAGE_REL}}}Relationship",Id=rid,
                                     Type=OFFICE_REL+"/image",Target=f"../media/{filename}")
                    frame = deepcopy(picture)
                    props = frame.find(f".//{P}cNvPr")
                    sid = str(next(next_shape))
                    props.set("id",sid)
                    props.set("name",f"s6_motion_{variable:02}_{index:02}")
                    frame.find(f".//{A}blip").set(image_link,rid)
                    # Present the overlay edge-to-edge without scaling or cropping the slide itself.
                    xfrm = frame.find(f"./{P}spPr/{A}xfrm")
                    xfrm.find(f"{A}off").attrib.update({'x':'0','y':'0'})
                    xfrm.find(f"{A}ext").attrib.update({'cx':dimensions.get('cx'),'cy':dimensions.get('cy')})
                    ext = tree.find(P+"extLst")
                    tree.insert(len(tree) if ext is None else tree.index(ext),frame)
                    start = 45 + index*INTERVAL
                    group.append(event(show,sid,start))
                    group.append(event(hide,sid,start+INTERVAL+2))

            obsolete_media = 'ppt/media/slide6_weather_cloud.png'
            # Existing PPTX revisions used a single cloud image with this explicit relationship.
            for rel in list(rels):
                if rel.get("Id") == "rIdSlide6Clouds":
                    rels.remove(rel)
            # The builder can supply an equivalent cloud using a normal image relationship.
            live = {node.get(image_link) for node in slide.iter(A+"blip")}
            for rel in list(rels):
                if rel.get("Type") == OFFICE_REL+"/image" and rel.get("Id") not in live:
                    rels.remove(rel)
            assert [names[e.find(f".//{P}spTgt").get("spid")] for group in groups for e in group
                    if e[0].get("nodeType") == "clickEffect"] == [f"s6_tile_card_{i}" for i in range(10)]
            changes = {part:xml_bytes(slide), relpart:xml_bytes(rels)}
            with ZipFile(revised,"w",compression=ZIP_DEFLATED) as output:
                for entry in original.infolist():
                    if entry.filename != obsolete_media:
                        data = changes[entry.filename] if entry.filename in changes else original.read(entry)
                        output.writestr(copy(entry),data)
                for name,data in images.items():
                    output.writestr(name,data)
        os.replace(revised,destination)
