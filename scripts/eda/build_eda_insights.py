"""Update the four closing EDA slides without re-saving the animated slides."""

import argparse
import json
import os
import posixpath
import subprocess
import tempfile
from copy import deepcopy
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import pandas as pd
from lxml import etree as ET


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "global_air_quality_v5.parquet"
GEOGRAPHY = ROOT / "final_project" / "globalairbench" / "eda" / "assets" / "station_continents.csv"
BUILD_DIR = ROOT / "build" / "eda"
DECKS = (BUILD_DIR / "GlobalAirBench_EDA_v4_ERA5_Morph.pptx",)
COORDS = ["latitude", "longitude"]
COUNTRIES = {"PK": "Pakistan", "VN": "Việt Nam", "TH": "Thái Lan", "JP": "Nhật Bản"}
OFFICE_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PACKAGE_REL = "http://schemas.openxmlformats.org/package/2006/relationships"
CONTENT_TYPES = "http://schemas.openxmlformats.org/package/2006/content-types"
DRAWING = "http://schemas.openxmlformats.org/drawingml/2006/main"
REL_ID = f"{{{OFFICE_REL}}}id"
TYPES_PART = "[Content_Types].xml"


def load_2025():
    measurements = pd.read_parquet(
        DATA, columns=[*COORDS, "datetime_utc", "pm25", "wind_speed"],
        filters=[
            ("datetime_utc", ">=", pd.Timestamp("2025-01-01", tz="UTC")),
            ("datetime_utc", "<", pd.Timestamp("2026-01-01", tz="UTC")),
        ],
    )
    measurements = measurements.dropna(subset=["pm25"])
    measurements["month"] = measurements["datetime_utc"].dt.month
    measurements["hour"] = measurements["datetime_utc"].dt.hour
    measurements[COORDS] = measurements[COORDS].round(6)
    geography = pd.read_csv(GEOGRAPHY, keep_default_na=False)
    geography[COORDS] = geography[COORDS].round(6)
    return measurements, geography.set_index(COORDS)


def country_comparison(sites):
    eligible = sites.loc[sites.hours.ge(1000)].groupby("country_code").pm25
    grouped = eligible.agg(sites="size", median="median")
    return [
        {"label": label, "sites": int(grouped.loc[code, "sites"]),
         "median": float(grouped.loc[code, "median"])}
        for code, label in COUNTRIES.items()
    ]


def european_seasons(measurements, sites):
    europe = sites.index[sites.continent_vi.eq("Châu Âu")]
    records = measurements.loc[measurements.set_index(COORDS).index.isin(europe)]
    monthly = records.groupby([*COORDS, "month"]).pm25.agg(n="size", level="median")
    complete = monthly.level.where(monthly.n.ge(168)).unstack().dropna()
    early = complete[[1, 2]].median(axis=1)
    summer = complete[[7, 8]].median(axis=1)
    return {
        "values": [float(early.median()), float(summer.median())],
        "higher": int(early.gt(summer).sum()),
        "sites": len(complete),
    }


def paired_wind(measurements):
    weak = measurements.wind_speed.lt(2)
    strong = measurements.wind_speed.ge(5)
    records = measurements.loc[weak | strong, [*COORDS, "month", "hour", "pm25"]]
    with_group = records.assign(strong=strong.loc[records.index])
    groups = with_group.groupby([*COORDS, "month", "hour", "strong"]).pm25.agg(
        n="size", level="median",
    )
    paired = groups.level.where(groups.n.ge(5)).unstack().dropna()
    per_site = paired.assign(difference=paired[False] - paired[True]).groupby(level=COORDS)
    site_levels = per_site.agg(weak=(False, "median"), strong=(True, "median"),
                              difference=("difference", "median"), n=("difference", "size"))
    site_levels = site_levels.loc[site_levels.n.ge(10)]
    return {
        "values": [float(site_levels.weak.median()), float(site_levels.strong.median())],
        "higher": int(site_levels.difference.gt(0).sum()),
        "sites": len(site_levels),
    }


def pm25_outliers(measurements):
    measurements = measurements.dropna(subset=["pm25"])
    pm25 = measurements.pm25
    q1, q3 = pm25.quantile([.25, .75])
    spread = 1.5 * (q3 - q1)
    lower, upper = q1 - spread, q3 + spread
    edges = [upper * index / 4 for index in range(8)]
    counts = pd.cut(pm25, [*edges, float("inf")], include_lowest=True).value_counts(sort=False)
    if int(counts.sum()) != len(pm25) or int(counts.iloc[4:].sum()) != int(pm25.gt(upper).sum()):
        raise ValueError("PM2.5 chart bins do not match the outlier counts")
    year = measurements.datetime_utc.dt.year
    annual = pm25.groupby(year).agg(total="size", max="max")
    annual["high"] = pm25.gt(upper).groupby(year).sum()
    peak = measurements.loc[pm25.idxmax()]
    station = measurements.station_id.eq(peak.station_id)
    extreme = station & year.eq(peak.datetime_utc.year) & pm25.gt(3000)
    extreme_months = measurements.loc[extreme, "datetime_utc"].dt.month.unique()
    return {
        "q1": q1, "q3": q3, "lower": lower, "upper": upper,
        "high": int(pm25.gt(upper).sum()), "low": int(pm25.lt(lower).sum()),
        "total": len(pm25), "max": float(pm25.max()),
        "edges": edges, "counts": counts.tolist(),
        "start": measurements.datetime_utc.min().strftime("%m/%Y"),
        "end": measurements.datetime_utc.max().strftime("%m/%Y"),
        "annual": annual.reset_index(names="year").to_dict(orient="records"),
        "peak": {
            "station": peak.station_id, "year": peak.datetime_utc.year,
            "utc": peak.datetime_utc.strftime("%H:%M UTC ngày %d/%m/%Y"),
            "stationMedian": float(pm25.loc[station].median()), "above3000": int(extreme.sum()),
            "extremeMonth": int(extreme_months[0]) if len(extreme_months) == 1 else None,
        },
    }


