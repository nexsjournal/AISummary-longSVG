#!/usr/bin/env python3
"""Annual-review SVG renderer.

Eight original visual systems share one normalized year snapshot. All names,
marks, illustrations and copy are original to this project.
"""

from __future__ import annotations

import argparse
import base64
import html
import json
import math
import re
import shutil
from datetime import date, timedelta
from pathlib import Path

from build_wechat_growing import build_wechat_growing, build_wechat_growing_fragment
from renderer_core import (
    EASE,
    MONO,
    ROUND,
    SANS,
    SCREEN,
    SCREEN_SECONDS,
    SERIF,
    WIDTH,
    apply_project_visibility,
    bar_height,
    bar_width,
    combined_lines,
    draw_path,
    fade,
    fmt,
    halftone_dots,
    line,
    multi_text,
    rise,
    scrub_sensitive_text,
    text,
    truncate_units,
    units,
    wrap_text,
    zoom,
)
from snapshot import MONTH_NAMES_ZH, month_note, month_range_label, normalize_snapshot, validate_snapshot
from vectorize_wechat_assets import vectorize_svg_images


THEMES = {
    "xdr-noir": {
        "name": "XDR 夜场",
        "en": "XDR NOIR",
        "summary": "纯黑留白、显示屏内嵌真实光场、产品参数式数字与极小辅助文字。",
        "fit": "想做出消费级发布会和旗舰产品页的完成度",
    },
    "orvane-swiss": {
        "name": "瑞士字标",
        "en": "SWISS WORDMARK",
        "summary": "暖纸、黑字、朱红印版、几何字标；纸雕与墨痕作为图版标本散布全篇。",
        "fit": "项目像一家独立工作室的作品年刊",
    },
    "quad-montage": {
        "name": "四宫格蒙太奇",
        "en": "QUAD MONTAGE",
        "summary": "奶油纸、橙色、炭黑的错拍拼贴：浏览器、终端、审批贴纸与大字跨屏叠放。",
        "fit": "开发过程丰富，想让总结像一支短片",
    },
    "parasol-passing": {
        "name": "杏色穿行",
        "en": "PARASOL PASSING",
        "summary": "杏橙街景贯穿叙事，雨伞、纸船、枝叶作为多页贴纸穿行其间。",
        "fit": "项目跨度大、故事性强，希望有温度和画面",
    },
    "kern-type": {
        "name": "实验字体海报",
        "en": "KERN TYPE",
        "summary": "黑底、钴蓝、荧光黄绿、巨型压缩字与不规则色块，像连续八张动态海报。",
        "fit": "内容有锋芒，想最大化冲击力和节奏",
    },
    "shutter-spread": {
        "name": "百叶跨页",
        "en": "SHUTTER SPREAD",
        "summary": "暖白与朱红整页交替，纸带、卷角与巨字贴底，十二根百叶形成统一节奏。",
        "fit": "想让长图像一本被快速翻阅的年度杂志",
    },
    "riso-print": {
        "name": "套印错位",
        "en": "RISO PRINT",
        "summary": "粉蓝双版、网点与剪纸贴纸，粗重标题和刻意的套印误差贯穿全篇。",
        "fit": "想有强作者性、独立出版物和青年文化气质",
    },
    "dial-index": {
        "name": "表盘落字",
        "en": "DIAL INDEX",
        "summary": "暖灰纸、真实表盘与红针反复出现，数字落入刻度，界面极简而准确。",
        "fit": "数据干净，想让阅读有明确落点和秩序",
    },
}

THEME_ORDER = list(THEMES)
RECOMMENDED_THEME = "xdr-noir"
ASSET_DIR = Path(__file__).resolve().parent.parent / "assets"
_ASSET_URI_CACHE: dict[str, str] = {}
_ASSET_BUNDLE_CACHE: dict[str, str] | None = None


def _load_asset_bundle() -> dict[str, str]:
    """Load data-URI assets used by text-only platform packages."""
    global _ASSET_BUNDLE_CACHE
    if _ASSET_BUNDLE_CACHE is not None:
        return _ASSET_BUNDLE_CACHE
    bundle_path = ASSET_DIR / "asset-bundle.json"
    if not bundle_path.exists():
        _ASSET_BUNDLE_CACHE = {}
        return _ASSET_BUNDLE_CACHE
    payload = json.loads(bundle_path.read_text(encoding="utf-8"))
    assets = payload.get("assets") if isinstance(payload, dict) else None
    if not isinstance(assets, dict):
        raise ValueError(f"无效的纯文本素材包：{bundle_path}")
    _ASSET_BUNDLE_CACHE = {
        str(name): str(uri)
        for name, uri in assets.items()
        if isinstance(name, str) and isinstance(uri, str)
    }
    return _ASSET_BUNDLE_CACHE


def asset_data_uri(filename: str) -> str:
    cached = _ASSET_URI_CACHE.get(filename)
    if cached:
        return cached
    path = ASSET_DIR / filename
    if not path.exists():
        # Platform packages such as WorkBuddy allow only two directory levels,
        # so cutouts are stored flat in assets/ while keeping their logical name.
        flat_path = ASSET_DIR / Path(filename).name
        if flat_path.exists():
            path = flat_path
    if not path.exists():
        bundled = _load_asset_bundle().get(Path(filename).name)
        if bundled:
            _ASSET_URI_CACHE[filename] = bundled
            return bundled
        raise FileNotFoundError(f"Missing raster asset: {path}")
    mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    uri = f"data:{mime};base64,{encoded}"
    _ASSET_URI_CACHE[filename] = uri
    return uri


def raster_image(
    filename: str,
    x: float,
    y: float,
    w: float,
    h: float,
    base: float,
    static: bool,
    border: str | None = None,
    border_width: float = 3,
):
    uri = asset_data_uri(filename)
    body = (
        f'<image x="{fmt(x)}" y="{fmt(y)}" width="{fmt(w)}" height="{fmt(h)}" '
        f'xlink:href="{uri}" preserveAspectRatio="xMidYMid slice"/>'
    )
    if border:
        body += (
            f'<rect x="{fmt(x)}" y="{fmt(y)}" width="{fmt(w)}" height="{fmt(h)}" '
            f'fill="none" stroke="{border}" stroke-width="{fmt(border_width)}"/>'
        )
    if static:
        return body
    return zoom(body, x + w / 2, y + h / 2, 0.985, base, 1.1, static)


def cutout_image(
    filename: str,
    x: float,
    y: float,
    w: float,
    h: float,
    base: float,
    static: bool,
    rotate: float = 0,
    motion: str = "rise",
    opacity: float = 1.0,
    settle: bool = False,
):
    uri = asset_data_uri(filename)
    cx, cy = x + w / 2, y + h / 2
    body = (
        f'<image x="{fmt(x)}" y="{fmt(y)}" width="{fmt(w)}" height="{fmt(h)}" '
        f'xlink:href="{uri}" preserveAspectRatio="xMidYMid meet"/>'
    )
    if opacity != 1:
        body = f'<g opacity="{fmt(opacity)}">{body}</g>'
    if static:
        if rotate:
            return f'<g transform="rotate({fmt(rotate)} {fmt(cx)} {fmt(cy)})">{body}</g>'
        return body
    if settle:
        return (
            '<g opacity="0">'
            f'<animate attributeName="opacity" values="0;1" begin="{fmt(base)}s" dur="0.5s" fill="freeze" {EASE}/>'
            f'<g transform="rotate({fmt(rotate - 9)} {fmt(cx)} {fmt(cy)})">'
            f'<animateTransform attributeName="transform" type="rotate" '
            f'values="{fmt(rotate - 9)} {fmt(cx)} {fmt(cy)};{fmt(rotate + 1.6)} {fmt(cx)} {fmt(cy)};{fmt(rotate)} {fmt(cx)} {fmt(cy)}" '
            f'begin="{fmt(base)}s" dur="0.78s" fill="freeze" calcMode="spline" keyTimes="0;0.68;1" '
            f'keySplines="0.2 0.8 0.2 1;0.2 0.8 0.2 1"/>{body}</g></g>'
        )
    if rotate:
        body = f'<g transform="rotate({fmt(rotate)} {fmt(cx)} {fmt(cy)})">{body}</g>'
    if motion == "fade":
        return fade(body, base, 0.72, static)
    if motion == "zoom":
        return zoom(body, cx, cy, 0.9, base, 1.05, static)
    if motion == "pop":
        return zoom(body, cx, cy, 0.78, base, 0.8, static)
    return rise(body, base, 0.8, static, 0, 30)


def dial_hand_image(
    cx: float,
    cy: float,
    length: float,
    angle: float,
    base: float,
    static: bool,
    sweep: float = 58,
    opacity: float = 1.0,
):
    uri = asset_data_uri("cutouts/dial-hand.png")
    w = length / 0.78
    h = length / 0.732
    x = cx - 0.203 * w
    y = cy - 0.782 * h
    target = angle + 45
    body = (
        f'<image x="{fmt(x)}" y="{fmt(y)}" width="{fmt(w)}" height="{fmt(h)}" '
        f'xlink:href="{uri}" preserveAspectRatio="xMidYMid meet"/>'
    )
    if opacity != 1:
        body = f'<g opacity="{fmt(opacity)}">{body}</g>'
    if static:
        return f'<g transform="rotate({fmt(target)} {fmt(cx)} {fmt(cy)})">{body}</g>'
    return (
        '<g opacity="0">'
        f'<animate attributeName="opacity" values="0;1" begin="{fmt(base)}s" dur="0.46s" fill="freeze"/>'
        f'<g transform="rotate({fmt(target - sweep)} {fmt(cx)} {fmt(cy)})">'
        f'<animateTransform attributeName="transform" type="rotate" '
        f'values="{fmt(target - sweep)} {fmt(cx)} {fmt(cy)};{fmt(target)} {fmt(cx)} {fmt(cy)}" '
        f'begin="{fmt(base)}s" dur="0.98s" fill="freeze" {EASE}/>{body}</g></g>'
    )


def palette(theme: str, screen: int) -> dict:
    palettes = {
        "xdr-noir": {
            "bg": "#000000",
            "ink": "#F5F5F7",
            "ink2": "#D2D2D7",
            "muted": "#86868B",
            "line": "#2A2A2D",
            "panel": "#0C0C0F",
            "panel2": "#141417",
            "accent": "#2997FF",
            "accent2": "#FF4FCB",
            "accent3": "#55E6FF",
            "accent4": "#B6FF66",
            "on_accent": "#FFFFFF",
        },
        "orvane-swiss": {
            "bg": "#F2EFE8",
            "ink": "#17201D",
            "ink2": "#39413D",
            "muted": "#77746B",
            "line": "#CEC9BF",
            "panel": "#E8E3D9",
            "panel2": "#F7F4ED",
            "accent": "#DB4A32",
            "accent2": "#1F4039",
            "accent3": "#A7B6A9",
            "accent4": "#17201D",
            "on_accent": "#FFF9EF",
        },
        "quad-montage": {
            "bg": "#F2E7D5",
            "ink": "#17120F",
            "ink2": "#3E342E",
            "muted": "#796C61",
            "line": "#CCBBA6",
            "panel": "#F7EEDD",
            "panel2": "#FFF8EA",
            "accent": "#F35A2B",
            "accent2": "#17120F",
            "accent3": "#EED7B4",
            "accent4": "#2B211C",
            "on_accent": "#FFF8EA",
        },
        "parasol-passing": {
            "bg": "#F4E4C7",
            "ink": "#3D3328",
            "ink2": "#5D4B39",
            "muted": "#83705D",
            "line": "#D6C3A2",
            "panel": "#F8EFD9",
            "panel2": "#FFF8E9",
            "accent": "#D36D43",
            "accent2": "#718B76",
            "accent3": "#F1B17A",
            "accent4": "#8F4A33",
            "on_accent": "#FFF7E8",
        },
        "kern-type": {
            "bg": "#050505",
            "ink": "#F7F7EF",
            "ink2": "#D8D8D0",
            "muted": "#8C8C86",
            "line": "#292929",
            "panel": "#0F0F10",
            "panel2": "#171719",
            "accent": "#2457FF",
            "accent2": "#D8FF00",
            "accent3": "#F7F7EF",
            "accent4": "#2457FF",
            "on_accent": "#050505",
        },
        "shutter-spread": {
            "bg": "#F3EFE7",
            "ink": "#151515",
            "ink2": "#373737",
            "muted": "#77736D",
            "line": "#CEC8BD",
            "panel": "#E8E2D7",
            "panel2": "#FCF9F2",
            "accent": "#F04D36",
            "accent2": "#151515",
            "accent3": "#FCF9F2",
            "accent4": "#DDD4C7",
            "on_accent": "#FFF9EE",
        },
        "riso-print": {
            "bg": "#F4EEDF",
            "ink": "#181818",
            "ink2": "#393939",
            "muted": "#776F66",
            "line": "#CFC4B2",
            "panel": "#EAE1D1",
            "panel2": "#FBF5E8",
            "accent": "#FF3FA4",
            "accent2": "#1A3D97",
            "accent3": "#181818",
            "accent4": "#FF3FA4",
            "on_accent": "#FFF9EE",
        },
        "dial-index": {
            "bg": "#F3F0E9",
            "ink": "#151515",
            "ink2": "#3D3B38",
            "muted": "#8B8881",
            "line": "#D8D3C9",
            "panel": "#E9E5DD",
            "panel2": "#FAF7F1",
            "accent": "#E34732",
            "accent2": "#151515",
            "accent3": "#B7B1A7",
            "accent4": "#E34732",
            "on_accent": "#FFF9EF",
        },
    }
    return palettes[theme]


def project_slots(data: dict) -> list[dict]:
    slots = list(data.get("flagship_lines", [])[:4])
    while len(slots) < 4:
        slots.append(
            {
                "name": "…",
                "_display_name": "…",
                "_masked": True,
                "_placeholder": True,
                "summary": "未列入本次展示范围",
                "period": "…",
            }
        )
    return slots


def product_slots(data: dict) -> list[str]:
    visibility = data.get("_visibility", {})
    products = list(data.get("project_atlas", {}).get("产品与应用", []))[:8]
    original = visibility.get("atlas_counts", {}).get("产品与应用", {}).get("original", len(products))
    missing = min(8, original) - len(products)
    if missing > 0:
        products.extend(["…"] * missing)
    elif len(products) >= 8 and original > 8:
        products[-1] = "…"
    return products or ["…"]


def group_items(data: dict, group: str) -> list[str]:
    atlas = data.get("project_atlas", {})
    items = list(atlas.get(group, []))
    original = data.get("_visibility", {}).get("atlas_counts", {}).get(group, {}).get("original", len(items))
    if len(items) < original:
        items.append("…")
    return items or ["…"]


def restricted(data: dict) -> bool:
    return bool(data.get("_visibility", {}).get("has_restricted"))


def wrap_text_smart(value: str, max_units: int) -> list[str]:
    tokens = re.findall(r"[A-Za-z0-9_./+#@%-]+|\s+|.", value)
    lines: list[str] = []
    current = ""
    for token in tokens:
        if not current and token.isspace():
            continue
        if units(current + token) <= max_units:
            current += token
            continue
        if current:
            lines.append(current.rstrip())
            current = ""
        if token.isspace():
            continue
        while units(token) > max_units:
            piece = ""
            for char in token:
                if units(piece + char) > max_units:
                    break
                piece += char
            if not piece:
                break
            lines.append(piece)
            token = token[len(piece):]
        current = token
    if current:
        lines.append(current.rstrip())
    return lines or [""]


def excerpt_lines(value: str, max_units: int, max_lines: int) -> list[str]:
    lines: list[str] = []
    for line in wrap_text_smart(value, max_units):
        line = line.strip()
        while line and lines and line[0] in "，,。.；;、：:！!？?）)】]》”’…":
            lines[-1] += line[0]
            line = line[1:].lstrip()
        if line:
            lines.append(line)
    if not lines:
        return [""]
    if len(lines) <= max_lines:
        return lines
    trimmed = lines[:max_lines]
    last = trimmed[-1]
    while last and units(last + "…") > max_units:
        last = last[:-1]
    trimmed[-1] = last.rstrip(" /·-，、。") + "…"
    return trimmed


def year_facts(data: dict) -> dict:
    totals = data["totals"]
    months = data["monthly"]
    categories = sorted(data["categories"], key=lambda item: -item["sessions"])
    calendar_days = max(1, int(data.get("range", {}).get("calendar_days") or totals["active_days"]))
    total_sessions = max(1, totals["valid_top_level_sessions"])
    peak = max(months, key=lambda item: item["sessions"])
    return {
        "months": len(months),
        "avg": totals["valid_top_level_sessions"] / calendar_days,
        "active_ratio": totals["active_days"] / calendar_days * 100,
        "peak_month": peak["month"],
        "peak_sessions": peak["sessions"],
        "top_two": round(sum(item["sessions"] for item in categories[:2]) / total_sessions * 100),
    }


def month_is_incomplete(months: list[dict], index: int) -> bool:
    item = months[index]
    if "incomplete" in item:
        return bool(item["incomplete"])
    return len(months) > 2 and index in (0, len(months) - 1)


def month_note_short(data: dict) -> str:
    incomplete = [
        item["month"]
        for item in data.get("monthly", [])
        if item.get("incomplete")
    ]
    if not incomplete:
        return "各月份口径一致。"
    labels = "、".join(f"{MONTH_NAMES_ZH.get(month, month)}月" for month in incomplete)
    return f"{labels}口径可能不完整。"


def _estimated_text_width(value: str, font_size: float) -> float:
    units_value = sum(0.58 if ord(char) < 128 else 1.0 for char in value)
    return units_value * font_size


def fit_size(value: str, base: float, max_width: float, min_size: float = 44.0) -> float:
    width = _estimated_text_width(str(value), 100)
    if width <= 0:
        return base
    return max(min_size, min(base, max_width * 100 / width * 0.98))


def fit_text(value: str, base: float, max_width: float, min_size: float = 44.0) -> tuple[str, float]:
    text_value = re.sub(r"\s+", " ", str(value or "")).strip()
    limit_units = max(4, int(max_width / (0.58 * min_size)))
    text_value = truncate_units(text_value, limit_units)
    return text_value, fit_size(text_value, base, max_width, min_size)


def letter_stagger(
    value: str,
    x: float,
    y: float,
    size: float,
    color: str,
    weight=700,
    anchor="start",
    font=SANS,
    spacing=0,
    begin=0.0,
    stagger=0.045,
    dur=0.34,
    static=False,
    scale_x=1.0,
):
    attrs = (
        f'x="{fmt(x)}" y="{fmt(y)}" font-size="{fmt(size)}" fill="{color}" font-family="{font}" '
        f'font-weight="{fmt(weight)}" text-anchor="{anchor}"'
        + (f' letter-spacing="{fmt(spacing)}"' if spacing else "")
    )
    content = str(value)
    if static:
        body = f'<text {attrs}>{html.escape(content)}</text>'
    else:
        pieces = []
        index = 0
        for char in content:
            if char.isspace():
                pieces.append("&#160;")
                continue
            delay = begin + index * stagger
            index += 1
            pieces.append(
                f'<tspan opacity="0">{html.escape(char)}'
                f'<animate attributeName="opacity" values="0;1" begin="{fmt(round(delay, 2))}s" dur="{fmt(dur)}s" '
                f'fill="freeze" calcMode="spline" keyTimes="0;1" keySplines="0.2 0.8 0.2 1"/></tspan>'
            )
        body = f'<text {attrs}>{"".join(pieces)}</text>'
    if scale_x != 1.0:
        body = f'<g transform="translate({fmt(x)} 0) scale({fmt(scale_x)} 1) translate({fmt(-x)} 0)">{body}</g>'
    return body


def focus_chips(
    x: float,
    y: float,
    tags: list[str],
    *,
    fill: str,
    stroke: str | None,
    color: str,
    font=SANS,
    size: float = 20,
    height: float = 44,
    pad: float = 18,
    gap: float = 10,
    radius: float = 22,
    max_width: float = 920,
    center: bool = False,
    begin: float = 0.0,
    static: bool = True,
) -> str:
    items = [str(tag).strip() for tag in tags if str(tag).strip()]
    if not items:
        return ""
    widths = [_estimated_text_width(tag, size) + pad * 2 for tag in items]
    while len(items) > 1 and sum(widths) + gap * (len(items) - 1) > max_width:
        items.pop()
        widths.pop()
    total = sum(widths) + gap * (len(items) - 1)
    cursor = x + (max_width - total) / 2 if center else x
    edge = f' stroke="{stroke}" stroke-width="1.5"' if stroke else ""
    parts = []
    for tag, width in zip(items, widths):
        parts.append(
            f'<rect x="{fmt(cursor)}" y="{fmt(y)}" width="{fmt(width)}" height="{fmt(height)}" rx="{fmt(radius)}" fill="{fill}"{edge}/>'
        )
        parts.append(text(cursor + width / 2, y + height * 0.5 + size * 0.36, tag, size, color, 600, "middle", font))
        cursor += width + gap
    return "".join(parts) if static else fade("".join(parts), begin, 0.5, static)


def profile_content(data: dict) -> dict | None:
    raw = data.get("profile")
    if not isinstance(raw, dict) or raw.get("enabled") is False:
        return None
    name = str(raw.get("name") or raw.get("nickname") or raw.get("display_name") or "").strip()
    role = str(raw.get("role") or raw.get("title") or raw.get("identity") or "").strip()
    bio = str(raw.get("bio") or raw.get("intro") or raw.get("about") or "").strip()
    focus_raw = raw.get("focus") or raw.get("tags") or raw.get("skills") or []
    if isinstance(focus_raw, str):
        focus_items = re.split(r"[·/、,，|]+", focus_raw)
    elif isinstance(focus_raw, (list, tuple)):
        focus_items = [str(item) for item in focus_raw]
    else:
        focus_items = []
    tags = [item.strip() for item in focus_items if item.strip()][:4]
    if not any((name, role, bio, tags)):
        return None
    agent = (data.get("_agent") or {}).get("name") or (data.get("agent") or {}).get("name") or "AI"
    year = str(data.get("year") or "")
    name = name or ("一位 AI 使用者" if not role else role)
    role = role or "与 AI 一起做事的人"
    bio = bio or f"{year} 年，和 {agent} 一起，把想法做成作品。"
    return {
        "name": name,
        "role": role,
        "bio": bio,
        "tags": tags,
        "agent": agent,
        "year": year,
    }


OUTLOOK_DEFAULT_POINTS = [
    ("更深的协作", "从问一句、答一句，到一起把一件事做完。"),
    ("更小的工具", "能力被收进日常的工作流，而不是停在演示里。"),
    ("更真的作品", "模型会继续更新；留下来的，是用它做出来的东西。"),
]


def outlook_content(data: dict) -> dict:
    year = str(data.get("year") or "")
    next_year = str(int(year) + 1) if year.isdigit() else "明年"
    raw = data.get("outlook") if isinstance(data.get("outlook"), dict) else {}
    title = str(raw.get("title") or raw.get("headline") or "").strip() or "AI 会继续向前。"
    lead = str(raw.get("lead") or "").strip() or "方向、判断与作品，仍然由人给出。"
    closing = str(raw.get("closing") or "").strip() or "继续，把想法做成作品。"
    raw_points = raw.get("points")
    points = []
    if raw_points:
        if isinstance(raw_points, (str, dict)):
            raw_points = [raw_points]
        for item in list(raw_points)[:3]:
            if isinstance(item, dict):
                point_title = str(item.get("title") or item.get("name") or "").strip() or "继续向前"
                point_text = str(item.get("text") or item.get("body") or item.get("description") or "").strip()
            else:
                point_title, point_text = "继续向前", str(item).strip()
            if point_title or point_text:
                points.append((point_title, point_text))
    if not points:
        points = list(OUTLOOK_DEFAULT_POINTS)
    agent = (data.get("_agent") or {}).get("name") or (data.get("agent") or {}).get("name") or "AI"
    return {
        "year": year,
        "next_year": next_year,
        "title": title,
        "lead": lead,
        "closing": closing,
        "points": points,
        "agent": agent,
        "see_you": f"{next_year} 见。",
    }


def localize_snapshot_copy(svg: str, data: dict, theme: str | None = None) -> str:
    """Replace template copy tied to the Codex example with snapshot metadata."""
    agent = (data.get("_agent") or {}).get("name") or data.get("agent", {}).get("name") or "AI Agent"
    agent_mark = str(agent).upper()
    year = str(data.get("year") or data.get("range", {}).get("year") or "")
    protected = set()
    for item in data.get("flagship_lines", []):
        name = str(item.get("name") or "")
        protected.update((name, f"· {name}"))
    for names in (data.get("project_atlas") or {}).values():
        for name in names:
            protected.update((str(name), f"· {name}"))

    pattern = re.compile(r"(<text\b[^>]*>)([^<]*)(</text>)")

    def replace(match: re.Match) -> str:
        opening, encoded_value, closing = match.groups()
        value = html.unescape(encoded_value)
        original = value

        if value in ("Codex", "Codex."):
            suffix = "." if value.endswith(".") else ""
            value = f"{agent}{suffix}"
        elif value.startswith("Codex 没有替我做决定"):
            value = value.replace("Codex", str(agent), 1)
        elif value in ("Codex 年度项目总结", "2026 Codex 年度项目总结"):
            value = value.replace("Codex", str(agent), 1)
        elif "CODEX" in value:
            value = value.replace("CODEX", agent_mark)

        if year and year != "2026" and "2026" in value and original not in protected:
            value = value.replace("2026 → 2027", f"{year} → {int(year) + 1 if year.isdigit() else year}")
            value = value.replace("2026", year)

        if original in ("Codex", "Codex.") and theme:
            max_width = {
                "orvane-swiss": 590,
                "kern-type": 620,
                "shutter-spread": 520,
            }.get(theme, 850)
            font_match = re.search(r'font-size="([0-9.]+)"', opening)
            font_size = float(font_match.group(1)) if font_match else 0
            estimated = _estimated_text_width(value, font_size) if font_size else 0
            if theme == "kern-type" and estimated > 560:
                opening = re.sub(r'x="[0-9.]+"', 'x="64"', opening, count=1)
                opening = opening.replace('text-anchor="middle"', 'text-anchor="start"')
            limit = 560 if theme == "kern-type" else max_width
            if font_size and estimated > limit:
                x_match = re.search(r'x="([0-9.]+)"', opening)
                anchor_x = float(x_match.group(1)) if x_match else 0.0
                scale_x = limit / estimated
                return (
                    f'<g transform="translate({fmt(anchor_x)} 0) scale({fmt(scale_x)} 1) '
                    f'translate({fmt(-anchor_x)} 0)">{opening}{html.escape(value, quote=False)}{closing}</g>'
                )
        return f"{opening}{html.escape(value, quote=False)}{closing}"

    return pattern.sub(replace, svg)


def count_volume(value, unit="次", color=None, size=110, x=0, y=0, font=SANS, weight=700):
    value = str(value)
    color = color or "#FFFFFF"
    return (
        text(x, y, value, size, color, weight, "start", font, -max(2, size * 0.025))
        + text(x + max(size * 2.2, len(value) * size * 0.58), y - 8, unit, max(22, size * 0.26), color, 600, "start", MONO)
    )


def section_tab(value: str, x: float, y: float, color: str, font=MONO, size=20, anchor="start"):
    return text(x, y, value, size, color, 700, anchor, font, 1.5)


def xdr_heading(p: dict, eyebrow: str, title: str, subtitle: str, base: float, static: bool):
    title_text, title_size = fit_text(title, 86, 948, 56)
    subtitle_size = fit_size(subtitle, 32, 960, 28)
    return (
        fade(section_tab(eyebrow, 540, 104, p["muted"], MONO, 20, "middle"), base + 0.08, 0.55, static)
        + rise(text(540, 230, title_text, title_size, p["ink"], 700, "middle", SANS, -2), base + 0.16, 0.78, static, 0, 36)
        + fade(text(540, 292, subtitle, subtitle_size, p["muted"], 400, "middle", SANS), base + 0.38, 0.58, static)
    )


def xdr_display_object(
    p: dict,
    x: float,
    y: float,
    w: float,
    base: float,
    static: bool,
    screen_image: str | None = "xdr-lightfield.jpg",
    inner: str = "",
):
    bezel = max(10.0, w * 0.017)
    screen_w = w - bezel * 2
    screen_h = screen_w * 9 / 16
    body_h = screen_h + bezel * 2
    cx = x + w / 2
    radius = max(18.0, w * 0.028)
    body = (
        f'<ellipse cx="{fmt(cx)}" cy="{fmt(y + body_h + 30)}" rx="{fmt(w * 0.5)}" ry="{fmt(w * 0.022)}" fill="#000000" opacity="0.86"/>'
        + f'<rect x="{fmt(x)}" y="{fmt(y)}" width="{fmt(w)}" height="{fmt(body_h)}" rx="{fmt(radius)}" fill="#08080A" stroke="#2E2E33" stroke-width="2"/>'
        + f'<rect x="{fmt(x + bezel)}" y="{fmt(y + bezel)}" width="{fmt(screen_w)}" height="{fmt(screen_h)}" fill="#000000"/>'
    )
    if screen_image:
        body += raster_image(screen_image, x + bezel, y + bezel, screen_w, screen_h, base + 0.08, True)
    body += inner
    body += (
        f'<circle cx="{fmt(cx)}" cy="{fmt(y + bezel * 0.5)}" r="{fmt(max(2.0, w * 0.0022))}" fill="#3A3A40"/>'
        + f'<rect x="{fmt(x + w * 0.09)}" y="{fmt(y + body_h)}" width="{fmt(w * 0.82)}" height="{fmt(max(6.0, w * 0.009))}" rx="3" fill="#121215"/>'
        + f'<rect x="{fmt(x - w * 0.035)}" y="{fmt(y + body_h + max(7.0, w * 0.008))}" width="{fmt(w * 1.07)}" height="{fmt(max(10.0, w * 0.013))}" rx="6" fill="#2B2B30"/>'
        + f'<path d="M {fmt(x - w * 0.02)} {fmt(y + body_h + max(9.0, w * 0.0105))} H {fmt(x + w * 1.02)}" stroke="#55555C" stroke-width="1.5" opacity="0.7"/>'
    )
    if static:
        return body
    return rise(body, base, 0.9, static, 0, 42)


def draw_xdr_screen(screen: int, data: dict, static: bool) -> str:
    p = palette("xdr-noir", screen)
    totals = data["totals"]
    months = data["monthly"]
    categories = sorted(data["categories"], key=lambda item: -item["sessions"])
    facts = year_facts(data)
    base = screen * SCREEN_SECONDS
    parts = [f'<rect width="{WIDTH}" height="{SCREEN}" fill="#000000"/>']

    if screen == 7:
        return draw_activity_page("xdr-noir", data, static)

    if screen == 0:
        parts.append(fade(section_tab("YEAR IN DISPLAY / 年度记录", 64, 86, p["muted"], MONO, 20), 0.08, 0.55, static))
        parts.append(fade(section_tab("2026", 1016, 86, p["muted"], MONO, 20, "end"), 0.14, 0.55, static))
        parts.append(letter_stagger("一年记录，逐项亮起。", 540, 292, 94, p["ink"], 700, "middle", SANS, -4, 0.36, 0.055, 0.4, static))
        parts.append(fade(text(540, 356, "所有数字，都来自本地记录，不做估算。", 32, p["muted"], 400, "middle"), 0.48, 0.64, static))
        parts.append(xdr_display_object(p, 64, 420, 952, 0.56, static))
        metrics = [
            (str(totals["valid_top_level_sessions"]), "次协作"),
            (str(totals["active_days"]), "个活跃日"),
            (str(totals["normalized_workspaces"]), "个工作现场"),
            (str(round(totals["codex_turn_runtime_hours"])), "小时运行"),
        ]
        for index in range(1, 4):
            divider_x = 64 + index * 238
            parts.append(fade(line(divider_x, 1456, divider_x, 1592, 1.1 + index * 0.05, static, p["line"], 1.5, opacity=0.9), 1.1 + index * 0.05, 0.55, static))
        for index, (value, label) in enumerate(metrics):
            x = 183 + index * 238
            value_size = 78 if len(value) <= 3 else 66
            parts.append(fade(text(x, 1536, value, value_size, p["ink"], 700, "middle", SANS, -3), 1.16 + index * 0.08, 0.55, static))
            parts.append(fade(text(x, 1584, label, 28, p["ink2"], 500, "middle", SANS), 1.24 + index * 0.08, 0.5, static))
        parts.append(cutout_image("cutouts/xdr-ribbon.png", 320, 1060, 700, 338, 0.94, static, motion="zoom", opacity=0.55))
        parts.append(cutout_image("cutouts/xdr-prism.png", 948, 1310, 104, 106, 1.18, static, rotate=-8, settle=True, opacity=0.92))
        parts.append(fade(text(540, 1802, "向下看，细节还有更多。", 32, p["muted"], 500, "middle"), 1.52, 0.58, static))
        return "".join(parts)

    if screen == 1:
        parts.append(xdr_heading(p, "SCALE / 年度尺度", "数字，有分量。", "每一个数字都有自己的口径，不做估算。", base, static))
        metrics = [
            (str(totals["valid_top_level_sessions"]), "次", "有效顶层会话", f"{facts['months']} 个月 · 日均约 {facts['avg']:.1f} 次"),
            (str(totals["active_days"]), "天", "有记录的日子", f"占记录周期约 {facts['active_ratio']:.1f}%"),
            (str(totals["normalized_workspaces"]), "个", "项目 / 工作现场", f"另有 {totals['raw_working_directories']} 个原始目录"),
            (str(round(totals["codex_turn_runtime_hours"])), "h", "回合运行时长", "包含等待与并行"),
        ]
        for index, (value, unit, label, note) in enumerate(metrics):
            col = index % 4
            x = 64 + col * 244
            parts.append(fade(line(x, 478, x + 210, 478, base + 0.42 + index * 0.06, static, p["line"], 2), base + 0.42, 0.58, static))
            parts.append(rise(text(x, 604, value, 104, p["ink"], 700, "start", SANS, -4), base + 0.52 + index * 0.07, 0.68, static, 0, 34))
            parts.append(fade(text(x + 192, 598, unit, 28, p["accent"], 700, "start", MONO), base + 0.64 + index * 0.07, 0.52, static))
            parts.append(fade(text(x, 656, label, 32, p["ink"], 600), base + 0.7 + index * 0.07, 0.5, static))
            parts.append(fade(multi_text(x, 686, excerpt_lines(note, 12, 2), 32, p["muted"], 400, 1.12), base + 0.76 + index * 0.07, 0.5, static))
        parts.append(rise(f'<rect x="64" y="884" width="466" height="528" rx="42" fill="{p["panel"]}" stroke="{p["line"]}" stroke-width="2"/>', base + 0.94, 0.76, static, 0, 36))
        parts.append(rise(f'<rect x="550" y="884" width="466" height="528" rx="42" fill="{p["panel"]}" stroke="{p["line"]}" stroke-width="2"/>', base + 1.04, 0.76, static, 0, 36))
        parts.append(cutout_image("cutouts/xdr-lens.png", 370, 1196, 124, 138, base + 1.16, static, motion="pop", opacity=0.9))
        parts.append(cutout_image("cutouts/xdr-ribbon.png", 596, 1210, 380, 189, base + 1.22, static, motion="zoom", opacity=0.86))
        parts.append(cutout_image("cutouts/xdr-orb.png", 858, 918, 118, 118, base + 1.08, static, motion="pop", opacity=0.92))
        parts.append(fade(text(104, 932, "持续深度", 22, p["accent3"], 700, "start", MONO), base + 1.08, 0.5, static))
        parts.append(fade(text(104, 1080, str(totals["workspaces_with_at_least_3_sessions"]), 150, p["ink"], 700, "start", SANS, -6), base + 1.12, 0.68, static))
        parts.append(fade(multi_text(106, 1142, excerpt_lines("个工作现场形成 3 次以上持续会话", 12, 2), 32, p["ink2"], 500, 1.1), base + 1.24, 0.54, static))
        parts.append(fade(text(590, 932, "代码落盘", 22, p["accent2"], 700, "start", MONO), base + 1.18, 0.5, static))
        parts.append(fade(text(590, 1080, str(totals["own_or_collaborative_git_repositories"]), 150, p["ink"], 700, "start", SANS, -6), base + 1.22, 0.68, static))
        parts.append(fade(text(592, 1142, "个自有 / 协作 Git 仓库", 32, p["ink2"], 500), base + 1.34, 0.54, static))
        parts.append(fade(text(540, 1736, "数据不是装饰。它决定这一页应该怎样被阅读。", 32, p["muted"], 400, "middle"), base + 1.48, 0.56, static))
        return "".join(parts)

    if screen == 2:
        max_sessions = max(item["sessions"] for item in months)
        parts.append(xdr_heading(p, "RHYTHM / 月度节奏", "亮度，按月份读取。", month_note(data), base, static))
        parts.append(zoom(text(540, 604, str(max_sessions), 180, p["ink"], 700, "middle", SANS, -7), 540, 528, 1.04, base + 0.42, 1.02, static))
        parts.append(fade(text(540, 654, f"{facts['peak_month']} 月单月峰值 · 次数", 24, p["muted"], 500, "middle"), base + 0.58, 0.54, static))
        parts.append(cutout_image("cutouts/xdr-ribbon.png", 190, 748, 880, 439, base + 0.52, static, motion="zoom", opacity=0.3))
        baseline = 1288
        chart_left, chart_right = 118, 962
        step = (chart_right - chart_left) / max(1, len(months))
        bar_w = min(58, step * 0.58)
        for index, item in enumerate(months):
            height = 86 + 402 * item["sessions"] / max_sessions
            bx = chart_left + index * step + (step - bar_w) / 2
            color = p["accent2"] if item["sessions"] == max_sessions else p["accent"]
            parts.append(bar_height(bx, baseline, bar_w, height, color, base + 0.72 + index * 0.08, static, 25))
            parts.append(fade(text(bx + bar_w / 2, baseline - height - 18, str(item["sessions"]), 25, p["ink"], 700, "middle", MONO), base + 0.92 + index * 0.07, 0.44, static))
            parts.append(fade(text(bx + bar_w / 2, baseline + 47, item["month"] + "月", 25, p["ink2"], 600, "middle"), base + 0.96 + index * 0.07, 0.44, static))
        parts.append(fade(text(540, 1516, "每一次抬升，都来自真实记录。", 34, p["ink2"], 500, "middle"), base + 1.48, 0.58, static))
        parts.append(cutout_image("cutouts/xdr-gleam.png", 872, 1548, 144, 91, base + 1.28, static, rotate=-6, settle=True, opacity=0.88))
        parts.append(fade(text(540, 1770, "RHYTHM / MONTHLY VOLUME", 18, p["muted"], 600, "middle", MONO, 1.3), base + 1.62, 0.52, static))
        return "".join(parts)

    if screen == 3:
        total = sum(item["sessions"] for item in categories)
        product = categories[0]["sessions"]
        pct = round(product / total * 100)
        parts.append(xdr_heading(p, "ATTENTION / 时间去向", "注意力，有明确方向。", "次数不是成果，但它诚实地记录了时间流向。", base, static))
        parts.append(zoom(text(540, 620, f"{pct}%", 240, p["ink"], 700, "middle", SANS, -8), 540, 526, 1.04, base + 0.42, 1.04, static))
        parts.append(fade(text(540, 688, f"流向{product} / {total} 次中的产品开发", 32, p["accent"], 600, "middle"), base + 0.62, 0.56, static))
        parts.append(cutout_image("cutouts/xdr-lens.png", 880, 338, 300, 333, base + 0.3, static, motion="zoom", opacity=0.62))
        max_sessions = categories[0]["sessions"]
        for index, item in enumerate(categories):
            y = 868 + index * 96
            track_x = 330
            track_w = 550
            color = (p["accent"], p["accent3"], p["accent2"])[index % 3]
            parts.append(fade(text(86, y + 32, item["name"], 32, p["ink"], 600), base + 0.74 + index * 0.06, 0.42, static))
            parts.append(fade(text(988, y + 32, str(item["sessions"]), 32, p["ink"], 700, "end", MONO), base + 0.78 + index * 0.06, 0.42, static))
            parts.append(fade(line(track_x, y + 22, track_x + track_w, y + 22, base + 0.74 + index * 0.06, static, p["line"], 10), base + 0.74 + index * 0.06, 0.44, static))
            parts.append(bar_width(track_x, y + 17, track_w * item["sessions"] / max_sessions, 10, color, base + 0.86 + index * 0.06, static, 5))
        parts.append(fade(text(540, 1710, f"前两大方向合计约 {facts['top_two']}%。", 33, p["ink2"], 500, "middle"), base + 1.54, 0.56, static))
        parts.append(cutout_image("cutouts/xdr-ring.png", 86, 1452, 152, 133, base + 1.3, static, rotate=-8, settle=True, opacity=0.9))
        return "".join(parts)

    if screen == 4:
        slots = project_slots(data)
        parts.append(xdr_heading(p, "CORE PROJECTS / 核心项目", "四个项目，满载运行。", "长期回来的项目，才是实际主线。", base, static))
        positions = [(64, 434), (550, 434), (64, 1030), (550, 1030)]
        accents = [p["accent"], p["accent2"], p["accent3"], p["accent4"]]
        for index, (item, (x, y)) in enumerate(zip(slots, positions)):
            color = accents[index]
            name = truncate_units(item.get("_display_name") or item.get("name", "…"), 23)
            body = (
                f'<rect x="{x}" y="{y}" width="466" height="520" rx="40" fill="{p["panel"]}" stroke="{p["line"]}" stroke-width="2"/>'
                f'<rect x="{x + 34}" y="{y + 38}" width="126" height="76" rx="22" fill="{color}" opacity="0.22"/>'
                f'<rect x="{x + 54}" y="{y + 58}" width="86" height="36" rx="18" fill="{color}" opacity="0.9"/>'
                + text(x + 34, y + 168, f"0{index + 1}", 20, color, 700, "start", MONO)
                + text(x + 78, y + 170, name, 27, p["ink"], 700, "start", SANS)
            )
            if item.get("_placeholder"):
                body += (
                    text(x + 233, y + 304, "…", 134, p["muted"], 500, "middle", SANS, -4)
                    + text(x + 233, y + 384, "未列入本次展示范围", 25, p["muted"], 500, "middle")
                )
            elif item.get("_masked"):
                body += (
                    text(x + 34, y + 272, item.get("_sessions_display", "…"), 53, p["ink"], 600)
                    + text(x + 34, y + 356, item.get("_hours_display", "…"), 42, color, 600)
                    + text(x + 34, y + 420, "别名与区间展示", 22, p["muted"], 500)
                )
            else:
                body += (
                    text(x + 34, y + 286, str(item["sessions"]), 92, p["ink"], 700, "start", SANS, -4)
                    + text(x + 172, y + 274, "会话", 22, p["muted"], 500)
                    + text(x + 268, y + 286, f"{item['hours']:.1f}", 58, color, 700, "start", SANS, -2)
                    + text(x + 420, y + 274, "h", 22, color, 700, "start", MONO)
                    + multi_text(x + 34, y + 360, excerpt_lines(item["summary"], 33, 2), 23, p["ink2"], 400, 1.58)
                )
            parts.append(rise(body, base + 0.56 + index * 0.14, 0.76, static, 0, 38))
        parts.append(cutout_image("cutouts/xdr-lens.png", 398, 848, 84, 93, base + 1.06, static, motion="pop", opacity=0.9))
        parts.append(cutout_image("cutouts/xdr-ribbon.png", 328, 1452, 170, 85, base + 1.24, static, motion="zoom", opacity=0.86))
        parts.append(fade(text(540, 1780, "RESTRICTED VIEW" if restricted(data) else "持续回来，才形成真正主线。", 32, p["muted"], 500, "middle"), base + 1.42, 0.54, static))
        return "".join(parts)

    if screen == 5:
        slots = product_slots(data)
        parts.append(xdr_heading(p, "PRODUCTS / 产品索引", "再看细一点。", "八个产品方向，按年度记录排列。", base, static))
        accents = [p["accent"], p["accent2"], p["accent3"], p["accent4"]]
        for index, name in enumerate(slots[:8]):
            col = index % 2
            row = index // 2
            x = 64 if col == 0 else 550
            y = 408 + row * 282
            color = accents[index % len(accents)]
            safe = truncate_units(name, 22)
            body = (
                f'<rect x="{x}" y="{y}" width="466" height="228" rx="36" fill="{p["panel"]}" stroke="{p["line"]}" stroke-width="2"/>'
                f'<circle cx="{x + 70}" cy="{y + 64}" r="28" fill="{color}" opacity="0.86"/>'
                f'<circle cx="{x + 70}" cy="{y + 64}" r="42" fill="none" stroke="{color}" stroke-width="3" opacity="0.25"/>'
                + text(x + 34, y + 142, f"{index + 1:02d}", 22, p["muted"], 700, "start", MONO)
                + text(x + 34, y + 190, safe, 34, p["ink"], 650, "start", SANS)
            )
            parts.append(rise(body, base + 0.52 + index * 0.075, 0.62, static, 0, 32))
        parts.append(cutout_image("cutouts/xdr-lens.png", 398, 446, 94, 104, base + 0.98, static, motion="pop", opacity=0.9))
        parts.append(fade(text(540, 1780, "省略号与区间，也是公开边界的一部分。", 32, p["muted"], 500, "middle"), base + 1.28, 0.54, static))
        return "".join(parts)

    if screen == 6:
        groups = [
            ("AI · Skill · Agent", "AGENT", group_items(data, "AI · Skill · Agent"), 416, p["accent"]),
            ("内容与品牌", "STORY", group_items(data, "内容与品牌"), 824, p["accent2"]),
            ("游戏 · 3D · 实验", "PLAY", group_items(data, "游戏 · 3D · 实验"), 1232, p["accent3"]),
        ]
        parts.append(xdr_heading(p, "TOOLS / 工具与实验", "不止产品，还有方法。", "工具、内容与游戏，让系统保持可玩。", base, static))
        for index, (title, label, items, y, color) in enumerate(groups):
            safe_items = [truncate_units(item, 24) for item in items[:6]]
            body = (
                f'<rect x="64" y="{y}" width="952" height="348" rx="40" fill="{p["panel"]}" stroke="{p["line"]}" stroke-width="2"/>'
                + text(104, y + 62, label, 20, color, 700, "start", MONO, 1.4)
                + text(104, y + 116, title, 40, p["ink"], 700)
            )
            for item_index, item in enumerate(safe_items):
                col = item_index % 2
                row = item_index // 2
                body += (
                    f'<circle cx="{142 + col * 430}" cy="{y + 184 + row * 58}" r="5" fill="{color}"/>'
                    + text(160 + col * 430, y + 193 + row * 58, truncate_units(item, 22), 32, p["ink2"], 500)
                )
            parts.append(rise(body, base + 0.56 + index * 0.14, 0.72, static, 0, 34))
        parts.append(fade(text(540, 1790, "可验证的工具，也会成为下一年的能力。", 27, p["muted"], 500, "middle"), base + 1.36, 0.54, static))
        return "".join(parts)

    # closing
    parts.append(fade(section_tab("2026  →  2027", 64, 86, p["muted"], MONO, 20), base + 0.08, 0.55, static))
    parts.append(fade(section_tab("NEXT", 1016, 86, p["muted"], MONO, 20, "end"), base + 0.12, 0.55, static))
    parts.append(rise(text(540, 458, "继续，", 150, p["ink"], 700, "middle", SANS, -5), base + 0.2, 0.86, static, 0, 52))
    parts.append(rise(text(540, 624, "把想法做成作品。", 124, p["ink"], 700, "middle", SANS, -4), base + 0.36, 0.86, static, 0, 54))
    parts.append(draw_path("M 182 734 H 898", 716, p["accent"], 5, base + 0.64, 0.9, static))
    parts.append(rise(text(540, 922, "Codex 没有替我做决定。", 48, p["ink2"], 500, "middle"), base + 0.9, 0.72, static, 0, 32))
    parts.append(rise(text(540, 1002, "它把“想到了”，缩短成“做出来了”。", 44, p["muted"], 500, "middle"), base + 1.04, 0.72, static, 0, 34))
    closing_inner = (
        cutout_image("cutouts/xdr-ribbon.png", 292, 1156, 500, 249, 0, True, opacity=0.96)
        + cutout_image("cutouts/xdr-lens.png", 690, 1162, 112, 124, 0, True, opacity=0.96)
    )
    parts.append(xdr_display_object(p, 252, 1082, 576, base + 1.14, static, screen_image=None, inner=closing_inner))
    parts.append(fade(text(540, 1760, "2027 / STILL EDITABLE", 20, p["muted"], 600, "middle", MONO, 1.2), base + 1.66, 0.52, static))
    return "".join(parts)


def orvane_background(p: dict, screen: int):
    return (
        f'<rect width="1080" height="1920" fill="{p["bg"]}"/>'
        + combined_lines(
            [(64, 0, 64, 1920), (1016, 0, 1016, 1920), (540, 0, 540, 1920)],
            p["line"],
            1.5,
            0.34,
        )
        + f'<circle cx="96" cy="1838" r="16" fill="none" stroke="{p["accent"]}" stroke-width="3"/>'
        + f'<path d="M 80 1838 H 112 M 96 1822 V 1854" stroke="{p["accent"]}" stroke-width="3"/>'
        + text(1016, 1840, f"{screen:02d}", 22, p["muted"], 700, "end", MONO, 1.2)
    )


def orvane_heading(p: dict, index: str, title: str, subtitle: str, base: float, static: bool):
    title_text, title_size = fit_text(title, 92, 952, 58)
    subtitle_size = fit_size(subtitle, 32, 952, 28)
    return (
        fade(text(64, 96, f"FIG. {index}  /  SPECIMEN", 22, p["ink"], 700, "start", MONO, 1.5), base + 0.08, 0.54, static)
        + line(64, 126, 1016, 126, base + 0.12, static, p["ink"], 2)
        + rise(text(60, 258, title_text, title_size, p["ink"], 700, "start", SANS, -3), base + 0.18, 0.8, static, 0, 38)
        + fade(text(66, 324, subtitle, subtitle_size, p["muted"], 400, "start", SANS), base + 0.4, 0.56, static)
    )


def draw_orvane_screen(screen: int, data: dict, static: bool) -> str:
    p = palette("orvane-swiss", screen)
    totals = data["totals"]
    months = data["monthly"]
    categories = sorted(data["categories"], key=lambda item: -item["sessions"])
    facts = year_facts(data)
    base = screen * SCREEN_SECONDS
    parts = [orvane_background(p, screen)]

    if screen == 7:
        return draw_activity_page("orvane-swiss", data, static)

    if screen == 0:
        parts.append(fade(text(64, 94, "AI + WORK  /  ANNUAL SPECIMEN", 23, p["ink"], 700, "start", MONO, 1.5), 0.08, 0.56, static))
        parts.append(fade(text(1016, 94, "2026  /  VOL. 01", 21, p["muted"], 700, "end", MONO, 1.2), 0.14, 0.56, static))
        parts.append(line(64, 126, 1016, 126, 0.16, static, p["ink"], 3))
        parts.append(rise(text(54, 456, "Codex", 184, p["ink"], 700, "start", SANS, -8), 0.24, 0.86, static, 0, 52))
        parts.append(fade(text(68, 510, "独立开发 / AI 协作 / 年度项目", 32, p["ink2"], 500), 0.5, 0.6, static))
        parts.append(cutout_image("cutouts/orvane-fold.png", 716, 138, 264, 260, 0.42, static, motion="pop"))
        parts.append(fade(text(716, 436, "PLATE 01 / FOLDED SHEET", 16, p["muted"], 700, "start", MONO, 1.1), 0.62, 0.5, static))
        parts.append(line(64, 650, 1016, 650, 0.46, static, p["ink"], 7))
        parts.append(zoom(text(54, 850, "2026", 190, p["ink"], 700, "start", SANS, -10), 350, 760, 1.04, 0.58, 1.1, static))
        parts.append(rise(text(510, 786, "年度项目总结", 76, p["ink"], 700), 0.72, 0.8, static, 0, 36))
        parts.append(fade(text(500, 842, "把一年时间，制成一份可核验的作品图版。", 30, p["ink2"], 400), 0.92, 0.58, static))
        parts.append(fade(f'<rect x="64" y="1020" width="952" height="300" fill="{p["ink"]}"/>', 1.0, 0.76, static))
        parts.append(fade(text(102, 1088, "PLATE NOTE", 19, p["accent"], 700, "start", MONO, 1.6), 1.14, 0.52, static))
        parts.append(rise(text(102, 1194, "不是工具清单。", 56, p["panel2"], 600), 1.2, 0.72, static, 0, 30))
        parts.append(rise(text(102, 1264, "是一套持续工作的系统。", 56, p["panel2"], 600), 1.32, 0.72, static, 0, 30))
        parts.append(fade(text(66, 1490, f"{totals['valid_top_level_sessions']} 次协作", 34, p["ink"], 700, "start", MONO), 1.46, 0.56, static))
        parts.append(fade(text(410, 1490, f"{totals['normalized_workspaces']} 个工作现场", 34, p["ink"], 700, "start", MONO), 1.54, 0.56, static))
        parts.append(cutout_image("cutouts/orvane-ink-strip.png", 720, 1322, 246, 88, 1.36, static, rotate=-2, motion="zoom", opacity=0.94))
        parts.append(fade(text(720, 1440, "INK PROOF / 01", 15, p["muted"], 700, "start", MONO, 1.1), 1.5, 0.48, static))
        parts.append(cutout_image("cutouts/orvane-sage-disc.png", 926, 1546, 88, 91, 1.56, static, motion="pop", opacity=0.96))
        parts.append(cutout_image("cutouts/orvane-bookmark.png", 70, 1540, 84, 152, 1.44, static, rotate=-4, settle=True, opacity=0.96))
        parts.append(fade(text(66, 1730, "FIG. 01 — Paper study, proof block and annual plate.", 20, p["muted"], 600, "start", MONO), 1.66, 0.52, static))
        return "".join(parts)

    if screen == 1:
        parts.append(orvane_heading(p, "02", "尺度 / SCALE", "把数量放回它自己的坐标里。", base, static))
        metrics = [
            (str(totals["valid_top_level_sessions"]), "次", "有效顶层会话", f"{facts['months']} 个月 · 日均约 {facts['avg']:.1f} 次"),
            (str(totals["active_days"]), "天", "有记录的日子", f"占记录周期约 {facts['active_ratio']:.1f}%"),
            (str(totals["normalized_workspaces"]), "个", "项目 / 工作现场", f"另有 {totals['raw_working_directories']} 个原始目录"),
            (str(round(totals["codex_turn_runtime_hours"])), "h", "回合运行时长", "包含等待与并行"),
        ]
        positions = [(64, 500), (560, 500), (64, 1010), (560, 1010)]
        for index, ((value, unit, label, note), (x, y)) in enumerate(zip(metrics, positions)):
            color = p["accent"] if index in (0, 3) else p["ink"]
            parts.append(fade(line(x, y - 70, x + 64, y - 70, base + 0.5 + index * 0.08, static, color, 5), base + 0.5 + index * 0.08, 0.54, static))
            parts.append(rise(text(x - 6, y, value, 144, p["ink"], 700, "start", SANS, -6), base + 0.58 + index * 0.08, 0.72, static, 0, 36))
            parts.append(fade(text(x + 320, y - 8, unit, 34, color, 700, "start", MONO), base + 0.72 + index * 0.08, 0.5, static))
            parts.append(fade(text(x, y + 62, label, 32, p["ink"], 600), base + 0.76 + index * 0.08, 0.5, static))
            parts.append(fade(text(x, y + 112, note, 32, p["muted"], 400), base + 0.82 + index * 0.08, 0.5, static))
        parts.append(line(64, 1540, 1016, 1540, base + 1.26, static, p["ink"], 2))
        parts.append(fade(text(64, 1650, f"{totals['own_or_collaborative_git_repositories']} 个自有 / 协作 Git 仓库", 54, p["ink"], 700), base + 1.32, 0.62, static))
        parts.append(fade(text(64, 1710, f"{totals['workspaces_with_at_least_3_sessions']} 个工作现场形成 3 次以上持续会话。", 32, p["muted"], 400), base + 1.42, 0.54, static))
        parts.append(cutout_image("cutouts/orvane-fold.png", 824, 304, 146, 144, base + 0.44, static, rotate=4, settle=True))
        parts.append(fade(text(824, 286, "PLATE 02 / FOLD", 15, p["muted"], 700, "start", MONO, 1.1), base + 0.38, 0.48, static))
        parts.append(cutout_image("cutouts/orvane-ink-strip.png", 694, 1398, 280, 100, base + 1.0, static, rotate=-2, motion="zoom", opacity=0.94))
        parts.append(cutout_image("cutouts/orvane-scrap.png", 788, 1216, 210, 118, base + 1.12, static, rotate=3, settle=True, opacity=0.96))
        return "".join(parts)

    if screen == 2:
        max_sessions = max(item["sessions"] for item in months)
        parts.append(orvane_heading(p, "03", "节奏 / RHYTHM", month_note(data), base, static))
        parts.append(zoom(text(54, 684, str(max_sessions), 210, p["ink"], 700, "start", SANS, -8), 300, 592, 1.04, base + 0.42, 1.02, static))
        parts.append(cutout_image("cutouts/orvane-sage-disc.png", 452, 558, 56, 58, base + 0.52, static, motion="pop"))
        parts.append(text(526, 606, f"{facts['peak_month']} 月单月峰值", 38, p["accent"], 700))
        parts.append(
            fade(
                multi_text(522, 668, excerpt_lines(f"全年 {totals['active_days']} 个活跃日，按记录月份归集。", 14, 2), 32, p["muted"], 400, 1.14),
                base + 0.62,
                0.54,
                static,
            )
        )
        parts.append(cutout_image("cutouts/orvane-ink-strip.png", 756, 402, 236, 84, base + 0.46, static, rotate=-3, settle=True))
        parts.append(fade(text(756, 522, "INK STUDY / RHYTHM", 15, p["muted"], 700, "start", MONO, 1.1), base + 0.66, 0.48, static))
        baseline = 1280
        chart_left, chart_right = 88, 1000
        step = (chart_right - chart_left) / max(1, len(months))
        bar_w = min(66, step * 0.58)
        for index, item in enumerate(months):
            height = 62 + 400 * item["sessions"] / max_sessions
            bx = chart_left + index * step + (step - bar_w) / 2
            color = p["accent"] if item["month"] == facts["peak_month"] else p["ink"]
            parts.append(bar_height(bx, baseline, bar_w, height, color, base + 0.74 + index * 0.08, static))
            parts.append(fade(text(bx + bar_w / 2, baseline - height - 18, str(item["sessions"]), 32, p["ink"], 700, "middle", MONO), base + 0.92 + index * 0.07, 0.42, static))
            parts.append(fade(text(bx + bar_w / 2, baseline + 48, item["month"] + "月", 32, p["ink"], 600, "middle"), base + 0.96 + index * 0.07, 0.42, static))
        parts.append(line(86, baseline, 1002, baseline, base + 0.66, static, p["ink"], 3))
        parts.append(fade(text(64, 1630, f"{month_range_label(data)}：每个月的记录都保留在图中。", 46, p["ink"], 700), base + 1.44, 0.6, static))
        parts.append(cutout_image("cutouts/orvane-arrow.png", 842, 1648, 150, 98, base + 1.32, static, rotate=4, settle=True, opacity=0.9))
        parts.append(fade(text(64, 1756, "PLATE 03  /  SESSIONS BY MONTH", 20, p["muted"], 700, "start", MONO, 1.3), base + 1.56, 0.52, static))
        return "".join(parts)

    if screen == 3:
        total = sum(item["sessions"] for item in categories)
        product = categories[0]["sessions"]
        pct = round(product / total * 100)
        parts.append(orvane_heading(p, "04", "去向 / ATTENTION", "会话数记录注意力，不冒充成果数。", base, static))
        parts.append(zoom(text(54, 692, f"{pct}%", 244, p["accent"], 700, "start", SANS, -8), 300, 598, 1.04, base + 0.42, 1.02, static))
        parts.append(rise(text(66, 786, "流向产品开发", 44, p["ink"], 700), base + 0.62, 0.68, static, 0, 30))
        parts.append(fade(text(68, 844, f"{product} / {total} 次有效会话", 32, p["muted"], 500, "start", MONO), base + 0.78, 0.54, static))
        cx, cy, radius = 812, 704, 184
        circumference = 2 * math.pi * radius
        parts.append(f'<circle cx="{cx}" cy="{cy}" r="{radius}" fill="none" stroke="{p["line"]}" stroke-width="38"/>')
        parts.append(draw_path(
            f"M {cx} {cy - radius} A {radius} {radius} 0 1 1 {cx - radius} {cy}",
            circumference * 0.75,
            p["accent"],
            38,
            base + 0.68,
            1.0,
            static,
            dash=f"{circumference * pct / 100:.1f} {circumference:.1f}",
            linecap="butt",
        ))
        parts.append(cutout_image("cutouts/orvane-sage-disc.png", cx - 78, cy - 81, 156, 162, base + 0.86, static, motion="zoom"))
        parts.append(fade(text(cx, cy + 252, "PRODUCT / 产品开发", 22, p["ink"], 700, "middle", MONO, 1.2), base + 1.0, 0.5, static))
        max_sessions = categories[0]["sessions"]
        for index, item in enumerate(categories):
            y = 1012 + index * 104
            color = p["accent"] if index == 0 else p["ink"]
            parts.append(fade(text(64, y + 32, item["name"], 32, p["ink"], 600), base + 0.92 + index * 0.055, 0.42, static))
            parts.append(fade(text(1016, y + 32, str(item["sessions"]), 32, color, 700, "end", MONO), base + 0.96 + index * 0.055, 0.42, static))
            parts.append(line(330, y + 20, 900, y + 20, base + 0.94 + index * 0.055, static, p["line"], 2))
            parts.append(bar_width(330, y + 14, 570 * item["sessions"] / max_sessions, 8, color, base + 1.02 + index * 0.055, static))
        parts.append(cutout_image("cutouts/orvane-fold.png", 876, 1640, 122, 120, base + 1.32, static, rotate=6, settle=True))
        parts.append(cutout_image("cutouts/orvane-ring.png", 842, 328, 136, 126, base + 0.5, static, rotate=-5, settle=True, opacity=0.94))
        parts.append(fade(text(64, 1768, "PLATE 04 / OCR + FOLD + REGISTER", 17, p["muted"], 700, "start", MONO, 1.1), base + 1.44, 0.48, static))
        return "".join(parts)

    if screen == 4:
        slots = project_slots(data)
        parts.append(orvane_heading(p, "05", "项目 / CORE", "真正的主线，是持续回来的那几条。", base, static))
        positions = [(64, 438), (560, 438), (64, 1030), (560, 1030)]
        for index, (item, (x, y)) in enumerate(zip(slots, positions)):
            name = truncate_units(item.get("_display_name") or item.get("name", "…"), 24)
            color = p["accent"] if index in (0, 3) else p["ink"]
            body = (
                line(x, y - 52, x + 68, y - 52, base + 0.54 + index * 0.12, static, color, 5)
                + text(x, y, f"{index + 1:02d}", 38, color, 700, "start", MONO)
                + text(x + 66, y, name, 31, p["ink"], 700)
            )
            if item.get("_placeholder"):
                body += text(x + 220, y + 170, "…", 130, p["muted"], 500, "middle", SANS) + text(x + 220, y + 250, "未列入展示范围", 27, p["muted"], 500, "middle")
            elif item.get("_masked"):
                body += (
                    text(x, y + 158, item.get("_sessions_display", "…"), 58, p["ink"], 700)
                    + text(x, y + 230, item.get("_hours_display", "…"), 46, color, 700)
                    + multi_text(x, y + 302, excerpt_lines(item.get("summary", "部分信息已隐藏"), 18, 2), 24, p["muted"], 400, 1.5)
                )
            else:
                body += (
                    text(x, y + 170, str(item["sessions"]), 112, p["ink"], 700, "start", SANS, -5)
                    + text(x + 188, y + 160, "会话", 23, p["muted"], 500)
                    + text(x + 436, y + 172, f"{item['hours']:.1f} h", 50, color, 700, "end", SANS, -1)
                    + line(x, y + 226, x + 456, y + 226, base + 0.7 + index * 0.1, static, p["line"], 2)
                    + multi_text(x, y + 296, excerpt_lines(item["summary"], 32, 2), 24, p["ink2"], 400, 1.58)
                )
            parts.append(rise(body, base + 0.56 + index * 0.12, 0.72, static, 0, 36))
        parts.append(cutout_image("cutouts/orvane-fold.png", 394, 856, 112, 110, base + 0.94, static, rotate=-4, settle=True))
        parts.append(cutout_image("cutouts/orvane-ink-strip.png", 878, 852, 126, 45, base + 0.82, static, rotate=-3, motion="zoom"))
        parts.append(cutout_image("cutouts/orvane-sage-disc.png", 404, 1462, 84, 87, base + 1.16, static, motion="pop"))
        parts.append(cutout_image("cutouts/orvane-fold.png", 872, 1468, 122, 120, base + 1.28, static, rotate=5, settle=True))
        parts.append(line(64, 1700, 1016, 1700, base + 1.34, static, p["ink"], 2))
        parts.append(fade(text(64, 1792, "RED = PROJECTS / BLACK = SUPPORTING SYSTEM", 18, p["muted"], 700, "start", MONO, 1.2), base + 1.44, 0.52, static))
        return "".join(parts)

    if screen == 5:
        slots = product_slots(data)
        parts.append(orvane_heading(p, "06", "产品 / INDEX", "图版式索引，保持两列对齐。", base, static))
        for index, name in enumerate(slots[:8]):
            col = index % 2
            row = index // 2
            x = 64 if col == 0 else 560
            y = 464 + row * 286
            color = p["accent"] if index % 3 == 0 else p["ink"]
            parts.append(fade(text(x, y, f"{index + 1:02d}", 26, color, 700, "start", MONO), base + 0.54 + index * 0.06, 0.42, static))
            parts.append(fade(text(x + 30, y + 78, truncate_units(name, 22), 37, p["ink"], 700), base + 0.58 + index * 0.06, 0.48, static))
            parts.append(line(x, y + 112, x + 428, y + 112, base + 0.58 + index * 0.06, static, p["line"], 2))
        parts.append(fade(text(64, 1650, "+ 还有更多项目…", 48, p["accent"], 700), base + 1.28, 0.58, static))
        parts.append(fade(text(64, 1712, "核心项目决定方向，更多项目补足宽度。", 32, p["muted"], 400), base + 1.38, 0.52, static))
        parts.append(cutout_image("cutouts/orvane-ink-strip.png", 64, 1466, 420, 149, base + 0.94, static, rotate=-2, motion="zoom"))
        parts.append(fade(text(520, 1558, "INK / INDEX PROOF", 18, p["muted"], 700, "start", MONO, 1.1), base + 1.12, 0.48, static))
        parts.append(cutout_image("cutouts/orvane-sage-disc.png", 922, 1480, 86, 89, base + 1.2, static, motion="pop"))
        return "".join(parts)

    if screen == 6:
        groups = [
            ("AI · Skill · Agent", "01", group_items(data, "AI · Skill · Agent"), 432),
            ("内容与品牌", "02", group_items(data, "内容与品牌"), 860),
            ("游戏 · 3D · 实验", "03", group_items(data, "游戏 · 3D · 实验"), 1288),
        ]
        parts.append(orvane_heading(p, "07", "方法 / METHOD", "工具、内容与实验，让系统保持可玩。", base, static))
        parts.append(cutout_image("cutouts/orvane-fold.png", 878, 140, 130, 128, base + 0.46, static, rotate=4, settle=True))
        for index, (title, number, items, y) in enumerate(groups):
            x = 64 + index * 304
            parts.append(fade(text(x, y, number, 26, p["accent"], 700, "start", MONO), base + 0.54 + index * 0.12, 0.42, static))
            parts.append(rise(text(x, y + 70, title, 35, p["ink"], 700), base + 0.58 + index * 0.12, 0.62, static, 0, 28))
            parts.append(line(x, y + 104, x + 272, y + 104, base + 0.6 + index * 0.12, static, p["ink"], 2))
            for item_index, item in enumerate(items[:6]):
                parts.append(fade(text(x, y + 150 + item_index * 54, truncate_units(item, 12), 32, p["ink2"], 500), base + 0.72 + index * 0.12 + item_index * 0.035, 0.36, static))
        parts.append(cutout_image("cutouts/orvane-ink-strip.png", 728, 1728, 260, 92, base + 1.28, static, rotate=-2, motion="zoom"))
        parts.append(cutout_image("cutouts/orvane-bookmark.png", 64, 1590, 82, 148, base + 1.2, static, rotate=3, settle=True, opacity=0.94))
        parts.append(fade(text(64, 1802, "省略号背后，是完整保留的年度工作记录。", 32, p["muted"], 400), base + 1.4, 0.52, static))
        return "".join(parts)

    parts.append(fade(text(64, 96, "FIG. 09  /  CONTINUE", 22, p["ink"], 700, "start", MONO, 1.5), base + 0.08, 0.54, static))
    parts.append(line(64, 126, 1016, 126, base + 0.12, static, p["ink"], 2))
    parts.append(rise(text(54, 438, "继续，", 170, p["ink"], 700, "start", SANS, -6), base + 0.2, 0.86, static, 0, 52))
    parts.append(rise(text(54, 612, "把想法做成作品。", 112, p["ink"], 700, "start", SANS, -4), base + 0.36, 0.86, static, 0, 52))
    parts.append(cutout_image("cutouts/orvane-fold.png", 722, 206, 278, 274, base + 0.64, static, rotate=2, settle=True))
    parts.append(fade(text(722, 516, "PLATE 09 / FOLD", 16, p["muted"], 700, "start", MONO, 1.1), base + 0.82, 0.48, static))
    parts.append(line(64, 700, 1016, 700, base + 0.64, static, p["accent"], 7))
    parts.append(rise(text(64, 850, "2026  →  2027", 74, p["accent"], 700), base + 0.84, 0.74, static, 0, 34))
    parts.append(fade(text(64, 1010, "Codex 没有替我做决定。", 48, p["ink"], 700), base + 1.02, 0.62, static))
    parts.append(fade(text(64, 1084, "它把“想到了”，缩短成“做出来了”。", 43, p["ink2"], 500), base + 1.14, 0.62, static))
    parts.append(cutout_image("cutouts/orvane-ink-strip.png", 64, 1410, 540, 192, base + 1.08, static, rotate=-2, motion="zoom"))
    parts.append(fade(text(64, 1668, "END MATTER / INK PROOF", 18, p["muted"], 700, "start", MONO, 1.1), base + 1.28, 0.48, static))
    parts.append(cutout_image("cutouts/orvane-sage-disc.png", 884, 1458, 112, 116, base + 1.32, static, motion="pop"))
    parts.append(fade(text(64, 1760, f"2026 / {totals['valid_top_level_sessions']} 次提问之后，继续。", 32, p["muted"], 700, "start", MONO), base + 1.4, 0.52, static))
    return "".join(parts)


def quad_rotated(body: str, rotate: float, cx: float, cy: float) -> str:
    if not rotate:
        return body
    return f'<g transform="rotate({fmt(rotate)} {fmt(cx)} {fmt(cy)})">{body}</g>'


def quad_metric_card(
    p: dict,
    x: float,
    y: float,
    w: float,
    h: float,
    value: str,
    unit: str,
    label: str,
    note: str,
    bg: str,
    fg: str,
    sub: str,
    accent: str,
    border: str | None,
    rotate: float,
    base: float,
    static: bool,
):
    body = (
        f'<rect x="{fmt(x)}" y="{fmt(y)}" width="{fmt(w)}" height="{fmt(h)}" rx="26" '
        f'fill="{bg}"' + (f' stroke="{border}" stroke-width="4"' if border else "") + "/>"
        + text(x + 32, y + 60, label, 32, sub, 600)
        + text(x + 30, y + 204, value, 118, fg, 700, "start", SANS, -5)
        + text(x + w - 34, y + 200, unit, 30, accent, 700, "end", MONO)
        + line(x + 32, y + 228, x + w - 32, y + 228, base + 0.2, static, accent, 4, opacity=0.72)
        + text(x + 32, y + 270, note, 32, sub, 500)
    )
    return rise(quad_rotated(body, rotate, x + w / 2, y + h / 2), base, 0.76, static, 0, 34)


def draw_quad_screen(screen: int, data: dict, static: bool) -> str:
    p = palette("quad-montage", screen)
    totals = data["totals"]
    months = data["monthly"]
    categories = sorted(data["categories"], key=lambda item: -item["sessions"])
    facts = year_facts(data)
    base = screen * SCREEN_SECONDS
    cream = p["panel2"]
    ink = p["ink"]
    sub = p["ink2"]
    orange = p["accent"]
    dark = p["accent2"]
    parts = [f'<rect width="1080" height="1920" fill="{p["bg"]}"/>']

    if screen == 7:
        return draw_activity_page("quad-montage", data, static)

    if screen == 0:
        parts.append(f'<rect x="556" y="0" width="524" height="620" fill="{orange}"/>')
        parts.append(halftone_dots(64, 640, 4, 8, 16, 2.2, orange, 0.2))
        parts.append(fade(text(64, 92, "CODEX / ANNUAL FILM / 2026", 20, ink, 700, "start", MONO, 1.3), 0.1, 0.46, static))
        parts.append(letter_stagger(str(totals["valid_top_level_sessions"]), 48, 382, 232, ink, 700, "start", SANS, -10, 0.36, 0.09, 0.42, static))
        parts.append(fade(text(64, 448, "次协作，四个窗口同时推进。", 32, ink, 600), 0.42, 0.54, static))
        parts.append(fade(text(64, 502, "一部按章节剪出的年度短片。", 32, sub, 500), 0.52, 0.52, static))
        window_card = (
            f'<rect x="606" y="116" width="384" height="470" rx="22" fill="{cream}" stroke="{ink}" stroke-width="4"/>'
            + cutout_image("cutouts/quad-terminal.png", 630, 148, 336, 271, 0, True)
            + text(634, 476, "LOCAL BUILD", 20, orange, 700, "start", MONO, 1.2)
            + text(634, 522, "4 WINDOWS / 1 RELEASE", 18, ink, 700, "start", MONO, 1.1)
        )
        parts.append(rise(quad_rotated(window_card, 2.5, 798, 351), 0.44, 0.8, static, 0, 36))
        parts.append(rise(f'<rect x="0" y="690" width="1080" height="128" fill="{dark}"/>', 0.56, 0.7, static, 0, 28))
        parts.append(fade(text(64, 770, "PROMPT → RENDER → SHIP → REPEAT", 46, cream, 700), 0.7, 0.52, static))
        parts.append(cutout_image("cutouts/quad-browser.png", 66, 884, 310, 235, 0.72, static, rotate=-4, settle=True))
        parts.append(fade(text(78, 1162, "01 / BROWSER — SHIP THE PAGE", 16, sub, 700, "start", MONO, 1.1), 0.92, 0.46, static))
        parts.append(cutout_image("cutouts/quad-check.png", 420, 912, 210, 230, 0.84, static, rotate=6, settle=True))
        parts.append(fade(text(432, 1170, "APPROVED / SHIPPED", 15, sub, 700, "start", MONO, 1.1), 0.98, 0.46, static))
        readme = (
            f'<rect x="660" y="890" width="356" height="300" rx="24" fill="{dark}"/>'
            + text(692, 942, "README / 2026", 18, orange, 700, "start", MONO, 1.2)
            + text(692, 1004, f"{totals['valid_top_level_sessions']} sessions", 32, cream, 600, "start", MONO)
            + text(692, 1050, f"{totals['active_days']} active days", 32, cream, 600, "start", MONO)
            + text(692, 1096, f"{totals['normalized_workspaces']} sites", 32, cream, 600, "start", MONO)
            + text(692, 1142, f"{totals['own_or_collaborative_git_repositories']} repositories", 28, cream, 600, "start", MONO)
        )
        parts.append(rise(readme, 0.98, 0.74, static, 0, 32))
        metrics = [
            (str(totals["valid_top_level_sessions"]), "次协作"),
            (str(totals["active_days"]), "个活跃日"),
            (str(totals["normalized_workspaces"]), "个工作现场"),
            (str(round(totals["codex_turn_runtime_hours"])), "小时运行"),
        ]
        for index, (value, label) in enumerate(metrics):
            x = 64 + index * 238
            parts.append(fade(text(x, 1410, value, 62, ink, 700, "start", SANS, -3), 1.14 + index * 0.07, 0.54, static))
            parts.append(fade(text(x, 1454, label, 32, sub, 500), 1.2 + index * 0.07, 0.5, static))
        parts.append(rise(f'<rect x="0" y="1620" width="1080" height="300" fill="{orange}"/>', 1.26, 0.72, static, 0, 30))
        parts.append(rise(text(64, 1742, "2026 → 2027", 84, ink, 700, "start", SANS, -4), 1.36, 0.66, static, 0, 28))
        parts.append(fade(text(64, 1808, "一年拍完，明年继续。", 32, ink, 600), 1.5, 0.52, static))
        parts.append(fade(text(1016, 1738, "CUT / 09 CHAPTERS", 18, ink, 700, "end", MONO, 1.2), 1.5, 0.46, static))
        parts.append(cutout_image("cutouts/quad-burst.png", 904, 1244, 126, 122, 1.3, static, rotate=8, settle=True, opacity=0.96))
        return "".join(parts)

    if screen == 1:
        parts.append(f'<rect x="0" y="0" width="1080" height="420" fill="{orange}"/>')
        parts.append(fade(text(64, 92, "SCALE / 年度尺度", 20, ink, 700, "start", MONO, 1.3), 0.1, 0.46, static))
        parts.append(fade(text(1016, 96, "4 NUMBERS / ONE YEAR", 18, ink, 700, "end", MONO, 1.2), 0.14, 0.46, static))
        parts.append(rise(text(48, 306, "SCALE.", 152, ink, 700, "start", SANS, -7), 0.2, 0.82, static, 0, 42))
        parts.append(fade(text(64, 364, "口径不同，放在同一张片场里。", 32, ink, 600), 0.42, 0.52, static))
        metrics = [
            (str(totals["valid_top_level_sessions"]), "次", "有效顶层会话", f"{facts['months']} 个月 · 日均约 {facts['avg']:.1f} 次"),
            (str(totals["active_days"]), "天", "有记录的日子", f"占记录周期约 {facts['active_ratio']:.1f}%"),
            (str(totals["normalized_workspaces"]), "个", "工作现场", f"另有 {totals['raw_working_directories']} 个原始目录"),
            (str(round(totals["codex_turn_runtime_hours"])), "h", "回合运行时长", "包含等待与并行"),
        ]
        cards = [
            (64, 470, 470, 310, -2.0, cream, ink, sub, orange, ink, 0.52),
            (560, 500, 456, 310, 2.0, dark, cream, "#C6B9AC", orange, None, 0.62),
            (110, 840, 470, 300, 1.5, orange, cream, "#FFE2D3", ink, None, 0.72),
            (600, 870, 420, 300, -2.5, cream, ink, sub, orange, ink, 0.82),
        ]
        for index, (x, y, w, h, rotate, bg, fg, card_sub, accent, border, delay) in enumerate(cards):
            value, unit, label, note = metrics[index]
            parts.append(quad_metric_card(p, x, y, w, h, value, unit, label, note, bg, fg, card_sub, accent, border, rotate, base + delay, static))
        parts.append(cutout_image("cutouts/quad-browser.png", 800, 138, 220, 167, base + 0.42, static, rotate=4, settle=True))
        parts.append(line(64, 1240, 1016, 1240, base + 0.94, static, ink, 3))
        parts.append(fade(text(64, 1416, str(totals["workspaces_with_at_least_3_sessions"]), 164, ink, 700, "start", SANS, -7), base + 1.04, 0.62, static))
        parts.append(fade(text(64, 1476, "个工作现场形成 3 次以上持续会话", 32, sub, 500), base + 1.14, 0.5, static))
        parts.append(fade(text(650, 1416, str(totals["own_or_collaborative_git_repositories"]), 164, orange, 700, "start", SANS, -7), base + 1.1, 0.62, static))
        parts.append(fade(text(650, 1476, "个自有 / 协作 Git 仓库", 32, sub, 500), base + 1.2, 0.5, static))
        parts.append(fade(text(64, 1628, "四个口径，互相校准。", 34, ink, 700), base + 1.26, 0.52, static))
        parts.append(cutout_image("cutouts/quad-tape.png", 68, 1508, 208, 59, base + 1.32, static, rotate=-3, settle=True, opacity=0.95))
        parts.append(fade(text(64, 1840, "LOCAL / DETERMINISTIC / 2026", 17, sub, 700, "start", MONO, 1.1), base + 1.38, 0.46, static))
        return "".join(parts)

    if screen == 2:
        max_sessions = max(item["sessions"] for item in months)
        parts.append(f'<rect x="0" y="760" width="1080" height="840" fill="{orange}"/>')
        parts.append(fade(text(64, 92, "RHYTHM / 月度节奏", 20, ink, 700, "start", MONO, 1.3), 0.1, 0.46, static))
        parts.append(rise(text(50, 268, "逐月展开。", 108, ink, 700, "start", SANS, -5), 0.2, 0.78, static, 0, 38))
        parts.append(fade(text(64, 336, month_note(data), 27, sub, 500), 0.42, 0.52, static))
        parts.append(cutout_image("cutouts/quad-browser.png", 806, 108, 220, 167, 0.46, static, rotate=4, settle=True))
        parts.append(fade(text(806, 322, "MONTHLY / VOLUME", 15, sub, 700, "start", MONO, 1.1), 0.66, 0.46, static))
        parts.append(fade(text(64, 830, f"{month_range_label(data)} / SESSIONS", 19, cream, 700, "start", MONO, 1.2), 0.56, 0.46, static))
        parts.append(fade(text(1016, 830, f"{facts['peak_month']} 月峰值 {max_sessions} 次", 22, ink, 700, "end"), 0.62, 0.46, static))
        baseline = 1460
        chart_left, chart_right = 108, 1040
        step = (chart_right - chart_left) / max(1, len(months))
        bar_w = min(66, step * 0.60)
        for index, item in enumerate(months):
            bx = chart_left + index * step + (step - bar_w) / 2
            height = 86 + 450 * item["sessions"] / max_sessions
            color = cream if index % 2 == 0 else dark
            parts.append(bar_height(bx, baseline, bar_w, height, color, base + 0.62 + index * 0.07, static, 10))
            parts.append(fade(text(bx + bar_w / 2, baseline - height - 18, str(item["sessions"]), 26, ink, 700, "middle", MONO), base + 0.8 + index * 0.06, 0.42, static))
            parts.append(fade(text(bx + bar_w / 2, baseline + 52, item["month"] + "月", 26, ink, 700, "middle"), base + 0.86 + index * 0.06, 0.42, static))
        parts.append(fade(text(258, 1694, "一句总结：每一次起伏，都保留在同一张图里。", 34, ink, 700), base + 1.24, 0.54, static))
        parts.append(cutout_image("cutouts/quad-check.png", 64, 1560, 148, 162, base + 1.14, static, rotate=-6, settle=True))
        parts.append(cutout_image("cutouts/quad-arrow.png", 880, 1674, 136, 96, base + 1.28, static, rotate=5, settle=True, opacity=0.94))
        parts.append(fade(text(64, 1840, f"RHYTHM / {len(months)} MONTHS / ONE TAKE", 17, sub, 700, "start", MONO, 1.1), base + 1.38, 0.46, static))
        return "".join(parts)

    if screen == 3:
        total = sum(item["sessions"] for item in categories)
        pct = round(categories[0]["sessions"] / total * 100)
        parts.append(f'<rect x="0" y="800" width="1080" height="1120" fill="{dark}"/>')
        parts.append(fade(text(64, 92, "ATTENTION / 时间去向", 20, ink, 700, "start", MONO, 1.3), 0.1, 0.46, static))
        parts.append(rise(text(40, 556, f"{pct}%", 244, ink, 700, "start", SANS, -8), 0.2, 0.82, static, 0, 42))
        parts.append(fade(text(64, 634, "流向产品开发", 40, ink, 700), 0.46, 0.52, static))
        parts.append(fade(text(66, 688, f"{categories[0]['sessions']} / {total} 次有效会话", 32, sub, 600, "start", MONO), 0.56, 0.48, static))
        parts.append(cutout_image("cutouts/quad-browser.png", 790, 142, 230, 175, 0.44, static, rotate=-4, settle=True))
        parts.append(fade(text(790, 352, "WINDOW / ATTENTION", 15, sub, 700, "start", MONO, 1.1), 0.64, 0.46, static))
        parts.append(fade(text(64, 880, f"{len(categories)} 个方向，按会话排。", 32, cream, 700), 0.66, 0.48, static))
        max_sessions = categories[0]["sessions"]
        for index, item in enumerate(categories):
            y = 950 + index * 104
            color = orange if index == 0 else cream
            parts.append(fade(text(64, y + 30, item["name"], 32, cream, 600), base + 0.72 + index * 0.05, 0.42, static))
            parts.append(fade(text(1016, y + 31, str(item["sessions"]), 32, color, 700, "end", MONO), base + 0.76 + index * 0.05, 0.42, static))
            parts.append(line(430, y + 16, 980, y + 16, base + 0.74 + index * 0.05, static, "#3C322B", 8))
            parts.append(bar_width(430, y + 11, 550 * item["sessions"] / max_sessions, 10, color, base + 0.82 + index * 0.05, static, 5))
        parts.append(fade(text(330, 1700, "记录注意力，不冒充成果。", 32, cream, 700), base + 1.24, 0.52, static))
        parts.append(fade(text(330, 1754, f"前两大方向合计约 {facts['top_two']}%。", 32, orange, 600), base + 1.32, 0.48, static))
        parts.append(fade(text(330, 1830, "READOUT / 2026", 16, "#A99C8F", 700, "start", MONO, 1.1), base + 1.38, 0.44, static))
        parts.append(cutout_image("cutouts/quad-scissors.png", 86, 1624, 200, 117, base + 1.34, static, rotate=-9, settle=True, opacity=0.92))
        return "".join(parts)

    if screen == 4:
        slots = project_slots(data)
        parts.append(fade(text(64, 92, "CORE PROJECTS / 核心项目", 20, ink, 700, "start", MONO, 1.3), 0.1, 0.46, static))
        parts.append(rise(text(50, 248, "FOUR CUTS.", 118, ink, 700, "start", SANS, -6), 0.2, 0.8, static, 0, 40))
        parts.append(fade(text(64, 312, "四段主线，错拍叠进同一本年度短片。", 27, sub, 500), 0.42, 0.52, static))
        parts.append(cutout_image("cutouts/quad-check.png", 886, 106, 136, 149, 0.5, static, rotate=8, settle=True))
        specs = [
            (64, 390, 820, cream, ink, sub, orange, ink, -1.2),
            (250, 690, 760, orange, cream, "#FFE2D3", ink, None, 1.4),
            (64, 990, 860, dark, cream, "#C6B9AC", orange, None, 0.8),
            (200, 1290, 800, cream, ink, sub, orange, ink, -1.0),
        ]
        for index, (item, (x, y, w, bg, fg, card_sub, accent, border, rotate)) in enumerate(zip(slots, specs)):
            name = truncate_units(item.get("_display_name") or item.get("name", "…"), 28)
            body = (
                f'<rect x="{fmt(x)}" y="{fmt(y)}" width="{fmt(w)}" height="280" rx="24" fill="{bg}"'
                + (f' stroke="{border}" stroke-width="4"' if border else "")
                + "/>"
                + text(x + 34, y + 48, f"PROJECT 0{index + 1}", 18, accent, 700, "start", MONO, 1.2)
                + text(x + 32, y + 116, name, 34, fg, 700)
            )
            if item.get("_placeholder"):
                body += text(x + 32, y + 208, "…", 76, card_sub, 500) + text(x + 130, y + 200, "未列入本次展示范围", 26, card_sub, 500)
            elif item.get("_masked"):
                body += (
                    text(x + 32, y + 198, item.get("_sessions_display", "…"), 44, fg, 700)
                    + text(x + 250, y + 198, item.get("_hours_display", "…"), 36, accent, 700)
                    + text(x + 34, y + 252, excerpt_lines(item.get("summary", "部分信息已隐藏"), 34, 1)[0], 20, card_sub, 500)
                )
            else:
                body += (
                    text(x + 32, y + 216, str(item["sessions"]), 76, fg, 700, "start", SANS, -4)
                    + text(x + 176, y + 206, "会话", 21, card_sub, 500)
                    + text(x + 256, y + 210, f"{item['hours']:.1f} h", 47, accent, 700)
                    + text(x + 34, y + 258, excerpt_lines(item["summary"], 34, 1)[0], 20, card_sub, 500)
                )
            parts.append(rise(quad_rotated(body, rotate, x + w / 2, y + 140), base + 0.5 + index * 0.1, 0.74, static, 0, 34))
        parts.append(line(64, 1632, 1016, 1632, base + 1.16, static, ink, 3))
        parts.append(fade(text(64, 1710, "FOUR PROJECTS / ONE CONTINUOUS CUT", 19, sub, 700, "start", MONO, 1.2), base + 1.22, 0.48, static))
        parts.append(fade(text(64, 1780, "持续回来，才形成真正主线。", 32, ink, 700), base + 1.28, 0.5, static))
        parts.append(fade(text(64, 1840, "RESTRICTED VIEW" if restricted(data) else "2026 / LOCAL RECORD", 16, sub, 700, "start", MONO, 1.1), base + 1.34, 0.44, static))
        return "".join(parts)

    if screen == 5:
        slots = product_slots(data)
        parts.append(f'<rect x="0" y="0" width="1080" height="360" fill="{orange}"/>')
        parts.append(fade(text(64, 84, "PRODUCT INDEX / 产品索引", 20, ink, 700, "start", MONO, 1.3), 0.1, 0.46, static))
        parts.append(rise(text(48, 256, "INDEX.", 132, ink, 700, "start", SANS, -6), 0.2, 0.8, static, 0, 38))
        parts.append(fade(text(570, 238, f"{len(slots[:8])} 个产品方向 / 2026", 30, ink, 700), 0.42, 0.52, static))
        parts.append(fade(text(64, 328, "沿年度记录排列，省略号就是公开边界。", 32, ink, 600), 0.5, 0.5, static))
        parts.append(cutout_image("cutouts/quad-terminal.png", 792, 46, 224, 181, 0.44, static, rotate=-3, settle=True))
        parts.append(fade(text(792, 274, "ASSET / SHOW", 14, ink, 700, "start", MONO, 1.1), 0.62, 0.44, static))
        palette_cards = [
            (cream, ink, sub, orange, ink),
            (orange, cream, "#FFE2D3", ink, None),
            (dark, cream, "#C6B9AC", orange, None),
            (cream, ink, sub, orange, ink),
        ]
        for index, name in enumerate(slots[:8]):
            col = 0 if index < 4 else 1
            row = index % 4
            x = 64 if col == 0 else 556
            w = 430 if col == 0 else 460
            y = 420 + row * 308 + (0 if col == 0 else 60)
            bg, fg, card_sub, accent, border = palette_cards[(index + (1 if col else 0)) % 4]
            safe = truncate_units(name, 22)
            body = (
                f'<rect x="{fmt(x)}" y="{fmt(y)}" width="{fmt(w)}" height="260" rx="24" fill="{bg}"'
                + (f' stroke="{border}" stroke-width="4"' if border else "")
                + "/>"
                + text(x + 30, y + 46, f"{index + 1:02d}", 22, accent, 700, "start", MONO, -1)
                + text(x + 30, y + 120, safe, 34, fg, 700)
                + line(x + 30, y + 150, x + w - 30, y + 150, base + 0.2, static, accent, 3, opacity=0.72)
                + text(x + 30, y + 218, "…" if safe == "…" else "SHOW / VERIFIED", 15, card_sub, 700, "start", MONO, 1.1)
            )
            parts.append(rise(quad_rotated(body, -1.2 if col == 0 else 1.2, x + w / 2, y + 130), base + 0.5 + index * 0.055, 0.66, static, 0, 30))
        parts.append(cutout_image("cutouts/quad-check.png", 884, 1690, 120, 131, base + 1.06, static, rotate=6, settle=True))
        parts.append(fade(text(64, 1810, "省略号与区间，也是公开边界的一部分。", 32, ink, 700), base + 1.2, 0.5, static))
        return "".join(parts)

    if screen == 6:
        groups = [
            ("01 / AGENT", "AI · Skill · Agent", group_items(data, "AI · Skill · Agent")),
            ("02 / STORY", "内容与品牌", group_items(data, "内容与品牌")),
            ("03 / PLAY", "游戏 · 3D · 实验", group_items(data, "游戏 · 3D · 实验")),
        ]
        parts.append(fade(text(64, 92, "TOOLS / STORY / PLAY", 20, ink, 700, "start", MONO, 1.3), 0.1, 0.46, static))
        parts.append(rise(text(50, 262, "不止四条主线。", 100, ink, 700, "start", SANS, -5), 0.2, 0.78, static, 0, 38))
        parts.append(fade(text(64, 326, "工具、内容与实验，让系统保持可玩。", 32, sub, 500), 0.42, 0.52, static))
        strip_specs = [
            (420, orange, ink, "#5E3424", None, -0.8),
            (790, dark, cream, "#C6B9AC", None, 0.8),
            (1160, cream, ink, sub, ink, -0.6),
        ]
        for index, ((label, title, items), (y, bg, fg, card_sub, border, rotate)) in enumerate(zip(groups, strip_specs)):
            body = (
                f'<rect x="64" y="{y}" width="952" height="340" rx="24" fill="{bg}"'
                + (f' stroke="{border}" stroke-width="4"' if border else "")
                + "/>"
                + text(98, y + 58, label, 20, fg, 700, "start", MONO, 1.2)
                + text(98, y + 128, title, 40, fg, 700)
            )
            for item_index, item in enumerate(items[:6]):
                col = item_index % 2
                row = item_index // 2
                body += text(98 + col * 470, y + 204 + row * 56, "· " + truncate_units(item, 15), 32, fg if col == 0 else card_sub, 600)
            parts.append(rise(quad_rotated(body, rotate, 540, y + 170), base + 0.52 + index * 0.12, 0.72, static, 0, 32))
        parts.append(fade(text(64, 1620, "主线和支线，共用同一套节拍。", 32, ink, 700), base + 1.02, 0.52, static))
        parts.append(fade(text(64, 1690, "省略号背后，是完整保留的年度工作记录。", 32, sub, 500), base + 1.1, 0.48, static))
        parts.append(fade(text(64, 1820, "TOOLS / PLAY / METHOD", 17, sub, 700, "start", MONO, 1.1), base + 1.24, 0.46, static))
        return "".join(parts)

    parts = [f'<rect width="1080" height="1920" fill="{dark}"/>']
    parts.append(rise(f'<rect x="0" y="0" width="1080" height="240" fill="{orange}"/>', 0.12, 0.68, static, 0, 26))
    parts.append(fade(text(64, 150, "FINAL CUT / 2026 → 2027", 54, ink, 700, "start", SANS, -2), 0.22, 0.52, static))
    parts.append(fade(text(1016, 112, "END / NOT END", 16, ink, 700, "end", MONO, 1.1), 0.26, 0.46, static))
    parts.append(rise(text(48, 492, "BUILD.", 158, cream, 700, "start", SANS, -6), 0.3, 0.74, static, 0, 38))
    parts.append(rise(text(430, 668, "SHIP.", 158, orange, 700, "start", SANS, -6), 0.42, 0.74, static, 0, 38))
    parts.append(rise(text(78, 844, "LEARN.", 158, cream, 700, "start", SANS, -6), 0.54, 0.74, static, 0, 38))
    parts.append(rise(text(430, 1016, "REPEAT.", 126, orange, 700, "start", SANS, -5), 0.66, 0.74, static, 0, 38))
    parts.append(cutout_image("cutouts/quad-terminal.png", 744, 274, 284, 230, 0.7, static, rotate=4, settle=True))
    parts.append(fade(text(64, 1224, "Codex 没有替我做决定。", 36, cream, 700), base + 0.96, 0.54, static))
    parts.append(fade(text(64, 1284, "它把“想到了”，缩短成“做出来了”。", 30, "#B9AEA1", 500), base + 1.04, 0.54, static))
    parts.append(fade(text(64, 1402, "2026 → 2027 / KEEP THE WINDOWS OPEN", 18, orange, 700, "start", MONO, 1.2), base + 1.14, 0.48, static))
    parts.append(fade(text(64, 1810, "CUT / PRINT / SHIP / REPEAT", 17, "#A99C8F", 700, "start", MONO, 1.1), base + 1.3, 0.46, static))
    return "".join(parts)


def parasol_leaf(x, y, size, color, rotate=0, opacity=1.0, vein="#7A3524"):
    s = size / 64.0
    return (
        f'<g transform="translate({fmt(x)} {fmt(y)}) rotate({fmt(rotate)}) scale({fmt(s)})" opacity="{fmt(opacity)}">'
        f'<path d="M 0 0 C 14 -24 40 -26 62 -4 C 40 20 14 18 0 0 Z" fill="{color}"/>'
        f'<path d="M -16 12 C 2 6 22 0 58 -4" fill="none" stroke="{vein}" stroke-width="2.4" opacity="0.5"/>'
        f'<path d="M 10 -2 L 22 -13 M 20 2 L 32 11 M 32 -4 L 42 -13" fill="none" stroke="{vein}" stroke-width="1.5" opacity="0.38"/>'
        "</g>"
    )


def parasol_leaf_cluster(x, y, scale, rotate, colors, opacity=0.9):
    parts = [
        f'<g transform="translate({fmt(x)} {fmt(y)}) rotate({fmt(rotate)}) scale({fmt(scale)})" opacity="{fmt(opacity)}">',
        '<path d="M 0 0 C 60 -10 120 -6 180 14" fill="none" stroke="#5C3B2B" stroke-width="4" stroke-linecap="round"/>',
        '<path d="M 44 -6 C 60 -26 80 -30 98 -22 M 96 -2 C 112 -22 134 -24 150 -14 M 136 6 C 150 -8 166 -8 180 2" fill="none" stroke="#5C3B2B" stroke-width="2.4" stroke-linecap="round"/>',
    ]
    for lx, ly, size, rot, color in [
        (20, -16, 30, -30, colors[0]),
        (56, -30, 28, -12, colors[1]),
        (84, -34, 24, 8, colors[2]),
        (104, -22, 30, -24, colors[0]),
        (140, -26, 26, -6, colors[1]),
        (128, 10, 24, 26, colors[0]),
    ]:
        parts.append(parasol_leaf(lx, ly, size, color, rot, 1.0))
    parts.append("</g>")
    return "".join(parts)


def parasol_tape(x: float, y: float, width: float, angle: float, color: str = "#E9B36F", opacity: float = 0.72):
    return (
        f'<g transform="rotate({fmt(angle)} {fmt(x + width / 2)} {fmt(y + 13)})" opacity="{fmt(opacity)}">'
        f'<rect x="{fmt(x)}" y="{fmt(y)}" width="{fmt(width)}" height="26" rx="3" fill="{color}"/>'
        f'<path d="M {fmt(x + 8)} {fmt(y + 8)} H {fmt(x + width - 8)} M {fmt(x + 8)} {fmt(y + 18)} H {fmt(x + width - 18)}" '
        'stroke="#FFF8E9" stroke-width="1.5" opacity="0.48"/>'
        "</g>"
    )


def parasol_red_circle(cx: float, cy: float, rx: float, ry: float, base: float, static: bool) -> str:
    """Hand-drawn red pencil circle used for the calendar peak-day transition."""
    path = (
        f"M {fmt(-rx)} 0 "
        f"C {fmt(-rx * 0.86)} {fmt(-ry * 1.14)} {fmt(rx * 0.72)} {fmt(-ry * 1.18)} {fmt(rx * 0.96)} {fmt(-ry * 0.12)} "
        f"C {fmt(rx * 1.1)} {fmt(ry * 0.82)} {fmt(rx * 0.52)} {fmt(ry * 1.18)} {fmt(-rx * 0.08)} {fmt(ry * 1.08)} "
        f"C {fmt(-rx * 0.88)} {fmt(ry * 1.04)} {fmt(-rx * 1.12)} {fmt(ry * 0.26)} {fmt(-rx * 0.88)} {fmt(-ry * 0.38)}"
    )
    dash = 'stroke-dasharray="420" stroke-dashoffset="420"' if not static else ""
    opacity = "1" if static else "0"
    anim = (
        ""
        if static
        else (
            f'<animate attributeName="opacity" values="0;1;1" keyTimes="0;0.16;1" begin="{fmt(base + 0.42)}s" dur="1.3s" fill="freeze"/>'
            f'<animate attributeName="stroke-dashoffset" values="420;0" begin="{fmt(base + 0.42)}s" dur="0.78s" fill="freeze" {EASE}/>'
        )
    )
    return (
        f'<g transform="translate({fmt(cx)} {fmt(cy)}) rotate(-7)" opacity="{opacity}">'
        f'<path d="{path}" fill="none" stroke="#B8401E" stroke-width="6" stroke-linecap="round" {dash}>{anim}</path>'
        f'<path d="{path}" fill="none" stroke="#D36D43" stroke-width="2.5" stroke-linecap="round" opacity="0.72" '
        'transform="translate(3 -2) rotate(2)"/>'
        "</g>"
    )


def parasol_light_band(y: float, base: float, static: bool, *, delay: float = 0.0, reverse: bool = False) -> str:
    direction = -1 if reverse else 1
    start = 1140 * direction
    end = -1140 * direction
    shapes = (
        '<polygon points="0,0 760,0 1010,86 250,86" fill="#FFF2CC" opacity="0.36"/>'
        '<polygon points="240,38 880,38 1020,92 380,92" fill="#F1B17A" opacity="0.24"/>'
    )
    if static:
        return (
            f'<g transform="translate({fmt(300 if not reverse else 760)} {fmt(y)}) rotate(-12 470 72)">'
            + shapes
            + "</g>"
        )
    return (
        '<g opacity="0">'
        f'<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;0.12;0.7;1" begin="{fmt(base + delay)}s" dur="1.65s" fill="freeze"/>'
        f'<g transform="translate({fmt(start)} {fmt(y)})">'
        f'<g transform="rotate(-12 470 72)">{shapes}</g>'
        f'<animateTransform attributeName="transform" type="translate" values="{fmt(start)} {fmt(y)};{fmt(end)} {fmt(y)}" '
        f'begin="{fmt(base + delay)}s" dur="1.65s" fill="freeze" calcMode="spline" keySplines="0.16 1 0.3 1"/>'
        "</g></g>"
    )


def parasol_asset_motion(
    filename: str,
    x: float,
    y: float,
    w: float,
    h: float,
    base: float,
    static: bool,
    *,
    rotate: float = 0,
    mode: str = "float",
    opacity: float = 1.0,
) -> str:
    image = cutout_image(f"cutouts/{filename}", x, y, w, h, base, True, rotate=rotate, opacity=opacity)
    if static:
        return image
    cx, cy = x + w / 2, y + h / 2
    if mode == "float":
        values = f"0 0;-18 9;9 -6;0 0"
        rot = f"{fmt(rotate - 4)} {fmt(cx)} {fmt(cy)};{fmt(rotate + 4)} {fmt(cx)} {fmt(cy)};{fmt(rotate - 2)} {fmt(cx)} {fmt(cy)};{fmt(rotate - 4)} {fmt(cx)} {fmt(cy)}"
        dur = 5.6
    else:
        values = "0 14;0 -12;0 0"
        rot = f"{fmt(rotate)} {fmt(cx)} {fmt(cy)};{fmt(rotate + 2)} {fmt(cx)} {fmt(cy)};{fmt(rotate)} {fmt(cx)} {fmt(cy)}"
        dur = 4.4
    return (
        f'<g>{image}'
        f'<animateTransform attributeName="transform" type="translate" values="{values}" begin="{fmt(base + 0.5)}s" dur="{dur}s" repeatCount="indefinite" calcMode="spline" keySplines="0.4 0 0.2 1;0.4 0 0.2 1;0.4 0 0.2 1"/>'
        "</g>"
    )


def _cubic_point(p0, p1, p2, p3, t):
    mt = 1 - t
    return (
        mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0] + 3 * mt * t * t * p2[0] + t ** 3 * p3[0],
        mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1] + 3 * mt * t * t * p2[1] + t ** 3 * p3[1],
    )


def parasol_leaf_guide(screen, base, static):
    """A falling leaf that drifts down from the top edge and lands above the page header."""
    if static:
        return ""
    configs = [
        ((24, -46), (150, 10), (40, 64), (86, 58), "#C8442A", 60),
        ((1056, -40), (930, 14), (1044, 70), (996, 60), "#DD6A35", 58),
        ((528, -54), (640, 4), (450, 52), (566, 58), "#E9893F", 56),
        ((104, -48), (200, 2), (76, 60), (150, 54), "#B83F2A", 58),
    ]
    (sx, sy), (c1x, c1y), (c2x, c2y), (ex, ey), color, size = configs[screen % 4]
    begin = base + 0.1
    dur = 1.9
    pts = [_cubic_point((sx, sy), (c1x, c1y), (c2x, c2y), (ex, ey), t) for t in (0.0, 0.3, 0.62, 1.0)]
    translate_values = ";".join(f"{fmt(px - sx)} {fmt(py - sy)}" for px, py in pts)
    trail_d = f"M {sx} {sy} C {c1x} {c1y} {c2x} {c2y} {ex} {ey}"
    trail = draw_path(trail_d, 280, color, 3, begin, dur, False, opacity=0.5, dash="3 11")
    leaf = parasol_leaf(0, 0, size, color, 0, 1.0)
    return (
        trail
        + '<g opacity="0">'
        + f'<animate attributeName="opacity" values="0;1;1;0.95" keyTimes="0;0.12;0.86;1" begin="{fmt(begin)}s" dur="{fmt(dur)}s" fill="freeze"/>'
        + f'<g transform="translate({fmt(sx)} {fmt(sy)})"><g>'
        + f'<animateTransform attributeName="transform" type="translate" values="{translate_values}" keyTimes="0;0.3;0.62;1" begin="{fmt(begin)}s" dur="{fmt(dur)}s" fill="freeze" calcMode="spline" keySplines="0.25 0.6 0.35 1;0.25 0.6 0.35 1;0.25 0.6 0.35 1"/>'
        + "<g>"
        + f'<animateTransform attributeName="transform" type="rotate" values="0;160;300;392" keyTimes="0;0.3;0.62;1" begin="{fmt(begin)}s" dur="{fmt(dur)}s" fill="freeze"/>'
        + leaf
        + "</g></g></g></g>"
    )


def parasol_background(p: dict, screen: int, base: float, static: bool):
    """Layered apricot street paper: calm reading field, one clear horizon scene per page."""
    page = screen % 10
    foliage = ["#C8442A", "#DD6A35", "#E9893F", "#B83F2A", "#718B76"]
    out = [f'<rect width="1080" height="1920" fill="{p["bg"]}"/>']
    out.append(
        '<path d="M 0 0 H 1080 V 236 C 888 188 704 272 520 220 C 330 166 154 248 0 190 Z" '
        'fill="#F7D7AD" opacity="0.50"/>'
    )
    sun = {
        1: (916, 188, 164),
        2: (118, 214, 154),
        3: (890, 186, 170),
        4: (136, 210, 154),
        5: (920, 178, 150),
        6: (180, 220, 164),
        8: (834, 1480, 230),
        9: (236, 1460, 214),
    }.get(page, (880, 200, 148))
    sx, sy, sr = sun
    out.append(f'<circle cx="{sx}" cy="{sy}" r="{fmt(sr)}" fill="#F3BF88" opacity="0.22"/>')
    out.append(f'<circle cx="{sx}" cy="{sy}" r="{fmt(sr * 0.68)}" fill="#F8CF9E" opacity="0.42"/>')
    out.append(f'<circle cx="{sx}" cy="{sy}" r="{fmt(sr * 0.36)}" fill="#FBE0B9" opacity="0.72"/>')
    out.append(
        '<path d="M 0 1650 C 176 1602 322 1648 488 1618 C 684 1582 846 1640 1080 1592 '
        'V 1920 H 0 Z" fill="#E4AD7C" opacity="0.25"/>'
    )
    out.append(
        '<path d="M 0 1778 C 222 1728 416 1800 632 1748 C 836 1698 956 1752 1080 1708 '
        'V 1920 H 0 Z" fill="#D98859" opacity="0.16"/>'
    )
    if page in (4, 5):
        for index, (bx, bw) in enumerate(((72, 124), (232, 92), (786, 132), (930, 88))):
            top = 1608 - (index % 2) * 24
            out.append(f'<rect x="{bx}" y="{top}" width="{bw}" height="120" fill="#D8A979" opacity="0.16"/>')
            out.append(f'<polygon points="{bx - 8},{top} {bx + bw / 2},{top - 34} {bx + bw + 8},{top}" fill="#C38E63" opacity="0.18"/>')
    if page == 2:
        out.append('<ellipse cx="820" cy="1760" rx="248" ry="64" fill="#B8D0CE" opacity="0.34"/>')
        out.append('<ellipse cx="820" cy="1758" rx="170" ry="38" fill="#EFF2E8" opacity="0.42"/>')
        for index in range(4):
            out.append(f'<rect x="{84 + index * 154}" y="1724" width="76" height="13" rx="6.5" fill="#FFF2D8" opacity="0.60"/>')
    elif page == 3:
        for index in range(6):
            y = 1690 + index * 34
            fill = "#FFF2D8" if index % 2 == 0 else p["accent"]
            out.append(f'<polygon points="0,{y} 1080,{y - 40} 1080,{y - 18} 0,{y + 24}" fill="{fill}" opacity="0.34"/>')
    elif page in (4, 8, 9):
        out.append('<path d="M 0 1860 C 230 1742 430 1826 636 1718 C 790 1638 916 1644 1080 1584" fill="none" stroke="#F9E5BE" stroke-width="24" opacity="0.55"/>')
        out.append('<path d="M 0 1894 C 252 1784 440 1850 654 1742 C 806 1664 936 1670 1080 1618" fill="none" stroke="#C96C43" stroke-width="3" stroke-dasharray="18 20" opacity="0.55"/>')
        if page in (8, 9):
            for index in range(3):
                y = 1270 + index * 120
                out.append(f'<polygon points="0,{y} 1080,{y - 160} 1080,{y - 110} 0,{y + 44}" fill="#FFF2CC" opacity="{0.16 + index * 0.05:.2f}"/>')
    elif page == 5:
        out.append('<rect x="1002" y="1510" width="7" height="330" rx="3.5" fill="#8F4A33" opacity="0.26"/>')
        out.append('<circle cx="1005" cy="1502" r="25" fill="#F5C47E" opacity="0.42"/>')
    if page == 6:
        out.append('<circle cx="856" cy="1660" r="176" fill="#F3C795" opacity="0.28"/>')
    if page == 7:
        out.append('<rect x="0" y="1762" width="1080" height="158" fill="#E5B080" opacity="0.20"/>')
        out.append('<path d="M 0 1762 H 1080" stroke="#FFF0D2" stroke-width="4" opacity="0.46"/>')
    seed = 23 + page * 17
    for _ in range(22):
        seed = (seed * 1103515245 + 12345) % 2147483648
        x = 16 + seed % 1048
        seed = (seed * 1103515245 + 12345) % 2147483648
        y = 16 + seed % 1780
        seed = (seed * 1103515245 + 12345) % 2147483648
        radius = 1.4 + (seed % 4) * 0.55
        color = ["#FFFFFF", "#F8E8C8", "#D98A5C", "#8F4A33"][(seed >> 4) % 4]
        out.append(f'<circle cx="{x}" cy="{y}" r="{fmt(radius)}" fill="{color}" opacity="0.10"/>')
    if page in (2, 3, 6, 8, 9):
        if page % 2 == 0:
            out.append(parasol_leaf_cluster(-36, 1954, 0.78, -8, foliage, 0.74))
            out.append(parasol_leaf(1050, 340 + page * 7, 28, foliage[page % 5], 154, 0.48))
        else:
            out.append(parasol_leaf_cluster(1116, 1952, 0.78, 172, foliage, 0.72))
            out.append(parasol_leaf(24, 410 + page * 9, 26, foliage[(page + 1) % 5], -24, 0.46))
    return "".join(out)


def parasol_header(p: dict, title: str, subtitle: str, base: float, static: bool, x=64, y=56, w=952):
    title_text, title_size = fit_text(title, 72, w - 68, 52)
    subtitle_size = fit_size(subtitle, 34, w - 68, 32)
    return (
        rise(f'<rect x="{x}" y="{y}" width="{w}" height="304" rx="20" fill="{p["panel2"]}" stroke="{p["line"]}" stroke-width="2"/>', base + 0.12, 0.72, static, 0, 34)
        + parasol_tape(x + 26, y - 12, 132, -4)
        + parasol_tape(x + w - 154, y - 12, 124, 4)
        + fade(text(x + 34, y + 60, "FIELD NOTES / 2026", 32, p["accent4"], 700, "start", MONO, 1.1), base + 0.28, 0.48, static)
        + rise(text(x + 30, y + 162, title_text, title_size, p["ink"], 700, "start", SERIF, -2), base + 0.34, 0.78, static, 0, 32)
        + fade(text(x + 34, y + 244, subtitle, subtitle_size, p["ink2"], 400, "start", SERIF), base + 0.54, 0.52, static)
    )


def draw_parasol_screen(screen: int, data: dict, static: bool) -> str:
    p = palette("parasol-passing", screen)
    totals = data["totals"]
    categories = sorted(data["categories"], key=lambda item: -item["sessions"])
    facts = year_facts(data)
    base = screen * SCREEN_SECONDS
    parts = [parasol_background(p, screen, base, static)]

    if screen == 7:
        return draw_activity_page("parasol-passing", data, static)

    if screen == 0:
        parts = [f'<rect width="1080" height="1920" fill="{p["bg"]}"/>']
        parts.append(raster_image("parasol-cover.jpg", 0, 0, 1080, 1350, 0.12, static))
        parts.append(f'<rect x="0" y="1350" width="1080" height="570" fill="{p["bg"]}"/>')
        parts.append(f'<polygon points="0,1350 1080,1350 1080,1416 0,1500" fill="{p["accent3"]}" opacity="0.58"/>')
        parts.append(f'<path d="M 0 1500 H 1080" stroke="#F7E9C9" stroke-width="8" opacity="0.78"/>')
        parts.append(rise(f'<rect x="64" y="76" width="604" height="382" rx="18" fill="{p["panel2"]}" stroke="{p["line"]}" stroke-width="2"/>', 0.2, 0.78, static, 0, 38))
        parts.append(parasol_tape(92, 64, 132, -4))
        parts.append(parasol_tape(510, 64, 120, 4))
        parts.append(fade(text(98, 126, "A YEAR IN PASSING  /  CODEX", 32, p["accent4"], 700, "start", MONO, 1.2), 0.3, 0.48, static))
        parts.append(rise(text(92, 284, "2026", 150, p["ink"], 700, "start", SERIF, -7), 0.32, 0.82, static, 0, 46))
        parts.append(rise(text(96, 352, data["title"].removeprefix("2026 "), 44, p["ink"], 700, "start", SERIF), 0.52, 0.76, static, 0, 38))
        parts.append(fade(text(100, 404, f"走过 {totals['active_days']} 个活跃日，", 32, p["ink2"], 400, "start", SERIF), 0.72, 0.54, static))
        parts.append(fade(text(100, 444, "穿过一组持续生长的工作。", 32, p["ink2"], 400, "start", SERIF), 0.76, 0.54, static))
        parts.append(fade(f'<rect x="64" y="1134" width="676" height="144" rx="16" fill="{p["panel2"]}" opacity="0.95"/>', 0.86, 0.5, static))
        parts.append(fade(text(98, 1192, "街道会把脚步分开，", 38, p["ink"], 500, "start", SERIF), 0.9, 0.56, static))
        parts.append(fade(text(98, 1248, "作品会把它们重新连起来。", 38, p["ink"], 500, "start", SERIF), 1.0, 0.56, static))
        parts.append(cutout_image("cutouts/parasol-umbrella.png", 782, 916, 268, 267, 0.8, static, rotate=-9, settle=True))
        parts.append(rise(f'<rect x="64" y="1524" width="952" height="268" rx="18" fill="{p["panel2"]}" stroke="{p["line"]}" stroke-width="2"/>', 1.0, 0.76, static, 0, 35))
        metrics = [
            (totals["valid_top_level_sessions"], "次协作"),
            (totals["active_days"], "个活跃日"),
            (totals["normalized_workspaces"], "个工作现场"),
            (round(totals["codex_turn_runtime_hours"]), "小时运行"),
        ]
        for index, (value, label) in enumerate(metrics):
            x = 104 + index * 230
            parts.append(fade(text(x, 1656, str(value), 76, p["ink"], 700, "start", SERIF, -3), 1.14 + index * 0.07, 0.54, static))
            parts.append(fade(text(x + 2, 1724, label, 32, p["ink2"], 500), 1.2 + index * 0.07, 0.48, static))
        parts.append(fade(text(64, 1470, "街景 / STREET STUDY / 2026", 32, p["ink2"], 700, "start", MONO, 1.0), 1.02, 0.46, static))
        return "".join(parts)

    if screen == 1:
        parts.append(parasol_header(p, "尺度 / SCALE", "数量沿着街道展开，各自站在自己的口径上。", base, static))
        metrics = [
            (str(totals["valid_top_level_sessions"]), "次", "有效顶层会话", f"{facts['months']} 个月 · 日均约 {facts['avg']:.1f} 次"),
            (str(totals["active_days"]), "天", "有记录的日子", f"占记录周期约 {facts['active_ratio']:.1f}%"),
            (str(totals["normalized_workspaces"]), "个", "项目 / 工作现场", f"另有 {totals['raw_working_directories']} 个原始目录"),
            (str(round(totals["codex_turn_runtime_hours"])), "h", "回合运行时长", "包含等待与并行"),
        ]
        positions = [(64, 392), (550, 392), (64, 936), (550, 936)]
        for index, ((value, unit, label, note), (x, y)) in enumerate(zip(metrics, positions)):
            card = (
                f'<rect x="{x}" y="{y}" width="466" height="494" rx="20" fill="{p["panel2"]}" stroke="{p["line"]}" stroke-width="2"/>'
                + parasol_tape(x + 22, y - 12, 112, -3)
                + text(x + 34, y + 66, f"0{index + 1} / {label}", 32, p["ink2"], 600, "start", SERIF)
                + text(x + 30, y + 242, value, 128, p["ink"], 700, "start", SERIF, -5)
                + text(x + 322, y + 230, unit, 36, p["accent"], 700, "start", MONO)
                + line(x + 34, y + 310, x + 430, y + 310, base + 0.66 + index * 0.08, static, p["line"], 2)
                + text(x + 34, y + 404, note, fit_size(note, 32, 398, 32), p["ink2"], 400, "start", SERIF)
            )
            parts.append(rise(card, base + 0.46 + index * 0.1, 0.74, static, 0, 34))
        parts.append(page_footer("parasol-passing", 1, p, "年度尺度 / SCALE", "数量沿着街道展开。", base, static))
        return "".join(parts)

    if screen == 3:
        total = sum(item["sessions"] for item in categories)
        product = categories[0]["sessions"]
        pct = round(product / total * 100)
        parts.append(parasol_header(p, "去向 / ATTENTION", "注意力多数流向产品，其他方向交错其间。", base, static))
        parts.append(cutout_image("cutouts/parasol-shop.png", 696, 352, 320, 384, base + 0.32, static, rotate=2, settle=True))
        parts.append(rise(f'<rect x="64" y="392" width="650" height="454" rx="20" fill="{p["panel2"]}" stroke="{p["line"]}" stroke-width="2"/>', base + 0.44, 0.72, static, 0, 34))
        parts.append(parasol_tape(92, 380, 132, -4))
        parts.append(fade(text(98, 450, "ATTENTION / 时间去向", 32, p["accent4"], 700, "start", MONO, 1.1), base + 0.52, 0.48, static))
        parts.append(zoom(text(98, 690, f"{pct}%", 144, p["accent"], 700, "start", SERIF, -5), 230, 610, 1.04, base + 0.58, 1.0, static))
        parts.append(rise(text(408, 596, "流向产品开发", 44, p["ink"], 700, "start", SERIF), base + 0.72, 0.58, static, 0, 26))
        parts.append(fade(text(410, 654, f"{product} / {total}", 32, p["ink2"], 600, "start", MONO), base + 0.82, 0.48, static))
        parts.append(fade(text(410, 698, "次有效会话", 32, p["ink2"], 500, "start", SERIF), base + 0.86, 0.48, static))
        parts.append(fade(f'<rect x="410" y="748" width="270" height="16" rx="8" fill="{p["panel"]}"/>', base + 0.86, 0.5, static))
        parts.append(bar_width(410, 748, 270 * product / max(1, total), 16, p["accent"], base + 0.9, static, 8))
        parts.append(cutout_image("cutouts/parasol-umbrella.png", 744, 758, 124, 124, base + 0.84, static, rotate=6, settle=True))
        parts.append(rise(f'<rect x="64" y="884" width="620" height="650" rx="20" fill="{p["panel2"]}" stroke="{p["line"]}" stroke-width="2"/>', base + 0.6, 0.72, static, 0, 34))
        parts.append(parasol_tape(92, 872, 116, -4))
        parts.append(fade(text(98, 944, "FOUR DIRECTIONS / 四个方向", 32, p["accent4"], 700, "start", MONO, 1.0), base + 0.72, 0.46, static))
        max_sessions = categories[0]["sessions"]
        for index, item in enumerate(categories[:5]):
            y = 1022 + index * 102
            color = p["accent"] if index < 3 else p["ink2"]
            parts.append(fade(text(100, y, truncate_units(item["name"], 28), 32, p["ink"], 600, "start", SERIF), base + 0.76 + index * 0.055, 0.42, static))
            parts.append(fade(text(650, y, str(item["sessions"]), 34, color, 700, "end", MONO), base + 0.8 + index * 0.055, 0.42, static))
            parts.append(line(100, y + 28, 650, y + 28, base + 0.78 + index * 0.055, static, p["line"], 2))
            parts.append(bar_width(100, y + 40, 550 * item["sessions"] / max_sessions, 12, color, base + 0.86 + index * 0.055, static, 6))
        parts.append(fade(text(100, 1488, f"合计 {total} 次 · {len(categories)} 个方向", 32, p["ink2"], 500, "start", SERIF), base + 0.98, 0.46, static))
        parts.append(cutout_image("cutouts/parasol-ticket.png", 734, 922, 268, 141, base + 0.9, static, rotate=3, settle=True))
        parts.append(
            fade(
                '<g transform="rotate(3 868 992)">'
                + text(868, 982, "2026", 40, p["accent4"], 700, "middle", SERIF, -1)
                + text(868, 1028, "PASSING BY", 32, p["ink2"], 700, "middle", MONO, 0.8)
                + "</g>",
                base + 0.98,
                0.5,
                static,
            )
        )
        parts.append(cutout_image("cutouts/parasol-boat.png", 718, 1352, 270, 139, base + 1.04, static, rotate=-4, settle=True))
        parts.append(page_footer("parasol-passing", 3, p, "时间去向 / ATTENTION", "FOUR DIRECTIONS / 2026", base, static))
        return "".join(parts)

    if screen == 5:
        slots = product_slots(data)
        parts.append(parasol_header(p, "产品 / PASSING BY", "八个方向沿街排列，像路标一样依次经过。", base, static))
        for index, name in enumerate(slots[:8]):
            col = index % 2
            row = index // 2
            x = 64 if col == 0 else 550
            y = 400 + row * 278
            safe = truncate_units(name, 21)
            parts.append(rise(
                f'<rect x="{x}" y="{y}" width="466" height="236" rx="20" fill="{p["panel2"]}" stroke="{p["line"]}" stroke-width="2"/>'
                + parasol_tape(x + 20, y - 10, 92, -3)
                + text(x + 28, y + 58, f"{index + 1:02d}", 32, p["accent"], 700, "start", MONO)
                + text(x + 28, y + 154, safe, 42, p["ink"], 700, "start", SERIF),
                base + 0.46 + index * 0.06,
                0.58,
                static,
                0,
                28,
            ))
        parts.append(
            rise(
                f'<rect x="858" y="1432" width="8" height="226" rx="4" fill="{p["accent4"]}" opacity="0.52"/>'
                f'<polygon points="780,1462 946,1440 976,1484 810,1506" fill="{p["panel2"]}" stroke="{p["line"]}" stroke-width="2"/>'
                f'<polygon points="916,1524 1014,1514 1014,1560 916,1570" fill="{p["accent3"]}" opacity="0.72"/>',
                base + 0.9,
                0.7,
                static,
                0,
                26,
            )
        )
        parts.append(page_footer("parasol-passing", 5, p, "产品索引 / PASSING BY", "八个方向沿街排列。", base, static))
        return "".join(parts)

    parts.append(rise(f'<rect x="64" y="56" width="676" height="340" rx="20" fill="{p["panel2"]}" stroke="{p["line"]}" stroke-width="2"/>', base + 0.18, 0.78, static, 0, 38))
    parts.append(parasol_tape(92, 44, 128, -4))
    parts.append(parasol_tape(566, 44, 122, 4))
    parts.append(fade(text(98, 122, "TOMORROW / NEXT CROSSING", 32, p["accent4"], 700, "start", MONO, 1.0), base + 0.32, 0.48, static))
    parts.append(rise(text(92, 244, "继续，", 92, p["ink"], 700, "start", SERIF, -5), base + 0.36, 0.84, static, 0, 48))
    parts.append(rise(text(92, 336, "把想法做成作品。", 62, p["ink"], 700, "start", SERIF, -3), base + 0.52, 0.84, static, 0, 48))
    parts.append(fade('<path d="M 540 322 C 654 224 760 196 918 124" fill="none" stroke="#B98A64" stroke-width="4" stroke-dasharray="5 16" stroke-linecap="round" opacity="0.68"/>', base + 0.64, 0.5, static))
    parts.append(rise('<g transform="translate(834 96) rotate(-7)"><polygon points="0,62 210,0 142,86 124,54" fill="#F8EFD9" stroke="#8F4A33" stroke-width="4"/><polygon points="124,54 210,0 142,86" fill="#E7B383"/></g>', base + 0.66, 0.68, static, 0, 20))
    parts.append(parasol_light_band(426, base, static, delay=0.04))
    parts.append(cutout_image("cutouts/parasol-signpost.png", 86, 450, 210, 256, base + 0.52, static, rotate=-3, settle=True))
    parts.append(rise(f'<rect x="320" y="468" width="472" height="160" rx="18" fill="{p["panel2"]}" stroke="{p["line"]}" stroke-width="2"/>', base + 0.58, 0.68, static, 0, 30))
    parts.append(parasol_tape(342, 456, 106, -3))
    parts.append(fade(text(352, 528, "2026 / 走过", 32, p["accent4"], 700, "start", MONO, 1.0), base + 0.68, 0.46, static))
    parts.append(fade(text(352, 592, "把脚步留成一条路。", 40, p["ink"], 600, "start", SERIF), base + 0.74, 0.5, static))
    parts.append(rise(f'<rect x="360" y="696" width="482" height="160" rx="18" fill="{p["panel2"]}" stroke="{p["line"]}" stroke-width="2"/>', base + 0.7, 0.68, static, 0, 30))
    parts.append(parasol_tape(382, 684, 106, 3))
    parts.append(fade(text(392, 756, "2027 / 下一站", 32, p["accent4"], 700, "start", MONO, 1.0), base + 0.8, 0.46, static))
    parts.append(fade(text(392, 820, "走过，就是留下刻度。", 40, p["ink"], 600, "start", SERIF), base + 0.86, 0.5, static))
    parts.append(
        rise(
            f'<g transform="rotate(3 842 1220)"><rect x="700" y="1146" width="286" height="151" rx="18" fill="{p["panel"]}" stroke="{p["line"]}" stroke-width="2"/>'
            f'<circle cx="700" cy="1221" r="13" fill="{p["bg"]}"/><circle cx="986" cy="1221" r="13" fill="{p["bg"]}"/></g>',
            base + 0.94,
            0.7,
            static,
            0,
            24,
        )
    )
    parts.append(fade(text(842, 1228, "2026 → 2027", 34, p["accent4"], 700, "middle", MONO, 0.8), base + 1.02, 0.5, static))
    parts.append(
        fade(
            f'<g opacity="0.14">{text(38, 1508, "2027", 232, p["ink"], 700, "start", SERIF, -8)}</g>',
            base + 1.04,
            0.7,
            static,
        )
    )
    parts.append(parasol_leaf_cluster(54, 1568, 0.72, 12, ["#C8442A", "#DD6A35", "#E9893F", "#718B76"], 0.64))
    parts.append(page_footer("parasol-passing", 8, p, "明年继续 / TOMORROW", "继续，把想法做成作品。", base, static))
    return "".join(parts)


def kern_text(x, y, value, size, color, weight=800, scale_x=0.78, anchor="start", spacing=-3):
    content = text(x, y, value, size, color, weight, anchor, SANS, spacing)
    return f'<g transform="translate({fmt(x)} 0) scale({fmt(scale_x)} 1) translate({fmt(-x)} 0)">{content}</g>'


def kern_background(p: dict, screen: int, base: float, static: bool):
    parts = [f'<rect width="1080" height="1920" fill="#050505"/>']
    cobalt = p["accent"]
    lime = p["accent2"]
    if screen == 0:
        parts.append(f'<rect x="0" y="0" width="24" height="1920" fill="{cobalt}"/>')
        parts.append(f'<rect x="0" y="1580" width="1080" height="340" fill="{cobalt}"/>')
        parts.append(f'<rect x="0" y="1580" width="1080" height="18" fill="{lime}"/>')
    elif screen == 1:
        parts.append(f'<circle cx="150" cy="330" r="248" fill="{lime}"/>')
        parts.append(f'<rect x="0" y="1440" width="1080" height="480" fill="{cobalt}"/>')
        parts.append(f'<rect x="0" y="1440" width="1080" height="16" fill="{lime}"/>')
    elif screen == 2:
        parts.append(f'<rect x="0" y="0" width="18" height="1920" fill="{lime}"/>')
        parts.append(f'<rect x="0" y="1570" width="1080" height="350" fill="{cobalt}"/>')
        parts.append(f'<rect x="0" y="1570" width="1080" height="16" fill="{lime}"/>')
    elif screen == 3:
        parts.append(f'<rect x="0" y="1390" width="1080" height="530" fill="{cobalt}"/>')
        parts.append(f'<rect x="0" y="1390" width="1080" height="16" fill="{lime}"/>')
    elif screen == 4:
        parts.append(f'<rect x="1018" y="0" width="26" height="1920" fill="{cobalt}"/>')
        parts.append(f'<rect x="0" y="1660" width="1080" height="260" fill="{cobalt}"/>')
        parts.append(f'<rect x="0" y="1660" width="1080" height="14" fill="{lime}"/>')
    elif screen == 5:
        parts.append(f'<rect x="0" y="1500" width="1080" height="420" fill="{cobalt}"/>')
        parts.append(f'<rect x="0" y="1500" width="1080" height="16" fill="{lime}"/>')
    elif screen == 6:
        parts.append(f'<rect x="760" y="150" width="320" height="240" fill="{lime}"/>')
        parts.append(f'<rect x="0" y="1560" width="1080" height="360" fill="{cobalt}"/>')
        parts.append(f'<rect x="0" y="1560" width="1080" height="14" fill="{lime}"/>')
    else:
        parts.append(f'<rect x="0" y="1300" width="1080" height="620" fill="{cobalt}"/>')
        parts.append(f'<rect x="0" y="1300" width="1080" height="16" fill="{lime}"/>')
    parts.append(combined_lines([(54, 0, 54, 1920), (1026, 0, 1026, 1920)], p["line"], 1.5, 0.72))
    parts.append(fade(text(54, 48, "MOTION / ANNUAL TYPE", 15, p["muted"], 700, "start", MONO, 1.2), base + 0.04, 0.4, static))
    parts.append(fade(text(1026, 48, f"PL. {screen + 1:02d}", 15, p["muted"], 700, "end", MONO, 1.2), base + 0.04, 0.4, static))
    return "".join(parts)


def draw_kern_screen(screen: int, data: dict, static: bool) -> str:
    p = palette("kern-type", screen)
    totals = data["totals"]
    months = data["monthly"]
    categories = sorted(data["categories"], key=lambda item: -item["sessions"])
    base = screen * SCREEN_SECONDS
    parts = [kern_background(p, screen, base, static)]

    if screen == 7:
        return draw_activity_page("kern-type", data, static)

    if screen == 0:
        parts.append(fade(text(72, 122, "CODEX / 2026", 26, p["accent2"], 700, "start", MONO, 1.4), 0.1, 0.48, static))
        parts.append(zoom(kern_text(28, 596, "2026", 330, p["accent"], 800, 0.71, "start", -10), 330, 450, 1.03, 0.16, 1.0, static))
        parts.append(rise(kern_text(214, 770, "Codex", 168, p["ink"], 800, 0.84, "middle", -6), 0.38, 0.74, static, 0, 38))
        parts.append(rise(kern_text(54, 1032, "YEAR", 168, p["accent2"], 800, 0.76, "start", -6), 0.48, 0.74, static, 0, 38))
        parts.append(rise(kern_text(54, 1170, "IN TYPE.", 158, p["ink"], 800, 0.72, "start", -6), 0.6, 0.74, static, 0, 38))
        parts.append(fade(text(66, 1294, data["title"], 48, p["ink"], 700), 0.78, 0.56, static))
        parts.append(line(64, 1370, 500, 1370, 0.82, static, p["accent2"], 12))
        parts.append(fade(text(66, 1440, f"{totals['valid_top_level_sessions']} SESSIONS", 32, p["ink"], 700, "start", MONO, 1.2), 0.92, 0.5, static))
        parts.append(fade(text(66, 1496, f"{totals['active_days']} ACTIVE DAYS", 32, p["ink"], 700, "start", MONO, 1.2), 1.0, 0.5, static))
        parts.append(fade(text(66, 1552, f"{totals['normalized_workspaces']} SITES", 32, p["ink"], 700, "start", MONO, 1.2), 1.08, 0.5, static))
        parts.append(cutout_image("cutouts/kern-ribbon.png", 596, 138, 408, 209, 0.42, static, rotate=4, settle=True))
        parts.append(cutout_image("cutouts/kern-shard.png", 708, 428, 148, 174, 0.6, static, rotate=-6, settle=True))
        parts.append(fade(text(600, 388, "MATERIAL STUDY / 01", 18, p["ink"], 700, "start", MONO, 1.2), 0.72, 0.48, static))
        parts.append(fade(text(600, 424, "RIBBON / SHARD / FLASH", 18, p["accent2"], 700, "start", MONO, 1.2), 0.8, 0.48, static))
        parts.append(cutout_image("cutouts/kern-clip.png", 894, 376, 112, 122, 0.9, static, rotate=6, settle=True, opacity=0.96))
        parts.append(fade(kern_text(590, 1840, "2026", 250, p["ink"], 800, 0.66, "start", -8), 0.98, 0.7, static))
        return "".join(parts)

    if screen == 1:
        parts.append(rise(kern_text(436, 256, "STRENGTH", 132, p["ink"], 800, 0.75), base + 0.12, 0.7, static, 0, 34))
        parts.append(rise(kern_text(436, 386, "IN NUMBERS.", 126, p["accent2"], 800, 0.72), base + 0.24, 0.7, static, 0, 34))
        metrics = [
            (str(totals["valid_top_level_sessions"]), "SESSIONS", p["accent"]),
            (str(totals["active_days"]), "ACTIVE DAYS", p["accent2"]),
            (str(totals["normalized_workspaces"]), "SITES", p["ink"]),
            (str(round(totals["codex_turn_runtime_hours"])), "HOURS", p["accent"]),
        ]
        positions = [(64, 610), (560, 610), (64, 1100), (560, 1100)]
        for index, ((value, label, color), (x, y)) in enumerate(zip(metrics, positions)):
            parts.append(fade(line(x, y - 40, x + 430, y - 40, base + 0.46 + index * 0.08, static, p["line"], 4), base + 0.46 + index * 0.08, 0.5, static))
            parts.append(rise(kern_text(x - 6, y + 122, value, 172, color, 800, 0.76), base + 0.54 + index * 0.08, 0.68, static, 0, 34))
            parts.append(fade(text(x + 2, y + 196, label, 32, p["ink"], 700, "start", MONO, 1.2), base + 0.72 + index * 0.08, 0.46, static))
        parts.append(cutout_image("cutouts/kern-strip.png", 64, 850, 360, 132, base + 0.88, static, rotate=-3, settle=True))
        parts.append(cutout_image("cutouts/kern-coil.png", 792, 1452, 176, 192, base + 1.18, static, rotate=5, settle=True, opacity=0.94))
        parts.append(fade(kern_text(430, 1730, "FOUR METRICS / ONE SYSTEM", 56, p["accent2"], 800, 0.68), base + 1.26, 0.58, static))
        return "".join(parts)

    if screen == 2:
        max_sessions = max(item["sessions"] for item in months)
        full_months = [
            item for index, item in enumerate(months) if not month_is_incomplete(months, index)
        ] or months
        peak_full = max(full_months, key=lambda item: item["sessions"])
        parts.append(rise(kern_text(64, 254, "A LOUDER", 126, p["ink"], 800, 0.74), base + 0.12, 0.68, static, 0, 34))
        parts.append(rise(kern_text(64, 380, "RHYTHM.", 132, p["accent2"], 800, 0.73), base + 0.24, 0.68, static, 0, 34))
        parts.append(cutout_image("cutouts/kern-ribbon.png", 700, 104, 316, 162, base + 0.46, static, rotate=4, settle=True))
        legend = [
            (64, "完整月份", p["ink"]),
            (236, "峰值月份", p["accent2"]),
            (408, "不完整月份", p["muted"]),
        ]
        for index, (x, label, color) in enumerate(legend):
            parts.append(fade(f'<rect x="{x}" y="520" width="16" height="16" fill="{color}"/>', base + 0.42 + index * 0.05, 0.42, static))
            parts.append(fade(text(x + 26, 538, label, 20, p["ink2"], 600), base + 0.44 + index * 0.05, 0.42, static))
        parts.append(fade(text(1016, 538, f"{month_range_label(data)} / SESSIONS", 18, p["muted"], 700, "end", MONO, 1.1), base + 0.5, 0.42, static))
        baseline = 1480
        chart_left, chart_right = 94, 1016
        step = (chart_right - chart_left) / max(1, len(months))
        bar_w = min(72, step * 0.62)
        for index, item in enumerate(months):
            bx = chart_left + index * step + (step - bar_w) / 2
            height = 90 + 470 * item["sessions"] / max_sessions
            incomplete = month_is_incomplete(months, index)
            is_peak = (not incomplete) and item["sessions"] == peak_full["sessions"]
            color = p["muted"] if incomplete else (p["accent2"] if is_peak else p["ink"])
            label_color = p["muted"] if incomplete else p["ink"]
            parts.append(bar_height(bx, baseline, bar_w, height, color, base + 0.5 + index * 0.07, static, 0))
            parts.append(fade(kern_text(bx + 4, baseline - height - 20, str(item["sessions"]), 32, color, 800, 0.82, "start", -2), base + 0.72 + index * 0.065, 0.4, static))
            parts.append(fade(text(bx + 2, baseline + 48, item["month"] + "月", 24, label_color, 700, "start", MONO), base + 0.76 + index * 0.065, 0.4, static))
        parts.append(line(64, baseline, 1016, baseline, base + 0.46, static, p["line"], 2))
        parts.append(cutout_image("cutouts/kern-block.png", 846, 560, 146, 130, base + 1.06, static, rotate=-4, settle=True, opacity=0.96))
        parts.append(fade(kern_text(64, 1734, month_range_label(data, english=True, spaced=True), 86, p["accent2"], 800, 0.74), base + 1.18, 0.58, static))
        parts.append(fade(text(64, 1792, f"{month_note_short(data)} 完整月份峰值：{int(peak_full['month'])} 月。", 24, p["ink"], 500), base + 1.28, 0.48, static))
        return "".join(parts)

    if screen == 3:
        total = sum(item["sessions"] for item in categories)
        pct = round(categories[0]["sessions"] / total * 100)
        product_pct = pct
        parts.append(rise(kern_text(32, 480, f"{pct}%", 360, p["accent"], 800, 0.68), base + 0.12, 0.82, static, 0, 38))
        parts.append(cutout_image("cutouts/kern-ribbon.png", 738, 100, 304, 156, base + 0.44, static, rotate=5, settle=True))
        parts.append(rise(text(58, 620, "PRODUCT", 82, p["accent2"], 800, "start", SANS, -2), base + 0.34, 0.68, static, 0, 30))
        parts.append(fade(text(64, 700, f"{categories[0]['sessions']} / {total} SESSIONS", 32, p["ink"], 700, "start", MONO, 1.1), base + 0.54, 0.48, static))
        max_sessions = categories[0]["sessions"]
        for index, item in enumerate(categories):
            y = 846 + index * 120
            color = p["accent2"] if index == 0 else p["ink"]
            parts.append(fade(text(64, y + 28, item["name"], 32, p["ink"], 700), base + 0.64 + index * 0.055, 0.4, static))
            parts.append(fade(text(984, y + 28, str(item["sessions"]), 32, color, 800, "end", MONO), base + 0.68 + index * 0.055, 0.4, static))
            parts.append(line(330, y + 16, 900, y + 16, base + 0.66 + index * 0.055, static, p["line"], 10))
            parts.append(bar_width(330, y + 11, 570 * item["sessions"] / max_sessions, 10, color, base + 0.76 + index * 0.055, static))
        parts.append(cutout_image("cutouts/kern-strip.png", 64, 1652, 348, 128, base + 1.08, static, rotate=-2, settle=True))
        parts.append(cutout_image("cutouts/kern-burst.png", 830, 1408, 166, 144, base + 1.14, static, rotate=-6, settle=True, opacity=0.94))
        parts.append(fade(kern_text(468, 1760, f"{product_pct}% PRODUCT", 76, p["accent2"], 800, 0.72), base + 1.24, 0.58, static))
        return "".join(parts)

    if screen == 4:
        slots = project_slots(data)
        parts.append(rise(kern_text(430, 250, "FOUR", 150, p["ink"], 800, 0.76), base + 0.12, 0.72, static, 0, 36))
        parts.append(rise(kern_text(430, 390, "PROJECTS.", 126, p["accent2"], 800, 0.70), base + 0.24, 0.72, static, 0, 36))
        parts.append(cutout_image("cutouts/kern-ribbon.png", 40, 118, 336, 172, base + 0.42, static, rotate=-4, settle=True))
        parts.append(cutout_image("cutouts/kern-shard.png", 252, 350, 120, 141, base + 0.56, static, rotate=6, settle=True))
        positions = [(64, 520), (550, 520), (64, 1090), (550, 1090)]
        blocks = [p["accent"], p["accent2"], p["ink"], p["accent"]]
        for index, (item, (x, y)) in enumerate(zip(slots, positions)):
            color = blocks[index]
            name = truncate_units(item.get("_display_name") or item.get("name", "…"), 22)
            body = (
                f'<rect x="{x}" y="{y}" width="466" height="500" fill="{p["panel"]}" stroke="{p["line"]}" stroke-width="3"/>'
                + f'<rect x="{x}" y="{y}" width="466" height="10" fill="{color}"/>'
                + kern_text(x + 34, y + 90, f"0{index + 1}", 54, color, 800, 0.74)
                + text(x + 114, y + 86, name, 28, p["ink"], 700)
                + line(x + 34, y + 118, x + 432, y + 118, base + 0.5 + index * 0.1, static, p["line"], 3)
            )
            if item.get("_placeholder"):
                body += text(x + 34, y + 252, "…", 104, p["muted"], 500) + text(x + 120, y + 240, "未列入本次展示范围", 25, p["muted"], 500)
            elif item.get("_masked"):
                body += (
                    text(x + 34, y + 218, item.get("_sessions_display", "…"), 42, p["ink"], 800)
                    + text(x + 34, y + 286, item.get("_hours_display", "…"), 34, color, 800)
                    + multi_text(x + 34, y + 364, excerpt_lines(item.get("summary", "部分信息已隐藏"), 34, 2), 21, p["ink2"], 500, 1.45)
                )
            else:
                body += (
                    kern_text(x + 30, y + 238, str(item["sessions"]), 108, p["ink"], 800, 0.78)
                    + text(x + 312, y + 222, "SESSIONS", 18, p["muted"], 700, "start", MONO)
                    + text(x + 36, y + 316, f"{item['hours']:.1f} h", 54, color, 800)
                    + multi_text(x + 36, y + 386, excerpt_lines(item["summary"], 34, 2), 21, p["ink2"], 500, 1.45)
                )
            parts.append(rise(body, base + 0.46 + index * 0.1, 0.68, static, 0, 32))
        parts.append(fade(text(64, 1840, "FOUR PROJECTS / ONE SYSTEM", 20, p["accent2"], 700, "start", MONO, 1.2), base + 1.3, 0.48, static))
        parts.append(cutout_image("cutouts/kern-block.png", 842, 1640, 154, 137, base + 1.2, static, rotate=5, settle=True, opacity=0.92))
        return "".join(parts)

    if screen == 5:
        slots = product_slots(data)
        parts.append(rise(kern_text(64, 236, "MORE", 142, p["ink"], 800, 0.75), base + 0.12, 0.68, static, 0, 34))
        parts.append(rise(kern_text(64, 366, "TO SEE.", 130, p["accent2"], 800, 0.72), base + 0.24, 0.68, static, 0, 34))
        for index, name in enumerate(slots[:8]):
            col = index % 2
            row = index // 2
            x = 64 if col == 0 else 560
            y = 470 + row * 274
            color = p["accent2"] if index % 3 == 0 else p["ink"]
            parts.append(fade(kern_text(x, y + 106, f"{index + 1:02d}", 100, color, 800, 0.72), base + 0.46 + index * 0.06, 0.52, static))
            parts.append(fade(text(x + 118, y + 98, truncate_units(name, 20), 34, p["ink"], 700), base + 0.52 + index * 0.06, 0.46, static))
            parts.append(line(x, y + 132, x + 448, y + 132, base + 0.5 + index * 0.06, static, p["ink"] if y + 132 > 760 else p["line"], 3))
        parts.append(cutout_image("cutouts/kern-strip.png", 64, 1540, 410, 150, base + 1.0, static, rotate=-3, settle=True))
        parts.append(fade(text(64, 1840, "MORE TO SEE / 2026", 28, p["accent2"], 700, "start", MONO, 1.2), base + 1.24, 0.48, static))
        return "".join(parts)

    if screen == 6:
        groups = [
            ("AGENT", group_items(data, "AI · Skill · Agent"), 64),
            ("STORY", group_items(data, "内容与品牌"), 390),
            ("PLAY", group_items(data, "游戏 · 3D · 实验"), 716),
        ]
        parts.append(rise(kern_text(64, 236, "TOOLS", 130, p["ink"], 800, 0.74), base + 0.12, 0.68, static, 0, 34))
        parts.append(rise(kern_text(64, 364, "& PLAY.", 126, p["accent2"], 800, 0.72), base + 0.24, 0.68, static, 0, 34))
        for index, (label, items, x) in enumerate(groups):
            label_color = p["accent"] if index == 0 else p["accent2"] if index == 1 else p["ink"]
            parts.append(rise(kern_text(x, 602, label, 66, label_color, 800, 0.72), base + 0.44 + index * 0.1, 0.56, static, 0, 26))
            parts.append(line(x, 630, x + 286, 630, base + 0.46 + index * 0.1, static, p["ink"], 4))
            for item_index, item in enumerate(items[:6]):
                parts.append(fade(text(x, 724 + item_index * 122, truncate_units(item, 16), 24, p["ink"], 600), base + 0.56 + index * 0.1 + item_index * 0.04, 0.38, static))
        parts.append(cutout_image("cutouts/kern-shard.png", 64, 1408, 150, 177, base + 1.0, static, rotate=-5, settle=True))
        parts.append(fade(kern_text(64, 1800, "TOOLS / PLAY / METHOD", 56, p["accent2"], 800, 0.68), base + 1.24, 0.56, static))
        return "".join(parts)

    parts.append(rise(kern_text(26, 586, "2027", 380, p["accent"], 800, 0.69, "start", -10), base + 0.12, 0.82, static, 0, 42))
    parts.append(rise(kern_text(430, 798, "KEEP", 190, p["ink"], 800, 0.75, "start", -6), base + 0.38, 0.72, static, 0, 38))
    parts.append(rise(kern_text(430, 972, "MAKING.", 198, p["accent2"], 800, 0.69, "start", -7), base + 0.52, 0.72, static, 0, 38))
    parts.append(fade(text(430, 1162, "继续，把想法做成作品。", 50, p["ink"], 700), base + 0.78, 0.56, static))
    parts.append(cutout_image("cutouts/kern-ribbon.png", 560, 1318, 380, 195, base + 0.92, static, rotate=5, settle=True))
    parts.append(cutout_image("cutouts/kern-strip.png", 64, 1536, 430, 157, base + 1.06, static, rotate=-3, settle=True))
    parts.append(fade(kern_text(64, 1840, "END / NOT END", 84, p["accent2"], 800, 0.72), base + 1.3, 0.56, static))
    return "".join(parts)


def shutter_background(p: dict, screen: int, base: float, static: bool):
    on_red = screen in (1, 3, 5, 7, 8)
    bg = p["accent"] if on_red else p["bg"]
    fg = p["on_accent"] if on_red else p["ink"]
    parts = [f'<rect width="1080" height="1920" fill="{bg}"/>']
    slats = []
    for index in range(12):
        x = index * 98 + 10
        slats.append(
            f'<rect x="{x}" y="0" width="5" height="1920" fill="{"#000000" if on_red else p["ink"]}" opacity="{0.13 if on_red else 0.11}"/>'
        )
    if not static:
        slats = (
            '<g><animateTransform attributeName="transform" type="translate" values="-12 0;12 0;-12 0" '
            f'begin="{base + 0.3:.2f}s" dur="8s" repeatCount="indefinite"/>' + "".join(slats) + "</g>"
        )
    parts.append("".join(slats))
    parts.append(
        fade(text(58, 52, "CODEX ANNUAL / 2026", 18, fg, 700, "start", MONO, 1.3), base + 0.04, 0.42, static)
        + fade(text(1022, 52, f"CHAPTER {screen + 1:02d} / 09", 18, fg, 700, "end", MONO, 1.3), base + 0.04, 0.42, static)
        + f'<path d="M 0 80 H 1080" stroke="{fg}" stroke-width="2" opacity="0.34"/>'
    )
    return "".join(parts)


def draw_shutter_screen(screen: int, data: dict, static: bool) -> str:
    p = palette("shutter-spread", screen)
    totals = data["totals"]
    months = data["monthly"]
    categories = sorted(data["categories"], key=lambda item: -item["sessions"])
    facts = year_facts(data)
    base = screen * SCREEN_SECONDS
    cream = p["on_accent"]
    red = p["accent"]
    on_red = screen in (1, 3, 5, 7, 8)
    fg = cream if on_red else p["ink"]
    sub = "#FFE0D6" if on_red else p["muted"]
    parts = [shutter_background(p, screen, base, static)]

    if screen == 7:
        return draw_activity_page("shutter-spread", data, static)

    def chapter(index: int, subtitle: str) -> str:
        return (
            fade(text(64, 164, f"CHAPTER {index + 1:02d}", 20, fg, 700, "start", MONO, 1.4), base + 0.14, 0.48, static)
            + fade(text(66, 222, subtitle, 32, sub, 500), base + 0.3, 0.5, static)
        )

    if screen == 0:
        parts.append(chapter(0, "九章，从一张空白页开始。"))
        agent_cover = f"{(data.get('_agent') or {}).get('name') or (data.get('agent') or {}).get('name') or 'Codex'}."
        agent_cover, agent_cover_size = fit_text(agent_cover, 168, 560, 72)
        cover_title, cover_title_size = fit_text(data["title"], 44, 520, 30)
        parts.append(rise(text(16, 650, agent_cover, agent_cover_size, p["ink"], 700, "start", SANS, -6), 0.24, 0.84, static, 0, 46))
        parts.append(fade(text(64, 760, cover_title, cover_title_size, p["ink"], 700), 0.48, 0.56, static))
        parts.append(fade(text(64, 818, "一份可以逐页翻开的年度工作杂志。", 32, p["muted"], 500), 0.58, 0.52, static))
        page = (
            f'<rect x="604" y="400" width="420" height="700" fill="{red}"/>'
            + cutout_image("cutouts/shutter-curl.png", 926, 386, 108, 125, 0, True, rotate=15)
            + text(632, 644, "2026", 136, cream, 700, "start", SANS, -6)
            + text(634, 712, "九章，继续翻页。", 36, cream, 600)
            + f'<path d="M 634 752 H 986" stroke="{cream}" stroke-width="4" opacity="0.8"/>'
            + text(634, 818, f"{totals['valid_top_level_sessions']} 次协作", 32, cream, 600, "start", MONO)
            + text(634, 866, f"{totals['active_days']} 个活跃日", 32, cream, 600, "start", MONO)
            + text(634, 914, f"{totals['normalized_workspaces']} 个工作现场", 32, cream, 600, "start", MONO)
            + text(634, 1012, "FIG. 01 / PAGES IN LIGHT", 16, cream, 700, "start", MONO, 1.2)
        )
        parts.append(rise(quad_rotated(page, 2.0, 814, 750), 0.36, 0.86, static, 0, 44))
        parts.append(cutout_image("cutouts/shutter-strip.png", 548, 1134, 516, 202, 0.9, static, rotate=-2, settle=True))
        parts.append(fade(text(64, 1432, "PAPER / CREAM STOCK / 2026", 18, p["muted"], 700, "start", MONO, 1.2), 1.0, 0.46, static))
        parts.append(fade(text(64, 1508, "TURN THE PAGE.", 72, p["ink"], 700, "start", SANS, -3), 1.06, 0.56, static))
        parts.append(cutout_image("cutouts/shutter-tab.png", 772, 1446, 102, 202, 1.16, static, rotate=4, settle=True, opacity=0.96))
        parts.append(fade(text(64, 1820, "TURN THE PAGE. SHOW WHAT COMES NEXT.", 18, p["muted"], 700, "start", MONO, 1.1), 1.24, 0.46, static))
        return "".join(parts)

    if screen == 1:
        parts.append(chapter(1, "四个数字，构成一年的基本规格。"))
        parts.append(rise(text(6, 560, "Scale.", 164, cream, 700, "start", SANS, -6), 0.22, 0.8, static, 0, 42))
        parts.append(cutout_image("cutouts/shutter-curl.png", 922, 118, 112, 130, 0.34, static, rotate=12, settle=True))
        metrics = [
            (str(totals["valid_top_level_sessions"]), "次", "有效顶层会话"),
            (str(totals["active_days"]), "天", "有记录的日子"),
            (str(totals["normalized_workspaces"]), "个", "工作现场"),
            (str(round(totals["codex_turn_runtime_hours"])), "h", "回合运行时长"),
        ]
        for index, (value, unit, label) in enumerate(metrics):
            x = 64 + index * 240
            card = (
                f'<rect x="{x}" y="720" width="224" height="360" fill="{p["panel2"]}" stroke="{p["ink"]}" stroke-width="3"/>'
                + text(x + 24, 772, f"0{index + 1}", 18, red, 700, "start", MONO, 1.2)
                + text(x + 22, 924, value, 100, p["ink"], 700, "start", SANS, -5)
                + text(x + 200, 916, unit, 26, red, 700, "end", MONO)
                + f'<path d="M {x + 24} 962 H {x + 200}" stroke="{red}" stroke-width="4"/>'
                + text(x + 24, 1026, label, 32, p["ink2"], 600)
            )
            parts.append(rise(card, base + 0.46 + index * 0.09, 0.7, static, 0, 32))
        parts.append(fade(text(64, 1596, "口径不同，也能放在同一张跨页上。", 32, cream, 700), base + 1.12, 0.52, static))
        parts.append(cutout_image("cutouts/shutter-paper.png", 700, 1190, 256, 125, base + 1.18, static, rotate=-3, settle=True, opacity=0.96))
        parts.append(fade(text(64, 1820, "SCALE / DEFINITIONS MATTER", 18, "#FFE0D6", 700, "start", MONO, 1.1), base + 1.3, 0.46, static))
        return "".join(parts)

    if screen == 2:
        max_sessions = max(item["sessions"] for item in months)
        parts.append(chapter(2, "每个月的页面，都保留在同一条时间线上。"))
        parts.append(rise(text(6, 556, "Rhythm.", 136, p["ink"], 700, "start", SANS, -5), 0.22, 0.8, static, 0, 42))
        parts.append(cutout_image("cutouts/shutter-strip.png", 628, 606, 400, 156, 0.42, static, rotate=-3, settle=True))
        parts.append(cutout_image("cutouts/shutter-curl.png", 892, 146, 112, 130, 0.34, static, rotate=10, settle=True))
        parts.append(rise(f'<rect x="0" y="800" width="1080" height="800" fill="{red}"/>', 0.5, 0.72, static, 0, 30))
        parts.append(fade(text(64, 872, f"{month_range_label(data)} / SESSIONS", 19, cream, 700, "start", MONO, 1.2), 0.66, 0.46, static))
        parts.append(fade(text(1016, 872, f"{facts['peak_month']} 月峰值 {max_sessions} 次", 23, cream, 700, "end"), 0.72, 0.46, static))
        baseline = 1470
        chart_left, chart_right = 92, 1040
        step = (chart_right - chart_left) / max(1, len(months))
        bar_w = min(64, step * 0.58)
        for index, item in enumerate(months):
            bx = chart_left + index * step + (step - bar_w) / 2
            height = 110 + 450 * item["sessions"] / max_sessions
            color = cream if index % 2 == 0 else p["ink"]
            parts.append(bar_height(bx, baseline, bar_w, height, color, base + 0.6 + index * 0.07, static))
            parts.append(fade(text(bx + bar_w / 2, baseline - height - 18, str(item["sessions"]), 25, cream, 700, "middle", MONO), base + 0.78 + index * 0.06, 0.42, static))
            parts.append(fade(text(bx + bar_w / 2, baseline + 54, item["month"] + "月", 26, cream, 700, "middle"), base + 0.82 + index * 0.06, 0.42, static))
        parts.append(fade(text(64, 1780, f"{month_range_label(data, english=True, spaced=True)} / 每月会话", 19, p["muted"], 700, "start", MONO, 1.2), base + 1.2, 0.46, static))
        return "".join(parts)

    if screen == 3:
        total = sum(item["sessions"] for item in categories)
        pct = round(categories[0]["sessions"] / total * 100)
        parts.append(chapter(3, "注意力有偏向，页面也如实反映。"))
        parts.append(rise(text(6, 604, f"{pct}%", 232, cream, 700, "start", SANS, -7), 0.22, 0.82, static, 0, 42))
        parts.append(fade(text(64, 690, "流向产品开发", 42, cream, 700), 0.5, 0.52, static))
        parts.append(fade(text(66, 744, f"{categories[0]['sessions']} / {total} 次有效会话", 32, "#FFE0D6", 600, "start", MONO), 0.6, 0.48, static))
        max_sessions = categories[0]["sessions"]
        for index, item in enumerate(categories):
            y = 868 + index * 100
            parts.append(fade(text(64, y + 30, item["name"], 32, cream, 600), base + 0.7 + index * 0.05, 0.42, static))
            parts.append(fade(text(1016, y + 31, str(item["sessions"]), 32, cream, 700, "end", MONO), base + 0.74 + index * 0.05, 0.42, static))
            parts.append(line(430, y + 16, 980, y + 16, base + 0.72 + index * 0.05, static, "#FFD2C6", 8, opacity=0.36))
            parts.append(bar_width(430, y + 11, 550 * item["sessions"] / max_sessions, 10, cream, base + 0.8 + index * 0.05, static, 5))
        parts.append(fade(text(64, 1630, f"前两大方向合计约 {facts['top_two']}%。", 32, cream, 700), base + 1.16, 0.52, static))
        parts.append(fade(text(64, 1700, "次数不是成果，只记录时间真实流向。", 32, "#FFE0D6", 500), base + 1.22, 0.48, static))
        parts.append(cutout_image("cutouts/shutter-wax.png", 834, 1446, 160, 160, base + 1.28, static, rotate=5, settle=True, opacity=0.94))
        parts.append(fade(text(64, 1820, "ATTENTION / READ IT HONESTLY", 18, "#FFE0D6", 700, "start", MONO, 1.1), base + 1.32, 0.46, static))
        return "".join(parts)

    if screen == 4:
        slots = project_slots(data)
        parts.append(chapter(4, "四个核心项目，占据两张跨页。"))
        parts.append(rise(text(6, 520, "Projects.", 128, p["ink"], 700, "start", SANS, -5), 0.22, 0.8, static, 0, 40))
        parts.append(cutout_image("cutouts/shutter-curl.png", 944, 544, 100, 116, 0.46, static, rotate=12, settle=True))
        positions = [(64, 620), (560, 620), (64, 1100), (560, 1100)]
        card_styles = [
            (p["ink"], cream, cream, red),
            (red, cream, "#FFE0D6", cream),
            (p["panel2"], p["ink"], p["muted"], red),
            (p["ink"], cream, "#C9C2B7", red),
        ]
        for index, (item, (x, y)) in enumerate(zip(slots, positions)):
            bg, card_fg, card_sub, accent = card_styles[index]
            name = truncate_units(item.get("_display_name") or item.get("name", "…"), 22)
            body = (
                f'<rect x="{x}" y="{y}" width="456" height="440" fill="{bg}" stroke="{p["ink"]}" stroke-width="3"/>'
                + text(x + 28, y + 46, f"PROJECT 0{index + 1}", 17, accent, 700, "start", MONO, 1.2)
                + text(x + 26, y + 116, name, 32, card_fg, 700)
            )
            if item.get("_placeholder"):
                body += text(x + 26, y + 232, "…", 92, card_sub, 500) + text(x + 126, y + 222, "未列入展示范围", 26, card_sub, 500)
            elif item.get("_masked"):
                body += (
                    text(x + 26, y + 212, item.get("_sessions_display", "…"), 42, card_fg, 700)
                    + text(x + 26, y + 274, item.get("_hours_display", "…"), 34, accent, 700)
                    + multi_text(x + 26, y + 340, excerpt_lines(item.get("summary", "部分信息已隐藏"), 26, 2), 21, card_sub, 400, 1.5)
                )
            else:
                body += (
                    text(x + 26, y + 222, str(item["sessions"]), 86, card_fg, 700, "start", SANS, -5)
                    + text(x + 280, y + 212, f"{item['hours']:.1f} h", 44, accent, 700)
                    + f'<path d="M {x + 26} {y + 262} H {x + 430}" stroke="{accent}" stroke-width="4" opacity="0.72"/>'
                    + multi_text(x + 26, y + 328, excerpt_lines(item["summary"], 26, 2), 21, card_sub, 400, 1.5)
                )
            parts.append(rise(body, base + 0.46 + index * 0.1, 0.7, static, 0, 32))
        parts.append(fade(text(524, 1672, "FOUR PROJECTS / ONE SPREAD", 20, p["ink"], 700, "start", MONO, 1.2), base + 1.1, 0.46, static))
        parts.append(fade(text(524, 1728, "四个名字，持续写在同一本年刊里。", 26, p["muted"], 500), base + 1.16, 0.48, static))
        parts.append(fade(text(64, 1820, "PROJECTS / KEEP COMING BACK", 18, p["muted"], 700, "start", MONO, 1.1), base + 1.28, 0.46, static))
        return "".join(parts)

    if screen == 5:
        slots = product_slots(data)
        parts.append(chapter(5, "八个产品方向，沿两张页面展开。"))
        parts.append(rise(text(6, 540, "Index.", 170, cream, 700, "start", SANS, -6), 0.22, 0.8, static, 0, 42))
        parts.append(cutout_image("cutouts/shutter-strip.png", 604, 146, 400, 156, 0.4, static, rotate=-2, settle=True))
        parts.append(cutout_image("cutouts/shutter-clip.png", 926, 334, 68, 204, base + 0.9, static, rotate=4, settle=True, opacity=0.94))
        for index, name in enumerate(slots[:8]):
            col = index % 2
            row = index // 2
            x = 64 if col == 0 else 560
            y = 738 + row * 250
            safe = truncate_units(name, 22)
            card = (
                f'<rect x="{x}" y="{y}" width="456" height="220" fill="{p["panel2"]}" stroke="{p["ink"]}" stroke-width="3"/>'
                + text(x + 28, y + 44, f"{index + 1:02d}", 20, red, 700, "start", MONO)
                + text(x + 28, y + 116, safe, 34, p["ink"], 700)
                + f'<path d="M {x + 28} {y + 142} H {x + 428}" stroke="{p["line"]}" stroke-width="2"/>'
                + text(x + 28, y + 190, "…" if safe == "…" else "SHOW / VERIFIED", 15, p["muted"], 700, "start", MONO, 1.1)
            )
            parts.append(rise(card, base + 0.46 + index * 0.055, 0.66, static, 0, 28))
        parts.append(fade(text(64, 1840, "省略号与区间，也是公开边界的一部分。", 32, cream, 600), base + 1.28, 0.48, static))
        return "".join(parts)

    if screen == 6:
        groups = [
            ("01 / AGENT", "AI · Skill · Agent", group_items(data, "AI · Skill · Agent")),
            ("02 / STORY", "内容与品牌", group_items(data, "内容与品牌")),
            ("03 / PLAY", "游戏 · 3D · 实验", group_items(data, "游戏 · 3D · 实验")),
        ]
        parts.append(chapter(6, "工具、故事与游戏，补足页面的宽度。"))
        parts.append(rise(text(6, 520, "More.", 188, p["ink"], 700, "start", SANS, -7), 0.22, 0.8, static, 0, 42))
        parts.append(cutout_image("cutouts/shutter-strip.png", 716, 158, 320, 125, 0.38, static, rotate=3, settle=True))
        strip_specs = [
            (620, red, cream, "#FFE0D6"),
            (1000, p["ink"], cream, "#C9C2B7"),
            (1380, p["panel2"], p["ink"], p["muted"]),
        ]
        for index, ((label, title, items), (y, bg, card_fg, card_sub)) in enumerate(zip(groups, strip_specs)):
            body = (
                f'<rect x="64" y="{y}" width="952" height="340" fill="{bg}" stroke="{p["ink"]}" stroke-width="3"/>'
                + text(98, y + 58, label, 19, card_sub, 700, "start", MONO, 1.2)
                + text(98, y + 128, title, 38, card_fg, 700)
            )
            for item_index, item in enumerate(items[:6]):
                col = item_index % 2
                row = item_index // 2
                body += text(98 + col * 470, y + 204 + row * 54, "· " + truncate_units(item, 24), 24, card_fg if col == 0 else card_sub, 500)
            parts.append(rise(quad_rotated(body, -0.7 + index * 0.7, 540, y + 170), base + 0.46 + index * 0.12, 0.7, static, 0, 32))
        parts.append(cutout_image("cutouts/shutter-curl.png", 944, 590, 100, 116, base + 0.9, static, rotate=12, settle=True))
        parts.append(fade(text(64, 1830, "TOOLS / STORY / PLAY / 2026", 18, p["muted"], 700, "start", MONO, 1.1), base + 1.3, 0.46, static))
        return "".join(parts)

    parts.append(chapter(7, "下一页，仍然可编辑。"))
    parts.append(rise(text(12, 606, "Craft.", 184, cream, 700, "start", SANS, -6), 0.22, 0.82, static, 0, 44))
    parts.append(rise(text(620, 452, "2027", 132, cream, 700, "start", SANS, -6), 0.34, 0.78, static, 0, 38))
    parts.append(fade(text(622, 522, "下一页，仍然可编辑。", 32, "#FFE0D6", 500), 0.52, 0.5, static))
    parts.append(line(622, 556, 1016, 556, base + 0.56, static, cream, 5))
    parts.append(cutout_image("cutouts/shutter-curl.png", 836, 128, 184, 213, 0.4, static, rotate=8, settle=True))
    parts.append(cutout_image("cutouts/shutter-strip.png", 64, 760, 448, 175, 0.7, static, rotate=-3, settle=True))
    parts.append(fade(text(64, 1040, "Codex 没有替我做决定。", 46, cream, 700), base + 0.86, 0.56, static))
    parts.append(fade(text(64, 1112, "它把“想到了”，缩短成“做出来了”。", 40, cream, 500), base + 0.96, 0.56, static))
    parts.append(cutout_image("cutouts/shutter-strip.png", 604, 1210, 400, 156, base + 0.92, static, rotate=3, settle=True))
    parts.append(fade(text(64, 1820, "TURN THE PAGE. SHOW WHAT COMES NEXT.", 18, "#FFE0D6", 700, "start", MONO, 1.1), base + 1.3, 0.46, static))
    return "".join(parts)


def riso_text(x, y, value, size, ink, pink, blue, weight=800, anchor="start", spacing=-3, scale_x=1.0, offset=7):
    def layer(color, dx, dy, opacity=0.82):
        content = text(x + dx, y + dy, value, size, color, weight, anchor, SANS, spacing)
        if scale_x != 1.0:
            content = f'<g transform="translate({fmt(x)} 0) scale({fmt(scale_x)} 1) translate({fmt(-x)} 0)">{content}</g>'
        return f'<g opacity="{fmt(opacity)}">{content}</g>'

    return layer(blue, -offset, offset * 0.55) + layer(pink, offset, -offset * 0.45) + layer(ink, 0, 0, 1)


def riso_stamp(p: dict, cx: float, cy: float, radius: float, base: float, static: bool, label="2026"):
    parts = [
        f'<circle cx="{cx}" cy="{cy}" r="{radius}" fill="{p["accent"]}" opacity="0.90"/>',
        f'<circle cx="{cx}" cy="{cy}" r="{radius - 30}" fill="{p["bg"]}" opacity="0.24"/>',
        halftone_dots(cx - radius * 0.72, cy - radius * 0.35, 8, 11, 18, 3.8, p["accent2"], 0.26),
        f'<circle cx="{cx}" cy="{cy}" r="{radius * 0.62:.1f}" fill="none" stroke="{p["accent2"]}" stroke-width="5"/>',
        text(cx, cy + 16, label, radius * 0.25, p["accent2"], 800, "middle", SANS, -1),
        text(cx, cy + radius * 0.43, "ONE HIT / PRINTED", max(18, radius * 0.14), p["accent2"], 700, "middle", MONO, 0.8),
    ]
    return rise("".join(parts), base, 0.72, static, 0, 30)


def draw_riso_screen(screen: int, data: dict, static: bool) -> str:
    p = palette("riso-print", screen)
    totals = data["totals"]
    months = data["monthly"]
    categories = sorted(data["categories"], key=lambda item: -item["sessions"])
    facts = year_facts(data)
    base = screen * SCREEN_SECONDS
    parts = [
        f'<rect width="1080" height="1920" fill="{p["bg"]}"/>',
        halftone_dots(760, 70, 4, 12, 14, 2.0, p["accent"], 0.18),
        combined_lines([(64, 122, 1016, 122), (64, 1794, 1016, 1794)], p["line"], 2, 0.86),
        fade(text(64, 84, "TWO-COLOUR PRESS / CODEX 2026", 19, p["ink"], 700, "start", MONO, 1.2), base + 0.04, 0.42, static),
        fade(text(1016, 84, f"EDITION {screen + 1:02d}/09", 19, p["muted"], 700, "end", MONO, 1.2), base + 0.04, 0.42, static),
    ]

    if screen == 7:
        return draw_activity_page("riso-print", data, static)

    if screen == 0:
        parts.append(rise(riso_text(56, 366, "A YEAR", 152, p["ink"], p["accent"], p["accent2"], 800, "start", -6), 0.16, 0.76, static, 0, 38))
        parts.append(rise(riso_text(56, 530, "IN PRINT.", 148, p["ink"], p["accent"], p["accent2"], 800, "start", -6, 0.88), 0.3, 0.76, static, 0, 38))
        parts.append(cutout_image("cutouts/riso-sun.png", 766, 208, 264, 267, 0.36, static, rotate=8, settle=True))
        parts.append(riso_stamp(p, 842, 614, 118, 0.5, static, "2026"))
        parts.append(fade(text(64, 654, data["title"], 48, p["ink"], 800), 0.56, 0.54, static))
        parts.append(fade(text(64, 712, "一年工作，压成两块油墨和九个章节。", 32, p["ink2"], 500), 0.66, 0.52, static))
        parts.append(rise(f'<rect x="64" y="892" width="952" height="458" fill="{p["accent2"]}"/>', 0.72, 0.76, static, 0, 36))
        parts.append(fade(text(102, 976, "ANNUAL ISSUE / LOCAL RECORD", 21, p["bg"], 700, "start", MONO, 1.2), 0.88, 0.48, static))
        parts.append(rise(text(100, 1162, "把想法，印成作品。", 72, p["bg"], 800), 0.94, 0.72, static, 0, 34))
        metrics = [
            (totals["valid_top_level_sessions"], "SESSIONS"),
            (totals["active_days"], "ACTIVE DAYS"),
            (totals["normalized_workspaces"], "SITES"),
            (round(totals["codex_turn_runtime_hours"]), "HOURS"),
        ]
        for index, (value, label) in enumerate(metrics):
            x = 100 + index * 226
            parts.append(fade(text(x, 1326, str(value), 62, p["bg"], 800, "start", SANS, -2), 1.06 + index * 0.06, 0.48, static))
            parts.append(fade(text(x, 1368, label, 24, p["bg"], 700, "start", MONO), 1.1 + index * 0.06, 0.42, static))
        footer = [("TWO-COLOUR PRINT", "Pink + blue hit once."), ("ONE HIT", "Every value lands once."), ("ON REGISTER", "Offsets are deliberate.")]
        for index, (title, note) in enumerate(footer):
            x = 64 + index * 322
            parts.append(fade(text(x, 1654, title, 20, p["ink"], 800, "start", MONO), 1.22 + index * 0.06, 0.44, static))
            parts.append(fade(text(x, 1706, note, 18, p["muted"], 600), 1.26 + index * 0.06, 0.4, static))
        parts.append(cutout_image("cutouts/riso-checker.png", 64, 1408, 420, 152, 1.12, static, rotate=-3, settle=True))
        parts.append(cutout_image("cutouts/riso-arrow.png", 642, 1418, 356, 191, 1.22, static, rotate=4, settle=True))
        parts.append(cutout_image("cutouts/riso-flower.png", 824, 748, 150, 132, 1.06, static, rotate=7, settle=True, opacity=0.94))
        return "".join(parts)

    if screen == 1:
        parts.append(rise(riso_text(56, 300, "STRENGTH", 138, p["ink"], p["accent"], p["accent2"], 800, "start", -5, 0.8), base + 0.16, 0.72, static, 0, 36))
        parts.append(rise(riso_text(56, 438, "IN NUMBERS.", 128, p["ink"], p["accent"], p["accent2"], 800, "start", -5, 0.78), base + 0.28, 0.72, static, 0, 36))
        metrics = [
            (str(totals["valid_top_level_sessions"]), "SESSIONS", p["accent"]),
            (str(totals["active_days"]), "ACTIVE DAYS", p["accent2"]),
            (str(totals["normalized_workspaces"]), "SITES", p["accent"]),
            (str(round(totals["codex_turn_runtime_hours"])), "HOURS", p["accent2"]),
        ]
        positions = [(64, 622), (560, 622), (64, 1110), (560, 1110)]
        for index, ((value, label, color), (x, y)) in enumerate(zip(metrics, positions)):
            parts.append(line(x, y - 44, x + 454, y - 44, base + 0.46 + index * 0.08, static, p["ink"], 3))
            parts.append(rise(riso_text(x - 4, y + 128, value, 176, color, p["accent"] if color != p["accent"] else p["accent2"], p["accent2"] if color != p["accent2"] else p["accent"], 800, "start", -6, 0.8, 6), base + 0.54 + index * 0.08, 0.68, static, 0, 34))
            parts.append(fade(text(x, y + 198, label, 32, p["ink"], 700, "start", MONO, 1.1), base + 0.74 + index * 0.08, 0.44, static))
        parts.append(cutout_image("cutouts/riso-checker.png", 604, 904, 300, 109, base + 0.9, static, rotate=-4, settle=True))
        parts.append(cutout_image("cutouts/riso-moon.png", 806, 1480, 172, 173, base + 1.1, static, rotate=-6, settle=True, opacity=0.94))
        return "".join(parts)

    if screen == 2:
        max_sessions = max(item["sessions"] for item in months)
        parts.append(rise(riso_text(56, 286, "LOUDER", 146, p["ink"], p["accent"], p["accent2"], 800, "start", -6, 0.8), base + 0.16, 0.72, static, 0, 36))
        parts.append(rise(riso_text(56, 422, "BY THE MONTH.", 110, p["ink"], p["accent"], p["accent2"], 800, "start", -5, 0.76), base + 0.28, 0.72, static, 0, 36))
        parts.append(cutout_image("cutouts/riso-sun.png", 884, 112, 138, 140, base + 0.42, static, rotate=8, settle=True))
        baseline = 1410
        chart_left, chart_right = 102, 1040
        step = (chart_right - chart_left) / max(1, len(months))
        bar_w = min(62, step * 0.58)
        for index, item in enumerate(months):
            bx = chart_left + index * step + (step - bar_w) / 2
            height = 100 + 442 * item["sessions"] / max_sessions
            color = p["accent"] if index % 2 == 0 else p["accent2"]
            parts.append(bar_height(bx, baseline, bar_w, height, color, base + 0.48 + index * 0.075, static, 0, p["ink"], 3))
            parts.append(fade(text(bx + bar_w / 2, baseline - height - 18, str(item["sessions"]), 24, p["ink"], 700, "middle", MONO), base + 0.68 + index * 0.07, 0.4, static))
            parts.append(fade(text(bx + bar_w / 2, baseline + 48, item["month"] + "月", 25, p["ink"], 700, "middle"), base + 0.72 + index * 0.07, 0.4, static))
        parts.append(fade(text(64, 1708, f"{month_range_label(data)}：每个月的记录，都只印一次。", 45, p["ink"], 800), base + 1.18, 0.54, static))
        parts.append(cutout_image("cutouts/riso-strip.png", 806, 1516, 204, 89, base + 1.3, static, rotate=-3, settle=True, opacity=0.94))
        return "".join(parts)

    if screen == 3:
        total = sum(item["sessions"] for item in categories)
        pct = round(categories[0]["sessions"] / total * 100)
        parts.append(cutout_image("cutouts/riso-sun.png", 526, 214, 418, 423, base + 0.26, static, rotate=8, settle=True))
        parts.append(cutout_image("cutouts/riso-arrow.png", 742, 126, 278, 149, base + 0.44, static, rotate=5, settle=True))
        parts.append(rise(riso_text(48, 494, f"{pct}%", 274, p["ink"], p["accent"], p["accent2"], 800, "start", -8, 0.76, 8), base + 0.16, 0.78, static, 0, 36))
        parts.append(fade(text(64, 602, "流向产品开发", 43, p["ink"], 800), base + 0.44, 0.54, static))
        parts.append(fade(text(66, 660, f"{categories[0]['sessions']} / {total} 次有效会话", 32, p["muted"], 600, "start", MONO), base + 0.54, 0.46, static))
        max_sessions = categories[0]["sessions"]
        for index, item in enumerate(categories):
            y = 878 + index * 114
            color = p["accent2"] if index < 2 else p["ink"]
            parts.append(fade(text(64, y + 28, item["name"], 32, p["ink"], 700), base + 0.62 + index * 0.055, 0.4, static))
            parts.append(fade(text(1000, y + 28, str(item["sessions"]), 32, color, 800, "end", MONO), base + 0.66 + index * 0.055, 0.4, static))
            parts.append(line(330, y + 16, 900, y + 16, base + 0.64 + index * 0.055, static, p["line"], 9))
            parts.append(bar_width(330, y + 11, 570 * item["sessions"] / max_sessions, 9, color, base + 0.74 + index * 0.055, static))
        parts.append(fade(text(64, 1760, "记录注意力，不把次数冒充成果。", 43, p["ink"], 800), base + 1.24, 0.54, static))
        parts.append(cutout_image("cutouts/riso-rings.png", 838, 1432, 150, 150, base + 1.28, static, rotate=6, settle=True, opacity=0.94))
        return "".join(parts)

    if screen == 4:
        slots = project_slots(data)
        parts.append(rise(riso_text(56, 294, "FOUR", 150, p["ink"], p["accent"], p["accent2"], 800, "start", -6), base + 0.16, 0.72, static, 0, 36))
        parts.append(rise(riso_text(56, 432, "ON PRESS.", 132, p["ink"], p["accent"], p["accent2"], 800, "start", -5, 0.82), base + 0.28, 0.72, static, 0, 36))
        positions = [(64, 560), (550, 560), (64, 1094), (550, 1094)]
        for index, (item, (x, y)) in enumerate(zip(slots, positions)):
            name = truncate_units(item.get("_display_name") or item.get("name", "…"), 24)
            color = p["accent"] if index % 2 == 0 else p["accent2"]
            body = (
                f'<rect x="{x + 8}" y="{y + 8}" width="466" height="470" fill="{p["accent"] if index % 2 == 0 else p["accent2"]}" opacity="0.22"/>'
                + f'<rect x="{x}" y="{y}" width="466" height="470" fill="{p["panel2"]}" stroke="{p["ink"]}" stroke-width="5"/>'
                + text(x + 32, y + 54, f"PLATE 0{index + 1}", 20, color, 800, "start", MONO)
                + text(x + 32, y + 132, name, 34, p["ink"], 800)
            )
            if item.get("_placeholder"):
                body += text(x + 233, y + 272, "…", 132, p["muted"], 500, "middle") + text(x + 233, y + 350, "未列入展示范围", 26, p["muted"], 600, "middle")
            elif item.get("_masked"):
                body += (
                    text(x + 32, y + 246, item.get("_sessions_display", "…"), 52, p["ink"], 800)
                    + text(x + 32, y + 326, item.get("_hours_display", "…"), 42, color, 800)
                    + multi_text(x + 32, y + 398, excerpt_lines(item.get("summary", "部分信息已隐藏"), 17, 2), 23, p["ink2"], 500, 1.45)
                )
            else:
                body += (
                    text(x + 30, y + 254, str(item["sessions"]), 108, p["ink"], 800, "start", SANS, -5)
                    + text(x + 198, y + 242, "会话", 22, p["muted"], 500)
                    + text(x + 436, y + 254, f"{item['hours']:.1f} h", 44, color, 800, "end", SANS, -1)
                    + line(x + 32, y + 316, x + 434, y + 316, base + 0.68 + index * 0.1, static, p["line"], 2)
                    + multi_text(x + 32, y + 388, excerpt_lines(item["summary"], 30, 2), 23, p["ink2"], 500, 1.52)
                )
            parts.append(rise(body, base + 0.46 + index * 0.1, 0.68, static, 0, 32))
        parts.append(fade(text(470, 1688, "FOUR ON PRESS / 2026", 26, p["ink"], 800, "start", MONO, 1.1), base + 1.08, 0.48, static))
        return "".join(parts)

    if screen == 5:
        slots = product_slots(data)
        parts.append(rise(riso_text(56, 294, "THE", 148, p["ink"], p["accent"], p["accent2"], 800, "start", -6), base + 0.16, 0.72, static, 0, 36))
        parts.append(rise(riso_text(56, 432, "INDEX.", 144, p["ink"], p["accent"], p["accent2"], 800, "start", -6), base + 0.28, 0.72, static, 0, 36))
        for index, name in enumerate(slots[:8]):
            col = index % 2
            row = index // 2
            x = 64 if col == 0 else 560
            y = 580 + row * 272
            color = p["accent"] if index % 2 == 0 else p["accent2"]
            parts.append(fade(riso_text(x, y + 98, f"{index + 1:02d}", 96, color, p["accent"] if color != p["accent"] else p["accent2"], p["accent2"] if color != p["accent2"] else p["accent"], 800, "start", -4, 0.76, 5), base + 0.46 + index * 0.06, 0.52, static))
            parts.append(fade(text(x + 130, y + 92, truncate_units(name, 22), 34, p["ink"], 800), base + 0.52 + index * 0.06, 0.44, static))
            parts.append(line(x, y + 124, x + 456, y + 124, base + 0.52 + index * 0.06, static, p["ink"], 2))
        parts.append(cutout_image("cutouts/riso-checker.png", 64, 1574, 400, 145, base + 1.06, static, rotate=-3, settle=True))
        return "".join(parts)

    if screen == 6:
        groups = [
            ("AGENT", group_items(data, "AI · Skill · Agent"), 64),
            ("STORY", group_items(data, "内容与品牌"), 388),
            ("PLAY", group_items(data, "游戏 · 3D · 实验"), 712),
        ]
        parts.append(rise(riso_text(56, 286, "MORE", 148, p["ink"], p["accent"], p["accent2"], 800, "start", -6), base + 0.16, 0.72, static, 0, 36))
        parts.append(rise(riso_text(56, 424, "THAN ONE HIT.", 104, p["ink"], p["accent"], p["accent2"], 800, "start", -5, 0.78), base + 0.28, 0.72, static, 0, 36))
        for index, (label, items, x) in enumerate(groups):
            parts.append(fade(text(x, 628, label, 34, p["accent2"] if index == 1 else p["accent"], 800, "start", SANS, -1), base + 0.46 + index * 0.1, 0.5, static))
            parts.append(line(x, 660, x + 292, 660, base + 0.48 + index * 0.1, static, p["ink"], 3))
            for item_index, item in enumerate(items[:6]):
                parts.append(fade(text(x, 752 + item_index * 116, truncate_units(item, 22), 23, p["ink"], 600), base + 0.58 + index * 0.1 + item_index * 0.04, 0.36, static))
        parts.append(riso_stamp(p, 878, 1578, 128, base + 1.04, static, "2026"))
        parts.append(fade(text(64, 1712, "省略号背后，是完整保留的年度工作记录。", 32, p["ink"], 700), base + 1.12, 0.52, static))
        return "".join(parts)

    parts.append(rise(riso_text(48, 420, "KEEP", 172, p["ink"], p["accent"], p["accent2"], 800, "start", -7, 0.78), base + 0.16, 0.76, static, 0, 38))
    parts.append(rise(riso_text(48, 598, "PRINTING.", 150, p["ink"], p["accent"], p["accent2"], 800, "start", -6, 0.76), base + 0.3, 0.76, static, 0, 38))
    parts.append(cutout_image("cutouts/riso-sun.png", 760, 430, 252, 255, base + 0.46, static, rotate=10, settle=True))
    parts.append(cutout_image("cutouts/riso-arrow.png", 64, 1250, 320, 172, base + 0.72, static, rotate=-4, settle=True))
    parts.append(line(64, 872, 1016, 872, base + 0.62, static, p["ink"], 3))
    parts.append(fade(text(64, 1012, "继续，把想法做成作品。", 62, p["ink"], 800), base + 0.74, 0.56, static))
    parts.append(fade(text(64, 1094, "Codex 没有替我做决定。", 44, p["ink2"], 600), base + 0.86, 0.54, static))
    parts.append(fade(text(64, 1166, "它把“想到了”，缩短成“做出来了”。", 40, p["ink2"], 500), base + 0.96, 0.54, static))
    parts.append(fade(text(64, 1740, f"2026 / {totals['valid_top_level_sessions']} SESSIONS / ONE CONTINUING PRINT RUN", 21, p["muted"], 700, "start", MONO), base + 1.22, 0.5, static))
    return "".join(parts)


def dial_arc_points(cx: float, cy: float, radius: float, start: float = 192, end: float = 348):
    points = []
    for angle in (start, end):
        radians = math.radians(angle)
        points.append((cx + radius * math.cos(radians), cy + radius * math.sin(radians)))
    return points


def dial_header(p: dict, index: int, title: str, subtitle: str, base: float, static: bool):
    title_text, title_size = fit_text(title, 74, 948, 48)
    subtitle_size = fit_size(subtitle, 32, 948, 28)
    return (
        fade(text(64, 92, f"{index:02d} / DIAL INDEX", 20, p["muted"], 700, "start", MONO, 1.4), base + 0.06, 0.46, static)
        + fade(text(1016, 92, "CODEX 2026", 20, p["muted"], 700, "end", MONO, 1.4), base + 0.1, 0.46, static)
        + rise(text(62, 258, title_text, title_size, p["ink"], 700, "start", SANS, -3), base + 0.18, 0.74, static, 0, 34)
        + fade(text(66, 322, subtitle, subtitle_size, p["muted"], 400), base + 0.38, 0.52, static)
    )


def draw_dial_screen(screen: int, data: dict, static: bool) -> str:
    p = palette("dial-index", screen)
    totals = data["totals"]
    months = data["monthly"]
    categories = sorted(data["categories"], key=lambda item: -item["sessions"])
    facts = year_facts(data)
    base = screen * SCREEN_SECONDS
    peak = max(months, key=lambda item: item["sessions"])
    peak_index = months.index(peak)
    peak_angle = 192 + (156 * peak_index / max(1, len(months) - 1))
    parts = [f'<rect width="1080" height="1920" fill="{p["bg"]}"/>']

    if screen == 7:
        return draw_activity_page("dial-index", data, static)

    if screen == 0:
        parts.append(fade(text(64, 86, "CODEX  /  YEAR IN NUMBERS", 20, p["muted"], 700, "start", MONO, 1.4), 0.06, 0.46, static))
        parts.append(fade(text(1016, 86, "2026", 20, p["muted"], 700, "end", MONO, 1.4), 0.1, 0.46, static))
        parts.append(cutout_image("cutouts/dial-index.png", 64, 122, 112, 32, 0.14, static, motion="fade", opacity=0.9))
        parts.append(cutout_image("cutouts/dial-face-clean.png", 250, 318, 580, 586, 0.16, static, motion="zoom"))
        parts.append(letter_stagger(str(totals["valid_top_level_sessions"]), 540, 678, 190, p["ink"], 700, "middle", SANS, -9, 0.5, 0.09, 0.42, static))
        parts.append(fade(text(540, 976, "次协作 / SESSIONS", 32, p["muted"], 600, "middle", MONO, 1.2), 0.68, 0.5, static))
        parts.append(rise(text(540, 1114, f"{totals['valid_top_level_sessions']} 次协作，", 84, p["ink"], 700, "middle", SANS, -3), 0.82, 0.78, static, 0, 36))
        parts.append(rise(text(226, 1220, "把一年做成", 84, p["ink"], 700, "start", SANS, -3), 0.94, 0.78, static, 0, 36))
        parts.append(rise(text(648, 1220, "作品。", 84, p["accent"], 700, "start", SANS, -3), 1.02, 0.78, static, 0, 36))
        parts.append(cutout_image("cutouts/dial-index.png", 468, 1314, 144, 41, 1.08, static, motion="fade", opacity=0.92))
        parts.append(cutout_image("cutouts/dial-gear.png", 88, 1566, 174, 174, 1.2, static, rotate=-8, settle=True, opacity=0.9))
        parts.append(fade(text(540, 1474, "向下，读取这一年的刻度。", 32, p["muted"], 500, "middle"), 1.28, 0.54, static))
        return "".join(parts)

    if screen == 1:
        parts.append(dial_header(p, 1, "数字，有刻度。", "四个口径，标记一年的基本尺度。", base, static))
        parts.append(cutout_image("cutouts/dial-face-clean.png", 346, 382, 388, 392, base + 0.34, static, motion="zoom"))
        parts.append(fade(text(540, 610, str(totals["valid_top_level_sessions"]), 104, p["ink"], 700, "middle", SANS, -5), base + 0.56, 0.62, static))
        parts.append(fade(text(540, 832, "SESSIONS / YEAR", 18, p["muted"], 700, "middle", MONO, 1.2), base + 0.68, 0.46, static))
        parts.append(cutout_image("cutouts/dial-crown.png", 84, 424, 176, 174, base + 0.5, static, rotate=-7, settle=True, opacity=0.94))
        metrics = [
            (str(totals["valid_top_level_sessions"]), "次", "有效顶层会话", f"{facts['months']} 个月 · 日均约 {facts['avg']:.1f} 次"),
            (str(totals["active_days"]), "天", "有记录的日子", f"占记录周期约 {facts['active_ratio']:.1f}%"),
            (str(totals["normalized_workspaces"]), "个", "项目 / 工作现场", f"另有 {totals['raw_working_directories']} 个原始目录"),
            (str(round(totals["codex_turn_runtime_hours"])), "h", "回合运行时长", "包含等待与并行"),
        ]
        for index, (value, unit, label, note) in enumerate(metrics):
            y = 1008 + index * 174
            parts.append(line(64, y - 54, 1016, y - 54, base + 0.78 + index * 0.07, static, p["line"], 2))
            parts.append(fade(text(62, y, value, 88, p["ink"], 700, "start", SANS, -4), base + 0.82 + index * 0.07, 0.56, static))
            parts.append(fade(text(228, y - 10, unit, 24, p["accent"], 700, "start", MONO), base + 0.9 + index * 0.07, 0.44, static))
            parts.append(line(288, y - 46, 288, y + 34, base + 0.84 + index * 0.07, static, p["line"], 2))
            parts.append(fade(text(320, y - 12, label, 32, p["ink"], 700), base + 0.88 + index * 0.07, 0.48, static))
            parts.append(fade(text(322, y + 32, note, 32, p["muted"], 400), base + 0.96 + index * 0.07, 0.46, static))
        parts.append(fade(text(64, 1770, "每一个数字，都有自己的刻度。", 32, p["muted"], 500), base + 1.36, 0.5, static))
        return "".join(parts)

    if screen == 2:
        max_sessions = max(item["sessions"] for item in months)
        parts.append(dial_header(p, 2, "月份，是刻度。", f"{facts['months']} 个月的记录，按月落在同一把尺上。", base, static))
        parts.append(cutout_image("cutouts/dial-face.png", 68, 438, 372, 376, base + 0.34, static, rotate=-4, motion="zoom"))
        parts.append(fade(text(520, 592, f"{facts['peak_month']} 月峰值", 34, p["muted"], 600), base + 0.56, 0.5, static))
        parts.append(rise(text(512, 760, str(max_sessions), 178, p["ink"], 700, "start", SANS, -7), base + 0.64, 0.7, static, 0, 34))
        parts.append(fade(text(520, 824, "次 / 单月最高", 26, p["accent"], 700), base + 0.82, 0.5, static))
        parts.append(fade(text(520, 880, month_note_short(data), 23, p["muted"], 400), base + 0.9, 0.48, static))
        parts.append(cutout_image("cutouts/dial-glass.png", 812, 440, 198, 154, base + 0.56, static, rotate=5, settle=True, opacity=0.94))
        parts.append(cutout_image("cutouts/dial-index.png", 64, 1040, 110, 31, base + 0.98, static, motion="fade", opacity=0.9))
        columns = 4 if len(months) <= 8 else 6
        cell_width = 952 / columns
        line_width = 196 if columns == 4 else cell_width - 28
        number_size = 78 if columns == 4 else 62
        row_step = 272 if columns == 4 else 300
        for index, item in enumerate(months):
            col = index % columns
            row = index // columns
            x = 64 + col * cell_width
            y = 1140 + row * row_step
            parts.append(fade(text(x, y, item["month"] + " 月", 24, p["muted"], 600, "start", MONO), base + 0.86 + index * 0.055, 0.4, static))
            parts.append(rise(text(x - 3, y + 92, str(item["sessions"]), number_size, p["ink"], 700, "start", SANS, -4), base + 0.9 + index * 0.055, 0.56, static, 0, 24))
            parts.append(line(x, y + 124, x + line_width, y + 124, base + 1.0 + index * 0.055, static, p["line"], 8))
            parts.append(bar_width(x, y + 119, line_width * item["sessions"] / max_sessions, 8, p["accent"] if item["sessions"] == max_sessions else p["ink"], base + 1.06 + index * 0.055, static, 4))
        parts.append(fade(text(64, 1780, "刻度不是终点，是下一次抬升的起点。", 26, p["muted"], 500), base + 1.34, 0.5, static))
        return "".join(parts)

    if screen == 3:
        total = sum(item["sessions"] for item in categories)
        pct = round(categories[0]["sessions"] / total * 100)
        parts.append(dial_header(p, 3, "注意力，落在哪里。", "次数不是成果，只记录时间真实流向。", base, static))
        cx, cy, radius = 290, 700, 236
        (ax1, ay1), (ax2, ay2) = dial_arc_points(cx, cy, radius, 192, 348)
        arc_path = f"M {fmt(ax1)} {fmt(ay1)} A {radius} {radius} 0 0 1 {fmt(ax2)} {fmt(ay2)}"
        arc_len = radius * math.radians(156)
        parts.append(draw_path(arc_path, arc_len, p["line"], 14, base + 0.34, 0.9, static, linecap="butt"))
        parts.append(draw_path(arc_path, arc_len, p["accent"], 14, base + 0.48, 1.0, static, dash=f"{arc_len * pct / 100:.1f} {arc_len:.1f}", linecap="butt"))
        for index, item in enumerate(months):
            angle = math.radians(192 + 156 * index / max(1, len(months) - 1))
            tick_color = p["accent"] if item["sessions"] == peak["sessions"] else p["muted"]
            parts.append(line(
                cx + (radius - 16) * math.cos(angle),
                cy + (radius - 16) * math.sin(angle),
                cx + (radius + 6) * math.cos(angle),
                cy + (radius + 6) * math.sin(angle),
                base + 0.56 + index * 0.025,
                static,
                tick_color,
                3,
            ))
        parts.append(dial_hand_image(cx, cy, 190, 192 + 156 * pct / 100, base + 0.68, static))
        parts.append(rise(text(290, 932, f"{pct}%", 150, p["ink"], 700, "middle", SANS, -6), base + 0.5, 0.66, static, 0, 32))
        parts.append(fade(text(290, 994, "流向产品开发", 32, p["ink2"], 600, "middle"), base + 0.78, 0.5, static))
        parts.append(fade(text(290, 1040, f"{categories[0]['sessions']} / {total} 次", 32, p["muted"], 600, "middle", MONO), base + 0.86, 0.46, static))
        for index, item in enumerate(categories[:3]):
            y = 520 + index * 168
            parts.append(fade(text(610, y, f"0{index + 1}", 22, p["accent"], 700, "start", MONO), base + 0.44 + index * 0.07, 0.44, static))
            parts.append(fade(text(610, y + 42, item["name"], 32, p["ink"], 700), base + 0.48 + index * 0.07, 0.46, static))
            parts.append(fade(text(1000, y + 42, str(item["sessions"]), 34, p["ink"], 700, "end", MONO), base + 0.52 + index * 0.07, 0.46, static))
            parts.append(line(610, y + 70, 1000, y + 70, base + 0.5 + index * 0.07, static, p["line"], 2))
        parts.append(fade(text(64, 1128, "其余去向", 21, p["muted"], 700, "start", MONO, 1.2), base + 0.82, 0.46, static))
        max_sessions = categories[0]["sessions"]
        for index, item in enumerate(categories[3:]):
            col = index % 2
            row = index // 2
            x = 64 + col * 486
            y = 1218 + row * 142
            parts.append(fade(text(x, y, item["name"], 32, p["ink"], 600), base + 0.9 + index * 0.055, 0.42, static))
            parts.append(fade(text(x + 438, y, str(item["sessions"]), 32, p["ink"], 700, "end", MONO), base + 0.94 + index * 0.055, 0.42, static))
            parts.append(line(x, y + 30, x + 438, y + 30, base + 0.94 + index * 0.055, static, p["line"], 2))
            parts.append(bar_width(x, y + 26, 438 * item["sessions"] / max_sessions, 8, p["accent2"], base + 1.0 + index * 0.055, static, 4))
        parts.append(fade(text(540, 1742, f"前两大方向合计约 {facts['top_two']}%。", 32, p["ink2"], 600, "middle"), base + 1.46, 0.52, static))
        parts.append(cutout_image("cutouts/dial-pin.png", 812, 1516, 208, 155, base + 1.3, static, rotate=7, settle=True, opacity=0.94))
        return "".join(parts)

    if screen == 4:
        slots = project_slots(data)
        parts.append(dial_header(p, 4, "继续回来的项目。", "长期回到同一个现场，才形成真正主线。", base, static))
        for index, item in enumerate(slots):
            y = 450 + index * 302
            name = truncate_units(item.get("_display_name") or item.get("name", "…"), 22)
            parts.append(line(64, y - 36, 1016, y - 36, base + 0.44 + index * 0.1, static, p["line"], 2))
            parts.append(fade(text(64, y + 24, f"0{index + 1}", 28, p["accent"], 700, "start", MONO), base + 0.48 + index * 0.1, 0.44, static))
            parts.append(rise(text(136, y + 26, name, 40, p["ink"], 700), base + 0.52 + index * 0.1, 0.56, static, 0, 24))
            if item.get("_placeholder"):
                parts.append(fade(text(64, y + 136, "…", 76, p["muted"], 500), base + 0.66 + index * 0.1, 0.5, static))
                parts.append(fade(text(160, y + 128, "未列入本次展示范围", 27, p["muted"], 500), base + 0.7 + index * 0.1, 0.46, static))
            elif item.get("_masked"):
                parts.append(fade(text(136, y + 112, item.get("_sessions_display", "…"), 38, p["ink"], 700), base + 0.66 + index * 0.1, 0.5, static))
                parts.append(fade(text(136, y + 162, item.get("_hours_display", "…"), 28, p["accent"], 600), base + 0.72 + index * 0.1, 0.46, static))
                parts.append(fade(text(64, y + 230, excerpt_lines(item.get("summary", "部分信息已隐藏"), 50, 1)[0], 23, p["muted"], 400), base + 0.76 + index * 0.1, 0.44, static))
            else:
                parts.append(fade(text(1016, y + 28, str(item["sessions"]) + " 次", 42, p["ink"], 700, "end", SANS, -1), base + 0.62 + index * 0.1, 0.5, static))
                parts.append(fade(text(1016, y + 80, f"{item['hours']:.1f} h", 27, p["accent"], 700, "end", MONO), base + 0.68 + index * 0.1, 0.46, static))
                parts.append(fade(text(64, y + 136, item.get("period", "…"), 22, p["muted"], 600, "start", MONO), base + 0.72 + index * 0.1, 0.44, static))
                parts.append(fade(text(64, y + 190, excerpt_lines(item["summary"], 50, 1)[0], 25, p["ink2"], 400), base + 0.78 + index * 0.1, 0.46, static))
        parts.append(cutout_image("cutouts/dial-index.png", 64, 1612, 110, 31, base + 1.2, static, motion="fade", opacity=0.9))
        parts.append(cutout_image("cutouts/dial-face.png", 890, 1580, 196, 198, base + 1.14, static, rotate=4, settle=True))
        parts.append(fade(text(540, 1772, "名字、次数与时长，都保留同一条基线。", 25, p["muted"], 500, "middle"), base + 1.42, 0.5, static))
        return "".join(parts)

    if screen == 5:
        slots = product_slots(data)
        parts.append(dial_header(p, 5, "产品索引。", "八个方向，沿同一条竖线展开。", base, static))
        parts.append(cutout_image("cutouts/dial-index.png", 64, 388, 110, 31, base + 0.34, static, motion="fade", opacity=0.9))
        parts.append(cutout_image("cutouts/dial-face.png", 886, 118, 148, 150, base + 0.3, static, rotate=6, settle=True))
        for index, name in enumerate(slots[:8]):
            col = index % 2
            row = index // 2
            x = 64 + col * 486
            y = 438 + row * 304
            safe = truncate_units(name, 24)
            parts.append(fade(text(x, y + 30, f"{index + 1:02d}", 42, p["muted"], 600, "start", MONO, -1), base + 0.44 + index * 0.065, 0.46, static))
            parts.append(rise(text(x, y + 106, safe, 34, p["ink"], 700), base + 0.5 + index * 0.065, 0.52, static, 0, 22))
            parts.append(line(x, y + 142, x + 438, y + 142, base + 0.56 + index * 0.065, static, p["line"], 2))
            parts.append(fade(text(x + 438, y + 30, "…" if safe == "…" else "INDEX", 19, p["accent"] if safe == "…" else p["muted"], 700, "end", MONO, 1.2), base + 0.54 + index * 0.065, 0.4, static))
        parts.append(fade(text(540, 1772, "省略号与区间，也是公开边界的一部分。", 32, p["muted"], 500, "middle"), base + 1.3, 0.5, static))
        return "".join(parts)

    if screen == 6:
        groups = [
            ("AGENT", "AI · Skill · Agent", group_items(data, "AI · Skill · Agent")),
            ("STORY", "内容与品牌", group_items(data, "内容与品牌")),
            ("PLAY", "游戏 · 3D · 实验", group_items(data, "游戏 · 3D · 实验")),
        ]
        parts.append(dial_header(p, 6, "不止一种刻度。", "工具、故事与游戏，让系统保持可玩。", base, static))
        face_opacity = [0.95, 0.66, 0.36]
        face_rotate = [0, 4, -4]
        for section, (code, label, items) in enumerate(groups):
            y = 432 + section * 420
            parts.append(line(64, y - 30, 1016, y - 30, base + 0.42 + section * 0.12, static, p["line"], 2))
            parts.append(rise(text(64, y + 62, code, 54, p["ink"], 700, "start", SANS, -2), base + 0.46 + section * 0.12, 0.56, static, 0, 24))
            parts.append(fade(text(64, y + 104, label, 22, p["muted"], 500), base + 0.58 + section * 0.12, 0.44, static))
            parts.append(cutout_image("cutouts/dial-face.png", 76, y + 142, 164, 166, base + 0.62 + section * 0.12, static, rotate=face_rotate[section], motion="pop", opacity=face_opacity[section]))
            for index, item in enumerate(items[:6]):
                col = index % 2
                row = index // 2
                x = 360 + col * 332
                item_y = y + 30 + row * 98
                parts.append(fade(text(x, item_y, "·", 28, p["accent"], 700), base + 0.58 + section * 0.12 + index * 0.04, 0.4, static))
                parts.append(fade(text(x + 22, item_y, truncate_units(item, 24), 25, p["ink2"], 500), base + 0.6 + section * 0.12 + index * 0.04, 0.42, static))
        parts.append(fade(text(540, 1768, "可验证的工具，也会成为下一年的能力。", 27, p["muted"], 500, "middle"), base + 1.28, 0.5, static))
        return "".join(parts)

    parts.append(dial_header(p, 8, "继续，把想法做完。", "让每一个想法，都有下一次刻度。", base, static))
    parts.append(cutout_image("cutouts/dial-face.png", 900, 104, 116, 119, base + 0.2, static, rotate=6, motion="pop", opacity=0.92))
    parts.append(fade(f'<circle cx="540" cy="720" r="232" fill="none" stroke="{p["line"]}" stroke-width="4"/>', base + 0.34, 0.7, static))
    parts.append(fade(f'<circle cx="540" cy="720" r="206" fill="none" stroke="{p["line"]}" stroke-width="2"/>', base + 0.4, 0.7, static))
    for index in range(12):
        angle = math.radians(-90 + index * 30)
        x1 = 540 + 206 * math.cos(angle)
        y1 = 720 + 206 * math.sin(angle)
        x2 = 540 + (226 if index % 3 == 0 else 218) * math.cos(angle)
        y2 = 720 + (226 if index % 3 == 0 else 218) * math.sin(angle)
        parts.append(line(x1, y1, x2, y2, base + 0.46 + index * 0.02, static, p["muted"], 3 if index % 3 == 0 else 2))
    parts.append(dial_hand_image(540, 720, 196, -54, base + 0.58, static, sweep=70))
    parts.append(rise(text(540, 748, "2027", 116, p["ink"], 700, "middle", SANS, -6), base + 0.56, 0.74, static, 0, 32))
    parts.append(fade(text(540, 1020, "NEXT / CONTINUE", 20, p["accent"], 700, "middle", MONO, 1.4), base + 0.8, 0.48, static))
    for index, word in enumerate(["BUILD", "SHIP", "LEARN", "REPEAT"]):
        x = 160 + index * 254
        parts.append(fade(text(x, 1098, word, 19, p["muted"], 700, "middle", MONO, 1.2), base + 0.92 + index * 0.06, 0.44, static))
    parts.append(cutout_image("cutouts/dial-index.png", 64, 1146, 110, 31, base + 0.96, static, motion="fade", opacity=0.9))
    parts.append(fade(text(540, 1280, "Codex 没有替我做决定。", 42, p["ink2"], 500, "middle"), base + 0.88, 0.56, static))
    parts.append(fade(text(540, 1346, "它把“想到了”，缩短成“做出来了”。", 38, p["muted"], 400, "middle"), base + 0.98, 0.56, static))
    parts.append(cutout_image("cutouts/dial-face.png", 376, 1430, 328, 331, base + 1.04, static, motion="fade", opacity=0.13))
    parts.append(fade(text(540, 1792, f"2026 / {totals['valid_top_level_sessions']} SESSIONS / ONE CONTINUING INDEX", 19, p["muted"], 700, "middle", MONO, 1.2), base + 1.3, 0.46, static))
    return "".join(parts)


MONTH_ABBR = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")


def compact_tokens(value: int) -> str:
    if value >= 1_000_000_000:
        return f"{value / 1_000_000_000:.2f}B"
    if value >= 1_000_000:
        return f"{value / 1_000_000:.1f}M"
    if value >= 1_000:
        return f"{value / 1_000:.1f}K"
    return str(value)


def activity_calendar(data: dict) -> dict:
    """Build a full-year day grid from the optional snapshot.daily data."""
    raw_year = str(data.get("year") or (data.get("range") or {}).get("year") or "").strip()
    if not raw_year[:4].isdigit():
        years = sorted(
            {
                str(item.get("date") or "")[:4]
                for item in data.get("daily") or []
                if str(item.get("date") or "")[:4].isdigit()
            }
        )
        raw_year = years[-1] if years else str(date.today().year)
    year = int(raw_year[:4])
    first_day = date(year, 1, 1)
    last_day = date(year, 12, 31)
    total_days = (last_day - first_day).days + 1

    active = {}
    for item in data.get("daily") or []:
        day_text = str(item.get("date") or "")
        if not day_text.startswith(f"{year}-"):
            continue
        try:
            day = date.fromisoformat(day_text)
        except ValueError:
            continue
        sessions = max(0, int(item.get("sessions") or 0))
        if sessions <= 0:
            continue
        tokens = item.get("tokens")
        active[day] = {
            "sessions": sessions,
            "tokens": None if tokens is None else max(0, int(tokens)),
        }

    token_mode = bool(active) and all(entry["tokens"] is not None for entry in active.values())
    levels = {}
    total_tokens = 0
    if token_mode:
        total_tokens = sum(int(entry["tokens"]) for entry in active.values())
        distinct = sorted({int(entry["tokens"]) for entry in active.values()})
        if len(distinct) == 1:
            levels = {day: 2 for day in active}
        else:
            rank = {value: index for index, value in enumerate(distinct)}
            span = len(distinct) - 1
            for day, entry in active.items():
                levels[day] = 1 + round(rank[int(entry["tokens"])] * 3 / span)
    else:
        levels = {day: 2 for day in active}

    longest = current = 0
    cursor = first_day
    while cursor <= last_day:
        if cursor in active:
            current += 1
            longest = max(longest, current)
        else:
            current = 0
        cursor += timedelta(days=1)

    peak_day = None
    if active:
        peak_day = max(sorted(active), key=lambda day: (active[day]["sessions"], active[day]["tokens"] or 0))

    week_start = first_day - timedelta(days=(first_day.weekday() + 1) % 7)
    week_count = ((last_day - week_start).days // 7) + 1
    weeks = []
    for week_index in range(week_count):
        column = []
        for row in range(7):
            day = week_start + timedelta(days=week_index * 7 + row)
            if first_day <= day <= last_day:
                column.append((row, levels.get(day, 0)))
        weeks.append(column)

    month_marks = []
    for month in range(1, 13):
        first_of_month = date(year, month, 1)
        month_marks.append(((first_of_month - week_start).days // 7, month))

    return {
        "year": year,
        "total_days": total_days,
        "week_start": week_start,
        "active": active,
        "active_days": len(active),
        "token_mode": token_mode,
        "total_tokens": total_tokens,
        "levels": levels,
        "longest_streak": longest,
        "peak_day": peak_day,
        "peak_sessions": active[peak_day]["sessions"] if peak_day else 0,
        "peak_tokens": active[peak_day]["tokens"] if peak_day else None,
        "weeks": weeks,
        "month_marks": month_marks,
    }


def heat_calendar(
    cal: dict,
    left: float,
    top: float,
    right: float,
    *,
    empty: str,
    colors: list[str],
    static: bool,
    begin: float,
    label_color: str,
    cell: float = 12.8,
    radius: float = 2.6,
    label_size: float = 15,
) -> str:
    weeks = cal["weeks"]
    pitch = (right - left - cell) / max(1, len(weeks) - 1)
    parts = []
    for week_index, month in cal["month_marks"]:
        parts.append(
            text(left + week_index * pitch, top - 22, MONTH_ABBR[month - 1], label_size, label_color, 700, "start", MONO, 1.0)
        )
    for row, label in ((1, "MON"), (3, "WED"), (5, "FRI")):
        parts.append(
            text(left - 16, top + row * pitch + cell * 0.84, label, 12.5, label_color, 600, "end", MONO, 0.6)
        )

    if not radius:
        chunk_size = max(1, math.ceil(len(weeks) / 4))
        for chunk_index in range(0, len(weeks), chunk_size):
            layers = {}
            for week_index in range(chunk_index, min(len(weeks), chunk_index + chunk_size)):
                for row, level in weeks[week_index]:
                    fill = colors[level - 1] if level else empty
                    x = left + week_index * pitch
                    y = top + row * pitch
                    layers.setdefault(fill, []).append(f"M{fmt(x)} {fmt(y)}h{fmt(cell)}v{fmt(cell)}h-{fmt(cell)}z")
            body = "".join(f'<path d="{" ".join(segments)}" fill="{fill}"/>' for fill, segments in layers.items())
            if not static:
                body = fade(body, begin + 0.64 + (chunk_index // chunk_size) * 0.12, 0.46, static)
            parts.append(body)
        return "".join(parts)

    rx = f' rx="{fmt(radius)}"' if radius else ""
    for week_index, column in enumerate(weeks):
        rects = []
        for row, level in column:
            fill = colors[level - 1] if level else empty
            rects.append(
                f'<rect x="{fmt(left + week_index * pitch)}" y="{fmt(top + row * pitch)}" '
                f'width="{fmt(cell)}" height="{fmt(cell)}"{rx} fill="{fill}"/>'
            )
        body = "".join(rects)
        if body and not static:
            body = fade(body, begin + 0.64 + week_index * 0.012, 0.42, static)
        parts.append(body)
    return "".join(parts)


def heat_legend(
    x: float,
    y: float,
    cal: dict,
    *,
    colors: list[str],
    empty: str,
    ink: str,
    static: bool,
    begin: float,
    size: float = 16,
) -> str:
    parts = []
    if cal["token_mode"]:
        parts.append(text(x, y, "少", size, ink, 600, "start", SANS))
        large = size >= 24
        start = x + (size * 1.45 if large else 30)
        step = size * 0.9 if large else 24
        swatch = size * 0.68 if large else 18
        swatch_y = y - swatch * 0.78
        for index, color in enumerate(colors):
            parts.append(
                f'<rect x="{fmt(start + index * step)}" y="{fmt(swatch_y)}" '
                f'width="{fmt(swatch)}" height="{fmt(swatch)}" rx="4" fill="{color}"/>'
            )
        parts.append(text(start + 4 * step + (10 if large else 6), y, "多", size, ink, 600, "start", SANS))
    else:
        cursor = x
        parts.append(text(cursor, y, "无记录", size, ink, 600, "start", SANS))
        cursor += _estimated_text_width("无记录", size) + 10
        swatch = size * 0.68 if size >= 24 else 18
        step = size * 0.9 if size >= 24 else 24
        parts.append(f'<rect x="{fmt(cursor)}" y="{fmt(y - swatch * 0.78)}" width="{fmt(swatch)}" height="{fmt(swatch)}" rx="4" fill="{empty}"/>')
        cursor += step
        parts.append(f'<rect x="{fmt(cursor)}" y="{fmt(y - swatch * 0.78)}" width="{fmt(swatch)}" height="{fmt(swatch)}" rx="4" fill="{colors[1]}"/>')
        cursor += step + 4
        parts.append(text(cursor, y, "有记录", size, ink, 600, "start", SANS))
    return fade("".join(parts), begin + 1.08, 0.5, static)


def count_up_text(
    value: str,
    x: float,
    y: float,
    size: float,
    color: str,
    begin: float,
    *,
    font=SANS,
    weight=700,
    anchor="start",
    spacing: float = 0,
    steps: int = 4,
    step_delay: float = 0.18,
) -> str:
    final = int(value)
    frames = [0]
    for index in range(1, steps - 1):
        frames.append(round(final * index / (steps - 1)))
    frames.append(final)
    frames = list(dict.fromkeys(frames))
    parts = []
    for index, frame in enumerate(frames[:-1]):
        frame_begin = begin + index * step_delay
        parts.append(
            f'<g opacity="0">'
            f'{text(x, y, str(frame), size, color, weight, anchor, font, spacing)}'
            f'<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;0.18;0.74;1" '
            f'begin="{fmt(frame_begin)}s" dur="{fmt(step_delay + 0.18)}s" fill="freeze" '
            'calcMode="spline" keySplines="0.2 0.7 0.2 1;0.2 0.7 0.2 1;0.2 0.7 0.2 1"/></g>'
        )
    final_begin = begin + (len(frames) - 1) * step_delay
    parts.append(
        f'<g opacity="0">'
        f'{text(x, y, str(frames[-1]), size, color, weight, anchor, font, spacing)}'
        f'<animate attributeName="opacity" values="0;1" begin="{fmt(final_begin)}s" dur="0.34s" fill="freeze" {EASE}/></g>'
    )
    return "".join(parts)


def activity_stats(
    cal: dict,
    *,
    static: bool,
    begin: float,
    ink: str,
    ink2: str,
    accent: str,
    rule: str,
    font=SANS,
    value_size: float = 78,
    unit_size: float = 26,
    label_size: float = 32,
    rule_width: float = 2,
    rule_opacity: float = 1.0,
) -> str:
    if cal["token_mode"]:
        third = (compact_tokens(cal["total_tokens"]), "Token", "全年 Token 消耗")
    else:
        ratio = round(cal["active_days"] * 100 / max(1, cal["total_days"]))
        third = (f"{ratio}%", "", "全年活跃占比")
    metrics = [
        (str(cal["active_days"]), "天", "有记录的日子"),
        (str(cal["longest_streak"]), "天", "最长连续活跃"),
        third,
    ]
    xs = (64, 396, 728)
    parts = [line(64, 404, 1016, 404, begin + 0.26, static, rule, rule_width, opacity=rule_opacity)]
    for index in (0, 1):
        x = xs[index] + 300
        parts.append(line(x, 430, x, 578, begin + 0.3 + index * 0.05, static, rule, 1.5, opacity=0.55 * rule_opacity))
    for index, (value, unit, label) in enumerate(metrics):
        x = xs[index]
        size = value_size if len(value) <= 3 else round(value_size * 0.72)
        if index == 0 and not static and value.isdigit() and int(value) > 0:
            parts.append(
                count_up_text(
                    value,
                    x,
                    522,
                    size,
                    ink,
                    begin + 0.42,
                    font=font,
                    spacing=-2 if size >= 60 else 0,
                )
            )
        else:
            parts.append(
                rise(
                    text(x, 522, value, size, ink, 700, "start", font, -2 if size >= 60 else 0),
                    begin + 0.42 + index * 0.07,
                    0.6,
                    static,
                    0,
                    26,
                )
            )
        if unit:
            unit_x = x + _estimated_text_width(value, size) + 10
            unit_x = min(unit_x, 1016 - _estimated_text_width(unit, unit_size))
            parts.append(fade(text(unit_x, 516, unit, unit_size, accent, 700, "start", MONO), begin + 0.5 + index * 0.07, 0.46, static))
        parts.append(fade(text(x, 572, label, label_size, ink2, 500), begin + 0.54 + index * 0.07, 0.5, static))
    return "".join(parts)


def activity_card(
    cal: dict,
    frame: str,
    *,
    empty: str,
    colors: list[str],
    label_color: str,
    ink: str,
    ink2: str,
    muted: str,
    accent: str,
    rule: str,
    static: bool,
    begin: float,
    font=SANS,
    radius: float = 2.6,
) -> str:
    parts = [
        frame,
        heat_calendar(cal, 142, 728, 982, empty=empty, colors=colors, static=static, begin=begin, label_color=label_color, radius=radius),
        line(104, 892, 976, 892, begin + 0.9, static, rule, 1.5, opacity=0.8),
        line(608, 922, 608, 1082, begin + 0.94, static, rule, 1.5, opacity=0.55),
        fade(text(104, 940, "HOW TO READ / 读图", 22, accent, 700, "start", font, 1.4), begin + 0.94, 0.46, static),
        fade(text(640, 940, "PEAK DAY / 最亮的一天", 22, accent, 700, "start", font, 1.4), begin + 0.98, 0.46, static),
    ]
    if cal["token_mode"]:
        line_one = "颜色越深，当天 Token 消耗越高。"
        line_two = "没有记录的日子，保持底色。"
    else:
        line_one = "有记录就点亮，没有就保持底色。"
        line_two = "未取得逐日 Token，只显示有无记录。"
    parts.append(fade(text(104, 986, line_one, 32, ink, 500, "start", font), begin + 1.0, 0.5, static))
    parts.append(fade(text(104, 1026, line_two, 32, ink2, 400, "start", font), begin + 1.05, 0.5, static))

    if cal["peak_day"]:
        peak_date = f"{cal['peak_day'].month} 月 {cal['peak_day'].day} 日"
        peak_detail = f"{cal['peak_sessions']} 次记录"
        if cal["token_mode"]:
            peak_detail += f" · {compact_tokens(cal['peak_tokens'] or 0)} tokens"
        parts.append(fade(text(640, 1002, peak_date, 40, ink, 700, "start", font, -1), begin + 1.02, 0.52, static))
        parts.append(fade(text(642, 1046, peak_detail, 32, muted, 500), begin + 1.08, 0.5, static))
    else:
        parts.append(fade(text(640, 1002, "暂无逐日记录", 32, ink2, 600, "start", font), begin + 1.02, 0.52, static))
        parts.append(fade(text(642, 1046, "在 snapshot.daily 中补充每日数据", 32, muted, 500), begin + 1.08, 0.5, static))

    parts.append(heat_legend(104, 1170, cal, colors=colors, empty=empty, ink=ink2, static=static, begin=begin, size=24))
    return "".join(parts)


def _draw_activity_page_legacy(theme: str, data: dict, static: bool) -> str:
    p = palette(theme, 7)
    base = 7 * SCREEN_SECONDS
    cal = activity_calendar(data)
    year = cal["year"]

    if theme == "xdr-noir":
        parts = [
            f'<rect width="1080" height="1920" fill="#000000"/>',
            fade(section_tab("DAILY TRACE / 逐日活跃", 64, 86, p["muted"], MONO, 20), base + 0.06, 0.5, static),
            fade(section_tab(str(year), 1016, 86, p["muted"], MONO, 20, "end"), base + 0.1, 0.5, static),
            fade(text(64, 158, "PRESENCE / 在场证明", 21, p["accent"], 700, "start", MONO, 1.4), base + 0.12, 0.5, static),
            rise(text(62, 288, "每一天，都有亮度。", 88, p["ink"], 700, "start", SANS, -4), base + 0.18, 0.78, static, 0, 38),
            fade(
                text(66, 346, f"把 {year} 年的 {cal['total_days']} 天铺开。亮起的格子，是留下记录的一天。", 27, p["muted"], 400),
                base + 0.36,
                0.52,
                static,
            ),
        ]
        parts.append(
            activity_stats(
                cal, static=static, begin=base + 0.3, ink=p["ink"], ink2=p["ink2"], accent=p["accent"], rule=p["line"], font=SANS
            )
        )
        frame = rise(
            f'<rect x="64" y="632" width="952" height="584" rx="42" fill="{p["panel"]}" stroke="{p["line"]}" stroke-width="2"/>',
            base + 0.62,
            0.78,
            static,
            0,
            36,
        )
        parts.append(
            activity_card(
                cal,
                frame,
                empty="#19191C",
                colors=["#0E3A5C", "#155A9E", "#1F7FD4", "#2997FF"],
                label_color=p["muted"],
                ink=p["ink"],
                ink2=p["ink2"],
                muted=p["muted"],
                accent=p["accent"],
                rule=p["line"],
                static=static,
                begin=base,
                font=SANS,
            )
        )
        parts.append(fade(text(540, 1322, "一年很长，但每一天都能被看见。", 30, p["ink2"], 500, "middle"), base + 1.12, 0.54, static))
        parts.append(cutout_image("cutouts/xdr-ribbon.png", 250, 1408, 580, 289, base + 1.2, static, motion="zoom", opacity=0.5))
        parts.append(cutout_image("cutouts/xdr-lens.png", 690, 1420, 108, 120, base + 1.28, static, motion="pop", opacity=0.9))
        parts.append(fade(text(540, 1804, "DAILY TRACE / ONE YEAR IN LIGHT", 18, p["muted"], 600, "middle", MONO, 1.3), base + 1.44, 0.5, static))
        return "".join(parts)

    if theme == "orvane-swiss":
        parts = [
            orvane_background(p, 7),
            orvane_heading(p, "08", "把一年，摊成日历。", "每一天都是一格；记录过，就留下印子。", base, static),
        ]
        parts.append(
            activity_stats(
                cal,
                static=static,
                begin=base + 0.3,
                ink=p["ink"],
                ink2=p["ink2"],
                accent=p["accent"],
                rule=p["ink"],
                font=SANS,
                rule_width=2,
            )
        )
        frame = rise(
            f'<rect x="64" y="632" width="952" height="584" fill="{p["panel2"]}" stroke="{p["ink"]}" stroke-width="2"/>',
            base + 0.62,
            0.78,
            static,
            0,
            36,
        )
        parts.append(
            activity_card(
                cal,
                frame,
                empty="#E0DACE",
                colors=["#F0C7BC", "#E3917B", "#DB4A32", "#8E2C1C"],
                label_color=p["ink2"],
                ink=p["ink"],
                ink2=p["ink2"],
                muted=p["muted"],
                accent=p["accent"],
                rule=p["line"],
                static=static,
                begin=base,
                font=SANS,
                radius=0,
            )
        )
        parts.append(fade(text(64, 1290, "PLATE 08 / DAILY IMPRESSION", 20, p["muted"], 700, "start", MONO, 1.3), base + 1.1, 0.48, static))
        parts.append(fade(text(64, 1352, "每一天都是一次印刷；有记录，就留下印子。", 31, p["ink2"], 600), base + 1.16, 0.52, static))
        parts.append(cutout_image("cutouts/orvane-ink-strip.png", 64, 1470, 520, 185, base + 1.24, static, rotate=-2, motion="zoom"))
        parts.append(cutout_image("cutouts/orvane-sage-disc.png", 884, 1490, 112, 116, base + 1.34, static, motion="pop"))
        parts.append(
            fade(
                text(64, 1802, f"FIG. 08 — {cal['total_days']} squares, one impression for every working day.", 20, p["muted"], 600, "start", MONO),
                base + 1.4,
                0.52,
                static,
            )
        )
        return "".join(parts)

    if theme == "quad-montage":
        cream, ink, sub, orange = p["panel2"], p["ink"], p["ink2"], p["accent"]
        stamp = quad_rotated(
            f'<rect x="812" y="170" width="190" height="58" fill="{orange}"/>'
            + text(907, 208, f"{cal['total_days']} DAYS", 24, ink, 700, "middle", MONO, 1.1),
            6,
            907,
            199,
        )
        parts = [
            f'<rect width="1080" height="1920" fill="{p["bg"]}"/>',
            halftone_dots(902, 96, 4, 7, 14, 2.0, orange, 0.24),
            fade(text(64, 152, "DAILY CUT / 逐日剪辑", 20, orange, 700, "start", MONO, 1.3), base + 0.08, 0.48, static),
            rise(text(56, 288, "把日子，排成格。", 94, ink, 700, "start", SANS, -5), base + 0.14, 0.78, static, 0, 38),
            fade(text(64, 348, "一年不是一条直线，是一整面被点亮的日历。", 27, sub, 500), base + 0.32, 0.52, static),
            rise(stamp, base + 0.3, 0.66, static, 0, 22),
        ]
        parts.append(
            activity_stats(
                cal,
                static=static,
                begin=base + 0.3,
                ink=ink,
                ink2=sub,
                accent=orange,
                rule=ink,
                font=SANS,
                rule_width=3,
                rule_opacity=0.9,
            )
        )
        frame = rise(
            f'<rect x="78" y="646" width="952" height="584" rx="24" fill="{orange}"/>',
            base + 0.56,
            0.74,
            static,
            0,
            34,
        ) + rise(
            f'<rect x="64" y="632" width="952" height="584" rx="24" fill="{cream}" stroke="{ink}" stroke-width="4"/>',
            base + 0.62,
            0.78,
            static,
            0,
            36,
        )
        parts.append(
            activity_card(
                cal,
                frame,
                empty="#E5D8C2",
                colors=["#F9C9A8", "#F59B62", "#F35A2B", "#A83212"],
                label_color=sub,
                ink=ink,
                ink2=sub,
                muted=p["muted"],
                accent=orange,
                rule=p["line"],
                static=static,
                begin=base,
                font=SANS,
                radius=0,
            )
        )
        parts.append(fade(text(64, 1322, "格子里是日子，格子外是作品。", 33, ink, 700), base + 1.12, 0.52, static))
        parts.append(fade(text(64, 1478, "未点亮的日子，", 30, sub, 600), base + 1.2, 0.52, static))
        parts.append(fade(text(64, 1524, "也属于这一年。", 30, sub, 600), base + 1.26, 0.52, static))
        parts.append(cutout_image("cutouts/quad-check.png", 838, 1390, 176, 193, base + 1.24, static, rotate=7, settle=True))
        parts.append(fade(text(1016, 1806, "CUT / DAY BY DAY", 17, sub, 700, "end", MONO, 1.2), base + 1.36, 0.46, static))
        return "".join(parts)

    if theme == "parasol-passing":
        parts = [
            parasol_background(p, 7, base, static),
            parasol_header(p, "逐日 / DAILY TRACE", "把街上的日子铺开，看看哪些天留下了脚印。", base, static),
            rise(f'<rect x="64" y="386" width="952" height="222" rx="18" fill="{p["panel2"]}" stroke="{p["line"]}" stroke-width="2"/>', base + 0.24, 0.7, static, 0, 28),
        ]
        if cal["token_mode"]:
            third_val, third_unit, third_label = compact_tokens(cal["total_tokens"]), "", "全年 Token 消耗"
        else:
            ratio = round(cal["active_days"] * 100 / max(1, cal["total_days"]))
            third_val, third_unit, third_label = f"{ratio}%", "", "全年活跃占比"
        metrics = [
            (str(cal["active_days"]), "天", "有记录的日子"),
            (str(cal["longest_streak"]), "天", "最长连续活跃"),
            (third_val, third_unit, third_label),
        ]
        for index, (value, unit, label) in enumerate(metrics):
            x = 94 + index * 306
            parts.append(fade(f'<rect x="{x}" y="410" width="290" height="174" rx="14" fill="{p["panel"]}" stroke="{p["line"]}" stroke-width="1.5"/>', base + 0.3 + index * 0.06, 0.46, static))
            size = 74 if len(value) <= 3 else 56
            parts.append(rise(text(x + 26, 502, value, size, p["ink"], 700, "start", SERIF, -2), base + 0.4 + index * 0.07, 0.56, static, 0, 22))
            if unit:
                unit_x = x + 30 + _estimated_text_width(value, size)
                parts.append(fade(text(unit_x, 496, unit, 20, p["accent"], 700, "start", MONO), base + 0.48 + index * 0.07, 0.46, static))
            parts.append(fade(text(x + 26, 556, label, 21, p["ink2"], 500), base + 0.5 + index * 0.07, 0.5, static))
        parts.append(rise(f'<rect x="64" y="636" width="952" height="900" rx="20" fill="{p["panel2"]}" stroke="{p["line"]}" stroke-width="2"/>', base + 0.62, 0.78, static, 0, 36))
        weeks = cal["weeks"]
        split = (len(weeks) + 1) // 2
        cell, pitch, grid_left = 26, 30, 136
        for band_index, (start, end, top) in enumerate(((0, split, 790), (split, len(weeks), 1118))):
            parts.append(fade(text(100, top - 56, "01—06 月" if band_index == 0 else "07—12 月", 17, p["accent"], 700, "start", MONO, 1.2), base + 0.78 + band_index * 0.08, 0.44, static))
            for week_index, month in cal["month_marks"]:
                if start <= week_index < end:
                    x = grid_left + (week_index - start) * pitch
                    parts.append(fade(text(x, top - 18, MONTH_ABBR[month - 1], 17, p["ink2"], 700, "start", MONO, 1.0), base + 0.8 + band_index * 0.08, 0.44, static))
            for row, label in ((1, "MON"), (3, "WED"), (5, "FRI")):
                parts.append(fade(text(grid_left - 18, top + row * pitch + 19, label, 14, p["ink2"], 600, "end", MONO, 0.5), base + 0.82, 0.44, static))
            for wi in range(start, end):
                rects = []
                for row, level in weeks[wi]:
                    fill = ["#EADCC2", "#F7D2B0", "#F0AC7B", "#D36D43", "#8F4A33"][level] if level else "#EADCC2"
                    rects.append(f'<rect x="{fmt(grid_left + (wi - start) * pitch)}" y="{fmt(top + row * pitch)}" width="{cell}" height="{cell}" rx="6" fill="{fill}"/>')
                body = "".join(rects)
                if body and not static:
                    body = fade(body, base + 0.72 + (wi - start) * 0.014, 0.42, static)
                parts.append(body)
        parts.append(fade(f'<rect x="104" y="1356" width="20" height="20" rx="5" fill="#EADCC2"/>', base + 0.9, 0.44, static))
        if cal["token_mode"]:
            parts.append(fade(text(132, 1374, "无记录", 18, p["ink2"], 500, "start", SERIF), base + 0.9, 0.44, static))
            parts.append(fade(text(836, 1374, "少", 18, p["ink2"], 500, "start", SERIF), base + 0.92, 0.44, static))
            for ci, color in enumerate(["#F7D2B0", "#F0AC7B", "#D36D43", "#8F4A33"]):
                parts.append(fade(f'<rect x="{870 + ci * 24}" y="1354" width="18" height="18" rx="4" fill="{color}"/>', base + 0.92, 0.44, static))
            parts.append(fade(text(972, 1374, "多", 18, p["ink2"], 500, "start", SERIF), base + 0.92, 0.44, static))
        else:
            parts.append(fade(text(132, 1374, "有记录就点亮，没有就保持底色。", 18, p["ink2"], 500, "start", SERIF), base + 0.9, 0.44, static))
        parts.append(line(104, 1398, 976, 1398, base + 0.94, static, p["line"], 1.5, opacity=0.8))
        parts.append(line(560, 1424, 560, 1512, base + 0.98, static, p["line"], 1.5, opacity=0.55))
        parts.append(fade(text(104, 1434, "HOW TO READ / 读图", 15, p["accent"], 700, "start", MONO, 1.4), base + 0.98, 0.46, static))
        line_one = "颜色越深，当天 Token 消耗越高。" if cal["token_mode"] else "有记录就点亮，没有就保持底色。"
        line_two = "没有记录的日子，保持底色。" if cal["token_mode"] else "未取得逐日 Token，只显示有无记录。"
        parts.append(fade(text(104, 1468, line_one, 21, p["ink"], 500, "start", SERIF), base + 1.02, 0.5, static))
        parts.append(fade(text(104, 1500, line_two, 21, p["ink2"], 400, "start", SERIF), base + 1.06, 0.5, static))
        parts.append(fade(text(592, 1434, "PEAK DAY / 最亮的一天", 15, p["accent"], 700, "start", MONO, 1.4), base + 1.0, 0.46, static))
        if cal["peak_day"]:
            peak_date = f"{cal['peak_day'].month} 月 {cal['peak_day'].day} 日"
            peak_detail = f"{cal['peak_sessions']} 次记录"
            if cal["token_mode"]:
                peak_detail += f" · {compact_tokens(cal['peak_tokens'] or 0)} tokens"
            parts.append(fade(text(592, 1478, peak_date, 38, p["ink"], 700, "start", SERIF, -1), base + 1.04, 0.52, static))
            parts.append(fade(text(592, 1514, peak_detail, 18, p["muted"], 500), base + 1.08, 0.52, static))
        else:
            parts.append(fade(text(592, 1478, "暂无逐日记录", 32, p["ink2"], 600, "start", SERIF), base + 1.04, 0.52, static))
        parts.append(cutout_image("cutouts/parasol-stamp.png", 858, 1630, 160, 158, base + 1.1, static, rotate=6, settle=True))
        parts.append(fade(text(540, 1600, "日子一格一格走过，作品一点一点长出来。", 31, p["ink"], 500, "middle", SERIF), base + 1.12, 0.54, static))
        parts.append(fade(text(540, 1810, "2026  →  2027  /  KEEP WALKING", 25, p["ink"], 700, "middle", MONO, 1.2), base + 1.4, 0.5, static))
        return "".join(parts)

    if theme == "kern-type":
        parts = [
            kern_background(p, 7, base, static),
            fade(text(72, 132, "DAILY TRACE / 逐日活跃", 22, p["accent2"], 700, "start", MONO, 1.4), base + 0.08, 0.48, static),
            rise(kern_text(50, 300, "EVERY DAY.", 146, p["ink"], 800, 0.72, "start", -6), base + 0.14, 0.76, static, 0, 36),
            fade(text(58, 356, f"记录过的每一天，都亮一次。{year} / {cal['total_days']} DAYS", 26, p["ink2"], 500), base + 0.34, 0.52, static),
        ]
        parts.append(
            activity_stats(
                cal,
                static=static,
                begin=base + 0.3,
                ink=p["ink"],
                ink2=p["ink2"],
                accent=p["accent2"],
                rule=p["line"],
                font=SANS,
                value_size=78,
            )
        )
        frame = rise(
            f'<rect x="64" y="632" width="952" height="584" fill="{p["panel"]}"/>'
            f'<rect x="64" y="632" width="952" height="12" fill="{p["accent2"]}"/>'
            f'<rect x="1004" y="644" width="12" height="572" fill="{p["accent"]}"/>',
            base + 0.62,
            0.78,
            static,
            0,
            36,
        )
        parts.append(
            activity_card(
                cal,
                frame,
                empty="#202024",
                colors=["#3C4A00", "#6C8500", "#A8C800", "#D8FF00"],
                label_color=p["muted"],
                ink=p["ink"],
                ink2=p["ink2"],
                muted=p["muted"],
                accent=p["accent2"],
                rule=p["line"],
                static=static,
                begin=base,
                font=SANS,
                radius=0,
            )
        )
        parts.append(fade(text(64, 1378, "每一天，都是排版里的一格。", 38, "#F7F7EF", 700), base + 1.1, 0.52, static))
        parts.append(cutout_image("cutouts/kern-ribbon.png", 656, 1346, 344, 176, base + 1.26, static, rotate=4, settle=True))
        parts.append(fade(kern_text(56, 1712, "DAY BY DAY.", 112, p["accent2"], 800, 0.72), base + 1.2, 0.56, static))
        parts.append(fade(text(64, 1800, f"{cal['total_days']} SQUARES / ONE YEAR / PL. 08", 20, "#F7F7EF", 700, "start", MONO, 1.2), base + 1.36, 0.48, static))
        return "".join(parts)

    if theme == "shutter-spread":
        cream = p["on_accent"]
        parts = [
            shutter_background(p, 7, base, static),
            fade(text(64, 146, "CHAPTER 08 / 09", 20, cream, 700, "start", MONO, 1.4), base + 0.14, 0.48, static),
            fade(text(66, 198, "每一天，都有页码。", 27, "#FFE0D6", 500), base + 0.3, 0.5, static),
            rise(text(62, 294, "一年，摊开成格。", 86, cream, 700, "start", SANS, -4), base + 0.2, 0.78, static, 0, 38),
            fade(text(64, 350, "每一格是一天；翻过、写过，就留下颜色。", 26, "#FFE0D6", 500), base + 0.38, 0.52, static),
        ]
        parts.append(
            activity_stats(
                cal,
                static=static,
                begin=base + 0.3,
                ink=cream,
                ink2="#FFE0D6",
                accent=cream,
                rule="#F7B9A8",
                font=SANS,
            )
        )
        frame = rise(
            f'<rect x="76" y="646" width="952" height="584" fill="{p["ink"]}" opacity="0.55"/>',
            base + 0.56,
            0.74,
            static,
            0,
            34,
        ) + rise(
            f'<rect x="64" y="632" width="952" height="584" fill="{p["panel2"]}" stroke="{p["ink"]}" stroke-width="3"/>',
            base + 0.62,
            0.78,
            static,
            0,
            36,
        )
        parts.append(
            activity_card(
                cal,
                frame,
                empty="#E8E1D5",
                colors=["#F6CEC1", "#F19983", "#F04D36", "#8D2012"],
                label_color=p["ink2"],
                ink=p["ink"],
                ink2=p["ink2"],
                muted=p["muted"],
                accent=p["accent"],
                rule=p["line"],
                static=static,
                begin=base,
                font=SANS,
                radius=0,
            )
        )
        parts.append(fade(text(64, 1322, "日子被一页页翻过，也在格子里留下刻度。", 32, cream, 700), base + 1.12, 0.52, static))
        parts.append(cutout_image("cutouts/shutter-strip.png", 64, 1430, 448, 175, base + 1.2, static, rotate=-3, settle=True))
        parts.append(cutout_image("cutouts/shutter-curl.png", 856, 1404, 152, 176, base + 1.26, static, rotate=10, settle=True))
        parts.append(fade(text(64, 1806, "DAILY SPREAD / EVERY DAY HAS A PAGE", 18, "#FFE0D6", 700, "start", MONO, 1.2), base + 1.36, 0.46, static))
        return "".join(parts)

    if theme == "riso-print":
        parts = [
            f'<rect width="1080" height="1920" fill="{p["bg"]}"/>',
            halftone_dots(760, 70, 4, 12, 14, 2.0, p["accent"], 0.18),
            combined_lines([(64, 122, 1016, 122), (64, 1794, 1016, 1794)], p["line"], 2, 0.86),
            fade(text(64, 84, "TWO-COLOUR PRESS / CODEX 2026", 19, p["ink"], 700, "start", MONO, 1.2), base + 0.04, 0.42, static),
            fade(text(1016, 84, "EDITION 08/09", 19, p["muted"], 700, "end", MONO, 1.2), base + 0.04, 0.42, static),
            fade(text(64, 156, "DAILY PRESS / 逐日印张", 20, p["accent2"], 800, "start", MONO, 1.3), base + 0.08, 0.48, static),
            rise(riso_text(54, 300, "DAY BY DAY.", 116, p["ink"], p["accent"], p["accent2"], 800, "start", -5, 0.8), base + 0.14, 0.74, static, 0, 36),
            fade(text(64, 356, "把整年摊平，看记录落在哪些格子里。", 27, p["ink2"], 500), base + 0.34, 0.52, static),
        ]
        parts.append(
            activity_stats(
                cal,
                static=static,
                begin=base + 0.3,
                ink=p["ink"],
                ink2=p["ink2"],
                accent=p["accent"],
                rule=p["ink"],
                font=SANS,
                rule_width=3,
            )
        )
        frame = rise(
            f'<rect x="50" y="644" width="952" height="584" fill="{p["accent2"]}" opacity="0.92"/>',
            base + 0.56,
            0.74,
            static,
            0,
            34,
        ) + rise(
            f'<rect x="78" y="620" width="952" height="584" fill="{p["accent"]}" opacity="0.8"/>',
            base + 0.58,
            0.74,
            static,
            0,
            34,
        ) + rise(
            f'<rect x="64" y="632" width="952" height="584" fill="{p["panel2"]}" stroke="{p["ink"]}" stroke-width="3"/>',
            base + 0.62,
            0.78,
            static,
            0,
            36,
        )
        parts.append(
            activity_card(
                cal,
                frame,
                empty="#E7DDCB",
                colors=["#F9CFE3", "#F58FC1", "#FF3FA4", "#B31667"],
                label_color=p["ink2"],
                ink=p["ink"],
                ink2=p["ink2"],
                muted=p["muted"],
                accent=p["accent"],
                rule=p["line"],
                static=static,
                begin=base,
                font=SANS,
                radius=0,
            )
        )
        parts.append(fade(text(64, 1318, "每一天，都是一次套印。", 36, p["ink"], 800), base + 1.12, 0.52, static))
        parts.append(fade(text(64, 1496, "TWO INKS / ONE YEAR", 22, p["accent2"], 800, "start", MONO, 1.2), base + 1.2, 0.48, static))
        parts.append(fade(text(64, 1548, "记录叠在纸上，像两种油墨叠印。", 28, p["ink2"], 500), base + 1.26, 0.5, static))
        parts.append(fade(text(64, 1838, f"ONE YEAR / {cal['total_days']} IMPRESSIONS / ONE PRINT RUN", 19, p["muted"], 700, "start", MONO, 1.1), base + 1.36, 0.46, static))
        return "".join(parts)

    if theme == "dial-index":
        parts = [
            f'<rect width="1080" height="1920" fill="{p["bg"]}"/>',
            dial_header(p, 7, "日子，也有刻度。", "把一年的每一天排上表盘，亮起的是在场证明。", base, static),
            cutout_image("cutouts/dial-index.png", 64, 130, 110, 31, base + 0.12, static, motion="fade", opacity=0.9),
        ]
        parts.append(
            activity_stats(
                cal, static=static, begin=base + 0.3, ink=p["ink"], ink2=p["ink2"], accent=p["accent"], rule=p["line"], font=SANS
            )
        )
        frame = rise(
            f'<rect x="64" y="632" width="952" height="584" rx="28" fill="{p["panel2"]}" stroke="{p["line"]}" stroke-width="2"/>',
            base + 0.62,
            0.78,
            static,
            0,
            36,
        )
        parts.append(
            activity_card(
                cal,
                frame,
                empty="#E7E1D7",
                colors=["#F4C9C1", "#EC9787", "#E34732", "#8E2517"],
                label_color=p["muted"],
                ink=p["ink"],
                ink2=p["ink2"],
                muted=p["muted"],
                accent=p["accent"],
                rule=p["line"],
                static=static,
                begin=base,
                font=SANS,
                radius=0,
            )
        )
        parts.append(fade(text(540, 1316, "日子一格一格落下，像指针走过表盘。", 31, p["ink2"], 500, "middle"), base + 1.12, 0.54, static))
        parts.append(fade(text(540, 1800, f"{cal['total_days']} DAYS / ONE CONTINUING INDEX", 19, p["muted"], 700, "middle", MONO, 1.2), base + 1.36, 0.46, static))
        return "".join(parts)

    raise ValueError(f"Unknown theme for activity page: {theme}")


def shared_page_copy(page: str, theme: str, data: dict) -> dict:
    months = data["monthly"]
    facts = year_facts(data)
    cal = activity_calendar(data) if page == "activity" else None
    if page == "rhythm":
        copy = {
            "xdr-noir": ("CHRONOLOGY / 月度节奏", "一年，按月份排开。", "每个月一条，按真实会话量排出长度。"),
            "orvane-swiss": ("", "月份，按序归档。", "每个月一条，标出会话量与活跃日。"),
            "quad-montage": ("RHYTHM / 月度节奏", "逐月，逐条放映。", month_note(data)),
            "parasol-passing": ("节奏 / RHYTHM", "", month_note(data)),
            "kern-type": ("CHRONOLOGY / 月度节奏", "RHYTHM.", f"{month_range_label(data)} / {len(months)} MONTHS"),
            "shutter-spread": ("CHAPTER 03 / RHYTHM", "Rhythm.", "每个月，都是同一本年刊里的下一页。"),
            "riso-print": ("MONTHLY INDEX / 月度节奏", "BY MONTH.", "每个月只印一次；长短来自真实会话数。"),
            "dial-index": ("", "月份，是刻度。", f"{len(months)} 个月的记录，按月落在同一把尺上。"),
        }[theme]
        return {"eyebrow": copy[0], "title": copy[1], "subtitle": copy[2], "meta": f"{len(months)} MONTHS"}
    if page == "projects":
        copy = {
            "xdr-noir": ("CORE PROJECTS / 核心项目", "长期回来的项目。", "四个核心项目，按持续投入的会话量排列。"),
            "orvane-swiss": ("", "主线，持续回来。", "四个项目，按年度记录落成四张错位图版。"),
            "quad-montage": ("CORE PROJECTS / 核心项目", "四条主线，错拍入场。", "四段持续回来的项目，贴进同一本年度短片。"),
            "parasol-passing": ("项目 / PROJECTS", "", "四个持续回来的人与事，构成一年的主要路线。"),
            "kern-type": ("CORE PROJECTS / 核心项目", "PROJECTS.", "FOUR PROJECTS / ONE CONTINUOUS YEAR"),
            "shutter-spread": ("CHAPTER 05 / PROJECTS", "Projects.", "四个核心项目，错开贴在两张跨页上。"),
            "riso-print": ("CORE PROJECTS / 核心项目", "ON PRESS.", "四个核心项目，压进同一版纸。"),
            "dial-index": ("", "继续回来的项目。", "长期回到同一个现场，才形成真正主线。"),
        }[theme]
        return {"eyebrow": copy[0], "title": copy[1], "subtitle": copy[2], "meta": "FOUR CUTS"}
    if page == "tools":
        copy = {
            "xdr-noir": ("WORKFLOW / 工具与方法", "方法，分成三步。", "工具、内容与实验，排成一条可复用的工作流。"),
            "orvane-swiss": ("", "方法，分成三步。", "工具、内容与实验，按类别归档为三组。"),
            "quad-montage": ("SYSTEM / 工作流", "工作流，分三步。", "三类工具与方法，依次进入下一年的生产线。"),
            "parasol-passing": ("方法 / METHOD", "", "工具、内容与实验，让系统保持可玩。"),
            "kern-type": ("WORKFLOW / 工具与方法", "SYSTEM.", "THREE GROUPS / ONE WORKFLOW"),
            "shutter-spread": ("CHAPTER 07 / METHOD", "Method.", "工具、内容与实验，是年刊背后的工作台。"),
            "riso-print": ("WORKFLOW / 工具与方法", "THE SYSTEM.", "工具、内容与实验，分三版叠印成一套方法。"),
            "dial-index": ("", "工具与实验。", "三类工具与方法，排成三步。"),
        }[theme]
        return {"eyebrow": copy[0], "title": copy[1], "subtitle": copy[2], "meta": "THREE STEPS"}
    year = data.get("year") or (data.get("range") or {}).get("year") or ""
    total_days = cal["total_days"]
    copy = {
        "xdr-noir": ("DAILY TRACE / 逐日活跃", "每一天，都有亮度。", f"把 {year} 年的 {total_days} 天铺开。亮起的格子，是留下记录的一天。"),
        "orvane-swiss": ("", "把一年，摊成日历。", "每一天都是一格；记录过，就留下印子。"),
        "quad-montage": ("DAILY CUT / 逐日剪辑", "把日子，排成格。", "一年不是一条直线，是一整面被点亮的日历。"),
        "parasol-passing": ("逐日 / DAILY TRACE", "", "把街上的日子铺开，看看哪些天留下了脚印。"),
        "kern-type": ("DAILY TRACE / 逐日活跃", "EVERY DAY.", f"记录过的每一天，都亮一次。{year} / {total_days} DAYS"),
        "shutter-spread": ("CHAPTER 08 / DAILY SPREAD", "一年，摊开成格。", "每一格是一天；翻过、写过，就留下颜色。"),
        "riso-print": ("DAILY PRESS / 逐日印张", "DAY BY DAY.", "把整年摊平，看记录落在哪些格子里。"),
        "dial-index": ("", "日子，也有刻度。", "把一年的每一天排上表盘，亮起的是在场证明。"),
    }[theme]
    return {"eyebrow": copy[0], "title": copy[1], "subtitle": copy[2], "meta": f"{total_days} DAYS"}


def theme_page_shell(theme: str, screen: int, copy: dict, base: float, static: bool) -> tuple[dict, str]:
    p = palette(theme, screen)
    parts: list[str] = []
    if theme == "xdr-noir":
        parts.append('<rect width="1080" height="1920" fill="#000000"/>')
        parts.append(xdr_heading(p, copy["eyebrow"], copy["title"], copy["subtitle"], base, static))
    elif theme == "orvane-swiss":
        parts.append(orvane_background(p, screen))
        parts.append(orvane_heading(p, f"{screen + 1:02d}", copy["title"], copy["subtitle"], base, static))
    elif theme == "quad-montage":
        ink, sub, orange = p["ink"], p["ink2"], p["accent"]
        parts.append(f'<rect width="1080" height="1920" fill="{p["bg"]}"/>')
        parts.append(halftone_dots(902, 96, 4, 7, 14, 2.0, orange, 0.24))
        parts.append(fade(text(64, 92, copy["eyebrow"], 20, orange, 700, "start", MONO, 1.3), base + 0.08, 0.46, static))
        parts.append(fade(text(1016, 96, copy["meta"], 18, ink, 700, "end", MONO, 1.2), base + 0.12, 0.46, static))
        title_text, title_size = fit_text(copy["title"], 108, 948, 66)
        parts.append(rise(text(50, 264, title_text, title_size, ink, 700, "start", SANS, -5), base + 0.16, 0.78, static, 0, 38))
        parts.append(fade(text(64, 332, copy["subtitle"], fit_size(copy["subtitle"], 32, 952, 28), sub, 500), base + 0.36, 0.52, static))
        if screen == 2:
            parts.append(rise(f'<rect x="0" y="378" width="1080" height="1252" fill="{orange}"/>', base + 0.42, 0.74, static, 0, 28))
    elif theme == "parasol-passing":
        parts.append(parasol_background(p, screen, base, static))
        parts.append(parasol_header(p, copy["eyebrow"], copy["subtitle"], base, static))
    elif theme == "kern-type":
        parts.append(kern_background(p, screen, base, static))
        parts.append(fade(text(72, 132, copy["eyebrow"], 22, p["accent2"], 700, "start", MONO, 1.4), base + 0.08, 0.46, static))
        title_text, title_size = fit_text(copy["title"], 132, 1120, 76)
        parts.append(rise(kern_text(64, 302, title_text, title_size, p["ink"], 800, 0.74, "start", -5), base + 0.16, 0.74, static, 0, 34))
        parts.append(fade(text(66, 372, copy["subtitle"], fit_size(copy["subtitle"], 32, 720, 28), p["ink2"], 500), base + 0.38, 0.52, static))
    elif theme == "shutter-spread":
        parts.append(shutter_background(p, screen, base, static))
        on_red = screen in (1, 3, 5, 7, 8)
        fg = p["on_accent"] if on_red else p["ink"]
        sub = "#FFE0D6" if on_red else p["muted"]
        title_text, title_size = fit_text(copy["title"], 108, 952, 62)
        parts.append(fade(text(64, 146, copy["eyebrow"], 20, fg, 700, "start", MONO, 1.4), base + 0.12, 0.46, static))
        parts.append(rise(text(58, 286, title_text, title_size, fg, 700, "start", SANS, -4), base + 0.18, 0.78, static, 0, 38))
        parts.append(fade(text(66, 346, copy["subtitle"], fit_size(copy["subtitle"], 32, 952, 28), sub, 500), base + 0.38, 0.52, static))
        if screen == 2:
            parts.append(rise(f'<rect x="0" y="378" width="1080" height="1252" fill="{p["accent"]}"/>', base + 0.44, 0.74, static, 0, 28))
    elif theme == "riso-print":
        parts.extend(
            [
                f'<rect width="1080" height="1920" fill="{p["bg"]}"/>',
                halftone_dots(760, 70, 4, 12, 14, 2.0, p["accent"], 0.18),
                combined_lines([(64, 122, 1016, 122), (64, 1794, 1016, 1794)], p["line"], 2, 0.86),
                fade(text(64, 84, "TWO-COLOUR PRESS / ANNUAL", 19, p["ink"], 700, "start", MONO, 1.2), base + 0.04, 0.42, static),
                fade(text(1016, 84, f"EDITION {screen + 1:02d}/09", 19, p["muted"], 700, "end", MONO, 1.2), base + 0.04, 0.42, static),
                fade(text(64, 156, copy["eyebrow"], 20, p["accent2"], 800, "start", MONO, 1.3), base + 0.08, 0.48, static),
            ]
        )
        title_text, title_size = fit_text(copy["title"], 112, 936, 66)
        parts.append(rise(riso_text(54, 292, title_text, title_size, p["ink"], p["accent"], p["accent2"], 800, "start", -5, 0.86), base + 0.14, 0.74, static, 0, 36))
        parts.append(fade(text(64, 356, copy["subtitle"], fit_size(copy["subtitle"], 32, 952, 28), p["ink2"], 500), base + 0.4, 0.52, static))
    elif theme == "dial-index":
        parts.append(f'<rect width="1080" height="1920" fill="{p["bg"]}"/>')
        parts.append(dial_header(p, screen, copy["title"], copy["subtitle"], base, static))
        parts.append(cutout_image("cutouts/dial-index.png", 64, 130, 110, 31, base + 0.12, static, motion="fade", opacity=0.9))
    return p, "".join(parts)


def page_footer(theme: str, screen: int, p: dict, left: str, right: str, base: float, static: bool) -> str:
    color = p["muted"]
    foot_size = 24
    if theme == "kern-type" and screen in (2, 4, 6, 7):
        color = p["ink2"]
    elif theme == "shutter-spread" and screen in (1, 3, 5, 7, 8):
        color = "#FFE0D6"
    elif theme == "parasol-passing":
        color = p["ink"]
        foot_size = 32
        left = {4: "核心项目 / 四条主线", 6: "方法 / 三组工作流", 7: "逐日 / 365 天"}.get(screen, left)
        right = {
            4: "持续回来，才会留下主线。",
            6: "工具、内容与实验",
            7: "有记录，就有刻度。",
        }.get(screen, right)
    y = 1800 if theme == "orvane-swiss" else (1844 if theme == "parasol-passing" else 1834)
    if theme == "parasol-passing":
        left_size = fit_size(left, foot_size, 450, 32)
        right_size = fit_size(right, foot_size, 450, 32)
    else:
        left_size = fit_size(left, 32, 500, 32) if re.search(r"[\u4e00-\u9fff]", left) else foot_size
        right_size = fit_size(right, 32, 540, 28) if re.search(r"[\u4e00-\u9fff]", right) else foot_size
    return (
        fade(text(64, y, left, left_size, color, 700, "start", MONO, 1.1), base + 1.36, 0.46, static)
        + fade(text(1016, y, right, right_size, color, 700, "end", MONO, 1.1), base + 1.4, 0.46, static)
    )


SPOTLIGHTS = {
    "rhythm": {
        "xdr-noir": ("xdr-lens.png", 912, 1680, 96, 104, 0),
        "orvane-swiss": ("orvane-ink-strip.png", 64, 1656, 300, 100, -2),
        "quad-montage": ("quad-check.png", 896, 1650, 128, 142, 6),
        "parasol-passing": None,
        "kern-type": ("kern-ribbon.png", 742, 1632, 280, 144, 4),
        "shutter-spread": ("shutter-strip.png", 64, 1654, 360, 141, -3),
        "riso-print": ("riso-arrow.png", 828, 1650, 176, 94, 4),
        "dial-index": ("dial-face.png", 900, 1648, 130, 132, -3),
    },
    "projects": {
        "xdr-noir": ("xdr-ribbon.png", 330, 1590, 420, 209, 0),
        "orvane-swiss": ("orvane-ink-strip.png", 64, 1620, 420, 149, -2),
        "quad-montage": ("quad-scissors.png", 866, 1560, 170, 100, -7),
        "parasol-passing": None,
        "kern-type": ("kern-ribbon.png", 742, 1590, 280, 144, 4),
        "shutter-spread": ("shutter-strip.png", 64, 1580, 420, 164, -3),
        "riso-print": ("riso-checker.png", 64, 1620, 360, 131, -3),
        "dial-index": ("dial-face.png", 880, 1560, 150, 152, 4),
    },
    "tools": {
        "xdr-noir": ("xdr-lens.png", 900, 1660, 100, 108, 0),
        "orvane-swiss": ("orvane-ink-strip.png", 64, 1630, 380, 135, -2),
        "quad-montage": ("quad-check.png", 890, 1630, 136, 150, 6),
        "parasol-passing": ("parasol-cat.png", 860, 1600, 160, 160, -4),
        "kern-type": ("kern-strip.png", 760, 1640, 240, 88, -3),
        "shutter-spread": ("shutter-curl.png", 866, 1600, 136, 156, 10),
        "riso-print": ("riso-flower.png", 858, 1600, 150, 132, 7),
        "dial-index": ("dial-gear.png", 864, 1610, 150, 150, -8),
    },
    "activity": {
        "xdr-noir": ("xdr-ribbon.png", 250, 1500, 580, 289, 0),
        "orvane-swiss": ("orvane-ink-strip.png", 64, 1510, 420, 149, -2),
        "quad-montage": ("quad-browser.png", 760, 1470, 236, 179, -4),
        "parasol-passing": None,
        "kern-type": ("kern-coil.png", 64, 1540, 150, 164, 5),
        "shutter-spread": ("shutter-strip.png", 64, 1510, 400, 156, -3),
        "riso-print": None,
        "dial-index": ("dial-face.png", 866, 1480, 150, 152, 4),
    },
}


def page_spotlight(theme: str, page: str, base: float, static: bool) -> str:
    entry = SPOTLIGHTS[page][theme]
    if entry is None:
        return ""
    asset, x, y, w, h, rotate = entry
    return cutout_image(f"cutouts/{asset}", x, y, w, h, base + 1.32, static, rotate=rotate, settle=True, opacity=0.94)


def flowing_rule(data: str, color: str, width: float, begin: float, static: bool, *, dash: str = "5 13", opacity: float = 0.8, duration: float = 1.6) -> str:
    if static:
        return (
            f'<path d="{data}" fill="none" stroke="{color}" stroke-width="{fmt(width)}" '
            f'stroke-dasharray="{dash}" stroke-linecap="round" opacity="{fmt(opacity)}"/>'
        )
    period = sum(float(part) for part in dash.split())
    return (
        f'<g opacity="0"><animate attributeName="opacity" values="0;{fmt(opacity)}" begin="{fmt(begin)}s" dur="0.5s" fill="freeze" {EASE}/>'
        f'<path d="{data}" fill="none" stroke="{color}" stroke-width="{fmt(width)}" stroke-dasharray="{dash}" stroke-linecap="round">'
        f'<animate attributeName="stroke-dashoffset" values="0;-{fmt(period)}" begin="{fmt(begin)}s" dur="{fmt(duration)}s" repeatCount="indefinite"/></path></g>'
    )


def draw_rhythm_page(theme: str, data: dict, static: bool) -> str:
    base = 2 * SCREEN_SECONDS
    months = data["monthly"]
    copy = shared_page_copy("rhythm", theme, data)
    p, frame = theme_page_shell(theme, 2, copy, base, static)
    parts = [frame]

    full_months = [item for index, item in enumerate(months) if not month_is_incomplete(months, index)] or months
    peak = max(full_months, key=lambda item: item["sessions"])
    peak_index = next((index for index, item in enumerate(months) if item["month"] == peak["month"]), 0)
    max_sessions = max(1, max(item["sessions"] for item in months))

    if theme == "xdr-noir":
        rule, rule_w, rule_op = p["line"], 1.2, 0.9
        track, track_h, bar_radius = "#161619", 14, 7
        bar, peak_bar, incomplete_bar = p["accent"], p["accent3"], "#3A3A40"
        ink, sub, peak_color = p["ink"], p["muted"], p["accent3"]
        num_font, val_font, num_size, val_size = SANS, SANS, 40, 42
    elif theme == "orvane-swiss":
        rule, rule_w, rule_op = p["line"], 1.5, 1
        track, track_h, bar_radius = p["panel"], 10, 0
        bar, peak_bar, incomplete_bar = p["ink"], p["accent"], p["line"]
        ink, sub, peak_color = p["ink"], p["muted"], p["accent"]
        num_font, val_font, num_size, val_size = SANS, SANS, 42, 42
    elif theme == "quad-montage":
        rule, rule_w, rule_op = "#B8401E", 1.5, 1
        track, track_h, bar_radius = "#D6491F", 16, 4
        bar, peak_bar, incomplete_bar = p["ink"], p["panel2"], "#B8401E"
        ink, sub, peak_color = p["ink"], p["ink2"], p["ink2"]
        num_font, val_font, num_size, val_size = SANS, SANS, 42, 42
    elif theme == "parasol-passing":
        rule, rule_w, rule_op = p["line"], 1.5, 1
        track, track_h, bar_radius = p["panel"], 12, 6
        bar, peak_bar, incomplete_bar = p["accent2"], p["accent"], p["line"]
        ink, sub, peak_color = p["ink"], p["muted"], p["accent"]
        num_font, val_font, num_size, val_size = SERIF, SERIF, 48, 44
    elif theme == "kern-type":
        rule, rule_w, rule_op = p["line"], 2, 0.9
        track, track_h, bar_radius = "#1B1B1E", 18, 0
        bar, peak_bar, incomplete_bar = p["ink"], p["accent2"], "#4A4A46"
        ink, sub, peak_color = p["ink"], p["muted"], p["accent2"]
        num_font, val_font, num_size, val_size = SANS, SANS, 40, 42
    elif theme == "shutter-spread":
        rule, rule_w, rule_op = "#F7B9A8", 1.5, 0.5
        track, track_h, bar_radius = "#C63A26", 18, 0
        bar, peak_bar, incomplete_bar = "#FFC5B8", p["panel2"], "#D8523C"
        ink, sub, peak_color = p["on_accent"], "#FFE0D6", p["panel2"]
        num_font, val_font, num_size, val_size = SANS, SANS, 42, 42
    elif theme == "riso-print":
        rule, rule_w, rule_op = p["line"], 2, 1
        track, track_h, bar_radius = p["panel"], 12, 0
        bar, peak_bar, incomplete_bar = p["accent"], p["ink"], p["line"]
        ink, sub, peak_color = p["ink"], p["muted"], p["accent2"]
        num_font, val_font, num_size, val_size = SANS, SANS, 42, 42
    else:
        rule, rule_w, rule_op = p["line"], 1.5, 1
        track, track_h, bar_radius = p["panel"], 10, 5
        bar, peak_bar, incomplete_bar = p["ink"], p["accent"], p["line"]
        ink, sub, peak_color = p["ink"], p["muted"], p["accent"]
        num_font, val_font, num_size, val_size = SANS, SANS, 42, 42

    area_top, area_bottom = (424, 1540) if theme == "kern-type" else (424, 1628)
    if theme == "parasol-passing":
        area_top, area_bottom = 408, 1454
    n = len(months)
    row_h = min(142, (area_bottom - area_top) / max(1, n))
    start_y = area_top + ((area_bottom - area_top) - row_h * n) / 2
    track_x1, track_x2 = (280, 820) if theme == "parasol-passing" else (240, 816)
    track_w = track_x2 - track_x1

    for index, item in enumerate(months):
        y = start_y + index * row_h
        cy = y + row_h * 0.5
        incomplete = month_is_incomplete(months, index)
        is_peak = index == peak_index
        begin = base + 0.62 + index * 0.055
        bar_color = incomplete_bar if incomplete else (peak_bar if is_peak else bar)
        value_color = peak_color if is_peak else (sub if incomplete else ink)
        bar_len = max(14.0, track_w * item["sessions"] / max_sessions)

        parts.append(line(64, y, 1016, y, begin, static, rule, rule_w, opacity=rule_op))
        if theme == "kern-type":
            parts.append(fade(kern_text(64, cy + 20, item["month"], min(52, row_h * 0.48), value_color, 800, 0.82, "start", -2), begin, 0.46, static))
        else:
            parts.append(fade(text(64, cy + num_size * 0.34, item["month"], num_size, value_color, 700, "start", num_font, -1), begin, 0.46, static))
        parts.append(
            fade(
                text(
                    160 if theme == "parasol-passing" else 146,
                    cy + 4,
                    MONTH_ABBR[int(item["month"]) - 1],
                    32 if theme == "parasol-passing" else 24,
                    sub,
                    700,
                    "start",
                    MONO,
                    1.1,
                ),
                begin + 0.03,
                0.46,
                static,
            )
        )
        rx = f' rx="{fmt(bar_radius)}"' if bar_radius else ""
        parts.append(fade(f'<rect x="{track_x1}" y="{fmt(cy - track_h / 2)}" width="{track_w}" height="{track_h}"{rx} fill="{track}"/>', begin, 0.46, static))
        if theme == "riso-print" and not incomplete:
            shadow = p["accent"] if is_peak else p["accent2"]
            parts.append(bar_width(track_x1 + 6, cy - track_h / 2 + 5, bar_len, track_h, shadow, begin + 0.05, static, 0))
        parts.append(bar_width(track_x1, cy - track_h / 2, bar_len, track_h, bar_color, begin, static, bar_radius))
        if is_peak and theme == "parasol-passing":
            parts.append(fade(parasol_leaf(track_x1 + bar_len + 18, cy - 1, 26, p["accent"], -20, 0.95), begin + 0.2, 0.5, static))
        if theme == "dial-index":
            parts.append(fade(line(track_x1 + bar_len, cy - 14, track_x1 + bar_len, cy + 14, begin + 0.16, static, p["accent"], 3), begin + 0.16, 0.46, static))
        value_text = str(item["sessions"])
        if theme == "kern-type":
            parts.append(fade(kern_text(1016, cy + 15, value_text, min(46, row_h * 0.44), value_color, 800, 0.82, "end", -2), begin + 0.08, 0.46, static))
        else:
            parts.append(fade(text(1016, cy + 8, value_text, val_size if row_h >= 118 else 34, value_color, 700, "end", val_font, -1), begin + 0.08, 0.46, static))
        note = f"{item['active_days']} 天" + (" · 不完整" if incomplete else "")
        parts.append(
            fade(
                text(1016, cy + 42, note, 32, sub, 500, "end", MONO, 0.4),
                begin + 0.12,
                0.46,
                static,
            )
        )

    parts.append(
        page_footer(
            theme,
            2,
            p,
            f"{month_range_label(data)} / {n} MONTHS",
            f"PEAK {int(peak['month'])}月 · {peak['sessions']} 次",
            base,
            static,
        )
    )
    parts.append(page_spotlight(theme, "rhythm", base, static))
    return "".join(parts)


def _period_short(value: str) -> str:
    matches = re.findall(r"\d{4}-(\d{2})", str(value or ""))
    if len(matches) >= 2:
        return f"{matches[0]} — {matches[-1]}"
    return truncate_units(str(value or "…"), 18)


def draw_core_projects_page(theme: str, data: dict, static: bool) -> str:
    base = 4 * SCREEN_SECONDS
    copy = shared_page_copy("projects", theme, data)
    p, frame = theme_page_shell(theme, 4, copy, base, static)
    parts = [frame]
    slots = project_slots(data)
    w, h = 448, 400
    positions = [(56, 430), (576, 526), (56, 1002), (576, 1098)]

    spine_color = {
        "xdr-noir": p["accent"],
        "orvane-swiss": p["ink"],
        "quad-montage": p["ink"],
        "parasol-passing": p["accent4"],
        "kern-type": p["accent2"],
        "shutter-spread": p["accent"],
        "riso-print": p["accent2"],
        "dial-index": p["line"],
    }[theme]
    parts.append(flowing_rule("M 540 404 L 540 1602", spine_color, 2.5, base + 0.42, static, dash="4 12", opacity=0.8))

    rotations = {
        "xdr-noir": [0, 0, 0, 0],
        "orvane-swiss": [0, 0, 0, 0],
        "quad-montage": [-1.4, 1.2, 1.0, -1.2],
        "parasol-passing": [-1.2, 1.1, 0.9, -1.0],
        "kern-type": [0, 0, 0, 0],
        "shutter-spread": [0, 0, 0, 0],
        "riso-print": [-1.1, 1.0, 0.8, -0.9],
        "dial-index": [0, 0, 0, 0],
    }[theme]
    accents = [p["accent"], p["accent2"], p["accent3"], p["accent4"]]
    card_accents = {
        "xdr-noir": [p["accent"], p["accent2"], p["accent3"], p["accent4"]],
        "orvane-swiss": [p["accent"], p["ink"], p["accent2"], p["ink"]],
        "quad-montage": [p["accent"], p["ink"], p["accent"], p["ink"]],
        "parasol-passing": [p["accent"], p["accent4"], p["accent2"], p["accent4"]],
        "kern-type": [p["accent2"], p["ink"], p["accent2"], p["ink"]],
        "shutter-spread": [p["accent"], p["ink"], p["accent"], p["ink"]],
        "riso-print": [p["accent"], p["accent2"], p["accent2"], p["accent"]],
        "dial-index": [p["accent"], p["ink"], p["accent"], p["ink"]],
    }[theme]

    for index, (item, (x, y)) in enumerate(zip(slots, positions)):
        begin = base + 0.58 + index * 0.12
        cx, cy = x + w / 2, y + h / 2
        index_color = card_accents[index % len(card_accents)]
        name_color, value_color, summary_color, sub_color = p["ink"], p["ink"], p["ink2"], p["muted"]
        name_font, value_font = SANS, SANS
        fill, stroke, stroke_w, rx = p["panel2"], p["line"], 2, 26
        rule_color = p["line"]
        back = ""
        extras = ""
        hours_color = index_color

        if theme == "xdr-noir":
            fill, stroke, stroke_w, rx = p["panel"], p["line"], 2, 34
            hours_color = accents[index % 4]
            extras += f'<rect x="{x + 26}" y="{y + 28}" width="86" height="38" rx="19" fill="{hours_color}" opacity="0.2"/>'
        elif theme == "orvane-swiss":
            fill, stroke, stroke_w, rx = p["panel2"], p["ink"], 2, 0
            extras += (
                f'<path d="M {x + w - 48} {y + 28} V {y + 56} M {x + w - 62} {y + 42} H {x + w - 34}" '
                f'stroke="{p["accent"]}" stroke-width="2.5"/>'
            )
        elif theme == "quad-montage":
            fill, stroke, stroke_w, rx = p["panel2"], p["ink"], 4, 22
            back = f'<rect x="{x + 10}" y="{y + 10}" width="{w}" height="{h}" rx="22" fill="{p["accent"]}"/>'
            extras += f'<rect x="{x + w / 2 - 42}" y="{y - 12}" width="84" height="22" fill="{p["ink"]}" opacity="0.84"/>'
            hours_color = p["accent"]
        elif theme == "parasol-passing":
            fill, stroke, stroke_w, rx = p["panel2"], p["line"], 2, 18
            name_font, value_font = SERIF, SERIF
            extras += parasol_leaf(x + w - 40, y + 88, 20, p["accent"], -30, 0.9)
            extras += f'<polygon points="{x + w - 38},{y + h} {x + w},{y + h - 38} {x + w},{y + h}" fill="{p["line"]}" opacity="0.7"/>'
        elif theme == "kern-type":
            fill, stroke, stroke_w, rx = p["panel"], p["line"], 0, 0
            hours_color = p["accent2"]
            extras += f'<rect x="{x}" y="{y}" width="12" height="{h}" fill="{accents[index % 4]}"/>'
        elif theme == "shutter-spread":
            fill, stroke, stroke_w, rx = p["panel2"], p["ink"], 3, 0
            back = f'<rect x="{x + 8}" y="{y + 8}" width="{w}" height="{h}" fill="{p["ink"]}"/>'
            extras += f'<rect x="{x + w - 94}" y="{y - 10}" width="86" height="36" fill="{p["accent"]}"/>'
            extras += text(x + w - 51, y + 15, f"P.0{index + 5}", 15, p["on_accent"], 700, "middle", MONO, 1.0)
            hours_color = p["accent"]
        elif theme == "riso-print":
            fill, stroke, stroke_w, rx = p["panel2"], p["ink"], 3, 0
            back = (
                f'<rect x="{x - 8}" y="{y + 8}" width="{w}" height="{h}" fill="{p["accent"]}"/>'
                f'<rect x="{x + 7}" y="{y - 6}" width="{w}" height="{h}" fill="{p["accent2"]}"/>'
            )
            hours_color = p["accent2"]
        elif theme == "dial-index":
            fill, stroke, stroke_w, rx = p["panel2"], p["line"], 2, 26
            extras += (
                f'<circle cx="{x + 96}" cy="{y + 48}" r="15" fill="none" stroke="{p["line"]}" stroke-width="2"/>'
                f'<path d="M {x + 96} {y + 48} L {x + 105} {y + 38}" stroke="{p["accent"]}" stroke-width="3"/>'
            )
            hours_color = p["accent"]

        card = [back, f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{stroke_w}"/>', extras]
        is_parasol = theme == "parasol-passing"
        if is_parasol:
            card.append(parasol_tape(x + 24, y - 12, 100, -3))
        card.append(text(x + 28, y + 48, f"{index + 1:02d}", 32 if is_parasol else 26, index_color, 700, "start", MONO, 1.3))
        card.append(text(x + w - 28, y + 48, _period_short(item.get("period", "")), 32 if is_parasol else 26, sub_color, 600, "end", MONO, 0.8))
        name = item.get("_display_name") or item.get("name", "…")
        name_text = truncate_units(name, 16 if is_parasol else 22)
        name_size = fit_size(name_text, 42 if is_parasol else 34, w - 56, 30 if is_parasol else 28)
        card.append(text(x + 28, y + 106, name_text, name_size, name_color, 700, "start", name_font, -1))
        card.append(line(x + 28, y + 132, x + w - 28, y + 132, base + 0.6 + index * 0.1, static, rule_color, 1.5, opacity=0.7))
        if item.get("_placeholder"):
            card.append(text(x + w / 2, y + 224, "…", 104, sub_color, 500, "middle", SANS, -4))
            card.append(text(x + w / 2, y + 292, "未列入本次展示范围", 32, sub_color, 500, "middle"))
        elif item.get("_masked"):
            sessions_text = str(item.get("_sessions_display", "…"))
            hours_text = str(item.get("_hours_display", "…"))
            card.append(text(x + 28, y + 202, sessions_text, fit_size(sessions_text, 48 if is_parasol else 42, w - 56, 32 if is_parasol else 30), value_color, 700, "start", value_font, -1))
            card.append(text(x + 28, y + 248, hours_text, fit_size(hours_text, 38 if is_parasol else 32, w - 56, 32 if is_parasol else 26), hours_color, 700, "start", value_font, -1))
            card.append(text(x + 28, y + 292, truncate_units(item.get("summary", "部分项目信息已隐藏"), 13 if is_parasol else 22), 32, summary_color, 400))
            card.append(text(x + 28, y + 360, "别名与区间展示", 32, sub_color, 600, "start", MONO, 0.8))
        else:
            sessions_text = str(item.get("sessions", 0))
            sessions_size = (84 if is_parasol else 68) if len(sessions_text) <= 3 else (60 if is_parasol else 54)
            card.append(text(x + 28, y + 214, sessions_text, sessions_size, value_color, 700, "start", value_font, -3))
            card.append(text(x + 28 + _estimated_text_width(sessions_text, sessions_size) + 10, y + 206, "次", 32, sub_color, 500))
            card.append(text(x + w - 28, y + 204, f"{float(item.get('hours') or 0):.1f} h", 40 if is_parasol else 34, hours_color, 700, "end", SANS, -1))
            card.append(text(x + w - 28, y + (240 if is_parasol else 236), "运行", 32, sub_color, 500, "end"))
            lines = excerpt_lines(item.get("summary", ""), 18 if is_parasol else 24, 2)
            card.append(multi_text(x + 28, y + (294 if is_parasol else 280), lines, 32, summary_color, 400, 1.34 if is_parasol else 1.3))
            if not is_parasol:
                card.append(line(x + 28, y + 340, x + w - 28, y + 340, base + 0.68 + index * 0.1, static, rule_color, 1, opacity=0.6))
                card.append(text(x + 28, y + 370, "CORE LINE / 持续项目", 22, sub_color, 700, "start", MONO, 0.7))
                card.append(text(x + w - 28, y + 370, f"0{index + 1} / 04", 22, sub_color, 600, "end", MONO, 0.7))
        body = "".join(part for part in card if part)
        body = quad_rotated(body, rotations[index], cx, cy)
        parts.append(zoom(body, cx, cy, 0.94, begin, 0.78, static))
        node_y = y + 46
        edge_x = 504 if x < 540 else 576
        parts.append(fade(line(540, node_y, edge_x, node_y, begin, static, spine_color, 2), begin, 0.46, static))
        parts.append(fade(f'<circle cx="540" cy="{node_y}" r="7" fill="{p["bg"]}" stroke="{spine_color}" stroke-width="3"/>', begin, 0.46, static))

    parts.append(page_footer(theme, 4, p, "FOUR CORE PROJECTS / ONE CONTINUOUS YEAR", "RESTRICTED VIEW" if restricted(data) else "持续回来，才形成真正主线。", base, static))
    parts.append(page_spotlight(theme, "projects", base, static))
    return "".join(parts)


def draw_workflow_steps_page(theme: str, data: dict, static: bool) -> str:
    base = 6 * SCREEN_SECONDS
    copy = shared_page_copy("tools", theme, data)
    p, frame = theme_page_shell(theme, 6, copy, base, static)
    parts = [frame]
    groups = [
        ("AI · Skill · Agent", "AGENT", group_items(data, "AI · Skill · Agent")),
        ("内容与品牌", "STORY", group_items(data, "内容与品牌")),
        ("游戏 · 3D · 实验", "PLAY", group_items(data, "游戏 · 3D · 实验")),
    ]
    tops = (406, 798, 1190) if theme == "parasol-passing" else (430, 800, 1170)
    group_colors = {
        "xdr-noir": [p["accent"], p["accent2"], p["accent3"]],
        "orvane-swiss": [p["accent"], p["ink"], p["accent"]],
        "quad-montage": [p["accent"], p["ink"], p["accent"]],
        "parasol-passing": [p["accent"], p["accent2"], p["accent4"]],
        "kern-type": [p["accent2"], p["accent"], p["accent2"]],
        "shutter-spread": [p["accent"], p["ink"], p["accent"]],
        "riso-print": [p["accent"], p["accent2"], p["accent"]],
        "dial-index": [p["accent"], p["ink"], p["accent"]],
    }[theme]
    labels = {
        "xdr-noir": ["STEP 01", "STEP 02", "STEP 03"],
        "orvane-swiss": ["01", "02", "03"],
        "quad-montage": ["STEP 01", "STEP 02", "STEP 03"],
        "parasol-passing": ["AGENT", "STORY", "PLAY"],
        "kern-type": ["GROUP 01", "GROUP 02", "GROUP 03"],
        "shutter-spread": ["PAGE 01", "PAGE 02", "PAGE 03"],
        "riso-print": ["PLATE 01", "PLATE 02", "PLATE 03"],
        "dial-index": ["INDEX 01", "INDEX 02", "INDEX 03"],
    }[theme]
    rail_color = {
        "xdr-noir": p["line"],
        "orvane-swiss": p["ink"],
        "quad-montage": p["ink"],
        "parasol-passing": p["line"],
        "kern-type": p["accent"],
        "shutter-spread": p["line"],
        "riso-print": p["line"],
        "dial-index": p["line"],
    }[theme]
    rule_color = p["ink"] if theme in ("orvane-swiss", "quad-montage", "riso-print") else p["line"]
    item_color = p["ink2"] if theme != "kern-type" else p["ink2"]
    sub_color = p["muted"]

    rail_top = 404 if theme == "parasol-passing" else 488
    rail_bottom = 1530 if theme == "parasol-passing" else 1228
    if theme == "dial-index":
        tick_data = " ".join(f"M 168 {y} H 184" for y in range(488, 1239, 44))
        parts.append(fade(f'<path d="{tick_data}" fill="none" stroke="{p["line"]}" stroke-width="1.5" opacity="0.85"/>', base + 0.4, 0.5, static))
        parts.append(fade(line(176, 488, 176, 1228, base + 0.42, static, p["line"], 2), base + 0.42, 0.5, static))
    else:
        parts.append(flowing_rule(f"M 176 {rail_top} L 176 {rail_bottom}", rail_color, 2.2, base + 0.42, static, dash="4 11", opacity=0.8))

    for index, ((title, default_label, items), top) in enumerate(zip(groups, tops)):
        color = group_colors[index]
        begin = base + 0.56 + index * 0.16
        node_y = top + 58
        if theme == "parasol-passing":
            parts.append(
                rise(
                    f'<rect x="64" y="{top - 26}" width="952" height="334" rx="20" fill="{p["panel2"]}" opacity="0.78"/>'
                    + parasol_tape(90, top - 38, 112, -3),
                    base + 0.46 + index * 0.12,
                    0.68,
                    static,
                    0,
                    28,
                )
            )
        if theme == "parasol-passing":
            node = parasol_leaf(176, node_y - 4, 34, color, -18 + index * 16, 1.0)
            node = zoom(node, 176, node_y, 0.8, begin, 0.7, static)
        elif theme == "orvane-swiss":
            node = zoom(f'<rect x="166" y="{node_y - 10}" width="20" height="20" fill="{color}"/>', 176, node_y, 0.8, begin, 0.7, static)
        elif theme == "quad-montage":
            node = zoom(quad_rotated(f'<rect x="162" y="{node_y - 14}" width="28" height="28" fill="{p["accent"]}" stroke="{p["ink"]}" stroke-width="3"/>', -5 + index * 5, 176, node_y), 176, node_y, 0.8, begin, 0.7, static)
        elif theme == "kern-type":
            node = zoom(f'<rect x="162" y="{node_y - 12}" width="28" height="24" fill="{p["accent2"]}"/>', 176, node_y, 0.8, begin, 0.7, static)
        elif theme == "shutter-spread":
            node = zoom(f'<rect x="162" y="{node_y - 18}" width="28" height="36" fill="{p["on_accent"]}" stroke="{p["accent"]}" stroke-width="3"/>', 176, node_y, 0.8, begin, 0.7, static)
        elif theme == "riso-print":
            node = zoom(
                f'<rect x="169" y="{node_y - 8}" width="20" height="20" fill="{p["accent2"]}"/>'
                f'<rect x="162" y="{node_y - 14}" width="20" height="20" fill="{p["accent"]}"/>',
                176,
                node_y,
                0.8,
                begin,
                0.7,
                static,
            )
        elif theme == "dial-index":
            node = zoom(
                f'<circle cx="176" cy="{node_y}" r="12" fill="{p["bg"]}" stroke="{color}" stroke-width="4"/>'
                f'<circle cx="176" cy="{node_y}" r="4" fill="{color}"/>',
                176,
                node_y,
                0.8,
                begin,
                0.7,
                static,
            )
        else:
            node = zoom(
                f'<circle cx="176" cy="{node_y}" r="14" fill="{p["bg"]}" stroke="{color}" stroke-width="3"/>'
                f'<circle cx="176" cy="{node_y}" r="5" fill="{color}"/>',
                176,
                node_y,
                0.8,
                begin,
                0.7,
                static,
            )
        parts.append(node)
        number = f"0{index + 1}"
        if theme == "kern-type":
            parts.append(fade(kern_text(64, top + 82, number, 66, color, 800, 0.82, "start", -3), begin + 0.04, 0.5, static))
        else:
            parts.append(fade(text(64, top + 78, number, 54, color, 700, "start", MONO, 1.2), begin + 0.04, 0.5, static))
        is_parasol = theme == "parasol-passing"
        title_text, title_size = fit_text(truncate_units(title, 28), 44 if is_parasol else 38, 640, 32 if is_parasol else 30)
        parts.append(fade(text(214, top + 42, labels[index], 32 if is_parasol else 24, color, 700, "start", MONO, 1.2), begin + 0.08, 0.46, static))
        parts.append(rise(text(214, top + 88, title_text, title_size, p["ink"], 700), begin + 0.1, 0.62, static, 0, 20))
        safe_count = len([item for item in items if item != "…"])
        count_text = f"{safe_count}{'+' if len(items) > 6 or '…' in items else ''} 项"
        parts.append(fade(text(1016, top + 84, count_text, 32 if is_parasol else 24, sub_color, 600, "end", MONO, 0.8), begin + 0.12, 0.46, static))
        parts.append(line(214, top + 106, 1016, top + 106, begin + 0.12, static, rule_color, 2 if theme in ("orvane-swiss", "quad-montage", "riso-print") else 1.5, opacity=0.8))
        visible = items[:6] if len(items) <= 6 else items[:5] + ["…"]
        for item_index, item in enumerate(visible):
            col, row = item_index % 2, item_index // 2
            ix = 214 + col * (386 if is_parasol else 402)
            iy = top + 158 + row * (58 if is_parasol else 52)
            item_begin = begin + 0.14 + item_index * 0.04
            if theme == "quad-montage":
                bullet = f'<rect x="{ix}" y="{iy - 18}" width="9" height="9" fill="{p["accent"]}"/>'
            elif theme == "kern-type":
                bullet = f'<rect x="{ix}" y="{iy - 15}" width="13" height="4" fill="{color}"/>'
            elif theme == "shutter-spread":
                bullet = f'<rect x="{ix}" y="{iy - 14}" width="16" height="3" fill="{p["accent"]}"/>'
            elif theme == "dial-index":
                bullet = f'<rect x="{ix}" y="{iy - 14}" width="12" height="3" fill="{p["accent"]}"/>'
            elif theme == "parasol-passing":
                bullet = f'<circle cx="{ix + 4}" cy="{iy - 8}" r="3" fill="{p["accent"]}"/>'
            elif theme == "riso-print":
                bullet = f'<rect x="{ix}" y="{iy - 16}" width="9" height="9" fill="{p["accent2"]}"/>'
            else:
                bullet = f'<circle cx="{ix + 4}" cy="{iy - 8}" r="4" fill="{color}"/>'
            max_units = 22 if is_parasol else 22
            parts.append(fade(bullet + text(ix + 22, iy, truncate_units(item, max_units), 32, item_color, 500), item_begin, 0.42, static))

    parts.append(page_footer(theme, 6, p, "THREE GROUPS / ONE WORKFLOW", "工具、内容与实验，组成一套方法。", base, static))
    if theme == "parasol-passing":
        parts.append(fade(f'<circle cx="862" cy="1660" r="154" fill="#F3C795" opacity="0.54"/>', base + 1.02, 0.55, static))
        parts.append(cutout_image("cutouts/parasol-cat.png", 704, 1494, 316, 316, base + 1.04, static, rotate=-4, settle=True))
        parts.append(fade(text(98, 1638, "街角驻守 / CAT ON WATCH", 32, p["accent4"], 700, "start", MONO, 0.8), base + 1.12, 0.48, static))
        parts.append(parasol_leaf(112, 1764, 36, p["accent"], -20, 0.82))
        parts.append(parasol_leaf(810, 1778, 28, p["accent2"], 150, 0.78))
    else:
        parts.append(page_spotlight(theme, "tools", base, static))
    return "".join(parts)


def activity_sweep(theme: str, p: dict, base: float, y: float = 954) -> str:
    if theme == "xdr-noir":
        shape = '<rect x="-60" y="-3" width="120" height="6" rx="3" fill="#7FE4FF"/><circle cx="66" cy="0" r="5" fill="#DDF8FF"/>'
    elif theme == "orvane-swiss":
        shape = f'<rect x="-3" y="-15" width="6" height="30" fill="{p["accent"]}"/>'
    elif theme == "quad-montage":
        shape = f'<polygon points="-14,-12 18,0 -14,12" fill="{p["accent"]}"/>'
    elif theme == "parasol-passing":
        shape = parasol_leaf(0, 0, 30, p["accent"], 0, 1.0)
    elif theme == "kern-type":
        shape = f'<rect x="-16" y="-14" width="32" height="28" fill="{p["accent2"]}"/>'
    elif theme == "shutter-spread":
        shape = f'<rect x="-9" y="-22" width="18" height="44" fill="{p["on_accent"]}"/>'
    elif theme == "riso-print":
        shape = f'<circle cx="4" cy="-4" r="11" fill="{p["accent2"]}"/><circle cx="-4" cy="4" r="11" fill="{p["accent"]}"/>'
    else:
        shape = f'<rect x="-4" y="-24" width="8" height="48" rx="4" fill="{p["accent"]}"/>'
    return (
        '<g opacity="0">'
        '<animate attributeName="opacity" values="0;0.92;0.92;0" keyTimes="0;0.08;0.82;1" '
        f'begin="{fmt(base + 0.54)}s" dur="1.52s" fill="freeze"/>'
        f'<g transform="translate(180 {fmt(y)})">'
        f'<animateTransform attributeName="transform" type="translate" values="180 {fmt(y)};900 {fmt(y)}" '
        f'begin="{fmt(base + 0.54)}s" dur="1.52s" fill="freeze" calcMode="spline" keySplines="0.16 1 0.3 1"/>'
        + shape
        + "</g></g>"
    )


def draw_parasol_activity_page(data: dict, base: float, static: bool) -> str:
    cal = activity_calendar(data)
    copy = shared_page_copy("activity", "parasol-passing", data)
    p, frame = theme_page_shell("parasol-passing", 7, copy, base, static)
    parts = [frame]

    if cal["token_mode"]:
        third_value, third_label = compact_tokens(cal["total_tokens"]), "Token 消耗"
    else:
        ratio = round(cal["active_days"] * 100 / max(1, cal["total_days"]))
        third_value, third_label = f"{ratio}%", "全年活跃占比"
    stats = (
        (str(cal["active_days"]), "天", "有记录的日子", True),
        (str(cal["longest_streak"]), "天", "最长连续活跃", False),
        (third_value, "", third_label, False),
    )
    stats_x = (96, 414, 724)
    panel_y = 380
    parts.append(
        rise(
            f'<rect x="64" y="{panel_y}" width="952" height="196" rx="20" '
            f'fill="{p["panel2"]}" opacity="0.78" stroke="{p["line"]}" stroke-width="2"/>',
            base + 0.24,
            0.64,
            static,
            0,
            24,
        )
    )
    for divider_x in (382, 692):
        parts.append(
            fade(
                line(divider_x, panel_y + 34, divider_x, panel_y + 162, base + 0.34, static, p["line"], 1.5, opacity=0.62),
                base + 0.34,
                0.44,
                static,
            )
        )
    for index, ((value, unit, label, count_up), x) in enumerate(zip(stats, stats_x)):
        accent = p["accent"] if index < 2 else p["accent4"]
        value_size = fit_size(value, 70 if index < 2 else 58, 258, 46)
        value_y = panel_y + 86
        if count_up and value.isdigit() and int(value) > 0 and not static:
            parts.append(
                count_up_text(
                    value,
                    x,
                    value_y,
                    value_size,
                    p["ink"],
                    base + 0.4,
                    font=SERIF,
                    spacing=-2 if value_size >= 60 else 0,
                )
            )
        else:
            parts.append(
                rise(
                    text(
                        x,
                        value_y,
                        value,
                        value_size,
                        p["ink"],
                        700,
                        "start",
                        SERIF,
                        -2 if value_size >= 60 else 0,
                    ),
                    base + 0.4 + index * 0.06,
                    0.58,
                    static,
                    0,
                    22,
                )
            )
        if unit:
            unit_x = x + _estimated_text_width(value, value_size) + 12
            parts.append(
                fade(
                    text(unit_x, value_y - 6, unit, 34, accent, 700, "start", MONO),
                    base + 0.48 + index * 0.06,
                    0.46,
                    static,
                )
            )
        parts.append(
            fade(
                text(x, panel_y + 150, label, 32, p["ink2"], 500, "start", SERIF),
                base + 0.52 + index * 0.06,
                0.5,
                static,
            )
        )

    weeks = cal["weeks"]
    july_week = next(
        (week_index for week_index, month in cal["month_marks"] if month == 7),
        (len(weeks) + 1) // 2,
    )
    split = max(1, min(len(weeks) - 1, july_week))
    active_dates = sorted(
        str(item.get("date", ""))
        for item in (data.get("daily") or [])
        if isinstance(item, dict) and item.get("date") and int(item.get("sessions") or 0) > 0
    )
    first_active_month = int(active_dates[0][5:7]) if active_dates and len(active_dates[0]) >= 7 else 0
    h1_label = "H1 / 01—06"
    if first_active_month > 1:
        h1_label += f" · 记录始于 {first_active_month} 月"
    bands = (
        {"start": 0, "end": split, "top": 754, "label_y": 686, "month_y": 732, "label": h1_label},
        {"start": split, "end": len(weeks), "top": 1070, "label_y": 1002, "month_y": 1048, "label": "H2 / 07—12"},
    )
    empty = "#EADCC2"
    colors = ["#F7D2B0", "#F0AC7B", "#D36D43", "#8F4A33"]
    heat_y, heat_h = 604, 688
    parts.append(
        rise(
            f'<rect x="64" y="{heat_y}" width="952" height="{heat_h}" rx="20" fill="{p["panel2"]}" '
            f'opacity="0.64" stroke="{p["line"]}" stroke-width="2"/>',
            base + 0.4,
            0.64,
            static,
            0,
            24,
        )
    )
    parts.append(parasol_tape(90, heat_y - 12, 118, -4, opacity=0.58))
    cell, pitch = 25, 31
    grid_left_bound, grid_right_bound = 168, 1004
    band_geom = {}
    for band_index, band in enumerate(bands):
        start, end = band["start"], band["end"]
        top = band["top"]
        grid_width = (max(1, end - start) - 1) * pitch + cell
        left = grid_left_bound + max(0, (grid_right_bound - grid_left_bound - grid_width) / 2)
        band_geom[band_index] = (left, top)
        parts.append(
            fade(
                text(82, band["label_y"], band["label"], 32, p["ink2"], 700, "start", MONO, 0.8),
                base + 0.48 + band_index * 0.1,
                0.46,
                static,
            )
        )
        for week_index, month in cal["month_marks"]:
            if start <= week_index < end:
                x = left + (week_index - start) * pitch
                parts.append(
                    fade(
                        text(x, band["month_y"], MONTH_ABBR[month - 1], 32, p["ink2"], 700, "start", MONO, 0.3),
                        base + 0.5 + band_index * 0.1,
                        0.44,
                        static,
                    )
                )
        for row, label in ((1, "MON"), (3, "WED"), (5, "FRI")):
            parts.append(
                fade(
                    text(left - 18, top + row * pitch + 22, label, 32, p["ink2"], 600, "end", MONO, 0.2),
                    base + 0.52,
                    0.44,
                    static,
                )
            )
        for chunk_start in range(start, end, 4):
            rects = []
            for week_index in range(chunk_start, min(end, chunk_start + 4)):
                for row, level in cal["weeks"][week_index]:
                    fill = colors[level - 1] if level else empty
                    rects.append(
                        f'<rect x="{fmt(left + (week_index - start) * pitch)}" y="{fmt(top + row * pitch)}" '
                        f'width="{cell}" height="{cell}" rx="6" fill="{fill}"/>'
                    )
            body = "".join(rects)
            if body and not static:
                body = fade(body, base + 0.56 + chunk_start * 0.022, 0.42, static)
            parts.append(body)

    parts.append(activity_sweep("parasol-passing", p, base, 966))

    if cal["peak_day"]:
        delta = (cal["peak_day"] - cal["week_start"]).days
        peak_week, peak_row = divmod(delta, 7)
        band_index = 0 if peak_week < split else 1
        band = bands[band_index]
        left, top = band_geom[band_index]
        px = left + (peak_week - band["start"]) * pitch
        py = top + peak_row * pitch
        parts.append(parasol_red_circle(px + cell / 2, py + cell / 2, 25, 24, base + 0.88, static))

    legend_y = 1360
    parts.append(
        rise(
            f'<rect x="64" y="{legend_y}" width="548" height="220" rx="20" fill="{p["panel2"]}" opacity="0.86" stroke="{p["line"]}" stroke-width="2"/>',
            base + 0.86,
            0.64,
            static,
            0,
            24,
        )
    )
    parts.append(fade(text(96, legend_y + 52, "HOW TO READ / 读图", 32, p["accent4"], 700, "start", MONO, 0.8), base + 0.96, 0.46, static))
    parts.append(heat_legend(96, legend_y + 114, cal, colors=colors, empty=empty, ink=p["ink2"], static=static, begin=base + 0.1, size=32))
    legend_note = "色深＝Token 多 · 浅底＝无记录" if cal["token_mode"] else "点亮＝有记录 · 浅底＝无记录"
    parts.append(fade(text(96, legend_y + 174, legend_note, 32, p["ink"], 500, "start", SERIF), base + 1.02, 0.5, static))

    parts.append(
        rise(
            f'<rect x="636" y="{legend_y}" width="380" height="220" rx="20" fill="{p["panel2"]}" opacity="0.86" stroke="{p["line"]}" stroke-width="2"/>',
            base + 0.9,
            0.64,
            static,
            0,
            24,
        )
    )
    parts.append(fade(text(668, legend_y + 52, "PEAK DAY / 最亮日", 32, p["accent4"], 700, "start", MONO, 0.7), base + 1.0, 0.46, static))
    if cal["peak_day"]:
        peak_date = f"{cal['peak_day'].month} 月 {cal['peak_day'].day} 日"
        parts.append(fade(text(668, legend_y + 112, peak_date, 44, p["ink"], 700, "start", SERIF, -1), base + 1.04, 0.5, static))
        parts.append(fade(text(668, legend_y + 158, f"{cal['peak_sessions']} 次记录", 32, p["ink2"], 500, "start", SERIF), base + 1.1, 0.5, static))
        if cal["token_mode"]:
            parts.append(fade(text(668, legend_y + 196, f"{compact_tokens(cal['peak_tokens'] or 0)} tokens", 32, p["ink2"], 500, "start", MONO, 0.4), base + 1.14, 0.5, static))
    else:
        parts.append(fade(text(668, legend_y + 122, "暂无逐日记录", 36, p["ink"], 700, "start", SERIF), base + 1.08, 0.5, static))

    parts.append(fade(text(64, 1650, "日子一格一格走过，作品一点一点长出来。", 34, p["ink"], 600, "start", SERIF), base + 1.2, 0.52, static))
    parts.append(cutout_image("cutouts/parasol-pigeon.png", 820, 1588, 150, 94, base + 1.24, static, rotate=-2, settle=True))
    parts.append(page_footer("parasol-passing", 7, p, f"{cal['total_days']} DAYS / ONE YEAR", "DAILY TRACE / PRESENCE", base, static))
    return "".join(parts)


def draw_activity_page(theme: str, data: dict, static: bool) -> str:
    base = 7 * SCREEN_SECONDS
    if theme == "parasol-passing":
        return draw_parasol_activity_page(data, base, static)
    cal = activity_calendar(data)
    copy = shared_page_copy("activity", theme, data)
    p, frame = theme_page_shell(theme, 7, copy, base, static)
    parts = [frame]
    total_days = cal["total_days"]
    weeks = cal["weeks"]
    split = (len(weeks) + 1) // 2

    if theme == "xdr-noir":
        empty, colors = "#17171A", ["#0E3A5C", "#155A9E", "#1F7FD4", "#2997FF"]
        ink, ink2, muted, accent, rule = p["ink"], p["ink2"], p["muted"], p["accent"], p["line"]
        stat_rule, cell_rx, stat_font = p["line"], 5, SANS
    elif theme == "orvane-swiss":
        empty, colors = "#E0DACE", ["#F0C7BC", "#E3917B", "#DB4A32", "#8C2C1C"]
        ink, ink2, muted, accent, rule = p["ink"], p["ink2"], p["muted"], p["accent"], p["ink"]
        stat_rule, cell_rx, stat_font = p["ink"], 0, SANS
    elif theme == "quad-montage":
        empty, colors = "#E5D8C2", ["#F9C9A8", "#F59B62", "#F35A2B", "#A83212"]
        ink, ink2, muted, accent, rule = p["ink"], p["ink2"], p["muted"], p["accent"], p["ink"]
        stat_rule, cell_rx, stat_font = p["ink"], 6, SANS
    elif theme == "parasol-passing":
        empty, colors = "#EADCC2", ["#F7D2B0", "#F0AC7B", "#D36D43", "#8F4A33"]
        ink, ink2, muted, accent, rule = p["ink"], p["ink2"], p["muted"], p["accent"], p["line"]
        stat_rule, cell_rx, stat_font = p["line"], 8, SERIF
    elif theme == "kern-type":
        empty, colors = "#1A2B55", ["#3C4A00", "#6C8500", "#A8C800", "#D8FF00"]
        ink, ink2, muted, accent, rule = p["ink"], "#E8ECFF", "#C7D0FF", p["accent2"], p["line"]
        stat_rule, cell_rx, stat_font = p["line"], 0, SANS
    elif theme == "shutter-spread":
        empty, colors = "#C63A26", ["#F7A18F", "#FBC1B2", "#FFF1D9", "#FFF9EE"]
        ink, ink2, muted, accent, rule = p["on_accent"], "#FFE0D6", "#FFD2C6", p["on_accent"], "#F7B9A8"
        stat_rule, cell_rx, stat_font = "#F7B9A8", 0, SANS
    elif theme == "riso-print":
        empty, colors = "#E7DDCB", ["#F9CFE3", "#F58FC1", "#FF3FA4", "#B31667"]
        ink, ink2, muted, accent, rule = p["ink"], p["ink2"], p["muted"], p["accent"], p["ink"]
        stat_rule, cell_rx, stat_font = p["ink"], 0, SANS
    else:
        empty, colors = "#E7E1D7", ["#F4C9C1", "#EC9787", "#E34732", "#8E2517"]
        ink, ink2, muted, accent, rule = p["ink"], p["ink2"], p["muted"], p["accent"], p["line"]
        stat_rule, cell_rx, stat_font = p["line"], 6, SANS

    stat_ink = p["on_accent"] if theme == "shutter-spread" else p["ink"]
    stat_ink2 = "#FFE0D6" if theme == "shutter-spread" else p["muted"]
    stat_accent = p["on_accent"] if theme == "shutter-spread" else (p["accent2"] if theme == "kern-type" else p["accent"])
    parts.append(activity_stats(cal, static=static, begin=base + 0.3, ink=stat_ink, ink2=stat_ink2, accent=stat_accent, rule=stat_rule, font=stat_font))

    if theme == "quad-montage":
        parts.append(fade(f'<rect x="0" y="640" width="52" height="590" fill="{p["accent"]}"/>', base + 0.44, 0.6, static))
        parts.append(fade(halftone_dots(26, 700, 5, 2, 14, 2.2, p["ink"], 0.22), base + 0.5, 0.5, static))
    elif theme == "riso-print":
        parts.append(fade(f'<rect x="112" y="670" width="884" height="176" fill="{p["accent2"]}" opacity="0.20"/>', base + 0.44, 0.6, static))
        parts.append(fade(f'<rect x="128" y="694" width="884" height="176" fill="{p["accent"]}" opacity="0.16"/>', base + 0.48, 0.6, static))
        parts.append(fade(f'<rect x="112" y="984" width="884" height="176" fill="{p["accent"]}" opacity="0.14"/>', base + 0.52, 0.6, static))
        parts.append(fade(f'<rect x="128" y="1008" width="884" height="176" fill="{p["accent2"]}" opacity="0.16"/>', base + 0.56, 0.6, static))
    elif theme == "kern-type":
        parts.append(fade(f'<rect x="172" y="657" width="804" height="6" fill="{p["accent2"]}"/>', base + 0.44, 0.5, static))
    elif theme == "dial-index":
        parts.append(fade(line(172, 674, 976, 674, base + 0.44, static, p["line"], 2), base + 0.44, 0.5, static))
        ticks_top = " ".join(f"M {172 + week * 30} 664 V 680" for week, _ in cal["month_marks"] if week < split)
        ticks_bottom = " ".join(f"M {172 + (week - split) * 30} 980 V 996" for week, _ in cal["month_marks"] if week >= split)
        ticks = ticks_top + (" " + ticks_bottom if ticks_bottom else "")
        parts.append(fade(f'<path d="{ticks}" fill="none" stroke="{p["muted"]}" stroke-width="1.5"/>', base + 0.48, 0.5, static))

    cell, pitch, left = 24, 30, 172
    bands = ((0, split, 704, "H1 / 01—06"), (split, len(weeks), 1020, "H2 / 07—12"))
    for band_index, (start, end, top, band_label) in enumerate(bands):
        parts.append(fade(text(64, top - 52, band_label, 22, ink2, 700, "start", MONO, 0.8), base + 0.5 + band_index * 0.1, 0.46, static))
        for week_index, month in cal["month_marks"]:
            if start <= week_index < end:
                x = left + (week_index - start) * pitch
                parts.append(fade(text(x, top - 20, MONTH_ABBR[month - 1], 20, ink2, 700, "start", MONO, 0.8), base + 0.52 + band_index * 0.1, 0.44, static))
        for row, label in ((1, "MON"), (3, "WED"), (5, "FRI")):
            parts.append(fade(text(left - 16, top + row * pitch + 20, label, 18, ink2, 600, "end", MONO, 0.4), base + 0.54, 0.44, static))
        for chunk_start in range(start, end, 4):
            rects = []
            for week_index in range(chunk_start, min(end, chunk_start + 4)):
                for row, level in weeks[week_index]:
                    fill = colors[level - 1] if level else empty
                    rx = f' rx="{cell_rx}"' if cell_rx else ""
                    rects.append(
                        f'<rect x="{fmt(left + (week_index - start) * pitch)}" y="{fmt(top + row * pitch)}" '
                        f'width="{cell}" height="{cell}"{rx} fill="{fill}"/>'
                    )
            body = "".join(rects)
            if body and not static:
                body = fade(body, base + 0.6 + chunk_start * 0.022, 0.42, static)
            parts.append(body)

    mid_y = 932
    parts.append(fade(line(64, mid_y, 330, mid_y, base + 0.72, static, rule, 1.5, opacity=0.7), base + 0.72, 0.46, static))
    parts.append(fade(line(750, mid_y, 1016, mid_y, base + 0.72, static, rule, 1.5, opacity=0.7), base + 0.72, 0.46, static))
    parts.append(activity_sweep(theme, p, base))
    parts.append(fade(text(540, mid_y + 8, f"{total_days} DAYS / ONE YEAR", 22, ink2, 700, "middle", MONO, 1.0), base + 0.74, 0.46, static))

    peak_color = {
        "xdr-noir": p["accent3"],
        "orvane-swiss": p["accent"],
        "quad-montage": p["ink"],
        "parasol-passing": p["accent"],
        "kern-type": p["accent2"],
        "shutter-spread": p["on_accent"],
        "riso-print": p["accent2"],
        "dial-index": p["accent"],
    }[theme]
    if cal["peak_day"]:
        delta = (cal["peak_day"] - cal["week_start"]).days
        peak_week, peak_row = divmod(delta, 7)
        if peak_week < split:
            px = left + peak_week * pitch
            py = bands[0][2] + peak_row * pitch
        else:
            px = left + (peak_week - split) * pitch
            py = bands[1][2] + peak_row * pitch
        parts.append(fade(f'<rect x="{fmt(px - 4)}" y="{fmt(py - 4)}" width="{cell + 8}" height="{cell + 8}" rx="{cell_rx + 3}" fill="none" stroke="{peak_color}" stroke-width="3"/>', base + 1.26, 0.5, static))
        if theme == "dial-index":
            parts.append(fade(line(px + cell / 2, 678, px + cell / 2, 1216, base + 1.08, static, p["accent"], 2, opacity=0.72), base + 1.08, 0.5, static))

    legend_top = 1342 if theme == "kern-type" else 1302
    parts.append(fade(text(64, legend_top, "HOW TO READ / 读图", 32, accent, 700, "start", MONO, 1.2), base + 1.18, 0.46, static))
    parts.append(heat_legend(64, legend_top + 42, cal, colors=colors, empty=empty, ink=ink2, static=static, begin=base + 0.12, size=24))
    line_one = "颜色越深，当天 Token 消耗越高。" if cal["token_mode"] else "有记录就点亮，没有就保持底色。"
    line_two = "没有记录的日子，保持底色。" if cal["token_mode"] else "未取得逐日 Token，只显示有无记录。"
    parts.append(fade(text(64, legend_top + 90, line_one, 32, ink, 500), base + 1.22, 0.5, static))
    parts.append(fade(text(64, legend_top + 128, line_two, 32, ink2, 400), base + 1.26, 0.5, static))
    parts.append(fade(text(640, legend_top, "PEAK DAY / 最亮的一天", 32, accent, 700, "start", MONO, 1.2), base + 1.18, 0.46, static))
    if cal["peak_day"]:
        peak_date = f"{cal['peak_day'].month} 月 {cal['peak_day'].day} 日"
        peak_detail = f"{cal['peak_sessions']} 次记录"
        if cal["token_mode"]:
            peak_detail += f" · {compact_tokens(cal['peak_tokens'] or 0)} tokens"
        parts.append(fade(text(640, legend_top + 54, peak_date, 38, ink, 700, "start", stat_font, -1), base + 1.22, 0.5, static))
        parts.append(fade(text(642, legend_top + 94, peak_detail, 32, ink2, 500), base + 1.26, 0.5, static))
    else:
        parts.append(fade(text(640, legend_top + 54, "暂无逐日记录", 32, ink, 700, "start", stat_font), base + 1.22, 0.5, static))
        parts.append(fade(text(642, legend_top + 94, "在 snapshot.daily 中补充每日数据", 32, ink2, 500), base + 1.26, 0.5, static))

    closing = {
        "xdr-noir": "一年很长，但每一天都能被看见。",
        "orvane-swiss": "每一天都是一次印刷；有记录，就留下印子。",
        "quad-montage": "格子里是日子，格子外是作品。",
        "parasol-passing": "日子一格一格走过，作品一点一点长出来。",
        "kern-type": "每一天，都是排版里的一格。",
        "shutter-spread": "日子被一页页翻过，也在格子里留下刻度。",
        "riso-print": "每一天，都是一次套印。",
        "dial-index": "日子一格一格落下，像指针走过表盘。",
    }[theme]
    closing_y = 1512 if theme == "kern-type" else 1474
    parts.append(fade(text(64, closing_y, closing, 32, ink, 600, "start", stat_font), base + 1.3, 0.52, static))
    parts.append(page_footer(theme, 7, p, f"{total_days} DAYS / ONE YEAR", "DAILY TRACE / PRESENCE", base, static))
    parts.append(page_spotlight(theme, "activity", base, static))
    return "".join(parts)


def shutter_red_frame(p: dict, base: float, static: bool, left_label: str, right_label: str) -> str:
    parts = [f'<rect width="1080" height="1920" fill="{p["accent"]}"/>']
    slats = []
    for index in range(12):
        x = index * 98 + 10
        slats.append(f'<rect x="{x}" y="0" width="5" height="1920" fill="#000000" opacity="0.13"/>')
    if not static:
        slats = (
            '<g><animateTransform attributeName="transform" type="translate" values="-12 0;12 0;-12 0" '
            f'begin="{fmt(base + 0.3)}s" dur="8s" repeatCount="indefinite"/>' + "".join(slats) + "</g>"
        )
    parts.append("".join(slats))
    parts.append(
        fade(text(58, 52, left_label, 18, p["on_accent"], 700, "start", MONO, 1.3), base + 0.04, 0.42, static)
        + fade(text(1022, 52, right_label, 18, p["on_accent"], 700, "end", MONO, 1.3), base + 0.04, 0.42, static)
        + f'<path d="M 0 80 H 1080" stroke="{p["on_accent"]}" stroke-width="2" opacity="0.34"/>'
    )
    return "".join(parts)


def draw_profile_page(theme: str, data: dict, static: bool, base: float) -> str:
    profile = profile_content(data)
    if not profile:
        return ""
    p = palette(theme, 0)
    name = profile["name"]
    role = profile["role"]
    bio = profile["bio"]
    tags = profile["tags"]
    year = profile["year"]
    agent = profile["agent"]

    if theme == "xdr-noir":
        name_text, name_size = fit_text(name, 136, 900, 62)
        role_text, role_size = fit_text(role, 32, 900, 32)
        bio_lines = excerpt_lines(bio, 54, 2)
        parts = [
            f'<rect width="1080" height="1920" fill="#000000"/>',
            fade(section_tab("PROFILE / 关于我", 64, 86, p["muted"]), base + 0.06, 0.5, static),
            fade(section_tab(year, 1016, 86, p["muted"], MONO, 20, "end"), base + 0.1, 0.5, static),
            fade(text(540, 252, "HELLO, I'M", 22, p["accent"], 700, "middle", MONO, 1.8), base + 0.14, 0.5, static),
            letter_stagger(name_text, 540, 462, name_size, p["ink"], 700, "middle", SANS, -4 if name_size >= 90 else -2, base + 0.22, 0.05, 0.4, static),
            fade(text(540, 560, role_text, role_size, p["ink2"], 600, "middle", SANS, -1), base + 0.62, 0.55, static),
            line(360, 612, 720, 612, base + 0.7, static, p["accent"], 2, opacity=0.8),
        ]
        for index, line_text in enumerate(bio_lines):
            parts.append(fade(text(540, 688 + index * 44, line_text, 32, p["muted"], 400, "middle"), base + 0.8 + index * 0.08, 0.5, static))
        if tags:
            parts.append(focus_chips(80, 820, tags, fill="#141417", stroke="#2A2A2D", color=p["ink2"], max_width=920, center=True, begin=base + 1.0, static=static))
        parts.append(rise(f'<rect x="64" y="952" width="952" height="568" rx="48" fill="{p["panel"]}" stroke="{p["line"]}" stroke-width="2"/>', base + 0.96, 0.78, static, 0, 36))
        spec = (
            text(108, 1012, "SPEC / PROFILE", 18, p["accent"], 700, "start", MONO, 1.3)
            + text(972, 1012, year, 18, p["muted"], 700, "end", MONO, 1.3)
            + text(540, 1278, year, 232, p["ink"], 700, "middle", SANS, -8)
            + text(540, 1338, "YEAR IN REVIEW", 18, p["muted"], 700, "middle", MONO, 1.6)
            + line(108, 1380, 972, 1380, base + 1.28, static, p["line"], 2)
        )
        for x, label, value in ((108, "NAME", name_text), (410, "ROLE", role_text), (712, "AGENT", agent)):
            spec += text(x, 1432, label, 15, p["muted"], 700, "start", MONO, 1.4)
            spec += text(x, 1474, truncate_units(value, 22), 23, p["ink"], 600)
        for x in (388, 690):
            spec += line(x, 1410, x, 1492, base + 1.36, static, p["line"], 1.5)
        parts.append(fade(spec, base + 1.12, 0.55, static))
        parts.append(fade(text(540, 1796, "向下，进入这一年。", 32, p["muted"], 500, "middle"), base + 1.48, 0.52, static))
        return "".join(parts)

    if theme == "orvane-swiss":
        name_text, name_size = fit_text(name, 110, 900, 52)
        role_text, role_size = fit_text(role, 32, 900, 32)
        bio_lines = excerpt_lines(bio, 32, 3)
        monogram = name_text[0].upper() if name_text and ord(name_text[0]) < 128 else (name_text[:1] or "·")
        parts = [
            orvane_background(p, 0),
            fade(text(64, 96, "FIG. 00  /  PROFILE", 22, p["ink"], 700, "start", MONO, 1.5), base + 0.08, 0.5, static),
            line(64, 126, 1016, 126, base + 0.12, static, p["ink"], 2),
            fade(text(64, 198, "你好，我是", 36, p["muted"], 500), base + 0.18, 0.5, static),
            letter_stagger(name_text, 60, 338, name_size, p["ink"], 700, "start", SANS, -2, base + 0.26, 0.05, 0.4, static),
            fade(text(66, 410, role_text, role_size, p["ink2"], 500), base + 0.66, 0.5, static),
            line(64, 474, 1016, 474, base + 0.72, static, p["accent"], 6),
        ]
        parts.append(rise(f'<rect x="680" y="548" width="336" height="560" fill="{p["panel2"]}" stroke="{p["ink"]}" stroke-width="2"/>', base + 0.8, 0.74, static, 0, 30))
        parts.append(fade(text(64, 550, "PLATE NOTE / 关于我", 20, p["accent"], 700, "start", MONO, 1.5), base + 0.86, 0.5, static))
        for index, line_text in enumerate(bio_lines):
            parts.append(fade(text(64, 618 + index * 44, line_text, 32, p["ink"], 500), base + 0.92 + index * 0.06, 0.5, static))
        if tags:
            parts.append(focus_chips(64, 820, tags, fill=p["panel2"], stroke=p["ink"], color=p["ink"], radius=0, max_width=560, begin=base + 1.08, static=static))
        plate = (
            text(708, 592, "WHO / 00", 16, p["muted"], 700, "start", MONO, 1.4)
            + text(848, 862, monogram, 226, p["accent"], 700, "middle", SANS, -6)
            + text(708, 1078, f"{year} / {agent}".upper(), 16, p["ink2"], 700, "start", MONO, 1.1)
        )
        parts.append(fade(plate, base + 1.02, 0.55, static))
        parts.append(fade(text(64, 1300, "PLATE 00 / THE PERSON BEHIND THE YEAR", 20, p["muted"], 700, "start", MONO, 1.3), base + 1.14, 0.5, static))
        parts.append(fade(text(64, 1378, "先认识人，再翻开这一年。", 46, p["ink"], 700), base + 1.2, 0.55, static))
        parts.append(fade(text(64, 1468, f"YEAR {year}  /  AGENT {agent}".upper(), 22, p["ink2"], 600, "start", MONO, 1.2), base + 1.28, 0.5, static))
        parts.append(fade(text(64, 1802, "FIG. 00 — Hello, and welcome to the year.", 20, p["muted"], 600, "start", MONO), base + 1.44, 0.5, static))
        return "".join(parts)

    if theme == "quad-montage":
        cream, ink, sub, orange, dark = p["panel2"], p["ink"], p["ink2"], p["accent"], p["accent2"]
        name_text, name_size = fit_text(name, 132, 620, 56)
        role_text, role_size = fit_text(role, 33, 880, 32)
        bio_lines = excerpt_lines(bio, 44, 2)
        parts = [
            f'<rect width="1080" height="1920" fill="{p["bg"]}"/>',
            f'<rect x="720" y="0" width="360" height="300" fill="{orange}"/>',
            halftone_dots(910, 70, 3, 6, 14, 2.0, ink, 0.2),
            quad_rotated(
                f'<rect x="770" y="122" width="230" height="120" rx="18" fill="{cream}" stroke="{ink}" stroke-width="3"/>'
                + text(885, 170, "PROFILE", 17, orange, 700, "middle", MONO, 1.4)
                + text(885, 216, year, 36, ink, 700, "middle", SANS, -1),
                4,
                885,
                182,
            ),
            fade(text(64, 96, "WHO'S IN THE CUT / 关于我", 20, ink, 700, "start", MONO, 1.3), base + 0.08, 0.5, static),
            rise(text(52, 300, "HELLO,", 118, ink, 700, "start", SANS, -5), base + 0.14, 0.66, static, 0, 30),
            letter_stagger(name_text, 56, 454, name_size, ink, 700, "start", SANS, -3, base + 0.26, 0.05, 0.4, static),
            fade(text(64, 520, role_text, role_size, orange, 600), base + 0.66, 0.5, static),
        ]
        card = quad_rotated(
            f'<rect x="64" y="596" width="900" height="248" rx="24" fill="{dark}"/>'
            + text(98, 654, "INTRO / 关于我", 19, orange, 700, "start", MONO, 1.3)
            + multi_text(98, 712, bio_lines, 32, cream, 500, 1.4),
            -1.2,
            514,
            720,
        )
        parts.append(rise(card, base + 0.8, 0.7, static, 0, 30))
        if tags:
            parts.append(focus_chips(64, 900, tags, fill=cream, stroke=ink, color=ink, radius=6, max_width=952, begin=base + 0.98, static=static))
        parts.append(rise(f'<rect x="0" y="1280" width="1080" height="360" fill="{dark}"/>', base + 1.04, 0.76, static, 0, 30))
        parts.append(fade(text(64, 1428, "把想法剪进现实。", 64, cream, 700, "start", SANS, -2), base + 1.14, 0.54, static))
        parts.append(fade(text(64, 1494, f"PROFILE 00 / ROLL {year}".upper(), 18, orange, 700, "start", MONO, 1.3), base + 1.22, 0.48, static))
        parts.append(fade(text(1016, 1494, "NEXT →", 18, orange, 700, "end", MONO, 1.3), base + 1.26, 0.48, static))
        parts.append(fade(text(64, 1806, f"CUT / PROFILE / {agent}".upper(), 16, sub, 700, "start", MONO, 1.2), base + 1.42, 0.46, static))
        return "".join(parts)

    if theme == "parasol-passing":
        name_text, name_size = fit_text(name, 104, 460, 64)
        role_text, role_size = fit_text(role, 40, 460, 32)
        bio_lines = excerpt_lines(bio, 22, 3)
        active_days = data.get("totals", {}).get("active_days", 0)
        parts = [parasol_background(p, 1, base, static)]
        parts.append(
            fade(
                '<ellipse cx="840" cy="596" rx="122" ry="24" fill="#8F4A33" opacity="0.13"/>',
                base + 0.18,
                0.48,
                static,
            )
        )
        parts.append(cutout_image("cutouts/parasol-walker.png", 648, 54, 358, 537, base + 0.22, static, rotate=1, settle=True))
        parts.append(rise(f'<rect x="64" y="64" width="570" height="340" rx="20" fill="{p["panel2"]}" stroke="{p["line"]}" stroke-width="2"/>', base + 0.12, 0.72, static, 0, 34))
        parts.append(parasol_tape(90, 52, 128, -4))
        parts.append(fade(text(98, 122, "FIELD NOTES / PROFILE", 32, p["accent4"], 700, "start", MONO, 1.1), base + 0.26, 0.48, static))
        parts.append(fade(text(98, 198, "你好，我是", 36, p["ink2"], 500, "start", SERIF), base + 0.3, 0.5, static))
        parts.append(letter_stagger(name_text, 96, 306, name_size, p["ink"], 700, "start", SERIF, -2, base + 0.34, 0.05, 0.4, static))
        parts.append(fade(text(98, 366, role_text, role_size, p["ink2"], 500, "start", SERIF), base + 0.72, 0.5, static))
        parts.append(rise(f'<rect x="64" y="452" width="540" height="356" rx="18" fill="{p["panel2"]}" stroke="{p["line"]}" stroke-width="2"/>', base + 0.78, 0.74, static, 0, 32))
        parts.append(parasol_tape(524, 440, 96, 5))
        parts.append(fade(text(100, 514, "关于我 / ABOUT", 32, p["accent4"], 700, "start", MONO, 1.1), base + 0.88, 0.48, static))
        for index, line_text in enumerate(bio_lines):
            parts.append(fade(text(100, 586 + index * 52, line_text, 34, p["ink"], 500, "start", SERIF), base + 0.94 + index * 0.06, 0.5, static))
        if tags:
            parts.append(focus_chips(100, 684, tags, fill=p["panel"], stroke=p["line"], color=p["ink2"], font=SERIF, size=32, height=48, radius=18, max_width=468, begin=base + 1.1, static=static))
        parts.append(fade(text(100, 776, f"YEAR {year} / {agent.upper()}", 32, p["ink2"], 700, "start", MONO, 0.6), base + 1.04, 0.48, static))
        parts.append(cutout_image("cutouts/parasol-stamp.png", 882, 384, 138, 138, base + 0.9, static, rotate=7, settle=True))
        parts.append(rise(f'<rect x="64" y="866" width="952" height="286" rx="20" fill="{p["panel2"]}" stroke="{p["line"]}" stroke-width="2"/>', base + 0.94, 0.72, static, 0, 32))
        parts.append(parasol_tape(92, 854, 118, -4))
        parts.append(fade(text(100, 928, "PASSING NOTE / 2026", 32, p["accent4"], 700, "start", MONO, 1.0), base + 1.02, 0.48, static))
        parts.append(fade(text(98, 1064, str(active_days), 112, p["ink"], 700, "start", SERIF, -4), base + 1.08, 0.52, static))
        parts.append(fade(text(252, 1054, "个活跃日", 34, p["accent4"], 700, "start", SERIF), base + 1.12, 0.5, static))
        phrase_lines = excerpt_lines(f"和 {agent} 一起，穿过一组持续生长的工作。", 30, 2)
        parts.append(fade(multi_text(446, 1014, phrase_lines, 32, p["ink2"], 500, 1.38), base + 1.14, 0.52, static))
        parts.append(rise(f'<rect x="64" y="1242" width="952" height="332" rx="20" fill="{p["panel2"]}" stroke="{p["line"]}" stroke-width="2"/>', base + 1.12, 0.72, static, 0, 32))
        parts.append(parasol_tape(92, 1230, 132, -4))
        parts.append(fade(text(100, 1308, "KEEP WALKING / 继续向前", 32, p["accent4"], 700, "start", MONO, 1.0), base + 1.22, 0.48, static))
        parts.append(letter_stagger("把想法做成作品。", 94, 1430, 62, p["ink"], 700, "start", SERIF, -2, base + 1.26, 0.045, 0.34, static))
        parts.append(fade(text(100, 1512, "2026 → 2027  /  PROFILE / PARASOL PASSING", 32, p["ink2"], 700, "start", MONO, 0.8), base + 1.38, 0.48, static))
        parts.append(fade(text(540, 1832, "PROFILE / PARASOL PASSING", 32, p["ink"], 700, "middle", MONO, 0.8), base + 1.44, 0.48, static))
        return "".join(parts)

    if theme == "kern-type":
        name_text, name_size = fit_text(name, 160, 920 / 0.72, 60)
        role_text, role_size = fit_text(role, 32, 900, 32)
        bio_lines = excerpt_lines(bio, 48, 3)
        parts = [
            kern_background(p, 0, base, static),
            fade(text(72, 122, "PROFILE / 你好", 22, p["accent2"], 700, "start", MONO, 1.4), base + 0.08, 0.48, static),
            rise(kern_text(28, 430, "HELLO,", 200, p["ink"], 800, 0.72, "start", -6), base + 0.14, 0.72, static, 0, 34),
            letter_stagger(name_text, 52, 668, name_size, p["accent2"], 800, "start", SANS, -4, base + 0.32, 0.045, 0.36, static, 0.72),
            fade(text(58, 736, role_text, role_size, p["ink2"], 500), base + 0.68, 0.5, static),
        ]
        for index, line_text in enumerate(bio_lines):
            parts.append(fade(text(58, 814 + index * 44, line_text, 32, p["ink2"], 400), base + 0.76 + index * 0.06, 0.5, static))
        if tags:
            parts.append(focus_chips(58, 1000, tags, fill="#0F0F10", stroke=p["accent2"], color=p["ink"], radius=0, max_width=920, begin=base + 0.96, static=static))
        parts.append(fade(text(1016, 1400, "PROFILE / 00", 22, p["muted"], 700, "end", MONO, 1.4), base + 1.1, 0.48, static))
        parts.append(fade(kern_text(56, 1768, year, 190, p["accent2"], 800, 0.72), base + 1.16, 0.56, static))
        parts.append(fade(text(1016, 1712, "YEAR IN TYPE", 22, "#F7F7EF", 700, "end", MONO, 1.4), base + 1.24, 0.46, static))
        parts.append(fade(text(56, 1830, f"AI × WORK / {agent}".upper(), 18, "#F7F7EF", 700, "start", MONO, 1.2), base + 1.32, 0.46, static))
        return "".join(parts)

    if theme == "shutter-spread":
        cream = p["on_accent"]
        name_text, name_size = fit_text(name, 104, 900, 54)
        role_text, role_size = fit_text(role, 32, 900, 32)
        bio_lines = excerpt_lines(bio, 46, 3)
        parts = [
            shutter_red_frame(p, base, static, f"CODEX ANNUAL / {year}", "PROFILE / 00"),
            fade(text(64, 146, "CHAPTER 00 / PROFILE", 20, cream, 700, "start", MONO, 1.4), base + 0.14, 0.48, static),
            fade(text(66, 198, "先认识一下，这一年的作者。", 32, "#FFE0D6", 500), base + 0.3, 0.5, static),
            fade(text(62, 330, "你好，我是", 54, cream, 700, "start", SANS, -1), base + 0.2, 0.55, static),
            letter_stagger(name_text, 60, 484, name_size, cream, 700, "start", SANS, -4, base + 0.3, 0.05, 0.4, static),
            fade(text(64, 552, role_text, role_size, "#FFE0D6", 500), base + 0.66, 0.5, static),
            rise(f'<rect x="64" y="640" width="952" height="580" fill="{p["panel2"]}" stroke="{p["ink"]}" stroke-width="3"/>', base + 0.62, 0.76, static, 0, 34),
            fade(text(104, 702, "ABOUT / 关于我", 19, p["accent"], 700, "start", MONO, 1.4), base + 0.84, 0.48, static),
        ]
        for index, line_text in enumerate(bio_lines):
            parts.append(fade(text(104, 782 + index * 46, line_text, 32, p["ink2"], 500), base + 0.9 + index * 0.06, 0.5, static))
        if tags:
            parts.append(focus_chips(104, 960, tags, fill=p["accent"], stroke=None, color=cream, radius=0, max_width=872, begin=base + 1.04, static=static))
        parts.append(fade(text(104, 1176, year, 96, p["accent"], 700, "start", SANS, -4), base + 1.12, 0.54, static))
        parts.append(fade(text(976, 1160, "PAGE 00 / THE AUTHOR", 18, p["ink2"], 700, "end", MONO, 1.2), base + 1.18, 0.48, static))
        parts.append(fade(text(64, 1330, "先认识人，再翻开一年。", 38, cream, 700), base + 1.22, 0.52, static))
        parts.append(rise(quad_rotated(f'<rect x="64" y="1400" width="400" height="84" fill="{p["panel2"]}"/>' + text(88, 1454, "TURN THE PAGE →", 24, p["ink"], 700, "start", MONO, 1.2), -2, 264, 1442), base + 1.3, 0.7, static, 0, 26))
        parts.append(fade(text(64, 1806, "PROFILE / EVERY YEAR HAS AN AUTHOR", 18, "#FFE0D6", 700, "start", MONO, 1.2), base + 1.42, 0.46, static))
        return "".join(parts)

    if theme == "riso-print":
        name_text, name_size = fit_text(name, 140, 1040, 58)
        role_text, role_size = fit_text(role, 32, 900, 32)
        bio_lines = excerpt_lines(bio, 46, 3)
        parts = [
            f'<rect width="1080" height="1920" fill="{p["bg"]}"/>',
            halftone_dots(760, 70, 4, 12, 14, 2.0, p["accent"], 0.18),
            combined_lines([(64, 122, 1016, 122), (64, 1794, 1016, 1794)], p["line"], 2, 0.86),
            fade(text(64, 84, "TWO-COLOUR PRESS / CODEX 2026", 19, p["ink"], 700, "start", MONO, 1.2), base + 0.04, 0.42, static),
            fade(text(1016, 84, "PROFILE / 00", 19, p["muted"], 700, "end", MONO, 1.2), base + 0.04, 0.42, static),
            fade(text(64, 156, "ABOUT THE MAKER / 关于我", 20, p["accent2"], 800, "start", MONO, 1.3), base + 0.08, 0.48, static),
            rise(riso_text(54, 310, "HELLO,", 138, p["ink"], p["accent"], p["accent2"], 800, "start", -6, 0.86), base + 0.14, 0.72, static, 0, 34),
            rise(riso_text(54, 486, name_text, name_size, p["ink"], p["accent"], p["accent2"], 800, "start", -4, 0.86), base + 0.28, 0.72, static, 0, 34),
            fade(text(64, 560, role_text, role_size, p["ink2"], 500), base + 0.64, 0.5, static),
            rise(f'<rect x="64" y="640" width="952" height="420" fill="{p["accent2"]}"/>', base + 0.7, 0.76, static, 0, 32),
            fade(text(100, 700, "ABOUT / 关于我", 18, p["bg"], 700, "start", MONO, 1.4), base + 0.88, 0.46, static),
        ]
        for index, line_text in enumerate(bio_lines):
            parts.append(fade(text(100, 772 + index * 46, line_text, 32, p["bg"], 500), base + 0.92 + index * 0.06, 0.5, static))
        if tags:
            parts.append(focus_chips(100, 952, tags, fill=p["bg"], stroke=None, color=p["ink"], radius=0, max_width=872, begin=base + 1.06, static=static))
        parts.append(fade(text(64, 1196, "ONE PERSON / ONE YEAR", 20, p["muted"], 700, "start", MONO, 1.3), base + 1.12, 0.48, static))
        parts.append(fade(text(64, 1258, "两块油墨，一个人，一整年。", 36, p["ink"], 800), base + 1.18, 0.52, static))
        parts.append(riso_stamp(p, 850, 1220, 104, base + 1.16, static, year))
        parts.append(fade(text(64, 1480, "记录留下颜色，也留下作者。", 32, p["ink2"], 600), base + 1.3, 0.5, static))
        parts.append(fade(text(64, 1838, f"PROFILE / ONE YEAR IN PRINT / {year}".upper(), 19, p["muted"], 700, "start", MONO, 1.1), base + 1.42, 0.46, static))
        return "".join(parts)

    if theme == "dial-index":
        name_text, name_size = fit_text(name, 112, 900, 54)
        role_text, role_size = fit_text(role, 32, 900, 32)
        bio_lines = excerpt_lines(bio, 48, 2)
        parts = [
            f'<rect width="1080" height="1920" fill="{p["bg"]}"/>',
            fade(text(64, 92, "00 / DIAL INDEX", 20, p["muted"], 700, "start", MONO, 1.4), base + 0.06, 0.46, static),
            fade(text(1016, 92, f"PROFILE / {year}", 20, p["muted"], 700, "end", MONO, 1.4), base + 0.1, 0.46, static),
            cutout_image("cutouts/dial-index.png", 64, 130, 110, 31, base + 0.14, static, motion="fade", opacity=0.9),
            fade(text(64, 272, "你好，我是", 58, p["ink2"], 500), base + 0.18, 0.5, static),
            letter_stagger(name_text, 62, 424, name_size, p["ink"], 700, "start", SANS, -3, base + 0.26, 0.05, 0.4, static),
            fade(text(64, 490, role_text, role_size, p["muted"], 500), base + 0.64, 0.5, static),
        ]
        ring = [f'<circle cx="540" cy="858" r="206" fill="none" stroke="{p["line"]}" stroke-width="44"/>',
                f'<circle cx="540" cy="858" r="238" fill="none" stroke="{p["line"]}" stroke-width="2"/>']
        for index in range(12):
            radians = math.radians(index * 30 - 90)
            x1 = 540 + 222 * math.cos(radians)
            y1 = 858 + 222 * math.sin(radians)
            x2 = 540 + 240 * math.cos(radians)
            y2 = 858 + 240 * math.sin(radians)
            ring.append(f'<path d="M {fmt(x1)} {fmt(y1)} L {fmt(x2)} {fmt(y2)}" stroke="{p["ink"]}" stroke-width="{6 if index % 3 == 0 else 2}" opacity="0.7"/>')
        ring.append(text(540, 862, year, 118, p["ink"], 700, "middle", SANS, -5))
        ring.append(text(540, 916, "YEAR IN NUMBERS", 17, p["muted"], 700, "middle", MONO, 1.4))
        parts.append(fade("".join(ring), base + 0.78, 0.6, static))
        for index, line_text in enumerate(bio_lines):
            parts.append(fade(text(540, 1218 + index * 46, line_text, 32, p["ink2"], 500, "middle"), base + 0.96 + index * 0.07, 0.5, static))
        rows = [("NAME", name_text), ("ROLE", role_text), ("FOCUS", " · ".join(tags) if tags else "AI 协作"), ("AGENT", agent)]
        for index, (label, value) in enumerate(rows):
            y = 1376 + index * 88
            parts.append(line(64, y - 48, 1016, y - 48, base + 1.06 + index * 0.06, static, p["line"], 2))
            parts.append(fade(text(64, y, label, 20, p["muted"], 700, "start", MONO, 1.4), base + 1.08 + index * 0.06, 0.46, static))
            parts.append(fade(text(1016, y, truncate_units(value, 42), 32, p["ink"], 600, "end"), base + 1.12 + index * 0.06, 0.46, static))
        parts.append(fade(text(540, 1802, "PROFILE / EVERY NUMBER HAS A SCALE", 19, p["muted"], 700, "middle", MONO, 1.2), base + 1.42, 0.46, static))
        return "".join(parts)

    raise ValueError(f"Unknown theme for profile page: {theme}")


def draw_outlook_page(theme: str, data: dict, static: bool, base: float) -> str:
    o = outlook_content(data)
    p = palette(theme, 9)
    title = o["title"]
    lead = o["lead"]
    points = o["points"]
    year = o["year"]
    next_year = o["next_year"]

    if theme == "xdr-noir":
        title_text, title_size = fit_text(title, 92, 900, 50)
        lead_lines = excerpt_lines(lead, 54, 2)
        parts = [
            f'<rect width="1080" height="1920" fill="#000000"/>',
            fade(section_tab("OUTLOOK / 对 AI 的展望", 64, 86, p["muted"]), base + 0.06, 0.5, static),
            fade(section_tab(next_year, 1016, 86, p["muted"], MONO, 20, "end"), base + 0.1, 0.5, static),
            fade(text(64, 158, "NEXT / 明天见", 21, p["accent"], 700, "start", MONO, 1.4), base + 0.12, 0.5, static),
            letter_stagger(title_text, 62, 292, title_size, p["ink"], 700, "start", SANS, -3, base + 0.18, 0.05, 0.4, static),
        ]
        for index, line_text in enumerate(lead_lines):
            parts.append(fade(text(66, 360 + index * 44, line_text, 32, p["muted"], 400), base + 0.56 + index * 0.07, 0.5, static))
        for index, (point_title, point_text) in enumerate(points):
            y = 512 + index * 214
            card = (
                f'<rect x="64" y="{y}" width="952" height="184" rx="32" fill="{p["panel"]}" stroke="{p["line"]}" stroke-width="2"/>'
                + text(106, y + 58, f"0{index + 1}", 20, p["accent"], 700, "start", MONO, 1.3)
                + text(106, y + 114, truncate_units(point_title, 26), 36, p["ink"], 700)
                + text(106, y + 158, truncate_units(point_text, 46), 32, p["ink2"], 400)
            )
            parts.append(rise(card, base + 0.66 + index * 0.12, 0.7, static, 0, 30))
        parts.append(fade(text(540, 1352, "SEE YOU IN " + next_year, 24, p["muted"], 700, "middle", MONO, 1.4), base + 1.06, 0.48, static))
        see_text, see_size = fit_text(o["see_you"], 150, 900, 72)
        parts.append(letter_stagger(see_text, 540, 1544, see_size, p["ink"], 700, "middle", SANS, -5, base + 1.12, 0.07, 0.42, static))
        parts.append(line(424, 1610, 656, 1610, base + 1.36, static, p["accent"], 3, opacity=0.9))
        parts.append(fade(text(540, 1686, truncate_units(o["closing"], 28), 32, p["ink2"], 500, "middle"), base + 1.34, 0.52, static))
        parts.append(fade(text(540, 1804, "OUTLOOK / ONE YEAR AHEAD", 18, p["muted"], 600, "middle", MONO, 1.3), base + 1.46, 0.5, static))
        return "".join(parts)

    if theme == "orvane-swiss":
        title_text, title_size = fit_text(title, 92, 900, 48)
        lead_lines = excerpt_lines(lead, 54, 2)
        parts = [
            orvane_background(p, 9),
            fade(text(64, 96, "FIG. 09  /  OUTLOOK", 22, p["ink"], 700, "start", MONO, 1.5), base + 0.08, 0.5, static),
            line(64, 126, 1016, 126, base + 0.12, static, p["ink"], 2),
            letter_stagger(title_text, 60, 262, title_size, p["ink"], 700, "start", SANS, -3, base + 0.18, 0.05, 0.4, static),
        ]
        for index, line_text in enumerate(lead_lines):
            parts.append(fade(text(66, 330 + index * 44, line_text, 32, p["muted"], 400), base + 0.56 + index * 0.07, 0.5, static))
        for index, (point_title, point_text) in enumerate(points):
            y = 486 + index * 224
            row = (
                line(64, y, 1016, y, base + 0.74 + index * 0.1, static, p["ink"], 2)
                + text(60, y + 118, f"0{index + 1}", 74, p["accent"], 700, "start", MONO, -2)
                + text(214, y + 78, truncate_units(point_title, 24), 40, p["ink"], 700)
                + text(216, y + 134, truncate_units(point_text, 46), 32, p["ink2"], 400)
            )
            parts.append(fade(row, base + 0.74 + index * 0.1, 0.52, static))
        see_text, see_size = fit_text(o["see_you"], 168, 900, 76)
        parts.append(letter_stagger(see_text, 60, 1360, see_size, p["accent"], 700, "start", SANS, -4, base + 1.14, 0.07, 0.42, static))
        parts.append(fade(text(64, 1446, truncate_units(o["closing"], 26), 40, p["ink"], 700), base + 1.36, 0.52, static))
        parts.append(line(64, 1506, 1016, 1506, base + 1.4, static, p["ink"], 2))
        parts.append(fade(text(64, 1566, "END MATTER / SEE YOU NEXT YEAR", 24, p["muted"], 700, "start", MONO, 1.1), base + 1.42, 0.48, static))
        parts.append(fade(text(64, 1802, "FIG. 09 — The year ahead.", 24, p["muted"], 600, "start", MONO), base + 1.48, 0.5, static))
        return "".join(parts)

    if theme == "quad-montage":
        cream, ink, sub, orange, dark = p["panel2"], p["ink"], p["ink2"], p["accent"], p["accent2"]
        title_text, title_size = fit_text(title, 96, 900, 50)
        lead_text, lead_size = fit_text(lead, 32, 880, 24)
        specs = [
            (orange, ink, "#5E3424", None, -0.8),
            (dark, cream, "#C6B9AC", None, 0.8),
            (cream, ink, sub, ink, -0.6),
        ]
        parts = [
            f'<rect width="1080" height="1920" fill="{p["bg"]}"/>',
            fade(text(64, 152, "FINAL CUT / 对 AI 的展望", 20, orange, 700, "start", MONO, 1.3), base + 0.08, 0.48, static),
            letter_stagger(title_text, 58, 292, title_size, ink, 700, "start", SANS, -3, base + 0.14, 0.05, 0.4, static),
            fade(text(64, 352, lead_text, lead_size, sub, 500), base + 0.52, 0.52, static),
        ]
        for index, ((point_title, point_text), spec) in enumerate(zip(points, specs)):
            y = 432 + index * 258
            bg, fg, card_sub, border, rotate = spec
            body = (
                f'<rect x="64" y="{y}" width="952" height="218" rx="24" fill="{bg}"'
                + (f' stroke="{border}" stroke-width="4"' if border else "")
                + "/>"
                + text(98, y + 58, f"0{index + 1} / NEXT", 19, fg if index != 2 else orange, 700, "start", MONO, 1.3)
                + text(98, y + 122, truncate_units(point_title, 24), 40, fg, 700)
                + text(98, y + 176, truncate_units(point_text, 44), 32, card_sub, 500)
            )
            parts.append(rise(quad_rotated(body, rotate, 540, y + 109), base + 0.58 + index * 0.1, 0.7, static, 0, 30))
        parts.append(rise(f'<rect x="0" y="1240" width="1080" height="480" fill="{dark}"/>', base + 0.96, 0.76, static, 0, 30))
        parts.append(fade(text(64, 1326, "SEE YOU NEXT YEAR", 18, orange, 700, "start", MONO, 1.4), base + 1.06, 0.48, static))
        see_text, see_size = fit_text(o["see_you"], 176, 880, 76)
        parts.append(letter_stagger(see_text, 58, 1546, see_size, cream, 700, "start", SANS, -5, base + 1.12, 0.07, 0.42, static))
        parts.append(fade(f'<rect x="64" y="1598" width="180" height="12" fill="{orange}"/>', base + 1.32, 0.5, static))
        parts.append(fade(text(64, 1684, truncate_units(o["closing"], 30), 32, "#C6B9AC", 500), base + 1.36, 0.52, static))
        parts.append(fade(text(1016, 1810, "CUT / NEXT / SEE YOU", 16, sub, 700, "end", MONO, 1.2), base + 1.46, 0.46, static))
        return "".join(parts)

    if theme == "parasol-passing":
        title_text, title_size = fit_text(title, 82, 686, 52)
        lead_lines = excerpt_lines(lead, 18, 2)
        parts = [
            parasol_background(p, 9, base, static),
            rise(f'<rect x="64" y="56" width="706" height="338" rx="20" fill="{p["panel2"]}" stroke="{p["line"]}" stroke-width="2"/>', base + 0.12, 0.72, static, 0, 34),
            parasol_tape(92, 44, 128, -4),
            parasol_tape(590, 44, 116, 4),
            fade(text(98, 124, "OUTLOOK / 对 AI 的展望", 32, p["accent4"], 700, "start", MONO, 1.0), base + 0.28, 0.48, static),
            letter_stagger(title_text, 94, 228, title_size, p["ink"], 700, "start", SERIF, -2, base + 0.34, 0.05, 0.4, static),
            fade(multi_text(98, 288, lead_lines, 34, p["ink2"], 400, 1.35), base + 0.7, 0.5, static),
            fade(
                '<path d="M 836 76 V 250 M 900 66 V 286 M 964 82 V 236" stroke="#B98A64" stroke-width="3" opacity="0.48"/>'
                + "".join(
                    parasol_leaf(x, y, size, color, rotate, 0.88)
                    for x, y, size, color, rotate in (
                        (836, 252, 46, p["accent"], -24),
                        (900, 288, 40, p["accent2"], 12),
                        (964, 238, 44, p["accent4"], 26),
                    )
                ),
                base + 0.52,
                0.5,
                static,
            ),
        ]
        parts.append(
            fade(
                '<path d="M 168 428 C 82 626 206 770 144 1008 C 110 1138 190 1214 292 1264" '
                'fill="none" stroke="#B98A64" stroke-width="4" stroke-dasharray="5 16" stroke-linecap="round" opacity="0.54"/>',
                base + 0.52,
                0.48,
                static,
            )
        )
        point_positions = [(80, 432), (144, 704), (204, 976)]
        for index, ((point_title, point_text), (x, y)) in enumerate(zip(points, point_positions)):
            body_lines = excerpt_lines(point_text, 24, 2)
            card = (
                f'<rect x="{x + 8}" y="{y + 10}" width="760" height="226" rx="20" fill="{p["accent"]}" opacity="0.18"/>'
                + f'<rect x="{x}" y="{y}" width="760" height="226" rx="20" fill="{p["panel2"]}" stroke="{p["line"]}" stroke-width="2"/>'
                + f'<path d="M {x + 66} {y} V {y + 226}" stroke="{p["line"]}" stroke-width="2" stroke-dasharray="4 10"/>'
                + f'<circle cx="{x + 66}" cy="{y}" r="14" fill="{p["bg"]}"/><circle cx="{x + 66}" cy="{y + 226}" r="14" fill="{p["bg"]}"/>'
                + text(x + 24, y + 68, f"0{index + 1}", 42, p["accent"], 700, "start", MONO, 0.4)
                + text(x + 96, y + 76, truncate_units(point_title, 14), 44, p["ink"], 700, "start", SERIF)
                + multi_text(x + 96, y + 136, body_lines, 34, p["ink2"], 400, 1.32)
                + parasol_leaf(x + 728, y + 42 + index * 14, 28, [p["accent"], p["accent2"], p["accent4"]][index], -24 + index * 18, 0.82)
            )
            parts.append(rise(quad_rotated(card, (-1.2, 0.8, -0.8)[index], x + 380, y + 113), base + 0.58 + index * 0.1, 0.7, static, 0, 28))
        parts.append(parasol_light_band(1220, base, static, delay=0.12, reverse=True))
        parts.append(rise(f'<rect x="64" y="1256" width="952" height="432" rx="22" fill="{p["panel2"]}" stroke="{p["line"]}" stroke-width="2"/>', base + 0.94, 0.72, static, 0, 30))
        parts.append(parasol_tape(92, 1244, 132, -4))
        parts.append(parasol_tape(900, 1244, 88, 5))
        parts.append(fade(text(100, 1326, f"THE NEXT CROSSING / {next_year}", 32, p["accent4"], 700, "start", MONO, 0.8), base + 1.04, 0.48, static))
        parts.append(
            rise(
                f'<rect x="168" y="1372" width="9" height="230" rx="4.5" fill="{p["accent4"]}" opacity="0.54"/>'
                f'<polygon points="98,1414 252,1402 274,1442 118,1454" fill="{p["panel"]}" stroke="{p["line"]}" stroke-width="2"/>'
                f'<polygon points="150,1478 238,1472 250,1512 160,1518" fill="{p["accent3"]}" opacity="0.72"/>'
                + parasol_leaf(122, 1604, 40, p["accent2"], -36, 0.86),
                base + 1.02,
                0.7,
                static,
                0,
                24,
            )
        )
        see_text, see_size = fit_text(o["see_you"], 116, 500, 78)
        parts.append(letter_stagger(see_text, 308, 1482, see_size, p["ink"], 700, "start", SERIF, -3, base + 1.1, 0.07, 0.42, static))
        closing_lines = excerpt_lines(o["closing"], 11, 2)
        parts.append(fade(multi_text(314, 1542, closing_lines, 36, p["ink2"], 500, 1.32), base + 1.34, 0.5, static))
        parts.append(parasol_asset_motion("parasol-plane.png", 760, 1292, 220, 101, base + 1.16, static, rotate=-4, mode="float"))
        parts.append(
            rise(
                f'<rect x="744" y="1584" width="242" height="128" rx="18" fill="{p["panel"]}" stroke="{p["line"]}" stroke-width="2"/>'
                f'<circle cx="744" cy="1648" r="12" fill="{p["bg"]}"/><circle cx="986" cy="1648" r="12" fill="{p["bg"]}"/>',
                base + 1.2,
                0.68,
                static,
                0,
                24,
            )
        )
        parts.append(fade(text(865, 1658, f"{year} → {next_year}", 34, p["accent4"], 700, "middle", MONO, 0.6), base + 1.28, 0.5, static))
        parts.append(fade(text(540, 1844, f"{year}  →  {next_year}  /  KEEP WALKING", 32, p["ink"], 700, "middle", MONO, 0.8), base + 1.46, 0.5, static))
        return "".join(parts)

    if theme == "kern-type":
        title_text, title_size = fit_text(title, 50, 900, 26)
        lead_text = truncate_units(lead, 46)
        parts = [
            kern_background(p, 8, base, static),
            fade(text(72, 132, "OUTLOOK / 对 AI 的展望", 22, p["accent2"], 700, "start", MONO, 1.4), base + 0.08, 0.48, static),
            rise(kern_text(48, 392, "NEXT", 230, p["ink"], 800, 0.70, "start", -6), base + 0.14, 0.72, static, 0, 34),
            fade(text(56, 462, title_text, title_size, p["ink"], 700), base + 0.56, 0.5, static),
            fade(text(58, 514, lead_text, 32, p["ink2"], 400), base + 0.64, 0.5, static),
        ]
        for index, (point_title, point_text) in enumerate(points):
            y = 612 + index * 200
            row = (
                text(58, y + 10, f"0{index + 1}", 26, p["accent2"], 700, "start", MONO, 1.2)
                + text(120, y + 8, truncate_units(point_title, 24), 44, p["ink"], 700)
                + text(120, y + 58, truncate_units(point_text, 44), 32, p["muted"], 400)
                + line(58, y + 94, 1016, y + 94, base + 0.82 + index * 0.1, static, p["line"], 2)
            )
            parts.append(fade(row, base + 0.78 + index * 0.1, 0.5, static))
        parts.append(fade(text(56, 1386, truncate_units(o["closing"], 28), 36, "#F7F7EF", 700), base + 1.06, 0.5, static))
        see_text, see_size = fit_text(o["see_you"], 170, 900 / 0.78, 70)
        parts.append(letter_stagger(see_text, 52, 1718, see_size, p["accent2"], 800, "start", SANS, -4, base + 1.12, 0.07, 0.4, static, 0.78))
        parts.append(fade(text(1016, 1712, "SEE YOU NEXT YEAR", 20, "#F7F7EF", 700, "end", MONO, 1.3), base + 1.34, 0.46, static))
        parts.append(fade(text(56, 1820, f"END / NOT END / {next_year}", 18, "#F7F7EF", 700, "start", MONO, 1.2), base + 1.42, 0.46, static))
        return "".join(parts)

    if theme == "shutter-spread":
        cream = p["on_accent"]
        title_text, title_size = fit_text(title, 88, 900, 48)
        lead_text = truncate_units(lead, 46)
        parts = [
            shutter_red_frame(p, base, static, f"CODEX ANNUAL / {year}", "OUTLOOK / 10"),
            fade(text(64, 146, "CHAPTER 09 / OUTLOOK", 20, cream, 700, "start", MONO, 1.4), base + 0.14, 0.48, static),
            fade(text(66, 198, "下一章，写给 AI，也写给明年。", 32, "#FFE0D6", 500), base + 0.3, 0.5, static),
            letter_stagger(title_text, 62, 302, title_size, cream, 700, "start", SANS, -3, base + 0.22, 0.05, 0.4, static),
            fade(text(64, 362, lead_text, 32, "#FFE0D6", 400), base + 0.58, 0.5, static),
        ]
        for index, (point_title, point_text) in enumerate(points):
            y = 420 + index * 226
            card = (
                f'<rect x="64" y="{y}" width="952" height="190" fill="{p["panel2"]}" stroke="{p["ink"]}" stroke-width="3"/>'
                + text(104, y + 54, f"0{index + 1}", 18, p["accent"], 700, "start", MONO, 1.3)
                + text(104, y + 112, truncate_units(point_title, 24), 36, p["ink"], 700)
                + text(104, y + 160, truncate_units(point_text, 44), 32, p["ink2"], 400)
            )
            parts.append(rise(card, base + 0.56 + index * 0.1, 0.7, static, 0, 30))
        parts.append(fade(text(64, 1372, "SEE YOU NEXT YEAR", 20, "#FFE0D6", 700, "start", MONO, 1.4), base + 0.94, 0.48, static))
        see_text, see_size = fit_text(o["see_you"], 170, 900, 74)
        parts.append(letter_stagger(see_text, 60, 1526, see_size, cream, 700, "start", SANS, -5, base + 1.0, 0.07, 0.42, static))
        parts.append(fade(text(64, 1602, truncate_units(o["closing"], 32), 32, "#FFE0D6", 500), base + 1.28, 0.52, static))
        parts.append(fade(text(64, 1806, "OUTLOOK / TURN THE PAGE INTO NEXT YEAR", 18, "#FFE0D6", 700, "start", MONO, 1.2), base + 1.42, 0.46, static))
        return "".join(parts)

    if theme == "riso-print":
        title_text, title_size = fit_text(title, 44, 900, 24)
        lead_lines = excerpt_lines(lead, 54, 2)
        specs = [p["accent2"], p["accent"], p["accent2"]]
        parts = [
            f'<rect width="1080" height="1920" fill="{p["bg"]}"/>',
            halftone_dots(760, 70, 4, 12, 14, 2.0, p["accent"], 0.18),
            combined_lines([(64, 122, 1016, 122), (64, 1794, 1016, 1794)], p["line"], 2, 0.86),
            fade(text(64, 84, "TWO-COLOUR PRESS / CODEX 2026", 19, p["ink"], 700, "start", MONO, 1.2), base + 0.04, 0.42, static),
            fade(text(1016, 84, "OUTLOOK / 10", 19, p["muted"], 700, "end", MONO, 1.2), base + 0.04, 0.42, static),
            fade(text(64, 156, "NEXT ISSUE / 对 AI 的展望", 20, p["accent2"], 800, "start", MONO, 1.3), base + 0.08, 0.48, static),
            rise(riso_text(54, 292, "NEXT ISSUE.", 124, p["ink"], p["accent"], p["accent2"], 800, "start", -6, 0.8), base + 0.14, 0.72, static, 0, 34),
            fade(text(64, 372, title_text, title_size, p["ink"], 800), base + 0.56, 0.5, static),
        ]
        for index, line_text in enumerate(lead_lines):
            parts.append(fade(text(64, 428 + index * 44, line_text, 32, p["ink2"], 500), base + 0.62 + index * 0.06, 0.5, static))
        for index, (point_title, point_text) in enumerate(points):
            y = 536 + index * 258
            color = specs[index]
            body = (
                f'<rect x="{76 + 12}" y="{y + 12}" width="952" height="218" fill="{color}" opacity="0.92"/>'
                + f'<rect x="76" y="{y}" width="952" height="218" fill="{p["panel2"]}" stroke="{p["ink"]}" stroke-width="3"/>'
                + f'<rect x="76" y="{y}" width="14" height="218" fill="{color}"/>'
                + text(120, y + 56, f"0{index + 1}", 20, color if color != p["accent2"] else p["accent2"], 800, "start", MONO, 1.3)
                + text(120, y + 114, truncate_units(point_title, 24), 36, p["ink"], 800)
                + text(120, y + 164, truncate_units(point_text, 44), 32, p["ink2"], 500)
            )
            parts.append(rise(body, base + 0.58 + index * 0.1, 0.7, static, 0, 28))
        parts.append(fade(text(64, 1392, truncate_units(o["closing"], 32), 32, p["ink2"], 600), base + 0.94, 0.5, static))
        see_text, see_size = fit_text(o["see_you"], 160, 1040, 68)
        parts.append(rise(riso_text(54, 1596, see_text, see_size, p["ink"], p["accent"], p["accent2"], 800, "start", -5, 0.86), base + 1.0, 0.7, static, 0, 32))
        parts.append(fade(text(64, 1664, "SEE YOU NEXT YEAR", 20, p["muted"], 800, "start", MONO, 1.3), base + 1.26, 0.48, static))
        parts.append(fade(text(64, 1838, f"OUTLOOK / NEXT ISSUE / {next_year}", 19, p["muted"], 700, "start", MONO, 1.1), base + 1.4, 0.46, static))
        return "".join(parts)

    if theme == "dial-index":
        title_text, title_size = fit_text(title, 74, 900, 40)
        lead_text = truncate_units(lead, 46)
        parts = [
            f'<rect width="1080" height="1920" fill="{p["bg"]}"/>',
            fade(text(64, 92, "09 / DIAL INDEX", 20, p["muted"], 700, "start", MONO, 1.4), base + 0.06, 0.46, static),
            fade(text(1016, 92, f"OUTLOOK / {year}", 20, p["muted"], 700, "end", MONO, 1.4), base + 0.1, 0.46, static),
            cutout_image("cutouts/dial-index.png", 64, 130, 110, 31, base + 0.14, static, motion="fade", opacity=0.9),
            letter_stagger(title_text, 62, 262, title_size, p["ink"], 700, "start", SANS, -3, base + 0.18, 0.05, 0.4, static),
            fade(text(66, 326, lead_text, 32, p["muted"], 400), base + 0.56, 0.5, static),
        ]
        for index, (point_title, point_text) in enumerate(points):
            y = 478 + index * 208
            parts.append(line(64, y - 58, 1016, y - 58, base + 0.76 + index * 0.08, static, p["line"], 2))
            parts.append(fade(text(62, y + 22, f"0{index + 1}", 70, p["ink"], 700, "start", SANS, -4), base + 0.8 + index * 0.08, 0.54, static))
            parts.append(fade(text(222, y - 6, truncate_units(point_title, 26), 34, p["ink"], 700), base + 0.84 + index * 0.08, 0.48, static))
            parts.append(fade(text(224, y + 40, truncate_units(point_text, 44), 32, p["muted"], 400), base + 0.9 + index * 0.08, 0.48, static))
        parts.append(fade(text(540, 1288, f"NEXT / {next_year}", 20, p["accent"], 700, "middle", MONO, 1.5), base + 1.04, 0.48, static))
        see_text, see_size = fit_text(o["see_you"], 156, 900, 70)
        parts.append(letter_stagger(see_text, 540, 1474, see_size, p["ink"], 700, "middle", SANS, -5, base + 1.1, 0.07, 0.42, static))
        parts.append(line(420, 1536, 660, 1536, base + 1.34, static, p["accent"], 4))
        parts.append(fade(text(540, 1602, truncate_units(o["closing"], 30), 32, p["ink2"], 500, "middle"), base + 1.32, 0.5, static))
        parts.append(fade(text(540, 1802, f"{year} → {next_year} / ONE CONTINUING INDEX", 19, p["muted"], 700, "middle", MONO, 1.2), base + 1.46, 0.46, static))
        return "".join(parts)

    raise ValueError(f"Unknown theme for outlook page: {theme}")


def themed_screen_renderer(theme: str, renderer):
    def render(screen: int, data: dict, static: bool) -> str:
        if screen == 2:
            return draw_rhythm_page(theme, data, static)
        if screen == 4:
            return draw_core_projects_page(theme, data, static)
        if screen == 6:
            return draw_workflow_steps_page(theme, data, static)
        return renderer(screen, data, static)

    return render


SCREEN_RENDERERS = {
    "xdr-noir": themed_screen_renderer("xdr-noir", draw_xdr_screen),
    "orvane-swiss": themed_screen_renderer("orvane-swiss", draw_orvane_screen),
    "quad-montage": themed_screen_renderer("quad-montage", draw_quad_screen),
    "parasol-passing": themed_screen_renderer("parasol-passing", draw_parasol_screen),
    "kern-type": themed_screen_renderer("kern-type", draw_kern_screen),
    "shutter-spread": themed_screen_renderer("shutter-spread", draw_shutter_screen),
    "riso-print": themed_screen_renderer("riso-print", draw_riso_screen),
    "dial-index": themed_screen_renderer("dial-index", draw_dial_screen),
}


def parasol_torn_transition(base: float, *, horizontal: bool = False) -> str:
    """Two jagged paper sheets split apart; vertical for profile, horizontal for next-year page."""
    if not horizontal:
        left_seam = "M 0 0 H 526 L 548 86 L 518 178 L 552 274 L 522 368 L 554 468 L 520 566 L 552 664 L 520 764 L 552 862 L 521 960 L 553 1058 L 520 1158 L 552 1256 L 522 1354 L 553 1452 L 520 1552 L 552 1650 L 522 1748 L 552 1846 L 528 1920 H 0 Z"
        right_seam = "M 1080 0 H 556 L 578 86 L 548 178 L 582 274 L 552 368 L 584 468 L 550 566 L 582 664 L 550 764 L 582 862 L 551 960 L 583 1058 L 550 1158 L 582 1256 L 552 1354 L 583 1452 L 550 1552 L 582 1650 L 552 1748 L 582 1846 L 558 1920 H 1080 Z"
        left = (
            f'<g><path d="{left_seam}" fill="{p_tear_left}"/>'
            f'<path d="M 526 0 L 548 86 L 518 178 L 552 274 L 522 368 L 554 468 L 520 566 L 552 664 L 520 764 L 552 862 L 521 960 L 553 1058 L 520 1158 L 552 1256 L 522 1354 L 553 1452 L 520 1552 L 552 1650 L 522 1748 L 552 1846 L 528 1920" fill="none" stroke="#FFF8E9" stroke-width="9" opacity="0.72"/>'
            f'<animateTransform attributeName="transform" type="translate" values="0 0;-1160 -18" begin="{fmt(base + 0.06)}s" dur="1.22s" fill="freeze" calcMode="spline" keySplines="0.2 0.62 0.25 1"/>'
            f'<animate attributeName="opacity" values="1;1;0" keyTimes="0;0.84;1" begin="{fmt(base + 0.06)}s" dur="1.22s" fill="freeze"/>'
            "</g>"
        )
        right = (
            f'<g><path d="{right_seam}" fill="{p_tear_right}"/>'
            f'<path d="M 556 0 L 578 86 L 548 178 L 582 274 L 552 368 L 584 468 L 550 566 L 582 664 L 550 764 L 582 862 L 551 960 L 583 1058 L 550 1158 L 582 1256 L 552 1354 L 583 1452 L 550 1552 L 582 1650 L 552 1748 L 582 1846 L 558 1920" fill="none" stroke="#FFF8E9" stroke-width="9" opacity="0.72"/>'
            f'<animateTransform attributeName="transform" type="translate" values="0 0;1160 18" begin="{fmt(base + 0.06)}s" dur="1.22s" fill="freeze" calcMode="spline" keySplines="0.2 0.62 0.25 1"/>'
            f'<animate attributeName="opacity" values="1;1;0" keyTimes="0;0.84;1" begin="{fmt(base + 0.06)}s" dur="1.22s" fill="freeze"/>'
            "</g>"
        )
        return left + right
    top_seam = "M 0 0 H 1080 V 902 L 980 930 L 884 894 L 788 932 L 690 896 L 592 934 L 496 898 L 398 934 L 300 898 L 204 934 L 104 900 L 0 934 Z"
    bottom_seam = "M 0 1920 H 1080 V 1022 L 980 990 L 884 1028 L 788 992 L 690 1030 L 592 994 L 496 1032 L 398 996 L 300 1032 L 204 998 L 104 1034 L 0 1000 Z"
    top = (
        f'<g><path d="{top_seam}" fill="{p_tear_left}"/>'
        '<path d="M 0 934 L 104 900 L 204 934 L 300 898 L 398 934 L 496 898 L 592 934 L 690 896 L 788 932 L 884 894 L 980 930 L 1080 902" fill="none" stroke="#FFF8E9" stroke-width="9" opacity="0.72"/>'
        f'<animateTransform attributeName="transform" type="translate" values="0 0;12 -1080" begin="{fmt(base + 0.05)}s" dur="1.22s" fill="freeze" calcMode="spline" keySplines="0.2 0.62 0.25 1"/>'
        f'<animate attributeName="opacity" values="1;1;0" keyTimes="0;0.84;1" begin="{fmt(base + 0.05)}s" dur="1.22s" fill="freeze"/></g>'
    )
    bottom = (
        f'<g><path d="{bottom_seam}" fill="{p_tear_right}"/>'
        '<path d="M 0 1000 L 104 1034 L 204 998 L 300 1032 L 398 996 L 496 1032 L 592 994 L 690 1030 L 788 992 L 884 1028 L 980 990 L 1080 1022" fill="none" stroke="#FFF8E9" stroke-width="9" opacity="0.72"/>'
        f'<animateTransform attributeName="transform" type="translate" values="0 0;-12 1080" begin="{fmt(base + 0.05)}s" dur="1.22s" fill="freeze" calcMode="spline" keySplines="0.2 0.62 0.25 1"/>'
        f'<animate attributeName="opacity" values="1;1;0" keyTimes="0;0.84;1" begin="{fmt(base + 0.05)}s" dur="1.22s" fill="freeze"/></g>'
    )
    return top + bottom


p_tear_left = "#F7E8C9"
p_tear_right = "#E7B383"


def parasol_page_transition(page: int, base: float, data: dict) -> str:
    """Memorable SMIL-only scene transitions for each parasol page."""
    if page == 0:
        return ""
    if page == 1:
        return parasol_torn_transition(base)
    if page == 2:
        ticks = " ".join(
            f'<path d="M {x} 150 V {188 if index % 4 == 0 else 174}" stroke="#8F4A33" stroke-width="4" opacity="0.52"/>'
            for index, x in enumerate(range(30, 980, 42))
        )
        return (
            '<g opacity="0">'
            f'<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;0.12;0.72;1" begin="{fmt(base + 0.06)}s" dur="1.55s" fill="freeze"/>'
            f'<g transform="translate(-920 260)"><g transform="rotate(-9 430 140)">'
            '<rect x="0" y="20" width="900" height="220" fill="#F8EFD9" stroke="#D6C3A2" stroke-width="3"/>'
            f"{ticks}</g>"
            f'<animateTransform attributeName="transform" type="translate" values="-920 260;120 260;1180 260" keyTimes="0;0.62;1" begin="{fmt(base + 0.06)}s" dur="1.55s" fill="freeze" calcMode="spline" keySplines="0.16 1 0.3 1;0.3 0.8 0.4 1"/>'
            "</g>"
            '<g opacity="0">'
            f'<animate attributeName="opacity" values="0;0.86;0" keyTimes="0;0.4;1" begin="{fmt(base + 0.08)}s" dur="1.4s" fill="freeze"/>'
            f'<g transform="translate(900 250)"><g><circle r="90" fill="#F1B17A"/><animateTransform attributeName="transform" type="scale" values="0.2 0.2;1.38 1.38;1.68 1.68" begin="{fmt(base + 0.08)}s" dur="1.4s" fill="freeze"/></g></g>'
            "</g></g>"
        )
    if page == 3:
        months = data.get("monthly") or []
        strips = []
        for index, item in enumerate(months[:7]):
            x = 62 + index * 138
            color = "#F7E8C9" if index % 2 == 0 else "#E9B786"
            begin = base + 0.04 + index * 0.065
            strips.append(
                '<g opacity="0">'
                f'<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;0.16;0.78;1" begin="{fmt(begin)}s" dur="1.4s" fill="freeze"/>'
                f'<g transform="translate({x} -380)"><g>'
                f'<rect width="114" height="300" rx="8" fill="{color}" stroke="#D6C3A2" stroke-width="2"/>'
                f'{parasol_tape(8, 16, 72, -4)}'
                + text(57, 132, str(int(item["month"])), 56, "#8F4A33", 700, "middle", SERIF)
                + text(57, 188, str(item.get("sessions", 0)), 32, "#5D4B39", 600, "middle", MONO)
                + "</g>"
                f'<animateTransform attributeName="transform" type="translate" values="{x} -380;{x} 20;{x} 28;{x} -380" keyTimes="0;0.48;0.68;1" begin="{fmt(begin)}s" dur="1.4s" fill="freeze" calcMode="spline" keySplines="0.16 1 0.3 1;0.3 0.8 0.4 1;0.3 0.8 0.4 1"/>'
                "</g></g>"
            )
        return "".join(strips)
    if page == 4:
        strips = []
        for index in range(8):
            x = index * 135
            fill = "#E7B383" if index % 2 == 0 else "#F8EFD9"
            begin = base + 0.04 + index * 0.025
            strips.append(
                f'<rect x="{x}" y="0" width="135" height="0" fill="{fill}" opacity="0.94">'
                f'<animate attributeName="height" values="0;380;380;0" keyTimes="0;0.42;0.68;1" begin="{fmt(begin)}s" dur="1.45s" fill="freeze" calcMode="spline" keySplines="0.2 0.8 0.2 1;0.2 0.8 0.2 1;0.2 0.8 0.2 1"/>'
                "</rect>"
            )
        awning_edge = "".join(
            f'<circle cx="{68 + index * 135}" cy="380" r="67" fill="{("#E7B383" if index % 2 == 0 else "#F8EFD9")}"/>'
            for index in range(8)
        )
        return (
            '<g opacity="0">'
            f'<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;0.16;0.64;1" begin="{fmt(base + 0.04)}s" dur="1.45s" fill="freeze"/>'
            + "".join(strips)
            + '<g opacity="0.86">'
            f'<animateTransform attributeName="transform" type="translate" values="0 -80;0 0;0 -80" keyTimes="0;0.5;1" begin="{fmt(base + 0.04)}s" dur="1.45s" fill="freeze"/>'
            + awning_edge
            + "</g>"
            + f'<g transform="translate(540 960)"><g opacity="0.72"><circle r="90" fill="#D36D43"/><animateTransform attributeName="transform" type="scale" values="0.14 0.14;2 2;2.7 2.7" begin="{fmt(base + 0.18)}s" dur="1.1s" fill="freeze"/><animate attributeName="opacity" values="0.72;0.28;0" begin="{fmt(base + 0.18)}s" dur="1.1s" fill="freeze"/></g></g>'
            + "</g>"
        )
    if page == 5:
        slots = [item for item in project_slots(data) if not item.get("_placeholder")]
        strips = []
        targets = [(168, 548, -6), (286, 662, 4), (214, 780, -3), (334, 902, 5)]
        colors = ["#F8EFD9", "#E7B383", "#F7E8C9", "#D88A5A"]
        for index, item in enumerate(slots[:4]):
            name = truncate_units(item.get("_display_name") or item.get("name", "…"), 12)
            x, y, angle = targets[index]
            begin = base + 0.05 + index * 0.12
            strips.append(
                '<g opacity="0">'
                f'<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;0.14;0.8;1" begin="{fmt(begin)}s" dur="1.65s" fill="freeze"/>'
                f'<g transform="translate({x} {y}) rotate({angle} 220 46)">'
                f'<rect width="470" height="92" rx="10" fill="{colors[index]}" stroke="#D6C3A2" stroke-width="2"/>'
                + parasol_tape(22, -16, 94, -3)
                + text(30, 64, name, 40, "#3D3328", 700, "start", SERIF)
                + text(440, 62, f"0{index + 1}", 32, "#8F4A33", 700, "end", MONO)
                + "</g>"
                f'<animateTransform attributeName="transform" type="translate" values="0 -430;0 0;0 14;0 -36" keyTimes="0;0.42;0.62;1" begin="{fmt(begin)}s" dur="1.65s" fill="freeze" calcMode="spline" keySplines="0.16 1 0.3 1;0.3 0.8 0.4 1;0.3 0.8 0.4 1"/>'
                "</g>"
            )
        return "".join(strips)
    if page == 6:
        names = product_slots(data)[:4]
        signs = []
        for index, name in enumerate(names):
            left = index % 2 == 0
            x = 72 if left else 568
            y = 454 + index * 178
            begin = base + 0.05 + index * 0.1
            start = -560 if left else 560
            signs.append(
                '<g opacity="0">'
                f'<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;0.14;0.76;1" begin="{fmt(begin)}s" dur="1.5s" fill="freeze"/>'
                f'<g transform="translate({x} {y})">'
                f'<rect x="0" y="0" width="430" height="92" rx="8" fill="#F8EFD9" stroke="#8F4A33" stroke-width="3"/>'
                f'<polygon points="430,0 482,46 430,92" fill="#E7B383"/>'
                + text(24, 60, truncate_units(name, 14), 36, "#3D3328", 700, "start", SERIF)
                + "</g>"
                f'<animateTransform attributeName="transform" type="translate" values="{start} 0;0 0;10 0;-40 0" keyTimes="0;0.42;0.64;1" begin="{fmt(begin)}s" dur="1.5s" fill="freeze" calcMode="spline" keySplines="0.16 1 0.3 1;0.3 0.8 0.4 1;0.3 0.8 0.4 1"/>'
                "</g>"
            )
        return "".join(signs)
    if page == 7:
        categories = [item["name"] for item in sorted(data.get("categories") or [], key=lambda item: -item["sessions"])[:3]]
        stamps = []
        for index, name in enumerate(categories):
            x = 118 + index * 326
            begin = base + 0.05 + index * 0.14
            stamps.append(
                '<g opacity="0">'
                f'<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;0.16;0.76;1" begin="{fmt(begin)}s" dur="1.5s" fill="freeze"/>'
                f'<g transform="translate({x + 140} 480)">'
                f'<circle r="132" fill="#F8EFD9" stroke="#D36D43" stroke-width="8"/>'
                + f'<circle r="112" fill="none" stroke="#D6C3A2" stroke-width="3" stroke-dasharray="5 12"/>'
                + text(0, -26, f"0{index + 1}", 48, "#D36D43", 700, "middle", MONO)
                + text(0, 30, truncate_units(name, 8), 32, "#3D3328", 700, "middle", SERIF)
                + "</g>"
                f'<animateTransform attributeName="transform" type="translate" values="0 -360;0 0;0 8;0 -30" keyTimes="0;0.46;0.66;1" begin="{fmt(begin)}s" dur="1.5s" fill="freeze" calcMode="spline" keySplines="0.16 1 0.3 1;0.3 0.8 0.4 1;0.3 0.8 0.4 1"/>'
                "</g>"
            )
        return "".join(stamps)
    if page == 8:
        cell_colors = (
            "#EADCC2", "#F7D2B0", "#F0AC7B", "#EADCC2", "#D36D43",
            "#F0AC7B", "#8F4A33", "#F7D2B0", "#D36D43", "#EADCC2",
            "#F7D2B0", "#F0AC7B", "#D36D43", "#F7D2B0", "#EADCC2",
        )
        cells = "".join(
            f'<rect x="{290 + col * 108}" y="{366 + row * 104}" width="66" height="66" rx="14" '
            f'fill="{cell_colors[row * 5 + col]}"/>'
            for row in range(3)
            for col in range(5)
        )
        ring_path = (
            "M -72 2 C -68 -58 48 -70 72 -14 C 86 36 30 70 -18 62 "
            "C -72 56 -84 -10 -64 -34"
        )
        return (
            '<g data-parasol-transition="calendar-circle" opacity="0">'
            f'<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;0.10;0.76;1" begin="{fmt(base + 0.04)}s" dur="1.5s" fill="freeze"/>'
            f'<g transform="translate(0 60)"><animateTransform attributeName="transform" type="translate" values="0 70;0 0;0 18;0 -1180" keyTimes="0;0.28;0.48;1" begin="{fmt(base + 0.04)}s" dur="1.5s" fill="freeze" calcMode="spline" keySplines="0.16 1 0.3 1;0.3 0.8 0.4 1;0.3 0.8 0.4 1"/>'
            '<rect x="178" y="252" width="724" height="600" rx="26" fill="#F8EFD9" stroke="#D6C3A2" stroke-width="4"/>'
            + cells
            + '<g transform="translate(647 607) rotate(-7)">'
            f'<path d="{ring_path}" fill="none" stroke="#C9472A" stroke-width="10" stroke-linecap="round" stroke-dasharray="430" stroke-dashoffset="430">'
            f'<animate attributeName="stroke-dashoffset" values="430;0" begin="{fmt(base + 0.26)}s" dur="0.72s" fill="freeze" {EASE}/>'
            "</path></g></g></g>"
        )
    if page == 9:
        return parasol_torn_transition(base, horizontal=True)
    # AI outlook: sunrise rings + paper plane across a light band.
    rings = []
    for index, radius in enumerate((92, 164, 244)):
        begin = base + 0.04 + index * 0.09
        rings.append(
            '<g opacity="0">'
            f'<animate attributeName="opacity" values="0;0.86;0" keyTimes="0;0.36;1" begin="{fmt(begin)}s" dur="1.45s" fill="freeze"/>'
            f'<g transform="translate(540 1450)"><g><circle r="{radius}" fill="none" stroke="{("#D36D43" if index % 2 == 0 else "#F1B17A")}" stroke-width="{10 - index * 2}"/>'
            f'<animateTransform attributeName="transform" type="scale" values="0.25 0.25;1.05 1.05;1.45 1.45" keyTimes="0;0.62;1" begin="{fmt(begin)}s" dur="1.45s" fill="freeze"/></g></g>'
            "</g>"
        )
    plane = (
        '<g opacity="0">'
        f'<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;0.12;0.72;1" begin="{fmt(base + 0.1)}s" dur="1.45s" fill="freeze"/>'
        f'<g transform="translate(70 440) rotate(-10)">'
        '<polygon points="0,28 158,0 92,58 76,34" fill="#F8EFD9" stroke="#8F4A33" stroke-width="3"/>'
        '<polygon points="76,34 158,0 92,58" fill="#E7B383"/>'
        "</g>"
        f'<animateTransform attributeName="transform" type="translate" values="-120 280;180 20;940 -140" keyTimes="0;0.58;1" begin="{fmt(base + 0.1)}s" dur="1.45s" fill="freeze" calcMode="spline" keySplines="0.16 1 0.3 1;0.3 0.8 0.4 1"/>'
        "</g>"
    )
    return f'<g transform="translate(0 0)">{"".join(rings)}{plane}</g>'


def pulse_ring(
    cx: float,
    cy: float,
    radius: float,
    color: str,
    begin: float,
    static: bool,
    *,
    width: float = 3,
    dur: float = 2.8,
) -> str:
    if static:
        return (
            f'<circle cx="{fmt(cx)}" cy="{fmt(cy)}" r="{fmt(radius)}" fill="none" '
            f'stroke="{color}" stroke-width="{fmt(width)}" opacity="0.7"/>'
        )
    return (
        f'<g transform="translate({fmt(cx)} {fmt(cy)})" opacity="0">'
        f'<animate attributeName="opacity" values="0;0.82;0" keyTimes="0;0.42;1" '
        f'begin="{fmt(begin)}s" dur="{fmt(dur)}s" repeatCount="indefinite" '
        'calcMode="spline" keySplines="0.2 0.7 0.2 1;0.2 0.7 0.2 1"/>'
        '<g><animateTransform attributeName="transform" type="scale" '
        'values="0.72 0.72;1.12 1.12;1.42 1.42" keyTimes="0;0.56;1" '
        f'begin="{fmt(begin)}s" dur="{fmt(dur)}s" repeatCount="indefinite" '
        'calcMode="spline" keySplines="0.16 1 0.3 1;0.3 0.8 0.4 1"/>'
        f'<circle cx="0" cy="0" r="{fmt(radius)}" fill="none" stroke="{color}" '
        f'stroke-width="{fmt(width)}"/>'
        "</g></g>"
    )


def theme_signature_motion(theme: str, screen: int, base: float, static: bool, data: dict) -> str:
    """Small looping identity motion in the outer margin, never over body copy."""
    if static:
        return ""
    p = palette(theme, screen)
    begin = base + 0.7

    if theme == "xdr-noir":
        tail_y = 1580 if screen % 2 == 0 else 1290
        return (
            '<g data-theme-motif="xdr-noir::scan-rail">'
            '<rect x="1049" y="120" width="2" height="1660" fill="#2A2A2D"/>'
            f'<g transform="translate(0 138)"><g>'
            f'<animateTransform attributeName="transform" type="translate" values="0 0;0 {tail_y}" '
            f'begin="{fmt(begin)}s" dur="4.6s" repeatCount="indefinite"/>'
            '<rect x="1040" y="0" width="20" height="132" rx="10" fill="#2997FF" opacity="0.84"/>'
            '<rect x="1046" y="14" width="8" height="104" rx="4" fill="#DDF8FF"/>'
            "</g></g>"
            f'<circle cx="1050" cy="188" r="9" fill="#7FE4FF" opacity="0.7">'
            f'<animate attributeName="opacity" values="0.25;0.9;0.25" begin="{fmt(begin)}s" dur="2.8s" repeatCount="indefinite"/>'
            "</circle></g>"
        )

    if theme == "orvane-swiss":
        return (
            '<g data-theme-motif="orvane-swiss::index-rail">'
            '<rect x="1056" y="116" width="2" height="1680" fill="'+p["line"]+'"/>'
            + "".join(
                f'<rect x="1040" y="{y}" width="30" height="2" fill="{p["muted"]}" opacity="0.7"/>'
                for y in (146, 482, 818, 1154, 1490, 1780)
            )
            + f'<g transform="translate(0 136)"><g>'
            f'<animateTransform attributeName="transform" type="translate" '
            'values="0 0;0 336;0 672;0 1008;0 1344;0 0" keyTimes="0;0.2;0.4;0.6;0.8;1" '
            f'begin="{fmt(begin)}s" dur="6.4s" repeatCount="indefinite" calcMode="spline" '
            'keySplines="0.2 0.8 0.2 1;0.2 0.8 0.2 1;0.2 0.8 0.2 1;0.2 0.8 0.2 1;0.2 0.8 0.2 1"/>'
            f'<rect x="1042" y="0" width="24" height="76" fill="{p["accent"]}"/>'
            f'<rect x="1048" y="14" width="12" height="5" fill="{p["on_accent"]}"/>'
            "</g></g></g>"
        )

    if theme == "quad-montage":
        rotate = -7 if screen % 2 else 6
        return (
            '<g data-theme-motif="quad-montage::sticker-wobble">'
            f'<g transform="translate(968 186) rotate({rotate})">'
            '<g><animateTransform attributeName="transform" type="rotate" '
            f'values="{rotate - 4} 0 0;{rotate + 4} 0 0;{rotate - 4} 0 0" '
            f'begin="{fmt(begin)}s" dur="3.6s" repeatCount="indefinite" calcMode="spline" '
            'keySplines="0.4 0 0.2 1;0.4 0 0.2 1"/>'
            f'<rect x="-72" y="-32" width="144" height="64" rx="12" fill="{p["panel2"]}" stroke="{p["ink"]}" stroke-width="4"/>'
            + text(0, 12, f"{screen + 1:02d}", 36, p["ink"], 700, "middle", MONO, -1)
            + f'<rect x="-96" y="-18" width="48" height="20" fill="{p["accent"]}" opacity="0.86"/>'
            + f'<rect x="52" y="22" width="54" height="14" fill="{p["ink"]}" opacity="0.82"/>'
            + "</g></g></g>"
        )

    if theme == "kern-type":
        return (
            '<g data-theme-motif="kern-type::edge-flash">'
            f'<rect x="18" y="156" width="12" height="1610" fill="{p["accent"]}"/>'
            f'<g transform="translate(0 176)"><g>'
            f'<animateTransform attributeName="transform" type="translate" values="0 0;0 1210;0 0" '
            f'begin="{fmt(begin)}s" dur="5.4s" repeatCount="indefinite" calcMode="spline" '
            'keySplines="0.4 0 0.2 1;0.4 0 0.2 1"/>'
            f'<rect x="10" y="0" width="28" height="190" fill="{p["accent2"]}"/>'
            "</g></g>"
            f'<rect x="16" y="896" width="16" height="16" fill="{p["ink"]}"/>'
            f'<rect x="16" y="1444" width="16" height="16" fill="{p["ink"]}"/>'
            "</g>"
        )

    if theme == "shutter-spread":
        on_red = screen in (1, 3, 5, 7, 8)
        color = p["on_accent"] if on_red else p["panel2"]
        edge = p["accent"] if on_red else p["ink"]
        slats = []
        for index in range(5):
            slats.append(
                f'<g transform="translate({1030 + index * 8} 316)">'
                '<g><animateTransform attributeName="transform" type="scale" '
                'values="1 1;1 0.2;1 1" keyTimes="0;0.46;1" '
                f'begin="{fmt(begin + index * 0.16)}s" dur="3.9s" repeatCount="indefinite" '
                'calcMode="spline" keySplines="0.2 0.8 0.2 1;0.2 0.8 0.2 1"/>'
                f'<rect x="-3" y="-140" width="6" height="280" fill="{color}" stroke="{edge}" stroke-width="1.5"/>'
                "</g></g>"
            )
        return (
            '<g data-theme-motif="shutter-spread::micro-blinds">'
            + "".join(slats)
            + "</g>"
        )

    if theme == "riso-print":
        marks = []
        for cy in (620, 1360):
            marks.append(
                f'<g data-theme-motif="riso-print::registration" transform="translate(1040 {cy})">'
                f'<g><animateTransform attributeName="transform" type="translate" '
                'values="-5 -3;5 3;-5 -3" '
                f'begin="{fmt(begin)}s" dur="3.2s" repeatCount="indefinite" calcMode="spline" '
                'keySplines="0.4 0 0.2 1;0.4 0 0.2 1"/>'
                f'<circle r="26" fill="none" stroke="{p["accent"]}" stroke-width="4"/>'
                f'<path d="M -34 0 H 34 M 0 -34 V 34" stroke="{p["accent"]}" stroke-width="4"/>'
                "</g>"
                f'<g><animateTransform attributeName="transform" type="translate" '
                'values="5 3;-5 -3;5 3" '
                f'begin="{fmt(begin)}s" dur="3.2s" repeatCount="indefinite" calcMode="spline" '
                'keySplines="0.4 0 0.2 1;0.4 0 0.2 1"/>'
                f'<circle r="26" fill="none" stroke="{p["accent2"]}" stroke-width="4"/>'
                f'<path d="M -34 0 H 34 M 0 -34 V 34" stroke="{p["accent2"]}" stroke-width="4"/>'
                "</g></g>"
            )
        return "".join(marks)

    if theme == "dial-index":
        ticks = "".join(
            f'<path d="M {fmt(34 * math.cos(math.radians(angle)))} {fmt(34 * math.sin(math.radians(angle)))} '
            f'L {fmt(42 * math.cos(math.radians(angle)))} {fmt(42 * math.sin(math.radians(angle)))}" '
            f'stroke="{p["ink"]}" stroke-width="{3 if index % 3 == 0 else 1.5}" opacity="0.62"/>'
            for index, angle in enumerate(range(0, 360, 30))
        )
        return (
            '<g data-theme-motif="dial-index::edge-dial" transform="translate(1062 760)">'
            f'<circle r="42" fill="{p["panel2"]}" stroke="{p["line"]}" stroke-width="3"/>'
            f'<circle r="28" fill="none" stroke="{p["line"]}" stroke-width="2"/>'
            + ticks
            + f'<g><animateTransform attributeName="transform" type="rotate" values="0;360" '
            f'begin="{fmt(begin)}s" dur="8s" repeatCount="indefinite"/>'
            f'<rect x="-2.5" y="-27" width="5" height="27" rx="2.5" fill="{p["accent"]}"/>'
            "</g>"
            f'<circle r="5" fill="{p["ink"]}"/>'
            "</g>"
        )

    return ""


def parasol_timeline_ambient(screen: int, base: float) -> str:
    left = screen % 2 == 0
    x = 22 if left else 1038
    y = 1460 + (screen % 4) * 62
    color = ["#C8442A", "#DD6A35", "#E9893F", "#718B76"][screen % 4]
    rotate = -18 if left else 162
    return (
        '<g data-theme-motif="parasol-passing::drifting-leaf" '
        f'transform="translate({x} {y}) rotate({rotate})" opacity="0.72">'
        '<g><animateTransform attributeName="transform" type="translate" '
        'values="0 0;12 -16;0 0" '
        f'begin="{fmt(base + 1.2)}s" dur="5.6s" repeatCount="indefinite"/>'
        + parasol_leaf(0, 0, 34, color, 0, 1.0)
        + "</g></g>"
    )


def theme_index_stage(theme: str, data: dict, base: float, static: bool) -> str:
    """A theme-specific live index composition that fills short product lists."""
    slots = [item for item in product_slots(data) if item != "…"]
    if len(slots) > 4:
        return ""
    p = palette(theme, 5)
    count = max(1, len(slots))
    begin = base + 0.94
    label = f"{count:02d} ENTRIES"

    if theme == "xdr-noir":
        bars = "".join(
            bar_width(118 + index * 58, 1338 - (28 + index * 18), 38, 28 + index * 18, [p["accent"], p["accent2"], p["accent3"], "#2997FF"][index % 4], begin + 0.24 + index * 0.08, static, 9)
            for index in range(5)
        )
        scan = (
            ''
            if static
            else (
                f'<g transform="translate(604 1084)"><g>'
                f'<animateTransform attributeName="transform" type="translate" values="0 0;320 0;320 0" '
                f'keyTimes="0;0.86;1" begin="{fmt(begin + 0.5)}s" dur="3.4s" repeatCount="indefinite"/>'
                '<rect x="-70" y="0" width="70" height="260" fill="#2997FF" opacity="0.14"/>'
                '<rect x="0" y="0" width="8" height="260" rx="4" fill="#DDF8FF"/>'
                "</g></g>"
            )
        )
        body = (
            f'<rect x="64" y="1006" width="952" height="408" rx="42" fill="{p["panel"]}" stroke="{p["line"]}" stroke-width="2"/>'
            + text(104, 1060, "INDEX ARRAY / LIVE SCAN", 26, p["accent"], 700, "start", MONO, 1.2)
            + text(976, 1060, label, 26, p["muted"], 700, "end", MONO, 1.2)
            + text(100, 1296, f"{count:02d}", 160, p["ink"], 700, "start", SANS, -6)
            + text(104, 1376, "每一条索引，都来自年度记录。", 32, p["ink2"], 500)
            + f'<circle cx="804" cy="1214" r="92" fill="none" stroke="{p["line"]}" stroke-width="3"/>'
            + f'<circle cx="804" cy="1214" r="58" fill="none" stroke="{p["accent"]}" stroke-width="3" opacity="0.78"/>'
            + f'<circle cx="804" cy="1214" r="22" fill="{p["accent3"]}" opacity="0.82"/>'
            + bars
            + scan
        )
        return rise(f'<g data-theme-stage="xdr-noir::live-index">{body}</g>', begin, 0.76, static, 0, 34)

    if theme == "orvane-swiss":
        rules = "".join(
            f'<path d="M {x} 1002 V 1406" stroke="{p["line"]}" stroke-width="1.5" opacity="0.8"/>'
            for x in (64, 222, 380, 538, 696, 854, 1016)
        )
        cells = "".join(
            f'<rect x="{92 + index * 116}" y="1280" width="84" height="54" fill="{p["accent"] if index == 0 else p["panel"]}" opacity="{0.9 if index == 0 else 0.8}"/>'
            for index in range(4)
        )
        marker = (
            ''
            if static
            else (
                f'<g transform="translate(900 1064)"><g>'
                f'<animateTransform attributeName="transform" type="translate" values="0 0;0 250;0 0" '
                f'begin="{fmt(begin + 0.4)}s" dur="4.2s" repeatCount="indefinite" calcMode="spline" '
                'keySplines="0.4 0 0.2 1;0.4 0 0.2 1"/>'
                f'<rect width="64" height="112" fill="{p["accent"]}"/>'
                f'<rect x="18" y="18" width="28" height="6" fill="{p["on_accent"]}"/>'
                "</g></g>"
            )
        )
        body = (
            f'<rect x="64" y="1002" width="952" height="404" fill="{p["panel2"]}" stroke="{p["ink"]}" stroke-width="2"/>'
            + rules
            + text(94, 1052, "PLATE 06 / INDEX TABLE", 24, p["ink"], 700, "start", MONO, 1.2)
            + text(94, 1320, f"{count:02d}", 190, p["accent"], 700, "start", SANS, -8)
            + text(420, 1132, "CATALOGUE / SELECTED", 30, p["ink"], 700, "start", MONO, 1.0)
            + text(420, 1194, "索引保持两列对齐。", 34, p["ink2"], 600)
            + cells
            + marker
            + text(94, 1370, "索引图版保留清楚的列与基线。", 32, p["muted"], 500)
        )
        return fade(f'<g data-theme-stage="orvane-swiss::specimen-table">{body}</g>', begin, 0.72, static)

    if theme == "quad-montage":
        if count >= 3:
            cursor = (
                ''
                if static
                else (
                    f'<g transform="translate(640 1170)"><g>'
                    f'<animateTransform attributeName="transform" type="translate" values="0 0;180 -76;280 24;0 0" '
                    f'keyTimes="0;0.36;0.72;1" begin="{fmt(begin + 0.5)}s" dur="4.4s" repeatCount="indefinite" '
                    'calcMode="spline" keySplines="0.4 0 0.2 1;0.4 0 0.2 1;0.4 0 0.2 1"/>'
                    + f'<polygon points="0,0 0,52 14,38 32,66 44,58 26,31 47,28" fill="{p["ink"]}" stroke="{p["panel2"]}" stroke-width="4"/>'
                    + "</g></g>"
                )
            )
            bars = "".join(
                bar_width(612, 1024 + index * 58, [370, 290, 332, 250][index % 4], 18, [p["accent"], p["ink"], p["accent"], p["ink"]][index % 4], begin + 0.24 + index * 0.07, static, 9)
                for index in range(4)
            )
            body = (
                f'<rect x="590" y="518" width="434" height="814" rx="28" fill="{p["accent"]}"/>'
                + f'<rect x="574" y="502" width="434" height="814" rx="28" fill="{p["panel2"]}" stroke="{p["ink"]}" stroke-width="6"/>'
                + f'<rect x="574" y="502" width="434" height="78" rx="28" fill="{p["ink"]}"/>'
                + f'<circle cx="614" cy="542" r="9" fill="{p["accent"]}"/><circle cx="646" cy="542" r="9" fill="{p["panel2"]}"/><circle cx="678" cy="542" r="9" fill="{p["panel2"]}"/>'
                + text(706, 552, f"INDEX / {count:02d} TABS", 22, p["panel2"], 700, "start", MONO, 0.9)
                + text(606, 818, f"{count:02d}", 186, p["ink"], 700, "start", SANS, -7)
                + text(606, 920, "SELECTS", 64, p["ink"], 700)
                + text(606, 990, "SHIP / REPEAT.", 42, p["accent"], 700)
                + bars
                + text(606, 1266, f"{count} 条记录，保持短片节拍。", 32, p["ink2"], 500)
                + f'<rect x="574" y="1292" width="434" height="24" fill="{p["accent"]}" opacity="0.86"/>'
                + cursor
                + f'<circle cx="916" cy="806" r="58" fill="{p["accent"]}" stroke="{p["ink"]}" stroke-width="6"/>'
                + f'<path d="M 888 806 L 908 828 L 948 780" fill="none" stroke="{p["panel2"]}" stroke-width="12" stroke-linecap="round" stroke-linejoin="round"/>'
            )
            return rise(f'<g data-theme-stage="quad-montage::index-browser-rail">{body}</g>', begin, 0.74, static, 0, 32)
        cursor = (
            ''
            if static
            else (
                f'<g transform="translate(300 1280)"><g>'
                f'<animateTransform attributeName="transform" type="translate" values="0 0;310 -98;560 42;0 0" '
                f'keyTimes="0;0.36;0.72;1" begin="{fmt(begin + 0.5)}s" dur="4.4s" repeatCount="indefinite" '
                'calcMode="spline" keySplines="0.4 0 0.2 1;0.4 0 0.2 1;0.4 0 0.2 1"/>'
                + f'<polygon points="0,0 0,58 16,43 36,74 50,65 29,35 52,32" fill="{p["ink"]}" stroke="{p["panel2"]}" stroke-width="4"/>'
                + "</g></g>"
            )
        )
        body = (
            f'<rect x="96" y="1054" width="888" height="436" rx="28" fill="{p["accent"]}"/>'
            + f'<rect x="82" y="1038" width="888" height="436" rx="28" fill="{p["panel2"]}" stroke="{p["ink"]}" stroke-width="6"/>'
            + f'<rect x="82" y="1038" width="888" height="78" rx="28" fill="{p["ink"]}"/>'
            + f'<circle cx="126" cy="1078" r="10" fill="{p["accent"]}"/><circle cx="160" cy="1078" r="10" fill="{p["panel2"]}"/><circle cx="194" cy="1078" r="10" fill="{p["panel2"]}"/>'
            + text(232, 1088, f"INDEX BROWSER / {count:02d} OPEN TABS", 24, p["panel2"], 700, "start", MONO, 1.0)
            + text(122, 1320, f"{count:02d}", 168, p["ink"], 700, "start", SANS, -6)
            + text(326, 1216, "SELECTS", 68, p["ink"], 700)
            + text(326, 1292, "SHIP / REPEAT.", 44, p["accent"], 700)
            + text(326, 1364, f"{count} 条记录，也保持短片节拍。", 32, p["ink2"], 500)
            + f'<rect x="96" y="1420" width="540" height="24" fill="{p["ink"]}" opacity="0.14"/>'
            + f'<rect x="646" y="1024" width="150" height="34" fill="{p["accent"]}" opacity="0.9"/>'
            + cursor
            + cutout_image("cutouts/quad-check.png", 852, 1204, 126, 138, begin + 0.3, static, rotate=7, settle=True)
        )
        return rise(f'<g data-theme-stage="quad-montage::index-browser">{body}</g>', begin, 0.74, static, 0, 32)

    if theme == "parasol-passing":
        route = "M 144 1230 C 282 1098 390 1106 504 1214 C 610 1314 718 1188 878 1196"
        stops = "".join(
            f'<circle cx="{x}" cy="{y}" r="18" fill="{p["bg"]}" stroke="{p["accent"]}" stroke-width="5"/>'
            f'<circle cx="{x}" cy="{y}" r="7" fill="{p["accent4"]}"/>'
            for x, y in ((144, 1230), (504, 1214), (878, 1196))
        )
        body = (
            f'<rect x="64" y="980" width="952" height="392" rx="22" fill="{p["panel2"]}" stroke="{p["line"]}" stroke-width="2"/>'
            + parasol_tape(92, 968, 132, -4)
            + parasol_tape(876, 968, 102, 4)
            + text(100, 1044, "ROUTE 03 / PASSING BY", 32, p["accent4"], 700, "start", MONO, 0.8)
            + draw_path(route, 760, p["accent"], 4, begin + 0.2, 1.1, static, opacity=0.68, dash="7 15")
            + stops
            + text(100, 1310, "路线继续穿过下一页。", 36, p["ink"], 600, "start", SERIF)
            + text(100, 1356, label, 32, p["ink2"], 500, "start", MONO, 0.5)
            + f'<g transform="translate(738 1102) rotate(-4)">'
            + f'<polygon points="0,58 228,58 180,126 52,126" fill="{p["panel"]}" stroke="{p["line"]}" stroke-width="3"/>'
            + f'<polygon points="86,58 134,0 176,58" fill="{p["accent"]}" opacity="0.86"/>'
            + f'<path d="M 32 144 C 82 128 128 158 190 138" fill="none" stroke="{p["accent4"]}" stroke-width="4" stroke-linecap="round" opacity="0.65"/>'
            + "</g>"
            + parasol_leaf(916, 1306, 42, p["accent"], 24, 0.82)
        )
        return rise(f'<g data-theme-stage="parasol-passing::route-board">{body}</g>', begin, 0.74, static, 0, 28)

    if theme == "kern-type":
        ticker = (
            ''
            if static
            else (
                f'<g><animateTransform attributeName="transform" type="translate" values="0 0;180 0;0 0" '
                f'begin="{fmt(begin + 0.4)}s" dur="4.8s" repeatCount="indefinite"/>'
                f'<rect x="64" y="1430" width="360" height="18" fill="{p["accent"]}"/>'
                f'<rect x="464" y="1430" width="190" height="18" fill="{p["ink"]}"/>'
                "</g>"
            )
        )
        body = (
            f'<rect x="64" y="1016" width="952" height="432" fill="{p["accent"]}"/>'
            + f'<rect x="64" y="1016" width="952" height="14" fill="{p["accent2"]}"/>'
            + f'<rect x="580" y="1016" width="14" height="432" fill="{p["ink"]}"/>'
            + kern_text(94, 1362, f"{count:02d}", 330, p["ink"], 800, 0.68)
            + kern_text(620, 1168, "SELECTS", 96, p["ink"], 800, 0.74)
            + kern_text(620, 1264, "TO SEE.", 94, p["accent2"], 800, 0.74)
            + text(620, 1348, f"{count} 条记录，也值得整版。", 32, p["ink"], 700)
            + text(620, 1402, "INDEX / 03 ENTRIES", 28, p["ink"], 700, "start", MONO, 1.1)
            + ticker
        )
        return rise(f'<g data-theme-stage="kern-type::type-slab">{body}</g>', begin, 0.72, static, 0, 34)

    if theme == "shutter-spread":
        cards = (
            ''
            if static
            else (
                f'<g transform="translate(850 1268)"><g>'
                f'<animateTransform attributeName="transform" type="rotate" values="-2 0 0;7 0 0;-2 0 0" keyTimes="0;0.5;1" '
                f'begin="{fmt(begin + 0.5)}s" dur="4.2s" repeatCount="indefinite" calcMode="spline" '
                'keySplines="0.4 0 0.2 1;0.4 0 0.2 1"/>'
                f'<rect width="116" height="236" fill="{p["accent"]}" stroke="{p["ink"]}" stroke-width="4"/>'
                + f'<rect x="22" y="28" width="72" height="10" fill="{p["on_accent"]}"/>'
                + f'<rect x="22" y="58" width="52" height="8" fill="{p["on_accent"]}" opacity="0.7"/>'
                + "</g></g>"
            )
        )
        body = (
            f'<rect x="104" y="1248" width="888" height="420" fill="{p["ink"]}"/>'
            + f'<rect x="92" y="1232" width="888" height="420" fill="{p["accent"]}"/>'
            + f'<rect x="80" y="1216" width="888" height="420" fill="{p["panel2"]}" stroke="{p["ink"]}" stroke-width="4"/>'
            + f'<rect x="80" y="1216" width="16" height="420" fill="{p["accent"]}"/>'
            + text(124, 1274, f"INDEX / {count:02d} ENTRIES", 28, p["accent"], 700, "start", MONO, 1.1)
            + text(124, 1452, f"{count:02d}", 196, p["ink"], 700, "start", SANS, -7)
            + text(420, 1362, "KEEP THE PAGE", 46, p["ink"], 700)
            + text(420, 1432, "OPEN.", 62, p["accent"], 700)
            + text(420, 1512, "翻到下一页，继续读。", 34, p["ink2"], 500)
            + f'<path d="M 900 1636 H 1060 V 1476" fill="none" stroke="{p["muted"]}" stroke-width="4" stroke-dasharray="10 10"/>'
            + cards
        )
        return rise(f'<g data-theme-stage="shutter-spread::page-stack">{body}</g>', begin, 0.74, static, 0, 30)

    if theme == "riso-print":
        dots = halftone_dots(112, 1250, 5, 6, 24, 5, p["accent2"], 0.42)
        roller = (
            ''
            if static
            else (
                f'<g transform="translate(96 1076)"><g>'
                f'<animateTransform attributeName="transform" type="translate" values="0 0;680 0;0 0" '
                f'begin="{fmt(begin + 0.4)}s" dur="4.6s" repeatCount="indefinite"/>'
                f'<rect width="180" height="58" rx="29" fill="{p["ink"]}"/>'
                f'<rect x="22" y="14" width="136" height="10" rx="5" fill="{p["accent"]}"/>'
                f'<rect x="22" y="34" width="136" height="10" rx="5" fill="{p["accent2"]}"/>'
                "</g></g>"
            )
        )
        body = (
            f'<rect x="94" y="1038" width="900" height="424" fill="{p["accent"]}"/>'
            + f'<rect x="104" y="1024" width="900" height="424" fill="{p["accent2"]}"/>'
            + f'<rect x="82" y="1024" width="900" height="424" fill="{p["panel2"]}" stroke="{p["ink"]}" stroke-width="4"/>'
            + text(118, 1082, "INDEX RUN / SELECTED", 28, p["accent"], 800, "start", MONO, 1.1)
            + riso_text(112, 1376, f"{count:02d}", 270, p["ink"], p["accent"], p["accent2"], 800, "start", -6, 0.74)
            + riso_text(480, 1220, "ON PRESS.", 76, p["ink"], p["accent"], p["accent2"], 800, "start", -4, 0.82)
            + text(480, 1300, f"{count} 个方向，一版套印。", 36, p["ink"], 700)
            + text(118, 1404, label, 30, p["ink"], 700, "start", MONO, 1.1)
            + dots
            + roller
        )
        return rise(f'<g data-theme-stage="riso-print::press-sheet">{body}</g>', begin, 0.72, static, 0, 32)

    if theme == "dial-index":
        ticks = "".join(
            f'<path d="M {fmt(150 * math.cos(math.radians(angle)))} {fmt(150 * math.sin(math.radians(angle)))} '
            f'L {fmt((166 if index % 3 == 0 else 158) * math.cos(math.radians(angle)))} '
            f'{fmt((166 if index % 3 == 0 else 158) * math.sin(math.radians(angle)))}" '
            f'stroke="{p["ink"]}" stroke-width="{5 if index % 3 == 0 else 2}" opacity="0.68"/>'
            for index, angle in enumerate(range(0, 360, 30))
        )
        body = (
            f'<rect x="64" y="982" width="952" height="478" rx="38" fill="{p["panel2"]}" stroke="{p["line"]}" stroke-width="2"/>'
            + f'<g transform="translate(294 1222)">'
            + f'<circle r="206" fill="{p["bg"]}" stroke="{p["line"]}" stroke-width="14"/>'
            + f'<circle r="174" fill="none" stroke="{p["line"]}" stroke-width="2"/>'
            + ticks
            + pulse_ring(0, 0, 218, p["accent"], begin + 0.3, static, width=3, dur=3.4)
            + "</g>"
            + dial_hand_image(294, 1222, 150, -26, begin + 0.32, static, sweep=82)
            + text(556, 1114, "CONTINUING", 34, p["ink"], 700)
            + text(556, 1190, "INDEX.", 60, p["accent"], 700)
            + text(556, 1352, f"{count:02d}", 140, p["ink"], 700, "start", SANS, -6)
            + text(556, 1420, f"{count} 条记录，落在同一把刻度上。", 32, p["muted"], 500)
        )
        return rise(f'<g data-theme-stage="dial-index::scale-panel">{body}</g>', begin, 0.74, static, 0, 34)

    return ""


def theme_micro_interactions(theme: str, screen: int, base: float, static: bool, data: dict) -> str:
    """Content-specific micro motion layered above the page body."""
    if static:
        return ""
    p = palette(theme, screen - 1 if screen > 0 else 0)
    parts: list[str] = []

    if screen == 4:
        spine_color = {
            "xdr-noir": p["accent"],
            "orvane-swiss": p["ink"],
            "quad-montage": p["ink"],
            "parasol-passing": p["accent4"],
            "kern-type": p["accent2"],
            "shutter-spread": p["accent"],
            "riso-print": p["accent2"],
            "dial-index": p["line"],
        }[theme]
        parts.append(
            '<g data-theme-micro="project-spine-runner">'
            f'<rect x="535" y="404" width="10" height="36" rx="5" fill="{spine_color}" opacity="0.94">'
            f'<animate attributeName="y" values="404;1569;1569" keyTimes="0;0.92;1" '
            f'begin="{fmt(base + 1.24)}s" dur="4.6s" repeatCount="indefinite" calcMode="spline" '
            'keySplines="0.2 0.8 0.2 1;0 0 1 1"/>'
            "</rect></g>"
        )

    if screen == 6:
        rail_color = {
            "xdr-noir": p["line"],
            "orvane-swiss": p["ink"],
            "quad-montage": p["ink"],
            "parasol-passing": p["line"],
            "kern-type": p["accent"],
            "shutter-spread": p["line"],
            "riso-print": p["line"],
            "dial-index": p["line"],
        }[theme]
        runner = p["accent2"] if theme == "kern-type" else p["accent"]
        parts.append(
            '<g data-theme-micro="workflow-traveler">'
            '<g transform="translate(176 410)"><g>'
            '<animateTransform attributeName="transform" type="translate" values="0 0;0 806;0 0" keyTimes="0;0.5;1" '
            f'begin="{fmt(base + 1.12)}s" dur="4.8s" repeatCount="indefinite" calcMode="spline" '
            'keySplines="0.4 0 0.2 1;0.4 0 0.2 1"/>'
            f'<circle r="11" fill="{runner}" stroke="{p["bg"]}" stroke-width="4"/>'
            "</g></g>"
            f'<path d="M 168 468 H 184 M 168 810 H 184 M 168 1180 H 184" stroke="{rail_color}" stroke-width="3" opacity="0.6"/>'
            "</g>"
        )

    if screen == 7:
        cal = activity_calendar(data)
        if cal["peak_day"]:
            weeks = cal["weeks"]
            split = (len(weeks) + 1) // 2
            delta = (cal["peak_day"] - cal["week_start"]).days
            peak_week, peak_row = divmod(delta, 7)
            left, cell, pitch = 172, 24, 30
            if peak_week < split:
                px, py = left + peak_week * pitch, 704 + peak_row * pitch
            else:
                px, py = left + (peak_week - split) * pitch, 1020 + peak_row * pitch
            peak_color = {
                "xdr-noir": p["accent3"],
                "orvane-swiss": p["accent"],
                "quad-montage": p["ink"],
                "parasol-passing": p["accent"],
                "kern-type": p["accent2"],
                "shutter-spread": p["on_accent"],
                "riso-print": p["accent2"],
                "dial-index": p["accent"],
            }[theme]
            parts.append(
                '<g data-theme-micro="peak-day-pulse">'
                + pulse_ring(px + cell / 2, py + cell / 2, 23, peak_color, base + 1.46, False, width=3, dur=2.9)
                + "</g>"
            )

    return "".join(parts)


def theme_new_stickers(theme: str, page_slot: int, screen: int, base: float, static: bool, data: dict) -> str:
    """Place the second-pass cutouts on free visual anchors without touching copy."""
    if theme == "parasol-passing":
        return ""
    stage_active = screen == 5 and len([item for item in product_slots(data) if item != "…"]) <= 4
    parts: list[str] = []

    if theme == "xdr-noir":
        if screen == 1:
            parts.append(
                cutout_image("cutouts/xdr-cursor.png", 878, 1508, 132, 148, base + 1.14, static, rotate=-8, settle=True, opacity=0.94)
            )
        if screen == 6:
            parts.append(
                cutout_image("cutouts/xdr-beam.png", 760, 1606, 176, 98, base + 1.28, static, rotate=-10, settle=True, opacity=0.92)
            )
        if stage_active:
            parts.append(
                cutout_image("cutouts/xdr-portal.png", 516, 1120, 128, 124, base + 1.2, static, rotate=-6, settle=True, opacity=0.94)
            )

    elif theme == "orvane-swiss":
        if page_slot == 0:
            parts.append(
                cutout_image("cutouts/orvane-index-tab.png", 742, 1477, 190, 44, 1.12, static, rotate=-2, settle=True, opacity=0.96)
            )
        if screen == 1:
            parts.append(
                cutout_image("cutouts/orvane-grid-leaflet.png", 474, 1216, 130, 210, base + 1.18, static, rotate=4, settle=True, opacity=0.96)
            )
        if stage_active:
            parts.append(
                cutout_image("cutouts/orvane-ink-roller.png", 676, 1294, 166, 146, base + 1.3, static, rotate=-4, settle=True, opacity=0.94)
            )

    elif theme == "quad-montage":
        if page_slot == 0:
            parts.append(
                cutout_image("cutouts/quad-window-stack.png", 724, 1222, 228, 193, 1.12, static, rotate=3, settle=True, opacity=0.96)
            )
        if screen == 1:
            parts.append(
                cutout_image("cutouts/quad-torn-memo.png", 764, 1500, 218, 187, base + 1.16, static, rotate=5, settle=True, opacity=0.95)
            )
        if stage_active:
            parts.append(
                cutout_image("cutouts/quad-cursor.png", 786, 1088, 112, 158, base + 1.22, static, rotate=-6, settle=True, opacity=0.96)
            )

    elif theme == "kern-type":
        if page_slot == 0:
            parts.append(
                cutout_image("cutouts/kern-checker-shard.png", 414, 1604, 152, 132, 1.12, static, rotate=-7, settle=True, opacity=0.95)
            )
        if stage_active:
            parts.append(
                cutout_image("cutouts/kern-acid-slash.png", 448, 1096, 144, 134, base + 1.16, static, rotate=-8, settle=True, opacity=0.94)
            )
            parts.append(
                cutout_image("cutouts/kern-cobalt-stair.png", 394, 1280, 166, 156, base + 1.28, static, rotate=5, settle=True, opacity=0.94)
            )

    elif theme == "shutter-spread":
        if stage_active:
            parts.append(
                cutout_image("cutouts/shutter-stamp-ring.png", 810, 1336, 126, 128, base + 1.18, static, rotate=7, settle=True, opacity=0.92)
            )
            parts.append(
                cutout_image("cutouts/shutter-brass-corner.png", 82, 1522, 118, 114, base + 1.24, static, rotate=-7, settle=True, opacity=0.94)
            )
            parts.append(
                cutout_image("cutouts/shutter-ribbon.png", 938, 1262, 68, 162, base + 1.32, static, rotate=4, settle=True, opacity=0.96)
            )

    elif theme == "riso-print":
        if screen == 2:
            parts.append(
                cutout_image("cutouts/riso-ink-roller.png", 786, 404, 142, 140, base + 1.12, static, rotate=-6, settle=True, opacity=0.94)
            )
        if stage_active:
            parts.append(
                cutout_image("cutouts/riso-registration.png", 806, 1316, 118, 118, base + 1.18, static, rotate=8, settle=True, opacity=0.94)
            )
            parts.append(
                cutout_image("cutouts/riso-halftone-scrap.png", 508, 1318, 152, 103, base + 1.28, static, rotate=-5, settle=True, opacity=0.9)
            )

    elif theme == "dial-index":
        if screen == 1:
            parts.append(
                cutout_image("cutouts/dial-balance-wheel.png", 866, 598, 128, 128, base + 1.18, static, rotate=-6, settle=True, opacity=0.94)
            )
        if stage_active:
            parts.append(
                cutout_image("cutouts/dial-loupe.png", 780, 1046, 136, 152, base + 1.16, static, rotate=-5, settle=True, opacity=0.94)
            )
            parts.append(
                cutout_image("cutouts/dial-scale-arc.png", 694, 1220, 194, 62, base + 1.24, static, rotate=6, settle=True, opacity=0.92)
            )

    return "".join(parts)


def page_transition(theme: str, screen: int, base: float, static: bool, *, data: dict | None = None, slot: int | None = None) -> str:
    """Theme-specific lead-in motion for each new screen in the timed edition."""
    if static:
        return ""
    if theme == "parasol-passing":
        page_slot = slot if slot is not None else screen
        inner = parasol_page_transition(page_slot, base, data or {})
        return (
            f'<g data-theme-transition="parasol-passing::page-{page_slot:02d}">'
            f"{inner}</g>"
        )
    p = palette(theme, screen)
    odd = screen % 2 == 1

    def fade_anim(begin, dur, peak=0.9, hold=0.66):
        return (
            f'<animate attributeName="opacity" values="0;{peak};{peak};0" '
            f'keyTimes="0;0.12;{hold};1" begin="{fmt(begin)}s" dur="{fmt(dur)}s" '
            f'fill="freeze" calcMode="spline" keySplines="0.2 0.7 0.2 1;0.2 0.7 0.2 1;0.2 0.7 0.2 1"/>'
        )

    if theme == "xdr-noir":
        begin = base + 0.04
        direction = 1 if odd else -1
        start_x = -620 * direction
        end_x = 1720 * direction
        glass = (
            f'<g opacity="0">{fade_anim(begin, 1.22, 0.72, 0.52)}'
            "<g>"
            f'<animateTransform attributeName="transform" type="translate" values="{start_x} 0;{end_x} 0" '
            f'begin="{fmt(begin)}s" dur="1.22s" fill="freeze" calcMode="spline" keySplines="0.16 1 0.3 1"/>'
            '<rect x="0" y="0" width="440" height="1920" fill="#050507" opacity="0.96"/>'
            '<rect x="430" y="0" width="8" height="1920" fill="#DDF8FF"/>'
            '<rect x="458" y="0" width="110" height="1920" fill="#7FE4FF" opacity="0.26"/>'
            '<rect x="60" y="0" width="3" height="1920" fill="#2997FF" opacity="0.9"/>'
            '<rect x="86" y="0" width="2" height="1920" fill="#FF4FCB" opacity="0.7"/>'
            "</g></g>"
        )
        scan = (
            f'<g opacity="0">{fade_anim(begin + 0.03, 1.16, 0.9, 0.62)}'
            "<g>"
            f'<animateTransform attributeName="transform" type="translate" values="0 -90;0 1990" '
            f'begin="{fmt(begin + 0.03)}s" dur="1.16s" fill="freeze" calcMode="spline" keySplines="0.25 0.6 0.35 1"/>'
            '<rect x="0" y="0" width="1080" height="64" fill="#2997FF" opacity="0.22"/>'
            '<rect x="0" y="62" width="1080" height="4" fill="#DDF8FF"/>'
            '<rect x="0" y="74" width="1080" height="2" fill="#55E6FF" opacity="0.7"/>'
            "</g></g>"
        )
        ring_x = 860 if odd else 220
        focus = (
            f'<g opacity="0">{fade_anim(begin + 0.05, 1.24, 0.88, 0.56)}'
            f'<g transform="translate({ring_x} 1180)"><g>'
            '<animateTransform attributeName="transform" type="scale" '
            'values="0.32 0.32;1.05 1.05;1.55 1.55" keyTimes="0;0.58;1" '
            f'begin="{fmt(begin + 0.05)}s" dur="1.24s" fill="freeze" calcMode="spline" '
            'keySplines="0.16 1 0.3 1;0.3 0.8 0.4 1"/>'
            '<circle cx="0" cy="0" r="210" fill="none" stroke="#7FE4FF" stroke-width="5" opacity="0.62"/>'
            '<circle cx="0" cy="0" r="132" fill="none" stroke="#DDF8FF" stroke-width="3" opacity="0.76"/>'
            '<circle cx="0" cy="0" r="46" fill="none" stroke="#FF4FCB" stroke-width="2" opacity="0.7"/>'
            '<path d="M -232 0 H 232 M 0 -232 V 232" stroke="#BFEFFF" stroke-width="2" opacity="0.42"/>'
            "</g></g></g>"
        )
        return (
            '<g data-theme-transition="xdr-noir::launch-screen-switch">'
            + glass + scan + focus + "</g>"
        )

    if theme == "orvane-swiss":
        begin = base + 0.04
        slab_x = -980 if odd else 1120
        slab_end = 1160 if odd else -1020
        grid_lines = "".join(
            f'<path d="M {x} 0 V 1920" stroke="{p["ink"]}" stroke-width="2" opacity="0.44"/>'
            for x in (90, 260, 430, 600, 770, 940)
        )
        slab = (
            f'<g opacity="0">{fade_anim(begin, 1.34, 0.98, 0.74)}'
            "<g>"
            f'<animateTransform attributeName="transform" type="translate" values="{slab_x} 0;{slab_end} 0" '
            f'begin="{fmt(begin)}s" dur="1.34s" fill="freeze" calcMode="spline" keySplines="0.18 0.86 0.28 1"/>'
            f'<rect x="0" y="0" width="900" height="1920" fill="{p["panel2"]}"/>'
            f'<rect x="0" y="0" width="900" height="16" fill="{p["ink"]}"/>'
            + grid_lines
            + f'<rect x="0" y="180" width="900" height="3" fill="{p["ink"]}"/>'
            + f'<rect x="0" y="1680" width="900" height="3" fill="{p["ink"]}"/>'
            + text(56, 1120, f"{screen + 1:02d}", 430, p["accent"], 700, "start", SANS, -18)
            + f'<rect x="52" y="1196" width="480" height="12" fill="{p["ink"]}"/>'
            + text(56, 1300, "SPECIMEN / REFLOW", 54, p["ink"], 700, "start", MONO, 2)
            + "</g></g>"
        )
        rules = []
        for index, (y, color, width) in enumerate(
            ((322, p["ink"], 3), (576, p["ink"], 2), (832, p["accent"], 9), (1396, p["ink"], 2), (1588, p["accent"], 5))
        ):
            direction = 1 if (odd ^ (index % 2 == 1)) else -1
            rules.append(
                f'<g opacity="0">{fade_anim(begin + 0.03 + index * 0.025, 1.08, 0.92, 0.62)}'
                "<g>"
                f'<animateTransform attributeName="transform" type="translate" '
                f'values="{-1180 * direction} 0;{1180 * direction} 0" '
                f'begin="{fmt(begin + 0.03 + index * 0.025)}s" dur="1.08s" fill="freeze" '
                'calcMode="spline" keySplines="0.16 1 0.3 1"/>'
                f'<rect x="0" y="{y}" width="1080" height="{width}" fill="{color}"/>'
                "</g></g>"
            )
        tabs = []
        for index, (x, color, height) in enumerate(
            ((88, p["accent"], 280), (204, p["ink"], 216), (320, "#7D9788", 248))
        ):
            delay = begin + 0.04 + index * 0.07
            tabs.append(
                f'<g opacity="0">{fade_anim(delay, 1.18, 0.96, 0.78)}'
                "<g>"
                f'<animateTransform attributeName="transform" type="translate" '
                f'values="0 -340;0 18;0 -10" keyTimes="0;0.68;1" '
                f'begin="{fmt(delay)}s" dur="1.18s" fill="freeze" calcMode="spline" '
                'keySplines="0.16 1 0.3 1;0.3 0.8 0.4 1"/>'
                f'<rect x="{x}" y="0" width="86" height="{height}" fill="{color}"/>'
                f'<rect x="{x + 26}" y="26" width="34" height="8" fill="{p["on_accent"]}" opacity="0.72"/>'
                "</g></g>"
            )
        return (
            '<g data-theme-transition="orvane-swiss::grid-bookmark">'
            + slab + "".join(rules) + "".join(tabs) + "</g>"
        )

    if theme == "quad-montage":
        begin = base + 0.04
        orange = p["accent"]
        paper = p["panel2"]
        ink = p["ink"]
        direction = 1 if odd else -1
        ribbon = (
            f'<g opacity="0">{fade_anim(begin, 1.02, 0.96, 0.56)}'
            "<g>"
            f'<animateTransform attributeName="transform" type="translate" '
            f'values="{-1280 * direction} 0;{1280 * direction} 0" '
            f'begin="{fmt(begin)}s" dur="1.02s" fill="freeze" calcMode="spline" keySplines="0.16 1 0.3 1"/>'
            f'<polygon points="0,0 760,0 1020,196 260,196" fill="{orange}"/>'
            f'<polygon points="0,132 640,132 760,252 120,252" fill="{ink}" opacity="0.9"/>'
            f'<polygon points="80,20 420,20 472,76 132,76" fill="{paper}" opacity="0.88"/>'
            "</g></g>"
        )
        window = (
            f'<g opacity="0">{fade_anim(begin + 0.04, 1.12, 0.98, 0.64)}'
            f'<g transform="translate({-660 if odd else 1120} {780 if not odd else 880}) rotate({-5 if odd else 4})">'
            "<g>"
            '<animateTransform attributeName="transform" type="translate" '
            f'values="0 440;0 0;0 -28" keyTimes="0;0.64;1" '
            f'begin="{fmt(begin + 0.04)}s" dur="1.12s" fill="freeze" calcMode="spline" '
            'keySplines="0.16 1 0.3 1;0.3 0.8 0.4 1"/>'
            f'<rect width="620" height="420" rx="26" fill="{paper}" stroke="{ink}" stroke-width="6"/>'
            f'<rect width="620" height="72" rx="26" fill="{ink}"/>'
            f'<circle cx="46" cy="36" r="10" fill="{orange}"/><circle cx="82" cy="36" r="10" fill="{paper}"/><circle cx="118" cy="36" r="10" fill="{paper}"/>'
            + text(156, 48, "BUILD / SHIP / REPEAT", 24, paper, 700, "start", MONO, 1.2)
            + f'<rect x="42" y="122" width="420" height="26" fill="{orange}"/>'
            + f'<rect x="42" y="176" width="520" height="16" fill="{ink}" opacity="0.22"/>'
            + f'<rect x="42" y="216" width="460" height="16" fill="{ink}" opacity="0.18"/>'
            + f'<rect x="42" y="272" width="310" height="86" rx="18" fill="{ink}"/>'
            + text(196, 330, "APPROVED", 34, paper, 700, "middle", MONO, 1.2)
            + "</g></g></g>"
        )
        tape = (
            f'<g opacity="0">{fade_anim(begin + 0.02, 0.96, 0.9, 0.52)}'
            "<g>"
            f'<animateTransform attributeName="transform" type="rotate" values="-10;4;-10" keyTimes="0;0.45;1" '
            f'begin="{fmt(begin + 0.02)}s" dur="0.96s" fill="freeze"/>'
            f'<rect x="140" y="1390" width="840" height="92" fill="{orange}" stroke="{ink}" stroke-width="5"/>'
            f'<path d="M 180 1436 H 920" stroke="{paper}" stroke-width="5" stroke-dasharray="26 18" opacity="0.8"/>'
            "</g></g>"
        )
        slap = (
            f'<g opacity="0">{fade_anim(begin + 0.08, 1.0, 0.94, 0.58)}'
            '<g transform="translate(742 480)">'
            '<g><animateTransform attributeName="transform" type="scale" '
            'values="0.2 0.2;1.15 1.15;1 1" keyTimes="0;0.65;1" '
            f'begin="{fmt(begin + 0.08)}s" dur="1s" fill="freeze" calcMode="spline" '
            'keySplines="0.16 1 0.3 1;0.3 0.8 0.4 1"/>'
            f'<circle r="116" fill="{orange}" stroke="{ink}" stroke-width="8"/>'
            f'<path d="M -56 4 L -12 50 L 64 -48" fill="none" stroke="{paper}" stroke-width="20" stroke-linecap="round" stroke-linejoin="round"/>'
            "</g></g></g>"
        )
        return (
            '<g data-theme-transition="quad-montage::collage-paste">'
            + ribbon + window + tape + slap + "</g>"
        )

    if theme == "kern-type":
        begin = base + 0.04
        direction = 1 if odd else -1
        cobalt = p["accent"]
        lime = p["accent2"]
        paper = p["ink"]
        glyph_x = -620 if odd else 1220
        glyph_end = 1180 if odd else -680
        glyph = (
            f'<g opacity="0">{fade_anim(begin, 1.1, 0.92, 0.56)}'
            "<g>"
            f'<animateTransform attributeName="transform" type="translate" values="{glyph_x} 0;{glyph_end} 0" '
            f'begin="{fmt(begin)}s" dur="1.1s" fill="freeze" calcMode="spline" keySplines="0.16 1 0.3 1"/>'
            + kern_text(0, 1460, "K" if odd else "R", 1560, cobalt, 800, 0.72)
            + kern_text(610, 900, "X", 700, paper, 800, 0.74)
            + "</g></g>"
        )
        slab = (
            f'<g opacity="0">{fade_anim(begin + 0.02, 1.06, 0.92, 0.56)}'
            "<g>"
            f'<animateTransform attributeName="transform" type="translate" '
            f'values="{1280 * direction} 0;{-1280 * direction} 0" '
            f'begin="{fmt(begin + 0.02)}s" dur="1.06s" fill="freeze" calcMode="spline" keySplines="0.16 1 0.3 1"/>'
            f'<rect x="0" y="0" width="390" height="1920" fill="{cobalt}"/>'
            f'<rect x="470" y="0" width="132" height="1920" fill="{lime}"/>'
            f'<rect x="640" y="0" width="54" height="1920" fill="{paper}"/>'
            "</g></g>"
        )
        slash = (
            f'<g opacity="0">{fade_anim(begin + 0.04, 0.94, 0.96, 0.54)}'
            '<g><animateTransform attributeName="transform" type="translate" '
            f'values="{-1300 * direction} 0;{1300 * direction} 0" '
            f'begin="{fmt(begin + 0.04)}s" dur="0.94s" fill="freeze" '
            'calcMode="spline" keySplines="0.16 1 0.3 1"/>'
            f'<polygon points="0,1380 1480,190 1560,370 80,1560" fill="{lime}"/>'
            f'<polygon points="0,1080 1260,20 1310,110 50,1170" fill="{paper}" opacity="0.9"/>'
            "</g></g>"
        )
        stamp = (
            f'<g opacity="0">{fade_anim(begin + 0.1, 1.0, 0.94, 0.58)}'
            '<g transform="translate(846 1320)"><g>'
            '<animateTransform attributeName="transform" type="scale" values="0.12 0.12;1.2 1.2;1 1" '
            f'keyTimes="0;0.62;1" begin="{fmt(begin + 0.1)}s" dur="1s" fill="freeze" calcMode="spline" '
            'keySplines="0.16 1 0.3 1;0.3 0.8 0.4 1"/>'
            f'<rect x="-130" y="-130" width="260" height="260" fill="{paper}"/>'
            f'<rect x="-96" y="-96" width="192" height="192" fill="{cobalt}"/>'
            + kern_text(-62, 48, f"{screen:02d}", 172, paper, 800, 0.78)
            + "</g></g></g>"
        )
        return (
            '<g data-theme-transition="kern-type::glyph-slice">'
            + glyph + slab + slash + stamp + "</g>"
        )

    if theme == "shutter-spread":
        begin = base + 0.04
        on_red = screen in (1, 3, 5, 7, 8)
        slat_fill = p["on_accent"] if on_red else p["panel2"]
        edge = p["accent"] if on_red else p["ink"]
        gate = (
            f'<g opacity="0">{fade_anim(begin, 1.38, 0.98, 0.78)}'
            '<g>'
        )
        slats = []
        for index in range(12):
            delay = begin + index * 0.038
            cx = index * 90 + 45
            slats.append(
                f'<g transform="translate({cx} 960)">'
                "<g>"
                f'<animateTransform attributeName="transform" type="scale" '
                f'values="1 1;1 0.045;1 0.045;1 1" keyTimes="0;0.42;0.62;1" '
                f'begin="{fmt(delay)}s" dur="1.2s" fill="freeze" calcMode="spline" '
                'keySplines="0.22 0.8 0.2 1;0 0 1 1;0.24 0.8 0.2 1"/>'
                f'<rect x="-45" y="-960" width="90" height="1920" fill="{slat_fill}"/>'
                f'<rect x="-45" y="-960" width="90" height="1920" fill="none" stroke="{edge}" stroke-width="3" opacity="0.52"/>'
                f'<rect x="-45" y="-6" width="90" height="12" fill="{edge}" opacity="0.72"/>'
                "</g></g>"
            )
        slats.append(
            f'<rect x="0" y="0" width="1080" height="16" fill="{edge}" opacity="0.68"/>'
            f'<rect x="0" y="1904" width="1080" height="16" fill="{edge}" opacity="0.68"/>'
        )
        return (
            '<g data-theme-transition="shutter-spread::venetian-blinds">'
            + gate + "".join(slats) + "</g></g></g>"
        )

    if theme == "riso-print":
        begin = base + 0.04
        direction = 1 if odd else -1
        pink = p["accent"]
        blue = p["accent2"]
        pink_sheet = (
            f'<g opacity="0">{fade_anim(begin, 1.16, 0.82, 0.58)}'
            f'<g transform="rotate({-5 if odd else 4} 540 960)">'
            "<g>"
            f'<animateTransform attributeName="transform" type="translate" values="{-1180 * direction} 0;{1180 * direction} 0" '
            f'begin="{fmt(begin)}s" dur="1.16s" fill="freeze" calcMode="spline" keySplines="0.16 1 0.3 1"/>'
            f'<rect x="0" y="0" width="760" height="1920" fill="{pink}" opacity="0.68"/>'
            f'<rect x="760" y="0" width="36" height="1920" fill="{blue}" opacity="0.72"/>'
            "</g></g></g>"
        )
        blue_sheet = (
            f'<g opacity="0">{fade_anim(begin + 0.04, 1.16, 0.82, 0.58)}'
            f'<g transform="rotate({4 if odd else -5} 540 960)">'
            "<g>"
            f'<animateTransform attributeName="transform" type="translate" values="{1180 * direction} 0;{-1180 * direction} 0" '
            f'begin="{fmt(begin + 0.04)}s" dur="1.16s" fill="freeze" calcMode="spline" keySplines="0.16 1 0.3 1"/>'
            f'<rect x="320" y="0" width="760" height="1920" fill="{blue}" opacity="0.72"/>'
            f'<rect x="286" y="0" width="34" height="1920" fill="{pink}" opacity="0.76"/>'
            "</g></g></g>"
        )
        roller = (
            f'<g opacity="0">{fade_anim(begin + 0.03, 1.14, 0.96, 0.64)}'
            "<g>"
            '<animateTransform attributeName="transform" type="translate" values="0 -360;0 1980" '
            f'begin="{fmt(begin + 0.03)}s" dur="1.14s" fill="freeze" calcMode="spline" keySplines="0.25 0.6 0.35 1"/>'
            f'<rect x="0" y="0" width="1080" height="248" fill="{p["bg"]}"/>'
            f'<rect x="0" y="20" width="1080" height="208" fill="{p["ink"]}"/>'
            f'<rect x="0" y="62" width="1080" height="28" fill="{pink}"/>'
            f'<rect x="0" y="108" width="1080" height="22" fill="{blue}"/>'
            f'<rect x="0" y="158" width="1080" height="16" fill="{p["bg"]}" opacity="0.46"/>'
            f'<circle cx="72" cy="124" r="76" fill="{p["panel2"]}" stroke="{p["ink"]}" stroke-width="8"/>'
            f'<circle cx="1008" cy="124" r="76" fill="{p["panel2"]}" stroke="{p["ink"]}" stroke-width="8"/>'
            "</g></g>"
        )
        dots = []
        for index in range(18):
            angle = index * 20
            rad = math.radians(angle)
            dots.append(
                f'<circle cx="{fmt(900 + 156 * math.cos(rad))}" cy="{fmt(1380 + 156 * math.sin(rad))}" '
                f'r="{14 if index % 3 == 0 else 8}" fill="{pink if index % 2 else blue}"/>'
            )
        rosette = (
            f'<g opacity="0">{fade_anim(begin + 0.1, 1.08, 0.9, 0.6)}'
            '<g transform="translate(900 1380)"><g>'
            '<animateTransform attributeName="transform" type="rotate" values="0;140;250" keyTimes="0;0.62;1" '
            f'begin="{fmt(begin + 0.1)}s" dur="1.08s" fill="freeze" calcMode="spline" '
            'keySplines="0.16 1 0.3 1;0.3 0.8 0.4 1"/>'
            '<g transform="translate(-900 -1380)">' + "".join(dots) + "</g>"
            f'<circle r="62" fill="{p["bg"]}" stroke="{p["ink"]}" stroke-width="8"/>'
            f'<path d="M -34 0 H 34 M 0 -34 V 34" stroke="{pink}" stroke-width="9"/>'
            "</g></g></g>"
        )
        return (
            '<g data-theme-transition="riso-print::dual-plate-press">'
            + pink_sheet + blue_sheet + roller + rosette + "</g>"
        )

    if theme == "dial-index":
        begin = base + 0.04
        cx, cy = 540, 960
        ticks = "".join(
            f'<path d="M {fmt(560 * math.cos(math.radians(angle)))} {fmt(560 * math.sin(math.radians(angle)))} '
            f'L {fmt((640 if index % 5 == 0 else 610) * math.cos(math.radians(angle)))} '
            f'{fmt((640 if index % 5 == 0 else 610) * math.sin(math.radians(angle)))}" '
            f'stroke="{p["ink"]}" stroke-width="{7 if index % 5 == 0 else 3}" opacity="0.64"/>'
            for index, angle in enumerate(range(0, 360, 15))
        )
        dial = (
            f'<g opacity="0">{fade_anim(begin, 1.26, 0.9, 0.62)}'
            f'<g transform="translate({cx} {cy})"><g>'
            '<animateTransform attributeName="transform" type="rotate" values="-24;0;18" keyTimes="0;0.64;1" '
            f'begin="{fmt(begin)}s" dur="1.26s" fill="freeze" calcMode="spline" '
            'keySplines="0.16 1 0.3 1;0.3 0.8 0.4 1"/>'
            f'<circle r="720" fill="none" stroke="{p["line"]}" stroke-width="28" opacity="0.78"/>'
            f'<circle r="644" fill="none" stroke="{p["accent"]}" stroke-width="7" opacity="0.72"/>'
            f'<circle r="520" fill="none" stroke="{p["line"]}" stroke-width="4" opacity="0.72"/>'
            + ticks
            + "</g></g></g>"
        )
        needle = (
            f'<g opacity="0">{fade_anim(begin + 0.03, 1.14, 0.98, 0.64)}'
            f'<g transform="translate({cx} {cy})"><g transform="rotate({-150 if odd else -118})">'
            f'<animateTransform attributeName="transform" type="rotate" values="{-150 if odd else -118} 0 0;{64 if odd else 38} 0 0" '
            f'begin="{fmt(begin + 0.03)}s" dur="1.14s" fill="freeze" calcMode="spline" keySplines="0.16 1 0.3 1"/>'
            f'<rect x="-8" y="-760" width="16" height="760" rx="8" fill="{p["accent"]}"/>'
            f'<polygon points="-26,-760 0,-840 26,-760" fill="{p["accent"]}"/>'
            f'<circle r="34" fill="{p["ink"]}"/>'
            f'<circle r="15" fill="{p["accent"]}"/>'
            "</g></g></g>"
        )
        lens = (
            f'<g opacity="0">{fade_anim(begin + 0.06, 1.26, 0.74, 0.6)}'
            f'<g transform="translate(830 {360 if not odd else 1560})">'
            '<g><animateTransform attributeName="transform" type="scale" '
            'values="0.4 0.4;1.05 1.05;1.32 1.32" keyTimes="0;0.62;1" '
            f'begin="{fmt(begin + 0.06)}s" dur="1.26s" fill="freeze" calcMode="spline" '
            'keySplines="0.16 1 0.3 1;0.3 0.8 0.4 1"/>'
            '<ellipse rx="210" ry="74" fill="none" stroke="#FFFFFF" stroke-width="9" opacity="0.76"/>'
            f'<ellipse rx="138" ry="42" fill="none" stroke="{p["accent"]}" stroke-width="5" opacity="0.68"/>'
            "</g></g></g>"
        )
        cards = []
        for index, label in enumerate(("2026", "NOW", "2027")):
            delay = begin + 0.06 + index * 0.08
            cards.append(
                f'<g opacity="0">{fade_anim(delay, 1.06, 0.94, 0.58)}'
                f'<g transform="translate({64 + index * 334} 1436)">'
                "<g>"
                f'<animateTransform attributeName="transform" type="translate" values="0 340;0 0;0 -16" '
                f'keyTimes="0;0.64;1" begin="{fmt(delay)}s" dur="1.06s" fill="freeze" '
                'calcMode="spline" keySplines="0.16 1 0.3 1;0.3 0.8 0.4 1"/>'
                f'<rect width="300" height="168" rx="22" fill="{p["panel2"]}" stroke="{p["line"]}" stroke-width="4"/>'
                + text(150, 100, label, 74, p["ink"], 700, "middle", SANS, -4)
                + f'<rect x="24" y="132" width="252" height="6" rx="3" fill="{p["accent"]}"/>'
                "</g></g></g>"
            )
        return (
            '<g data-theme-transition="dial-index::dial-sweep">'
            + dial + needle + lens + "".join(cards) + "</g>"
        )

    return ""


def page_plan(data: dict) -> list[str]:
    pages = ["annual"]
    if profile_content(data):
        pages.append("profile")
    pages.extend(["annual"] * 8)
    pages.append("outlook")
    return pages


def page_count(data: dict) -> int:
    return len(page_plan(data))


def shift_svg_begin(svg: str, delta: float) -> str:
    if not delta:
        return svg
    return re.sub(
        r'begin="([0-9.]+)s"',
        lambda match: f'begin="{fmt(round(float(match.group(1)) + delta, 2))}s"',
        svg,
    )


def build_pages(theme: str, data: dict, static: bool) -> list[str]:
    renderer = SCREEN_RENDERERS[theme]
    pages = []
    slot = 0

    def with_guide(body: str, page_slot: int, visual_screen: int) -> str:
        base = page_slot * SCREEN_SECONDS
        extras = ""
        if visual_screen == 5:
            extras += theme_index_stage(theme, data, base, static)
        extras += theme_new_stickers(theme, page_slot, visual_screen, base, static, data)
        if static:
            return body + extras
        extras += theme_micro_interactions(theme, visual_screen, base, static, data)
        if theme == "parasol-passing":
            transition = (
                page_transition(
                    theme,
                    visual_screen,
                    base,
                    static,
                    data=data,
                    slot=page_slot,
                )
                if page_slot > 0
                else ""
            )
            ambient = parasol_timeline_ambient(visual_screen, base) if page_slot > 0 else ""
            return body + extras + transition + parasol_leaf_guide(page_slot, base, static) + ambient
        if page_slot > 0:
            return (
                body
                + extras
                + theme_signature_motion(theme, visual_screen, base, static, data)
                + page_transition(theme, visual_screen, base, static, data=data, slot=page_slot)
            )
        return body + extras

    cover = renderer(0, data, static)
    if not static and slot != 0:
        cover = shift_svg_begin(cover, slot * SCREEN_SECONDS)
    pages.append(with_guide(cover, slot, 0))
    slot += 1
    if profile_content(data):
        pages.append(with_guide(draw_profile_page(theme, data, static, slot * SCREEN_SECONDS), slot, 0))
        slot += 1
    for phase in range(1, 9):
        body = renderer(phase, data, static)
        if not static and slot != phase:
            body = shift_svg_begin(body, (slot - phase) * SCREEN_SECONDS)
        pages.append(with_guide(body, slot, phase))
        slot += 1
    pages.append(with_guide(draw_outlook_page(theme, data, static, slot * SCREEN_SECONDS), slot, 9))
    return pages


def build_long_svg(theme: str, data: dict, static: bool = False) -> str:
    screens = [(SCREEN * index, body) for index, body in enumerate(build_pages(theme, data, static))]
    height = SCREEN * len(screens)
    cover = palette(theme, 0)
    content = "".join(f'<g transform="translate(0 {offset})">{screen}</g>' for offset, screen in screens)
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 {WIDTH} {height}" '
        f'style="display:block;width:100%;line-height:0;">'
        f'<rect width="{WIDTH}" height="{height}" fill="{cover["bg"]}"/>{content}</svg>'
    )
    return localize_snapshot_copy(svg, data, theme)


def parasol_ambient_leaves(screen: int) -> str:
    colors = ["#C8442A", "#DD6A35", "#E9893F", "#718B76"]
    outputs = []
    for index in range(2):
        left = (screen + index) % 2 == 0
        x = 20 + ((screen + index) % 3) * 4 if left else 1036 - ((screen + index) % 3) * 4
        size = 22 + ((screen + index * 2) % 3) * 5
        color = colors[(screen + index) % 4]
        dur = 14 + ((screen * 2 + index * 3) % 6)
        begin = 0.4 + ((screen * 0.7 + index * 2.1) % 2.4)
        sway = 16 + ((screen + index) % 3) * 8
        drift = sway if left else -sway
        translate_values = f"0 -80;{drift} 420;{-drift} 980;{drift} 1500;{fmt(drift * 0.4)} 1980"
        outputs.append(
            f'<g transform="translate({fmt(x)} 0)" opacity="0">'
            f'<animate attributeName="opacity" values="0;0.88;0.88;0" keyTimes="0;0.12;0.86;1" begin="{fmt(begin)}s" dur="{dur}s" repeatCount="indefinite"/>'
            "<g>"
            f'<animateTransform attributeName="transform" type="translate" values="{translate_values}" keyTimes="0;0.22;0.5;0.78;1" begin="{fmt(begin)}s" dur="{dur}s" repeatCount="indefinite" calcMode="spline" keySplines="0.35 0 0.3 1;0.4 0 0.3 1;0.4 0 0.3 1;0.3 0 0.4 1"/>'
            "<g>"
            f'<animateTransform attributeName="transform" type="rotate" values="0;150;300;460;600" begin="{fmt(begin)}s" dur="{dur}s" repeatCount="indefinite"/>'
            + parasol_leaf(0, 0, size, color, 0, 1.0)
            + "</g></g></g>"
        )
    if screen in (9, 10):
        cx = 824 if screen == 9 else 252
        outputs.append(
            f'<g transform="translate({cx} 1460)" opacity="0.24">'
            f'<ellipse cx="0" cy="0" rx="152" ry="24" fill="#FFF2CC">'
            f'<animate attributeName="opacity" values="0.18;0.58;0.18" begin="{0.4 + (screen - 9) * 0.8:.2f}s" dur="4.8s" repeatCount="indefinite" calcMode="spline" keySplines="0.4 0 0.2 1;0.4 0 0.2 1"/>'
            '<animateTransform attributeName="transform" type="translate" values="-18 0;18 -6;-18 0" keyTimes="0;0.5;1" dur="5.2s" repeatCount="indefinite" calcMode="spline" keySplines="0.4 0 0.2 1;0.4 0 0.2 1"/>'
            "</ellipse></g>"
        )
        outputs.append(
            '<g opacity="0.72">'
            '<g><animateTransform attributeName="transform" type="translate" values="0 0;-16 8;8 -6;0 0" keyTimes="0;0.33;0.66;1" dur="6.2s" repeatCount="indefinite" calcMode="spline" keySplines="0.4 0 0.2 1;0.4 0 0.2 1;0.4 0 0.2 1"/>'
            f'<polygon points="884,320 1006,286 958,342 946,322" fill="#F8EFD9" stroke="#8F4A33" stroke-width="3" opacity="0.86"/>'
            '<polygon points="946,322 1006,286 958,342" fill="#E7B383" opacity="0.86"/></g></g>'
        )
    return "".join(outputs)


def ambient_overlay(theme: str, screen: int) -> str:
    p = palette(theme, screen)
    x = 1037
    y = 106
    if theme == "parasol-passing":
        return parasol_ambient_leaves(screen)
    if theme == "orvane-swiss":
        shape = (
            f'<circle cx="{x}" cy="{y}" r="8" fill="none" stroke="{p["accent"]}" stroke-width="2.5"/>'
            f'<path d="M {x - 11} {y} H {x + 11} M {x} {y - 11} V {y + 11}" '
            f'stroke="{p["accent"]}" stroke-width="2.5"/>'
        )
    elif theme == "quad-montage":
        shape = f'<rect x="{x - 7}" y="{y - 7}" width="14" height="14" fill="{p["accent"]}"/>'
    elif theme == "kern-type":
        shape = f'<rect x="{x - 3}" y="{y - 13}" width="6" height="26" fill="{p["accent2"]}"/>'
    elif theme == "shutter-spread":
        shape = f'<rect x="{x - 5}" y="{y - 12}" width="10" height="24" fill="{p["accent"]}"/>'
    elif theme == "riso-print":
        shape = (
            f'<circle cx="{x}" cy="{y}" r="8" fill="{p["accent"]}"/>'
            f'<circle cx="{x + 4}" cy="{y - 3}" r="7" fill="none" stroke="{p["accent2"]}" stroke-width="2"/>'
        )
    elif theme == "dial-index":
        shape = f'<rect x="{x - 3}" y="{y - 12}" width="6" height="24" rx="3" fill="{p["accent"]}"/>'
    else:
        shape = (
            f'<circle cx="{x}" cy="{y}" r="5" fill="{p["accent2"]}"/>'
            f'<circle cx="{x}" cy="{y}" r="11" fill="none" stroke="{p["accent"]}" stroke-width="2" opacity="0.62"/>'
        )
    duration = 3.2 + (screen % 4) * 0.35
    return (
        '<g opacity="0.74">'
        f'<g><animateTransform attributeName="transform" type="translate" values="0 0;0 9;0 0" '
        f'begin="0s" dur="{duration:.2f}s" repeatCount="indefinite" calcMode="spline" '
        f'keyTimes="0;0.5;1" keySplines="0.4 0 0.2 1;0.4 0 0.2 1"/>{shape}</g>'
        f'<g opacity="0"><circle cx="{x + 1}" cy="{y + 40}" r="3" fill="{p["accent"]}"/>'
        f'<animate attributeName="opacity" values="0;1;0" begin="{0.35 + (screen % 3) * 0.55:.2f}s" '
        f'dur="{duration + 1.1:.2f}s" repeatCount="indefinite" calcMode="spline" '
        f'keyTimes="0;0.5;1" keySplines="0.4 0 0.2 1;0.4 0 0.2 1"/></g>'
        "</g>"
    )


def build_scroll_svg(theme: str, data: dict) -> str:
    """All pages are present immediately and readable while scrolling."""
    screens = [
        (SCREEN * index, body + ambient_overlay(theme, index))
        for index, body in enumerate(build_pages(theme, data, True))
    ]
    height = SCREEN * len(screens)
    cover = palette(theme, 0)
    content = "".join(f'<g transform="translate(0 {offset})">{screen}</g>' for offset, screen in screens)
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 {WIDTH} {height}" '
        f'style="display:block;width:100%;line-height:0;">'
        f'<rect width="{WIDTH}" height="{height}" fill="{cover["bg"]}"/>{content}</svg>'
    )
    return localize_snapshot_copy(svg, data, theme)


def build_cover_svg(theme: str, data: dict) -> str:
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 {WIDTH} {SCREEN}" '
        f'style="display:block;width:100%;height:100%;">'
        f"{SCREEN_RENDERERS[theme](0, data, True)}</svg>"
    )
    return localize_snapshot_copy(svg, data, theme)


def build_canvas(screen_count: int = 9) -> str:
    previous = 100.0
    steps = []
    for index in range(1, screen_count):
        begin = index * SCREEN_SECONDS
        percent = (index + 1) * 100.0
        steps.append(
            f'<animate attributeName="width" values="{previous:.1f}%;{percent:.1f}%" '
            f'begin="{begin:.0f}s" dur="0.9s" fill="freeze" restart="never" calcMode="spline" '
            f'keyTimes="0;1" keySplines="0.16 1 0.3 1"/>'
        )
        previous = percent
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {SCREEN}" width="100%" '
        f'style="display:block;max-width:none!important;pointer-events:none;">'
        + "".join(steps)
        + "</svg>"
    )


def build_scroll_article(long_svg: str, theme: str) -> str:
    cover_bg = palette(theme, 0)["bg"]
    return (
        f'<section style="overflow:hidden;line-height:0;text-align:center;background-color:{cover_bg};">'
        f"{long_svg}</section>"
    )


def build_timeline_article(long_svg: str, theme: str, screen_count: int = 9) -> str:
    cover_bg = palette(theme, 0)["bg"]
    return (
        f'<section style="overflow:hidden;line-height:0;text-align:center;background-color:{cover_bg};">'
        f'<section style="height:0;overflow:visible;line-height:0;width:100%;">{long_svg}</section>'
        f"{build_canvas(screen_count)}</section>"
    )


def build_wechat_growing_article(long_svg: str, canvas_svg: str, theme: str) -> str:
    cover_bg = palette(theme, 0)["bg"]
    return build_wechat_growing_fragment(
        long_svg,
        canvas_svg,
        background=cover_bg,
        margin_bottom=28,
    )


PREVIEW_TEMPLATE = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__ · __STYLE_NAME__</title>
<style>
  *{box-sizing:border-box}
  :root{--accent:__ACCENT__;--paper:__COVER_BG__;--ink:__INK__}
  body{margin:0;background:#0e0f11;color:#F4F1EA;font-family:-apple-system,'PingFang SC',sans-serif}
  .bar{position:sticky;top:0;z-index:5;display:flex;align-items:center;justify-content:center;gap:10px;padding:10px;background:#090a0c;border-bottom:1px solid #292b30;flex-wrap:wrap}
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
<main class="wrap"><div class="head"><h1>__TITLE__</h1><p>__STYLE_NAME__ · __SCREEN_COUNT__ 屏 · __MOTION_LABEL__</p></div><div id="art"></div><div class="tail">__TAIL__</div></main>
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
    msg.textContent='__COPY_STATUS__';
  }catch(error){msg.textContent='复制失败：'+error.message}
}
art.innerHTML=source;
</script></body></html>"""


def preview_html(title: str, theme: str, article: str, motion: str = "scroll", screen_count: int = 9) -> str:
    p = palette(theme, 0)
    if motion == "timeline":
        motion_label = f"定时展开 · 约 {max(1, screen_count * SCREEN_SECONDS - 3)} 秒"
        tail = "定时叙事版 · 页面会按时间顺序自动展开"
        copy_status = "已复制定时叙事版，可粘贴到公众号编辑器"
    elif motion == "growing":
        motion_label = f"公众号自动增长 · {screen_count * SCREEN_SECONDS} 秒展开"
        tail = "自动增长版 · 每 6 秒向下长高一屏；播完后保持完整长图，不循环、不回缩"
        copy_status = "已复制公众号自动增长版，可粘贴到公众号编辑器"
    else:
        motion_label = "手动滚动 · 装饰动画"
        tail = "主交付版 · 全页始终可滚动，内容不会等待计时器出现"
        copy_status = "已复制手动滚动版，可粘贴到公众号编辑器"
    return (
        PREVIEW_TEMPLATE.replace("__TITLE__", html.escape(title))
        .replace("__STYLE_NAME__", THEMES[theme]["name"])
        .replace("__SCREEN_COUNT__", str(screen_count))
        .replace("__MOTION_LABEL__", motion_label)
        .replace("__TAIL__", tail)
        .replace("__COPY_STATUS__", copy_status)
        .replace("__ACCENT__", p["accent"])
        .replace("__COVER_BG__", p["bg"])
        .replace("__INK__", p["ink"])
        .replace("__ARTICLE__", article.replace("</template", "<\\/template"))
    )


GALLERY_TEMPLATE = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>年度 AI 总结 · 新版风格库</title>
<style>
  *{box-sizing:border-box}
  body{margin:0;background:#0c0d0f;color:#F4F1EA;font-family:-apple-system,'PingFang SC',sans-serif}
  header{padding:44px max(24px,calc((100vw - 1440px)/2));border-bottom:1px solid #25282d}
  header .eyebrow{font:700 12px ui-monospace,Menlo,monospace;letter-spacing:.18em;color:#F36A48}
  header h1{margin:12px 0 8px;font-size:clamp(30px,4vw,62px);line-height:1.05;letter-spacing:-.04em}
  header p{max-width:880px;margin:0;color:#A6ABB4;font-size:15px;line-height:1.75}
  .meta{display:flex;gap:10px;flex-wrap:wrap;margin-top:22px}
  .pill{font:600 12px ui-monospace,Menlo,monospace;border:1px solid #343840;border-radius:999px;padding:7px 11px;color:#CACED6}
  .hero-actions{display:flex;gap:10px;flex-wrap:wrap;margin-top:22px}
  .hero-actions a{text-decoration:none;color:#F4F1EA;font-size:13px;font-weight:700;border:1px solid #3A3F47;border-radius:999px;padding:10px 16px}
  .hero-actions a.cta{background:#F2EFE6;color:#111;border-color:#F2EFE6}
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
  .actions{display:flex;gap:8px;margin-top:14px;flex-wrap:wrap}
  .actions a{flex:1;text-align:center;text-decoration:none;font-size:12px;font-weight:700;padding:9px 10px;border-radius:999px;border:1px solid #3A3F47;color:#E7E5DF}
  .actions a.primary{background:#F2EFE6;color:#111;border-color:#F2EFE6}
  .tag{position:absolute;top:12px;left:12px;z-index:2;padding:6px 9px;border-radius:999px;background:#F36A48;color:#fff;font:700 10px ui-monospace,Menlo,monospace;letter-spacing:.08em}
  .tag.secondary{background:#F2EFE6;color:#111}
  @media(max-width:1100px){.grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
  @media(max-width:620px){header{padding:30px 20px}.grid{grid-template-columns:1fr}.desc{min-height:auto}}
</style></head><body>
<header>
  <div class="eyebrow">YEAR IN AI / REBUILT STYLE LIBRARY</div>
  <h1>__HEADLINE__</h1>
  <p>__AGENT__ 的年度记录经过同一套确定性聚合，再进入 8 套原创视觉系统。每套同时提供公众号自动增长版、手动滚动版、定时叙事版与静态终态：自动增长版从首屏开始，每 6 秒向下长高一屏并最终停住。</p>
  <div class="hero-actions"><a class="cta" href="final/wechat-growing-preview.html">公众号自动增长版</a><a href="final/preview.html">手动滚动版</a><a href="final/timeline-preview.html">定时叙事版</a></div>
  <div class="meta"><span class="pill">__SCREEN_COUNT__ 屏</span><span class="pill">1080 × __HEIGHT__</span><span class="pill">纯矢量 · 无 JS 正文</span><span class="pill">自动增长 + 手动滚动 + 定时叙事 + 静态</span></div>
</header>
<main><div class="grid">__CARDS__</div></main>
</body></html>"""


def build_gallery(data: dict, selected: list[str] | None = None) -> str:
    selected_keys = selected or list(THEMES)
    cards = []
    for index, key in enumerate(selected_keys):
        meta = THEMES[key]
        tags = []
        if key == RECOMMENDED_THEME:
            tags.append('<span class="tag">本轮推荐</span>')
        elif index == 1:
            tags.append('<span class="tag secondary">编辑感</span>')
        cards.append(
            f'<article class="card{" recommended" if key == RECOMMENDED_THEME else ""}">'
            + "".join(tags)
            + f'<div class="cover"><img src="{key}/cover.svg" alt="{html.escape(meta["name"])} 封面"></div>'
            + f'<div class="body"><div class="top"><h2 class="name">{html.escape(meta["name"])}</h2><span class="en">{html.escape(meta["en"])}</span></div>'
            + f'<p class="desc">{html.escape(meta["summary"])}</p><div class="fit">{html.escape(meta["fit"])}</div>'
            + f'<div class="actions"><a class="primary" href="{key}/wechat-growing-preview.html">自动增长版</a>'
            + f'<a href="{key}/preview.html">手动滚动</a>'
            + f'<a href="{key}/timeline-preview.html">定时叙事</a></div></div></article>'
        )
    agent_name = (data.get("_agent") or {}).get("name") or data.get("agent", {}).get("name") or "AI Agent"
    headline = (
        "八种气质，来自八条视觉语法。"
        if len(selected_keys) == 8
        else f"{len(selected_keys)} 种气质，来自同一份年度记录。"
    )
    return (
        GALLERY_TEMPLATE.replace("__CARDS__", "".join(cards))
        .replace("__HEADLINE__", headline)
        .replace("__AGENT__", html.escape(str(agent_name)))
        .replace("__SCREEN_COUNT__", str(page_count(data)))
        .replace("__HEIGHT__", str(SCREEN * page_count(data)))
    )


def timeline(data: dict, theme: str) -> dict:
    names = ["封面"]
    if profile_content(data):
        names.append("关于我")
    names.extend(["年度尺度", "月度节奏", "时间去向", "核心项目", "产品索引", "工具、内容与实验", "逐日活跃", "明年继续", "AI 展望"])
    count = len(names)
    return {
        "title": data["title"],
        "style": theme,
        "style_name": THEMES[theme]["name"],
        "agent": (data.get("_agent") or {}).get("name") or data.get("agent", {}).get("name"),
        "primary_motion": "manual_scroll",
        "ambient_loops": count,
        "width": WIDTH,
        "height": SCREEN * count,
        "screens": [
            {"screen": index, "name": name, "start": float(index * SCREEN_SECONDS)}
            for index, name in enumerate(names)
        ],
        "total_seconds": round(count * SCREEN_SECONDS - 2.8, 1),
        "wechat_growing": {
            "initial_screens": 1,
            "screen_seconds": SCREEN_SECONDS,
            "growth_complete_seconds": (count - 1) * SCREEN_SECONDS,
            "settle_seconds": count * SCREEN_SECONDS,
            "width_start": "100%",
            "width_final": f"{count * 100}%",
            "loops": False,
            "freeze": True,
        },
    }


def render_theme(theme: str, data: dict, output_root: Path) -> dict:
    out = output_root / theme
    out.mkdir(parents=True, exist_ok=True)
    scroll_svg = build_scroll_svg(theme, data)
    timeline_svg = build_long_svg(theme, data, False)
    static_svg = build_long_svg(theme, data, True)
    cover_svg = build_cover_svg(theme, data)
    count = page_count(data)
    article = build_scroll_article(scroll_svg, theme)
    timeline_article = build_timeline_article(timeline_svg, theme, count)
    vector_timeline, vector_report = vectorize_svg_images(timeline_svg)
    growing_long, growing_canvas, growing_report = build_wechat_growing(
        vector_timeline,
        target_kb=640,
    )
    growing_article = build_wechat_growing_article(growing_long, growing_canvas, theme)
    preview = preview_html(data["title"], theme, article, motion="scroll", screen_count=count)
    timeline_preview = preview_html(
        data["title"], theme, timeline_article, motion="timeline", screen_count=count
    )
    growing_preview = preview_html(
        data["title"], theme, growing_article, motion="growing", screen_count=count
    )
    (out / "cover.svg").write_text(cover_svg, encoding="utf-8")
    (out / "long.svg").write_text(scroll_svg, encoding="utf-8")
    (out / "timeline-long.svg").write_text(timeline_svg, encoding="utf-8")
    (out / "static-long.svg").write_text(static_svg, encoding="utf-8")
    (out / "wechat-growing.svg").write_text(growing_long, encoding="utf-8")
    (out / "wechat-grow-canvas.svg").write_text(growing_canvas, encoding="utf-8")
    (out / "article.html").write_text(article, encoding="utf-8")
    (out / "timeline-article.html").write_text(timeline_article, encoding="utf-8")
    (out / "wechat-growing-article.html").write_text(growing_article, encoding="utf-8")
    (out / "preview.html").write_text(preview, encoding="utf-8")
    (out / "timeline-preview.html").write_text(timeline_preview, encoding="utf-8")
    (out / "wechat-growing-preview.html").write_text(growing_preview, encoding="utf-8")
    (out / "timeline.json").write_text(
        json.dumps(timeline(data, theme), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (out / "wechat-vector-report.json").write_text(
        json.dumps(vector_report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (out / "wechat-growing-report.json").write_text(
        json.dumps(growing_report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return {
        "theme": theme,
        "scroll_kb": round((out / "long.svg").stat().st_size / 1024),
        "timeline_kb": round((out / "timeline-long.svg").stat().st_size / 1024),
        "static_kb": round((out / "static-long.svg").stat().st_size / 1024),
        "wechat_growing_kb": growing_report["size_kb"],
        "wechat_growing_canvas_kb": growing_report["canvas_size_kb"],
        "wechat_growing_seconds": growing_report["settle_seconds"],
        "wechat_growing_screens": growing_report["screens"],
        "vectorized_assets": vector_report["replaced_images"],
        "article_kb": round((out / "article.html").stat().st_size / 1024),
    }


def prepare_final_copy(output_root: Path, data: dict, theme: str) -> Path:
    source = output_root / theme
    final_root = output_root / "final"
    final_root.mkdir(parents=True, exist_ok=True)
    files = (
        "cover.svg",
        "long.svg",
        "timeline-long.svg",
        "static-long.svg",
        "wechat-growing.svg",
        "wechat-grow-canvas.svg",
        "article.html",
        "timeline-article.html",
        "wechat-growing-article.html",
        "preview.html",
        "timeline-preview.html",
        "wechat-growing-preview.html",
        "timeline.json",
        "wechat-vector-report.json",
        "wechat-growing-report.json",
    )
    for filename in files:
        shutil.copy2(source / filename, final_root / filename)
    (final_root / "README.txt").write_text(
        "\n".join(
            [
                f"{data['title']}",
                f"Agent: {(data.get('_agent') or {}).get('name') or data.get('agent', {}).get('name')}",
                f"Primary style: {theme} / {THEMES[theme]['name']}",
                "",
                "WeChat default: wechat-growing-preview.html / wechat-growing-article.html.",
                "The auto-growing version shows screen 1 first, grows one screen every 6s,",
                "and freezes on the full 11-screen long image at about 66s (no loop, no shrink).",
                "",
                "Manual scroll: preview.html / article.html / long.svg.",
                "Timed narrative: timeline-preview.html / timeline-article.html / timeline-long.svg.",
                "Static fallback: static-long.svg.",
                "",
            ]
        ),
        encoding="utf-8",
    )
    return final_root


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
    parser.add_argument("--visibility", help="Optional JSON policy for show/hide/mask project decisions.")
    parser.add_argument("--gallery", action="store_true", help="Generate the visual style gallery")
    parser.add_argument("--agent", help="Override the Agent/platform name stored in the snapshot")
    parser.add_argument("--year", type=int, help="Override the calendar year stored in the snapshot")
    parser.add_argument(
        "--final-theme",
        choices=sorted(THEMES),
        default=RECOMMENDED_THEME,
        help="Theme copied to the ready-to-publish final directory",
    )
    args = parser.parse_args()

    raw_data = json.loads(Path(args.data).read_text(encoding="utf-8"))
    data = normalize_snapshot(raw_data, agent_override=args.agent, year_override=args.year)
    errors = validate_snapshot(data)
    if errors:
        raise SystemExit("Snapshot validation failed:\n- " + "\n- ".join(errors))
    policy = dict(data.get("project_visibility") or {})
    if args.visibility:
        policy.update(json.loads(Path(args.visibility).read_text(encoding="utf-8")))
    data = apply_project_visibility(data, policy)
    output_root = Path(args.out).resolve()
    output_root.mkdir(parents=True, exist_ok=True)
    selected = args.theme or list(THEMES)
    reports = [render_theme(theme, data, output_root) for theme in selected]
    final_theme = args.final_theme if args.final_theme in selected else selected[0]
    final_root = prepare_final_copy(output_root, data, final_theme)
    if args.gallery:
        (output_root / "gallery.html").write_text(
            build_gallery(data, selected=selected), encoding="utf-8"
        )
    manifest = {
        "title": data["title"],
        "agent": (data.get("_agent") or {}).get("name") or data.get("agent", {}).get("name"),
        "year": data.get("year"),
        "screens": page_count(data),
        "has_profile": bool(profile_content(data)),
        "motion_modes": {
            "primary": "manual-scroll",
            "primary_files": ["long.svg", "article.html", "preview.html"],
            "alternate": "timeline",
            "alternate_files": [
                "timeline-long.svg",
                "timeline-article.html",
                "timeline-preview.html",
            ],
            "wechat_growing": {
                "recommended_for_wechat": True,
                "files": [
                    "wechat-growing.svg",
                    "wechat-grow-canvas.svg",
                    "wechat-growing-article.html",
                    "wechat-growing-preview.html",
                ],
                "screen_seconds": SCREEN_SECONDS,
                "initial_screens": 1,
                "settle_seconds": page_count(data) * SCREEN_SECONDS,
                "final_height": SCREEN * page_count(data),
                "loops": False,
                "freeze": True,
                "pure_vector": True,
            },
            "static": ["static-long.svg"],
        },
        "final_theme": final_theme,
        "final_directory": str(final_root.relative_to(output_root)),
        "themes": reports,
        "visibility": data.get("_visibility", {}),
    }
    (output_root / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "output": str(output_root),
                "agent": manifest["agent"],
                "year": manifest["year"],
                "final_theme": final_theme,
                "motion": "manual-scroll + wechat-growing",
                "visibility": data.get("_visibility", {}),
                "themes": reports,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

