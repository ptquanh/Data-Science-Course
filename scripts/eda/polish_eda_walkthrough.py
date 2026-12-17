"""Refine the live PowerPoint walkthrough and remove the retired overview slides."""

import re
from copy import deepcopy
from itertools import count
from math import asinh, radians, tan
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import pandas as pd
from lxml import etree as ET

from build_eda_insights import DATA, related_part, rels_part, slide_parts, xml, xml_bytes
from refine_eda_motion import A, EMU, P, R, effect_node, effects, properties, set_delay, shapes, target_id, timeline, transform
from render_warsaw_approach import EARTH_RADIUS, FINAL_SPAN, STATION_LAT, STATION_LON, TARGET_LAT, TARGET_LON


WHITE = "FFFFFF"
GOLD = "FFD166"
TEAL = "74D5E8"
ICE = "BCE7F5"
NAVY = "112031"
EDA_SECTION = "Phần 2 – EDA"
WIPE = {"left": "8", "right": "2", "up": "1", "down": "4"}


def position(shape, x, y, w, h):
    box = transform(shape)
    for tag, names, values in (("off", ("x", "y"), (x, y)), ("ext", ("cx", "cy"), (w, h))):
        box.find(f"{A}{tag}").attrib.update({key: str(round(val)) for key, val in zip(names, values)})


def bounds(shape):
    box = transform(shape)
    return tuple(int(box.find(f"{A}{tag}").get(key)) for tag, key in (
        ("off", "x"), ("off", "y"), ("ext", "cx"), ("ext", "cy"),
    ))


def fill(parent, color, opacity=100000):
    solid = ET.SubElement(parent, f"{A}solidFill")
    rgb = ET.SubElement(solid, f"{A}srgbClr", val=color)
    if opacity != 100000:
        ET.SubElement(rgb, f"{A}alpha", val=str(opacity))


class SlideEditor:
    def __init__(self, slide):
        self.slide = slide
        self.items = shapes(slide)
        self.tree = slide.find(f"{P}cSld/{P}spTree")
        self.sequence = timeline(slide) if slide.find(f"{P}timing") is not None else None
        self.next_shape = count(1 + max(int(node.get("id")) for node in slide.iter(f"{P}cNvPr")))
        self.next_time = count(1 + max((int(node.get("id")) for node in slide.iter(f"{P}cTn")), default=0))

    def geometry(self, name, box, color=None, stroke=None, opacity=100000, rounding=False, points=None):
        shape = ET.Element(f"{P}sp")
        nonvisual = ET.SubElement(shape, f"{P}nvSpPr")
        ET.SubElement(nonvisual, f"{P}cNvPr", id=str(next(self.next_shape)), name=name)
        ET.SubElement(nonvisual, f"{P}cNvSpPr")
        ET.SubElement(nonvisual, f"{P}nvPr")
        spec = ET.SubElement(shape, f"{P}spPr")
        coords = ET.SubElement(spec, f"{A}xfrm")
        ET.SubElement(coords, f"{A}off")
        ET.SubElement(coords, f"{A}ext")
        position(shape, *box)
        if points is None:
            geometry = ET.SubElement(spec, f"{A}prstGeom", prst="roundRect" if rounding else "rect")
            adjust = ET.SubElement(geometry, f"{A}avLst")
            if rounding:
                ET.SubElement(adjust, f"{A}gd", name="adj", fmla="val 18000")
        else:
            geometry = ET.SubElement(spec, f"{A}custGeom")
            for tag in ("avLst", "gdLst", "ahLst", "cxnLst"):
                ET.SubElement(geometry, f"{A}{tag}")
            ET.SubElement(geometry, f"{A}rect", l="l", t="t", r="r", b="b")
            path = ET.SubElement(ET.SubElement(geometry, f"{A}pathLst"), f"{A}path",
                                 w=str(round(box[2])), h=str(round(box[3])), fill="none")
            for segment in points:
                for index, (x, y) in enumerate(segment):
                    node = ET.SubElement(path, f"{A}{'lnTo' if index else 'moveTo'}")
                    ET.SubElement(node, f"{A}pt", x=str(round(x)), y=str(round(y)))
        if color:
            fill(spec, color, opacity)
        else:
            ET.SubElement(spec, f"{A}noFill")
        line = ET.SubElement(spec, f"{A}ln", w="22860", cap="rnd")
        if stroke:
            fill(line, stroke)
            ET.SubElement(line, f"{A}round")
        else:
            ET.SubElement(line, f"{A}noFill")
        self.tree.append(shape)
        self.items[name] = shape
        return shape

    def label(self, name, box, text, color, size, background=NAVY):
        shape = self.geometry(name, box, color=background, rounding=True, opacity=94000)
        body = ET.SubElement(shape, f"{P}txBody")
        ET.SubElement(body, f"{A}bodyPr", anchor="ctr", lIns="0", rIns="0", tIns="0", bIns="0", wrap="none")
        ET.SubElement(body, f"{A}lstStyle")
        para = ET.SubElement(body, f"{A}p")
        ET.SubElement(para, f"{A}pPr", algn="ctr")
        run = ET.SubElement(para, f"{A}r")
        style = ET.SubElement(run, f"{A}rPr", sz=str(size), b="1")
        fill(style, color)
        ET.SubElement(style, f"{A}latin", typeface="Arial")
        ET.SubElement(run, f"{A}t").text = text
        return shape

    def assign_time_ids(self, node):
        for item in node.iter(f"{P}cTn"):
            item.set("id", str(next(self.next_time)))

    def copy_effect(self, template, shape, delay, duration=None, mode="withEffect"):
        effect = deepcopy(template)
        self.assign_time_ids(effect)
        effect_node(effect).set("nodeType", mode)
        set_delay(effect, delay)
        for target in effect.iter(f"{P}spTgt"):
            target.set("spid", properties(shape).get("id"))
        if duration is not None:
            effect.find(f".//{P}animEffect/{P}cBhvr/{P}cTn").set("dur", str(duration))
        return effect

    def wipe(self, effect, origin, duration=None):
        effect_node(effect).set("presetSubtype", WIPE[origin])
        effect.find(f".//{P}animEffect").set("filter", f"wipe({origin})")
        if duration is not None:
            effect.find(f".//{P}animEffect/{P}cBhvr/{P}cTn").set("dur", str(duration))


