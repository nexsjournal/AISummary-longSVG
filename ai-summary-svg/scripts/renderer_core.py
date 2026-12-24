#!/usr/bin/env python3
"""Render a yearly AI review as an original, WeChat-safe SMIL SVG.

The renderer deliberately keeps content structure separate from visual style:
the same verified year snapshot can be rendered through eight portable themes.
"""

from __future__ import annotations

import argparse
import base64
import copy
import html
import json
import math
import re
from pathlib import Path
from xml.sax.saxutils import escape


WIDTH = 1080
SCREEN = 1920
SCREEN_SECONDS = 6

SANS = "'Helvetica Neue', 'SF Pro Display', 'PingFang SC', 'Noto Sans SC', sans-serif"
ROUND = "'Avenir Next', 'PingFang SC', 'Noto Sans SC', sans-serif"
SERIF = "'Iowan Old Style', 'Baskerville', 'Songti SC', 'Noto Serif SC', serif"
MONO = "'SFMono-Regular', 'Menlo', 'Consolas', monospace"

EASE = 'calcMode="spline" keyTimes="0;1" keySplines="0.16 1 0.3 1"'


THEMES = {
    "noir-blue": {
        "name": "深空指挥舱",
        "en": "NOIR COMMAND",
        "fit": "产品、系统与技术主线强",
        "summary": "黑蓝冷光、巨大字号、克制留白与轨道式微动效。适合最稳妥的科技官网气质。",
        "selection": "想把 AI 写成一个持续进化的系统",
        "display": SANS,
        "serif": SERIF,
        "mono": MONO,
    },
    "swiss-proof": {
        "name": "瑞士校样",
        "en": "SWISS PROOF",
        "fit": "数字扎实、希望专业但不俗套",
        "summary": "暖纸黑字、朱红校样、严格网格、构造线与大号索引。理性、锋利，最适合年度总结。",
        "selection": "想让年度总结像一份被认真编辑过的作品",
        "display": SANS,
        "serif": SERIF,
        "mono": MONO,
    },
    "technical-blueprint": {
        "name": "技术拆解图",
        "en": "TECHNICAL CUTAWAY",
        "fit": "项目链路、Agent 协作、开发记录多",
        "summary": "工程网格、测量线、引线与分层卡片，把过程拆成看得懂的结构图。",
        "selection": "想解释“到底怎么做出来的”",
        "display": SANS,
        "serif": SERIF,
        "mono": MONO,
    },
    "crt-terminal": {
        "name": "显像管终端",
        "en": "CRT TERMINAL",
        "fit": "极客、独立开发、工具与实验气质",
        "summary": "深青黑、琥珀与薄荷荧光、等宽字、网格和线框窗口，有温度的数字考古感。",
        "selection": "想保留日志、命令和本地创作现场",
        "display": MONO,
        "serif": SERIF,
        "mono": MONO,
    },
    "riso-atlas": {
        "name": "印刷漫游",
        "en": "RISOGRAPH ATLAS",
        "fit": "项目跨度大、故事和反思多",
        "summary": "暖纸、青绿、珊瑚与赭黄，衬线标题、图鉴式圆形系统和网点质感，人文且不怀旧。",
        "selection": "想把技术工作写成一段有温度的旅程",
        "display": SERIF,
        "serif": SERIF,
        "mono": MONO,
    },
    "tactile-soft": {
        "name": "触感工作台",
        "en": "TACTILE STUDIO",
        "fit": "面向消费者、作品丰富、希望亲切轻盈",
        "summary": "雾白底、圆角软体、橙蓝点缀与实体阴影，把抽象工作变成可以拿起的物件。",
        "selection": "想让 AI 成果显得自然、亲近、好玩",
        "display": ROUND,
        "serif": SERIF,
        "mono": MONO,
    },
    "kinetic-pop": {
        "name": "工业波普",
        "en": "KINETIC POP",
        "fit": "精力充沛、游戏/内容/实验项目多",
        "summary": "明黄、朱红、钴蓝与黑白硬边，超大字、四宫格和卡片连闪，节奏最快。",
        "selection": "想把这一年写成一场持续交付",
        "display": SANS,
        "serif": SERIF,
        "mono": MONO,
    },
    "dossier-desk": {
        "name": "档案桌面",
        "en": "DOSSIER DESK",
        "fit": "复盘、失败、转折和真实故事多",
        "summary": "深木桌面、牛皮纸、便签、图钉、红线与印章，让数据和经历像证据一样被整理。",
        "selection": "想讲清楚“我如何改变工作方式”",
        "display": SERIF,
        "serif": SERIF,
        "mono": MONO,
    },
}

RECOMMENDED_THEME = "swiss-proof"


PALETTES = {
    "noir-dark": {
        "bg": "#06070A",
        "ink": "#F5F4EF",
        "ink2": "#CDD1D8",
        "muted": "#8A909B",
        "line": "#272C36",
        "panel": "#0F131A",
        "panel2": "#151A23",
        "accent": "#4B8FFF",
        "accent2": "#A871FF",
        "accent3": "#32D4C8",
        "on_accent": "#FFFFFF",
    },
    "noir-light": {
        "bg": "#F2F0EA",
        "ink": "#08090B",
        "ink2": "#32363D",
        "muted": "#747982",
        "line": "#D5D0C6",
        "panel": "#E8E5DD",
        "panel2": "#FBF9F3",
        "accent": "#155CFF",
        "accent2": "#7244F2",
        "accent3": "#078B84",
        "on_accent": "#FFFFFF",
    },
    "swiss": {
        "bg": "#F2EFE6",
        "ink": "#11110F",
        "ink2": "#35342F",
        "muted": "#716D63",
        "line": "#CAC3B6",
        "panel": "#E5DFD2",
        "panel2": "#FBF8F0",
        "accent": "#E3482F",
        "accent2": "#1E59E8",
        "accent3": "#11110F",
        "on_accent": "#FFFDF7",
    },
    "blueprint-dark": {
        "bg": "#082740",
        "ink": "#EDF8FC",
        "ink2": "#BDD7E5",
        "muted": "#6EA1BB",
        "line": "#1C5778",
        "panel": "#0E3450",
        "panel2": "#123D5C",
        "accent": "#68D8FF",
        "accent2": "#FFA25F",
        "accent3": "#D4F2FF",
        "on_accent": "#062036",
    },
    "blueprint-light": {
        "bg": "#EEF4F7",
        "ink": "#102B3A",
        "ink2": "#405765",
        "muted": "#758995",
        "line": "#C8D8E0",
        "panel": "#E1EBEF",
        "panel2": "#FBFDFE",
        "accent": "#176FA5",
        "accent2": "#E26331",
        "accent3": "#0D8F96",
        "on_accent": "#FFFFFF",
    },
    "crt": {
        "bg": "#061513",
        "ink": "#DDF8EC",
        "ink2": "#9ED8C5",
        "muted": "#5D9283",
        "line": "#183D36",
        "panel": "#0A211D",
        "panel2": "#0E2C26",
        "accent": "#FFB14A",
        "accent2": "#44F0BF",
        "accent3": "#6CB6FF",
        "on_accent": "#071513",
    },
    "riso": {
        "bg": "#F2E7D2",
        "ink": "#153B3A",
        "ink2": "#355F5B",
        "muted": "#7B7465",
        "line": "#CDBCA1",
        "panel": "#E4D5B8",
        "panel2": "#FAF2E3",
        "accent": "#D85138",
        "accent2": "#1F7E7A",
        "accent3": "#E3A13B",
        "on_accent": "#FFF8EB",
    },
    "tactile": {
        "bg": "#F5F4F0",
        "ink": "#1E2427",
        "ink2": "#4C595F",
        "muted": "#8B9295",
        "line": "#D8DDDB",
        "panel": "#FFFFFF",
        "panel2": "#E7EFEE",
        "accent": "#FF7840",
        "accent2": "#3B88FF",
        "accent3": "#7BC7A6",
        "on_accent": "#FFFFFF",
    },
    "pop-yellow": {
        "bg": "#FFD333",
        "ink": "#111111",
        "ink2": "#28261D",
        "muted": "#6C5918",
        "line": "#111111",
        "panel": "#FFF0A5",
        "panel2": "#FAF5E5",
        "accent": "#F24D2D",
        "accent2": "#2457F5",
        "accent3": "#111111",
        "on_accent": "#FFFFFF",
    },
    "pop-cream": {
        "bg": "#F4E9CA",
        "ink": "#111111",
        "ink2": "#342F23",
        "muted": "#75694D",
        "line": "#111111",
        "panel": "#FFD333",
        "panel2": "#FFF9E8",
        "accent": "#F24D2D",
        "accent2": "#2457F5",
        "accent3": "#111111",
        "on_accent": "#FFFFFF",
    },
    "pop-dark": {
        "bg": "#101113",
        "ink": "#FFF7DD",
        "ink2": "#D8CDAF",
        "muted": "#8F866E",
        "line": "#343233",
        "panel": "#1C1D21",
        "panel2": "#24262B",
        "accent": "#FFD333",
        "accent2": "#FF5B3D",
        "accent3": "#5F8CFF",
        "on_accent": "#111111",
    },
    "dossier-board": {
        "bg": "#211B16",
        "ink": "#F0E5CF",
        "ink2": "#C7B8A0",
        "muted": "#8C7B65",
        "line": "#443A2F",
        "panel": "#2F261D",
        "panel2": "#3B3025",
        "accent": "#D95640",
        "accent2": "#B9C97A",
        "accent3": "#D8B15B",
        "on_accent": "#FFF4DD",
    },
    "dossier-paper": {
        "bg": "#D7C5A6",
        "ink": "#28231D",
        "ink2": "#50463A",
        "muted": "#74624D",
        "line": "#A48E70",
        "panel": "#E8D8BA",
        "panel2": "#F8EDD8",
        "accent": "#A9362F",
        "accent2": "#3E695F",
        "accent3": "#B9852F",
        "on_accent": "#FFF4DD",
    },
}


def theme_palette(theme: str, screen: int) -> dict:
    if theme == "noir-blue":
        return PALETTES["noir-dark" if screen % 2 == 0 else "noir-light"]
    if theme == "swiss-proof":
        return PALETTES["swiss"]
    if theme == "technical-blueprint":
        return PALETTES["blueprint-dark" if screen == 0 else "blueprint-light"]
    if theme == "crt-terminal":
        return PALETTES["crt"]
    if theme == "riso-atlas":
        return PALETTES["riso"]
    if theme == "tactile-soft":
        return PALETTES["tactile"]
    if theme == "kinetic-pop":
        if screen in (2, 4, 6):
            return PALETTES["pop-dark"]
        if screen in (1, 3, 5):
            return PALETTES["pop-cream"]
        return PALETTES["pop-yellow"]
    if theme == "dossier-desk":
        return PALETTES["dossier-board" if screen == 0 else "dossier-paper"]
    raise KeyError(theme)


def fmt(value):
    if isinstance(value, float):
        return f"{value:.3f}".rstrip("0").rstrip(".")
    return str(value)


def text(
    x,
    y,
    value,
    size,
    color,
    weight=400,
    anchor="start",
    font=SANS,
    spacing=0,
    opacity=1,
    italic=False,
):
    attrs = [
        f'x="{fmt(x)}"',
        f'y="{fmt(y)}"',
        f'font-size="{fmt(size)}"',
        f'fill="{color}"',
        f'font-family="{font}"',
        f'font-weight="{fmt(weight)}"',
        f'text-anchor="{anchor}"',
    ]
    if spacing:
        attrs.append(f'letter-spacing="{fmt(spacing)}"')
    if opacity != 1:
        attrs.append(f'opacity="{fmt(opacity)}"')
    if italic:
        attrs.append('font-style="italic"')
    return f"<text {' '.join(attrs)}>{escape(str(value))}</text>"


def multi_text(x, y, lines, size, color, weight=400, line_height=1.42, font=SANS, anchor="start"):
    return "".join(
        text(x, y + index * size * line_height, line, size, color, weight, anchor, font)
        for index, line in enumerate(lines)
    )


def fade(body, begin, duration=0.75, static=False, final=1):
    if static:
        return body
    return (
        f'<g opacity="0">{body}'
        f'<animate attributeName="opacity" values="0;{fmt(final)}" begin="{fmt(begin)}s" '
        f'dur="{fmt(duration)}s" fill="freeze" {EASE}/></g>'
    )


def rise(body, begin, duration=0.82, static=False, dx=0, dy=42):
    if static:
        return body
    return (
        '<g opacity="0">'
        f'<animate attributeName="opacity" values="0;1" begin="{fmt(begin)}s" '
        f'dur="{fmt(duration)}s" fill="freeze" {EASE}/>'
        f'<g transform="translate({fmt(dx)} {fmt(dy)})">'
        f'<animateTransform attributeName="transform" type="translate" '
        f'values="{fmt(dx)} {fmt(dy)};0 0" begin="{fmt(begin)}s" dur="{fmt(duration)}s" '
        f'fill="freeze" {EASE}/>{body}</g></g>'
    )


def zoom(body, cx, cy, start_scale, begin, duration=1.08, static=False):
    if static:
        return body
    return (
        f'<g transform="translate({fmt(cx)} {fmt(cy)})"><g opacity="0">'
        f'<animate attributeName="opacity" values="0;1" begin="{fmt(begin)}s" '
        f'dur="{fmt(duration * 0.55)}s" fill="freeze"/>'
        f'<g transform="scale({fmt(start_scale)})">'
        f'<animateTransform attributeName="transform" type="scale" '
        f'values="{fmt(start_scale)} {fmt(start_scale)};1 1" begin="{fmt(begin)}s" '
        f'dur="{fmt(duration)}s" fill="freeze" {EASE}/>'
        f'<g transform="translate({fmt(-cx)} {fmt(-cy)})">{body}</g></g></g></g>'
    )


def draw_path(
    data,
    length,
    color,
    width,
    begin,
    duration,
    static=False,
    opacity=1,
    dash=None,
    linecap="round",
    close=False,
):
    base = f' opacity="{fmt(opacity)}"' if opacity != 1 else ""
    linejoin = "round" if linecap == "round" else "miter"
    if static:
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        return (
            f'<path d="{data}" fill="none" stroke="{color}" stroke-width="{fmt(width)}" '
            f'stroke-linecap="{linecap}" stroke-linejoin="{linejoin}"{dash_attr}{base}/>'
        )
    dash_attr = f' stroke-dasharray="{dash}"' if dash else f' stroke-dasharray="{fmt(length)}"'
    return (
        f'<path d="{data}" fill="none" stroke="{color}" stroke-width="{fmt(width)}" '
        f'stroke-linecap="{linecap}" stroke-linejoin="{linejoin}"{dash_attr} '
        f'stroke-dashoffset="{fmt(length)}"{base}>'
        f'<animate attributeName="stroke-dashoffset" values="{fmt(length)};0" '
        f'begin="{fmt(begin)}s" dur="{fmt(duration)}s" fill="freeze" {EASE}/></path>'
    )


def line(x1, y1, x2, y2, begin, static, color, width=2, dash=None, opacity=1):
    length = math.hypot(x2 - x1, y2 - y1)
    return draw_path(
        f"M {fmt(x1)} {fmt(y1)} L {fmt(x2)} {fmt(y2)}",
        length,
        color,
        width,
        begin,
        0.78,
        static,
        opacity,
        dash,
    )


def bar_height(x, baseline, width, height, fill, begin, static=False, radius=0, stroke=None, stroke_width=0):
    rx = f' rx="{fmt(radius)}"' if radius else ""
    edge = f' stroke="{stroke}" stroke-width="{fmt(stroke_width)}"' if stroke else ""
    if static:
        return (
            f'<rect x="{fmt(x)}" y="{fmt(baseline - height)}" width="{fmt(width)}" '
            f'height="{fmt(height)}" fill="{fill}"{rx}{edge}/>'
        )
    return (
        f'<rect x="{fmt(x)}" y="{fmt(baseline)}" width="{fmt(width)}" height="0" '
        f'fill="{fill}"{rx}{edge}>'
        f'<animate attributeName="height" values="0;{fmt(height)}" begin="{fmt(begin)}s" '
        f'dur="1.02s" fill="freeze" {EASE}/>'
        f'<animate attributeName="y" values="{fmt(baseline)};{fmt(baseline - height)}" '
        f'begin="{fmt(begin)}s" dur="1.02s" fill="freeze" {EASE}/></rect>'
    )


def bar_width(x, y, width, height, fill, begin, static=False, radius=0):
    rx = f' rx="{fmt(radius)}"' if radius else ""
    if static:
        return f'<rect x="{fmt(x)}" y="{fmt(y)}" width="{fmt(width)}" height="{fmt(height)}" fill="{fill}"{rx}/>'
    return (
        f'<rect x="{fmt(x)}" y="{fmt(y)}" width="0" height="{fmt(height)}" fill="{fill}"{rx}>'
        f'<animate attributeName="width" values="0;{fmt(width)}" begin="{fmt(begin)}s" '
        f'dur="0.94s" fill="freeze" {EASE}/></rect>'
    )


def units(value: str) -> int:
    return sum(2 if ord(char) > 127 else 1 for char in value)


def truncate_units(value: str, max_units: int) -> str:
    if units(value) <= max_units:
        return value
    current = ""
    for char in value:
        if units(current + char) > max_units - 2:
            break
        current += char
    return current.rstrip(" /·-") + "…"


