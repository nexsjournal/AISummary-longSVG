#!/usr/bin/env python3
"""Regression tests for agent-neutral snapshots and scroll-safe output."""

from __future__ import annotations

import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
import re


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from render_year_v2 import (  # noqa: E402
    THEMES,
    activity_calendar,
    build_gallery,
    build_long_svg,
    build_pages,
    draw_activity_page,
    draw_outlook_page,
    draw_profile_page,
    heat_calendar,
    page_count,
    prepare_final_copy,
    render_theme,
    shift_svg_begin,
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
                "tokens": 4200 + month * 650,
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

    def test_aggregate_daily_tokens(self) -> None:
        records = [
            {"date": "2027-03-01T09:00:00+08:00", "project": "Atlas Notes", "category": "产品与应用", "tokens": 1200},
            {"date": "2027-03-01T10:00:00+08:00", "project": "Atlas Notes", "category": "产品与应用", "tokens": 800},
            {"date": "2027-03-02T10:00:00+08:00", "project": "Beacon Studio", "category": "产品与应用", "tokens": 500},
            {"date": "2027-03-02T11:00:00+08:00", "project": "Beacon Studio", "category": "产品与应用"},
        ]
        data = aggregate_records(records, "WorkBuddy", 2027)
        daily = {item["date"]: item for item in data["daily"]}
        self.assertEqual(daily["2027-03-01"], {"date": "2027-03-01", "sessions": 2, "tokens": 2000})
        self.assertEqual(daily["2027-03-02"]["sessions"], 2)
        self.assertNotIn("tokens", daily["2027-03-02"])

    def test_normalize_daily_validation(self) -> None:
        data = normalize_snapshot(
            {
                "title": "2026 WorkBuddy 年度项目总结",
                "range": {"first_session": "2026-01-10"},
                "daily": [
                    {"date": "2026-02-01", "sessions": 2, "tokens": 1200},
                    {"date": "2026-02-01", "sessions": -1},
                    {"date": "bad-date", "sessions": 1},
                ],
            }
        )
        self.assertEqual(len(data["daily"]), 2)
        self.assertEqual(data["daily"][0]["tokens"], 1200)


class ActivityPageTests(unittest.TestCase):
    def test_activity_calendar_token_and_binary_modes(self) -> None:
        token_cal = activity_calendar(
            {
                "year": "2026",
                "daily": [
                    {"date": "2026-01-01", "sessions": 1, "tokens": 10},
                    {"date": "2026-01-02", "sessions": 3, "tokens": 30},
                ],
            }
        )
        self.assertTrue(token_cal["token_mode"])
        self.assertEqual(token_cal["active_days"], 2)
        self.assertEqual(token_cal["total_tokens"], 40)
        self.assertEqual(sorted(token_cal["levels"].values()), [1, 4])
        self.assertEqual(token_cal["longest_streak"], 2)

        binary_cal = activity_calendar(
            {
                "year": "2026",
                "daily": [
                    {"date": "2026-01-01", "sessions": 1},
                    {"date": "2026-01-02", "sessions": 2},
                ],
            }
        )
        self.assertFalse(binary_cal["token_mode"])
        self.assertEqual(sorted(binary_cal["levels"].values()), [2, 2])

    def test_activity_page_all_themes_and_missing_daily(self) -> None:
        data = aggregate_records(sample_records(), "WorkBuddy", 2027)
        data["_visibility"] = {"masked_count": 0, "hidden_count": 0, "has_restricted": False, "atlas_counts": {}}
        for theme in THEMES:
            token_page = draw_activity_page(theme, data, True)
            self.assertIn("HOW TO READ", token_page, theme)
            self.assertIn("JAN", token_page, theme)
            self.assertIn("颜色越深", token_page, theme)
            bare = dict(data)
            bare["daily"] = []
            empty_page = draw_activity_page(theme, bare, True)
            self.assertIn("暂无逐日记录", empty_page, theme)
            self.assertIn("无记录", empty_page, theme)

    def test_heat_grid_fits_card_in_leap_year(self) -> None:
        cal = activity_calendar({"year": "2028", "daily": [{"date": "2028-02-29", "sessions": 1}]})
        self.assertLessEqual(len(cal["weeks"]), 54)
        self.assertEqual(len(cal["month_marks"]), 12)
        body = heat_calendar(
            cal,
            142,
            728,
            982,
            empty="#EEE6D8",
            colors=["#111111"] * 4,
            static=True,
            begin=0,
            label_color="#555555",
            radius=0,
        )
        xs = [float(value) for value in re.findall(r"M([0-9.]+) [0-9.]+", body)]
        ys = [float(value) for value in re.findall(r"M[0-9.]+ ([0-9.]+)", body)]
        self.assertTrue(xs)
        self.assertGreaterEqual(min(xs), 64)
        self.assertLessEqual(max(xs) + 12.8, 1016)
        self.assertGreaterEqual(min(ys), 632)
        self.assertLessEqual(max(ys) + 12.8, 1216)

    def test_profile_and_outlook_all_themes(self) -> None:
        data = aggregate_records(sample_records(), "WorkBuddy", 2027)
        data["profile"] = {
            "name": "阿零",
            "role": "独立开发者",
            "bio": "用 AI 把想法做成作品。",
            "focus": ["AI 工作流", "产品设计"],
        }
        data["_visibility"] = {"masked_count": 0, "hidden_count": 0, "has_restricted": False, "atlas_counts": {}}
        self.assertEqual(page_count(data), 11)
        data.pop("profile")
        self.assertEqual(page_count(data), 10)
        data["profile"] = {"name": "阿零"}
        for theme in THEMES:
            profile_page = draw_profile_page(theme, data, True, 0)
            self.assertIn("阿零", profile_page, theme)
            outlook_page = draw_outlook_page(theme, data, True, 0)
            self.assertIn("2028 见。", outlook_page, theme)
        data["profile"] = {"name": "…", "enabled": False}
        self.assertEqual(page_count(data), 10)
        self.assertEqual(shift_svg_begin('begin="0.20s"', 6), 'begin="6.2s"')

    def test_normalize_profile_and_outlook(self) -> None:
        data = normalize_snapshot(
            {
                "title": "2026 WorkBuddy 年度项目总结",
                "range": {"first_session": "2026-01-10"},
                "profile": {"nickname": "阿零", "title": "独立开发者", "focus": "AI 工作流 / 产品设计"},
                "outlook": {"lead": "方向由人给出。", "points": ["更深的协作", {"title": "更小的工具", "text": "放进工作流"}]},
            }
        )
        self.assertEqual(data["profile"]["name"], "阿零")
        self.assertEqual(data["profile"]["role"], "独立开发者")
        self.assertEqual(data["profile"]["focus"], ["AI 工作流", "产品设计"])
        self.assertEqual(data["outlook"]["lead"], "方向由人给出。")
        self.assertEqual(data["outlook"]["points"][1], {"title": "更小的工具", "text": "放进工作流"})
        disabled = normalize_snapshot(
            {
                "title": "2026 WorkBuddy 年度项目总结",
                "range": {"first_session": "2026-01-10"},
                "profile": {"enabled": False, "name": "阿零"},
            }
        )
        self.assertIsNone(disabled["profile"])


class OutputTests(unittest.TestCase):
    def test_workbuddy_scroll_safe_output(self) -> None:
        data = aggregate_records(sample_records(), "WorkBuddy", 2027)
        data["profile"] = {"name": "Lin", "role": "独立开发者", "bio": "用 AI 把想法做成作品。"}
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
            self.assertIn("Lin", scroll)
            self.assertIn("2028 见。", scroll)
            self.assertNotIn("Codex 没有替我做决定", scroll)
            self.assertNotIn("CODEX  /", scroll)
            self.assertIn('repeatCount="indefinite"', scroll)
            self.assertNotIn('attributeName="width" values="0;', scroll)
            scroll_root = ET.fromstring(scroll)
            self.assertEqual(scroll_root.attrib.get("viewBox"), "0 0 1080 21120")
            groups = [node for node in scroll_root if node.tag.endswith("}g")]
            self.assertEqual(len(groups), 11)
            self.assertNotIn("Lin", "".join(groups[0].itertext()))
            self.assertIn("Lin", "".join(groups[1].itertext()))
            self.assertIn("2028 见。", "".join(groups[-1].itertext()))
            timeline_root = ET.fromstring(timeline)
            self.assertEqual(timeline_root.attrib.get("viewBox"), "0 0 1080 21120")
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
            self.assertIn("11 屏", gallery)

    def test_all_themes_timeline_with_profile_under_budget(self) -> None:
        data = aggregate_records(sample_records(), "WorkBuddy", 2027)
        data["profile"] = {"name": "阿零", "role": "独立开发者", "bio": "用 AI 把想法做成作品。"}
        data["_visibility"] = {"masked_count": 0, "hidden_count": 0, "has_restricted": False, "atlas_counts": {}}
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for theme in THEMES:
                render_theme(theme, data, root)
                path = root / theme / "timeline-long.svg"
                result = validate_svg(path, 640)
                self.assertTrue(result["ok"], f"{theme}: {result['errors']}")
                self.assertEqual(result["height"], 21120, theme)
            self.assertEqual(build_long_svg("xdr-noir", data, True).count("<svg"), 1)

    def test_cover_then_profile_and_sticker_coverage(self) -> None:
        data = aggregate_records(sample_records(), "WorkBuddy", 2027)
        data["profile"] = {"name": "阿零", "role": "独立开发者", "bio": "用 AI 把想法做成作品。"}
        data["_visibility"] = {"masked_count": 0, "hidden_count": 0, "has_restricted": False, "atlas_counts": {}}
        for theme in THEMES:
            pages = build_pages(theme, data, True)
            self.assertEqual(len(pages), 11, theme)
            self.assertNotIn("阿零", pages[0], theme)
            self.assertIn("阿零", pages[1], theme)
            self.assertIn("2028 见。", pages[-1], theme)
            self.assertGreaterEqual(sum(page.count("<image") for page in pages), 12, theme)


if __name__ == "__main__":
    unittest.main()