def redesign_cover(slide, width):
    """Open with a question grounded in the same hourly PM2.5 sample as slide 14."""
    edit = SlideEditor(slide)
    if "Opening question" in edit.items:
        return
    readings = pd.read_parquet(DATA, columns=["datetime_utc", "pm25"]).dropna(subset=["pm25"])
    concentrations = readings.pm25
    start, end = (stamp.strftime("%m/%Y") for stamp in (
        readings.datetime_utc.min(), readings.datetime_utc.max(),
    ))
    peak_date = readings.loc[concentrations.idxmax(), "datetime_utc"].strftime("%d/%m/%Y")

    def number_vi(value):
        return f"{value:,.1f}".replace(",", " ").replace(".", ",").replace(" ", ".")

    credit = edit.items.get("Presenter credit")
    for shape in edit.items.values():
        edit.tree.remove(shape)

    def rect(name, box, color):
        return edit.geometry(name, tuple(coord * EMU for coord in box), color=color)

    def caption(name, box, text, color, size, bold=True):
        shape = edit.label(name, tuple(coord * EMU for coord in box), text, color, size, background=None)
        shape.find(f"{P}txBody/{A}p/{A}pPr").set("algn", "l")
        if not bold:
            shape.find(f".//{A}rPr").set("b", "0")

    rect("Cover header", (0, 0, width / EMU, 4.65), "23354A")
    rect("Cover brand mark", (.65, .55, .08, .29), TEAL)
    caption("Cover brand", (.85, .52, 3.5, .34), "GLOBALAIRBENCH V2", TEAL, 1350)
    caption("Cover section", (.65, 1.16, 4.0, .34), EDA_SECTION, TEAL, 1500)
    caption("Opening question", (.65, 1.66, 12, .78), "PM2.5 biến động đến mức nào?", WHITE, 3950)
    sample_size = f"{len(readings):,}".replace(",", ".")
    caption("Cover sample", (.65, 2.76, 12, .39),
            f"{sample_size} số đo theo giờ, từ {start} đến {end}", ICE, 1700, bold=False)

    for x, name, value, detail, color in (
        (.65, "Mức điển hình", concentrations.median(), "Trung vị của toàn bộ số đo PM2.5", "167D8D"),
        (6.83, "Số đo cao nhất", concentrations.max(), f"Ghi nhận ngày {peak_date} (UTC)", "AC4D31"),
    ):
        rect(f"{name} panel", (x, 4.10, 5.85, 2.54), WHITE)
        rect(f"{name} accent", (x, 4.10, 5.85, .06), color)
        caption(f"{name} label", (x + .30, 4.45, 5.20, .37), name, "23354A", 1550)
        caption(f"{name} value", (x + .30, 4.94, 5.20, .80), f"{number_vi(value)} µg/m³", color, 3600)
        caption(f"{name} context", (x + .30, 5.98, 5.22, .35), detail, "36536B", 1350, bold=False)
    if credit is not None:
        edit.tree.append(credit)


