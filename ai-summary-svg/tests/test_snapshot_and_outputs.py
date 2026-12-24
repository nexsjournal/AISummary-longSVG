#!/usr/bin/env python3
"""Regression tests for agent-neutral snapshots and scroll-safe output."""

from __future__ import annotations

import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import base64
import json
from pathlib import Path
import re


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import render_year_v2 as renderer_v2  # noqa: E402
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
    parasol_page_transition,
    prepare_final_copy,
    render_theme,
    shift_svg_begin,
)
from renderer_core import apply_project_visibility  # noqa: E402
from snapshot import aggregate_records, normalize_snapshot  # noqa: E402
from build_wechat_growing import (  # noqa: E402
    build_growth_canvas,
    build_wechat_growing,
    build_wechat_growing_fragment,
)
from build_wechat_slideshow import build_wechat_slideshow  # noqa: E402
from sanitize_wechat_svg import (  # noqa: E402
    sanitize_wechat_fragment,
    sanitize_wechat_svg,
)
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

    def test_visibility_display_and_atlas_overrides(self) -> None:
        data = aggregate_records(sample_records(), "WorkBuddy", 2027)
        data["project_atlas"]["产品与应用"] = ["Atlas Notes", "Legacy Label", "…"]
        data["flagship_lines"][0]["name"] = "Legacy Label"
        policy = {
            "auto_mask_sensitive": False,
            "display_replacements": {"Legacy Label": "New Label"},
            "project_atlas_overrides": {
                "产品与应用": ["Atlas Notes", "New Label", "…"],
            },
        }
        cleaned = apply_project_visibility(data, policy)
        self.assertEqual(
            cleaned["project_atlas"]["产品与应用"],
            ["Atlas Notes", "New Label", "…"],
        )
        self.assertEqual(cleaned["flagship_lines"][0]["name"], "New Label")
        self.assertEqual(cleaned["_visibility"]["display_replacements"], 1)

        hidden = apply_project_visibility(
            data,
            {
                "auto_mask_sensitive": False,
                "hide": ["Atlas Notes"],
                "project_atlas_overrides": {
                    "产品与应用": ["Atlas Notes", "Legacy Label", "…"],
                },
            },
        )
        self.assertNotIn("Atlas Notes", hidden["project_atlas"]["产品与应用"])
        self.assertIn("Legacy Label", hidden["project_atlas"]["产品与应用"])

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
            self.assertIn("色深" if theme == "parasol-passing" else "颜色越深", token_page, theme)
            bare = dict(data)
            bare["daily"] = []
            empty_page = draw_activity_page(theme, bare, True)
            self.assertIn("暂无逐日记录", empty_page, theme)
            self.assertIn("无记录", empty_page, theme)

    def test_parasol_activity_layout_readability_and_bounds(self) -> None:
        data = aggregate_records(sample_records(), "WorkBuddy", 2027)
        data["_visibility"] = {
            "masked_count": 0,
            "hidden_count": 0,
            "has_restricted": False,
            "atlas_counts": {},
        }
        page = draw_activity_page("parasol-passing", data, True)
        for expected in (
            "H1 / 01—06",
            "H2 / 07—12",
            "JAN",
            "JUN",
            "JUL",
            "DEC",
            "HOW TO READ / 读图",
            "PEAK DAY / 最亮日",
            "有记录的日子",
            "最长连续活跃",
            "Token 消耗",
            "色深＝Token 多 · 浅底＝无记录",
        ):
            self.assertIn(expected, page)
        self.assertNotIn("365 DAYS / ONE YEAR", page)
        self.assertNotIn("没有记录的日子", page)
        sizes = [float(value) for value in re.findall(r'font-size="([0-9.]+)"', page)]
        self.assertTrue(sizes)
        self.assertGreaterEqual(min(sizes), 32)
        root = ET.fromstring(
            '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">'
            + page
            + "</svg>"
        )
        for node in root.iter():
            if node.tag.rsplit("}", 1)[-1] != "text":
                continue
            size = float(node.get("font-size", 0))
            text_value = "".join(node.itertext())
            width = sum(0.58 if ord(char) < 128 else 1.0 for char in text_value) * size
            x = float(node.get("x", 0))
            anchor = node.get("text-anchor", "start")
            left = x - width / 2 if anchor == "middle" else (x - width if anchor == "end" else x)
            self.assertGreaterEqual(left, 0, text_value)
            self.assertLessEqual(left + width, 1080, text_value)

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
    def test_text_only_asset_bundle_fallback(self) -> None:
        original_dir = renderer_v2.ASSET_DIR
        original_uri_cache = dict(renderer_v2._ASSET_URI_CACHE)
        original_bundle_cache = renderer_v2._ASSET_BUNDLE_CACHE
        try:
            with tempfile.TemporaryDirectory() as temp:
                assets = Path(temp)
                data_uri = "data:image/png;base64,AA=="
                (assets / "asset-bundle.json").write_text(
                    json.dumps(
                        {
                            "format": "data-uri-assets-v1",
                            "assets": {"example.png": data_uri},
                        }
                    ),
                    encoding="utf-8",
                )
                renderer_v2.ASSET_DIR = assets
                renderer_v2._ASSET_URI_CACHE.clear()
                renderer_v2._ASSET_BUNDLE_CACHE = None
                self.assertEqual(
                    renderer_v2.asset_data_uri("cutouts/example.png"),
                    data_uri,
                )
        finally:
            renderer_v2.ASSET_DIR = original_dir
            renderer_v2._ASSET_URI_CACHE.clear()
            renderer_v2._ASSET_URI_CACHE.update(original_uri_cache)
            renderer_v2._ASSET_BUNDLE_CACHE = original_bundle_cache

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
            self.assertTrue((final_root / "wechat-growing-preview.html").exists())
            gallery = build_gallery(data, selected=["xdr-noir"])
            self.assertIn("final/preview.html", gallery)
            self.assertIn("final/wechat-growing-preview.html", gallery)
            self.assertIn("自动增长", gallery)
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
                growing_path = root / theme / "wechat-growing.svg"
                canvas_path = root / theme / "wechat-grow-canvas.svg"
                article_path = root / theme / "wechat-growing-article.html"
                report_path = root / theme / "wechat-growing-report.json"
                for output in (growing_path, canvas_path, article_path, report_path):
                    self.assertTrue(output.exists(), f"{theme}: missing {output.name}")
                growing_result = validate_svg(growing_path, 640)
                self.assertTrue(growing_result["ok"], f"{theme}: {growing_result['errors']}")
                self.assertEqual(growing_result["screens"], 11, theme)
                self.assertEqual(growing_result["height"], 21120, theme)
                self.assertEqual(growing_result["image_count"], 0, theme)
                report = json.loads(report_path.read_text(encoding="utf-8"))
                self.assertEqual(report["canvas_width_start"], "100%")
                self.assertEqual(report["canvas_width_final"], "1100%")
                self.assertFalse(report["canvas_loops"])
                self.assertTrue(report["canvas_freeze"])
                canvas_root = ET.fromstring(canvas_path.read_text(encoding="utf-8"))
                width_anim = next(
                    node
                    for node in canvas_root.iter()
                    if node.tag.rsplit("}", 1)[-1] == "animate"
                )
                self.assertEqual(width_anim.get("attributeName"), "width")
                self.assertEqual(width_anim.get("fill"), "freeze")
                self.assertIsNone(width_anim.get("repeatCount"))
                sanitized, clean_report = sanitize_wechat_fragment(
                    article_path.read_text(encoding="utf-8")
                )
                self.assertEqual(clean_report["svg_count"], 2, theme)
                self.assertEqual(clean_report["kept_text"], report["text_count"], theme)
                self.assertEqual(
                    clean_report["kept_animate"] + clean_report["kept_animate_transform"],
                    report["total_animation_count"],
                    theme,
                )
                for forbidden in (
                    "<script",
                    "<style",
                    "<image",
                    "clipPath",
                    "mask",
                    "<filter",
                    "foreignObject",
                ):
                    self.assertNotIn(forbidden, sanitized, theme)
            self.assertEqual(build_long_svg("xdr-noir", data, True).count("<svg"), 1)

    def test_eight_theme_transition_signatures_and_new_assets(self) -> None:
        data = aggregate_records(sample_records(), "WorkBuddy", 2027)
        data["profile"] = {"name": "阿零", "role": "独立开发者", "bio": "用 AI 把想法做成作品。"}
        data["_visibility"] = {
            "masked_count": 0,
            "hidden_count": 0,
            "has_restricted": False,
            "atlas_counts": {},
        }
        signatures = {
            "xdr-noir": "xdr-noir::launch-screen-switch",
            "orvane-swiss": "orvane-swiss::grid-bookmark",
            "quad-montage": "quad-montage::collage-paste",
            "parasol-passing": "parasol-passing::page-",
            "kern-type": "kern-type::glyph-slice",
            "shutter-spread": "shutter-spread::venetian-blinds",
            "riso-print": "riso-print::dual-plate-press",
            "dial-index": "dial-index::dial-sweep",
        }
        new_assets = {
            "xdr-noir": ("xdr-cursor.png", "xdr-portal.png", "xdr-beam.png"),
            "orvane-swiss": ("orvane-grid-leaflet.png", "orvane-index-tab.png", "orvane-ink-roller.png"),
            "quad-montage": ("quad-window-stack.png", "quad-cursor.png", "quad-torn-memo.png"),
            "parasol-passing": (),
            "kern-type": ("kern-acid-slash.png", "kern-cobalt-stair.png", "kern-checker-shard.png"),
            "shutter-spread": ("shutter-stamp-ring.png", "shutter-brass-corner.png", "shutter-ribbon.png"),
            "riso-print": ("riso-ink-roller.png", "riso-registration.png", "riso-halftone-scrap.png"),
            "dial-index": ("dial-loupe.png", "dial-scale-arc.png", "dial-balance-wheel.png"),
        }
        asset_root = SCRIPTS.parent / "assets"
        for theme in THEMES:
            static_body = "".join(build_pages(theme, data, True))
            timeline = build_long_svg(theme, data, False)
            signature = signatures[theme]
            self.assertNotIn(signature, static_body, theme)
            self.assertGreaterEqual(timeline.count(f'data-theme-transition="{signature}'), 9, theme)
            self.assertIn("data-theme-motif=", timeline, theme)
            self.assertIn("data-theme-micro=", timeline, theme)
            root = ET.fromstring(timeline)
            transition_groups = [
                node
                for node in root.iter()
                if node.tag.rsplit("}", 1)[-1] == "g"
                and signature in node.get("data-theme-transition", "")
            ]
            self.assertGreaterEqual(len(transition_groups), 9, theme)
            for group in transition_groups[:2]:
                self.assertTrue(
                    any(
                        node.tag.rsplit("}", 1)[-1] in {"animate", "animateTransform"}
                        for node in group.iter()
                    ),
                    theme,
                )
            if theme == "shutter-spread":
                self.assertGreaterEqual(timeline.count('width="90" height="1920"'), 12)
            for filename in new_assets[theme]:
                path = asset_root / filename
                self.assertTrue(path.exists(), filename)
                self.assertGreater(path.stat().st_size, 0, filename)
                encoded = base64.b64encode(path.read_bytes()).decode()
                self.assertIn(encoded[:96], static_body, f"{theme}: {filename}")
        self.assertEqual(len(set(signatures.values())), 8)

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

    def test_parasol_readability_assets_and_transitions(self) -> None:
        data = aggregate_records(sample_records(), "WorkBuddy", 2027)
        data["profile"] = {"name": "阿零", "role": "独立开发者", "bio": "用 AI 把想法做成作品。"}
        data["_visibility"] = {"masked_count": 0, "hidden_count": 0, "has_restricted": False, "atlas_counts": {}}
        pages = build_pages("parasol-passing", data, True)
        body = "".join(pages)
        sizes = [float(value) for value in re.findall(r'font-size="([0-9.]+)"', body)]
        self.assertTrue(sizes)
        self.assertGreaterEqual(min(sizes), 32)
        assets = SCRIPTS.parent / "assets"
        for asset in (
            "parasol-walker.png",
            "parasol-shop.png",
            "parasol-plane.png",
            "parasol-signpost.png",
            "parasol-ticket.png",
            "parasol-pigeon.png",
        ):
            path = assets / asset
            self.assertTrue(path.exists(), asset)
            encoded = base64.b64encode(path.read_bytes()).decode()
            self.assertIn(encoded[:96], body, asset)
        walker = assets / "parasol-walker.png"
        self.assertEqual(walker.stat().st_size > 0, True)
        self.assertGreaterEqual(body.count("<image"), 12)
        timeline = build_long_svg("parasol-passing", data, False)
        self.assertIn('values="0 0;-1160 -18"', timeline)
        self.assertIn('values="0 0;12 -1080"', timeline)
        self.assertIn('data-parasol-transition="calendar-circle"', timeline)
        self.assertIn("stroke-dashoffset", timeline)
        self.assertIn('dur="1.65s"', timeline)
        self.assertIn("PASSING BY", body)
        for page in range(1, 11):
            transition = parasol_page_transition(page, page * 6.0, data)
            self.assertIn("<animate", transition, f"page {page} has no motion")

    def test_wechat_slideshow_loops_in_fixed_viewport(self) -> None:
        data = aggregate_records(sample_records(), "WorkBuddy", 2027)
        data["profile"] = {"name": "阿零", "role": "独立开发者", "bio": "用 AI 把想法做成作品。"}
        data["_visibility"] = {
            "masked_count": 0,
            "hidden_count": 0,
            "has_restricted": False,
            "atlas_counts": {},
        }
        for theme in ("parasol-passing", "xdr-noir"):
            timeline = build_long_svg(theme, data, False)
            svg, report = build_wechat_slideshow(timeline, theme, target_kb=1024)
            root = ET.fromstring(svg)
            self.assertEqual(root.attrib.get("viewBox"), "0 0 1080 1920")
            self.assertEqual(report["screens"], 11)
            self.assertEqual(report["cycle_seconds"], 66.0)
            self.assertEqual(report["rewritten_animations"] > 100, True)
            wrappers = [node for node in root if node.tag.rsplit("}", 1)[-1] == "g"]
            self.assertEqual(len(wrappers), 11)
            animations = [
                node
                for node in root.iter()
                if node.tag.rsplit("}", 1)[-1] in {"animate", "animateTransform"}
            ]
            self.assertTrue(animations)
            self.assertTrue(
                all(node.get("repeatCount") == "indefinite" for node in wrappers[0].iter() if node.tag.rsplit("}", 1)[-1] == "animate" and node.get("dur") == "66s"),
                theme,
            )
            for wrapper in wrappers[1:]:
                wrapper_animations = [
                    node
                    for node in wrapper.iter()
                    if node.tag.rsplit("}", 1)[-1] in {"animate", "animateTransform"}
                ]
                self.assertTrue(wrapper_animations)
                self.assertTrue(
                    all(
                        node.get("repeatCount") == "indefinite"
                        for node in wrapper_animations
                    ),
                    theme,
                )
            self.assertEqual(
                sum(1 for node in animations if node.get("dur") == "66s") >= 11,
                True,
            )
            self.assertTrue(
                all(
                    node.get("repeatCount") == "indefinite"
                    for node in wrappers[0].iter()
                    if node.tag.rsplit("}", 1)[-1] in {"animate", "animateTransform"}
                    and node.get("dur") == "66s"
                )
            )
            self.assertNotIn("<script", svg)
            self.assertNotIn("<style", svg)
            self.assertNotIn("clipPath", svg)

    def test_wechat_growing_long_reveals_every_screen_without_looping(self) -> None:
        data = aggregate_records(sample_records(), "WorkBuddy", 2027)
        data["profile"] = {
            "name": "阿零",
            "role": "独立开发者",
            "bio": "用 AI 把想法做成作品。",
        }
        data["_visibility"] = {
            "masked_count": 0,
            "hidden_count": 0,
            "has_restricted": False,
            "atlas_counts": {},
        }
        for theme in ("parasol-passing", "xdr-noir"):
            timeline = build_long_svg(theme, data, False)
            timeline = re.sub(
                r"<image\b[^>]*?/?>",
                '<rect width="1" height="1" fill="none"/>',
                timeline,
            )
            timeline_root = ET.fromstring(timeline)
            timeline_text = "".join(timeline_root.itertext())
            long_svg, canvas_svg, report = build_wechat_growing(
                timeline,
                target_kb=1024,
            )
            long_root = ET.fromstring(long_svg)
            canvas_root = ET.fromstring(canvas_svg)
            self.assertEqual(long_root.get("viewBox"), "0 0 1080 21120")
            self.assertEqual(canvas_root.get("viewBox"), "0 0 1080 1920")
            self.assertEqual(report["screens"], 11)
            self.assertEqual(report["grow_seconds"], 0.8)
            self.assertEqual(report["animation_lead_seconds"], 0.4)
            self.assertEqual(report["growth_complete_seconds"], 60.0)
            self.assertEqual(report["settle_seconds"], 66.0)
            self.assertEqual(report["canvas_width_start"], "100%")
            self.assertEqual(report["canvas_width_final"], "1100%")
            self.assertFalse(report["canvas_loops"])
            self.assertTrue(report["canvas_freeze"])
            self.assertEqual("".join(long_root.itertext()), timeline_text)

            pages = [
                node for node in long_root if node.tag.rsplit("}", 1)[-1] == "g"
            ]
            self.assertEqual(len(pages), 11)
            original_page_animations = sum(
                1
                for page in list(timeline_root)[2:]
                for node in page.iter()
                if node.tag.rsplit("}", 1)[-1]
                in {"animate", "animateTransform"}
                and re.fullmatch(r"[0-9.]+s", node.get("begin", ""))
            )
            self.assertEqual(
                report["shifted_page_animations"], original_page_animations
            )
            original_page_one = list(timeline_root)[2]
            first_original_begin = next(
                float(node.get("begin")[:-1])
                for node in original_page_one.iter()
                if re.fullmatch(r"[0-9.]+s", node.get("begin", ""))
            )
            first_shifted_begin = next(
                float(node.get("begin")[:-1])
                for node in pages[1].iter()
                if re.fullmatch(r"[0-9.]+s", node.get("begin", ""))
            )
            self.assertAlmostEqual(
                first_shifted_begin + 0.4, first_original_begin, places=2
            )

            canvas_anims = [
                node
                for node in canvas_root.iter()
                if node.tag.rsplit("}", 1)[-1] in {"animate", "animateTransform"}
            ]
            self.assertEqual(len(canvas_anims), 1)
            width_anim = canvas_anims[0]
            self.assertEqual(width_anim.get("attributeName"), "width")
            self.assertEqual(width_anim.get("dur"), "66s")
            self.assertEqual(width_anim.get("fill"), "freeze")
            self.assertIsNone(width_anim.get("repeatCount"))
            values = width_anim.get("values", "").split(";")
            key_times = [float(item) for item in width_anim.get("keyTimes", "").split(";")]
            self.assertEqual(values[0], "100%")
            self.assertEqual(values[-1], "1100%")
            self.assertEqual(len(values), len(key_times))
            self.assertEqual(len(width_anim.get("keySplines", "").split(";")), len(values) - 1)

            def value_at(target: float) -> str:
                index = min(
                    range(len(key_times)),
                    key=lambda candidate: abs(key_times[candidate] - target),
                )
                return values[index]

            self.assertEqual(value_at(5.2 / 66.0), "100%")
            self.assertEqual(value_at(6.0 / 66.0), "200%")
            self.assertEqual(value_at(11.2 / 66.0), "200%")
            self.assertEqual(value_at(12.0 / 66.0), "300%")
            self.assertEqual(value_at(60.0 / 66.0), "1100%")
            self.assertEqual(value_at(1.0), "1100%")

            fragment = build_wechat_growing_fragment(long_svg, canvas_svg)
            self.assertIn("height:0;overflow:visible", fragment)
            self.assertIn("overflow:hidden", fragment)
            self.assertEqual(fragment.count("<svg"), 2)
            sanitized, clean_report = sanitize_wechat_fragment(fragment)
            self.assertEqual(clean_report["svg_count"], 2)
            self.assertEqual(
                clean_report["kept_animate"] + clean_report["kept_animate_transform"],
                report["total_animation_count"],
            )
            self.assertEqual(clean_report["kept_text"], report["text_count"])
            self.assertEqual(clean_report["kept_path"], report["path_count"])
            self.assertIn('attributeName="width"', sanitized)
            self.assertIn('values="100%;100%;200%', sanitized)
            self.assertIn("height:0;overflow:visible", sanitized)
            for forbidden in ("<script", "<style", "<image", "clipPath", "mask", "<filter", "foreignObject"):
                self.assertNotIn(forbidden, sanitized)
                self.assertNotIn(forbidden, long_svg)

    def test_wechat_sanitizer_drops_unsafe_markup_but_keeps_supported_smil(self) -> None:
        source = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 1920">'
            '<script>alert(1)</script><style>.x{}</style>'
            '<g id="drop" class="x" data-test="1" onclick="bad()" clip-path="url(#c)">'
            '<image href="https://example.com/a.png"/>'
            '<rect width="1080" height="1920" fill="#F4E4C7"/>'
            '<animate attributeName="width" values="100%;200%" dur="6s" fill="freeze"/>'
            "</g></svg>"
        )
        sanitized, report = sanitize_wechat_svg(source)
        self.assertEqual(report["kept_animate"], 1)
        self.assertIn('attributeName="width"', sanitized)
        self.assertNotIn("<script", sanitized)
        self.assertNotIn("<style", sanitized)
        self.assertNotIn("<image", sanitized)
        self.assertNotIn("id=", sanitized)
        self.assertNotIn("class=", sanitized)
        self.assertNotIn("onclick", sanitized)
        self.assertNotIn("clip-path", sanitized)

        canvas, canvas_report = build_growth_canvas(11)
        self.assertEqual(canvas_report["canvas_width_final"], "1100%")
        self.assertIn('attributeName="width"', canvas)


if __name__ == "__main__":
    unittest.main()
