#!/usr/bin/env python3
"""Fast CLI lookup and safe export utility for the local SVG icon manifest.

Examples:
  python3 scripts/find_icon.py "liver"
  python3 scripts/find_icon.py "pipette" --category lab_apparatus --limit 5
  python3 scripts/find_icon.py "heatmap" --json
  python3 scripts/find_icon.py "mitochondria" --limit 2 --export-to ./project/icons
  python3 scripts/find_icon.py --export-id human_physiology/lung-lobes --export-to ./project/icons
"""

from __future__ import annotations

import argparse
import difflib
import json
import pathlib
import re
import shutil
import sys
import time
from typing import Any


def normalize_query(query: str) -> tuple[str, list[str]]:
    """Return (normalized_stem_string, query_tokens), preserving Arabic/Unicode tokens."""
    s = query.strip().lower()
    norm = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    tokens = [t for t in re.split(r"[^\w]+", s, flags=re.UNICODE) if t]
    return norm, list(dict.fromkeys(tokens))


def load_manifest(manifest_path: pathlib.Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    with open(manifest_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rec = json.loads(line)
                # Normalize schema across assets/icons/manifest.jsonl and icon_pack/docs/manifest.jsonl
                if "name" not in rec:
                    fname = rec.get("file") or rec.get("clean_name") or ""
                    rec["name"] = pathlib.Path(fname).stem
                if "clean_name" not in rec:
                    rec["clean_name"] = rec.get("file") or f"{rec['name']}.svg"
                if "name_tokens" not in rec:
                    rec["name_tokens"] = [t for t in re.split(r"[^a-z0-9]+", rec["name"].lower()) if t]
                records.append(rec)
    return records


def _compact_sep(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", s.lower())


def score_record(
    rec: dict[str, Any],
    norm_query: str,
    query_tokens: list[str],
    query_joined: str,
    raw_query_lower: str,
) -> tuple[float, list[str]]:
    """Compute a deterministic relevance score and short match reasons."""
    name: str = rec["name"].lower()
    name_norm = re.sub(r"[^a-z0-9]+", "-", name).strip("-")
    name_joined = _compact_sep(name)
    category: str = rec["category"].lower()
    name_tokens: list[str] = rec.get("name_tokens") or []
    name_tok_set = set(name_tokens)
    kw_set = set(rec.get("keywords") or [])
    tok_set = set(rec.get("tokens") or [])
    cat_tok_set = set(t for t in re.split(r"[^a-z0-9]+", category) if t)

    score = 0.0
    reasons: list[str] = []
    matched_tokens = 0

    # Whole-query bonuses (avoid false substring hits inside unrelated words for short queries < 3 chars)
    if norm_query and (name_norm == norm_query or name_joined == query_joined):
        score += 100.0
        reasons.append("exact_name")
    elif raw_query_lower and (" " in raw_query_lower or not raw_query_lower.isascii()) and raw_query_lower in kw_set:
        # Direct multi-word or Unicode/Arabic keyword hit (e.g., "خلية عصبية" or "خريطة حرارية" or "كبد")
        score += 35.0
        reasons.append(f"keyword_phrase:{raw_query_lower}")
    elif raw_query_lower and len(raw_query_lower) >= 3 and raw_query_lower in name:
        score += 50.0
        reasons.append("name_substring")
    elif norm_query and len(norm_query) >= 3 and norm_query in name_norm:
        score += 45.0
        reasons.append("name_substring")
    elif raw_query_lower and len(raw_query_lower) == 2 and re.search(rf"(?:^|[^a-z0-9]){re.escape(raw_query_lower)}(?:[^a-z0-9]|$)", name):
        score += 45.0
        reasons.append("name_word")
    elif query_joined and len(query_joined) >= 4 and query_joined in name_joined:
        score += 38.0
        reasons.append("name_joined_sub")

    # Also match individual tokens inside multi-word keywords (supports Arabic phrases like "خلية عصبية")
    kw_word_set: set[str] = set()
    for kw in kw_set:
        if " " in kw:
            kw_word_set.update(kw.split())

    # Per-token scoring
    for qt in query_tokens:
        tok_hit = False
        if qt in name_tok_set:
            score += 26.0
            reasons.append(f"name:{qt}")
            tok_hit = True
        elif len(qt) >= 3 and any(nt.startswith(qt) for nt in name_tokens):
            score += 15.0
            reasons.append(f"name_prefix:{qt}")
            tok_hit = True
        elif len(qt) >= 3 and qt in name_joined:
            score += 13.0
            reasons.append(f"name_sub:{qt}")
            tok_hit = True
        elif qt in kw_set or qt in kw_word_set:
            score += 12.0
            reasons.append(f"keyword:{qt}")
            tok_hit = True
        elif qt in cat_tok_set:
            score += 9.0
            reasons.append(f"category:{qt}")
            tok_hit = True
        elif qt in tok_set:
            score += 7.0
            reasons.append(f"synonym:{qt}")
            tok_hit = True
        elif len(qt) >= 4 and any(t.startswith(qt) for t in kw_set):
            score += 6.0
            reasons.append(f"kw_prefix:{qt}")
            tok_hit = True
        elif len(qt) >= 5:
            # Gentle typo tolerance against name_tokens first, then keywords
            close = difflib.get_close_matches(qt, name_tokens, n=1, cutoff=0.80)
            if close:
                score += 8.0
                reasons.append(f"fuzzy_name:{qt}~{close[0]}")
                tok_hit = True
            else:
                close_kw = difflib.get_close_matches(qt, list(kw_set), n=1, cutoff=0.84)
                if close_kw:
                    score += 4.0
                    reasons.append(f"fuzzy_kw:{qt}~{close_kw[0]}")
                    tok_hit = True

        if tok_hit:
            matched_tokens += 1

    if matched_tokens == 0 and score == 0.0:
        return 0.0, []

    # Coverage bonus
    if query_tokens:
        coverage = matched_tokens / len(query_tokens)
        score += 20.0 * coverage
        if matched_tokens == len(query_tokens):
            score += 15.0

    # Slight specificity preference for concise names when scores tie closely
    extra_tokens = max(0, len(name_tokens) - len(query_tokens))
    score -= min(extra_tokens * 0.35, 3.5)

    # Tiny boost when clean icon lives in dedicated category rather than catch-all cc_0
    if category == "cc_0":
        score -= 0.15

    return round(max(score, 0.0), 2), reasons


def find_icons(
    query: str,
    manifest_path: str | pathlib.Path = "assets/icons/manifest.jsonl",
    category: str | None = None,
    limit: int = 5,
    records: list[dict[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], float]:
    """Search manifest and return (ranked_results, elapsed_ms)."""
    t0 = time.perf_counter()
    if records is None:
        records = load_manifest(pathlib.Path(manifest_path))

    norm_query, query_tokens = normalize_query(query)
    if not query_tokens and not norm_query:
        return [], round((time.perf_counter() - t0) * 1000, 2)

    query_joined = _compact_sep(query)
    raw_query_lower = query.strip().lower()
    cat_filter = category.strip().lower() if category else None

    scored: list[dict[str, Any]] = []
    for rec in records:
        if cat_filter:
            rec_cat = rec["category"].lower()
            if cat_filter != rec_cat and cat_filter not in rec_cat:
                continue
        score, reasons = score_record(rec, norm_query, query_tokens, query_joined, raw_query_lower)
        if score > 0:
            scored.append({
                "id": rec["id"],
                "name": rec["name"],
                "clean_name": rec.get("clean_name", f"{rec['name']}.svg"),
                "category": rec["category"],
                "rel_path": rec.get("clean_rel_path") or rec["rel_path"],
                "raw_rel_path": rec["rel_path"],
                "score": score,
                "matched": reasons,
                "size_bytes": rec.get("size_bytes", 0),
                "viewBox": rec.get("viewBox"),
            })

    scored.sort(key=lambda r: (-r["score"], len(r["name"]), r["id"]))
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    return scored[: max(1, limit)], elapsed_ms


def export_icons(
    items: list[dict[str, Any]],
    target_dir: str | pathlib.Path,
    workspace_root: str | pathlib.Path = ".",
    overwrite: bool = False,
) -> list[dict[str, str]]:
    """Copy selected icons safely into target_dir using sanitized filenames.

    Never modifies or moves assets/icons/raw/.
    """
    ws = pathlib.Path(workspace_root).resolve()
    dest_dir = pathlib.Path(target_dir).resolve()
    dest_dir.mkdir(parents=True, exist_ok=True)

    # Guard against accidentally exporting into raw assets
    raw_guard = (ws / "assets" / "icons" / "raw").resolve()
    if dest_dir == raw_guard or raw_guard in dest_dir.parents:
        raise ValueError(f"Refusing to export into raw asset directory: {dest_dir}")

    exported: list[dict[str, str]] = []
    seen_dest: set[str] = set()
    for item in items:
        src = pathlib.Path(item.get("rel_path") or item["raw_rel_path"])
        if not src.is_absolute():
            src = (ws / src).resolve()
        if not src.exists():
            raise FileNotFoundError(f"Source icon not found: {src}")

        out_name = item.get("clean_name") or src.name
        if out_name in seen_dest:
            out_name = f"{item['category']}__{out_name}"
        seen_dest.add(out_name)

        dest = dest_dir / out_name
        if dest.exists() and not overwrite:
            # Avoid silently clobbering unrelated existing files
            if dest.resolve() != src.resolve():
                stem = dest.stem
                suffix = dest.suffix
                alt = dest_dir / f"{item['category']}__{stem}{suffix}"
                if not alt.exists():
                    dest = alt
        shutil.copy2(src, dest)
        exported.append({
            "id": item["id"],
            "source": item.get("rel_path") or item["raw_rel_path"],
            "destination": str(dest),
        })
    return exported


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Search the local SVG icon manifest quickly.")
    parser.add_argument("query", nargs="?", default="", help="Search query (e.g. 'liver', 'mitochondria', 'qpcr')")
    parser.add_argument("--category", "-c", default=None, help="Filter by category name (exact or substring)")
    parser.add_argument("--limit", "-n", type=int, default=5, help="Max results to return (default: 5)")
    parser.add_argument("--manifest", default="assets/icons/manifest.jsonl", help="Path to manifest.jsonl")
    parser.add_argument(
        "--pack",
        default=None,
        help="Target delivery bundle folder (e.g. 'icon_pack'); uses <pack>/docs/manifest.jsonl and resolves paths inside <pack>/",
    )
    parser.add_argument("--json", action="store_true", help="Output structured JSON")
    parser.add_argument("--export-to", default=None, help="Copy selected/matched icons into target directory")
    parser.add_argument(
        "--export-id",
        action="append",
        default=[],
        help="Exact icon id to export (repeatable; skips search query if used alone)",
    )
    parser.add_argument("--workspace-root", default=".", help="Workspace root for relative paths")
    args = parser.parse_args(argv)

    base_root = pathlib.Path(args.workspace_root)
    manifest_path = pathlib.Path(args.manifest)
    if args.pack:
        pack_dir = pathlib.Path(args.pack)
        manifest_path = pack_dir / "docs" / "manifest.jsonl"
        base_root = pack_dir
    if not manifest_path.exists():
        print(
            f"Error: manifest not found at {manifest_path}. Run scripts/build_icon_index.py (or build_icon_pack.py) first.",
            file=sys.stderr,
        )
        return 1

    records = load_manifest(manifest_path)

    if args.export_id:
        by_id = {r["id"]: r for r in records}
        results: list[dict[str, Any]] = []
        missing: list[str] = []
        for eid in args.export_id:
            if eid in by_id:
                rec = by_id[eid]
                results.append({
                    "id": rec["id"],
                    "name": rec["name"],
                    "clean_name": rec.get("clean_name", f"{rec['name']}.svg"),
                    "category": rec["category"],
                    "rel_path": rec.get("clean_rel_path") or rec["rel_path"],
                    "raw_rel_path": rec["rel_path"],
                    "score": 100.0,
                    "matched": ["exact_id"],
                    "size_bytes": rec.get("size_bytes", 0),
                    "viewBox": rec.get("viewBox"),
                })
            else:
                missing.append(eid)
        if missing:
            print(f"Error: unknown icon id(s): {', '.join(missing)}", file=sys.stderr)
            return 1
        elapsed_ms = 0.0
    else:
        if not args.query.strip():
            parser.error("Provide a search query or --export-id.")
        results, elapsed_ms = find_icons(
            query=args.query,
            manifest_path=manifest_path,
            category=args.category,
            limit=args.limit,
            records=records,
        )

    exported: list[dict[str, str]] = []
    if args.export_to and results:
        exported = export_icons(results, args.export_to, workspace_root=base_root)

    if args.json:
        payload: dict[str, Any] = {
            "query": args.query,
            "category": args.category,
            "elapsed_ms": elapsed_ms,
            "count": len(results),
            "results": results,
        }
        if args.export_to:
            payload["exported"] = exported
        print(json.dumps(payload, indent=2))
        return 0

    header = f"Found {len(results)} match(es)"
    if args.query:
        header += f" for '{args.query}'"
    if args.category:
        header += f" in category '{args.category}'"
    header += f" ({elapsed_ms:.1f} ms):"
    print(header)

    if not results:
        print("  (no matching icons)")
        return 0

    for idx, item in enumerate(results, start=1):
        kb = item["size_bytes"] / 1024
        why = ", ".join(item["matched"][:4])
        print(f"  {idx}. [{item['score']:6.2f}] {item['rel_path']}  (id: {item['id']}, {kb:.1f} KB)")
        if why:
            print(f"      match: {why}")

    if exported:
        print(f"\nExported {len(exported)} icon(s) to {pathlib.Path(args.export_to).resolve()}:")
        for ex in exported:
            print(f"  - {ex['source']} -> {ex['destination']}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
