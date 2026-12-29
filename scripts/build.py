#!/usr/bin/env python3
"""Rebuild everything derived from occurrence.tsv and images/.

Writes multimedia.tsv, index.html and specimens/<catalogNumber>/index.html, and
stops with an error if the data files and meta.xml have drifted apart.
Needs only the Python standard library:  python3 scripts/build.py
"""
import csv
import sys
import xml.etree.ElementTree as ET
from html import escape
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
BASE_URL = "https://mdoering.github.io/data-fern-herbarium/"
REPO_URL = "https://github.com/mdoering/data-fern-herbarium"
TITLE = "Fern Herbarium Markus Döring"
PHOTOGRAPHER = "Markus Döring"
CC0 = "http://creativecommons.org/publicdomain/zero/1.0/legalcode"
FORMATS = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
MEDIA_COLUMNS = ["occurrenceID", "type", "format", "identifier", "references", "title", "creator", "license"]

CSS = """
:root{color-scheme:light dark;--fg:#1d2a1f;--mut:#5b6b5e;--bg:#fbfcf9;--line:#d9e1d6;--acc:#2c6e3f}
@media(prefers-color-scheme:dark){:root{--fg:#e4ebe2;--mut:#9dad9f;--bg:#141a15;--line:#2f3b31;--acc:#8fce9f}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:17px/1.55 Georgia,serif}
main{max-width:52rem;margin:0 auto;padding:2rem 1.25rem 4rem}a{color:var(--acc)}
h1{font-size:1.9rem;line-height:1.2;margin:.4rem 0}h1 small{font-weight:normal;font-size:1.1rem;color:var(--mut)}
.mut{color:var(--mut)}table{border-collapse:collapse;width:100%}.scroll{overflow-x:auto}
th,td{text-align:left;vertical-align:top;padding:.45rem .8rem .45rem 0;border-bottom:1px solid var(--line)}
.scroll td:last-child{white-space:nowrap}
.data th{width:11rem;font-weight:normal;color:var(--mut)}figure{margin:1.2rem 0}img{max-width:100%;height:auto}
nav{display:flex;justify-content:space-between;gap:1rem}
"""


def read_tsv(path):
    with open(path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)
        rows = list(reader)
    for line, row in enumerate(rows, 2):
        if None in row or None in row.values():
            sys.exit(f"{path.name} line {line}: number of columns differs from the header")
    return reader.fieldnames, rows


def check_meta(files):
    """The column order declared in meta.xml must match the header of each data file."""
    ns = {"d": "http://rs.tdwg.org/dwc/text/"}
    root = ET.parse(ROOT / "meta.xml").getroot()
    for table in root:
        name = table.find("d:files/d:location", ns).text
        declared = {int(f.get("index")): f.get("term").rsplit("/", 1)[1] for f in table.findall("d:field", ns)}
        for index, column in enumerate(files[name]):
            is_core_id = table.find("d:coreid", ns) is not None and index == 0
            if not is_core_id and declared.get(index) != column:
                sys.exit(f"meta.xml: column {index} of {name} is '{column}' but declared as {declared.get(index)}")
        if len(files[name]) <= max(declared):
            sys.exit(f"meta.xml declares more columns than {name} has")


def check_occurrences(rows):
    numbers = [r["catalogNumber"] for r in rows]
    if len(set(numbers)) != len(numbers):
        sys.exit("occurrence.tsv: duplicate catalogNumber")
    for r in rows:
        url = f"{BASE_URL}specimens/{r['catalogNumber']}/"
        if r["occurrenceID"] != url or r["references"] != url:
            sys.exit(f"occurrence.tsv: occurrenceID and references of specimen {r['catalogNumber']} must be {url}")


def find_images(rows):
    """images/<catalogNumber>/*.jpg|png|webp, in file name order."""
    known = {r["catalogNumber"] for r in rows}
    for folder in (ROOT / "images").iterdir():
        if folder.is_dir() and folder.name not in known:
            sys.exit(f"images/{folder.name}: there is no specimen with this catalogNumber")
    found = {}
    for number in known:
        folder = ROOT / "images" / number
        files = sorted(folder.iterdir()) if folder.is_dir() else []
        found[number] = [f for f in files if f.suffix.lower() in FORMATS]
        for f in files:
            if f.suffix.lower() not in FORMATS and not f.name.startswith("."):
                sys.exit(f"{f.relative_to(ROOT)}: use jpg, png or webp")
    return found


def image_url(number, file):
    return f"{BASE_URL}images/{number}/{quote(file.name)}"


def write_multimedia(rows, images):
    lines = ["\t".join(MEDIA_COLUMNS)]
    for r in rows:
        for f in images[r["catalogNumber"]]:
            title = f"{r['scientificName']}, specimen {r['catalogNumber']}"
            lines.append("\t".join([r["occurrenceID"], "StillImage", FORMATS[f.suffix.lower()],
                                    image_url(r["catalogNumber"], f), r["references"], title, PHOTOGRAPHER, CC0]))
    (ROOT / "multimedia.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")


