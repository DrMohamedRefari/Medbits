#!/usr/bin/env python3
"""Build a self-contained, strictly flat (max depth 1) delivery bundle:

<target>/
├── docs/
│   ├── ARCHITECTURE.md
│   ├── WORKFLOW.md
│   ├── DICTIONARY.md
│   └── manifest.jsonl
└── icons/
    ├── <category_1>/*.svg
    └── <category_2>/*.svg

Reads from assets/icons/raw/, assets/icons/clean/, assets/icons/manifest.jsonl,
and assets/icons/rename_map.json without ever mutating assets/icons/raw/.
"""

from __future__ import annotations

import argparse
import collections
import json
import os
import pathlib
import re
import shutil
import sys
from typing import Any

# Import abbreviation/synonym definitions from build_icon_index.py when available.
SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from build_icon_index import ABBREVIATIONS, SYNONYM_GROUPS, sanitize_filename  # noqa: E402

# Curated bilingual Arabic <-> English keyword table (term -> list of Arabic equivalents).
ARABIC_TERMS: dict[str, list[str]] = {
    "liver": ["كبد", "كبدي"],
    "hepatic": ["كبدي", "كبد"],
    "hepatocyte": ["خلية كبدية", "كبد"],
    "hcc": ["سرطان الكبد", "كبد"],
    "lung": ["رئة", "رئتان", "رئوي"],
    "pulmonary": ["رئوي", "رئة"],
    "heart": ["قلب", "قلبي"],
    "cardiac": ["قلبي", "قلب"],
    "kidney": ["كلية", "كلى", "كلوي"],
    "renal": ["كلوي", "كلية"],
    "brain": ["دماغ", "مخ", "دماغي"],
    "cerebral": ["مخي", "دماغي"],
    "neuron": ["عصبون", "خلية عصبية", "عصب"],
    "nerve": ["عصب", "عصبي"],
    "synapse": ["مشبك عصبي"],
    "axon": ["محور عصبي"],
    "dendrite": ["زائدة شجرية"],
    "blood": ["دم", "دموي"],
    "erythrocyte": ["كرية حمراء", "خلية دم حمراء"],
    "rbc": ["كرية حمراء", "خلايا الدم الحمراء"],
    "leukocyte": ["كرية بيضاء", "خلية دم بيضاء"],
    "wbc": ["كرية بيضاء", "خلايا الدم البيضاء"],
    "platelet": ["صفيحة دموية", "صفائح"],
    "artery": ["شريان", "شرايين"],
    "vein": ["وريد", "أوردة"],
    "vessel": ["وعاء دموي"],
    "stomach": ["معدة", "معدي"],
    "intestine": ["أمعاء", "معوي"],
    "gut": ["أمعاء", "جهاز هضمي"],
    "colon": ["قولون"],
    "skin": ["جلد", "جلدي"],
    "bone": ["عظم", "عظام"],
    "muscle": ["عضلة", "عضلات"],
    "eye": ["عين", "بصر"],
    "ear": ["أذن", "سمع"],
    "pancreas": ["بنكرياس"],
    "spleen": ["طحال"],
    "lymph": ["لمف", "لمفاوي"],
    "mitochondria": ["ميتوكوندريا", "متقدرة"],
    "mitochondrion": ["ميتوكوندريا", "متقدرة"],
    "nucleus": ["نواة", "نووي"],
    "ribosome": ["ريبوسوم"],
    "membrane": ["غشاء", "غشاء خلوي"],
    "receptor": ["مستقبل"],
    "channel": ["قناة أيونية", "قناة"],
    "antibody": ["جسم مضاد", "أجسام مضادة"],
    "antigen": ["مستضد"],
    "macrophage": ["بلعمية", "خلية بلعمية"],
    "lymphocyte": ["خلية لمفاوية"],
    "cell": ["خلية", "خلايا"],
    "bacteria": ["بكتيريا", "جرثومة"],
    "bacterium": ["بكتيريا"],
    "virus": ["فيروس", "فيروسات"],
    "phage": ["عاثية", "ملتهم بكتيريا"],
    "fungus": ["فطر", "فطريات"],
    "yeast": ["خميرة"],
    "parasite": ["طفيل", "طفيليات"],
    "cancer": ["سرطان", "ورم خبيث"],
    "tumor": ["ورم", "سرطان"],
    "carcinoma": ["سرطانة", "سرطان"],
    "oncology": ["أورام", "سرطان"],
    "chromosome": ["كروموسوم", "صبغي"],
    "chromatin": ["كروماتين"],
    "dna": ["حمض نووي", "دي إن إيه"],
    "rna": ["حمض نووي ريبوزي", "آر إن إيه"],
    "mrna": ["حمض ريبوزي مرسال"],
    "gene": ["جين", "مورثة"],
    "genome": ["جينوم"],
    "protein": ["بروتين"],
    "enzyme": ["إنزيم"],
    "peptide": ["ببتيد"],
    "lipid": ["دهن", "ليبيد"],
    "glucose": ["جلوكوز", "سكر"],
    "atp": ["طاقة", "أدينوزين ثلاثي الفوسفات"],
    "pipette": ["ماصة"],
    "microscope": ["مجهر", "ميكروسكوب"],
    "centrifuge": ["طرد مركزي", "جهاز طرد مركزي"],
    "incubator": ["حاضنة"],
    "flask": ["دورق"],
    "beaker": ["كأس مخبرية"],
    "tube": ["أنبوب", "أنبوب اختبار"],
    "microtube": ["أنبوب دقيق"],
    "syringe": ["حقنة", "محقنة"],
    "needle": ["إبرة"],
    "petri": ["طبق بتري"],
    "agar": ["أغار", "وسط زرع"],
    "thermometer": ["ميزان حرارة", "ترمومتر"],
    "spectrometer": ["مطياف"],
    "nmr": ["رنين مغناطيسي نووي", "مطياف"],
    "ms": ["مطياف الكتلة"],
    "qpcr": ["تفاعل البوليميراز الكمي"],
    "pcr": ["تفاعل البوليميراز المتسلسل"],
    "elisa": ["إليزا", "مقايسة مناعية"],
    "gel": ["هلام", "رحلان كهربائي"],
    "blot": ["لطخة", "ويسترن بلوت"],
    "heatmap": ["خريطة حرارية"],
    "histogram": ["مدرج تكراري"],
    "scatter": ["مخطط تبعثر"],
    "boxplot": ["مخطط صندوقي"],
    "violin": ["مخطط كمان"],
    "volcano": ["مخطط بركاني"],
    "manhattan": ["مخطط مانهاتن"],
    "venn": ["مخطط فن"],
    "graph": ["رسم بياني", "مخطط"],
    "plot": ["مخطط", "رسم بياني"],
    "chart": ["مخطط", "رسم بياني"],
    "mouse": ["فأر", "فئران"],
    "rat": ["جرذ"],
    "human": ["إنسان", "بشري"],
    "fruitfly": ["ذبابة الفاكهة"],
    "zebrafish": ["سمكة الزرد"],
    "plant": ["نبات", "نباتات"],
    "flower": ["زهرة", "زهور"],
    "leaf": ["ورقة نبات"],
    "root": ["جذر"],
    "seed": ["بذرة"],
    "rice": ["أرز"],
    "computer": ["حاسوب", "كمبيوتر"],
    "server": ["خادم"],
    "ml": ["تعلم آلي", "تعلم الآلة"],
    "ai": ["ذكاء اصطناعي"],
    "network": ["شبكة", "شبكة عصبية"],
    "pill": ["حبة دواء", "دواء"],
    "capsule": ["كبسولة", "دواء"],
    "drug": ["دواء", "عقار"],
    "vaccine": ["لقاح", "تطعيم"],
    "arrow": ["سهم", "اتجاه"],
    "crispr": ["كريسبر", "تحرير جيني"],
    "sperm": ["حيوان منوي", "نطفة"],
    "embryo": ["جنين"],
    "tissue": ["نسيج", "أنسجة"],
    "biopsy": ["خزعة"],
    "blood_immunology": ["دم ومناعة"],
    "human_physiology": ["تشريح وفسيولوجيا الإنسان"],
    "intracellular_components": ["عضيات داخل الخلية"],
    "lab_apparatus": ["أجهزة وأدوات مختبرية"],
    "machine_learning": ["تعلم آلي"],
    "scientific_graphs": ["رسوم بيانية علمية"],
    "microbiology": ["أحياء دقيقة"],
    "nucleic_acids": ["أحماض نووية"],
    "oncology": ["أورام وسرطان"],
    "parasites": ["طفيليات"],
    "plants_algae": ["نباتات وطحالب"],
    "animals": ["حيوانات"],
    "viruses": ["فيروسات"],
    "chemistry": ["كيمياء"],
    "genetics": ["علم الوراثة"],
    "genomics": ["علم الجينوم"],
    "bioinformatics": ["معلوماتية حيوية"],
    "neuroscience": ["علوم الأعصاب"],
    "imaging": ["تصوير طبي"],
    "nanotechnology": ["تقنية النانو"],
    "receptors_channels": ["مستقبلات وقنوات"],
    "cell_membrane": ["غشاء الخلية"],
    "cell_culture": ["زراعة الخلايا"],
    "cell_lines": ["خطوط خلوية"],
    "cell_types": ["أنواع الخلايا"],
    "molecular_biology": ["بيولوجيا جزيئية"],
    "molecular_modelling": ["نمذجة جزيئية"],
    "procedures": ["إجراءات مختبرية وطبية"],
    "tissues": ["أنسجة"],
    "computer_hardware": ["أجهزة حاسوب"],
    "general_items": ["عناصر عامة"],
    "people_other": ["أشخاص"],
    "cc_0": ["مكتبة مفتوحة CC0"],
}