def cover_and_section(slide, number):
    if number == 2:
        for text in slide.iter(f"{A}t"):
            if text.text in ("01 / QUAN TRẮC THỰC TẾ", "02 / MÔ HÌNH TÁI PHÂN TÍCH"):
                text.text = text.text[5:]

    if 2 <= number <= 10:
        for text in slide.iter(f"{A}t"):
            if re.match(r"^(?:0[1-6] ·|PHẦN 01\s*/)", text.text or ""):
                text.text = EDA_SECTION


def add_presenter_credit(slide, number):
    edit = SlideEditor(slide)
    if "Presenter credit" in edit.items:
        return
    previous = edit.items.get("EDA presenter")
    if previous is not None:
        edit.tree.remove(previous)
    name = "Đặng Thành Tài"
    text = f"Phần EDA do {name} trình bày" if number == 1 else name
    color = "36536B" if number == 2 or number >= 11 else ICE
    # The Warsaw slide has a moving full-bleed background underneath the credit.
    background = NAVY if number == 7 else None
    credit = edit.label("Presenter credit", (9.13 * EMU, .58 * EMU, 3.65 * EMU, .22 * EMU),
                        text, color, 1050, background=background)
    credit.find(f"{P}txBody/{A}p/{A}pPr").set("algn", "r")
    if background:
        position(credit, 10.96 * EMU, .58 * EMU, 1.94 * EMU, .22 * EMU)
        credit.find(f"{P}txBody/{A}bodyPr").set("rIns", str(round(.12 * EMU)))


def warsaw_station(slide, width, height):
    edit = SlideEditor(slide)
    if "s7_openaq_station" in edit.items:
        return
    intro, _, _, tilt = map(effects, edit.sequence)
    title = edit.items["s7_title"]
    title_effect = next(effect for effect in intro if target_id(effect) == properties(title).get("id"))
    exit_effect = next(effect for effect in tilt if effect_node(effect).get("presetClass") == "exit")

    section = edit.label("s7_source_section", (.55 * EMU, .29 * EMU, 2.84 * EMU, .31 * EMU),
                         EDA_SECTION, ICE, 1000)
    title.addprevious(section)
    intro.append(edit.copy_effect(title_effect, section, 6650, 240))

    # The north-up still is centered on the ERA5 cell in Web Mercator.
    delta_east = EARTH_RADIUS * radians(STATION_LON - TARGET_LON)
    delta_north = EARTH_RADIUS * (asinh(tan(radians(STATION_LAT))) - asinh(tan(radians(TARGET_LAT))))
    x = width / 2 + delta_east * width / FINAL_SPAN
    y = height / 2 - delta_north * width / FINAL_SPAN
    diameter = .145 * EMU
    dot = edit.geometry("s7_openaq_station", (x - diameter / 2, y - diameter / 2, diameter, diameter),
                        color="FF8A5C", stroke=WHITE)
    dot.find(f"{P}spPr/{A}prstGeom").set("prst", "ellipse")
    label = edit.label("s7_openaq_station_label", (x - .59 * EMU, y + .12 * EMU, 1.18 * EMU, .25 * EMU),
                       "Trạm OpenAQ", WHITE, 925)
    background = edit.items["s7_diagram_background"]
    for shape in (dot, label):
        background.addprevious(shape)
        intro.append(edit.copy_effect(title_effect, shape, 6700, 200))
        tilt.append(edit.copy_effect(exit_effect, shape, 70))


