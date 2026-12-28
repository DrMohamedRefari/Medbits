# Icon Pack Architecture

Self-contained, flat-depth SVG delivery bundle built from the preserved workspace archive without mutating `assets/icons/raw/`.

## Bundle Layout

```text
icon_pack/
├── docs/
│   ├── ARCHITECTURE.md   # Architecture, data flow, safety rules, duplicates & hashes
│   ├── WORKFLOW.md       # Step-by-step AI agent lookup workflow
│   ├── DICTIONARY.md     # Human & AI bilingual term/abbreviation/icon dictionary
│   └── manifest.jsonl    # Compact machine-readable index (1 JSON record per SVG)
└── icons/                # STRICT MAX DEPTH = 1 (direct category folders only)
    ├── <category_1>/
    │   └── *.svg
    └── ...
```

## Key Metrics

- **Total SVG icons:** 2824
- **Direct category folders in `icons/`:** 33 (empty `general/` excluded)
- **Max directory depth inside `icons/`:** 1 (`icons/<category>/<file>.svg`)
- **Flattened nested subdirectories:** 0
- **Filename collisions resolved:** 0
- **Copied from `assets/icons/clean/` (sanitized renames):** 9
- **Copied from `assets/icons/raw/` (already clean):** 2815
- **Total icon payload:** 427.73 MB
- **Duplicate basenames across categories:** 10
- **Byte-identical content duplicate groups (SHA-256):** 3

## Data Flow & Safety Rules

1. **Source preservation:** `icon.zip` and `assets/icons/raw/` remain strictly read-only and untouched.
2. **Sanitization priority:** Whenever a file appears in `assets/icons/rename_map.json`, the builder copies the sanitized file from `assets/icons/clean/` (never renaming inside `raw/`).
3. **Flat depth guarantee:** Every category folder sits directly under `icons/`. Any deeper nested directory is flattened into its top-level category with deterministic collision disambiguation.
4. **No `/tmp` dependency:** All reads, writes, and copies run inside the workspace/target directory (Android Termux `/tmp` is read-only).
5. **Reproducible builds:** Re-run `python3 scripts/build_icon_pack.py --target ./icon_pack` at any time; sorting and naming are deterministic.
6. **Refusal guard:** The builder refuses to target `assets/icons/raw/` or `assets/icons/clean/`.

## Sanitized Filenames Included from `assets/icons/clean/`

| Category | Raw Filename | Bundle Filename | Reason |
| --- | --- | --- | --- |
| `animals` | `cricket_female_adult_brown_body_-_black_eye.svg` | `cricket_female_adult_brown_body-black_eye.svg` | repeated_separator |
| `animals` | `cricket_male_adult_brown_body_-_black_eye.svg` | `cricket_male_adult_brown_body-black_eye.svg` | repeated_separator |
| `cc_0` | `.drawio.svg` | `drawio.svg` | edge_separator |
| `cc_0` | `average_prokaryote_cell-_unlabled.svg` | `average_prokaryote_cell-unlabled.svg` | repeated_separator |
| `human_physiology` | `blood-flow--1.svg` | `blood-flow-1.svg` | repeated_separator |
| `human_physiology` | `blood-flow--2.svg` | `blood-flow-2.svg` | repeated_separator |
| `human_physiology` | `blood-flow--3.svg` | `blood-flow-3.svg` | repeated_separator |
| `human_physiology` | `lung-lobes..svg` | `lung-lobes.svg` | double_dot_before_ext |
| `microbiology` | `microtube-closed-_pink.svg` | `microtube-closed-pink.svg` | repeated_separator |

## Filename Collisions Resolved During Flattening

None — zero filename collisions occurred during flattening.

## Duplicate Basenames Across Categories

Because `icons/` separates files by category, the same basename can validly appear in two categories. All 10 cases are flagged with `duplicate_basename: true`, `same_name_in`, and `disambiguation` notes in `docs/manifest.jsonl` and `docs/DICTIONARY.md`:

| Filename | Locations | Disambiguation Guidance |
| --- | --- | --- |
| `centrifuge.svg` | `lab_apparatus/centrifuge.svg`, `microbiology/centrifuge.svg` | Pick `lab_apparatus/centrifuge.svg` (42.4 KB, benchtop instrument) for general equipment figures, or `microbiology/centrifuge.svg` (8.2 KB, compact schematic) for lightweight diagrams. |
| `fruitfly.svg` | `animals/fruitfly.svg`, `cc_0/fruitfly.svg` | Prefer `animals/fruitfly.svg` for canonical organism category; `cc_0/fruitfly.svg` is an alternate CC0 drawing. |
| `incubator.svg` | `cc_0/incubator.svg`, `lab_apparatus/incubator.svg` | Prefer `lab_apparatus/incubator.svg` for lab equipment figures; `cc_0/incubator.svg` is an alternate CC0 drawing. |
| `mouse.svg` | `animals/mouse.svg`, `cc_0/mouse.svg` | Prefer `animals/mouse.svg` for model-organism figures; `cc_0/mouse.svg` is an alternate CC0 drawing. |
| `phage.svg` | `cc_0/phage.svg`, `viruses/phage.svg` | Prefer `viruses/phage.svg` for virology figures; `cc_0/phage.svg` is an alternate CC0 drawing. |
| `poxvirus.svg` | `cc_0/poxvirus.svg`, `viruses/poxvirus.svg` | Prefer `viruses/poxvirus.svg` for virology figures; `cc_0/poxvirus.svg` is an alternate CC0 drawing. |
| `rice.svg` | `general_items/rice.svg`, `plants_algae/rice.svg` | Prefer `plants_algae/rice.svg` for botanical/crop contexts; `general_items/rice.svg` for food/general contexts. |
| `sensory_neuron.svg` | `cell_types/sensory_neuron.svg`, `human_physiology/sensory_neuron.svg` | Pick `cell_types/sensory_neuron.svg` (119.4 KB, lighter) for cell-type diagrams, or `human_physiology/sensory_neuron.svg` (679.3 KB, detailed) for anatomy figures. |
| `sperm.svg` | `cc_0/sperm.svg`, `cell_culture/sperm.svg` | Prefer `cell_culture/sperm.svg` for reproductive/cell biology; `cc_0/sperm.svg` is an alternate CC0 drawing. |
| `trypanosoma.svg` | `microbiology/trypanosoma.svg`, `parasites/trypanosoma.svg` | Prefer `parasites/trypanosoma.svg` for parasitology; `microbiology/trypanosoma.svg` for microbiology context. |

