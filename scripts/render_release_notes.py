"""Produce a concise but complete timestamp GitHub Release report.

The main coverage/download/performance tables are expanded. Source and audit
breakdowns are collapsed. Statistics come only from the verified release
manifest and its runtime benchmark (no invented API latency or build times).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def n(value: int) -> str:
    return f"{int(value):,}"


def delta(current: int, previous: int | None) -> str:
    return "—" if previous is None else f"{current - previous:+,}"


def mib(value: int) -> str:
    return f"{value / 1048576:.1f} MiB"


def render(m: dict, performance: dict, previous: dict | None, tag: str) -> str:
    audit = m["audit"]
    if not audit["ok"]:
        raise ValueError("Refusing to publish an unaudited timestamp database")
    runtime = audit["runtime"]["counts"]
    evidence = audit["evidence"]["counts"]
    old_runtime = (previous or {}).get("audit", {}).get("runtime", {}).get("counts", {})
    old_evidence = (
        (previous or {}).get("audit", {}).get("evidence", {}).get("counts", {})
    )
    if int(performance["database_bytes"]) != int(
        m["artifacts"]["timestamps.db"]["size_bytes"]
    ):
        raise ValueError("Benchmark was not taken against this release's database")
    rows = [
        ("Titles with AMDB identities", "titles", runtime, old_runtime),
        ("Normalized episodes", "episodes", runtime, old_runtime),
        ("Normalized source intervals", "segments", runtime, old_runtime),
        ("Source-native unresolved intervals", "source_segments", runtime, old_runtime),
        ("Consensus intervals", "consensus_segments", runtime, old_runtime),
        ("Consensus memberships", "consensus_members", runtime, old_runtime),
        ("Evidence records", "records", evidence, old_evidence),
        ("Source snapshots", "source_snapshots", evidence, old_evidence),
    ]
    lines = [
        f"# Anime Timestamp DB {tag}",
        "",
        "**Versioned anime episode skip-time data** for local applications. "
        "Only verified AMDB/episode matches appear in normalized counts; "
        "valid unresolved intervals remain queryable under their source IDs.",
        "",
        f"Release snapshot: **{m['generated_at'].split('T')[0]}**. "
        f"Source comparison: `{(previous or {}).get('generated_at', 'first release').split('T')[0]}`.",
        "",
        "## Database overview",
        "",
        "| Metric | This release | Change |",
        "| --- | ---: | ---: |",
    ]
    for label, key, src, old in rows:
        cur = int(src[key])
        lines.append(f"| {label} | **{n(cur)}** | {delta(cur, old.get(key))} |")
    lines.extend(
        [
            "",
            "These counts are different measures and **must not be added** as distinct titles or scenes. "
            "The number of AMDB groups is not an independently verified count of unique anime.",
            "",
            "## Download and formats",
            "",
            "| Release file | Size | Purpose |",
            "| --- | ---: | --- |",
        ]
    )
    labels = {
        "timestamps.db": "Indexed, queryable runtime SQLite",
        "timestamps.db.zst": "Compressed runtime database",
        "timestamps-evidence.db": "Auditable per-source evidence SQLite",
        "timestamps-evidence.db.zst": "Compressed evidence database",
    }
    for key, desc in labels.items():
        artifact = m["artifacts"].get(key)
        if artifact:
            url = f"https://github.com/anime-db-project/anime-timestamp-db/releases/download/{tag}/{key}"
            lines.append(
                f"| [{key}]({url}) | {mib(int(artifact['size_bytes']))} | {desc} |"
            )
    lines.extend(
        [
            "",
            "Releases also contain `manifest.json`, `audit.json`, `performance.json`, "
            "`SHA256SUMS` and upstream source notices. "
            "Use these stable GitHub Release assets rather than temporary workflow files; "
            "GitHub provides its ordinary source-code ZIP/TAR.GZ downloads automatically.",
            "",
            "## Local query performance",
            "",
            "| Operation | Median | p95 | p99 | Sequential queries/s |",
            "| --- | ---: | ---: | ---: | ---: |",
        ]
    )
    for key, title in (
        ("normalized_lookup", "Source intervals"),
        ("consensus_lookup", "Consensus intervals"),
    ):
        p = performance[key]
        lines.append(
            f"| {title} | **{p['median_ms']:.3f} ms** | "
            f"{p['p95_ms']:.3f} ms | {p['p99_ms']:.3f} ms | "
            f"{n(round(p['lookups_per_second']))} |"
        )
    lines.extend(
        [
            "",
            f"Warm-cache, sequential read-only SQLite on **{performance.get('environment', 'Linux/Python')}**, "
            f"{n(performance['sampled_episodes'])} episode samples × {n(performance['rounds'])} rounds. "
            "**These values are not network/API latency.** They depend on hardware, OS, SQLite, cache state and load.",
            "",
            "<details>",
            "<summary>Sources and per-source import coverage</summary>",
            "",
            "Observed provider snapshots (not a promise of complete coverage):",
            "",
            "| Source | Mapped intervals | Source-only intervals |",
            "| --- | ---: | ---: |",
        ]
    )
    for name, value in sorted(m.get("imports", {}).items()):
        if not isinstance(value, dict):
            continue
        mapped = value.get("mapped", value.get("runtime_segments", 0))
        own = value.get(
            "source_only_segments", value.get("anime_source_only_segments", 0)
        )
        if not isinstance(mapped, int) or not isinstance(own, int):
            continue
        lines.append(f"| `{name}` | {n(mapped)} | {n(own)} |")
    lines.extend(
        [
            "",
            "Provider records can be excluded from normalization when IDs/episode numbering do not match unambiguously. "
            "Shared mirrors are not treated as independent consensus votes.",
            "",
            "</details>",
            "",
            "<details>",
            "<summary>Validation, provenance and compatibility</summary>",
            "",
            "| Check | Result |",
            "| --- | --- |",
            f"| Runtime audit | `{audit['runtime']['integrity_check']}` |",
            f"| Evidence audit | `{audit['evidence']['integrity_check']}` |",
            f"| Foreign-key errors | {n(audit['runtime'].get('foreign_key_errors', 0))} |",
            f"| Runtime schema | `{m['schema_version']}` |",
            f"| Build format | `{m['build_format_version']}` |",
            f"| Identity namespace | `{m.get('identity', {}).get('namespace', 'amdb')}` |",
            "",
            "A matching Mapping DB snapshot can resolve MAL/AniList and other provider IDs. "
            "The project is independent of anime-db-bot; Timestamp DB is **not a required bot dependency**. "
            "Review the data redistribution notices before republishing records.",
            "",
            "</details>",
            "",
            "[Documentation](https://github.com/anime-db-project/anime-timestamp-db) · "
            "[Data licensing](https://github.com/anime-db-project/anime-timestamp-db/blob/main/DATA_LICENSE.md)",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    p = argparse.ArgumentParser(
        description="Publish meaningful timestamp release notes"
    )
    p.add_argument("--manifest", type=Path, required=True)
    p.add_argument("--performance", type=Path, required=True)
    p.add_argument("--previous", type=Path)
    p.add_argument("--tag", required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    m = json.loads(a.manifest.read_text("utf-8"))
    perf = json.loads(a.performance.read_text("utf-8"))
    prev = (
        json.loads(a.previous.read_text("utf-8"))
        if a.previous and a.previous.is_file()
        else None
    )
    content = render(m, perf, prev, a.tag)
    a.output.write_text(content, encoding="utf-8")
    print(f"Generated {a.output} ({len(content)} chars)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