def wrap_text(value: str, max_units: int) -> list[str]:
    lines = []
    current = ""
    for char in value:
        if current and units(current + char) > max_units:
            lines.append(current)
            current = char
        else:
            current += char
    if current:
        lines.append(current)
    return lines


SENSITIVE_MARKERS = re.compile(
    r"(客户|甲方|乙方|内部|未公开|未发布|未上线|内测|灰度|保密|机密|私有|闭源|合同|投标|收购|融资|"
    r"公司|集团|\bclient\b|\bcustomer\b|\bconfidential\b|\binternal\b|"
    r"\bprivate\b|\bunreleased\b|\bembargo\b|\bnda\b)",
    re.IGNORECASE,
)
EMAIL_PATTERN = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE)
SECRET_PATTERN = re.compile(
    r"(?:sk|pk|ghp|gho|github_pat|xox[baprs])[-_][A-Za-z0-9_-]{8,}|"
    r"AKIA[0-9A-Z]{16}|Bearer\s+[A-Za-z0-9._-]{12,}",
    re.IGNORECASE,
)
PHONE_PATTERN = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
LONG_TOKEN_PATTERN = re.compile(r"\b[A-Za-z0-9_-]{28,}\b")


def normalized_project_name(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip().casefold()


def selector_matches(selector: str, value: str) -> bool:
    target = normalized_project_name(value)
    candidate = normalized_project_name(selector)
    if not candidate:
        return False
    if candidate == target:
        return True
    if candidate.endswith("*"):
        return target.startswith(candidate[:-1])
    if candidate.startswith("*"):
        return target.endswith(candidate[1:])
    return len(candidate) >= 3 and candidate in target


def find_mask_rule(name: str, summary: str, rules: list) -> dict | None:
    for rule in rules:
        raw = {"match": rule} if isinstance(rule, str) else rule
        selector = raw.get("match") or raw.get("name")
        if selector and (selector_matches(selector, name) or selector_matches(selector, summary)):
            return raw
    return None


def scrub_sensitive_text(value: str) -> str:
    if not isinstance(value, str):
        return value
    value = EMAIL_PATTERN.sub("…", value)
    value = SECRET_PATTERN.sub("…", value)
    value = PHONE_PATTERN.sub("…", value)
    value = LONG_TOKEN_PATTERN.sub("…", value)
    return value


def auto_sensitive(name: str, summary: str) -> bool:
    return bool(SENSITIVE_MARKERS.search(name) or SENSITIVE_MARKERS.search(summary))


def approximate_range(value: float, unit: str) -> str:
    if value < 20:
        step = 5
    elif value < 100:
        step = 20
    elif value < 500:
        step = 50
    elif value < 2000:
        step = 100
    else:
        step = 500
    low = math.floor(value / step) * step
    high = math.ceil(value / step) * step
    if low == high:
        high += step
    if low == 0:
        low = step
    return f"{low:g}–{high:g} {unit}"


def apply_project_visibility(raw_data: dict, policy: dict | None = None) -> dict:
    """Return a sanitized copy without mutating the source year snapshot."""
    policy = dict(policy or {})
    data = copy.deepcopy(raw_data)
    hide_rules = policy.get("hide", []) or []
    show_rules = policy.get("show", []) or []
    only_show = policy.get("only_show", []) or []
    mask_rules = policy.get("mask", []) or []
    auto_mask = policy.get("auto_mask_sensitive", True)
    sensitive_action = policy.get("sensitive_action", "mask")
    stats = policy.get("project_stats", {}) or raw_data.get("project_stats", {}) or {}
    display_replacements = policy.get("display_replacements", {}) or {}
    if isinstance(display_replacements, list):
        parsed_replacements = {}
        for item in display_replacements:
            if not isinstance(item, dict):
                continue
            old_name = item.get("from") or item.get("old") or item.get("match")
            new_name = item.get("to") or item.get("new") or item.get("name")
            if old_name and new_name:
                parsed_replacements[str(old_name)] = str(new_name)
        display_replacements = parsed_replacements
    replacement_lookup = {
        normalized_project_name(str(old_name)): scrub_sensitive_text(str(new_name))
        for old_name, new_name in display_replacements.items()
        if str(old_name).strip() and str(new_name).strip()
    }
    atlas_overrides = policy.get("project_atlas_overrides", {}) or {}

    decisions = {}
    masked_count = 0
    hidden_count = 0
    alias_index = 0

    def display_label(name: str) -> str:
        clean_name = scrub_sensitive_text(str(name))
        return replacement_lookup.get(normalized_project_name(clean_name), clean_name)

    def decide(name: str, summary: str) -> dict:
        nonlocal alias_index, masked_count, hidden_count
        key = normalized_project_name(name)
        if key in decisions:
            return decisions[key]

        if any(selector_matches(rule, name) for rule in hide_rules):
            decision = {"action": "hide", "name": name}
            hidden_count += 1
        elif only_show and not any(selector_matches(rule, name) for rule in only_show):
            decision = {"action": "hide", "name": name}
            hidden_count += 1
        else:
            explicit_mask = find_mask_rule(name, summary, mask_rules)
            if explicit_mask:
                alias = explicit_mask.get("alias") or explicit_mask.get("display_name")
                if not alias:
                    alias = f"敏感项目 {chr(65 + alias_index % 26)}"
                    alias_index += 1
                decision = {"action": "mask", "name": name, "rule": explicit_mask, "alias": alias}
                masked_count += 1
            elif any(selector_matches(rule, name) for rule in show_rules):
                decision = {"action": "show", "name": name}
            elif auto_mask and auto_sensitive(name, summary):
                if sensitive_action == "hide":
                    decision = {"action": "hide", "name": name}
                    hidden_count += 1
                else:
                    alias = f"敏感项目 {chr(65 + alias_index % 26)}"
                    alias_index += 1
                    decision = {
                        "action": "mask",
                        "name": name,
                        "rule": {"summary": "部分项目信息已隐藏"},
                        "alias": alias,
                    }
                    masked_count += 1
            else:
                decision = {"action": "show", "name": name}
        decisions[key] = decision
        return decision

    data["title"] = scrub_sensitive_text(data.get("title", ""))
    data["subtitle"] = scrub_sensitive_text(data.get("subtitle", ""))

    filtered_lines = []
    for item in raw_data.get("flagship_lines", []):
        name = item.get("name", "")
        summary = item.get("summary", "")
        decision = decide(name, summary)
        if decision["action"] == "hide":
            continue
        clean = copy.deepcopy(item)
        if decision["action"] == "mask":
            rule = decision["rule"]
            clean["name"] = decision["alias"]
            clean["_display_name"] = scrub_sensitive_text(decision["alias"])
            clean["_masked"] = True
            clean["_sessions_display"] = scrub_sensitive_text(
                rule.get("sessions_range") or approximate_range(item.get("sessions", 0), "次")
            )
            clean["_hours_display"] = scrub_sensitive_text(
                rule.get("hours_range") or approximate_range(item.get("hours", 0), "h")
            )
            clean["summary"] = scrub_sensitive_text(rule.get("summary") or "部分项目信息已隐藏")
            clean["period"] = scrub_sensitive_text(rule.get("period") or "…")
        else:
            clean["name"] = display_label(name)
            clean["_display_name"] = clean["name"]
            clean["summary"] = scrub_sensitive_text(summary)
            clean["period"] = scrub_sensitive_text(item.get("period", ""))
            clean["_masked"] = False
        clean["_placeholder"] = False
        filtered_lines.append(clean)
    data["flagship_lines"] = filtered_lines

    source_atlas = raw_data.get("project_atlas", {})
    clean_atlas = {}
    atlas_counts = {}
    for group, names in source_atlas.items():
        clean_group = []
        for name in names:
            stat = stats.get(name, {})
            summary = stat.get("summary", "")
            decision = decide(name, summary)
            if decision["action"] == "hide":
                continue
            if decision["action"] == "mask":
                alias = scrub_sensitive_text(decision["alias"])
                if stat:
                    stat_summary = stat.get("summary", "")
                    combined = " ".join(
                        part for part in [alias, stat_summary] if part
                    )
                    clean_group.append(scrub_sensitive_text(combined))
                else:
                    clean_group.append(alias)
            else:
                clean_group.append(display_label(name))
        clean_atlas[group] = clean_group
        atlas_counts[group] = {"original": len(names), "visible": len(clean_group)}

    if isinstance(atlas_overrides, dict):
        for group, override_names in atlas_overrides.items():
            if not isinstance(override_names, list):
                continue
            clean_group = []
            for raw_name in override_names:
                if not isinstance(raw_name, str) or not raw_name.strip():
                    continue
                if raw_name.strip() == "…":
                    if "…" not in clean_group:
                        clean_group.append("…")
                    continue
                stat = stats.get(raw_name, {}) or stats.get(display_label(raw_name), {})
                summary = stat.get("summary", "") if isinstance(stat, dict) else ""
                decision = decide(raw_name, summary)
                if decision["action"] == "hide":
                    continue
                if decision["action"] == "mask":
                    alias = scrub_sensitive_text(decision["alias"])
                    if alias not in clean_group:
                        clean_group.append(alias)
                else:
                    shown = display_label(raw_name)
                    if shown not in clean_group:
                        clean_group.append(shown)
            clean_atlas[group] = clean_group
            atlas_counts[group] = {
                "original": max(len(source_atlas.get(group, [])), len(clean_group)),
                "visible": len(clean_group),
                "overridden": True,
            }

    data["project_atlas"] = clean_atlas
    if isinstance(data.get("project_stats"), list):
        for item in data["project_stats"]:
            if isinstance(item, dict) and item.get("name"):
                item["name"] = display_label(item["name"])
    elif isinstance(data.get("project_stats"), dict):
        data["project_stats"] = {
            display_label(name): value
            for name, value in data["project_stats"].items()
        }
    data["_visibility"] = {
        "masked_count": masked_count,
        "hidden_count": hidden_count,
        "has_restricted": bool(masked_count or hidden_count),
        "auto_mask_sensitive": auto_mask,
        "atlas_counts": atlas_counts,
        "display_replacements": len(replacement_lookup),
        "atlas_overrides": sorted(atlas_overrides) if isinstance(atlas_overrides, dict) else [],
    }
    return data


def context(theme: str, screen: int, static: bool) -> dict:
    cfg = THEMES[theme]
    return {
        "theme": theme,
        "cfg": cfg,
        "screen": screen,
        "static": static,
        "p": theme_palette(theme, screen),
        "display": cfg["display"],
        "serif": cfg["serif"],
        "mono": cfg["mono"],
    }


def page_rect(ctx):
    return f'<rect width="{WIDTH}" height="{SCREEN}" fill="{ctx["p"]["bg"]}"/>'


def combined_lines(coords, color, width=1, opacity=1):
    data = " ".join(
        f"M {fmt(x1)} {fmt(y1)} L {fmt(x2)} {fmt(y2)}" for x1, y1, x2, y2 in coords
    )
    return (
        f'<path d="{data}" fill="none" stroke="{color}" stroke-width="{fmt(width)}" '
        f'stroke-linecap="square" opacity="{fmt(opacity)}"/>'
    )


def halftone_dots(cx, cy, rows, cols, gap, radius, color, opacity):
    pieces = []
    for row in range(rows):
        for col in range(cols):
            x = cx + col * gap
            y = cy + row * gap
            pieces.append(
                f"M {fmt(x - radius)} {fmt(y)} a {fmt(radius)} {fmt(radius)} 0 1 0 {fmt(radius * 2)} 0 "
                f"a {fmt(radius)} {fmt(radius)} 0 1 0 {fmt(-radius * 2)} 0"
            )
    return (
        f'<path d="{" ".join(pieces)}" fill="{color}" opacity="{fmt(opacity)}" '
        f'fill-rule="nonzero"/>'
    )


def background_decor(ctx, begin):
    theme = ctx["theme"]
    p = ctx["p"]
    static = ctx["static"]
    screen = ctx["screen"]
    parts = [page_rect(ctx)]

    if theme == "noir-blue":
        parts.append(f'<circle cx="{930 - screen * 17}" cy="{300 + screen * 85 % 900}" r="430" fill="{p["accent"]}" opacity="0.045"/>')
        cx, cy, radius = 884, 334 + (screen % 3) * 70, 210
        parts.append(
            f'<circle cx="{cx}" cy="{cy}" r="{radius}" fill="none" stroke="{p["ink"]}" '
            f'stroke-width="1.5" opacity="0.12"/>'
        )
        parts.append(
            f'<circle cx="{cx}" cy="{cy}" r="{radius * 0.72:.1f}" fill="none" stroke="{p["accent"]}" '
            f'stroke-width="2" opacity="0.30"/>'
        )
        ring_path = f"M {cx} {cy - radius} A {radius} {radius} 0 1 1 {cx - radius} {cy}"
        parts.append(draw_path(ring_path, 2 * math.pi * radius * 0.75, p["accent"], 3, begin, 1.3, static, 0.62))
        if static:
            parts.append(f'<circle cx="{cx + radius}" cy="{cy}" r="7" fill="{p["accent"]}"/>')
        else:
            parts.append(
                f'<g><animateTransform attributeName="transform" type="rotate" '
                f'values="0 {cx} {cy};360 {cx} {cy}" begin="{fmt(begin + 1.2)}s" dur="30s" '
                f'repeatCount="indefinite"/><circle cx="{cx + radius}" cy="{cy}" r="7" fill="{p["accent"]}"/></g>'
            )

    elif theme == "swiss-proof":
        grid = [(64, 0, 64, SCREEN), (332, 0, 332, SCREEN), (744, 0, 744, SCREEN), (1016, 0, 1016, SCREEN)]
        parts.append(combined_lines(grid, p["line"], 1.5, 0.42))
        parts.append(f'<rect x="940" y="64" width="76" height="76" fill="{p["accent"]}"/>')
        parts.append(text(978, 113, f"{screen:02d}", 25, p["on_accent"], 700, "middle", ctx["mono"]))
        parts.append(
            f'<circle cx="96" cy="1848" r="18" fill="none" stroke="{p["accent"]}" stroke-width="3"/>'
            f'<path d="M 78 1848 L 114 1848 M 96 1830 L 96 1866" stroke="{p["accent"]}" stroke-width="3"/>'
        )
        if screen:
            parts.append(text(1018, 1838, f"{screen:02d}", 242, p["ink"], 700, "end", ctx["display"], -8, 0.045))

    elif theme == "technical-blueprint":
        grid = []
        for x in range(0, WIDTH + 1, 108):
            grid.append((x, 0, x, SCREEN))
        for y in range(0, SCREEN + 1, 108):
            grid.append((0, y, WIDTH, y))
        parts.append(combined_lines(grid, p["line"], 1, 0.30 if screen == 0 else 0.44))
        marks = []
        for x, sx in ((48, 1), (1032, -1)):
            for y, sy in ((48, 1), (1872, -1)):
                marks.append(f'M {x} {y + sy * 36} L {x} {y} L {x + sx * 36} {y}')
        parts.append(
            f'<path d="{" ".join(marks)}" fill="none" stroke="{p["accent"]}" stroke-width="3"/>'
        )
        parts.append(
            f'<path d="M 64 1868 H 1016 M 64 1856 V 1880 M 1016 1856 V 1880" '
            f'fill="none" stroke="{p["accent2"]}" stroke-width="2" opacity="0.72"/>'
        )
        parts.append(text(1016, 96, "LOCAL RECORD / NOT TO EXACT SCALE", 18, p["muted"], 600, "end", ctx["mono"], 1.2))

    elif theme == "crt-terminal":
        grid = []
        for x in range(90, WIDTH, 90):
            grid.append((x, 0, x, SCREEN))
        for y in range(90, SCREEN, 90):
            grid.append((0, y, WIDTH, y))
        parts.append(combined_lines(grid, p["line"], 1, 0.42))
        scan = []
        for y in list(range(126, 174, 6)) + list(range(1780, 1826, 6)):
            scan.append((0, y, WIDTH, y))
        parts.append(combined_lines(scan, p["accent2"], 1, 0.12))
        parts.append(text(56, 66, "[SYS] LOCAL://2026", 18, p["accent2"], 600, "start", ctx["mono"], 1.3, 0.8))
        parts.append(text(1024, 66, "READY_", 18, p["accent"], 600, "end", ctx["mono"], 1.3, 0.8))

    elif theme == "riso-atlas":
        parts.append(f'<circle cx="944" cy="240" r="270" fill="{p["accent3"]}" opacity="0.14"/>')
        parts.append(f'<circle cx="820" cy="280" r="220" fill="{p["accent"]}" opacity="0.10"/>')
        parts.append(f'<circle cx="100" cy="1660" r="330" fill="{p["accent2"]}" opacity="0.08"/>')
        parts.append(halftone_dots(882, 70 + (screen % 3) * 8, 4, 12, 13, 2.2, p["accent"], 0.23))
        parts.append(
            f'<path d="M 82 1842 C 250 1740 360 1900 540 1800 C 700 1712 840 1848 998 1768" '
            f'fill="none" stroke="{p["accent2"]}" stroke-width="4" opacity="0.26"/>'
        )

    elif theme == "tactile-soft":
        parts.append(f'<circle cx="958" cy="176" r="250" fill="{p["accent2"]}" opacity="0.06"/>')
        parts.append(f'<circle cx="102" cy="1690" r="290" fill="{p["accent"]}" opacity="0.055"/>')
        parts.append(f'<rect x="820" y="1572" width="164" height="164" rx="56" fill="{p["accent3"]}" opacity="0.11"/>')

    elif theme == "kinetic-pop":
        if screen == 0:
            parts.append(f'<polygon points="0,0 1080,0 1080,110 0,230" fill="{p["accent3"]}"/>')
            parts.append(f'<polygon points="0,1780 1080,1640 1080,1920 0,1920" fill="{p["accent"]}"/>')
            parts.append(f'<polygon points="0,1720 1080,1580 1080,1640 0,1780" fill="{p["accent3"]}"/>')
        else:
            parts.append(f'<polygon points="0,0 1080,0 1080,72 0,116" fill="{p["accent3"]}"/>')
            parts.append(f'<polygon points="0,1872 1080,1816 1080,1920 0,1920" fill="{p["accent"]}"/>')
        checker_x = 924 if screen % 2 else 62
        checker_y = 250 + (screen % 3) * 126
        for row in range(4):
            for col in range(4):
                if (row + col) % 2 == 0:
                    parts.append(
                        f'<rect x="{checker_x + col * 26}" y="{checker_y + row * 26}" width="26" height="26" '
                        f'fill="{p["ink"]}"/>'
                    )

    elif theme == "dossier-desk":
        if screen == 0:
            parts.append(f'<path d="M 0 360 H 1080 M 0 1540 H 1080" stroke="{p["line"]}" stroke-width="2" opacity="0.38"/>')
            parts.append(halftone_dots(42, 54, 4, 14, 15, 2.1, p["ink"], 0.06))
            parts.append(
                f'<circle cx="890" cy="160" r="13" fill="{p["accent"]}"/>'
                f'<circle cx="870" cy="158" r="18" fill="{p["accent"]}" opacity="0.20"/>'
            )
        else:
            fibers = []
            for y in range(70, SCREEN, 104):
                fibers.append((0, y, WIDTH, y + 2))
            parts.append(combined_lines(fibers, p["line"], 1, 0.18))
            parts.append(
                f'<rect x="0" y="0" width="74" height="1920" fill="{p["accent3"]}" opacity="0.08"/>'
                f'<circle cx="1010" cy="94" r="15" fill="{p["accent"]}"/>'
                f'<circle cx="1006" cy="90" r="24" fill="{p["accent"]}" opacity="0.16"/>'
            )

    return "".join(parts)


def card_frame(ctx, x, y, w, h, fill_key="panel", accent_key="accent", variant=0):
    p = ctx["p"]
    theme = ctx["theme"]
    fill = p[fill_key]
    accent = p[accent_key]
    ink = p["ink"]
    line_color = p["line"]

    if theme == "noir-blue":
        return (
            f'<rect x="{fmt(x)}" y="{fmt(y)}" width="{fmt(w)}" height="{fmt(h)}" rx="28" '
            f'fill="{fill}" stroke="{line_color}" stroke-width="2"/>'
        )
    if theme == "swiss-proof":
        tab_w = 96
        return (
            f'<rect x="{fmt(x)}" y="{fmt(y)}" width="{fmt(w)}" height="{fmt(h)}" fill="{fill}" '
            f'stroke="{ink}" stroke-width="2"/>'
            f'<rect x="{fmt(x)}" y="{fmt(y)}" width="{fmt(tab_w)}" height="14" fill="{accent}"/>'
        )
    if theme == "technical-blueprint":
        corners = (
            f"M {x} {y + 28} V {y} H {x + 28} "
            f"M {x + w - 28} {y} H {x + w} V {y + 28} "
            f"M {x + w} {y + h - 28} V {y + h} H {x + w - 28} "
            f"M {x + 28} {y + h} H {x} V {y + h - 28}"
        )
        return (
            f'<rect x="{fmt(x)}" y="{fmt(y)}" width="{fmt(w)}" height="{fmt(h)}" fill="{fill}" '
            f'stroke="{line_color}" stroke-width="2"/>'
            f'<path d="{corners}" fill="none" stroke="{accent}" stroke-width="4"/>'
        )
    if theme == "crt-terminal":
        return (
            f'<rect x="{fmt(x)}" y="{fmt(y)}" width="{fmt(w)}" height="{fmt(h)}" rx="18" '
            f'fill="{fill}" stroke="{accent}" stroke-width="2"/>'
            f'<path d="M {x} {y + 46} H {x + w}" stroke="{line_color}" stroke-width="2"/>'
            f'<circle cx="{x + 25}" cy="{y + 23}" r="5" fill="{p["accent"]}"/>'
            f'<circle cx="{x + 45}" cy="{y + 23}" r="5" fill="{p["accent2"]}"/>'
            f'<circle cx="{x + 65}" cy="{y + 23}" r="5" fill="{p["accent3"]}"/>'
        )
    if theme == "riso-atlas":
        return (
            f'<circle cx="{x + w - 18}" cy="{y + 22}" r="42" fill="{accent}" opacity="0.18"/>'
            f'<rect x="{fmt(x)}" y="{fmt(y)}" width="{fmt(w)}" height="{fmt(h)}" rx="30" '
            f'fill="{fill}" stroke="{line_color}" stroke-width="3"/>'
            f'<circle cx="{x + 30}" cy="{y + 30}" r="7" fill="{accent}"/>'
        )
    if theme == "tactile-soft":
        return (
            f'<rect x="{fmt(x + 14)}" y="{fmt(y + 18)}" width="{fmt(w)}" height="{fmt(h)}" rx="42" '
            f'fill="{line_color}" opacity="0.42"/>'
            f'<rect x="{fmt(x)}" y="{fmt(y)}" width="{fmt(w)}" height="{fmt(h)}" rx="42" '
            f'fill="{fill}"/>'
            f'<rect x="{fmt(x + 28)}" y="{fmt(y + 26)}" width="74" height="12" rx="6" fill="{accent}" opacity="0.88"/>'
        )
    if theme == "kinetic-pop":
        return (
            f'<rect x="{fmt(x + 16)}" y="{fmt(y + 16)}" width="{fmt(w)}" height="{fmt(h)}" fill="{ink}"/>'
            f'<rect x="{fmt(x)}" y="{fmt(y)}" width="{fmt(w)}" height="{fmt(h)}" fill="{fill}" '
            f'stroke="{ink}" stroke-width="5"/>'
        )
    if theme == "dossier-desk":
        return (
            f'<rect x="{fmt(x + 12)}" y="{fmt(y + 14)}" width="{fmt(w)}" height="{fmt(h)}" rx="5" '
            f'fill="{ink}" opacity="0.18"/>'
            f'<rect x="{fmt(x)}" y="{fmt(y)}" width="{fmt(w)}" height="{fmt(h)}" rx="5" '
            f'fill="{fill}" stroke="{line_color}" stroke-width="2"/>'
            f'<rect x="{fmt(x + 24)}" y="{fmt(y - 13)}" width="118" height="27" fill="{p["accent3"]}" opacity="0.48"/>'
        )
    return f'<rect x="{fmt(x)}" y="{fmt(y)}" width="{fmt(w)}" height="{fmt(h)}" fill="{fill}"/>'


def rotation_for(ctx, variant=0):
    if ctx["theme"] == "dossier-desk":
        return (-1.2, 0.9, -0.7, 1.1)[variant % 4]
    return 0


def rotate_group(body, cx, cy, degrees):
    if not degrees:
        return body
    return f'<g transform="rotate({fmt(degrees)} {fmt(cx)} {fmt(cy)})">{body}</g>'


def eyebrow(ctx, label, x, y, begin, anchor="start", color=None, simple=False):
    p = ctx["p"]
    theme = ctx["theme"]
    accent = color or p["accent"]
    if simple:
        content = text(x, y, label, 25, accent, 700, anchor, ctx["mono"], 1.8)
        return fade(content, begin, 0.62, ctx["static"])
    if theme == "swiss-proof":
        content = (
            f'<rect x="{x - 24 if anchor == "start" else x + 8}" y="{y - 22}" width="14" height="14" fill="{accent}"/>'
            + text(x, y, label, 24, p["ink"], 700, anchor, ctx["mono"], 1.7)
        )
    elif theme == "technical-blueprint":
        content = text(x, y, f"FIG. {ctx['screen']:02d} / {label}", 23, accent, 700, anchor, ctx["mono"], 1.5)
    elif theme == "crt-terminal":
        content = text(x, y, f"[{ctx['screen']:02d}] {label}", 24, p["accent"], 700, anchor, ctx["mono"], 1.5)
    elif theme == "riso-atlas":
        content = text(x, y, label, 22, accent, 700, anchor, ctx["mono"], 1.7)
    elif theme == "dossier-desk":
        content = text(x, y, label.upper(), 22, accent, 700, anchor, ctx["mono"], 1.5)
    else:
        content = text(x, y, label, 24, accent, 700, anchor, ctx["mono"], 1.8)
    return fade(content, begin, 0.62, ctx["static"])


def headline(ctx, value, x, y, size, begin, anchor="start", color=None, weight=None, duration=0.82):
    p = ctx["p"]
    theme = ctx["theme"]
    color = color or p["ink"]
    if weight is None:
        weight = {
            "noir-blue": 300,
            "swiss-proof": 700,
            "technical-blueprint": 500,
            "crt-terminal": 700,
            "riso-atlas": 700,
            "tactile-soft": 700,
            "kinetic-pop": 700,
            "dossier-desk": 700,
        }[theme]
    font = ctx["display"]
    content = text(x, y, value, size, color, weight, anchor, font)
    return rise(content, begin, duration, ctx["static"], 0, 38)


def section_header(ctx, label, title, subtitle, begin):
    p = ctx["p"]
    static = ctx["static"]
    parts = [eyebrow(ctx, label, 64, 104, begin)]
    parts.append(headline(ctx, title, 64, 238, 88, begin + 0.14))
    parts.append(fade(text(66, 302, subtitle, 29, p["muted"], 400, "start", ctx["display"]), begin + 0.38, 0.64, static))
    parts.append(line(64, 356, 1016, 356, begin + 0.28, static, p["line"], 2))
    return "".join(parts)


def metric_unit_text(ctx, x, y, value, unit, label, note, begin, accent_key="accent", variant=0):
    p = ctx["p"]
    static = ctx["static"]
    accent = p[accent_key]
    theme = ctx["theme"]
    number_font = ctx["display"]
    number_weight = 300 if theme == "noir-blue" else 700
    body = (
        line(x, y - 46, x + 64, y - 46, begin, static, accent, 5)
        + text(x, y, value, 142, p["ink"], number_weight, "start", number_font, -5)
        + text(x + 326, y - 6, unit, 36, accent, 700, "start", ctx["mono"])
        + text(x + 2, y + 62, label, 31, p["ink"], 600, "start", ctx["display"])
        + text(x + 2, y + 108, note, 23, p["muted"], 400, "start", ctx["display"])
    )
    return rise(body, begin + 0.06, 0.8, static, 0, 32)


def screen_cover(ctx):
    theme = ctx["theme"]
    p = ctx["p"]
    static = ctx["static"]
    data = ctx["data"]
    totals = data["totals"]
    parts = [background_decor(ctx, 0.18)]

    if theme == "swiss-proof":
        parts.append(fade(text(64, 104, "YEAR IN AI  /  LOCAL RECORD", 24, p["ink"], 700, "start", ctx["mono"], 1.8), 0.12, 0.62, static))
        parts.append(fade(text(918, 104, "VOL. 2026.05—12", 22, p["muted"], 600, "end", ctx["mono"], 1.2), 0.22, 0.62, static))
        parts.append(line(64, 138, 1016, 138, 0.18, static, p["ink"], 3))
        parts.append(zoom(text(48, 594, "2026", 350, p["ink"], 700, "start", ctx["display"], -14), 460, 450, 1.04, 0.26, 1.28, static))
        proof_mark = (
            f'<rect x="792" y="190" width="224" height="286" fill="{p["accent"]}"/>'
            + line(904, 232, 904, 398, 0.48, static, p["on_accent"], 18, None, 1.0)
            + line(840, 315, 968, 315, 0.54, static, p["on_accent"], 18, None, 1.0)
            + text(904, 448, "PROOF / OPEN FILE", 18, p["on_accent"], 700, "middle", ctx["mono"], 1.0)
        )
        parts.append(rise(proof_mark, 0.42, 0.8, static, 0, 34))
        parts.append(line(64, 650, 1016, 650, 0.46, static, p["ink"], 7))
        parts.append(rise(text(64, 790, "Codex", 128, p["ink"], 700, "start", ctx["display"], -2), 0.66, 0.86, static, 0, 44))
        parts.append(rise(text(64, 936, "年度项目总结", 112, p["ink"], 700, "start", ctx["display"]), 0.82, 0.86, static, 0, 46))
        parts.append(fade(text(66, 1016, "把一年时间，编辑成一份可核验的作品目录。", 35, p["ink2"], 500, "start", ctx["display"]), 1.04, 0.7, static))
        parts.append(fade(text(66, 1100, f"{totals['valid_top_level_sessions']} 次协作  /  {totals['active_days']} 个活跃日", 29, p["accent"], 700, "start", ctx["mono"]), 1.24, 0.65, static))
        parts.append(rise(f'<rect x="64" y="1244" width="952" height="338" fill="{p["ink"]}"/>', 1.34, 0.8, static, 0, 38))
        parts.append(fade(text(102, 1314, "EDITORIAL NOTE", 20, p["accent"], 700, "start", ctx["mono"], 1.7), 1.48, 0.6, static))
        parts.append(rise(text(102, 1432, "不是一串工具名。", 58, p["panel2"], 500, "start", ctx["display"]), 1.56, 0.78, static, 0, 32))
        parts.append(rise(text(102, 1512, "是一条持续交付的工作链。", 58, p["panel2"], 500, "start", ctx["display"]), 1.68, 0.78, static, 0, 32))
        parts.append(fade(text(102, 1564, "PEOPLE  /  PROCESS  /  PRODUCT", 20, p["accent"], 700, "start", ctx["mono"], 1.6), 1.86, 0.58, static))
        parts.append(fade(text(64, 1802, "LOCAL RECORD  ·  2026.12.23", 21, p["muted"], 600, "start", ctx["mono"], 1.3), 1.94, 0.58, static))
        parts.append(fade(text(1016, 1802, "NO. 01 / 08", 21, p["muted"], 600, "end", ctx["mono"], 1.3), 1.94, 0.58, static))
        return "".join(parts)

    if theme == "technical-blueprint":
        parts.append(fade(text(64, 112, "SYSTEM YEARBOOK / 2026", 26, p["accent"], 700, "start", ctx["mono"], 1.6), 0.1, 0.6, static))
        parts.append(fade(text(1016, 112, "PATTERN: PROMPT → ITERATE → ARTIFACT", 19, p["muted"], 600, "end", ctx["mono"], 1.0), 0.2, 0.6, static))
        parts.append(zoom(text(58, 468, "2026", 254, p["ink"], 700, "start", ctx["display"], -5), 360, 380, 1.03, 0.28, 1.15, static))
        parts.append(rise(text(64, 616, "AI 使用系统", 86, p["ink"], 600, "start", ctx["display"]), 0.55, 0.8, static, 0, 38))
        parts.append(fade(text(66, 692, "把项目、工具与开发信息，拆成一张可读的年度结构图。", 31, p["ink2"], 400, "start", ctx["display"]), 0.8, 0.68, static))
        card_specs = [
            (640, 286, "01", "PROMPT", "问题、上下文与真实约束"),
            (700, 510, "02", "ITERATE", "工具、Agent 与反馈循环"),
            (760, 734, "03", "ARTIFACT", "项目、内容与可验证产物"),
        ]
        for index, (x, y, number, title, note) in enumerate(card_specs):
            card = (
                f'<rect x="{x}" y="{y}" width="294" height="154" fill="{p["panel2"]}" opacity="0.90"/>'
                f'<path d="M {x} {y+28} V {y} H {x+28} M {x+294-28} {y} H {x+294} V {y+28}" '
                f'fill="none" stroke="{p["accent"]}" stroke-width="4"/>'
                + text(x + 24, y + 38, number, 19, p["accent2"], 700, "start", ctx["mono"])
                + text(x + 24, y + 84, title, 28, p["ink"], 700, "start", ctx["mono"], 0.8)
                + text(x + 24, y + 124, note, 22, p["muted"], 400)
            )
            if index == 0:
                card = f'<g transform="rotate(-3 {x+147} {y+77})">{card}</g>'
            elif index == 1:
                card = f'<g transform="rotate(1.5 {x+147} {y+77})">{card}</g>'
            else:
                card = f'<g transform="rotate(-1 {x+147} {y+77})">{card}</g>'
            parts.append(rise(card, 0.9 + index * 0.2, 0.8, static, 0, 42))
        parts.append(draw_path("M 618 408 C 600 470 610 540 670 570 M 684 590 C 666 660 680 742 734 794", 520, p["accent2"], 3, 1.28, 1.1, static, 0.8, "10 10", "butt"))
        parts.append(rise(f'<rect x="64" y="986" width="952" height="278" fill="{p["panel"]}" stroke="{p["line"]}" stroke-width="2"/>', 1.32, 0.78, static, 0, 36))
        parts.append(fade(text(96, 1030, "MEASURED OUTPUT", 20, p["accent2"], 700, "start", ctx["mono"], 1.4), 1.46, 0.58, static))
        parts.append(rise(text(96, 1160, str(totals["valid_top_level_sessions"]), 122, p["ink"], 600, "start", ctx["display"], -3), 1.54, 0.76, static, 0, 30))
        parts.append(fade(text(372, 1152, "次有效协作", 30, p["ink2"], 600), 1.66, 0.6, static))
        parts.append(fade(text(628, 1152, f"{totals['active_days']} 天", 64, p["accent"], 600), 1.72, 0.66, static))
        parts.append(fade(text(852, 1152, f"{round(totals['codex_turn_runtime_hours'])} h", 64, p["accent2"], 600), 1.8, 0.66, static))
        parts.append(fade(text(96, 1232, "会话、活跃日与运行时长，全部保留各自口径。", 23, p["muted"], 400, "start", ctx["mono"]), 1.88, 0.58, static))
        parts.append(fade(text(64, 1810, "LEGEND  /  SOLID = RECORD    ·    DASHED = RELATION", 18, p["muted"], 600, "start", ctx["mono"], 1.3), 1.98, 0.58, static))
        return "".join(parts)

    if theme == "crt-terminal":
        parts.append(fade(text(72, 124, "CODEX://LOCAL-RECORD", 28, p["accent2"], 700, "start", ctx["mono"], 1.4), 0.1, 0.55, static))
        parts.append(fade(text(1008, 124, "SESSION 2026.05—12", 21, p["muted"], 600, "end", ctx["mono"], 1.0), 0.2, 0.55, static))
        window = (
            f'<rect x="86" y="250" width="908" height="760" rx="20" fill="{p["panel"]}" stroke="{p["accent2"]}" stroke-width="3"/>'
            f'<path d="M 86 316 H 994" stroke="{p["line"]}" stroke-width="2"/>'
            f'<circle cx="118" cy="284" r="7" fill="{p["accent"]}"/>'
            f'<circle cx="144" cy="284" r="7" fill="{p["accent2"]}"/>'
            f'<circle cx="170" cy="284" r="7" fill="{p["accent3"]}"/>'
            + text(918, 291, "LOCAL / 80×24", 17, p["muted"], 600, "end", ctx["mono"])
        )
        parts.append(rise(window, 0.24, 0.8, static, 0, 46))
        parts.append(fade(text(126, 390, "> codex --year 2026", 29, p["accent2"], 600, "start", ctx["mono"]), 0.52, 0.52, static))
        parts.append(fade(text(126, 440, "loading 8 months of local work...", 22, p["muted"], 500, "start", ctx["mono"]), 0.68, 0.5, static))
        parts.append(zoom(text(118, 654, "2026", 190, p["ink"], 700, "start", ctx["mono"], -4), 390, 574, 1.03, 0.74, 1.1, static))
        parts.append(rise(text(126, 772, "ANNUAL", 46, p["accent"], 700, "start", ctx["mono"], 2), 0.96, 0.75, static, 0, 34))
        parts.append(rise(text(126, 824, "PROJECT LOG", 42, p["accent2"], 700, "start", ctx["mono"], 1.4), 1.06, 0.75, static, 0, 34))
        parts.append(fade(text(126, 912, f"$ open {totals['valid_top_level_sessions']} sessions / {totals['active_days']} active_days", 28, p["accent3"], 600, "start", ctx["mono"]), 1.28, 0.58, static))
        parts.append(fade(text(126, 974, "> 没有替你决定，只缩短了“想到”到“做到”的距离。", 26, p["ink2"], 500, "start", ctx["mono"]), 1.44, 0.6, static))
        parts.append(f'<rect x="938" y="938" width="14" height="36" fill="{p["accent2"]}">'
                     + ('' if static else f'<animate attributeName="opacity" values="1;0;1" begin="1.76s" dur="1.3s" repeatCount="indefinite"/>')
                     + "</rect>")
        for index, (label, value, color) in enumerate(
            [("PROJECTS", totals["normalized_workspaces"], p["accent"]), ("REPOS", totals["own_or_collaborative_git_repositories"], p["accent2"]), ("HOURS", round(totals["codex_turn_runtime_hours"]), p["accent3"])]
        ):
            x = 86 + index * 314
            box = (
                f'<rect x="{x}" y="1090" width="280" height="268" fill="{p["panel2"]}" stroke="{p["line"]}" stroke-width="2"/>'
                + text(x + 24, 1144, label, 19, color, 700, "start", ctx["mono"], 1.3)
                + text(x + 24, 1262, str(value), 96, p["ink"], 700, "start", ctx["mono"], -2)
                + text(x + 24, 1322, "LOCAL / VERIFIED", 17, p["muted"], 600, "start", ctx["mono"], 1.1)
            )
            parts.append(rise(box, 1.54 + index * 0.13, 0.76, static, 0, 36))
        parts.append(rise(text(64, 1512, data["title"], 72, p["ink"], 700, "start", ctx["mono"]), 1.84, 0.78, static, 0, 32))
        parts.append(fade(text(66, 1588, data["subtitle"], 32, p["accent"], 600, "start", ctx["mono"]), 2.0, 0.6, static))
        parts.append(fade(text(64, 1788, "END OF ENTRY  /  KEEP THE RECORD ALIVE", 19, p["muted"], 600, "start", ctx["mono"], 1.2), 2.12, 0.58, static))
        return "".join(parts)

    if theme == "riso-atlas":
        parts.append(fade(text(64, 106, "FIELD NOTES / ANNUAL ATLAS", 23, p["accent2"], 700, "start", ctx["mono"], 1.5), 0.1, 0.6, static))
        parts.append(rise(text(64, 236, "一年 AI 使用", 108, p["ink"], 700, "start", ctx["serif"]), 0.22, 0.84, static, 0, 42))
        parts.append(rise(text(64, 386, "图鉴", 122, p["accent"], 700, "start", ctx["serif"]), 0.36, 0.84, static, 0, 44))
        parts.append(fade(text(66, 468, "从一次提问，到一片持续生长的项目生态。", 30, p["ink2"], 400, "start", ctx["serif"]), 0.62, 0.66, static))
        cx, cy, r = 610, 1010, 300
        parts.append(f'<circle cx="{cx}" cy="{cy}" r="{r + 86}" fill="none" stroke="{p["line"]}" stroke-width="2" opacity="0.7"/>')
        parts.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{p["accent2"]}" opacity="0.13"/>')
        parts.append(f'<circle cx="{cx - 34}" cy="{cy + 14}" r="{r - 56}" fill="{p["accent3"]}" opacity="0.14"/>')
        parts.append(draw_path(f"M {cx} {cy - r - 44} A {r + 44} {r + 44} 0 1 1 {cx - 270} {cy + 208}", 1750, p["accent"], 28, 0.74, 1.28, static, 0.86))
        parts.append(draw_path(f"M {cx + 30} {cy + r + 28} A {r + 28} {r + 28} 0 1 0 {cx + 270} {cy - 150}", 1620, p["accent2"], 18, 0.94, 1.22, static, 0.82))
        monthly = data["monthly"]
        max_sessions = max(item["sessions"] for item in monthly)
        nodes = []
        for index, item in enumerate(monthly):
            angle = -math.pi / 2 + index * 2 * math.pi / len(monthly)
            rr = r + 4
            x = cx + math.cos(angle) * rr
            y = cy + math.sin(angle) * rr
            node_r = 12 + 16 * item["sessions"] / max_sessions
            color = (p["accent"], p["accent2"], p["accent3"])[index % 3]
            nodes.append(fade(f'<circle cx="{fmt(x)}" cy="{fmt(y)}" r="{fmt(node_r)}" fill="{color}"/>', 1.02 + index * 0.06, 0.42, static))
        parts.extend(nodes)
        parts.append(fade(text(cx, cy - 42, "717", 160, p["ink"], 700, "middle", ctx["serif"]), 0.8, 0.74, static))
        parts.append(fade(text(cx, cy + 68, "次协作", 31, p["ink2"], 600, "middle", ctx["serif"]), 0.98, 0.6, static))
        parts.append(fade(text(cx, cy + 120, "8 个月 · 155 个活跃日", 24, p["accent2"], 700, "middle", ctx["mono"]), 1.12, 0.58, static))
        parts.append(rise(f'<rect x="64" y="1428" width="318" height="194" rx="28" fill="{p["panel2"]}" stroke="{p["line"]}" stroke-width="3"/>', 1.34, 0.76, static, 0, 34))
        parts.append(fade(text(92, 1476, "PROJECT ECOSYSTEM", 18, p["accent"], 700, "start", ctx["mono"], 1.2), 1.48, 0.55, static))
        parts.append(fade(text(92, 1580, f"{totals['normalized_workspaces']}", 76, p["ink"], 700, "start", ctx["serif"]), 1.54, 0.68, static))
        parts.append(fade(text(232, 1576, "个工作现场", 27, p["ink2"], 500), 1.64, 0.58, static))
        parts.append(rise(text(64, 1748, data["title"], 56, p["ink"], 700, "start", ctx["serif"]), 1.74, 0.76, static, 0, 34))
        parts.append(fade(text(66, 1812, "WARM PAPER  /  THREE INKS  /  ONE GROWING GARDEN", 17, p["muted"], 600, "start", ctx["mono"], 1.2), 1.92, 0.58, static))
        return "".join(parts)

    if theme == "tactile-soft":
        parts.append(fade(text(64, 104, "YEAR IN AI", 24, p["ink2"], 700, "start", ctx["mono"], 1.7), 0.1, 0.6, static))
        parts.append(fade(text(1016, 104, "2026.05—12", 22, p["muted"], 600, "end", ctx["mono"]), 0.18, 0.6, static))
        parts.append(zoom(text(54, 450, "2026", 280, p["ink"], 700, "start", ctx["display"], -10), 430, 354, 1.035, 0.24, 1.2, static))
        parts.append(rise(text(64, 660, "把想法", 112, p["ink"], 700, "start", ctx["display"]), 0.52, 0.84, static, 0, 42))
        parts.append(rise(text(64, 800, "做成作品。", 112, p["ink"], 700, "start", ctx["display"]), 0.66, 0.84, static, 0, 44))
        parts.append(fade(text(68, 872, "Codex 年度项目总结", 33, p["ink2"], 500, "start", ctx["display"]), 0.88, 0.64, static))
        parts.append(fade(f'<rect x="64" y="912" width="228" height="64" rx="32" fill="{p["accent"]}"/>', 1.04, 0.64, static))
        parts.append(fade(text(178, 954, "717 次协作", 24, p["on_accent"], 700, "middle", ctx["mono"]), 1.12, 0.58, static))
        parts.append(fade(f'<rect x="310" y="912" width="244" height="64" rx="32" fill="{p["panel2"]}" stroke="{p["line"]}" stroke-width="2"/>', 1.12, 0.64, static))
        parts.append(fade(text(432, 954, "155 个活跃日", 24, p["ink"], 700, "middle", ctx["mono"]), 1.2, 0.58, static))
        parts.append(f'<ellipse cx="690" cy="1456" rx="310" ry="70" fill="{p["line"]}" opacity="0.34"/>')
        cards = [
            (300, 1110, 170, 236, p["accent2"], 44),
            (506, 1030, 170, 316, p["accent"], 88),
            (712, 1154, 170, 192, p["accent3"], 70),
        ]
        for index, (x, y, w, h, color, lift) in enumerate(cards):
            block = (
                f'<rect x="{x + 18}" y="{y + h - 4}" width="{w}" height="70" rx="35" fill="{color}" opacity="0.30"/>'
                f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="38" fill="{color}"/>'
                f'<rect x="{x + 18}" y="{y + 18}" width="{w - 36}" height="34" rx="17" fill="#FFFFFF" opacity="0.20"/>'
                + text(x + w / 2, y + h * 0.64, str([148, 717, 29][index]), 54, "#FFFFFF", 700, "middle", ctx["display"])
                + text(x + w / 2, y + h * 0.78, ["SITES", "SESSIONS", "REPOS"][index], 17, "#FFFFFF", 700, "middle", ctx["mono"], 1.2)
            )
            parts.append(rise(block, 1.22 + index * 0.14, 0.82, static, 0, lift))
        parts.append(rise(text(64, 1608, "项目不是答案，", 60, p["ink"], 700, "start", ctx["display"]), 1.76, 0.78, static, 0, 34))
        parts.append(rise(text(64, 1688, "是问题被反复触摸后的形状。", 60, p["ink"], 700, "start", ctx["display"]), 1.88, 0.78, static, 0, 34))
        parts.append(fade(text(68, 1784, data["title"], 25, p["muted"], 600, "start", ctx["mono"]), 2.06, 0.58, static))
        return "".join(parts)

    if theme == "kinetic-pop":
        parts.append(fade(text(56, 126, "YEAR IN MOTION", 29, p["ink"], 700, "start", ctx["mono"], 1.5), 0.08, 0.55, static))
        parts.append(fade(text(1024, 126, "2026 / LOCAL", 24, p["ink"], 700, "end", ctx["mono"], 1.3), 0.16, 0.55, static))
        parts.append(zoom(text(32, 490, "2026", 356, p["ink"], 700, "start", ctx["display"], -14), 460, 360, 1.04, 0.22, 1.12, static))
        parts.append(rise(text(62, 696, "Codex", 116, p["ink"], 700, "start", ctx["display"], -2), 0.46, 0.76, static, 0, 40))
        parts.append(rise(text(62, 816, "年度项目总结", 106, p["ink"], 700, "start", ctx["display"]), 0.58, 0.76, static, 0, 42))
        parts.append(fade(text(68, 886, "BUILD  /  SHIP  /  FAIL  /  REPEAT", 25, p["ink"], 700, "start", ctx["mono"], 1.2), 0.8, 0.58, static))
        panels = [
            (64, 966, 464, 302, p["accent"], "BUILD", "把问题做成结构", p["on_accent"]),
            (552, 966, 464, 302, p["panel2"], "SHIP", "把结构做成作品", p["ink"]),
            (64, 1292, 464, 302, p["accent2"], "LEARN", "把失败做成方法", p["on_accent"]),
            (552, 1292, 464, 302, p["ink"], "REPEAT", "再进入下一轮循环", p["panel2"]),
        ]
        for index, (x, y, w, h, color, word, note, text_color) in enumerate(panels):
            panel = (
                f'<rect x="{x + 12}" y="{y + 12}" width="{w}" height="{h}" fill="{p["accent3"]}"/>'
                f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}" stroke="{p["ink"]}" stroke-width="5"/>'
                + text(x + 28, y + h - 104, word, 72, text_color, 700, "start", ctx["display"], -1)
                + text(x + 30, y + h - 52, note, 26, text_color, 600)
                + text(x + w - 26, y + 48, f"0{index + 1}", 22, text_color, 700, "end", ctx["mono"])
            )
            parts.append(rise(panel, 0.94 + index * 0.15, 0.74, static, 0, 44))
        parts.append(fade(f'<rect x="64" y="1688" width="390" height="70" fill="{p["ink"]}"/>', 1.72, 0.62, static))
        parts.append(fade(text(88, 1735, f"{totals['valid_top_level_sessions']} SESSIONS  /  {totals['active_days']} ACTIVE DAYS", 22, p["panel2"], 700, "start", ctx["mono"]), 1.8, 0.56, static))
        parts.append(fade(text(1016, 1734, data["title"], 23, p["ink"], 700, "end", ctx["mono"]), 1.88, 0.56, static))
        return "".join(parts)

    if theme == "dossier-desk":
        parts.append(draw_path("M 0 488 C 280 360 510 660 1080 420", 1440, p["accent"], 3, 0.16, 1.1, static, 0.55, "12 10", "butt"))
        parts.append(
            f'<circle cx="1008" cy="416" r="15" fill="{p["accent"]}"/>'
            f'<circle cx="1008" cy="412" r="25" fill="{p["accent"]}" opacity="0.16"/>'
        )
        paper = (
            f'<rect x="112" y="174" width="876" height="1380" rx="5" fill="{p["panel2"]}" stroke="{p["line"]}" stroke-width="2"/>'
            f'<rect x="94" y="190" width="128" height="34" fill="{p["accent3"]}" opacity="0.50"/>'
            f'<circle cx="150" cy="196" r="8" fill="{p["ink"]}" opacity="0.16"/>'
            + text(156, 274, "年度档案  /  CASE 2026", 24, p["accent"], 700, "start", ctx["mono"], 1.4)
            + line(156, 310, 944, 310, 0.34, static, p["ink"], 2)
            + text(154, 446, "AI 使用", 112, p["ink"], 700, "start", ctx["serif"])
            + text(154, 590, "年终总结", 112, p["ink"], 700, "start", ctx["serif"])
            + text(158, 692, "Codex  /  2026.05—12", 29, p["ink2"], 600, "start", ctx["mono"], 1.0)
            + text(158, 858, "717", 144, p["accent"], 700, "start", ctx["serif"], -5)
            + text(524, 854, "次协作", 34, p["ink"], 600)
            + text(158, 1020, "148", 104, p["ink"], 700, "start", ctx["serif"])
            + text(416, 1016, "个工作现场", 30, p["ink2"], 600)
            + text(158, 1106, "年度结论", 24, p["accent2"], 700, "start", ctx["mono"], 1.4)
            + multi_text(158, 1178, ["不是替代判断，", "而是把判断更快地做成证据。"], 42, p["ink"], 600, 1.45, ctx["serif"])
            + line(156, 1320, 942, 1320, 0.74, static, p["line"], 2)
            + text(158, 1382, "STATUS  /  已归档", 22, p["accent"], 700, "start", ctx["mono"], 1.5)
        )
        parts.append(rise(rotate_group(paper, 550, 864, -1.1), 0.24, 0.86, static, 0, 46))
        stamp = (
            f'<g transform="rotate(8 818 388)">'
            f'<rect x="736" y="330" width="164" height="116" fill="none" stroke="{p["accent"]}" stroke-width="8"/>'
            + text(818, 406, "已归档", 42, p["accent"], 700, "middle", ctx["serif"])
            + "</g>"
        )
        parts.append(zoom(stamp, 818, 388, 1.18, 0.88, 0.72, static))
        note = (
            f'<rect x="708" y="1374" width="300" height="202" rx="4" fill="{p["panel2"]}" stroke="{p["line"]}" stroke-width="2"/>'
            f'<rect x="838" y="1355" width="38" height="24" fill="{p["accent3"]}" opacity="0.48"/>'
            + text(742, 1450, "把一年时间，", 34, p["ink"], 600, "start", ctx["serif"])
            + text(742, 1506, "收束成一组项目。", 34, p["ink"], 600, "start", ctx["serif"])
            + text(742, 1550, "LOCAL RECORD", 17, p["muted"], 700, "start", ctx["mono"], 1.2)
        )
        parts.append(rise(f'<g transform="rotate(3.2 858 1474)">{note}</g>', 1.36, 0.8, static, 0, 38))
        parts.append(fade(text(64, 1836, "EVIDENCE OVER OPINION  /  PEOPLE OVER OUTPUT", 18, p["muted"], 600, "start", ctx["mono"], 1.3), 1.92, 0.58, static))
        return "".join(parts)

    # noir-blue cover
    parts.append(rise(text(64, 102, "CODEX  /  ANNUAL REPORT", 24, p["accent"], 700, "start", ctx["mono"], 2), 0.1, 0.7, static, 0, 20))
    parts.append(fade(text(1016, 102, "2026.05 — 2026.12", 22, p["muted"], 500, "end", ctx["mono"]), 0.28, 0.7, static))
    parts.append(line(64, 138, 1016, 138, 0.2, static, p["line"], 2))
    parts.append(zoom(text(54, 570, "2026", 338, p["ink"], 200, "start", ctx["display"], -8), 450, 445, 1.045, 0.3, 1.35, static))
    parts.append(rise(text(66, 770, "Codex", 120, p["ink"], 300, "start", ctx["display"]), 0.72, 0.9, static, 0, 54))
    parts.append(rise(text(66, 896, "年度项目总结", 108, p["ink"], 300, "start", ctx["display"]), 0.88, 0.9, static, 0, 58))
    parts.append(fade(text(68, 988, "把一年时间，收束成一组项目。", 36, p["muted"], 400), 1.12, 0.75, static))
    parts.append(draw_path("M 68 1068 L 476 1068", 408, p["accent"], 5, 1.32, 0.9, static))
    parts.append(fade(text(68, 1136, f"{totals['valid_top_level_sessions']} 次协作", 28, p["ink2"], 500, "start", ctx["mono"]), 1.48, 0.65, static))
    parts.append(fade(text(302, 1136, f"{totals['active_days']} 个工作现场", 28, p["ink2"], 500, "start", ctx["mono"]), 1.58, 0.65, static))
    parts.append(fade(text(64, 1808, "PEOPLE  /  PROCESS  /  PRODUCT", 22, p["muted"], 600, "start", ctx["mono"], 1.8), 1.78, 0.65, static))
    parts.append(fade(text(1016, 1808, "LOCAL RECORD · 12.23", 22, p["muted"], 600, "end", ctx["mono"]), 1.78, 0.65, static))
    return "".join(parts)