def open_aq_coordinates(slide):
    edit = SlideEditor(slide)
    if "s4_coord_longitude" in edit.items:
        return
    _, lon_click, lat_click, _, time_click, pm_click, _ = list(edit.sequence)
    wipe_template = next(e for e in effects(time_click) if effect_node(e).get("presetID") == "22")
    fade_template = effects(lon_click)[0]
    ring = edit.items["s4_map_station_ring"]
    x, y, w, h = bounds(ring)
    cx, cy = x + w / 2, y + h / 2
    for key, line_color, group, line_box, label_box, text, direction in (
        ("longitude", ICE, effects(lon_click), (cx - 0.012 * EMU, 2.08 * EMU, 0.024 * EMU, 3.27 * EMU),
         (cx + 0.10 * EMU, 2.05 * EMU, 0.89 * EMU, 0.27 * EMU), "20,99°E", "up"),
        ("latitude", TEAL, effects(lat_click), (0.95 * EMU, cy - 0.012 * EMU, 3.17 * EMU, 0.024 * EMU),
         (1.02 * EMU, cy - 0.31 * EMU, 0.86 * EMU, 0.27 * EMU), "52,24°N", "left"),
    ):
        line = edit.geometry(f"s4_coord_{key}", line_box, color=line_color, opacity=91000)
        label = edit.label(f"s4_coord_{key}_label", label_box, text, line_color, 1025)
        ring.addprevious(line)
        ring.addprevious(label)
        entry = edit.copy_effect(wipe_template, line, 100, 420)
        edit.wipe(entry, direction)
        group.extend((entry, edit.copy_effect(fade_template, label, 400, 160)))
    for effect in effects(pm_click):
        if effect_node(effect).get("presetID") == "22":
            edit.wipe(effect, "left")


def animated_size(edit, template, shape, delay, duration, scale):
    effect = edit.copy_effect(template, shape, delay)
    node = effect_node(effect)
    node.set("presetID", "23")
    node.set("presetSubtype", "16")
    behaviors = node.find(f"{P}childTnLst")
    appearance = behaviors.find(f"{P}set/{P}cBhvr")
    for axis in ("ppt_w", "ppt_h"):
        animation = ET.SubElement(behaviors, f"{P}anim", calcmode="lin", valueType="num")
        behavior = ET.SubElement(animation, f"{P}cBhvr")
        ET.SubElement(behavior, f"{P}cTn", id=str(next(edit.next_time)), dur=str(duration), fill="hold",
                      decel="35000")
        behavior.append(deepcopy(appearance.find(f"{P}tgtEl")))
        ET.SubElement(ET.SubElement(behavior, f"{P}attrNameLst"), f"{P}attrName").text = axis
        values = ET.SubElement(animation, f"{P}tavLst")
        for time, value in (("0", f"#{axis}*{scale}"), ("100000", f"#{axis}")):
            val = ET.SubElement(ET.SubElement(values, f"{P}tav", tm=time), f"{P}val")
            ET.SubElement(val, f"{P}strVal", val=value)
    return effect


def warsaw_square(slide, width, height):
    edit = SlideEditor(slide)
    if "s7_sample_final_outline" in edit.items:
        return
    _, square_click, axes_click, tilt_click = map(effects, edit.sequence)
    line_template = square_click[0]
    label_template = square_click[-1]
    exit_template = next(e for e in tilt_click if effect_node(e).get("presetClass") == "exit")
    appearance = tilt_click[0]
    edges = [edit.items[f"s7_sample_edge_{name}"] for name in ("top", "right", "bottom", "left")]
    x, y, length, stroke = bounds(edges[0])
    side = length - stroke
    cx, cy = x + side / 2, y + side / 2
    scale = 1.28
    radius = side * scale / 2
    left, top, right, bottom = cx - radius, cy - radius, cx + radius, cy + radius
    for index, (edge, box, wipe_origin) in enumerate(zip(edges, (
        (left, top, 2 * radius + stroke, stroke), (right, top, stroke, 2 * radius + stroke),
        (left, bottom, 2 * radius + stroke, stroke), (left, top, stroke, 2 * radius + stroke),
    ), ("left", "up", "right", "down"))):
        position(edge, *box)
        edit.wipe(square_click[index], wipe_origin, 230)
        set_delay(square_click[index], index * 230)

    area_fill = edit.geometry("s7_sample_area_fill", (x, y, side, side), color=GOLD, opacity=31000)
    outline = edit.geometry("s7_sample_final_outline", (x, y, side, side), stroke=WHITE)
    edges[0].addprevious(area_fill)
    edges[-1].addnext(outline)
    area_text = edit.items["s7_sample_area_text"]
    edit.tree.remove(area_text)
    area_badge = edit.label("s7_sample_area_text", (cx - .50 * EMU, cy - .16 * EMU, EMU, .32 * EMU),
                            "31 km²", GOLD, 1450)
    outline.addnext(area_badge)
    for effect in list(tilt_click):
        if target_id(effect) == properties(area_text).get("id"):
            tilt_click.remove(effect)
    square_click.remove(label_template)
    square_click.append(animated_size(edit, appearance, outline, 920, 370, scale))
    for edge in edges:
        square_click.append(edit.copy_effect(exit_template, edge, 920))
    square_click.append(edit.copy_effect(label_template, area_fill, 1320, 230))
    square_click.append(edit.copy_effect(label_template, area_badge, 1480, 190))
    for shape in (area_fill, outline, area_badge):
        tilt_click.append(edit.copy_effect(exit_template, shape, 70))

    lat = edit.items["s7_sample_axis_lat"]
    lon = edit.items["s7_sample_axis_lon"]
    line_width = .024 * EMU
    position(lon, cx - line_width / 2, 0, line_width, height)
    position(lat, 0, cy - line_width / 2, width, line_width)
    area_fill.addprevious(lat)
    area_fill.addprevious(lon)
    for old_name, text, box, color in (
        ("s7_sample_lat_text", "Vĩ độ 52,25°N", (.32 * EMU, cy - .38 * EMU, 1.58 * EMU, .31 * EMU), TEAL),
        ("s7_sample_lon_text", "Kinh độ 21,00°E", (cx + .12 * EMU, .72 * EMU, 1.84 * EMU, .31 * EMU), ICE),
    ):
        old = edit.items[old_name]
        replacement = edit.label(old_name, box, text, color, 1100)
        properties(replacement).set("id", properties(old).get("id"))
        old.addnext(replacement)
        edit.tree.remove(old)
    lat_line, lat_label, lon_line, lon_label = list(axes_click)
    axes_click[:] = [lon_line, lon_label, lat_line, lat_label]
    effect_node(lon_line).set("nodeType", "clickEffect")
    effect_node(lat_line).set("nodeType", "withEffect")
    edit.wipe(lon_line, "up", 500)
    edit.wipe(lat_line, "left", 500)
    for effect, delay in zip(axes_click, (0, 420, 540, 960)):
        set_delay(effect, delay)