def page(title, body):
    return (f'<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">\n'
            f"<title>{escape(title)}</title>\n<style>{CSS}</style>\n</head>\n<body>\n<main>\n{body}\n</main>\n</body>\n</html>\n")


def name_html(r):
    """Scientific name in italics, rank marker and authorship upright."""
    name = r["scientificName"].removesuffix(r["scientificNameAuthorship"]).strip()
    name = "<i>" + escape(name).replace(" subsp. ", "</i> subsp. <i>") + "</i>"
    return f"{name} {escape(r['scientificNameAuthorship'])}".strip()


def specimen_page(r, images, previous, following):
    number = r["catalogNumber"]
    elevation = "–".join(dict.fromkeys(v for v in (r["minimumElevationInMeters"], r["maximumElevationInMeters"]) if v))
    lat, lon = r["decimalLatitude"], r["decimalLongitude"]
    zoom = 9 if int(r["coordinateUncertaintyInMeters"]) > 10000 else 15
    osm = f"https://www.openstreetmap.org/?mlat={lat}&mlon={lon}#map={zoom}/{lat}/{lon}"
    fields = [
        ("Name in notebook", escape(r["verbatimIdentification"])),
        ("Common names", escape(r["vernacularName"].replace(" | ", ", "))),
        ("Family", escape(r["family"])),
        ("Collected", escape(r["eventDate"] or "date not recorded")),
        ("Collector", escape(r["recordedBy"])),
        ("Locality", escape(", ".join(v for v in (r["locality"], r["county"], r["stateProvince"], r["country"]) if v))),
        ("Habitat", escape(r["habitat"])),
        ("Elevation", f"{elevation} m" if elevation else ""),
        ("Coordinates", f'<a href="{escape(osm)}">{lat}, {lon}</a> (± {r["coordinateUncertaintyInMeters"]} m)'
                        + (f", grid reference {escape(r['verbatimCoordinates'])}" if r["verbatimCoordinates"] else "")
                        + f'<br><span class="mut">{escape(r["georeferenceRemarks"])}</span>'),
        ("Associated taxa", escape(r["associatedTaxa"].replace(" | ", ", "))),
        ("Notes", escape(r["fieldNotes"])),
        ("Remarks", escape(" ".join(v for v in (r["identificationRemarks"], r["occurrenceRemarks"]) if v))),
    ]
    table = "\n".join(f"<tr><th>{k}</th><td>{v}</td></tr>" for k, v in fields if v)
    figures = "\n".join(
        f'<figure><a href="../../images/{number}/{quote(f.name)}"><img src="../../images/{number}/{quote(f.name)}" '
        f'alt="{escape(r["scientificName"])}, herbarium specimen {number}"></a></figure>' for f in images)
    prev_link = f'<a href="../{previous}/">← No. {previous}</a>' if previous else "<span></span>"
    next_link = f'<a href="../{following}/">No. {following} →</a>' if following else "<span></span>"
    body = (f'<p><a href="../../">{TITLE}</a></p>\n<p class="mut">Specimen no. {number}</p>\n<h1>{name_html(r)}</h1>\n{figures}\n'
            f'<table class="data">\n{table}\n</table>\n<nav><p>{prev_link}</p><p>{next_link}</p></nav>')
    return page(f"{r['scientificName']} – specimen {number}", body)


def index_page(rows, images):
    items = "\n".join(
        f'<tr><td>{r["catalogNumber"]}</td><td><a href="specimens/{r["catalogNumber"]}/">{name_html(r)}</a></td>'
        f'<td>{escape(r["locality"])}</td><td>{escape(r["eventDate"])}</td></tr>' for r in rows)
    body = (f"<h1>{TITLE}</h1>\n<p>{len(rows)} specimens of ferns, horsetails and a spikemoss from North Wales, most of them collected in October 1996.</p>\n"
            f'<p class="mut">Data: <a href="{REPO_URL}">GitHub</a> · <a href="{REPO_URL}/archive/refs/heads/main.zip">Darwin Core Archive</a> · '
            f'<a href="{CC0}">CC0 1.0</a></p>\n<div class="scroll"><table>\n<tr><th>No.</th><th>Name</th><th>Locality</th><th>Date</th></tr>\n{items}\n</table></div>')
    return page(TITLE, body)


def main():
    header, rows = read_tsv(ROOT / "occurrence.tsv")
    check_meta({"occurrence.tsv": header, "multimedia.tsv": MEDIA_COLUMNS})
    check_occurrences(rows)
    images = find_images(rows)
    write_multimedia(rows, images)
    numbers = [r["catalogNumber"] for r in rows]
    for i, r in enumerate(rows):
        folder = ROOT / "specimens" / r["catalogNumber"]
        folder.mkdir(parents=True, exist_ok=True)
        previous = numbers[i - 1] if i else None
        following = numbers[i + 1] if i + 1 < len(numbers) else None
        (folder / "index.html").write_text(specimen_page(r, images[r["catalogNumber"]], previous, following), encoding="utf-8")
    (ROOT / "index.html").write_text(index_page(rows, images), encoding="utf-8")
    print(f"{len(rows)} specimens, {sum(map(len, images.values()))} images")


if __name__ == "__main__":
    main()