def metric_card(ctx, x, y, value, unit, label, note, begin, accent_key="accent", variant=0):
    p = ctx["p"]
    static = ctx["static"]
    theme = ctx["theme"]
    w, h = 454, 390
    top = 68 if theme == "crt-terminal" else 48
    accent = p[accent_key]
    body = card_frame(ctx, x, y, w, h, "panel2", accent_key, variant)
    body += (
        text(x + 32, y + top + 18, label, 27, p["ink2"], 600, "start", ctx["display"])
        + text(x + 30, y + top + 174, str(value), 130, p["ink"], 300 if theme == "noir-blue" else 700, "start", ctx["display"], -5)
        + text(x + 330, y + top + 164, unit, 34, accent, 700, "start", ctx["mono"])
        + line(x + 32, y + top + 208, x + 96, y + top + 208, begin, static, accent, 5)
        + multi_text(x + 32, y + top + 256, wrap_text(note, 38)[:2], 23, p["muted"], 400, 1.45, ctx["display"])
    )
    body = rotate_group(body, x + w / 2, y + h / 2, rotation_for(ctx, variant))
    return rise(body, begin + 0.05, 0.8, static, 0, 34)


def screen_scale(ctx):
    data = ctx["data"]
    totals = data["totals"]
    p = ctx["p"]
    static = ctx["static"]
    theme = ctx["theme"]
    parts = [background_decor(ctx, 6.15)]
    parts.append(section_header(ctx, "SCALE / 年度尺度", "一年，落成四组数字。", "按顶层有效会话与 Codex 回合运行时长统计。", 6.08))

    metrics = [
        (str(totals["valid_top_level_sessions"]), "次", "有效顶层会话", "8 个月 · 日均约 3.2 次", "accent"),
        (str(totals["active_days"]), "天", "有记录的日子", "占记录周期约 68.3%", "accent2"),
        (str(totals["normalized_workspaces"]), "个", "项目 / 工作现场", f"另有 {totals['raw_working_directories']} 个原始工作目录", "accent3"),
        (str(round(totals["codex_turn_runtime_hours"])), "h", "回合运行时长", "包含等待与并行，不等同在线工时", "accent"),
    ]
    positions = [(64, 432), (562, 432), (64, 916), (562, 916)]
    for index, ((value, unit, label, note, accent_key), (x, y)) in enumerate(zip(metrics, positions)):
        parts.append(metric_card(ctx, x, y, value, unit, label, note, 6.64 + index * 0.18, accent_key, index))

    footer = (
        line(64, 1424, 1016, 1424, 7.42, static, p["line"], 2)
        + text(64, 1542, f"{totals['own_or_collaborative_git_repositories']} 个自有 / 协作 Git 仓库", 56, p["ink"], 700 if theme in ("swiss-proof", "kinetic-pop") else 500, "start", ctx["display"])
        + text(66, 1604, f"{totals['workspaces_with_at_least_3_sessions']} 个工作现场形成了 3 次以上的持续会话。", 30, p["muted"], 400)
        + text(66, 1732, f"统计已去除 1 条含 10,233 回合的导入历史；空白会话不计入。有效完成回合：{totals['valid_completed_turns_excluding_imported_outlier']:,}。", 21, p["muted"], 500, "start", ctx["mono"])
    )
    parts.append(rise(footer, 7.36, 0.82, static, 0, 34))
    parts.append(fade(text(1016, 1820, "SCALE  /  DEFINITIONS MATTER", 19, p["muted"], 600, "end", ctx["mono"], 1.2), 7.88, 0.58, static))
    return "".join(parts)