def altitude_guides(slide):
    edit = SlideEditor(slide)
    if "s9_alt_plane_surface" in edit.items:
        return
    intro, first, second, third = map(effects, edit.sequence)
    fade = first[0]
    x, y, w, h = bounds(edit.items["s9_diorama_1"])
    half_width = w * 232 / 680
    half_height = h * 84 / 460
    left = x + w / 2 - half_width
    pad = .03 * EMU
    for group, key, height, label, color, card, old_suffix in (
        (intro, "surface", 0, "0 m", GOLD, "surface", " (0 m)"),
        (first, "mid", 82, "4 km", TEAL, "balloon", " (~4 km)"),
        (second, "upper", 164, "11 km", ICE, "plane", " (~11 km)"),
        (third, "orbit", 242, "80+ km", GOLD, "sat", " (~80+ km)"),
    ):
        heading = next(edit.items[f"s9_tier_{card}_txt"].iter(f"{A}t"))
        heading.text = heading.text.removesuffix(old_suffix)
        cy = y + h * (352 - height) / 460
        corners = [(pad, half_height + pad), (half_width + pad, pad),
                   (2 * half_width + pad, half_height + pad), (half_width + pad, 2 * half_height + pad)]
        brackets = []
        for index, (px, py) in enumerate(corners):
            before = corners[index - 1]
            after = corners[(index + 1) % len(corners)]
            brackets.append([(px + (before[0] - px) * .16, py + (before[1] - py) * .16), (px, py),
                             (px + (after[0] - px) * .16, py + (after[1] - py) * .16)])
        plane = edit.geometry(f"s9_alt_plane_{key}", (left - pad, cy - half_height - pad,
                              2 * (half_width + pad), 2 * (half_height + pad)), stroke=color, points=brackets)
        badge = edit.label(f"s9_alt_badge_{key}", (left - 1.07 * EMU, cy - .15 * EMU, .95 * EMU, .30 * EMU),
                           label, color, 1200)
        for shape in (plane, badge):
            group.append(edit.copy_effect(fade, shape, 570 if key == "surface" else 140, 240))


