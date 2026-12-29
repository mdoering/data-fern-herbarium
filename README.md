# Fern Herbarium Markus Döring

A small private herbarium of 20 pteridophyte specimens from North Wales, collected in October 1996.
The records were transcribed from the handwritten field notebook and completed from the printed specimen labels.

- Browse the specimens: <https://mdoering.github.io/data-fern-herbarium/>
- GBIF dataset: <https://www.gbif.org/dataset/75717417-25f2-428a-8cb8-c3665d71fcb8>
- Darwin Core Archive: <https://github.com/mdoering/data-fern-herbarium/archive/refs/heads/main.zip>

The repository itself is the archive. GitHub's zip of the `main` branch is what GBIF reads, so `meta.xml`, `eml.xml`
and the data files have to stay at the top level.

| File | Content |
|---|---|
| `occurrence.tsv` | Darwin Core occurrence core, one row per specimen. **Edit this file.** |
| `multimedia.tsv` | Simple Multimedia extension, generated from `images/` |
| `images/large/`, `images/thumbs/` | Published photos and their thumbnails, generated from the originals |
| `meta.xml` | Archive descriptor, maps columns to terms |
| `eml.xml` | Dataset metadata (GBIF EML profile 1.3) |
| `index.html`, `specimens/` | GitHub Pages site, generated |
| `scripts/build.py` | Regenerates everything marked as generated |
| `scripts/coastline.geojson` | Coastline for the overview map, from [Natural Earth](https://www.naturalearthdata.com) (public domain) |

## Specimen URLs

Every specimen has a page at `https://mdoering.github.io/data-fern-herbarium/specimens/<catalogNumber>/`.
This URL is also its `occurrenceID`, so it must not change now that the dataset is registered with GBIF.

## Adding photos or changing data

1. Put the original photo into `images/` and name it after the specimen: `images/15.jpeg`, further photos `images/15b.jpeg`.
2. Run `python3 scripts/build.py` (needs [ImageMagick](https://imagemagick.org) for new photos). It checks the data, makes the
   copies in `images/large/` and `images/thumbs/`, and rewrites the pages and `multimedia.tsv`.
3. Commit and push. GBIF picks up the changes the next time it crawls the dataset.

The originals are too large for the archive and are ignored by git. The published copies are at most 3000 pixels long and carry
no camera metadata: any date or position in the originals is not that of the specimen. To remove a photo, delete the original and both copies.

Photos are published as CC0 with Markus Döring as creator. Change `PHOTOGRAPHER` and `CC0` in the script if that is not right.
When adding or moving columns in `occurrence.tsv`, update `meta.xml` as well. The script stops if the two differ.
Update `pubDate` in `eml.xml` when the content changes.

## About the data

- Coordinates come from the Ordnance Survey grid references in the notebook (specimens 9, 17-20) or on the label (10, 11, 13, 14, 21, 22).
  All others were estimated later from the locality name, with a matching uncertainty.
  See `georeferenceRemarks` for each record.
- Date and locality of specimens 21 and 22 are only recorded on their labels.
- Numbers 6 and 12 are not used: they are in the notebook, but there are no sheets.
- Specimens 5 and 9 have a second sheet. The one of specimen 5 has no number and was matched by its label, which has the same
  name, date and locality.
- `fieldNotes` keeps the wording of the notebook. `[reviewer: ...]` marks remarks by the person who reviewed it.

## GBIF

The dataset is registered as [75717417-25f2-428a-8cb8-c3665d71fcb8](https://www.gbif.org/dataset/75717417-25f2-428a-8cb8-c3665d71fcb8) with the archive URL above as its `DWC_ARCHIVE` endpoint.
Please cite it with its DOI: <https://doi.org/10.15468/7zudzm>

## License

[CC0 1.0](LICENSE)