def summarize():
    measurements, geography = load_2025()
    full = pd.read_parquet(DATA, columns=[*COORDS, "station_id", "datetime_utc", "pm25"])
    full[COORDS] = full[COORDS].round(6)
    counts_by_site = full.groupby(COORDS).size().rename("records").to_frame().join(geography[["continent_vi"]])
    if counts_by_site.records.sum() != len(full) or counts_by_site.continent_vi.isna().any():
        raise ValueError("Some data records could not be assigned to a continent")
    continents = counts_by_site.groupby("continent_vi").records.sum().sort_values(ascending=False)
    years = full.groupby(full.datetime_utc.dt.year).size()
    sites = measurements.groupby(COORDS).pm25.agg(hours="size", pm25="median").join(geography)
    if sites.country_code.isna().any():
        raise ValueError("Station coordinate lookup is incomplete")
    return {
        "records": {
            "total": len(full),
            "years": [{"year": year, "count": value} for year, value in years.items()],
            "continents": [{"name": name, "count": value} for name, value in continents.items()],
            "end": full.datetime_utc.max().strftime("%m/%Y"),
        },
        "locations": country_comparison(sites),
        "seasons": european_seasons(measurements, sites),
        "wind": paired_wind(measurements),
        "outliers": pm25_outliers(full[["station_id", "datetime_utc", "pm25"]]),
    }


def xml(archive, part):
    return ET.fromstring(archive.read(part))


def xml_bytes(element):
    return ET.tostring(element, encoding="UTF-8", xml_declaration=True, standalone=True)


def rels_part(part):
    directory, filename = posixpath.split(part)
    return f"{directory}/_rels/{filename}.rels"


def related_part(part, relation):
    target = relation.get("Target")
    if target.startswith("/"):
        return target.lstrip("/")
    return posixpath.normpath(posixpath.join(posixpath.dirname(part), target))


def relation_of_type(relationships, kind):
    return next(relation for relation in relationships if relation.get("Type") == f"{OFFICE_REL}/{kind}")


def slide_parts(archive):
    part = "ppt/presentation.xml"
    relationships = {r.get("Id"): r for r in xml(archive, rels_part(part))}
    return [
        related_part(part, relationships[entry.get(REL_ID)])
        for entry in xml(archive, part).find("{*}sldIdLst")
    ]


def notes_text_body(archive, slide_part, relationships):
    part = related_part(slide_part, relation_of_type(relationships, "notesSlide"))
    notes = xml(archive, part)
    for shape in notes.findall(".//{*}sp"):
        placeholder = shape.find("./{*}nvSpPr/{*}nvPr/{*}ph")
        if placeholder is not None and placeholder.get("type") == "body":
            return part, notes, shape.find("{*}txBody")
    raise ValueError(f"Missing body placeholder in {part}")


def namespaced_part(part, slide_number):
    directory, name = posixpath.split(part)
    return f"{directory}/eda_p{slide_number}_{name}"


def ensure_content_type(content_types, tag, key, value, mime):
    if not any(element.get(key) == value for element in content_types):
        ET.SubElement(content_types, f"{{{CONTENT_TYPES}}}{tag}", {key: value, "ContentType": mime})