def assimilation_clicks(slide):
    edit = SlideEditor(slide)
    if len(edit.sequence) == 5:
        return
    _, steps, output = list(edit.sequence)
    group = effects(steps)
    by_target = {target_id(e): e for e in group}
    for index in range(3):
        step = [by_target[properties(edit.items[f"s10_{role}_{index}"]).get("id")]
                for role in ("step_card", "step_ico", "step_txt", "flow_step")]
        if index == 0:
            target = group
        else:
            click = deepcopy(steps)
            target = effects(click)
            target.clear()
            edit.assign_time_ids(click)
            output.addprevious(click)
        for effect_index, effect in enumerate(step):
            target.append(effect)
            effect_node(effect).set("nodeType", "clickEffect" if index and effect_index == 0 else "withEffect")
            set_delay(effect, (80 if index == 0 else 0) + (275 if effect_index == 3 else 0))
        edit.wipe(step[-1], "left")


def trim_overview(archive, parts, presentation):
    anchor = "ppt/presentation.xml"
    if len(parts) != 16:
        return {}, set()
    retired = set(parts[10:12])
    relations = xml(archive, rels_part(anchor))
    slide_ids = presentation.find(f"{P}sldIdLst")
    for relation in list(relations):
        if relation.get("Type") != R[1:-1] + "/slide" or related_part(anchor, relation) not in retired:
            continue
        slide_ids.remove(slide_ids.find(f"{P}sldId[@{R}id='{relation.get('Id')}']"))
        relations.remove(relation)
    deleted = set(retired)
    for part in retired:
        for relation in xml(archive, rels_part(part)):
            if relation.get("Type").endswith("/notesSlide"):
                deleted.add(related_part(part, relation))
    types = xml(archive, "[Content_Types].xml")
    for override in list(types):
        if override.get("PartName", "").lstrip("/") in deleted:
            types.remove(override)
    deleted.update(rels_part(part) for part in list(deleted))
    app = xml(archive, "docProps/app.xml")
    ns = f"{{{ET.QName(app).namespace}}}"
    for tag, subtract in (("Slides", 2), ("Notes", len(deleted) // 2 - 2)):
        value = app.find(ns + tag)
        if value is not None:
            value.text = str(int(value.text) - subtract)
    headings = app.find(f"{ns}HeadingPairs/*")
    titles = app.find(f"{ns}TitlesOfParts/*")
    if headings is not None and titles is not None:
        offset = 0
        for role, size in zip(list(headings)[::2], list(headings)[1::2]):
            size = size[0]
            if role[0].text == "Slide Titles":
                del titles[offset + 10:offset + 12]
                titles.set("size", str(len(titles)))
                size.text = "14"
                break
            offset += int(size.text)
    return {anchor: presentation, rels_part(anchor): relations, "[Content_Types].xml": types,
            "docProps/app.xml": app}, deleted


def polish_eda_walkthrough(deck: Path, destination: Path | None = None, globe_gif: Path | None = None):
    destination = destination or deck
    with TemporaryDirectory(dir=destination.parent) as temporary:
        staged = Path(temporary) / destination.name
        with ZipFile(deck) as original, ZipFile(staged, "w") as output:
            parts = slide_parts(original)
            presentation = xml(original, "ppt/presentation.xml")
            size = presentation.find(f"{P}sldSz")
            width, height = (int(size.get(dim)) for dim in ("cx", "cy"))
            changes, deleted = trim_overview(original, parts, presentation)
            media = {}
            if globe_gif is not None:
                part = parts[2]
                globe = shapes(xml(original, part))["era5_s3_reveal_gif"]
                rel_id = globe.find(f".//{A}blip").get(f"{R}embed")
                relation = next(item for item in xml(original, rels_part(part)) if item.get("Id") == rel_id)
                media[related_part(part, relation)] = globe_gif.read_bytes()
            for number, part in enumerate((part for part in parts if part not in deleted), 1):
                slide = xml(original, part)
                if number == 1:
                    redesign_cover(slide, width)
                else:
                    cover_and_section(slide, number)
                if number == 4:
                    open_aq_coordinates(slide)
                elif number == 7:
                    warsaw_square(slide, width, height)
                    warsaw_station(slide, width, height)
                elif number == 9:
                    altitude_guides(slide)
                elif number == 10:
                    assimilation_clicks(slide)
                add_presenter_credit(slide, number)
                for text in slide.iter(f"{A}t"):
                    if re.fullmatch(r"\d{2} / 16", text.text or ""):
                        text.text = f"{number:02d} / 14"
                changes[part] = slide
            for entry in original.infolist():
                name = entry.filename
                if name in deleted:
                    continue
                if name in changes:
                    content = xml_bytes(changes[name])
                else:
                    content = media[name] if name in media else original.read(entry)
                output.writestr(entry, content)
        staged.replace(destination)
