"""Bind the Warsaw tilt to the third click using timed PowerPoint pictures."""

from copy import copy, deepcopy
from io import BytesIO
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from lxml import etree as E
from PIL import Image

from build_eda_insights import OFFICE_REL, PACKAGE_REL, related_part, rels_part, slide_parts, xml, xml_bytes
from embed_warsaw_film import A, P
from render_warsaw_cell_tilt import ASSET


FRAME_INTERVAL = 80
FRAME_COUNT = 22


def compile_frames(slide, rels, slide_part, gif):
    tree = slide.find(f".//{P}spTree")
    timing = slide.find(f"{P}timing")
    groups = timing.find(f".//{P}cTn[@nodeType='mainSeq']/{P}childTnLst")
    manual = groups[3].find(f"./{P}cTn/{P}childTnLst/{P}par/{P}cTn/{P}childTnLst")
    props = {n.get("name"): n for n in tree.iter(f"{P}cNvPr")}
    tilt_prop = props["s7_cell_tilt"]
    tilt_id = tilt_prop.get("id")
    tilt_picture = tilt_prop.getparent().getparent()
    background = props["s7_diagram_background"].getparent().getparent()
    image_link = f"{{{OFFICE_REL}}}embed"
    old_rid = tilt_picture.find(f".//{A}blip").get(image_link)
    old_rel = next(r for r in rels if r.get("Id") == old_rid)
    old_gif = related_part(slide_part, old_rel)
    rels.remove(old_rel)
    tree.remove(tilt_picture)

    keys = [(block, block.find(f".//{P}spTgt").get("spid")) for block in manual]
    enter, leave = [block for block, target in keys if target == tilt_id]
    assert enter[0].get("nodeType") == "clickEffect" and leave[0].get("presetClass") == "exit"
    next_shape = max(int(p.get("id")) for p in props.values()) + 1
    next_timing = max(int(node.get("id")) for node in timing.iter(f"{P}cTn")) + 1
    manual.remove(enter)
    manual.remove(leave)

    def effect(template, shape_id, delay, trigger):
        nonlocal next_timing
        block = deepcopy(template)
        node, = block
        node.set("nodeType", trigger)
        node.find(f"./{P}stCondLst/{P}cond").set("delay", str(delay))
        node.find(f".//{P}spTgt").set("spid", shape_id)
        for timed in node.iter(f"{P}cTn"):
            timed.set("id", str(next_timing))
            next_timing += 1
        return block

    images = {}
    with Image.open(gif) as motion:
        last = motion.n_frames - 1
        for index in range(FRAME_COUNT):
            motion.seek(round(last * index / (FRAME_COUNT - 1)))
            encoded = BytesIO()
            motion.convert("RGB").save(encoded, format="JPEG", quality=90, subsampling=0)
            filename = f"warsaw_tilt_{index:02}.jpeg"
            images[f"ppt/media/{filename}"] = encoded.getvalue()
            rid = f"rIdWarsawTiltFrame{index:02}"
            E.SubElement(rels, f"{{{PACKAGE_REL}}}Relationship", Id=rid, Type=OFFICE_REL + "/image",
                         Target=f"../media/{filename}")
            picture = deepcopy(tilt_picture)
            definition = picture.find(f".//{P}cNvPr")
            sid = str(next_shape + index)
            definition.set("name", f"s7_tilt_frame_{index:02}")
            definition.set("id", sid)
            picture.find(f".//{A}blip").set(image_link, rid)
            tree.insert(tree.index(background), picture)
            show = effect(enter, sid, index * FRAME_INTERVAL, "clickEffect" if index == 0 else "withEffect")
            if index == 0:
                manual.insert(0, show)
            else:
                manual.append(show)
            # Reveal the newer layer first, then hide the previous layer.
            end = index * FRAME_INTERVAL + FRAME_INTERVAL + 18
            manual.append(effect(leave, sid, end, "withEffect"))

    if (builds := timing.find(f"{P}bldLst")) is not None:
        for item in list(builds):
            if item.get("spid") == tilt_id:
                builds.remove(item)
    delay_path = f"./{P}cTn/{P}stCondLst/{P}cond"
    manual[:] = sorted(manual, key=lambda block: int(block.find(delay_path).get("delay")))
    return images, old_gif


def embed_warsaw_tilt_frames(deck: Path, asset_dir: Path):
    with TemporaryDirectory(dir=deck.parent) as folder:
        revised = Path(folder) / deck.name
        with ZipFile(deck) as base:
            part = slide_parts(base)[6]
            relpart = rels_part(part)
            slide, rels = xml(base, part), xml(base, relpart)
            images, old_gif = compile_frames(slide, rels, part, asset_dir / ASSET)
            changed = {part: xml_bytes(slide), relpart: xml_bytes(rels)}
            with ZipFile(revised, "w", compression=ZIP_DEFLATED) as result:
                for member in base.infolist():
                    if member.filename != old_gif:
                        content = changed[member.filename] if member.filename in changed else base.read(member)
                        result.writestr(copy(member), content)
                for name, payload in images.items():
                    result.writestr(name, payload)
        os.replace(revised, deck)