# Human-readable category descriptions for disambiguation and overview tables.
CATEGORY_DESCRIPTIONS: dict[str, str] = {
    "animals": "Organisms, model species, insects, vertebrates, and invertebrates",
    "bioinformatics": "Pipelines, software logos, sequence/workflow icons",
    "blood_immunology": "Blood cells, immune cells, antibodies, cytokines, lymphoid organs",
    "cc_0": "CC0 community-contributed mixed scientific, lab, biology, and schematic icons",
    "cell_culture": "Cultured cells, flasks, sperm, neurons, and in-vitro states",
    "cell_lines": "Immortalized/standard cell line illustrations",
    "cell_membrane": "Lipid bilayers, membrane patches, and surface structures",
    "cell_types": "Specialized cell morphologies (e.g., sensory neuron, precursors)",
    "chemistry": "Glassware, molecules, functional groups, reactions, lab tools",
    "computer_hardware": "Workstations, servers, and compute hardware",
    "general_items": "Arrows, UI symbols, food/crop items, everyday icons",
    "genetics": "Inheritance, mutations, alleles, pedigree, chromosomes",
    "genomics": "Genome-scale assays, assemblies, and sequencing schematics",
    "human_physiology": "Organs, anatomical systems, blood flow, neural anatomy",
    "imaging": "Medical/microscopy imaging icons",
    "intracellular_components": "Organelles (mitochondria, nucleus, ER, Golgi, ribosomes)",
    "lab_apparatus": "Benchtop instruments (centrifuge, incubator, NMR, pipette stands)",
    "machine_learning": "Neural networks, attention, convolutions, ML frameworks",
    "microbiology": "Bacteria, lab consumables, microtubes, plates, equipment",
    "molecular_biology": "Molecular biology process schematics",
    "molecular_modelling": "3D/structural molecular modeling graphics",
    "nanotechnology": "Nanoparticles, nanocarriers, and nanoscale structures",
    "neuroscience": "Brain/neuroscience-specific diagrams",
    "nucleic_acids": "DNA/RNA helices, chromatin, nucleotides, transcripts",
    "oncology": "Tumors, carcinoma, cancer progression, metastasis",
    "parasites": "Protozoa, helminths, vectors (e.g., Plasmodium, Trypanosoma)",
    "people_other": "Human figures, patients, researchers, clinicians",
    "plants_algae": "Crops, Arabidopsis, algae, roots, leaves, seedlings",
    "procedures": "Clinical, surgical, and experimental workflows/procedures",
    "receptors_channels": "GPCRs, ion channels, transporters, membrane receptors",
    "scientific_graphs": "Plots, charts, heatmaps, curves, matrices, distributions",
    "tissues": "Histology, epithelium, connective and organ tissues",
    "viruses": "Virions, phages, poxviruses, capsids, viral cycles",
}

