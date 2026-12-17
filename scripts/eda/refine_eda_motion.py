"""Apply the presentation's OpenAQ reveals and the ERA5 layer handoff."""

from copy import deepcopy
from pathlib import Path
from posixpath import basename, dirname, join, normpath
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from lxml import etree as ET

from build_eda_insights import slide_parts, xml, xml_bytes


P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
P14 = "{http://schemas.microsoft.com/office/powerpoint/2010/main}"
EMU = 914400


def shapes(slide):
    return {
        props.get("name"): props.getparent().getparent()
        for props in slide.iter(f"{P}cNvPr") if props.getparent().getparent().tag != f"{P}spTree"
    }


def properties(shape):
    return shape.find(f"./*/{P}cNvPr")


def transform(shape):
    return shape.find(f"{P}spPr/{A}xfrm")


def set_text(shape, old, new):
    for run in shape.iter(f"{A}t"):
        if old in run.text:
            run.text = run.text.replace(old, new)
            return
    raise ValueError(f"Slide text not found: {old}")


def timeline(slide):
    main = slide.find(f".//{P}cTn[@nodeType='mainSeq']")
    return main.find(f"{P}childTnLst")


def effects(click):
    return click.find(f"{P}cTn/{P}childTnLst/{P}par/{P}cTn/{P}childTnLst")


def effect_node(effect):
    return effect.find(f"{P}cTn")


def target_id(effect):
    return effect.find(f".//{P}spTgt").get("spid")


def set_delay(effect, delay):
    effect_node(effect).find(f"{P}stCondLst/{P}cond").set("delay", str(delay))


def edit_open_aq(slide, slide_width):
    items = shapes(slide)
    if "s4_map_latitude" not in items:
        return

    set_text(items["s4_globe_sub"], "6 cột gốc đo & thu thập tại trạm", "Trạm quan trắc Warsaw, Ba Lan")
    set_text(items["s4_h1"], "1. ĐỊNH DANH, VỊ TRÍ & THỜI GIAN ĐO (4 CỘT)", "1. VỊ TRÍ, MÃ TRẠM VÀ GIỜ ĐO")
    for index, technical_name in enumerate(("station_id", "latitude", "longitude", "datetime_utc")):
        set_text(items[f"s4_meta_txt_{index}"], f" ({technical_name})", "")

    for role in ("card", "txt", "ico"):
        station = transform(items[f"s4_meta_{role}_0"]).find(f"{A}off")
        longitude = transform(items[f"s4_meta_{role}_2"]).find(f"{A}off")
        station.attrib["y"], longitude.attrib["y"] = longitude.get("y"), station.get("y")

    axes = ("latitude", "latitude_label", "longitude", "longitude_label")
    old_axes = [items[f"s4_map_{name}"] for name in axes]
    axis_ids = {properties(shape).get("id") for shape in old_axes}
    for shape in old_axes:
        shape.getparent().remove(shape)

    sequence = timeline(slide)
    first, second = effects(sequence[1]), effects(sequence[2])
    for group in (first, second):
        for effect in list(group):
            if target_id(effect) in axis_ids:
                group.remove(effect)

    latitude, longitude = list(first)[1:], list(second)
    for effect in longitude:
        first.append(effect)
        set_delay(effect, 90)
    for index, effect in enumerate(latitude):
        second.append(effect)
        set_delay(effect, 0)
        effect_node(effect).set("nodeType", "clickEffect" if index == 0 else "withEffect")

    next_id = 1 + max(int(node.get("id")) for node in sequence.iter(f"{P}cTn"))
    pollution_effects = list(effects(sequence[5]))
    for index in (0, 1):
        start = 300 + index * 1150
        duration = 720
        item = lambda role: items[f"s4_poll_{role}_{index}"]
        by_role = {
            role: next(e for e in pollution_effects if target_id(e) == properties(item(role)).get("id"))
            for role in ("card", "ico", "txt", "value", "track", "bar", "tip")
        }
        for role in ("card", "ico", "txt", "track"):
            set_delay(by_role[role], start - 180)
        set_delay(by_role["value"], start + duration)
        bar, tip = by_role["bar"], by_role["tip"]
        set_delay(bar, start)
        set_delay(tip, start)
        bar.find(f".//{P}animEffect/{P}cBhvr/{P}cTn").set("dur", str(duration))
        tip_node = effect_node(tip)
        tip_node.set("presetID", "1")
        tip_node.set("presetSubtype", "0")
        behaviors = tip_node.find(f"{P}childTnLst")
        for animation in list(behaviors):
            if animation.tag != f"{P}set":
                behaviors.remove(animation)
        bar_width = int(transform(item("bar")).find(f"{A}ext").get("cx"))
        motion = ET.SubElement(
            behaviors, f"{P}animMotion", origin="layout", pathEditMode="relative",
            path=f"M {-bar_width / slide_width:.7f} 0 L 0 0 E",
        )
        behavior = ET.SubElement(motion, f"{P}cBhvr", additive="base")
        ET.SubElement(behavior, f"{P}cTn", id=str(next_id), dur=str(duration), fill="hold")
        next_id += 1
        behavior.append(deepcopy(behaviors.find(f"{P}set/{P}cBhvr/{P}tgtEl")))
        attributes = ET.SubElement(behavior, f"{P}attrNameLst")
        for axis in ("ppt_x", "ppt_y"):
            ET.SubElement(attributes, f"{P}attrName").text = axis

    for effect in pollution_effects:
        if target_id(effect) == properties(items["s4_map_pm_1"]).get("id"):
            delay = effect_node(effect).find(f"{P}stCondLst/{P}cond")
            delay.set("delay", str(int(delay.get("delay")) + 250))