def month_chart(ctx, x, y, w, h, begin):
    data = ctx["data"]["monthly"]
    p = ctx["p"]
    static = ctx["static"]
    theme = ctx["theme"]
    max_sessions = max(item["sessions"] for item in data)
    parts = []

    if theme == "dossier-desk":
        panel = (
            card_frame(ctx, x, y, w, h, "panel2", "accent2", 0)
            + text(x + 34, y + 62, "MONTHLY EVIDENCE STRING", 19, p["accent"], 700, "start", ctx["mono"], 1.2)
        )
        parts.append(rise(panel, begin, 0.78, static, 0, 34))
        left = x + 74
        baseline = y + h - 92
        usable_h = h - 190
        step = (w - 150) / (len(data) - 1)
        points = []
        for index, item in enumerate(data):
            px = left + index * step
            py = baseline - usable_h * (item["sessions"] / max_sessions)
            points.append((px, py))
        path_data = "M " + " L ".join(f"{fmt(px)} {fmt(py)}" for px, py in points)
        path_len = sum(
            math.hypot(points[i + 1][0] - points[i][0], points[i + 1][1] - points[i][1])
            for i in range(len(points) - 1)
        )
        parts.append(draw_path(path_data, path_len, p["accent"], 5, begin + 0.22, 1.18, static, 0.88))
        for index, ((px, py), item) in enumerate(zip(points, data)):
            pin = (
                f'<circle cx="{fmt(px)}" cy="{fmt(py)}" r="13" fill="{p["accent"]}"/>'
                f'<circle cx="{fmt(px - 3)}" cy="{fmt(py - 4)}" r="4" fill="{p["panel2"]}" opacity="0.7"/>'
                + text(px, py - 28, str(item["sessions"]), 23, p["ink"], 700, "middle", ctx["mono"])
                + text(px, y + h - 44, item["month"] + "月", 24, p["ink"], 600, "middle", ctx["serif"])
                + text(px, y + h - 16, f"{item['active_days']}d", 16, p["muted"], 500, "middle", ctx["mono"])
            )
            parts.append(fade(pin, begin + 0.38 + index * 0.07, 0.42, static))
        return "".join(parts)

    baseline = y + h - 92
    start_x = x + 30
    usable_w = w - 80
    step = usable_w / len(data)
    bar_w = step * 0.56
    parts.append(line(x + 22, baseline, x + w - 20, baseline, begin + 0.1, static, p["line"], 3))

    fills = [
        p["accent"],
        p["accent2"],
        p["accent3"],
        p["ink2"],
    ]
    for index, item in enumerate(data):
        value_h = 62 + (h - 250) * item["sessions"] / max_sessions
        bx = start_x + index * step + (step - bar_w) / 2
        if theme == "swiss-proof":
            color = p["accent"] if index >= len(data) - 2 else p["ink"]
            radius = 0
            stroke = None
            stroke_width = 0
        elif theme == "technical-blueprint":
            color = p["accent"]
            radius = 0
            stroke = p["line"]
            stroke_width = 2
        elif theme == "crt-terminal":
            color = p["accent"] if index in (len(data) - 2, len(data) - 1) else p["accent2"]
            radius = 0
            stroke = p["line"]
            stroke_width = 2
        elif theme == "riso-atlas":
            color = fills[index % 3]
            radius = min(22, bar_w / 2)
            stroke = None
            stroke_width = 0
        elif theme == "tactile-soft":
            color = fills[index % 3]
            radius = 24
            stroke = None
            stroke_width = 0
        elif theme == "kinetic-pop":
            color = fills[index % 3]
            radius = 0
            stroke = p["ink"]
            stroke_width = 4
        else:
            color = fills[index % 3]
            radius = 8
            stroke = None
            stroke_width = 0
        parts.append(bar_height(bx, baseline, bar_w, value_h, color, begin + 0.22 + index * 0.09, static, radius, stroke, stroke_width))
        parts.append(fade(text(bx + bar_w / 2, baseline - value_h - 18, str(item["sessions"]), 26, p["ink"], 700, "middle", ctx["mono"]), begin + 0.46 + index * 0.08, 0.42, static))
        parts.append(fade(text(bx + bar_w / 2, baseline + 48, item["month"] + "月", 25, p["ink"], 600, "middle", ctx["display"]), begin + 0.5 + index * 0.08, 0.42, static))
        parts.append(fade(text(bx + bar_w / 2, baseline + 84, f"{item['active_days']} 天", 18, p["muted"], 500, "middle", ctx["mono"]), begin + 0.54 + index * 0.08, 0.4, static))
    return "".join(parts)


