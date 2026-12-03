from __future__ import annotations

import unittest

from scripts.render_release_notes import render


class TimestampReleaseNotesTests(unittest.TestCase):
    def setUp(self) -> None:
        self.manifest = {
            "generated_at": "2026-12-03T08:00:00Z",
            "schema_version": 6,
            "build_format_version": 13,
            "identity": {"namespace": "amdb"},
            "audit": {
                "ok": True,
                "runtime": {
                    "integrity_check": "ok",
                    "foreign_key_errors": 0,
                    "counts": {
                        "titles": 111,
                        "episodes": 1000,
                        "segments": 2000,
                        "source_segments": 100,
                        "consensus_segments": 1500,
                        "consensus_members": 2200,
                    },
                },
                "evidence": {
                    "integrity_check": "ok",
                    "counts": {"records": 3000, "source_snapshots": 8},
                },
            },
            "imports": {
                "aniskip": {"mapped": 1000, "source_only_segments": 7},
                "anibridge_mapping_entries": 100,
            },
            "artifacts": {
                "timestamps.db": {"size_bytes": 1000},
                "timestamps.db.zst": {"size_bytes": 500},
                "timestamps-evidence.db": {"size_bytes": 2000},
                "timestamps-evidence.db.zst": {"size_bytes": 900},
            },
        }
        self.performance = {
            "database_bytes": 1000,
            "environment": "Linux / Python",
            "sampled_episodes": 100,
            "rounds": 2,
            "normalized_lookup": {
                "median_ms": 0.3,
                "p95_ms": 0.5,
                "p99_ms": 0.7,
                "lookups_per_second": 2000,
            },
            "consensus_lookup": {
                "median_ms": 0.2,
                "p95_ms": 0.4,
                "p99_ms": 0.6,
                "lookups_per_second": 3000,
            },
        }

    def test_release_notes_include_expanded_statistics_and_downloads(self) -> None:
        notes = render(self.manifest, self.performance, None, "v2026.12.03.1")
        self.assertIn("## Database overview", notes)
        self.assertIn("## Download and formats", notes)
        self.assertIn("## Local query performance", notes)
        self.assertIn("| Normalized episodes | **1,000** | — |", notes)
        self.assertIn("| Source intervals | **0.300 ms** |", notes)
        self.assertIn("Source snapshots", notes)
        self.assertIn("| `aniskip` | 1,000 | 7 |", notes)
        self.assertIn("not network/API latency", notes)
        self.assertEqual(notes.count("<details>"), 2)
        self.assertEqual(notes.count("</details>"), 2)
        self.assertNotIn("<details open", notes)
        self.assertNotIn("build time", notes.casefold())

    def test_delta_and_benchmark_validation(self) -> None:
        old = {
            "audit": {
                "runtime": {"counts": {"episodes": 900}},
                "evidence": {"counts": {"records": 2800}},
            }
        }
        notes = render(self.manifest, self.performance, old, "v2026.12.03.1")
        self.assertIn("| Normalized episodes | **1,000** | +100 |", notes)
        bad = {**self.performance, "database_bytes": 500}
        with self.assertRaises(ValueError):
            render(self.manifest, bad, None, "v2026.12.03.1")
        unaudited = {**self.manifest, "audit": {**self.manifest["audit"], "ok": False}}
        with self.assertRaises(ValueError):
            render(unaudited, self.performance, None, "v2026.12.03.1")


if __name__ == "__main__":
    unittest.main()