def edit_layer_handoff(slide8, slide9, rel8, rel9, exit_template, auto_template):
    source, destination = shapes(slide8), shapes(slide9)
    if "!!cin_cell_slab_mid" in destination:
        return

    for old, new in (("s8_tier_card_3", "s9_tier_surface_card"), ("s8_tier_bar_3", "s9_tier_surface_bar")):
        name = "!!cin_cell_surface_" + old.split("_")[2]
        properties(source[old]).set("name", name)
        properties(destination[new]).set("name", name)

    for transition in slide9.iter(f"{P}transition"):
        transition.set(f"{P14}dur", "1150")

    sequence = timeline(slide9)
    automatic = deepcopy(auto_template)
    automatic_effects = effects(automatic)
    automatic_effects.clear()
    next_time_id = 1 + max(int(node.get("id")) for node in slide9.iter(f"{P}cTn"))
    next_shape_id = 1 + max(int(node.get("id")) for node in slide9.iter(f"{P}cNvPr"))
    stage = destination["s9_diorama_1"]
    stage_box = transform(stage)
    offset, size = stage_box.find(f"{A}off"), stage_box.find(f"{A}ext")
    left, top = (int(offset.get(key)) for key in ("x", "y"))
    width, height = (int(size.get(key)) for key in ("cx", "cy"))
    # Match the SVG diamonds to the diorama's orthographic footprint and altitudes.
    svg_width = width * (464 / 680) * (460 / 380)
    svg_height = height * (168 / 460) * (280 / 176)
    for index, (old, new, altitude) in enumerate((
        ("!!cin_cell_focus", "!!cin_cell_focus", 0),
        ("s8_slab_mid", "!!cin_cell_slab_mid", 82),
        ("s8_slab_upper", "!!cin_cell_slab_upper", 164),
        ("s8_slab_top", "!!cin_cell_slab_top", 242),
    )):
        properties(source[old]).set("name", new)
        picture = deepcopy(source[old])
        shape_id = str(next_shape_id + index)
        properties(picture).set("id", shape_id)
        for blip in picture.iter():
            if f"{R}embed" not in blip.attrib:
                continue
            original = next(rel for rel in rel8 if rel.get("Id") == blip.get(f"{R}embed"))
            rel_id = f"rIdCellMorph{len(rel9) + 1}"
            relationship = deepcopy(original)
            relationship.set("Id", rel_id)
            rel9.append(relationship)
            blip.set(f"{R}embed", rel_id)
        picture_box = transform(picture)
        picture_box.find(f"{A}off").attrib.update({
            "x": str(round(left + width / 2 - svg_width / 2)),
            "y": str(round(top + height * ((352 - altitude) / 460) - svg_height * (130 / 280))),
        })
        picture_box.find(f"{A}ext").attrib.update({"cx": str(round(svg_width)), "cy": str(round(svg_height))})
        stage.addnext(picture)
        exit_effect = deepcopy(exit_template)
        set_delay(exit_effect, 65 + 45 * (3 - index))
        exit_effect.find(f".//{P}animEffect/{P}cBhvr/{P}cTn").set("dur", "360")
        for target in exit_effect.iter(f"{P}spTgt"):
            target.set("spid", shape_id)
        automatic_effects.append(exit_effect)
    for node in automatic.iter(f"{P}cTn"):
        node.set("id", str(next_time_id))
        next_time_id += 1
    sequence.insert(0, automatic)


def refine_eda_motion(deck: Path, globe_gif: Path | None = None, destination: Path | None = None):
    destination = destination or deck
    with TemporaryDirectory(dir=destination.parent) as temporary:
        updated = Path(temporary) / destination.name
        with ZipFile(deck) as source, ZipFile(updated, "w") as output:
            parts = slide_parts(source)
            part3, part4, part8, part9 = (parts[number - 1] for number in (3, 4, 8, 9))
            slide3, slide4, slide8, slide9 = (xml(source, part) for part in (part3, part4, part8, part9))
            rel_path = lambda part: join(dirname(part), "_rels", basename(part) + ".rels")
            rel9 = xml(source, rel_path(part9))
            original_sequence = timeline(slide4)
            fade_exit = next(
                effect for click in original_sequence for effect in effects(click)
                if effect_node(effect).get("presetClass") == "exit"
            )
            slide_width = int(xml(source, "ppt/presentation.xml").find(f"{P}sldSz").get("cx"))
            edit_layer_handoff(slide8, slide9, xml(source, rel_path(part8)), rel9, fade_exit, original_sequence[0])
            edit_open_aq(slide4, slide_width)
            changes = {part: xml_bytes(slide) for part, slide in ((part4, slide4), (part8, slide8), (part9, slide9))}
            changes[rel_path(part9)] = xml_bytes(rel9)
            if globe_gif is not None:
                picture = shapes(slide3)["era5_s3_reveal_gif"]
                rel_id = picture.find(f".//{A}blip").get(f"{R}embed")
                image_rel = next(rel for rel in xml(source, rel_path(part3)) if rel.get("Id") == rel_id)
                changes[normpath(join(dirname(part3), image_rel.get("Target")))] = globe_gif.read_bytes()
            for entry in source.infolist():
                output.writestr(entry, changes[entry.filename] if entry.filename in changes else source.read(entry))
        updated.replace(destination)