def screen_rhythm(ctx):
    data = ctx["data"]
    p = ctx["p"]
    static = ctx["static"]
    theme = ctx["theme"]
    months = data["monthly"]
    peak_sessions = max(item["sessions"] for item in months)
    peak_month = next(item for item in reversed(months) if item["sessions"] == peak_sessions)
    peak_active = max(item["active_days"] for item in months)
    parts = [background_decor(ctx, 12.15)]
    parts.append(section_header(ctx, "RHYTHM / 月度节奏", "节奏逐渐加速。", "会话数按开始时间归入月份；五月与十二月为不完整月份。", 12.08))

    hero_number = text(54, 674, str(peak_sessions), 206, p["ink"], 300 if theme == "noir-blue" else 700, "start", ctx["display"], -8)
    parts.append(zoom(hero_number, 290, 590, 1.035, 12.48, 1.06, static))
    parts.append(rise(text(508, 586, f"{peak_month['month']} 月单月峰值", 36, p["accent"], 700, "start", ctx["display"]), 12.68, 0.74, static, 0, 34))
    parts.append(fade(text(510, 646, f"活跃日峰值 {peak_active} 天；年末仍保持高压创作。", 27, p["muted"], 400), 12.86, 0.62, static))
    parts.append(fade(text(1016, 674, "MAY → DEC", 20, p["muted"], 700, "end", ctx["mono"], 1.3), 12.96, 0.56, static))

    parts.append(rise(month_chart(ctx, 64, 760, 952, 560, 13.02), 13.02, 0.82, static, 0, 34))
    parts.append(line(64, 1380, 1016, 1380, 13.54, static, p["line"], 2))

    insights = [
        ("10 月", "28 个活跃日", "全年最密集的工作月份"),
        ("11—12 月", "176 次 / 月", "平台期，而不是尾声"),
    ]
    for index, (a, b, c) in enumerate(insights):
        x = 64 if index == 0 else 570
        block = (
            text(x, 1486, a, 35, p["accent"], 700, "start", ctx["display"])
            + text(x, 1566, b, 55, p["ink"], 700 if theme in ("swiss-proof", "kinetic-pop") else 500, "start", ctx["display"])
            + text(x + 2, 1624, c, 27, p["muted"], 400)
        )
        parts.append(rise(block, 13.66 + index * 0.16, 0.74, static, 0, 34))
    parts.append(fade(text(1016, 1818, "SESSIONS  /  MONTHLY START TIME", 19, p["muted"], 600, "end", ctx["mono"], 1.2), 14.08, 0.58, static))
    return "".join(parts)


def attention_bars(ctx, x, y, w, begin):
    data = sorted(ctx["data"]["categories"], key=lambda item: -item["sessions"])
    p = ctx["p"]
    static = ctx["static"]
    theme = ctx["theme"]
    max_sessions = data[0]["sessions"]
    parts = []
    label_w = 286
    value_w = 80
    track = w - label_w - value_w - 26
    for index, item in enumerate(data):
        row_y = y + index * 108
        accent = (p["accent"], p["accent2"], p["accent3"])[index % 3]
        if theme == "swiss-proof":
            accent = p["accent"] if index < 3 else p["ink"]
        label = text(x, row_y + 31, item["name"], 29, p["ink"], 600, "start", ctx["display"])
        value = text(x + w - 4, row_y + 31, str(item["sessions"]), 28, accent, 700, "end", ctx["mono"])
        parts.append(fade(label + value, begin + index * 0.065, 0.42, static))
        track_x = x + label_w
        track_y = row_y + 39
        if theme == "technical-blueprint":
            parts.append(line(track_x, track_y, track_x + track, track_y, begin + 0.06 + index * 0.06, static, p["line"], 8))
            parts.append(line(track_x, track_y, track_x + track * item["sessions"] / max_sessions, track_y, begin + 0.12 + index * 0.06, static, accent, 8, "4 4", "square"))
        elif theme == "crt-terminal":
            segments = 28
            fill_count = max(1, round(segments * item["sessions"] / max_sessions))
            segment_gap = track / segments
            for seg in range(fill_count):
                parts.append(fade(f'<rect x="{fmt(track_x + seg * segment_gap)}" y="{track_y - 4}" width="{fmt(max(3, segment_gap - 3))}" height="8" fill="{accent}"/>', begin + 0.08 + seg * 0.012, 0.2, static))
            parts.append(f'<path d="M {fmt(track_x)} {track_y + 17} H {fmt(track_x + track)}" stroke="{p["line"]}" stroke-width="1.5" opacity="0.6"/>')
        elif theme == "dossier-desk":
            parts.append(line(track_x, track_y, track_x + track, track_y, begin + 0.04, static, p["line"], 2))
            end_x = track_x + track * item["sessions"] / max_sessions
            parts.append(draw_path(f"M {track_x} {track_y} L {fmt(end_x)} {track_y}", end_x - track_x, accent, 5, begin + 0.12 + index * 0.06, 0.66, static, 0.9))
            parts.append(f'<circle cx="{fmt(end_x)}" cy="{track_y}" r="9" fill="{accent}"/>')
        else:
            radius = 4 if theme in ("tactile-soft", "riso-atlas") else 0
            parts.append(line(track_x, track_y, track_x + track, track_y, begin + 0.04, static, p["line"], 8 if theme != "kinetic-pop" else 12))
            parts.append(bar_width(track_x, track_y - (4 if theme != "kinetic-pop" else 6), track * item["sessions"] / max_sessions, 8 if theme != "kinetic-pop" else 12, accent, begin + 0.16 + index * 0.07, static, radius))
    return "".join(parts)


