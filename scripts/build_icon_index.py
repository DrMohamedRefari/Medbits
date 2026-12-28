#!/usr/bin/env python3
"""Deterministic SVG icon indexer and sanitizer.

Scans an untouched raw icon directory (default: ./assets/icons/raw), validates
SVG files, records any filename sanitizations without mutating raw files,
optionally mirrors sanitized copies into ./assets/icons/clean, and writes:
  - ./assets/icons/manifest.jsonl
  - ./assets/icons/categories.json
  - ./assets/icons/rename_map.json
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import pathlib
import re
import shutil
import sys
import unicodedata
import xml.etree.ElementTree as ET
from typing import Any

# Bidirectional scientific/medical/biology/chemistry/ML abbreviation groups.
# Each entry maps an abbreviation to closely related full-form / domain terms.
ABBREVIATIONS: dict[str, list[str]] = {
    "ab": ["antibody", "immunoglobulin", "igg", "igm", "iga", "ige"],
    "adp": ["adenosine", "diphosphate", "nucleotide", "energy"],
    "afm": ["atomic", "force", "microscopy", "microscope"],
    "ag": ["antigen", "epitope"],
    "ai": ["artificial", "intelligence", "machine", "learning", "ml"],
    "amp": ["ampicillin", "antimicrobial", "peptide", "nucleotide"],
    "api": ["software", "interface", "endpoint"],
    "atp": ["adenosine", "triphosphate", "energy", "mitochondria", "mitochondrion"],
    "auc": ["area", "under", "curve", "roc", "classification"],
    "bbb": ["blood", "brain", "barrier"],
    "bp": ["blood", "pressure", "base", "pair"],
    "bcell": ["b", "cell", "lymphocyte", "immune", "plasma"],
    "cas9": ["crispr", "nuclease", "gene", "editing"],
    "cdna": ["complementary", "dna", "reverse", "transcription"],
    "cfu": ["colony", "forming", "unit", "agar", "plate"],
    "cnn": ["convolutional", "neural", "network", "deep", "learning", "ml"],
    "cns": ["central", "nervous", "system", "brain", "spinal"],
    "covid": ["sars", "cov", "coronavirus", "virus"],
    "crispr": ["cas9", "gene", "editing", "guide", "rna", "genome"],
    "ct": ["computed", "tomography", "scan", "imaging", "radiology"],
    "cvd": ["cardiovascular", "heart", "vascular", "disease"],
    "dc": ["dendritic", "cell", "immune", "apc"],
    "dna": ["deoxyribonucleic", "acid", "double", "helix", "genome", "gene", "genetics", "nucleic"],
    "ecg": ["electrocardiogram", "ekg", "heart", "cardiac", "rhythm", "wave"],
    "eeg": ["electroencephalogram", "brain", "wave", "neuro"],
    "ekg": ["electrocardiogram", "ecg", "heart", "cardiac", "rhythm"],
    "elisa": ["enzyme", "linked", "immunosorbent", "assay", "microplate", "well"],
    "em": ["electron", "microscopy", "microscope"],
    "er": ["endoplasmic", "reticulum", "organelle"],
    "facs": ["flow", "cytometry", "fluorescence", "sorting", "cell"],
    "fish": ["fluorescence", "situ", "hybridization", "probe"],
    "fmri": ["functional", "magnetic", "resonance", "imaging", "brain"],
    "gc": ["gas", "chromatography"],
    "gfp": ["green", "fluorescent", "protein", "reporter"],
    "gi": ["gastrointestinal", "gut", "intestine", "stomach", "digestive"],
    "gnn": ["graph", "neural", "network", "deep", "learning", "ml"],
    "gpu": ["graphics", "processing", "unit", "compute", "hardware"],
    "gwas": ["genome", "wide", "association", "study", "manhattan", "snp", "genomics"],
    "hcc": ["hepatocellular", "carcinoma", "liver", "hepatic", "cancer", "tumor"],
    "hiv": ["human", "immunodeficiency", "virus", "retrovirus"],
    "hplc": ["high", "performance", "liquid", "chromatography", "column"],
    "ic50": ["half", "maximal", "inhibitory", "concentration", "dose", "response"],
    "if": ["immunofluorescence", "fluorescence", "microscopy", "staining"],
    "ig": ["immunoglobulin", "antibody", "igg", "igm", "iga", "ige"],
    "iga": ["immunoglobulin", "antibody"],
    "ige": ["immunoglobulin", "antibody", "allergy"],
    "igg": ["immunoglobulin", "antibody"],
    "igm": ["immunoglobulin", "antibody"],
    "ihc": ["immunohistochemistry", "histology", "staining", "tissue"],
    "il": ["interleukin", "cytokine", "immune"],
    "ip": ["intraperitoneal", "injection", "immunoprecipitation"],
    "iv": ["intravenous", "infusion", "drip", "injection", "syringe"],
    "ko": ["knockout", "mutant", "deletion", "gene"],
    "lc": ["liquid", "chromatography", "hplc"],
    "ld": ["linkage", "disequilibrium", "haplotype", "genomics", "snp"],
    "llm": ["large", "language", "model", "transformer", "ai", "ml"],
    "mhc": ["major", "histocompatibility", "complex", "hla", "antigen"],
    "mirna": ["microrna", "rna", "noncoding"],
    "ml": ["machine", "learning", "ai", "model", "algorithm", "data"],
    "mri": ["magnetic", "resonance", "imaging", "scan", "radiology"],
    "mrna": ["messenger", "rna", "transcript", "translation"],
    "ms": ["mass", "spectrometry", "spectrometer", "spectrum", "proteomics"],
    "ngs": ["next", "generation", "sequencing", "genomics", "dna"],
    "nk": ["natural", "killer", "lymphocyte", "immune", "cell"],
    "nmr": ["nuclear", "magnetic", "resonance", "spectroscopy", "spectrum"],
    "np": ["nanoparticle", "nano", "nanotechnology"],
    "pcr": ["polymerase", "chain", "reaction", "thermal", "cycler", "thermocycler", "amplification"],
    "pdb": ["protein", "data", "bank", "structure"],
    "pet": ["positron", "emission", "tomography", "imaging", "scan"],
    "ph": ["acidity", "alkalinity", "buffer", "meter"],
    "pca": ["principal", "component", "analysis", "dimensionality", "reduction"],
    "pns": ["peripheral", "nervous", "system", "nerve"],
    "ppi": ["protein", "interaction", "network"],
    "qpcr": ["quantitative", "pcr", "realtime", "rt", "amplification", "dna", "rna"],
    "rbc": ["red", "blood", "cell", "erythrocyte", "erythrocytes", "hematology"],
    "rfp": ["red", "fluorescent", "protein", "reporter"],
    "rna": ["ribonucleic", "acid", "mrna", "trna", "rrna", "transcript", "nucleic"],
    "rnaseq": ["rna", "sequencing", "transcriptomics", "gene", "expression"],
    "rnn": ["recurrent", "neural", "network", "sequence", "ml"],
    "roc": ["receiver", "operating", "characteristic", "curve", "auc", "classification"],
    "ros": ["reactive", "oxygen", "species", "oxidative", "stress"],
    "rrna": ["ribosomal", "rna", "ribosome"],
    "rtpcr": ["reverse", "transcription", "pcr", "qpcr"],
    "sars": ["coronavirus", "covid", "virus", "respiratory"],
    "sc": ["single", "cell", "subcutaneous"],
    "scrna": ["single", "cell", "rna", "sequencing"],
    "sem": ["scanning", "electron", "microscope", "microscopy"],
    "sirna": ["small", "interfering", "rna", "knockdown", "rnai"],
    "snp": ["single", "nucleotide", "polymorphism", "variant", "mutation", "allele"],
    "tcell": ["t", "cell", "lymphocyte", "immune", "cd4", "cd8"],
    "tem": ["transmission", "electron", "microscope", "microscopy"],
    "tf": ["transcription", "factor", "binding", "gene"],
    "trna": ["transfer", "rna", "anticodon", "translation"],
    "tsne": ["embedding", "dimensionality", "reduction", "cluster", "scatter"],
    "umap": ["embedding", "dimensionality", "reduction", "cluster", "scatter"],
    "uv": ["ultraviolet", "absorbance", "spectrophotometer", "light"],
    "wb": ["western", "blot", "immunoblot", "gel", "protein"],
    "wbc": ["white", "blood", "cell", "leukocyte", "leukocytes", "immune"],
    "wt": ["wildtype", "wild", "type", "control"],
    "xray": ["x", "ray", "radiography", "imaging", "crystallography"],
}

# Bidirectional domain synonym clusters.
SYNONYM_GROUPS: list[list[str]] = [
    ["liver", "hepatic", "hepatocyte", "hepatocellular", "hcc", "bile"],
    ["kidney", "renal", "nephron", "glomerulus"],
    ["heart", "cardiac", "cardiovascular", "myocardial", "coronary", "ecg", "ekg"],
    ["lung", "pulmonary", "respiratory", "alveolus", "alveoli", "bronchus", "bronchial", "trachea"],
    ["brain", "cerebral", "cortical", "cortex", "neural", "neuro", "cns", "neuroscience"],
    ["neuron", "neurone", "nerve", "axon", "dendrite", "synapse", "synaptic", "neural", "neuroscience"],
    ["blood", "vascular", "hematology", "serum", "plasma", "circulation"],
    ["erythrocyte", "erythrocytes", "rbc", "redbloodcell"],
    ["leukocyte", "leukocytes", "wbc", "whitebloodcell"],
    ["platelet", "platelets", "thrombocyte", "thrombocytes"],
    ["stomach", "gastric", "gi", "digestive"],
    ["intestine", "intestinal", "gut", "colon", "bowel", "enteric", "gi"],
    ["skin", "dermal", "dermis", "epidermal", "epidermis", "cutaneous"],
    ["bone", "skeletal", "osseous", "osteoblast", "osteoclast", "marrow"],
    ["muscle", "muscular", "myocyte", "myofibril", "sarcomere"],
    ["eye", "ocular", "retina", "retinal", "cornea", "optic", "vision"],
    ["ear", "auditory", "cochlea", "inner"],
    ["pancreas", "pancreatic", "islet", "insulin"],
    ["spleen", "splenic", "lymphoid"],
    ["lymph", "lymphatic", "lymphocyte", "node"],
    ["mitochondria", "mitochondrion", "mitochondrial", "mito", "cristae"],
    ["nucleus", "nuclei", "nuclear", "nucleolus", "karyotype"],
    ["ribosome", "ribosomal", "rrna", "translation"],
    ["membrane", "bilayer", "phospholipid", "lipid"],
    ["receptor", "channel", "transporter", "gpcr", "ion"],
    ["antibody", "immunoglobulin", "igg", "igm", "iga", "ige"],
    ["macrophage", "phagocyte", "monocyte"],
    ["bacteria", "bacterium", "bacterial", "microbe", "microbial", "prokaryote"],
    ["virus", "viral", "virion", "capsid", "phage", "bacteriophage"],
    ["fungus", "fungi", "fungal", "yeast", "mold", "hyphae"],
    ["parasite", "parasitic", "protozoa", "helminth", "worm"],
    ["cancer", "tumor", "tumour", "carcinoma", "oncology", "malignant", "metastasis", "neoplasm"],
    ["chromosome", "chromatid", "chromatin", "histone", "nucleosome", "karyotype"],
    ["pipette", "pipet", "micropipette", "dropper", "dispenser", "tip"],
    ["microscope", "microscopy", "magnifying", "lens", "objective"],
    ["flask", "erlenmeyer", "conical", "beaker", "bottle", "glassware"],
    ["tube", "testtube", "vial", "eppendorf", "microcentrifuge", "falcon", "conical"],
    ["syringe", "needle", "injection", "injector", "iv"],
    ["petri", "dish", "agar", "plate", "culture"],
    ["centrifuge", "rotor", "spin", "pellet"],
    ["incubator", "shaker", "oven", "chamber"],
    ["thermometer", "temperature", "temp"],
    ["spectrometer", "spectrometry", "spectrophotometer", "spectroscopy"],
    ["heatmap", "heat", "clustermap", "matrix", "correlation", "grid"],
    ["histogram", "bar", "barplot", "barchart", "distribution"],
    ["scatter", "scatterplot", "dotplot", "points"],
    ["boxplot", "box", "violin", "whisker", "quantile"],
    ["line", "lineplot", "curve", "timeseries", "trend"],
    ["volcano", "differential", "expression", "foldchange"],
    ["manhattan", "gwas", "loci", "association"],
    ["venn", "overlap", "intersection", "set"],
    ["pie", "piechart", "donut", "proportion"],
    ["graph", "chart", "plot", "diagram", "figure", "visualization"],
    ["mouse", "mice", "murine", "rodent"],
    ["rat", "rodent", "murine"],
    ["human", "person", "patient", "people", "homo"],
    ["fly", "flies", "fruitfly", "drosophila"],
    ["zebrafish", "danio", "fish"],
    ["plant", "flora", "botanical", "leaf", "leaves", "seedling", "arabidopsis"],
    ["flower", "blossom", "petal", "floral"],
    ["root", "roots", "rhizosphere"],
    ["computer", "laptop", "desktop", "server", "cpu", "gpu", "workstation", "hardware"],
    ["network", "neural", "layer", "node", "edge", "mlp", "cnn", "rnn", "gnn"],
    ["pill", "tablet", "capsule", "drug", "medication", "medicine", "pharma", "pharmaceutical"],
    ["vaccine", "immunization", "vaccination", "jab"],
    ["blood_vessel", "vessel", "artery", "arteries", "vein", "veins", "capillary", "capillaries"],
    ["vessel", "artery", "vein", "capillary", "vascular"],
    ["arrow", "pointer", "direction", "flow"],
    ["dna", "helix", "doublehelix", "genome", "genomic", "genetic", "gene"],
    ["rna", "mrna", "trna", "rrna", "mirna", "sirna", "transcript", "transcriptome"],
    ["protein", "peptide", "polypeptide", "enzyme", "amino", "residue"],
    ["lipid", "fat", "fatty", "triglyceride", "cholesterol", "phospholipid"],
    ["carbohydrate", "sugar", "glucose", "glycan", "polysaccharide"],
    ["cell", "cellular", "cytoplasm", "cytosol"],
    ["apoptosis", "necrosis", "pyroptosis", "death"],
    ["mitosis", "meiosis", "division", "proliferation", "cycle"],
    ["sequencer", "sequencing", "ngs", "illumina", "nanopore", "pacbio"],
    ["gel", "electrophoresis", "agarose", "sds", "page", "blot"],
    ["scale", "balance", "weigh", "weight", "mass"],
]

# Simple irregular plural -> singular map
IRREGULAR_SINGULAR: dict[str, str] = {
    "alveoli": "alveolus",
    "bacteria": "bacterium",
    "bronchi": "bronchus",
    "children": "child",
    "chromosomes": "chromosome",
    "criteria": "criterion",
    "cilia": "cilium",
    "dendrites": "dendrite",
    "embryos": "embryo",
    "erythrocytes": "erythrocyte",
    "fungi": "fungus",
    "flagella": "flagellum",
    "flies": "fly",
    "ganglia": "ganglion",
    "gloves": "glove",
    "hyphae": "hypha",
    "larvae": "larva",
    "leaves": "leaf",
    "leukocytes": "leukocyte",
    "loci": "locus",
    "macrophages": "macrophage",
    "men": "man",
    "mice": "mouse",
    "mitochondria": "mitochondrion",
    "nuclei": "nucleus",
    "ova": "ovum",
    "ovaries": "ovary",
    "people": "person",
    "phenomena": "phenomenon",
    "platelets": "platelet",
    "protozoa": "protozoon",
    "species": "species",
    "spectra": "spectrum",
    "stimuli": "stimulus",
    "synapses": "synapse",
    "teeth": "tooth",
    "testes": "testis",
    "tissues": "tissue",
    "veins": "vein",
    "arteries": "artery",
    "villi": "villus",
    "viruses": "virus",
    "women": "woman",
    "antibodies": "antibody",
    "colonies": "colony",
    "capillaries": "capillary",
    "biopsies": "biopsy",
    "catheters": "catheter",
}

# Stopwords excluded from expansion/token noise (kept only if alone in stem)
STOPWORDS = {"a", "an", "and", "at", "by", "for", "from", "in", "is", "of", "on", "or", "the", "to", "with", "no", "cc"}

# Specific defining terms that map cleanly in reverse -> abbreviation.
# Avoid generic words like "cell", "blood", "red", "nuclear", "acid", "dna", "rna", "data", "model".
REVERSE_ABBREV_MAP: dict[str, list[str]] = {
    "antibody": ["ab", "ig"],
    "immunoglobulin": ["ab", "ig"],
    "antigen": ["ag"],
    "adenosine": ["atp", "adp"],
    "triphosphate": ["atp"],
    "diphosphate": ["adp"],
    "cardiovascular": ["cvd"],
    "hepatocellular": ["hcc"],
    "carcinoma": ["hcc"],
    "erythrocyte": ["rbc"],
    "erythrocytes": ["rbc"],
    "leukocyte": ["wbc"],
    "leukocytes": ["wbc"],
    "lymphocyte": ["tcell", "bcell", "nk"],
    "deoxyribonucleic": ["dna"],
    "ribonucleic": ["rna"],
    "electrocardiogram": ["ecg", "ekg"],
    "electroencephalogram": ["eeg"],
    "thermocycler": ["pcr", "qpcr"],
    "polymerase": ["pcr"],
    "cytometry": ["facs"],
    "immunosorbent": ["elisa"],
    "chromatography": ["hplc", "lc", "gc"],
    "spectrometry": ["ms"],
    "spectrometer": ["ms"],
    "spectroscopy": ["nmr"],
    "tomography": ["ct", "pet"],
    "immunofluorescence": ["if"],
    "immunohistochemistry": ["ihc"],
    "hybridization": ["fish"],
    "gastrointestinal": ["gi"],
    "neuroscience": ["cns"],
    "coronavirus": ["covid", "sars"],
    "retrovirus": ["hiv"],
    "endoplasmic": ["er"],
    "reticulum": ["er"],
    "knockout": ["ko"],
    "wildtype": ["wt"],
    "polymorphism": ["snp"],
    "haplotype": ["ld"],
    "manhattan": ["gwas"],
    "bacteriophage": ["phage"],
    "interleukin": ["il"],
    "histocompatibility": ["mhc"],
    "mitochondrial": ["atp"],
    "microrna": ["mirna"],
    "transcriptomics": ["rnaseq"],
    "dimensionality": ["pca", "umap", "tsne"],
    "workstation": ["gpu"],
    "neural": ["ml", "ai", "cnn", "rnn", "gnn"],
    "transformer": ["llm", "ai", "ml"],
}

# Build reverse lookup maps once
_SYNONYM_MAP: dict[str, set[str]] = collections.defaultdict(set)
for group in SYNONYM_GROUPS:
    clean_group = [w.lower() for w in group]
    for word in clean_group:
        for peer in clean_group:
            if peer != word:
                _SYNONYM_MAP[word].add(peer)

_ABBREV_REVERSE: dict[str, set[str]] = collections.defaultdict(set)
for term, abbrs in REVERSE_ABBREV_MAP.items():
    for abbr in abbrs:
        _ABBREV_REVERSE[term].add(abbr)


def singularize(word: str) -> str | None:
    """Return a conservative singular form if different from input."""
    if word in IRREGULAR_SINGULAR:
        return IRREGULAR_SINGULAR[word]
    if len(word) <= 3:
        return None
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    if word.endswith("ses") and len(word) > 4 and not word.endswith("ases"):
        return word[:-2]
    if word.endswith("s") and not word.endswith(("ss", "us", "is", "as", "os", "gs", "ms")):
        return word[:-1]
    return None


def sanitize_filename(raw_name: str) -> tuple[str, list[str]]:
    """Return (sanitized_filename, list_of_reasons). Empty reasons if already clean."""
    reasons: list[str] = []
    name = raw_name

    # Control / line-wrap whitespace
    if re.search(r"[\r\n\t]", name):
        name = re.sub(r"[\r\n\t]+", "", name)
        reasons.append("line_wrap_or_control_char")

    if name != name.strip():
        name = name.strip()
        reasons.append("leading_or_trailing_whitespace")

    # Unicode normalization
    if not name.isascii():
        name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
        reasons.append("non_ascii_chars")

    # Fix broken or mixed-case .svg extensions (e.g. ".sv g", ".SVG", "..svg")
    lower = name.lower()
    if re.search(r"\.\s*s\s*v\s*g$", lower) and not lower.endswith(".svg"):
        name = re.sub(r"\.\s*s\s*v\s*g$", ".svg", name, flags=re.IGNORECASE)
        reasons.append("broken_extension")

    if lower.endswith(".svg") and not name.endswith(".svg"):
        name = name[:-4] + ".svg"
        reasons.append("uppercase_extension")

    # Separate stem and extension
    if name.lower().endswith(".svg"):
        stem = name[:-4]
        ext = ".svg"
    else:
        stem, ext = os.path.splitext(name)
        if ext.lower() != ext:
            ext = ext.lower()
            reasons.append("uppercase_extension")

    # Double/repeated dots before extension or inside stem
    if stem.endswith(".") or ".." in raw_name:
        if stem.endswith("."):
            stem = stem.rstrip(".")
            reasons.append("double_dot_before_ext")
        if ".." in stem:
            stem = re.sub(r"\.{2,}", ".", stem)
            reasons.append("double_dot_in_stem")

    # Uppercase letters
    if stem != stem.lower():
        stem = stem.lower()
        reasons.append("uppercase_chars")

    # Whitespace inside stem
    if " " in stem:
        stem = re.sub(r"\s+", "_", stem)
        reasons.append("spaces_in_name")

    # Stray characters outside [a-z0-9._-]
    if re.search(r"[^a-z0-9._-]", stem):
        stem = re.sub(r"[^a-z0-9._-]+", "_", stem)
        reasons.append("stray_chars")

    # Repeated separators
    if re.search(r"__+|--+|_-|-_", stem):
        stem = re.sub(r"__+", "_", stem)
        stem = re.sub(r"--+", "-", stem)
        stem = re.sub(r"[_-]{2,}", "-", stem)
        reasons.append("repeated_separator")

    # Leading/trailing separators
    trimmed = stem.strip("._-")
    if trimmed != stem and trimmed:
        stem = trimmed
        reasons.append("edge_separator")

    if not stem:
        stem = "unnamed_icon"
        reasons.append("empty_stem_fallback")

    clean = f"{stem}{ext}"
    if clean == raw_name:
        return raw_name, []
    # Deduplicate reasons preserving order
    dedup_reasons = list(dict.fromkeys(reasons)) or ["normalized"]
    return clean, dedup_reasons


def split_tokens(text: str) -> list[str]:
    """Split a filename stem or category into normalized lowercase tokens."""
    # Insert boundary for camelCase / PascalCase if any
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", text)
    s = s.lower()
    raw_parts = re.split(r"[^a-z0-9]+", s)
    tokens: list[str] = []
    for part in raw_parts:
        if not part:
            continue
        tokens.append(part)
        # Also split alpha/digit boundaries for long combos like 'cell2' -> 'cell'
        m = re.match(r"^([a-z]{3,})(\d+)$", part)
        if m:
            tokens.append(m.group(1))
    return list(dict.fromkeys(tokens))


def build_keywords_and_tokens(stem: str, category: str) -> tuple[list[str], list[str], list[str]]:
    """Return (keywords, tokens, name_tokens).

    - name_tokens: direct tokens from the icon filename stem (for high-precision scoring)
    - keywords: direct tokens + category tokens + direct abbreviations/singulars
    - tokens: full deduplicated search token list including domain synonyms
    """
    name_tokens = split_tokens(stem)
    cat_tokens = [t for t in split_tokens(category) if t not in STOPWORDS and t != "0"]

    # Include compact joined token when useful (e.g. "rna_seq" -> "rnaseq", "t_cell" -> "tcell")
    joined_candidates: list[str] = []
    for i in range(len(name_tokens) - 1):
        pair = name_tokens[i] + name_tokens[i + 1]
        if pair in ABBREVIATIONS or pair in _SYNONYM_MAP:
            joined_candidates.append(pair)

    # Bigram/phrase -> exact abbreviation mapping (checks name and category tokens independently)
    phrase_abbrevs: list[str] = []
    for source_toks in (name_tokens, cat_tokens):
        s_set = set(source_toks)
        if {"machine", "learning"}.issubset(s_set):
            phrase_abbrevs.extend(["ml", "ai"])
        if {"red", "blood", "cell"}.issubset(s_set) or {"red", "blood", "cells"}.issubset(s_set):
            phrase_abbrevs.append("rbc")
        if {"white", "blood", "cell"}.issubset(s_set) or {"white", "blood", "cells"}.issubset(s_set):
            phrase_abbrevs.append("wbc")
        if {"mass", "spectrometer"}.issubset(s_set) or {"mass", "spectrometry"}.issubset(s_set):
            phrase_abbrevs.append("ms")
        if {"magnetic", "resonance"}.issubset(s_set) and "imaging" in s_set:
            phrase_abbrevs.append("mri")
        if {"nuclear", "magnetic", "resonance"}.issubset(s_set):
            phrase_abbrevs.append("nmr")
        if {"western", "blot"}.issubset(s_set):
            phrase_abbrevs.append("wb")
        if {"flow", "cytometry"}.issubset(s_set):
            phrase_abbrevs.append("facs")
        if {"blood", "brain", "barrier"}.issubset(s_set):
            phrase_abbrevs.append("bbb")
        if {"endoplasmic", "reticulum"}.issubset(s_set):
            phrase_abbrevs.append("er")
        if {"neural", "network"}.issubset(s_set) or {"neural", "networks"}.issubset(s_set):
            phrase_abbrevs.extend(["ml", "ai"])
        if {"electron", "microscope"}.issubset(s_set) or {"electron", "microscopy"}.issubset(s_set):
            phrase_abbrevs.append("em")
        if {"rna", "seq"}.issubset(s_set) or {"rna", "sequencing"}.issubset(s_set):
            phrase_abbrevs.append("rnaseq")
        if {"dose", "response"}.issubset(s_set):
            phrase_abbrevs.append("ic50")
    phrase_abbrevs = list(dict.fromkeys(phrase_abbrevs))

    keywords_set: list[str] = []
    seen_kw: set[str] = set()

    def add_kw(t: str) -> None:
        if t and t not in seen_kw and len(t) >= 1:
            seen_kw.add(t)
            keywords_set.append(t)

    for t in name_tokens:
        add_kw(t)
        sg = singularize(t)
        if sg:
            add_kw(sg)
    for t in joined_candidates:
        add_kw(t)
    for t in phrase_abbrevs:
        add_kw(t)
    for t in cat_tokens:
        add_kw(t)

    # Expand abbreviations & synonyms into full token set
    tokens_set: list[str] = []
    seen_tok: set[str] = set()

    def add_tok(t: str) -> None:
        if t and t not in seen_tok and t not in STOPWORDS and len(t) >= 2:
            seen_tok.add(t)
            tokens_set.append(t)

    # Keep single-char tokens only if directly in name_tokens (e.g., t_cell, b_cell, vitamin_c)
    for t in name_tokens:
        if t and t not in seen_tok:
            seen_tok.add(t)
            tokens_set.append(t)

    base_for_expansion = list(keywords_set)
    for t in base_for_expansion:
        add_tok(t)
        if t in ABBREVIATIONS:
            for exp in ABBREVIATIONS[t]:
                add_tok(exp)
        if t in _ABBREV_REVERSE:
            for abbr in _ABBREV_REVERSE[t]:
                add_tok(abbr)
        if t in _SYNONYM_MAP:
            for syn in sorted(_SYNONYM_MAP[t]):
                add_tok(syn)
        sg = singularize(t)
        if sg and sg != t:
            add_tok(sg)
            if sg in ABBREVIATIONS:
                for exp in ABBREVIATIONS[sg]:
                    add_tok(exp)
            if sg in _SYNONYM_MAP:
                for syn in sorted(_SYNONYM_MAP[sg]):
                    add_tok(syn)

    # Add direct abbreviations that map *from* direct name tokens into keywords too
    for t in list(name_tokens) + joined_candidates:
        if t in ABBREVIATIONS:
            for exp in ABBREVIATIONS[t][:4]:
                add_kw(exp)
        sg = singularize(t)
        if sg and sg in _ABBREV_REVERSE:
            for abbr in sorted(_ABBREV_REVERSE[sg]):
                add_kw(abbr)
        if t in _ABBREV_REVERSE:
            for abbr in sorted(_ABBREV_REVERSE[t]):
                add_kw(abbr)

    return keywords_set, tokens_set, name_tokens


def validate_and_inspect_svg(path: pathlib.Path) -> tuple[bool, str | None, dict[str, Any]]:
    """Validate an SVG file without keeping its body in memory.

    Returns (is_valid, error_reason, meta).
    """
    try:
        size_bytes = path.stat().st_size
    except OSError as exc:
        return False, f"stat_error: {exc}", {}

    if size_bytes == 0:
        return False, "empty_file", {"size_bytes": 0}

    meta: dict[str, Any] = {"size_bytes": size_bytes}

    # Compute sha256 in chunks
    h = hashlib.sha256()
    head = b""
    try:
        with open(path, "rb") as f:
            while True:
                chunk = f.read(65536)
                if not chunk:
                    break
                if len(head) < 4096:
                    head += chunk[: 4096 - len(head)]
                h.update(chunk)
    except OSError as exc:
        return False, f"read_error: {exc}", meta

    meta["sha256_short"] = h.hexdigest()[:12]

    head_text = head.decode("utf-8", errors="ignore").lstrip("\ufeff \t\r\n")
    if "<svg" not in head_text.lower():
        return False, "missing_svg_tag", meta

    # Strict streaming XML root validation using iterparse
    try:
        root_tag = None
        for event, elem in ET.iterparse(path, events=("start",)):
            root_tag = elem.tag
            vb = elem.attrib.get("viewBox") or elem.attrib.get("viewbox")
            w = elem.attrib.get("width")
            h_attr = elem.attrib.get("height")
            if vb:
                meta["viewBox"] = vb.strip()
            if w:
                meta["width"] = w.strip()
            if h_attr:
                meta["height"] = h_attr.strip()
            break
        if root_tag is None or not root_tag.lower().endswith("svg"):
            return False, f"unexpected_root_tag:{root_tag}", meta
    except ET.ParseError as exc:
        return False, f"xml_parse_error: {exc}", meta

    return True, None, meta


def looks_like_svg_file(filename: str) -> bool:
    """Match .svg plus malformed/line-wrapped .svg extensions."""
    compact = re.sub(r"[\s\r\n\t]+", "", filename).lower()
    return compact.endswith(".svg")


def build_index(
    raw_dir: pathlib.Path,
    out_dir: pathlib.Path,
    workspace_root: pathlib.Path,
    clean_dir: pathlib.Path | None = None,
    mirror_all_clean: bool = False,
) -> dict[str, Any]:
    raw_dir = raw_dir.resolve()
    out_dir = out_dir.resolve()
    workspace_root = workspace_root.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    if not raw_dir.exists():
        raise FileNotFoundError(f"Raw icon directory not found: {raw_dir}")

    # Collect all directories & candidate files deterministically
    all_dirs: list[pathlib.Path] = []
    all_files: list[pathlib.Path] = []
    for dirpath, dirnames, filenames in os.walk(raw_dir):
        dirnames.sort()
        filenames.sort()
        dp = pathlib.Path(dirpath)
        if dp != raw_dir:
            all_dirs.append(dp)
        for fn in filenames:
            all_files.append(dp / fn)

    # Detect empty category directories
    empty_categories: list[str] = []
    for dp in sorted(all_dirs):
        try:
            has_any = any(p.is_file() for p in dp.rglob("*"))
        except OSError:
            has_any = False
        if not has_any:
            empty_categories.append(dp.relative_to(raw_dir).as_posix())

    non_svg_files: list[str] = []
    skipped_files: list[dict[str, Any]] = []
    rename_entries: list[dict[str, Any]] = []
    manifest_records: list[dict[str, Any]] = []
    categories_agg: dict[str, dict[str, Any]] = {}
    basename_locs: dict[str, list[str]] = collections.defaultdict(list)
    hash_locs: dict[str, list[str]] = collections.defaultdict(list)
    used_ids: set[str] = set()
    used_clean_paths: set[str] = set()

    if clean_dir is not None:
        clean_dir = clean_dir.resolve()
        clean_dir.mkdir(parents=True, exist_ok=True)

    for fpath in sorted(all_files, key=lambda p: p.relative_to(raw_dir).as_posix()):
        rel_from_raw = fpath.relative_to(raw_dir)
        parts = rel_from_raw.parts
        if len(parts) >= 2:
            category = parts[0]
            sub_dir = pathlib.Path(*parts[:-1])
        else:
            category = "uncategorized"
            sub_dir = pathlib.Path(".")

        raw_name = fpath.name
        try:
            rel_path = fpath.relative_to(workspace_root).as_posix()
        except ValueError:
            rel_path = fpath.as_posix()

        if not looks_like_svg_file(raw_name):
            non_svg_files.append(rel_path)
            continue

        is_valid, err, meta = validate_and_inspect_svg(fpath)
        if not is_valid:
            skipped_files.append({
                "rel_path": rel_path,
                "category": category,
                "reason": err,
                "size_bytes": meta.get("size_bytes", 0),
            })
            continue

        clean_name, reasons = sanitize_filename(raw_name)
        clean_stem = os.path.splitext(clean_name)[0]

        # Build collision-free clean path inside clean_dir if enabled
        clean_rel_path: str | None = None
        if clean_dir is not None and (mirror_all_clean or reasons):
            candidate_name = clean_name
            counter = 2
            while True:
                cand_rel = (sub_dir / candidate_name).as_posix() if str(sub_dir) != "." else candidate_name
                if cand_rel not in used_clean_paths:
                    used_clean_paths.add(cand_rel)
                    break
                stem_base, ext_base = os.path.splitext(clean_name)
                candidate_name = f"{stem_base}_{counter}{ext_base}"
                counter += 1
            dest = clean_dir / cand_rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            # Only copy when missing or size/mtime differs (fast idempotent reruns)
            if not dest.exists() or dest.stat().st_size != meta["size_bytes"]:
                shutil.copy2(fpath, dest)
            try:
                clean_rel_path = dest.relative_to(workspace_root).as_posix()
            except ValueError:
                clean_rel_path = dest.as_posix()
            if candidate_name != clean_name:
                reasons.append("collision_disambiguated")
                clean_name = candidate_name
                clean_stem = os.path.splitext(clean_name)[0]

        if reasons:
            entry: dict[str, Any] = {
                "category": category,
                "old_name": raw_name,
                "new_name": clean_name,
                "raw_path": rel_path,
                "reasons": reasons,
            }
            if clean_rel_path:
                entry["clean_path"] = clean_rel_path
            rename_entries.append(entry)

        # Deterministic unique ID
        base_id = f"{category}/{clean_stem}" if str(sub_dir) == category else f"{sub_dir.as_posix()}/{clean_stem}"
        icon_id = base_id
        suffix = 2
        while icon_id in used_ids:
            icon_id = f"{base_id}_{suffix}"
            suffix += 1
        used_ids.add(icon_id)

        keywords, tokens, name_tokens = build_keywords_and_tokens(clean_stem, category)

        record: dict[str, Any] = {
            "id": icon_id,
            "name": clean_stem,
            "category": category,
            "rel_path": rel_path,
            "clean_name": clean_name,
            "name_tokens": name_tokens,
            "keywords": keywords,
            "tokens": tokens,
            "size_bytes": meta["size_bytes"],
            "sha256_short": meta["sha256_short"],
        }
        if clean_name != raw_name:
            record["raw_name"] = raw_name
        if clean_rel_path:
            record["clean_rel_path"] = clean_rel_path
        if "viewBox" in meta:
            record["viewBox"] = meta["viewBox"]

        manifest_records.append(record)

        basename_locs[clean_name.lower()].append(rel_path)
        hash_locs[meta["sha256_short"]].append(rel_path)

        cat_entry = categories_agg.setdefault(
            category,
            {
                "count": 0,
                "total_bytes": 0,
                "renamed_count": 0,
                "tokens": split_tokens(category),
                "sample_icons": [],
            },
        )
        cat_entry["count"] += 1
        cat_entry["total_bytes"] += meta["size_bytes"]
        if reasons:
            cat_entry["renamed_count"] += 1
        if len(cat_entry["sample_icons"]) < 5:
            cat_entry["sample_icons"].append(clean_stem)

    # Sort manifest deterministically by id
    manifest_records.sort(key=lambda r: r["id"])

    duplicate_basenames = {
        name: sorted(paths)
        for name, paths in sorted(basename_locs.items())
        if len(paths) > 1
    }
    duplicate_content_groups = [
        {"sha256_short": h, "paths": sorted(paths)}
        for h, paths in sorted(hash_locs.items())
        if len(paths) > 1
    ]

    # Write manifest.jsonl
    manifest_path = out_dir / "manifest.jsonl"
    with open(manifest_path, "w", encoding="utf-8", newline="\n") as f:
        for rec in manifest_records:
            f.write(json.dumps(rec, ensure_ascii=False, separators=(",", ":")) + "\n")

    # Write rename_map.json
    rename_map_path = out_dir / "rename_map.json"
    rename_summary = {
        "total_renamed": len(rename_entries),
        "reason_counts": dict(
            sorted(collections.Counter(r for e in rename_entries for r in e["reasons"]).items())
        ),
        "renames": rename_entries,
    }
    with open(rename_map_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(rename_summary, f, indent=2, ensure_ascii=False)
        f.write("\n")

    # Write categories.json
    categories_path = out_dir / "categories.json"
    ordered_categories = dict(sorted(categories_agg.items()))
    categories_payload = {
        "total_icons": len(manifest_records),
        "total_categories": len(ordered_categories),
        "empty_categories": empty_categories,
        "skipped_count": len(skipped_files),
        "skipped_files": skipped_files,
        "non_svg_files_count": len(non_svg_files),
        "non_svg_files": non_svg_files,
        "renamed_count": len(rename_entries),
        "duplicate_basename_count": len(duplicate_basenames),
        "duplicate_basenames": duplicate_basenames,
        "duplicate_content_group_count": len(duplicate_content_groups),
        "duplicate_content_groups": duplicate_content_groups,
        "total_size_mb": round(sum(r["size_bytes"] for r in manifest_records) / (1024 * 1024), 2),
        "categories": ordered_categories,
    }
    with open(categories_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(categories_payload, f, indent=2, ensure_ascii=False)
        f.write("\n")

    return {
        "manifest_path": str(manifest_path),
        "categories_path": str(categories_path),
        "rename_map_path": str(rename_map_path),
        "total_icons": len(manifest_records),
        "total_categories": len(ordered_categories),
        "empty_categories": empty_categories,
        "skipped_count": len(skipped_files),
        "non_svg_files_count": len(non_svg_files),
        "renamed_count": len(rename_entries),
        "duplicate_basename_count": len(duplicate_basenames),
        "duplicate_content_group_count": len(duplicate_content_groups),
        "total_size_mb": categories_payload["total_size_mb"],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build deterministic SVG icon index and rename map.")
    parser.add_argument("--raw-dir", default="assets/icons/raw", help="Untouched raw SVG root directory")
    parser.add_argument("--out-dir", default="assets/icons", help="Output directory for index JSON/JSONL files")
    parser.add_argument(
        "--clean-dir",
        default="assets/icons/clean",
        help="Directory to place sanitized copies (pass empty string to disable)",
    )
    parser.add_argument(
        "--mirror-all-clean",
        action="store_true",
        help="Copy all icons into clean-dir (default: copy only sanitized/renamed icons to save space)",
    )
    parser.add_argument("--workspace-root", default=".", help="Workspace root for relative paths")
    args = parser.parse_args(argv)

    clean_dir = pathlib.Path(args.clean_dir) if args.clean_dir else None
    summary = build_index(
        raw_dir=pathlib.Path(args.raw_dir),
        out_dir=pathlib.Path(args.out_dir),
        workspace_root=pathlib.Path(args.workspace_root),
        clean_dir=clean_dir,
        mirror_all_clean=args.mirror_all_clean,
    )
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
