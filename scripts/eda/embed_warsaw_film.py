"""Embed the Warsaw approach as a slide-size PowerPoint video."""

from copy import copy
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from lxml import etree

from build_eda_insights import CONTENT_TYPES, OFFICE_REL, PACKAGE_REL, rels_part, slide_parts, xml, xml_bytes


P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
P14 = "{http://schemas.microsoft.com/office/powerpoint/2010/main}"
MEDIA_REL = "http://schemas.microsoft.com/office/2007/relationships/media"
VIDEO_PART = "ppt/media/warsaw_approach.mp4"
POSTER_PART = "ppt/media/warsaw_approach_poster.jpeg"
STILL_PART = "ppt/media/warsaw_approach_still.jpeg"


def add_film_references(slide, relationships, content_types):
    """Extend the full-slide poster with playback and embedded-media relationships."""
    definition = slide.find(f".//{P}cNvPr[@name='s7_satellite_flight']")
    picture = definition.getparent().getparent()
    nonvisual = picture.find(f"./{P}nvPicPr/{P}nvPr")
    if nonvisual.find(f"{A}videoFile") is not None:
        raise ValueError("Warsaw video is already embedded")
    embed = f"{{{OFFICE_REL}}}embed"
    link = f"{{{OFFICE_REL}}}link"
    rel = f"{{{PACKAGE_REL}}}Relationship"
    poster_id = picture.find(f".//{A}blip").get(embed)
    for relationship in relationships:
        if relationship.get("Id") == poster_id:
            relationship.set("Target", "../media/warsaw_approach_poster.jpeg")
            break
    else:
        raise ValueError("Warsaw poster relationship is missing")
    video_id = "rIdWarsawMP4Video"
    media_id = "rIdWarsawMP4Media"
    for rid, kind in ((video_id, OFFICE_REL + "/video"), (media_id, MEDIA_REL)):
        etree.SubElement(relationships, rel, Id=rid, Type=kind, Target="../media/warsaw_approach.mp4")
    etree.SubElement(nonvisual, f"{A}videoFile", {link: video_id})
    ext_list = nonvisual.find(f"{P}extLst")
    if ext_list is None:
        ext_list = etree.SubElement(nonvisual, f"{P}extLst")
    extension = etree.SubElement(ext_list, f"{P}ext", uri="{DAA4B4D4-6D71-4841-9C94-3DE7FCFB9230}")
    etree.SubElement(extension, f"{P14}media", {embed: media_id})

    timing = slide.find(f"{P}timing")
    root = timing.find(f".//{P}cTn[@nodeType='tmRoot']/{P}childTnLst")
    next_id = 1 + max(int(n.get("id")) for n in timing.iter(f"{P}cTn"))
    playback = etree.SubElement(root, f"{P}video", fullScrn="0")
    media = etree.SubElement(playback, f"{P}cMediaNode", vol="0")
    clock = etree.SubElement(media, f"{P}cTn", id=str(next_id), fill="hold", display="0")
    conditions = etree.SubElement(clock, f"{P}stCondLst")
    etree.SubElement(conditions, f"{P}cond", delay="0")
    target = etree.SubElement(media, f"{P}tgtEl")
    etree.SubElement(target, f"{P}spTgt", spid=definition.get("id"))

    for extension, mime in (("mp4", "video/mp4"), ("jpeg", "image/jpeg")):
        if not any(item.get("Extension") == extension for item in content_types):
            etree.SubElement(content_types, f"{{{CONTENT_TYPES}}}Default", Extension=extension, ContentType=mime)


def embed_warsaw_film(deck, media_dir):
    """Apply the video extension after the source deck exports its poster as a picture."""
    with TemporaryDirectory(dir=deck.parent) as folder:
        candidate = Path(folder) / deck.name
        with ZipFile(deck) as original, ZipFile(candidate, "w", compression=ZIP_DEFLATED) as output:
            part = slide_parts(original)[6]
            relationships_part = rels_part(part)
            slide = xml(original, part)
            relationships = xml(original, relationships_part)
            types = xml(original, "[Content_Types].xml")
            add_film_references(slide, relationships, types)
            changes = {
                part: xml_bytes(slide),
                relationships_part: xml_bytes(relationships),
                "[Content_Types].xml": xml_bytes(types),
                VIDEO_PART: (media_dir / "warsaw_approach.mp4").read_bytes(),
                POSTER_PART: (media_dir / "warsaw_approach_poster.jpg").read_bytes(),
            }
            for item in original.infolist():
                payload = changes.pop(item.filename) if item.filename in changes else original.read(item.filename)
                output.writestr(copy(item), payload)
            for name, payload in changes.items():
                output.writestr(name, payload)
        os.replace(candidate, deck)