## Byte-Identical Content Duplicates (SHA-256 Prefix)

These distinct filenames have identical SVG file bytes (kept intentionally so existing references do not break):

| SHA-256 (12 hex) | Bundle Paths |
| --- | --- |
| `0d295099df1e` | `icons/oncology/insitu-cancer.svg`, `icons/oncology/invasive-cancer.svg` |
| `5cf2b556feaa` | `icons/blood_immunology/t_cell_receptor.svg`, `icons/blood_immunology/t_cell_receptor_ok.svg` |
| `c6b35c899751` | `icons/bioinformatics/nf-core-logo-lightbg.svg`, `icons/bioinformatics/nf-core-logo.svg` |

## Category Breakdown

| Category | SVG Count | Size (MB) | Description |
| --- | ---: | ---: | --- |
| `animals` | 371 | 117.45 | Organisms, model species, insects, vertebrates, and invertebrates |
| `bioinformatics` | 20 | 1.42 | Pipelines, software logos, sequence/workflow icons |
| `blood_immunology` | 200 | 9.27 | Blood cells, immune cells, antibodies, cytokines, lymphoid organs |
| `cc_0` | 488 | 45.14 | CC0 community-contributed mixed scientific, lab, biology, and schematic icons |
| `cell_culture` | 27 | 9.00 | Cultured cells, flasks, sperm, neurons, and in-vitro states |
| `cell_lines` | 8 | 3.23 | Immortalized/standard cell line illustrations |
| `cell_membrane` | 88 | 5.81 | Lipid bilayers, membrane patches, and surface structures |
| `cell_types` | 10 | 1.96 | Specialized cell morphologies (e.g., sensory neuron, precursors) |
| `chemistry` | 64 | 0.93 | Glassware, molecules, functional groups, reactions, lab tools |
| `computer_hardware` | 3 | 1.12 | Workstations, servers, and compute hardware |
| `general_items` | 169 | 3.92 | Arrows, UI symbols, food/crop items, everyday icons |
| `genetics` | 60 | 6.29 | Inheritance, mutations, alleles, pedigree, chromosomes |
| `genomics` | 5 | 0.10 | Genome-scale assays, assemblies, and sequencing schematics |
| `human_physiology` | 443 | 60.93 | Organs, anatomical systems, blood flow, neural anatomy |
| `imaging` | 5 | 0.02 | Medical/microscopy imaging icons |
| `intracellular_components` | 112 | 5.85 | Organelles (mitochondria, nucleus, ER, Golgi, ribosomes) |
| `lab_apparatus` | 108 | 23.74 | Benchtop instruments (centrifuge, incubator, NMR, pipette stands) |
| `machine_learning` | 5 | 0.49 | Neural networks, attention, convolutions, ML frameworks |
| `microbiology` | 146 | 32.49 | Bacteria, lab consumables, microtubes, plates, equipment |
| `molecular_biology` | 1 | 0.01 | Molecular biology process schematics |
| `molecular_modelling` | 2 | 0.12 | 3D/structural molecular modeling graphics |
| `nanotechnology` | 3 | 0.01 | Nanoparticles, nanocarriers, and nanoscale structures |
| `neuroscience` | 1 | 0.02 | Brain/neuroscience-specific diagrams |
| `nucleic_acids` | 55 | 14.45 | DNA/RNA helices, chromatin, nucleotides, transcripts |
| `oncology` | 37 | 5.12 | Tumors, carcinoma, cancer progression, metastasis |
| `parasites` | 72 | 5.45 | Protozoa, helminths, vectors (e.g., Plasmodium, Trypanosoma) |
| `people_other` | 28 | 8.53 | Human figures, patients, researchers, clinicians |
| `plants_algae` | 81 | 34.67 | Crops, Arabidopsis, algae, roots, leaves, seedlings |
| `procedures` | 30 | 13.92 | Clinical, surgical, and experimental workflows/procedures |
| `receptors_channels` | 65 | 7.40 | GPCRs, ion channels, transporters, membrane receptors |
| `scientific_graphs` | 48 | 2.82 | Plots, charts, heatmaps, curves, matrices, distributions |
| `tissues` | 53 | 1.99 | Histology, epithelium, connective and organ tissues |
| `viruses` | 16 | 4.04 | Virions, phages, poxviruses, capsids, viral cycles |