# Disambiguation hint notes for duplicate basenames across categories.
DUPLICATE_NOTES: dict[str, str] = {
    "centrifuge.svg": "Pick `lab_apparatus/centrifuge.svg` (42.4 KB, benchtop instrument) for general equipment figures, or `microbiology/centrifuge.svg` (8.2 KB, compact schematic) for lightweight diagrams.",
    "fruitfly.svg": "Prefer `animals/fruitfly.svg` for canonical organism category; `cc_0/fruitfly.svg` is an alternate CC0 drawing.",
    "incubator.svg": "Prefer `lab_apparatus/incubator.svg` for lab equipment figures; `cc_0/incubator.svg` is an alternate CC0 drawing.",
    "mouse.svg": "Prefer `animals/mouse.svg` for model-organism figures; `cc_0/mouse.svg` is an alternate CC0 drawing.",
    "phage.svg": "Prefer `viruses/phage.svg` for virology figures; `cc_0/phage.svg` is an alternate CC0 drawing.",
    "poxvirus.svg": "Prefer `viruses/poxvirus.svg` for virology figures; `cc_0/poxvirus.svg` is an alternate CC0 drawing.",
    "rice.svg": "Prefer `plants_algae/rice.svg` for botanical/crop contexts; `general_items/rice.svg` for food/general contexts.",
    "sensory_neuron.svg": "Pick `cell_types/sensory_neuron.svg` (119.4 KB, lighter) for cell-type diagrams, or `human_physiology/sensory_neuron.svg` (679.3 KB, detailed) for anatomy figures.",
    "sperm.svg": "Prefer `cell_culture/sperm.svg` for reproductive/cell biology; `cc_0/sperm.svg` is an alternate CC0 drawing.",
    "trypanosoma.svg": "Prefer `parasites/trypanosoma.svg` for parasitology; `microbiology/trypanosoma.svg` for microbiology context.",
}


def load_jsonl(path: pathlib.Path) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                items.append(json.loads(line))
    return items


def arabic_tags_for(rec: dict[str, Any]) -> list[str]:
    tags: list[str] = []
    seen: set[str] = set()
    candidates = [rec["category"]] + list(rec.get("name_tokens") or []) + list(rec.get("keywords") or [])
    for c in candidates:
        for ar in ARABIC_TERMS.get(c, ()):
            if ar not in seen:
                seen.add(ar)
                tags.append(ar)
    return tags


def ensure_not_inside(child: pathlib.Path, parent: pathlib.Path, label: str) -> None:
    c = child.resolve()
    p = parent.resolve()
    if c == p or p in c.parents:
        raise ValueError(f"Refusing to write output inside {label}: {c}")