def screen_attention(ctx):
    categories = sorted(ctx["data"]["categories"], key=lambda item: -item["sessions"])
    total = sum(item["sessions"] for item in categories)
    product = categories[0]["sessions"]
    p = ctx["p"]
    static = ctx["static"]
    theme = ctx["theme"]
    parts = [background_decor(ctx, 18.15)]
    parts.append(section_header(ctx, "ATTENTION / 时间去向", "时间去了哪里。", "会话数量不是成果数量，但它记录了注意力流向。", 18.08))
    pct = round(product / total * 100)
    parts.append(zoom(text(54, 666, f"{pct}%", 242, p["accent"], 300 if theme == "noir-blue" else 700, "start", ctx["display"], -8), 290, 576, 1.04, 18.46, 1.12, static))
    parts.append(rise(text(68, 818, "流向产品开发", 44, p["ink"], 600, "start", ctx["display"]), 18.68, 0.72, static, 0, 34))
    parts.append(fade(text(70, 876, f"{product} / {total} 次有效会话", 26, p["muted"], 500, "start", ctx["mono"]), 18.84, 0.6, static))
    parts.append(rise(attention_bars(ctx, 64, 936, 952, 19.02), 19.02, 0.78, static, 0, 30))
    parts.append(line(64, 1670, 1016, 1670, 20.0, static, p["line"], 2))
    research = next((item["sessions"] for item in categories if "研究" in item["name"]), 0)
    parts.append(rise(text(64, 1780, f"产品开发 + 研究 / Skill = {round((product + research) / total * 100)}%", 44, p["ink"], 700 if theme in ("swiss-proof", "kinetic-pop") else 500, "start", ctx["display"]), 20.08, 0.76, static, 0, 32))
    parts.append(fade(text(1016, 1840, "PRODUCT  ·  RESEARCH  ·  PRACTICE", 18, p["muted"], 600, "end", ctx["mono"], 1.2), 20.28, 0.56, static))
    return "".join(parts)


def flagship_card(ctx, x, y, item, begin, variant):
    p = ctx["p"]
    static = ctx["static"]
    theme = ctx["theme"]
    w, h = 462, 560
    accent = (p["accent"], p["accent2"], p["accent3"], p["accent"])[variant % 4]
    top = 90 if theme == "crt-terminal" else 58
    display_name = item.get("_display_name") or item.get("name", "…")
    is_masked = bool(item.get("_masked"))
    is_placeholder = bool(item.get("_placeholder"))
    name_size = 27 if units(display_name) > 28 else 29
    body = card_frame(ctx, x, y, w, h, "panel2", ("accent", "accent2", "accent3", "accent")[variant % 4], variant)
    body += (
        text(x + 34, y + top + 16, f"0{variant + 1}", 19, accent, 700, "start", ctx["mono"], 1.1)
        + text(x + 78, y + top + 18, display_name, name_size, p["ink"], 700, "start", ctx["display"])
    )
    if is_placeholder:
        body += (
            text(x + w / 2, y + top + 206, "…", 154, p["muted"], 500, "middle", ctx["display"], -6)
            + text(x + w / 2, y + top + 286, "未列入本次展示范围", 27, p["muted"], 500, "middle", ctx["display"])
            + text(x + w / 2, y + h - 40, "…", 22, p["muted"], 600, "middle", ctx["mono"])
        )
    elif is_masked:
        body += (
            text(x + 34, y + top + 134, item.get("_sessions_display", "…"), 52, p["ink"], 600, "start", ctx["display"], -1)
            + text(x + 34, y + top + 174, "约 · 会话区间", 21, p["muted"], 500)
            + text(x + 34, y + top + 224, item.get("_hours_display", "…"), 43, accent, 600, "start", ctx["display"], -1)
            + text(x + 34, y + top + 262, "约 · 运行时长区间", 21, p["muted"], 500)
            + line(x + 34, y + top + 286, x + 428, y + top + 286, begin, static, p["line"], 2)
            + multi_text(x + 34, y + top + 344, wrap_text(item.get("summary", "部分项目信息已隐藏"), 34)[:2], 23, p["ink2"], 400, 1.56, ctx["display"])
            + text(x + 34, y + h - 40, item.get("period", "…"), 17, p["muted"], 500, "start", ctx["mono"])
        )
    else:
        body += (
            text(x + 34, y + top + 126, str(item["sessions"]), 86, p["ink"], 300 if theme == "noir-blue" else 700, "start", ctx["display"], -4)
            + text(x + 164, y + top + 118, "会话", 22, p["muted"], 500)
            + text(x + 238, y + top + 126, f"{item['hours']:.1f}", 58, accent, 300 if theme == "noir-blue" else 700, "start", ctx["display"], -3)
            + text(x + 408, y + top + 118, "h", 24, accent, 700, "start", ctx["mono"])
            + line(x + 34, y + top + 184, x + 428, y + top + 184, begin, static, p["line"], 2)
            + multi_text(x + 34, y + top + 252, wrap_text(item["summary"], 34)[:3], 24, p["ink2"], 400, 1.62, ctx["display"])
            + text(x + 34, y + h - 40, item["period"], 17, p["muted"], 500, "start", ctx["mono"])
        )
    body = rotate_group(body, x + w / 2, y + h / 2, rotation_for(ctx, variant))
    return rise(body, begin + 0.04, 0.84, static, 0, 42)


def screen_projects(ctx):
    visibility = ctx["data"].get("_visibility", {})
    source_lines = list(ctx["data"]["flagship_lines"][:4])
    total_sessions = sum(item.get("sessions", 0) for item in source_lines)
    total_hours = sum(item.get("hours", 0) for item in source_lines)
    lines = list(source_lines)
    while len(lines) < 4:
        lines.append(
            {
                "name": "…",
                "_display_name": "…",
                "_masked": True,
                "_placeholder": True,
                "summary": "未列入本次展示范围",
                "period": "…",
            }
        )
    p = ctx["p"]
    static = ctx["static"]
    theme = ctx["theme"]
    restricted = bool(visibility.get("has_restricted"))
    parts = [background_decor(ctx, 24.15)]
    title = "核心项目。" if restricted else "四个核心项目。"
    subtitle = (
        "部分项目仅展示描述或指标区间；明确隐藏的内容不进入公开稿。"
        if restricted
        else f"{total_sessions} 次会话 · {total_hours:.1f} 小时，持续回来才形成真正主线。"
    )
    parts.append(section_header(ctx, "CORE PROJECTS / 核心项目", title, subtitle, 24.08))
    positions = [(64, 416), (554, 416), (64, 1026), (554, 1026)]
    for index, (item, (x, y)) in enumerate(zip(lines, positions)):
        parts.append(flagship_card(ctx, x, y, item, 24.66 + index * 0.16, index))
    parts.append(line(64, 1688, 1016, 1688, 25.72, static, p["line"], 2))
    parts.append(rise(text(64, 1796, "持续回来、不断加码，才形成真正的主线。", 42, p["ink"], 700 if theme in ("swiss-proof", "kinetic-pop") else 500, "start", ctx["display"]), 25.82, 0.76, static, 0, 32))
    footer = "RESTRICTED VIEW  /  REDACTED" if restricted else f"TOP 4  /  {total_hours:.1f} HOURS"
    parts.append(fade(text(1016, 1842, footer, 18, p["muted"], 700, "end", ctx["mono"], 1.2), 26.02, 0.56, static))
    return "".join(parts)


def product_item(ctx, number, name, x, y, begin, variant):
    p = ctx["p"]
    static = ctx["static"]
    theme = ctx["theme"]
    accent = (p["accent"], p["accent2"], p["accent3"])[variant % 3]
    if theme == "swiss-proof":
        safe_name = truncate_units(name, 20)
        body = (
            f'<rect x="{x}" y="{y}" width="454" height="188" fill="{p["panel2"]}" stroke="{p["ink"]}" stroke-width="2"/>'
            + text(x + 26, y + 58, f"{number:02d}", 28, accent, 700, "start", ctx["mono"])
            + text(x + 26, y + 128, safe_name, 32 if units(safe_name) <= 20 else 28, p["ink"], 700, "start", ctx["display"])
            + f'<rect x="{x}" y="{y}" width="92" height="12" fill="{accent}"/>'
        )
    elif theme == "tactile-soft":
        safe_name = truncate_units(name, 18)
        body = (
            f'<rect x="{x + 12}" y="{y + 14}" width="442" height="176" rx="38" fill="{p["line"]}" opacity="0.42"/>'
            f'<rect x="{x}" y="{y}" width="442" height="176" rx="38" fill="{p["panel2"]}"/>'
            + text(x + 30, y + 62, f"{number:02d}", 26, accent, 700, "start", ctx["mono"])
            + text(x + 30, y + 130, safe_name, 30, p["ink"], 700, "start", ctx["display"])
            + f'<circle cx="{x + 398}" cy="{y + 52}" r="18" fill="{accent}" opacity="0.82"/>'
        )
    elif theme == "dossier-desk":
        safe_name = truncate_units(name, 20)
        body = card_frame(ctx, x, y, 446, 176, "panel2", "accent2", variant)
        body += text(x + 28, y + 57, f"证据 {number:02d}", 18, accent, 700, "start", ctx["mono"], 1.1) + text(x + 28, y + 125, safe_name, 29, p["ink"], 700, "start", ctx["serif"])
    elif theme == "kinetic-pop":
        safe_name = truncate_units(name, 20)
        body = (
            f'<rect x="{x + 12}" y="{y + 12}" width="442" height="176" fill="{p["ink"]}"/>'
            f'<rect x="{x}" y="{y}" width="442" height="176" fill="{p["panel2"]}" stroke="{p["ink"]}" stroke-width="4"/>'
            + text(x + 26, y + 58, f"{number:02d}", 27, accent, 700, "start", ctx["mono"])
            + text(x + 26, y + 128, safe_name, 30, p["ink"], 700, "start", ctx["display"])
            + f'<rect x="{x + 370}" y="{y + 24}" width="48" height="48" fill="{accent}"/>'
        )
    elif theme == "technical-blueprint":
        safe_name = truncate_units(name, 22)
        body = card_frame(ctx, x, y, 446, 176, "panel2", "accent", variant)
        body += text(x + 26, y + 52, f"ITEM {number:02d}", 18, accent, 700, "start", ctx["mono"]) + text(x + 26, y + 122, safe_name, 29, p["ink"], 600, "start", ctx["display"])
    elif theme == "crt-terminal":
        safe_name = truncate_units(name, 16)
        body = card_frame(ctx, x, y, 446, 176, "panel2", ["accent", "accent2", "accent3"][variant % 3], variant)
        body += text(x + 28, y + 88, f"<{number:02d}>", 22, accent, 700, "start", ctx["mono"]) + text(x + 100, y + 88, safe_name, 27, p["ink"], 700, "start", ctx["mono"])
    else:
        safe_name = truncate_units(name, 20)
        body = card_frame(ctx, x, y, 446, 176, "panel2", ["accent", "accent2", "accent3"][variant % 3], variant)
        body += text(x + 28, y + 55, f"{number:02d}", 25, accent, 700, "start", ctx["mono"]) + text(x + 28, y + 124, safe_name, 29, p["ink"], 600, "start", ctx["display"])
    body = rotate_group(body, x + 223, y + 88, rotation_for(ctx, variant))
    return rise(body, begin, 0.62, static, 0, 30)


def screen_products(ctx):
    products = list(ctx["data"]["project_atlas"]["产品与应用"])
    visibility = ctx["data"].get("_visibility", {})
    original_count = visibility.get("atlas_counts", {}).get("产品与应用", {}).get("original", len(products))
    slots = products[:8]
    missing_slots = min(8, original_count) - len(slots)
    if missing_slots > 0:
        slots.extend(["…"] * missing_slots)
    if not slots:
        slots = ["…"]
    p = ctx["p"]
    static = ctx["static"]
    theme = ctx["theme"]
    parts = [background_decor(ctx, 30.15)]
    subtitle = (
        "公开稿仅展示允许列出的产品方向；其余以省略方式保留。"
        if visibility.get("has_restricted")
        else "先看 8 个最核心的产品方向，其余统一归入年度记录。"
    )
    parts.append(section_header(ctx, "INDEX I / PRODUCTS", "产品与应用。", subtitle, 30.08))
    for index, name in enumerate(slots[:8]):
        col = index % 2
        row = index // 2
        x = 64 if col == 0 else 570
        y = 430 + row * 232
        parts.append(product_item(ctx, index + 1, name, x, y, 30.62 + index * 0.085, index))
    parts.append(line(64, 1400, 1016, 1400, 31.42, static, p["line"], 2))
    parts.append(rise(text(64, 1520, "+ 还有更多项目…", 52, p["accent"], 700 if theme in ("swiss-proof", "kinetic-pop") else 500, "start", ctx["display"]), 31.54, 0.76, static, 0, 34))
    parts.append(fade(text(66, 1582, "核心项目决定方向，更多项目补足宽度。", 29, p["muted"], 400), 31.72, 0.58, static))
    parts.append(rise(text(64, 1750, "从语音穿戴，到图像、社媒与个人工具。", 44, p["ink"], 700 if theme in ("swiss-proof", "kinetic-pop") else 500, "start", ctx["display"]), 31.84, 0.74, static, 0, 32))
    parts.append(fade(text(1016, 1830, "PRODUCT & APPLICATION", 18, p["muted"], 600, "end", ctx["mono"], 1.2), 32.02, 0.56, static))
    return "".join(parts)


