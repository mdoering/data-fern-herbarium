# Fern Herbarium Markus Döring

A small private herbarium of 22 pteridophyte specimens from North Wales, most of them collected in October 1996.
The records were transcribed from the handwritten field notebook.

- Browse the specimens: <https://mdoering.github.io/data-fern-herbarium/>
- Darwin Core Archive: <https://github.com/mdoering/data-fern-herbarium/archive/refs/heads/main.zip>

The repository itself is the archive. GitHub's zip of the `main` branch is what GBIF reads, so `meta.xml`, `eml.xml`
and the data files have to stay at the top level.

| File | Content |
|---|---|
| `occurrence.tsv` | Darwin Core occurrence core, one row per specimen. **Edit this file.** |
| `multimedia.tsv` | Simple Multimedia extension, generated from `images/` |
| `meta.xml` | Archive descriptor, maps columns to terms |
| `eml.xml` | Dataset metadata (GBIF EML profile 1.3) |
| `index.html`, `specimens/` | GitHub Pages site, generated |
| `scripts/build.py` | Regenerates everything marked as generated |

## Specimen URLs

Every specimen has a page at `https://mdoering.github.io/data-fern-herbarium/specimens/<catalogNumber>/`.
This URL is also its `occurrenceID`, so it must not change once the dataset is registered with GBIF.

## Adding photos or changing data

1. Put photos into `images/<catalogNumber>/`, e.g. `images/15/sheet.jpg` (jpg, png or webp).
2. Run `python3 scripts/build.py`. It checks the data, adds the photos to the specimen pages and rewrites `multimedia.tsv`.
3. Commit and push. GBIF picks up the changes the next time it crawls the dataset.

Photos are published as CC0 with Markus Döring as creator. Change `PHOTOGRAPHER` and `CC0` in the script if that is not right.
When adding or moving columns in `occurrence.tsv`, update `meta.xml` as well. The script stops if the two differ.
Update `pubDate` in `eml.xml` when the content changes.

## About the data

- Coordinates come from the Ordnance Survey grid references in the notebook where there is one (specimens 9, 17-20).
  All others were estimated later from the locality name or from specimen 9, with a matching uncertainty.
  See `georeferenceRemarks` for each record.
- Specimens 21 and 22 have no recorded date or exact locality, only northern Wales within 50 km of Bangor.
- `fieldNotes` keeps the wording of the notebook. `[reviewer: ...]` marks remarks by the person who reviewed it.

## Registering with GBIF

Register an occurrence dataset with an endpoint of type `DWC_ARCHIVE` and the archive URL above.

## License

[CC0 1.0](LICENSE)