def build_bundle(
    target_dir: pathlib.Path,
    workspace_root: pathlib.Path,
    raw_dir: pathlib.Path,
    clean_dir: pathlib.Path,
    manifest_src: pathlib.Path,
    rename_map_src: pathlib.Path,
    categories_src: pathlib.Path,
) -> dict[str, Any]:
    ws = workspace_root.resolve()
    target = target_dir.resolve()
    raw = raw_dir.resolve()
    clean = clean_dir.resolve()

    # Safety guards: never touch raw/ or clean/ as target
    ensure_not_inside(target, raw, "assets/icons/raw")
    ensure_not_inside(target, clean, "assets/icons/clean")

    source_records = load_jsonl(manifest_src)
    rename_map = json.loads(rename_map_src.read_text(encoding="utf-8"))
    cats_meta = json.loads(categories_src.read_text(encoding="utf-8"))

    # Build lookup from raw_path -> rename entry
    rename_by_raw: dict[str, dict[str, Any]] = {
        e["raw_path"]: e for e in rename_map.get("renames", [])
    }

    # Recreate target cleanly (only docs/ and icons/ at top level)
    icons_dir = target / "icons"
    docs_dir = target / "docs"
    if target.exists():
        # Safety: only clear expected subdirs (icons/ and docs/)
        if icons_dir.exists():
            shutil.rmtree(icons_dir)
        if docs_dir.exists():
            shutil.rmtree(docs_dir)
    icons_dir.mkdir(parents=True, exist_ok=True)
    docs_dir.mkdir(parents=True, exist_ok=True)

    # Track per-category used filenames for deterministic flattening collision resolution
    used_in_category: dict[str, set[str]] = collections.defaultdict(set)
    collisions: list[dict[str, str]] = []
    bundle_records: list[dict[str, Any]] = []
    cat_counts: dict[str, int] = collections.Counter()
    cat_bytes: dict[str, int] = collections.Counter()
    used_clean_count = 0
    used_raw_count = 0
    flattened_count = 0

    for rec in sorted(source_records, key=lambda r: (r["category"], r.get("clean_name", r["name"] + ".svg"), r["id"])):
        raw_rel = rec["rel_path"]
        raw_abs = (ws / raw_rel).resolve()
        if not raw_abs.exists():
            raise FileNotFoundError(f"Missing raw icon: {raw_abs}")

        # Strict top-level category (flatten any nested subdirectories into it)
        rel_inside_raw = raw_abs.relative_to(raw)
        category = rel_inside_raw.parts[0] if len(rel_inside_raw.parts) >= 2 else "uncategorized"
        category_safe = re.sub(r"[^a-z0-9._-]+", "_", category.lower()).strip("._-") or "uncategorized"
        is_nested = len(rel_inside_raw.parts) > 2

        rename_entry = rename_by_raw.get(raw_rel)
        src_abs = raw_abs
        src_kind = "raw"
        out_name = rec.get("clean_name") or raw_abs.name

        if rename_entry:
            cand_clean = rename_entry.get("clean_path")
            if cand_clean:
                cand_abs = (ws / cand_clean).resolve()
                if cand_abs.exists():
                    src_abs = cand_abs
                    src_kind = "clean"
            out_name = rename_entry["new_name"]
        else:
            # Ensure filename is sanitized anyway
            out_name, _ = sanitize_filename(out_name)

        if not out_name.lower().endswith(".svg"):
            out_name = f"{out_name}.svg"

        # Deterministic collision resolution inside category folder
        final_name = out_name
        if final_name.lower() in used_in_category[category_safe]:
            stem = os.path.splitext(out_name)[0]
            if is_nested:
                sub_prefix = "_".join(rel_inside_raw.parts[1:-1])
                sub_prefix = re.sub(r"[^a-z0-9._-]+", "_", sub_prefix.lower()).strip("._-")
                cand = f"{sub_prefix}__{stem}.svg"
            else:
                cand = f"{stem}_2.svg"
            n = 2
            while cand.lower() in used_in_category[category_safe]:
                cand = f"{stem}_{n}.svg"
                n += 1
            collisions.append({
                "category": category_safe,
                "source": raw_rel,
                "original_name": out_name,
                "resolved_name": cand,
                "reason": "flattened_nested_collision" if is_nested else "category_filename_collision",
            })
            final_name = cand

        if is_nested:
            flattened_count += 1

        used_in_category[category_safe].add(final_name.lower())

        dest_dir = icons_dir / category_safe
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest_abs = dest_dir / final_name
        shutil.copy2(src_abs, dest_abs)

        if src_kind == "clean":
            used_clean_count += 1
        else:
            used_raw_count += 1

        cat_counts[category_safe] += 1
        size_bytes = dest_abs.stat().st_size
        cat_bytes[category_safe] += size_bytes

        # Merge bilingual keywords compactly
        base_keywords = list(rec.get("keywords") or [])
        ar_tags = arabic_tags_for(rec)
        merged_kw = list(dict.fromkeys(base_keywords + ar_tags))

        bundle_rec: dict[str, Any] = {
            "id": f"{category_safe}/{os.path.splitext(final_name)[0]}",
            "category": category_safe,
            "file": final_name,
            "rel_path": f"icons/{category_safe}/{final_name}",
            "keywords": merged_kw,
            "tokens": list(dict.fromkeys(list(rec.get("tokens") or []) + ar_tags)),
            "size_bytes": size_bytes,
            "sha256_short": rec.get("sha256_short", ""),
        }
        if rename_entry:
            bundle_rec["renamed_from"] = rename_entry["old_name"]
        if rec.get("viewBox"):
            bundle_rec["viewBox"] = rec["viewBox"]

        bundle_records.append(bundle_rec)

    # Identify duplicate basenames across categories in the final bundle
    by_basename: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for br in bundle_records:
        by_basename[br["file"].lower()].append(br)
    dup_basenames = {
        fn: sorted(items, key=lambda x: x["category"])
        for fn, items in sorted(by_basename.items())
        if len(items) > 1
    }

    # Annotate manifest records for duplicate basenames
    for fn, items in dup_basenames.items():
        alt_ids = [x["id"] for x in items]
        for x in items:
            x["duplicate_basename"] = True
            x["same_name_in"] = [aid for aid in alt_ids if aid != x["id"]]
            if fn in DUPLICATE_NOTES:
                x["disambiguation"] = DUPLICATE_NOTES[fn]

    # Sort manifest deterministically
    bundle_records.sort(key=lambda r: (r["category"], r["file"]))

    # 1. Write docs/manifest.jsonl
    manifest_out = docs_dir / "manifest.jsonl"
    with open(manifest_out, "w", encoding="utf-8", newline="\n") as f:
        for br in bundle_records:
            f.write(json.dumps(br, ensure_ascii=False, separators=(",", ":")) + "\n")

    # 2. Write docs/ARCHITECTURE.md
    dup_content_groups = cats_meta.get("duplicate_content_groups", [])
    arch_lines = [
        "# Icon Pack Architecture",
        "",
        "Self-contained, flat-depth SVG delivery bundle built from the preserved workspace archive without mutating `assets/icons/raw/`.",
        "",
        "## Bundle Layout",
        "",
        "```text",
        f"{target.name}/",
        "├── docs/",
        "│   ├── ARCHITECTURE.md   # Architecture, data flow, safety rules, duplicates & hashes",
        "│   ├── WORKFLOW.md       # Step-by-step AI agent lookup workflow",
        "│   ├── DICTIONARY.md     # Human & AI bilingual term/abbreviation/icon dictionary",
        "│   └── manifest.jsonl    # Compact machine-readable index (1 JSON record per SVG)",
        "└── icons/                # STRICT MAX DEPTH = 1 (direct category folders only)",
        "    ├── <category_1>/",
        "    │   └── *.svg",
        "    └── ...",
        "```",
        "",
        "## Key Metrics",
        "",
        f"- **Total SVG icons:** {len(bundle_records)}",
        f"- **Direct category folders in `icons/`:** {len(cat_counts)} (empty `general/` excluded)",
        f"- **Max directory depth inside `icons/`:** 1 (`icons/<category>/<file>.svg`)",
        f"- **Flattened nested subdirectories:** {flattened_count}",
        f"- **Filename collisions resolved:** {len(collisions)}",
        f"- **Copied from `assets/icons/clean/` (sanitized renames):** {used_clean_count}",
        f"- **Copied from `assets/icons/raw/` (already clean):** {used_raw_count}",
        f"- **Total icon payload:** {round(sum(cat_bytes.values()) / (1024 * 1024), 2)} MB",
        f"- **Duplicate basenames across categories:** {len(dup_basenames)}",
        f"- **Byte-identical content duplicate groups (SHA-256):** {len(dup_content_groups)}",
        "",
        "## Data Flow & Safety Rules",
        "",
        "1. **Source preservation:** `icon.zip` and `assets/icons/raw/` remain strictly read-only and untouched.",
        "2. **Sanitization priority:** Whenever a file appears in `assets/icons/rename_map.json`, the builder copies the sanitized file from `assets/icons/clean/` (never renaming inside `raw/`).",
        "3. **Flat depth guarantee:** Every category folder sits directly under `icons/`. Any deeper nested directory is flattened into its top-level category with deterministic collision disambiguation.",
        "4. **No `/tmp` dependency:** All reads, writes, and copies run inside the workspace/target directory (Android Termux `/tmp` is read-only).",
        "5. **Reproducible builds:** Re-run `python3 scripts/build_icon_pack.py --target ./icon_pack` at any time; sorting and naming are deterministic.",
        "6. **Refusal guard:** The builder refuses to target `assets/icons/raw/` or `assets/icons/clean/`.",
        "",
        "## Sanitized Filenames Included from `assets/icons/clean/`",
        "",
        "| Category | Raw Filename | Bundle Filename | Reason |",
        "| --- | --- | --- | --- |",
    ]
    for e in rename_map.get("renames", []):
        reasons = ", ".join(e.get("reasons", []))
        arch_lines.append(f"| `{e['category']}` | `{e['old_name']}` | `{e['new_name']}` | {reasons} |")

    arch_lines.extend([
        "",
        "## Filename Collisions Resolved During Flattening",
        "",
    ])
    if collisions:
        arch_lines.extend([
            "| Category | Source | Original Name | Resolved Name | Reason |",
            "| --- | --- | --- | --- | --- |",
        ])
        for c in collisions:
            arch_lines.append(
                f"| `{c['category']}` | `{c['source']}` | `{c['original_name']}` | `{c['resolved_name']}` | {c['reason']} |"
            )
    else:
        arch_lines.append("None — zero filename collisions occurred during flattening.")

    arch_lines.extend([
        "",
        "## Duplicate Basenames Across Categories",
        "",
        "Because `icons/` separates files by category, the same basename can validly appear in two categories. All 10 cases are flagged with `duplicate_basename: true`, `same_name_in`, and `disambiguation` notes in `docs/manifest.jsonl` and `docs/DICTIONARY.md`:",
        "",
        "| Filename | Locations | Disambiguation Guidance |",
        "| --- | --- | --- |",
    ])
    for fn, items in dup_basenames.items():
        locs = ", ".join(f"`{x['category']}/{x['file']}`" for x in items)
        note = DUPLICATE_NOTES.get(fn, "Select by category context.")
        arch_lines.append(f"| `{fn}` | {locs} | {note} |")

    arch_lines.extend([
        "",
        "## Byte-Identical Content Duplicates (SHA-256 Prefix)",
        "",
        "These distinct filenames have identical SVG file bytes (kept intentionally so existing references do not break):",
        "",
        "| SHA-256 (12 hex) | Bundle Paths |",
        "| --- | --- |",
    ])
    for g in dup_content_groups:
        mapped = []
        for p in g["paths"]:
            parts = pathlib.Path(p).parts
            if len(parts) >= 2:
                mapped.append(f"`icons/{parts[-2]}/{parts[-1]}`")
            else:
                mapped.append(f"`{p}`")
        arch_lines.append(f"| `{g['sha256_short']}` | {', '.join(mapped)} |")

    arch_lines.extend([
        "",
        "## Category Breakdown",
        "",
        "| Category | SVG Count | Size (MB) | Description |",
        "| --- | ---: | ---: | --- |",
    ])
    for cat in sorted(cat_counts):
        mb = cat_bytes[cat] / (1024 * 1024)
        desc = CATEGORY_DESCRIPTIONS.get(cat, "")
        arch_lines.append(f"| `{cat}` | {cat_counts[cat]} | {mb:.2f} | {desc} |")

    (docs_dir / "ARCHITECTURE.md").write_text("\n".join(arch_lines) + "\n", encoding="utf-8")

    # 3. Write docs/WORKFLOW.md
    workflow_lines = [
        "# AI Agent Icon Lookup Workflow",
        "",
        "Follow these steps whenever you need an icon from this bundle. **Never** recursively list, glob-dump, or read all SVGs inside `../icons/`.",
        "",
        "## Step 1 — Search the Dictionary or Manifest First",
        "",
        "### Option A: `DICTIONARY.md` (Zero-dependency text/grep lookup)",
        "Search `docs/DICTIONARY.md` for English words, scientific abbreviations (`hcc`, `rbc`, `qpcr`, `nmr`, `ms`, `ml`), synonyms, or Arabic keywords (`كبد`, `عصبون`, `ميتوكوندريا`, `ماصة`, `خريطة حرارية`):",
        "",
        "```bash",
        "grep -i \"heatmap\" icon_pack/docs/DICTIONARY.md | head -n 10",
        "grep -i \"كبد\" icon_pack/docs/DICTIONARY.md | head -n 10",
        "grep -i \"centrifuge\" icon_pack/docs/DICTIONARY.md",
        "```",
        "",
        "### Option B: `find_icon.py` (Ranked CLI lookup against `docs/manifest.jsonl`)",
        "```bash",
        "python3 scripts/find_icon.py \"liver\" --pack icon_pack --limit 5",
        "python3 scripts/find_icon.py \"pipette\" --pack icon_pack --category lab_apparatus --limit 5",
        "python3 scripts/find_icon.py \"كبد\" --pack icon_pack --limit 5",
        "python3 scripts/find_icon.py \"hcc\" --pack icon_pack --json --limit 5",
        "```",
        "",
        "### Option C: Direct `manifest.jsonl` schema",
        "Each line in `docs/manifest.jsonl` is a compact JSON object:",
        "",
        "```json",
        "{\"id\":\"human_physiology/liver\",\"category\":\"human_physiology\",\"file\":\"liver.svg\",\"rel_path\":\"icons/human_physiology/liver.svg\",\"keywords\":[\"liver\",\"human\",\"physiology\",\"كبد\",\"كبدي\"],\"size_bytes\":3832,\"sha256_short\":\"...\"}",
        "```",
        "",
        "Duplicate basenames additionally include `duplicate_basename: true`, `same_name_in`, and `disambiguation`.",
        "",
        "## Step 2 — Disambiguate & Check Only the Top 1–3 Candidates",
        "",
        "- If a filename appears in more than one category (e.g., `centrifuge.svg`, `sensory_neuron.svg`, `mouse.svg`), check the **Duplicate Basenames Disambiguation** table in `DICTIONARY.md` or the `disambiguation` field in `manifest.jsonl`.",
        "- Prefer smaller SVGs when lightweight icons are desired (check `size_bytes` in `manifest.jsonl`).",
        "- Only inspect the SVG file itself if you need `viewBox`, dimensions, or color details — and read only the opening lines for large files:",
        "",
        "```bash",
        "head -n 25 icon_pack/icons/human_physiology/liver.svg",
        "```",
        "",
        "## Step 3 — Reference or Export the Exact Path",
        "",
        "- From inside `docs/`: use `../icons/<category>/<file>.svg`.",
        "- From inside `icon_pack/`: use `icons/<category>/<file>.svg`.",
        "- From the workspace root: use `icon_pack/icons/<category>/<file>.svg`.",
        "- To copy selected icon(s) into another project without modifying the bundle:",
        "",
        "```bash",
        "python3 scripts/find_icon.py --pack icon_pack \\",
        "  --export-id lab_apparatus/centrifuge \\",
        "  --export-id human_physiology/lung-lobes \\",
        "  --export-to ./my_project/icons",
        "```",
        "",
        "> **Do not edit, rename, or add nested folders inside `icon_pack/icons/`.** Re-run `python3 scripts/build_icon_pack.py --target ./icon_pack` to rebuild cleanly.",
    ]
    (docs_dir / "WORKFLOW.md").write_text("\n".join(workflow_lines) + "\n", encoding="utf-8")

    # 4. Write docs/DICTIONARY.md
    dict_lines = _render_dictionary_md(bundle_records, dup_basenames, cat_counts)
    (docs_dir / "DICTIONARY.md").write_text("\n".join(dict_lines) + "\n", encoding="utf-8")

    return {
        "target_dir": str(target),
        "icons_dir": str(icons_dir),
        "docs_dir": str(docs_dir),
        "category_count": len(cat_counts),
        "total_svgs": len(bundle_records),
        "flattened_count": flattened_count,
        "collision_count": len(collisions),
        "collisions": collisions,
        "used_clean_count": used_clean_count,
        "used_raw_count": used_raw_count,
        "duplicate_basename_count": len(dup_basenames),
        "total_size_mb": round(sum(cat_bytes.values()) / (1024 * 1024), 2),
    }