def add_chart_parts(donor, donor_part, content_types, changes, slide_number):
    chart_part = namespaced_part(donor_part, slide_number)
    chart_rels = xml(donor, rels_part(donor_part))
    for relation in chart_rels:
        workbook = related_part(donor_part, relation)
        new_workbook = namespaced_part(workbook, slide_number)
        changes[new_workbook] = donor.read(workbook)
        relation.set("Target", posixpath.relpath(new_workbook, posixpath.dirname(chart_part)))
    changes[chart_part] = donor.read(donor_part)
    changes[rels_part(chart_part)] = xml_bytes(chart_rels)
    ensure_content_type(content_types, "Default", "Extension", "xlsx",
                        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    ensure_content_type(content_types, "Override", "PartName", f"/{chart_part}",
                        "application/vnd.openxmlformats-officedocument.drawingml.chart+xml")
    return chart_part


def update_four_slides(source, donor, output, *, eda_slide=None):
    """Replace the closing slide shapes and notes, retaining the source slide IDs and layouts."""
    with ZipFile(source) as original, ZipFile(donor) as authored:
        original_slides = slide_parts(original)
        authored_slides = slide_parts(authored)
        total = len(original_slides)
        sizes = [xml(z, "ppt/presentation.xml").find("{*}sldSz") for z in (original, authored)]
        if (total not in (8, 14, 16) or len(authored_slides) != 4
                or any((size.get("cx"), size.get("cy")) != ("12192000", "6858000") for size in sizes)):
            raise ValueError(f"Unexpected slide count or dimensions in {source}")
        content_types = xml(original, TYPES_PART)
        changes = {}
        for number, (old_part, new_part) in enumerate(
            zip(original_slides[-4:], authored_slides), start=total - 3,
        ):
            if eda_slide is not None and number != total - 4 + eda_slide:
                continue
            old, new = xml(original, old_part), xml(authored, new_part)
            old_tree, new_tree = [item.find(".//{*}spTree") for item in (old, new)]
            if "XX / XX" not in [node.text for node in new_tree.iter(f"{{{DRAWING}}}t")]:
                raise ValueError(f"Missing page number placeholder for slide {number}")
            for node in new_tree.iter(f"{{{DRAWING}}}t"):
                if node.text == "XX / XX":
                    node.text = f"{number:02d} / {total:02d}"

            old_relationships = xml(original, rels_part(old_part))
            new_relationships = xml(authored, rels_part(new_part))
            for relation in list(old_relationships):
                if relation.get("Type") in (f"{OFFICE_REL}/image", f"{OFFICE_REL}/chart"):
                    old_relationships.remove(relation)
            chart_relationships = {rel.get("Id"): rel for rel in new_relationships if rel.get("Type") == f"{OFFICE_REL}/chart"}
            for index, chart in enumerate(new_tree.findall(".//{*}chart"), 1):
                chart_rel = chart_relationships[chart.get(REL_ID)]
                chart_part = add_chart_parts(
                    authored, related_part(new_part, chart_rel), content_types, changes, number,
                )
                chart_id = f"rIdEdaChart{index}"
                ET.SubElement(old_relationships, f"{{{PACKAGE_REL}}}Relationship", {
                    "Id": chart_id, "Type": f"{OFFICE_REL}/chart",
                    "Target": posixpath.relpath(chart_part, posixpath.dirname(old_part)),
                })
                chart.set(REL_ID, chart_id)
            credit = old_tree.find("./{*}sp/{*}nvSpPr/{*}cNvPr[@name='Presenter credit']")
            if credit is not None:
                presenter = deepcopy(credit.getparent().getparent())
                used_ids = [int(props.get("id")) for props in new_tree.findall(".//{*}cNvPr")]
                presenter.find("./{*}nvSpPr/{*}cNvPr").set("id", str(max(used_ids) + 1))
                new_tree.append(presenter)
            old_tree.getparent().replace(old_tree, deepcopy(new_tree))
            changes[rels_part(old_part)] = xml_bytes(old_relationships)

            notes_part, notes, old_notes_body = notes_text_body(original, old_part, old_relationships)
            _, _, new_notes_body = notes_text_body(authored, new_part, new_relationships)
            old_notes_body.getparent().replace(old_notes_body, deepcopy(new_notes_body))
            changes[old_part] = xml_bytes(old)
            changes[notes_part] = xml_bytes(notes)

        changes[TYPES_PART] = xml_bytes(content_types)
        with ZipFile(output, "w", compression=ZIP_DEFLATED, compresslevel=6) as result:
            for entry in original.infolist():
                payload = changes.pop(entry.filename) if entry.filename in changes else original.read(entry)
                result.writestr(entry, payload)
            for part, payload in changes.items():
                result.writestr(part, payload)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--node", required=True, type=Path)
    parser.add_argument("--node-modules", required=True, type=Path)
    parser.add_argument("--presentation-skill", required=True, type=Path)
    parser.add_argument("--validation-python", required=True, type=Path)
    parser.add_argument("--output-dir", type=Path, default=BUILD_DIR)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--last-slide-only", action="store_true", help="Update only the last slide of each deck")
    selection.add_argument("--eda-slide", type=int, choices=range(1, 5), help="Update just one of the four closing slides")
    parser.add_argument("decks", nargs="*", type=Path, default=DECKS)
    args = parser.parse_args()
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix=".eda-insights-", dir=output_dir) as directory:
        staging = Path(directory)
        data_file = staging / "insights.json"
        summary = summarize()
        data_file.write_text(json.dumps(summary, ensure_ascii=False), encoding="utf-8")
        subprocess.run([
            str(args.node), str(Path(__file__).with_suffix(".mjs")),
            str(data_file), directory, str(args.node_modules), str(args.presentation_skill),
            str(args.validation_python),
        ], check=True)
        for source in args.decks:
            candidate = staging / source.name
            update_four_slides(source, staging / "final" / "insight-slides.pptx", candidate,
                               eda_slide=4 if args.last_slide_only else args.eda_slide)
            os.replace(candidate, output_dir / source.name)


if __name__ == "__main__":
    main()