def more_group_card(ctx, x, y, title, label, items, begin, variant, height=360):
    p = ctx["p"]
    static = ctx["static"]
    theme = ctx["theme"]
    accent = (p["accent"], p["accent2"], p["accent3"])[variant % 3]
    body = card_frame(ctx, x, y, 952, height, "panel2", ("accent", "accent2", "accent3")[variant % 3], variant)
    top = 86 if theme == "crt-terminal" else 52
    body += (
        text(x + 34, y + top + 2, label, 19, accent, 700, "start", ctx["mono"], 1.3)
        + text(x + 34, y + top + 58, title, 40, p["ink"], 700, "start", ctx["display"])
        + line(x + 34, y + top + 88, x + 918, y + top + 88, begin, static, p["line"], 2)
    )
    if theme == "riso-atlas":
        item_text = "  ·  ".join(items) if items else "…"
        lines = wrap_text(item_text, 66)[:3]
        body += multi_text(x + 34, y + top + 154, lines, 28, p["ink2"], 500, 1.6, ctx["serif"])
    elif theme == "crt-terminal":
        visible_items = items[:4] or ["…"]
        for index, item in enumerate(visible_items):
            safe_item = truncate_units(item, 15)
            body += text(x + 34 + (index % 2) * 430, y + top + 148 + (index // 2) * 72, f"> {safe_item}", 25, p["ink2"], 600, "start", ctx["mono"])
    else:
        visible_items = items[:6] or ["…"]
        for index, item in enumerate(visible_items):
            col = index % 2
            row = index // 2
            px = x + 34 + col * 438
            py = y + top + 148 + row * 68
            safe_item = truncate_units(item, 24)
            size = 27 if units(safe_item) <= 22 else 23
            body += (
                f'<circle cx="{px - 2}" cy="{py - 9}" r="5" fill="{accent}"/>'
                + text(px + 18, py, safe_item, size, p["ink2"], 500, "start", ctx["display"])
            )
    body = rotate_group(body, x + 476, y + height / 2, rotation_for(ctx, variant))
    return rise(body, begin, 0.76, static, 0, 36)


def screen_more(ctx):
    atlas = ctx["data"]["project_atlas"]
    p = ctx["p"]
    static = ctx["static"]
    theme = ctx["theme"]
    parts = [background_decor(ctx, 36.15)]
    parts.append(section_header(ctx, "INDEX II / TOOLS & PLAY", "AI、内容与实验。", "只展示最具代表性的方向，更多内容留给索引。", 36.08))
    groups = [
        ("AI · Skill · Agent", "AGENT", atlas["AI · Skill · Agent"], 420),
        ("内容与品牌", "CONTENT", atlas.get("内容与品牌") or atlas.get("内容") or [], 816),
        ("游戏 · 3D · 实验", "PLAY", atlas["游戏 · 3D · 实验"], 1212),
    ]
    for index, (title, label, items, y) in enumerate(groups):
        atlas_key = ("AI · Skill · Agent", "内容与品牌", "游戏 · 3D · 实验")[index]
        original_count = ctx["data"].get("_visibility", {}).get("atlas_counts", {}).get(atlas_key, {}).get("original", len(items))
        display_items = list(items)
        if len(display_items) < original_count:
            display_items.append("…")
        parts.append(more_group_card(ctx, 64, y, title, label, display_items, 36.54 + index * 0.18, index, 356))
    parts.append(line(64, 1714, 1016, 1714, 37.28, static, p["line"], 2))
    parts.append(fade(text(66, 1812, "省略号背后，是完整保留的年度工作记录。", 28, p["muted"], 400), 37.38, 0.6, static))
    parts.append(fade(text(1016, 1848, "TOOLS  ·  STORIES  ·  PLAY", 18, p["muted"], 600, "end", ctx["mono"], 1.2), 37.46, 0.56, static))
    return "".join(parts)


def closing_promise_rows(ctx, x, y, begin):
    p = ctx["p"]
    static = ctx["static"]
    items = [
        ("01", "继续记录", "让数字保留证据"),
        ("02", "继续拆解", "让过程可以被理解"),
        ("03", "继续交付", "让想到变成做到"),
    ]
    parts = []
    for index, (number, title, note) in enumerate(items):
        row_y = y + index * 116
        body = (
            f'<rect x="{x}" y="{row_y - 42}" width="44" height="44" fill="{p["accent"]}"/>'
            + text(x + 22, row_y - 10, number, 18, p["on_accent"], 700, "middle", ctx["mono"])
            + text(x + 68, row_y, title, 36, p["ink"], 700, "start", ctx["display"])
            + text(x + 264, row_y, note, 27, p["muted"], 400, "start", ctx["display"])
        )
        parts.append(fade(body, begin + index * 0.08, 0.52, static))
    return "".join(parts)


def screen_closing(ctx):
    data = ctx["data"]
    totals = data["totals"]
    p = ctx["p"]
    static = ctx["static"]
    theme = ctx["theme"]
    parts = [background_decor(ctx, 42.15)]

    if theme == "swiss-proof":
        parts.append(eyebrow(ctx, "LOOKING AHEAD / 2027", 64, 108, 42.08))
        parts.append(fade(text(918, 108, "KEEP THE RECORD OPEN", 20, p["muted"], 700, "end", ctx["mono"], 1.2), 42.18, 0.55, static))
        parts.append(rise(text(58, 388, "2026  →  2027", 72, p["accent"], 700, "start", ctx["mono"], 1.4), 42.24, 0.78, static, 0, 38))
        parts.append(rise(text(54, 610, "继续，", 152, p["ink"], 700, "start", ctx["display"], -2), 42.42, 0.84, static, 0, 54))
        parts.append(rise(text(54, 760, "把想法做成作品。", 112, p["ink"], 700, "start", ctx["display"]), 42.58, 0.84, static, 0, 56))
        parts.append(line(64, 842, 684, 842, 42.82, static, p["ink"], 8))
        parts.append(rise(closing_promise_rows(ctx, 64, 1000, 43.02), 43.02, 0.78, static, 0, 36))
        parts.append(line(64, 1324, 1016, 1324, 43.36, static, p["line"], 2))
        parts.append(rise(text(64, 1448, "Codex 没有替我做决定。", 48, p["ink"], 700, "start", ctx["display"]), 43.48, 0.74, static, 0, 34))
        parts.append(rise(text(64, 1524, "它把“想到了”，缩短成“做出来了”。", 45, p["ink2"], 500, "start", ctx["display"]), 43.62, 0.76, static, 0, 36))
        parts.append(fade(text(66, 1640, f"2026 / {totals['valid_top_level_sessions']} 次提问之后，继续把想法做成作品。", 26, p["muted"], 600, "start", ctx["mono"]), 43.88, 0.6, static))
        parts.append(rise(f'<rect x="64" y="1704" width="952" height="104" fill="{p["ink"]}"/>', 44.02, 0.76, static, 0, 32))
        parts.append(fade(text(98, 1770, "PEOPLE  /  PROCESS  /  PRODUCT", 21, p["panel2"], 700, "start", ctx["mono"], 1.5), 44.16, 0.56, static))
        parts.append(fade(text(984, 1770, "FILE REMAINS OPEN  ·  12.23", 19, p["accent"], 700, "end", ctx["mono"], 1.2), 44.16, 0.56, static))
        return "".join(parts)

    if theme == "technical-blueprint":
        parts.append(eyebrow(ctx, "NEXT SYSTEM / 2027", 64, 108, 42.08))
        parts.append(rise(text(64, 292, "继续，把记录变成能力。", 86, p["ink"], 700, "start", ctx["display"]), 42.24, 0.82, static, 0, 42))
        parts.append(fade(text(66, 360, "2026 的数据已经封存；下一年的系统仍保持可编辑。", 30, p["muted"], 400), 42.46, 0.62, static))
        node_a = (
            f'<rect x="102" y="620" width="280" height="250" fill="{p["panel2"]}" stroke="{p["line"]}" stroke-width="2"/>'
            + text(130, 674, "INPUT / 2026", 19, p["accent2"], 700, "start", ctx["mono"], 1.2)
            + text(130, 776, str(totals["valid_top_level_sessions"]), 104, p["ink"], 700, "start", ctx["display"], -3)
            + text(132, 828, "条本地工作记录", 26, p["ink2"], 500)
        )
        node_b = (
            f'<rect x="684" y="820" width="286" height="250" fill="{p["panel"]}" stroke="{p["line"]}" stroke-width="2"/>'
            + text(712, 874, "NEXT / 2027", 19, p["accent"], 700, "start", ctx["mono"], 1.2)
            + text(710, 984, "OPEN", 92, p["ink"], 700, "start", ctx["display"], -3)
            + text(712, 1034, "把经验继续编译成作品", 25, p["ink2"], 500)
        )
        parts.append(rise(node_a, 42.68, 0.78, static, 0, 38))
        parts.append(rise(node_b, 42.92, 0.78, static, 0, 38))
        parts.append(draw_path("M 382 746 C 530 746 520 946 684 946", 720, p["accent"], 5, 42.78, 1.18, static, 0.86, "14 12", "butt"))
        parts.append(f'<circle cx="382" cy="746" r="12" fill="{p["accent2"]}"/><circle cx="684" cy="946" r="12" fill="{p["accent"]}"/>')
        parts.append(rise(rotate_group(
            f'<rect x="64" y="1232" width="952" height="310" fill="{p["panel2"]}" stroke="{p["ink"]}" stroke-width="2"/>'
            + text(98, 1302, "EDITORIAL CONCLUSION", 20, p["accent2"], 700, "start", ctx["mono"], 1.4)
            + text(98, 1418, "Codex 没有替我做决定。", 50, p["ink"], 700, "start", ctx["display"])
            + text(98, 1490, "它把“想到了”，缩短成“做出来了”。", 45, p["ink2"], 500, "start", ctx["display"]),
            540, 1386, -0.7,
        ), 43.28, 0.8, static, 0, 36))
        parts.append(fade(text(64, 1776, "NEXT ITERATION  /  KEEP EVIDENCE  /  KEEP SHIPPING", 18, p["muted"], 600, "start", ctx["mono"], 1.2), 43.84, 0.56, static))
        return "".join(parts)

    if theme == "crt-terminal":
        parts.append(eyebrow(ctx, "END OF YEAR / NEXT COMMAND", 64, 108, 42.08))
        win = (
            f'<rect x="78" y="240" width="924" height="880" rx="22" fill="{p["panel"]}" stroke="{p["accent2"]}" stroke-width="3"/>'
            f'<path d="M 78 310 H 1002" stroke="{p["line"]}" stroke-width="2"/>'
            f'<circle cx="112" cy="275" r="7" fill="{p["accent"]}"/><circle cx="140" cy="275" r="7" fill="{p["accent2"]}"/><circle cx="168" cy="275" r="7" fill="{p["accent3"]}"/>'
            + text(128, 394, "> save 2026 --as experience", 31, p["accent2"], 700, "start", ctx["mono"])
            + text(128, 458, f"saved 717 sessions / {totals['active_days']} active days", 24, p["muted"], 600, "start", ctx["mono"])
            + text(128, 542, "> next --year 2027", 31, p["accent"], 700, "start", ctx["mono"])
            + text(126, 730, "KEEP", 142, p["ink"], 700, "start", ctx["mono"], -4)
            + text(126, 866, "BUILDING_", 112, p["accent2"], 700, "start", ctx["mono"], -2)
            + text(128, 1016, "STATUS: READY", 28, p["accent3"], 700, "start", ctx["mono"], 1.2)
        )
        parts.append(rise(win, 42.26, 0.82, static, 0, 44))
        parts.append(f'<rect x="930" y="980" width="16" height="42" fill="{p["accent2"]}">'
                     + ('' if static else f'<animate attributeName="opacity" values="1;0;1" begin="43.02s" dur="1.2s" repeatCount="indefinite"/>')
                     + "</rect>")
        parts.append(rise(text(64, 1328, "2026  →  2027", 76, p["accent"], 700, "start", ctx["mono"], 1.2), 43.1, 0.76, static, 0, 34))
        parts.append(rise(text(64, 1474, "继续，", 116, p["ink"], 700, "start", ctx["mono"]), 43.24, 0.78, static, 0, 42))
        parts.append(rise(text(64, 1602, "把想法做成作品。", 104, p["ink"], 700, "start", ctx["mono"]), 43.36, 0.78, static, 0, 44))
        parts.append(fade(text(66, 1736, "Codex 没有替我做决定。它只缩短了从“想到”到“做到”的距离。", 25, p["muted"], 600, "start", ctx["mono"]), 43.66, 0.58, static))
        parts.append(fade(text(64, 1832, "[EOF]  /  RECORD REMAINS LOCAL", 18, p["muted"], 600, "start", ctx["mono"], 1.2), 43.82, 0.56, static))
        return "".join(parts)

    if theme == "riso-atlas":
        parts.append(eyebrow(ctx, "TOMORROW / FIELD NOTE 08", 64, 108, 42.08))
        parts.append(rise(text(64, 300, "让系统继续生长。", 96, p["ink"], 700, "start", ctx["serif"]), 42.24, 0.82, static, 0, 42))
        parts.append(fade(text(66, 372, "2026 的种子已经落地；2027 只负责让它长出新的分支。", 30, p["ink2"], 400, "start", ctx["serif"]), 42.46, 0.62, static))
        parts.append(f'<circle cx="690" cy="1060" r="346" fill="{p["accent3"]}" opacity="0.18"/>')
        parts.append(f'<circle cx="650" cy="1098" r="278" fill="{p["accent2"]}" opacity="0.14"/>')
        parts.append(draw_path("M 350 1418 C 480 1308 810 1320 986 1408", 760, p["accent"], 18, 42.68, 1.16, static, 0.82))
        parts.append(draw_path("M 522 1510 C 490 1260 664 844 812 690", 1120, p["accent2"], 18, 42.82, 1.2, static, 0.84))
        parts.append(rise(text(610, 998, "2027", 156, p["ink"], 700, "middle", ctx["serif"]), 42.92, 0.78, static, 0, 40))
        parts.append(fade(text(610, 1068, "OPEN FIELD", 25, p["accent2"], 700, "middle", ctx["mono"], 1.4), 43.1, 0.58, static))
        parts.append(halftone_dots(84, 1240, 5, 10, 16, 2.5, p["accent"], 0.22))
        parts.append(rise(text(64, 1460, "继续，", 112, p["ink"], 700, "start", ctx["serif"]), 43.2, 0.8, static, 0, 42))
        parts.append(rise(text(64, 1594, "把想法做成作品。", 104, p["ink"], 700, "start", ctx["serif"]), 43.34, 0.8, static, 0, 44))
        parts.append(rise(rotate_group(
            f'<rect x="64" y="1640" width="952" height="132" rx="24" fill="{p["panel2"]}" stroke="{p["line"]}" stroke-width="3"/>'
            + text(98, 1714, "Codex 没有替我做决定。它把“想到了”，缩短成“做出来了”。", 31, p["ink"], 600, "start", ctx["serif"]),
            540, 1706, -0.8,
        ), 43.68, 0.78, static, 0, 34))
        parts.append(fade(text(64, 1840, f"{totals['valid_top_level_sessions']} SESSIONS  /  148 SITES  /  ONE CONTINUING PRACTICE", 17, p["muted"], 600, "start", ctx["mono"], 1.2), 43.92, 0.55, static))
        return "".join(parts)

    if theme == "tactile-soft":
        parts.append(eyebrow(ctx, "NEXT / 2027", 64, 108, 42.08))
        parts.append(rise(text(64, 310, "继续，", 122, p["ink"], 700, "start", ctx["display"]), 42.24, 0.82, static, 0, 46))
        parts.append(rise(text(64, 450, "把想法做成作品。", 110, p["ink"], 700, "start", ctx["display"]), 42.38, 0.82, static, 0, 48))
        parts.append(fade(text(68, 534, "2026  →  2027", 34, p["accent"], 700, "start", ctx["mono"], 1.2), 42.62, 0.62, static))
        parts.append(f'<ellipse cx="670" cy="1444" rx="330" ry="72" fill="{p["line"]}" opacity="0.34"/>')
        shape = (
            f'<polygon points="420,760 826,618 980,854 572,1008" fill="{p["accent2"]}"/>'
            f'<polygon points="420,760 572,1008 572,1320 420,1072" fill="#246FD1"/>'
            f'<polygon points="572,1008 980,854 980,1168 572,1320" fill="#7CAEFF"/>'
            f'<polygon points="510,790 822,682 888,790 576,904" fill="#FFFFFF" opacity="0.16"/>'
        )
        parts.append(rise(shape, 42.72, 0.88, static, 0, 46))
        parts.append(fade(text(698, 914, "2027", 116, "#FFFFFF", 700, "middle", ctx["display"], -4), 42.98, 0.68, static))
        parts.append(fade(f'<rect x="112" y="1180" width="242" height="64" rx="32" fill="{p["panel2"]}" stroke="{p["line"]}" stroke-width="2"/>', 43.0, 0.64, static))
        parts.append(fade(text(233, 1222, "继续记录", 24, p["ink"], 700, "middle", ctx["display"]), 43.08, 0.56, static))
        parts.append(fade(f'<rect x="118" y="1260" width="242" height="64" rx="32" fill="{p["accent"]}"/>', 43.1, 0.64, static))
        parts.append(fade(text(239, 1302, "继续交付", 24, p["on_accent"], 700, "middle", ctx["display"]), 43.18, 0.56, static))
        parts.append(rise(text(64, 1528, "Codex 没有替我做决定。", 47, p["ink"], 700, "start", ctx["display"]), 43.26, 0.76, static, 0, 36))
        parts.append(rise(text(64, 1608, "它把“想到了”，缩短成“做出来了”。", 45, p["ink2"], 500, "start", ctx["display"]), 43.4, 0.76, static, 0, 36))
        parts.append(fade(text(64, 1796, "NEXT BLOCK: 2027 / STILL EDITABLE", 18, p["muted"], 600, "start", ctx["mono"], 1.2), 43.82, 0.56, static))
        return "".join(parts)

    if theme == "kinetic-pop":
        parts.append(eyebrow(ctx, "CHAPTER NEXT / 2027", 58, 150, 42.08))
        parts.append(zoom(text(30, 450, "2027", 280, p["ink"], 700, "start", ctx["display"], -10), 350, 360, 1.035, 42.22, 1.08, static))
        parts.append(rise(text(54, 640, "KEEP", 136, p["ink"], 700, "start", ctx["display"], -4), 42.46, 0.76, static, 0, 44))
        parts.append(rise(text(54, 772, "BUILDING.", 116, p["accent"], 700, "start", ctx["display"], -3), 42.58, 0.76, static, 0, 46))
        parts.append(rise(f'<rect x="64" y="858" width="952" height="348" fill="{p["ink"]}"/>', 42.78, 0.78, static, 0, 38))
        parts.append(fade(text(104, 934, "The year was not a destination.", 26, p["accent"], 700, "start", ctx["mono"], 1.1), 42.92, 0.56, static))
        parts.append(fade(text(104, 1058, "继续，把想法做成作品。", 66, p["panel2"], 700, "start", ctx["display"]), 43.0, 0.72, static))
        parts.append(fade(text(106, 1142, f"{totals['valid_top_level_sessions']} 次提问之后，下一轮继续。", 28, p["panel2"], 500), 43.14, 0.58, static))
        panels = [(64, 1286, "LEARN", p["accent2"]), (316, 1286, "SHIP", p["accent"]), (568, 1286, "REPEAT", p["panel2"])]
        for index, (x, y, word, color) in enumerate(panels):
            box = (
                f'<rect x="{x + 12}" y="{y + 12}" width="224" height="192" fill="{p["ink"]}"/>'
                f'<rect x="{x}" y="{y}" width="224" height="192" fill="{color}" stroke="{p["ink"]}" stroke-width="5"/>'
                + text(x + 112, y + 116, word, 40, p["ink"] if index == 2 else "#FFFFFF", 700, "middle", ctx["display"])
            )
            parts.append(rise(box, 43.24 + index * 0.1, 0.68, static, 0, 36))
        parts.append(rise(text(64, 1632, "Codex 没有替我做决定。", 47, p["ink"], 700, "start", ctx["display"]), 43.5, 0.74, static, 0, 34))
        parts.append(rise(text(64, 1712, "它把“想到了”，缩短成“做出来了”。", 45, p["ink"], 500, "start", ctx["display"]), 43.4, 0.76, static, 0, 36))
        parts.append(fade(text(1016, 1818, "END  /  NOT END", 22, p["ink"], 700, "end", ctx["mono"], 1.4), 43.86, 0.56, static))
        return "".join(parts)

    if theme == "dossier-desk":
        parts.append(eyebrow(ctx, "NEXT FILE / 2027", 64, 108, 42.08))
        parts.append(draw_path("M 0 460 C 260 310 450 650 1080 420", 1420, p["accent"], 3, 42.16, 1.12, static, 0.52, "12 10", "butt"))
        parts.append(f'<circle cx="1008" cy="418" r="14" fill="{p["accent"]}"/><circle cx="1002" cy="412" r="24" fill="{p["accent"]}" opacity="0.16"/>')
        card = (
            f'<rect x="124" y="232" width="832" height="1262" rx="5" fill="{p["panel2"]}" stroke="{p["line"]}" stroke-width="2"/>'
            f'<rect x="102" y="248" width="138" height="34" fill="{p["accent3"]}" opacity="0.50"/>'
            + text(168, 332, "次年卷宗  /  CASE 2027", 24, p["accent2"], 700, "start", ctx["mono"], 1.3)
            + line(166, 370, 914, 370, 42.38, static, p["ink"], 2)
            + text(164, 548, "继续，", 118, p["ink"], 700, "start", ctx["serif"])
            + text(164, 686, "把想法做成作品。", 96, p["ink"], 700, "start", ctx["serif"])
            + text(168, 812, "Codex 没有替我做决定。", 43, p["ink2"], 600, "start", ctx["serif"])
            + text(168, 876, "它把“想到了”，缩短成“做出来了”。", 40, p["ink2"], 500, "start", ctx["serif"])
            + line(166, 1000, 914, 1000, 42.72, static, p["line"], 2)
            + text(168, 1066, "OPEN QUESTIONS", 22, p["accent2"], 700, "start", ctx["mono"], 1.4)
            + text(168, 1144, "01  哪些工作真正留下了作品？", 31, p["ink"], 600, "start", ctx["serif"])
            + text(168, 1206, "02  哪些步骤可以交还给 Agent？", 31, p["ink"], 600, "start", ctx["serif"])
            + text(168, 1268, "03  哪些判断必须继续由人完成？", 31, p["ink"], 600, "start", ctx["serif"])
            + text(168, 1408, "STATUS  /  待续", 28, p["accent"], 700, "start", ctx["mono"], 1.5)
        )
        parts.append(rise(rotate_group(card, 540, 850, -0.8), 42.24, 0.84, static, 0, 46))
        stamp = (
            f'<g transform="rotate(-7 802 492)">'
            f'<rect x="722" y="438" width="160" height="108" fill="none" stroke="{p["accent"]}" stroke-width="7"/>'
            + text(802, 508, "待续", 42, p["accent"], 700, "middle", ctx["serif"])
            + "</g>"
        )
        parts.append(zoom(stamp, 802, 492, 1.14, 42.86, 0.7, static))
        parts.append(rise(f'<g transform="rotate(3.4 832 1432)">'
                          f'<rect x="690" y="1338" width="286" height="190" rx="4" fill="{p["panel2"]}" stroke="{p["line"]}" stroke-width="2"/>'
                          + text(722, 1404, "保留证据。", 34, p["ink"], 700, "start", ctx["serif"])
                          + text(722, 1458, "保持好奇。", 34, p["ink"], 700, "start", ctx["serif"])
                          + text(722, 1508, "继续交付。", 29, p["accent"], 700, "start", ctx["serif"])
                          + "</g>", 43.18, 0.8, static, 0, 38))
        parts.append(fade(text(64, 1812, "THE FILE DOES NOT CLOSE  /  IT CONTINUES", 18, p["muted"], 600, "start", ctx["mono"], 1.2), 43.72, 0.56, static))
        return "".join(parts)

    # noir-blue closing
    parts.append(rise(text(64, 108, "07  /  LOOKING AHEAD", 24, p["accent"], 700, "start", ctx["mono"], 2), 42.1, 0.65, static, 0, 20))
    parts.append(rise(text(64, 270, "2026  →  2027", 74, p["accent"], 300, "start", ctx["display"], 2), 42.25, 0.84, static, 0, 40))
    parts.append(rise(text(64, 472, "继续，", 132, p["ink"], 300, "start", ctx["display"]), 42.46, 0.86, static, 0, 58))
    parts.append(rise(text(64, 624, "把想法做成作品。", 116, p["ink"], 300, "start", ctx["display"]), 42.64, 0.88, static, 0, 62))
    parts.append(draw_path("M 64 716 L 650 716", 586, p["accent"], 5, 42.88, 0.95, static))
    parts.append(rise(text(64, 900, "Codex 没有替我做决定。", 50, p["ink"], 400), 43.22, 0.78, static, 0, 38))
    parts.append(rise(text(64, 975, "它把“想到了”，缩短成“做出来了”。", 46, p["ink2"], 400), 43.4, 0.8, static, 0, 40))
    parts.append(fade(text(66, 1112, f"2026 / {totals['valid_top_level_sessions']} 次提问之后，继续把想法做成作品。", 27, p["muted"], 500, "start", ctx["mono"]), 43.78, 0.7, static))
    parts.append(line(64, 1682, 1016, 1682, 44.0, static, p["line"], 2))
    parts.append(fade(text(64, 1780, "PEOPLE  /  PROCESS  /  PRODUCT", 20, p["muted"], 600, "start", ctx["mono"], 1.6), 44.12, 0.65, static))
    parts.append(fade(text(1016, 1780, "SNAPSHOT · 2026.12.23", 20, p["muted"], 600, "end", ctx["mono"]), 44.12, 0.65, static))
    return "".join(parts)


SCREEN_RENDERERS = [
    screen_cover,
    screen_scale,
    screen_rhythm,
    screen_attention,
    screen_projects,
    screen_products,
    screen_more,
    screen_closing,
]


def build_long_svg(theme: str, data: dict, static: bool = False) -> str:
    screens = []
    for index, renderer in enumerate(SCREEN_RENDERERS):
        ctx = context(theme, index, static)
        ctx["data"] = data
        screens.append((SCREEN * index, renderer(ctx)))
    height = SCREEN * len(screens)
    cover = theme_palette(theme, 0)
    content = "".join(f'<g transform="translate(0 {offset})">{screen}</g>' for offset, screen in screens)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {height}" '
        f'style="display:block;width:100%;line-height:0;">'
        f'<rect width="{WIDTH}" height="{height}" fill="{cover["bg"]}"/>{content}</svg>'
    )


def build_cover_svg(theme: str, data: dict) -> str:
    ctx = context(theme, 0, True)
    ctx["data"] = data
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {SCREEN}" '
        f'style="display:block;width:100%;height:100%;">'
        f"{screen_cover(ctx)}</svg>"
    )