def _find_top_matches_for_term(
    term: str,
    records: list[dict[str, Any]],
    limit: int = 4,
) -> list[dict[str, Any]]:
    t = term.lower()
    exact: list[dict[str, Any]] = []
    name_hit: list[dict[str, Any]] = []
    kw_hit: list[dict[str, Any]] = []
    for rec in records:
        stem = os.path.splitext(rec["file"])[0].lower()
        name_toks = set(re.split(r"[^a-z0-9]+", stem))
        kws = set(k.lower() for k in rec.get("keywords", []))
        toks = set(k.lower() for k in rec.get("tokens", []))
        if stem == t:
            exact.append(rec)
        elif t in name_toks or (len(t) >= 3 and t in stem):
            name_hit.append(rec)
        elif t in kws or t in toks:
            kw_hit.append(rec)

    def sort_key(r: dict[str, Any]) -> tuple[int, int, str]:
        return (1 if r["category"] == "cc_0" else 0, len(r["file"]), r["id"])

    exact.sort(key=sort_key)
    name_hit.sort(key=sort_key)
    kw_hit.sort(key=sort_key)
    combined: list[dict[str, Any]] = []
    seen: set[str] = set()
    for bucket in (exact, name_hit, kw_hit):
        for r in bucket:
            if r["id"] not in seen:
                seen.add(r["id"])
                combined.append(r)
                if len(combined) >= limit:
                    return combined
    return combined


