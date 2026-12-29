#!/usr/bin/env python3
"""Rebuild everything derived from occurrence.tsv and images/.

Original photos are images/<catalogNumber>.jpeg, further ones of the same specimen
images/<catalogNumber>b.jpeg, c and so on. They stay on this computer. The script makes
the published copies from them, without any camera metadata: images/large/ and images/thumbs/.

Writes multimedia.tsv, index.html and specimens/<catalogNumber>/index.html, and
stops with an error if the data files and meta.xml have drifted apart.
Run it with  python3 scripts/build.py  (new photos need ImageMagick, everything else only Python).
"""
import csv
import json
import math
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE_URL = "https://mdoering.github.io/data-fern-herbarium/"
REPO_URL = "https://github.com/mdoering/data-fern-herbarium"
TITLE = "Fern Herbarium Markus Döring"
PHOTOGRAPHER = "Markus Döring"
CC0 = "http://creativecommons.org/publicdomain/zero/1.0/legalcode"
ORIGINALS = {".jpg", ".jpeg", ".png", ".tif", ".tiff"}
SIZES = {"large": 3000, "thumbs": 240}  # longest side in pixels
MAP_BOUNDS = -4.74, 53.0, -3.45, 53.46  # west, south, east, north
MAP_WIDTH = 600
MAP_PLACES = [("Anglesey", 53.285, -4.36, "area", 0), ("Bangor", 53.2277, -4.1269, "town", 6),
              ("Llandudno", 53.3225, -3.8243, "town", -7), ("Snowdon", 53.0685, -4.0762, "peak", 0)]  # last: label moved down by
# where to put the label if not to the right of the dot, and how far to move it down
MAP_LABELS = {"Garden of Plas Rhianfa": ("left", 0), "Treborth": ("left", 0), "near Llyn Ogwen": ("left", -3),
              "Cors Bodgynydd": ("left", 9), "Hafna Mine": ("right", -3), "Coed Mawr": ("right", 4)}
MEDIA_COLUMNS = ["occurrenceID", "type", "format", "identifier", "references", "title", "creator", "license"]