def build_canvas(theme: str, screen_count: int = 8) -> str:
    previous = 100.0
    steps = []
    for index in range(1, screen_count):
        begin = index * SCREEN_SECONDS
        percent = (index + 1) * 100.0
        steps.append(
            f'<animate attributeName="width" values="{previous:.1f}%;{percent:.1f}%" '
            f'begin="{begin:.0f}s" dur="0.9s" fill="freeze" restart="never" {EASE}/>'
        )
        previous = percent
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {SCREEN}" width="100%" '
        f'style="display:block;max-width:none!important;pointer-events:none;">'
        + "".join(steps)
        + "</svg>"
    )


def build_article(long_svg: str, theme: str) -> str:
    cover_bg = theme_palette(theme, 0)["bg"]
    return (
        f'<section style="overflow:hidden;line-height:0;text-align:center;background-color:{cover_bg};">'
        f'<section style="height:0;overflow:visible;line-height:0;width:100%;">{long_svg}</section>'
        f"{build_canvas(theme)}</section>"
    )


PREVIEW_TEMPLATE = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__ · __STYLE_NAME__</title>
<style>
  *{box-sizing:border-box}
  :root{--accent:__ACCENT__;--paper:__COVER_BG__;--ink:__INK__}
  body{margin:0;background:#111315;color:#F4F1EA;font-family:-apple-system,'PingFang SC',sans-serif}
  .bar{position:sticky;top:0;z-index:5;display:flex;align-items:center;justify-content:center;gap:10px;padding:10px;background:#0b0c0f;border-bottom:1px solid #292b30;flex-wrap:wrap}
  button,.back{font-size:13px;padding:8px 15px;border-radius:999px;border:1px solid var(--accent);background:var(--accent);color:#fff;font-weight:650;cursor:pointer;text-decoration:none}
  .back{background:transparent;color:#D8D5CC}
  #msg{font-size:12px;color:#92969F;min-width:180px}
  .wrap{width:390px;max-width:100%;margin:18px auto;background:var(--paper);box-shadow:0 24px 70px rgba(0,0,0,.58)}
  .head{padding:18px 20px 14px;border-bottom:1px solid color-mix(in srgb,var(--ink) 18%,transparent);background:var(--paper);color:var(--ink)}
  .head h1{margin:0;font-size:21px;line-height:1.25;font-weight:700}
  .head p{margin:7px 0 0;font-size:12px;color:color-mix(in srgb,var(--ink) 58%,transparent)}
  .tail{padding:24px 18px;text-align:center;font-family:ui-monospace,Menlo,monospace;font-size:10px;color:color-mix(in srgb,var(--ink) 48%,transparent);background:var(--paper)}
</style></head><body>
<div class="bar"><a class="back" href="../gallery.html">返回风格库</a><button onclick="replay()">重播</button><button onclick="copyIt()">复制到公众号</button><span id="msg"></span></div>
<main class="wrap"><div class="head"><h1>__TITLE__</h1><p>__STYLE_NAME__ · 8 屏 · 约 45 秒</p></div><div id="art"></div><div class="tail">本地预览 · 动画从打开页面那一刻开始计时</div></main>
<template id="src">__ARTICLE__</template>
<script>
const art=document.getElementById('art');
const source=document.getElementById('src').innerHTML.trim();
function replay(){art.innerHTML='';setTimeout(()=>{art.innerHTML=source},30)}
async function copyIt(){
  const msg=document.getElementById('msg');
  try{
    await navigator.clipboard.write([new ClipboardItem({
      'text/html':new Blob([source],{type:'text/html'}),
      'text/plain':new Blob(['请在微信公众号编辑器中粘贴'],{type:'text/plain'})
    })]);
    msg.textContent='已复制，可粘贴到公众号编辑器';
  }catch(error){msg.textContent='复制失败：'+error.message}
}
art.innerHTML=source;
</script></body></html>"""


def preview_html(title: str, theme: str, article: str) -> str:
    p = theme_palette(theme, 0)
    return (
        PREVIEW_TEMPLATE.replace("__TITLE__", html.escape(title))
        .replace("__STYLE_NAME__", THEMES[theme]["name"])
        .replace("__ACCENT__", p["accent"])
        .replace("__COVER_BG__", p["bg"])
        .replace("__INK__", p["ink"])
        .replace("__ARTICLE__", article.replace("</template", "<\\/template"))
    )


GALLERY_TEMPLATE = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>年度 AI 总结 · 风格库</title>
<style>
  *{box-sizing:border-box}
  body{margin:0;background:#0d0f11;color:#F4F1EA;font-family:-apple-system,'PingFang SC',sans-serif}
  header{padding:44px max(24px,calc((100vw - 1440px)/2));border-bottom:1px solid #25282d}
  header .eyebrow{font:700 12px ui-monospace,Menlo,monospace;letter-spacing:.18em;color:#F36A48}
  header h1{margin:12px 0 8px;font-size:clamp(30px,4vw,62px);line-height:1.05;letter-spacing:-.04em}
  header p{max-width:800px;margin:0;color:#A6ABB4;font-size:15px;line-height:1.75}
  .meta{display:flex;gap:10px;flex-wrap:wrap;margin-top:22px}
  .pill{font:600 12px ui-monospace,Menlo,monospace;border:1px solid #343840;border-radius:999px;padding:7px 11px;color:#CACED6}
  main{max-width:1440px;margin:0 auto;padding:30px 24px 72px}
  .grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:18px}
  .card{position:relative;min-width:0;background:#15181c;border:1px solid #2B2F36;border-radius:18px;overflow:hidden;transition:transform .2s ease,border-color .2s ease}
  .card:hover{transform:translateY(-4px);border-color:#555C68}
  .card.recommended{border-color:#F36A48;box-shadow:0 0 0 1px #F36A48}
  .cover{aspect-ratio:9/16;background:#222;overflow:hidden}
  .cover img{display:block;width:100%;height:100%;object-fit:cover}
  .body{padding:16px 16px 18px}
  .top{display:flex;align-items:center;justify-content:space-between;gap:10px}
  .name{margin:0;font-size:18px;font-weight:700}
  .en{font:700 10px ui-monospace,Menlo,monospace;color:#7D8490;letter-spacing:.1em}
  .desc{margin:9px 0 12px;color:#A8ADB7;font-size:13px;line-height:1.62;min-height:64px}
  .fit{font-size:11px;color:#747B86;line-height:1.5}
  .actions{display:flex;gap:8px;margin-top:14px}
  .actions a{flex:1;text-align:center;text-decoration:none;font-size:12px;font-weight:700;padding:9px 10px;border-radius:999px;border:1px solid #3A3F47;color:#E7E5DF}
  .actions a.primary{background:#F2EFE6;color:#111;border-color:#F2EFE6}
  .tag{position:absolute;top:12px;left:12px;z-index:2;padding:6px 9px;border-radius:999px;background:#F36A48;color:#fff;font:700 10px ui-monospace,Menlo,monospace;letter-spacing:.08em}
  .tag.secondary{background:#F2EFE6;color:#111}
  @media(max-width:1100px){.grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
  @media(max-width:620px){header{padding:30px 20px}.grid{grid-template-columns:1fr}.desc{min-height:auto}}
</style></head><body>
<header>
  <div class="eyebrow">YEAR IN AI / STYLE LIBRARY</div>
  <h1>先选气质，再生成年度总结。</h1>
  <p>同一份真实年度数据，经过 8 套为公众号 SMIL SVG 重新设计的视觉系统。每套只以镜头语法与节奏区分气质，素材与版式均为原创。</p>
  <div class="meta"><span class="pill">8 屏 / 约 45 秒</span><span class="pill">1080 × 15360</span><span class="pill">纯 SVG · 无 JS 正文</span><span class="pill">动态 + 静态双版本</span></div>
</header>
<main><div class="grid">__CARDS__</div></main>
</body></html>"""


def build_gallery(data: dict) -> str:
    cards = []
    for index, (key, meta) in enumerate(THEMES.items()):
        tags = []
        if key == RECOMMENDED_THEME:
            tags.append('<span class="tag">本轮推荐</span>')
        elif index == 0:
            tags.append('<span class="tag secondary">稳妥科技</span>')
        cards.append(
            f'<article class="card{" recommended" if key == RECOMMENDED_THEME else ""}">'
            + "".join(tags)
            + f'<div class="cover"><img src="{key}/cover.svg" alt="{html.escape(meta["name"])} 封面"></div>'
            + f'<div class="body"><div class="top"><h2 class="name">{html.escape(meta["name"])}</h2><span class="en">{html.escape(meta["en"])}</span></div>'
            + f'<p class="desc">{html.escape(meta["summary"])}</p><div class="fit">{html.escape(meta["fit"])}</div>'
            + f'<div class="actions"><a href="{key}/preview.html">完整预览</a><a class="primary" href="{key}/static-long.svg">静态长图</a></div></div></article>'
        )
    return GALLERY_TEMPLATE.replace("__CARDS__", "".join(cards))


def timeline(data: dict, theme: str) -> dict:
    names = [
        "封面",
        "年度尺度",
        "月度节奏",
        "时间去向",
        "核心项目",
        "产品索引",
        "工具、内容与实验",
        "明年继续",
    ]
    return {
        "title": data["title"],
        "style": theme,
        "style_name": THEMES[theme]["name"],
        "width": WIDTH,
        "height": SCREEN * 8,
        "screens": [
            {"screen": index, "name": name, "start": float(index * SCREEN_SECONDS)}
            for index, name in enumerate(names)
        ],
        "total_seconds": 45.2,
    }


def render_theme(theme: str, data: dict, output_root: Path) -> dict:
    out = output_root / theme
    out.mkdir(parents=True, exist_ok=True)
    dynamic_svg = build_long_svg(theme, data, False)
    static_svg = build_long_svg(theme, data, True)
    cover_svg = build_cover_svg(theme, data)
    article = build_article(dynamic_svg, theme)
    preview = preview_html(data["title"], theme, article)
    (out / "cover.svg").write_text(cover_svg, encoding="utf-8")
    (out / "long.svg").write_text(dynamic_svg, encoding="utf-8")
    (out / "static-long.svg").write_text(static_svg, encoding="utf-8")
    (out / "article.html").write_text(article, encoding="utf-8")
    (out / "preview.html").write_text(preview, encoding="utf-8")
    (out / "timeline.json").write_text(
        json.dumps(timeline(data, theme), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return {
        "theme": theme,
        "dynamic_kb": round((out / "long.svg").stat().st_size / 1024),
        "static_kb": round((out / "static-long.svg").stat().st_size / 1024),
        "article_kb": round((out / "article.html").stat().st_size / 1024),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", required=True, help="Path to the normalized year snapshot JSON")
    parser.add_argument("--out", required=True, help="Output directory")
    parser.add_argument(
        "--theme",
        action="append",
        choices=sorted(THEMES),
        help="Theme to render; repeat for multiple themes. Defaults to all eight.",
    )
    parser.add_argument(
        "--visibility",
        help="Optional JSON policy for show/hide/mask project decisions.",
    )
    parser.add_argument("--gallery", action="store_true", help="Generate the visual style gallery")
    args = parser.parse_args()

    data = json.loads(Path(args.data).read_text(encoding="utf-8"))
    policy = dict(data.get("project_visibility") or {})
    if args.visibility:
        policy.update(json.loads(Path(args.visibility).read_text(encoding="utf-8")))
    data = apply_project_visibility(data, policy)
    output_root = Path(args.out).resolve()
    output_root.mkdir(parents=True, exist_ok=True)
    selected = args.theme or list(THEMES)
    reports = [render_theme(theme, data, output_root) for theme in selected]
    if args.gallery:
        (output_root / "gallery.html").write_text(build_gallery(data), encoding="utf-8")
    print(
        json.dumps(
            {
                "output": str(output_root),
                "visibility": data.get("_visibility", {}),
                "themes": reports,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