def _fmt_refs(items: list[dict[str, Any]]) -> str:
    if not items:
        return "*(no direct match)*"
    return ", ".join(f"[`{r['category']}/{r['file']}`](../icons/{r['category']}/{r['file']})" for r in items)


def _render_dictionary_md(
    bundle_records: list[dict[str, Any]],
    dup_basenames: dict[str, list[dict[str, Any]]],
    cat_counts: dict[str, int],
) -> list[str]:
    lines = [
        "# Icon Library Dictionary (English / Arabic / Abbreviations)",
        "",
        "Human- and AI-readable index for locating exact SVG filenames and relative paths under `../icons/` **without reading any SVG file**.",
        "",
        "## Quick Navigation",
        "",
        "- [Duplicate Basenames Disambiguation](#duplicate-basenames-disambiguation)",
        "- [Medical, Bio, Chemistry & ML Abbreviations](#medical-bio-chemistry--ml-abbreviations)",
        "- [Arabic ↔ English Quick Lookup](#arabic--english-quick-lookup)",
        "- [Domain Concept & Synonym Index](#domain-concept--synonym-index)",
        "- [Category Directory](#category-directory)",
        "- [Complete Icon Catalog by Category](#complete-icon-catalog-by-category)",
        "",
        "## Duplicate Basenames Disambiguation",
        "",
        "Always check this table when a filename exists in multiple categories:",
        "",
        "| Filename | Exact Paths & Sizes | Disambiguation Note |",
        "| --- | --- | --- |",
    ]

    for fn, items in dup_basenames.items():
        refs = "<br>".join(
            f"[`{r['category']}/{r['file']}`](../icons/{r['category']}/{r['file']}) ({r['size_bytes']/1024:.1f} KB)"
            for r in items
        )
        note = DUPLICATE_NOTES.get(fn, "Select based on domain category.")
        lines.append(f"| `{fn}` | {refs} | {note} |")

    lines.extend([
        "",
        "## Medical, Bio, Chemistry & ML Abbreviations",
        "",
        "| Abbrev | Meaning / Related Terms | Top Exact Icon Matches (`../icons/`) |",
        "| --- | --- | --- |",
    ])

    featured_abbrevs = [
        "hcc", "rbc", "wbc", "qpcr", "pcr", "nmr", "ms", "ml", "ai", "dna", "rna",
        "mrna", "trna", "atp", "er", "crispr", "cas9", "elisa", "facs", "hplc",
        "mri", "ct", "ecg", "eeg", "wb", "ihc", "gwas", "ngs", "snp", "ld",
        "ab", "ig", "bbb", "gi", "cvd", "iv", "sem", "tem", "uv", "gfp",
        "pca", "umap", "tsne", "roc", "ic50", "cnn", "rnn", "gnn", "llm",
    ]
    for abbr in featured_abbrevs:
        if abbr not in ABBREVIATIONS:
            continue
        meaning = ", ".join(ABBREVIATIONS[abbr][:5])
        matches = _find_top_matches_for_term(abbr, bundle_records, limit=3)
        lines.append(f"| `{abbr}` | {meaning} | {_fmt_refs(matches)} |")

    lines.extend([
        "",
        "## Arabic ↔ English Quick Lookup",
        "",
        "Search directly using Arabic or English terms:",
        "",
        "| Arabic | English | Top Exact Icon Matches (`../icons/`) |",
        "| --- | --- | --- |",
    ])

    bilingual_terms = [
        "liver", "lung", "heart", "kidney", "brain", "neuron", "blood",
        "erythrocyte", "leukocyte", "platelet", "stomach", "intestine", "skin",
        "bone", "muscle", "eye", "ear", "pancreas", "spleen", "mitochondria",
        "nucleus", "ribosome", "membrane", "receptor", "antibody", "antigen",
        "macrophage", "bacteria", "virus", "phage", "fungus", "parasite",
        "cancer", "tumor", "chromosome", "dna", "rna", "protein", "enzyme",
        "pipette", "microscope", "centrifuge", "incubator", "flask", "tube",
        "syringe", "petri", "spectrometer", "nmr", "ms", "qpcr", "pcr",
        "elisa", "gel", "heatmap", "histogram", "scatter", "boxplot",
        "volcano", "manhattan", "venn", "mouse", "rat", "human", "fruitfly",
        "zebrafish", "plant", "flower", "leaf", "root", "rice", "computer",
        "ml", "ai", "network", "pill", "drug", "vaccine", "crispr", "sperm",
        "embryo", "tissue", "hcc",
    ]
    for eng in bilingual_terms:
        ar_list = ARABIC_TERMS.get(eng, [])
        if not ar_list:
            continue
        matches = _find_top_matches_for_term(eng, bundle_records, limit=3)
        lines.append(f"| {' / '.join(ar_list)} | `{eng}` | {_fmt_refs(matches)} |")

    lines.extend([
        "",
        "## Domain Concept & Synonym Index",
        "",
        "| Concept / Synonyms | Top Exact Icon Matches (`../icons/`) |",
        "| --- | --- |",
    ])

    for group in SYNONYM_GROUPS:
        head = group[0]
        matches = _find_top_matches_for_term(head, bundle_records, limit=3)
        label = ", ".join(group[:6])
        lines.append(f"| {label} | {_fmt_refs(matches)} |")

    lines.extend([
        "",
        "## Category Directory",
        "",
        "| Category | Arabic | Count | Description |",
        "| --- | --- | ---: | --- |",
    ])
    for cat in sorted(cat_counts):
        ar_cat = " / ".join(ARABIC_TERMS.get(cat, []))
        desc = CATEGORY_DESCRIPTIONS.get(cat, "")
        anchor = cat.lower().replace("_", "-")
        lines.append(f"| [`{cat}`](#cat-{anchor}) | {ar_cat} | {cat_counts[cat]} | {desc} |")

    lines.extend([
        "",
        "## Complete Icon Catalog by Category",
        "",
        "Every SVG icon in `../icons/` is listed below with its exact relative path, size, and searchable tags.",
        "",
    ])

    by_cat: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for rec in bundle_records:
        by_cat[rec["category"]].append(rec)

    for cat in sorted(by_cat):
        anchor = cat.lower().replace("_", "-")
        ar_cat = " / ".join(ARABIC_TERMS.get(cat, []))
        title_suffix = f" ({ar_cat})" if ar_cat else ""
        lines.append(f"### `{cat}`{title_suffix} — {len(by_cat[cat])} icons {{ #cat-{anchor} }}")
        lines.append("")
        lines.append("| File | Relative Path | Size | Keywords / Arabic / Notes |")
        lines.append("| --- | --- | ---: | --- |")
        for rec in by_cat[cat]:
            fn = rec["file"]
            rel = f"../icons/{cat}/{fn}"
            kb = f"{rec['size_bytes']/1024:.1f} KB"
            kw_preview = ", ".join(rec.get("keywords", [])[:10])
            notes: list[str] = []
            if rec.get("duplicate_basename"):
                others = ", ".join(f"`{o}`" for o in rec.get("same_name_in", []))
                notes.append(f"**DUP** (also in {others})")
            if rec.get("renamed_from"):
                notes.append(f"sanitized from `{rec['renamed_from']}`")
            meta_col = kw_preview
            if notes:
                meta_col = f"{'; '.join(notes)} — {meta_col}"
            lines.append(f"| `{fn}` | [`{rel}`]({rel}) | {kb} | {meta_col} |")
        lines.append("")

    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build clean flat-depth icon_pack delivery bundle.")
    parser.add_argument("--target", "-o", default="icon_pack", help="Output bundle folder (default: ./icon_pack)")
    parser.add_argument("--workspace-root", default=".", help="Workspace root")
    parser.add_argument("--raw-dir", default="assets/icons/raw", help="Untouched raw icon directory")
    parser.add_argument("--clean-dir", default="assets/icons/clean", help="Sanitized icon copies directory")
    parser.add_argument("--manifest", default="assets/icons/manifest.jsonl", help="Source manifest.jsonl")
    parser.add_argument("--rename-map", default="assets/icons/rename_map.json", help="Source rename_map.json")
    parser.add_argument("--categories", default="assets/icons/categories.json", help="Source categories.json")
    args = parser.parse_args(argv)

    result = build_bundle(
        target_dir=pathlib.Path(args.target),
        workspace_root=pathlib.Path(args.workspace_root),
        raw_dir=pathlib.Path(args.raw_dir),
        clean_dir=pathlib.Path(args.clean_dir),
        manifest_src=pathlib.Path(args.manifest),
        rename_map_src=pathlib.Path(args.rename_map),
        categories_src=pathlib.Path(args.categories),
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