CSS = """
:root{color-scheme:light dark;--fg:#1d2a1f;--mut:#5b6b5e;--bg:#fbfcf9;--line:#d9e1d6;--acc:#2c6e3f;--sea:#dfe9ec;--land:#f6f7f1;--coast:#9db0ab}
@media(prefers-color-scheme:dark){:root{--fg:#e4ebe2;--mut:#9dad9f;--bg:#141a15;--line:#2f3b31;--acc:#8fce9f;--sea:#1a282e;--land:#28322a;--coast:#53665a}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:17px/1.55 Georgia,serif}
main{max-width:52rem;margin:0 auto;padding:2rem 1.25rem 4rem}a{color:var(--acc)}
h1{font-size:1.9rem;line-height:1.2;margin:.4rem 0}h1 small{font-weight:normal;font-size:1.1rem;color:var(--mut)}
.mut{color:var(--mut)}table{border-collapse:collapse;width:100%}.scroll{overflow-x:auto}
th,td{text-align:left;vertical-align:top;padding:.45rem .8rem .45rem 0;border-bottom:1px solid var(--line)}
.scroll td:last-child{white-space:nowrap}
td.thumb{width:4rem;padding-right:.9rem}td.thumb img{display:block;max-width:none;width:3.4rem;height:4.8rem;object-fit:cover}
.data th{width:11rem;font-weight:normal;color:var(--mut)}figure{margin:1.2rem 0}img{max-width:100%;height:auto}
.map{display:block;width:100%;min-width:32rem;max-width:40rem;height:auto;background:var(--sea);border-radius:4px;font:13px/1 Georgia,serif}
.map .land{fill:var(--land);stroke:var(--coast)}.map text{fill:var(--fg);stroke:var(--land);stroke-width:3px;stroke-linejoin:round;paint-order:stroke}
.map .place{fill:var(--mut);stroke:none;font-size:11.5px;font-style:italic}.map .mark{fill:none;stroke:var(--mut)}
.map .site circle{fill:var(--acc);stroke:var(--land);stroke-width:1.5}.map .site .hit{fill:transparent;stroke:none}
.map .site:hover text,.map .site:focus text{fill:var(--acc);text-decoration:underline}figcaption{font-size:.85rem;color:var(--mut);margin-top:.4rem}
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


def make_copies():
    """Create or refresh the published copies of the original photos."""
    outdated = []
    for original in sorted((ROOT / "images").iterdir()):
        if original.suffix.lower() not in ORIGINALS:
            continue
        if not re.fullmatch(r"\d+[b-z]?", original.stem):
            print(f"not published, no specimen number in the name: images/{original.name}")
            continue
        copies = [ROOT / "images" / folder / f"{original.stem}.jpg" for folder in SIZES]
        if not all(c.exists() and c.stat().st_mtime >= original.stat().st_mtime for c in copies):
            outdated.append((original, copies))
    for folder in SIZES:
        (ROOT / "images" / folder).mkdir(exist_ok=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda job: make_copy(*job), outdated))


def make_copy(original, copies):
    # keep the colour profile, drop everything else (EXIF, GPS, XMP)
    command = ["magick", original, "-auto-orient", "+profile", "!icc,*", "-interlace", "Plane", "-quality", "85"]
    for copy, size in zip(copies, SIZES.values()):
        command += ["-resize", f"{size}x{size}>", "-write", copy]
    subprocess.run(command + ["null:"], check=True)


def find_images(rows):
    """File names in images/large/ by catalogNumber: 5.jpg, 5b.jpg, ..."""
    found = {r["catalogNumber"]: [] for r in rows}
    names = {folder: {f.name for f in (ROOT / "images" / folder).glob("*.jpg")} for folder in SIZES}
    if names["large"] != names["thumbs"]:
        sys.exit(f"images/large and images/thumbs differ: {sorted(names['large'] ^ names['thumbs'])}")
    for name in sorted(names["large"], key=lambda n: (int(re.match(r"\d+", n)[0]), n)):
        number = re.match(r"\d+", name)[0]
        if number not in found:
            sys.exit(f"images/large/{name}: there is no specimen with this catalogNumber")
        found[number].append(name)
    return found


def write_multimedia(rows, images):
    lines = ["\t".join(MEDIA_COLUMNS)]
    for r in rows:
        for name in images[r["catalogNumber"]]:
            title = f"{r['scientificName']}, specimen {r['catalogNumber']}"
            lines.append("\t".join([r["occurrenceID"], "StillImage", "image/jpeg",
                                    f"{BASE_URL}images/large/{name}", r["references"], title, PHOTOGRAPHER, CC0]))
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
        f'<figure><a href="../../images/large/{name}"><img src="../../images/large/{name}" '
        f'alt="{escape(r["scientificName"])}, herbarium specimen {number}"></a></figure>' for name in images)
    prev_link = f'<a href="../{previous}/">← No. {previous}</a>' if previous else "<span></span>"
    next_link = f'<a href="../{following}/">No. {following} →</a>' if following else "<span></span>"
    body = (f'<p><a href="../../">{TITLE}</a></p>\n<p class="mut">Specimen no. {number}</p>\n<h1>{name_html(r)}</h1>\n{figures}\n'
            f'<table class="data">\n{table}\n</table>\n<nav><p>{prev_link}</p><p>{next_link}</p></nav>')
    return page(f"{r['scientificName']} – specimen {number}", body)


def thumbnail(r, images):
    if not images:
        return ""
    return f'<a href="specimens/{r["catalogNumber"]}/"><img src="images/thumbs/{images[0]}" alt="{escape(r["scientificName"])}"></a>'


def number_ranges(numbers):
    """[9, 10, 11, 13] -> '9–11, 13'"""
    runs = []
    for n in numbers:
        if runs and n == runs[-1][-1] + 1:
            runs[-1].append(n)
        else:
            runs.append([n])
    return ", ".join(str(r[0]) if len(r) == 1 else f"{r[0]}–{r[-1]}" for r in runs)


def overview_map(rows):
    """Map of the collecting localities as inline SVG, one dot per position in occurrence.tsv."""
    west, south, east, north = MAP_BOUNDS
    scale = MAP_WIDTH / (east - west)
    stretch = 1 / math.cos(math.radians((south + north) / 2))
    height = round((north - south) * scale * stretch)

    def xy(lat, lon):
        return round((lon - west) * scale, 1), round((north - lat) * scale * stretch, 1)

    coastline = json.loads((ROOT / "scripts" / "coastline.geojson").read_text(encoding="utf-8"))
    land = "".join("M" + "L".join("{},{}".format(*xy(lat, lon)) for lon, lat in polygon[0][:-1]) + "Z"
                   for polygon in coastline["geometry"]["coordinates"])
    svg = [f'<path class="land" d="{land}"/>']
    for name, lat, lon, kind, down in MAP_PLACES:
        x, y = xy(lat, lon)
        if kind == "area":
            svg.append(f'<text class="place" x="{x}" y="{y}" text-anchor="middle">{name}</text>')
        else:
            mark = f'<path class="mark" d="M{x - 3.5},{y + 3}h7l-3.5,-6z"/>' if kind == "peak" else f'<circle class="mark" cx="{x}" cy="{y}" r="2.5"/>'
            svg.append(f'{mark}<text class="place" x="{x + 7:.1f}" y="{y + 4 + down:.1f}">{name}</text>')
    km = 10 * scale / (111.32 * math.cos(math.radians((south + north) / 2)))
    svg.append(f'<path class="mark" d="M12,{height - 18}v5h{km:.1f}v-5"/><text class="place" x="{18 + km:.1f}" y="{height - 11}">10 km</text>')

    sites = {}
    for r in rows:
        if r["decimalLatitude"] and r["decimalLongitude"]:
            sites.setdefault((float(r["decimalLatitude"]), float(r["decimalLongitude"])), []).append(r)
    for (lat, lon), found in sites.items():
        if not (west < lon < east and south < lat < north):
            print(f"not on the map, outside MAP_BOUNDS: {', '.join(r['catalogNumber'] for r in found)}")
            continue
        x, y = xy(lat, lon)
        name = min((r["locality"].split(",")[0] for r in found), key=len)
        species = "\n".join(f"{r['catalogNumber']} {r['scientificName']}" for r in found)
        side, down = MAP_LABELS.get(name, ("right", 0))
        anchor = f'x="{x - 9:.1f}" text-anchor="end"' if side == "left" else f'x="{x + 9:.1f}"'
        svg.append(f'<a class="site" href="#no-{found[0]["catalogNumber"]}"><title>{escape(species)}</title><circle class="hit" cx="{x}" cy="{y}" r="6"/>'
                   f'<circle cx="{x}" cy="{y}" r="4.5"/><text {anchor} y="{y + 4.5 + down:.1f}">{escape(name)} '
                   f'({number_ranges([int(r["catalogNumber"]) for r in found])})</text></a>')
    return (f'<figure>\n<div class="scroll"><svg class="map" viewBox="0 0 {MAP_WIDTH} {height}" role="group" aria-label="Map of the collecting localities in North Wales">\n'
            + "\n".join(svg) + "\n</svg></div>\n<figcaption>Collecting localities with specimen numbers. Coastline: Natural Earth.</figcaption>\n</figure>")


def index_page(rows, images):
    items = "\n".join(
        f'<tr id="no-{r["catalogNumber"]}"><td>{r["catalogNumber"]}</td><td class="thumb">{thumbnail(r, images[r["catalogNumber"]])}</td>'
        f'<td><a href="specimens/{r["catalogNumber"]}/">{name_html(r)}</a></td>'
        f'<td>{escape(r["locality"])}</td><td>{escape(r["eventDate"])}</td></tr>' for r in rows)
    body = (f"<h1>{TITLE}</h1>\n<p>{len(rows)} specimens of ferns, horsetails and a spikemoss from North Wales, collected in October 1996.</p>\n"
            f'<p class="mut">Data: <a href="{REPO_URL}">GitHub</a> · <a href="{REPO_URL}/archive/refs/heads/main.zip">Darwin Core Archive</a> · '
            f'<a href="{CC0}">CC0 1.0</a></p>\n{overview_map(rows)}\n<div class="scroll"><table>\n<tr><th>No.</th><th></th><th>Name</th><th>Locality</th><th>Date</th></tr>\n{items}\n</table></div>')
    return page(TITLE, body)


def main():
    header, rows = read_tsv(ROOT / "occurrence.tsv")
    check_meta({"occurrence.tsv": header, "multimedia.tsv": MEDIA_COLUMNS})
    check_occurrences(rows)
    make_copies()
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
