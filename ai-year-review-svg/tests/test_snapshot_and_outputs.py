#!/usr/bin/env python3
"""Regression tests for agent-neutral snapshots and scroll-safe output."""

from __future__ import annotations

import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from render_year_v2 import (  # noqa: E402
    build_gallery,
    prepare_final_copy,
    render_theme,
)
from snapshot import aggregate_records, normalize_snapshot  # noqa: E402
from validate_svg import validate_svg  # noqa: E402


def sample_records() -> list[dict]:
    categories = [
        ("产品与应用", "Atlas Notes"),
        ("AI · Skill · Agent", "Research Kit"),
        ("内容与品牌", "Field Journal"),
        ("游戏 · 3D · 实验", "Orbit Game"),
    ]
    records = []
    for month in range(1, 13):
        category, project = categories[(month - 1) % len(categories)]
        records.append(
            {
                "started_at": f"2027-{month:02d}-{min(28, month + 2):02d}T10:00:00+08:00",
                "project": project,
                "category": category,
                "duration_hours": 1.5 + month / 10,
                "turns": 8 + month,
                "summary": f"{project} 完成当月迭代与验证",
                "is_git_repo": month % 2 == 0,
            }
        )
    return records


class SnapshotTests(unittest.TestCase):
    def test_normalize_legacy_runtime_field(self) -> None:
        data = normalize_snapshot(
            {
                "title": "2026 Codex 年度项目总结",
                "range": {"first_session": "2026-01-10"},
                "totals": {"codex_turn_runtime_hours": 12.5},
            },
            agent_override="WorkBuddy",
        )
        self.assertEqual(data["agent"]["name"], "WorkBuddy")
        self.assertEqual(data["totals"]["agent_turn_runtime_hours"], 12.5)
        self.assertEqual(data["totals"]["codex_turn_runtime_hours"], 12.5)
        self.assertEqual(data["title"], "2026 WorkBuddy 年度项目总结")

    def test_aggregate_twelve_months(self) -> None:
        data = aggregate_records(
            {"records": sample_records()},
            "WorkBuddy",
            2027,
            invoked_in="DeepSeek",
        )
        self.assertEqual(data["year"], "2027")
        self.assertEqual(data["agent"]["invoked_in"], "DeepSeek")
        self.assertEqual(len(data["monthly"]), 12)
        self.assertLessEqual(len(data["categories"]), 7)
        self.assertEqual(data["totals"]["valid_top_level_sessions"], 12)
        self.assertEqual(data["title"], "2027 WorkBuddy 年度项目总结")


class OutputTests(unittest.TestCase):
    def test_workbuddy_scroll_safe_output(self) -> None:
        data = aggregate_records(sample_records(), "WorkBuddy", 2027)
        data["_visibility"] = {
            "masked_count": 0,
            "hidden_count": 0,
            "has_restricted": False,
            "atlas_counts": {},
        }
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            report = render_theme("xdr-noir", data, root)
            self.assertGreater(report["scroll_kb"], 0)

            scroll_path = root / "xdr-noir" / "long.svg"
            timeline_path = root / "xdr-noir" / "timeline-long.svg"
            static_path = root / "xdr-noir" / "static-long.svg"
            scroll = scroll_path.read_text(encoding="utf-8")
            timeline = timeline_path.read_text(encoding="utf-8")
            article = (root / "xdr-noir" / "article.html").read_text(encoding="utf-8")

            self.assertIn("WorkBuddy", scroll)
            self.assertNotIn("Codex 没有替我做决定", scroll)
            self.assertNotIn("CODEX  /", scroll)
            self.assertIn('repeatCount="indefinite"', scroll)
            self.assertNotIn('attributeName="width" values="0;', scroll)
            timeline_root = ET.fromstring(timeline)
            timeline_animates = [
                node for node in timeline_root.iter() if node.tag.rsplit("}", 1)[-1] == "animate"
            ]
            self.assertGreater(len(timeline_animates), 100)
            self.assertNotIn("height:0;overflow:visible", article)

            for path in (scroll_path, timeline_path, static_path):
                result = validate_svg(path, 640)
                self.assertTrue(result["ok"], result["errors"])

            final_root = prepare_final_copy(root, data, "xdr-noir")
            self.assertTrue((final_root / "preview.html").exists())
            self.assertTrue((final_root / "timeline-preview.html").exists())
            gallery = build_gallery(data, selected=["xdr-noir"])
            self.assertIn("final/preview.html", gallery)


if __name__ == "__main__":
    unittest.main()
