# AI Agent Icon Lookup Workflow

Follow these steps whenever you need an icon from this bundle. **Never** recursively list, glob-dump, or read all SVGs inside `../icons/`.

## Step 1 — Search the Dictionary or Manifest First

### Option A: `DICTIONARY.md` (Zero-dependency text/grep lookup)
Search `docs/DICTIONARY.md` for English words, scientific abbreviations (`hcc`, `rbc`, `qpcr`, `nmr`, `ms`, `ml`), synonyms, or Arabic keywords (`كبد`, `عصبون`, `ميتوكوندريا`, `ماصة`, `خريطة حرارية`):

```bash
grep -i "heatmap" icon_pack/docs/DICTIONARY.md | head -n 10
grep -i "كبد" icon_pack/docs/DICTIONARY.md | head -n 10
grep -i "centrifuge" icon_pack/docs/DICTIONARY.md
```

### Option B: `find_icon.py` (Ranked CLI lookup against `docs/manifest.jsonl`)
```bash
python3 scripts/find_icon.py "liver" --pack icon_pack --limit 5
python3 scripts/find_icon.py "pipette" --pack icon_pack --category lab_apparatus --limit 5
python3 scripts/find_icon.py "كبد" --pack icon_pack --limit 5
python3 scripts/find_icon.py "hcc" --pack icon_pack --json --limit 5
```

### Option C: Direct `manifest.jsonl` schema
Each line in `docs/manifest.jsonl` is a compact JSON object:

```json
{"id":"human_physiology/liver","category":"human_physiology","file":"liver.svg","rel_path":"icons/human_physiology/liver.svg","keywords":["liver","human","physiology","كبد","كبدي"],"size_bytes":3832,"sha256_short":"..."}
```

Duplicate basenames additionally include `duplicate_basename: true`, `same_name_in`, and `disambiguation`.

## Step 2 — Disambiguate & Check Only the Top 1–3 Candidates

- If a filename appears in more than one category (e.g., `centrifuge.svg`, `sensory_neuron.svg`, `mouse.svg`), check the **Duplicate Basenames Disambiguation** table in `DICTIONARY.md` or the `disambiguation` field in `manifest.jsonl`.
- Prefer smaller SVGs when lightweight icons are desired (check `size_bytes` in `manifest.jsonl`).
- Only inspect the SVG file itself if you need `viewBox`, dimensions, or color details — and read only the opening lines for large files:

```bash
head -n 25 icon_pack/icons/human_physiology/liver.svg
```

## Step 3 — Reference or Export the Exact Path

- From inside `docs/`: use `../icons/<category>/<file>.svg`.
- From inside `icon_pack/`: use `icons/<category>/<file>.svg`.
- From the workspace root: use `icon_pack/icons/<category>/<file>.svg`.
- To copy selected icon(s) into another project without modifying the bundle:

```bash
python3 scripts/find_icon.py --pack icon_pack \
  --export-id lab_apparatus/centrifuge \
  --export-id human_physiology/lung-lobes \
  --export-to ./my_project/icons
```

> **Do not edit, rename, or add nested folders inside `icon_pack/icons/`.** Re-run `python3 scripts/build_icon_pack.py --target ./icon_pack` to rebuild cleanly.
