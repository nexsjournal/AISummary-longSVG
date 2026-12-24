#!/usr/bin/env python3
"""Convert a timeline-long.svg into a looping, single-screen WeChat slideshow SVG."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


DEFAULT_SCREEN_SECONDS = 6.0
DEFAULT_OPEN_SECONDS = 0.50
DEFAULT_CLOSE_SECONDS = 0.50


def _fmt(value: float, digits: int = 4) -> str:
    text = f"{value:.{digits}f}".rstrip("0").rstrip(".")
    if text.startswith("0."):
        text = text[1:]
    elif text.startswith("-0."):
        text = "-" + text[2:]
    return text or "0"


def _parse_attrs(tag: str) -> list[tuple[str, str]]:
    return re.findall(r'([A-Za-z_][A-Za-z0-9:_-]*)="([^"]*)"', tag)


def _attr_dict(attrs: list[tuple[str, str]]) -> dict[str, str]:
    return dict(attrs)


def _compact_path_data(svg: str) -> str:
    def compact(match: re.Match[str]) -> str:
        value = re.sub(r"\s+", " ", match.group(1)).strip()
        if re.search(r"[Aa]", value):
            return f' d="{value}"'
        value = re.sub(r"\s*([A-Za-z])\s*", r"\1", value)
        value = re.sub(r" (?=-)", "", value)
        value = re.sub(r"(?<![0-9])0\.", ".", value)
        return f' d="{value}"'

    return re.sub(r' d="([^"]*)"', compact, svg)


def _theme_palette(theme: str) -> dict[str, str]:
    try:
        from render_year_v2 import palette

        return palette(theme, 0)
    except Exception:
        fallbacks = {
            "xdr-noir": ("#000000", "#0C0C0F", "#F5F5F7", "#2997FF", "#FF4FCB", "#55E6FF"),
            "orvane-swiss": ("#F2EFE8", "#F7F4ED", "#17201D", "#DB4A32", "#1F4039", "#A7B6A9"),
            "quad-montage": ("#F2E7D5", "#F7EEDD", "#17120F", "#F35A2B", "#17120F", "#EED7B4"),
            "parasol-passing": ("#F4E4C7", "#F8EFD9", "#3D3328", "#D36D43", "#718B76", "#F1B17A"),
            "kern-type": ("#050505", "#0F0F10", "#F7F7EF", "#2457FF", "#D8FF00", "#F7F7EF"),
            "shutter-spread": ("#F3EFE7", "#E8E2D7", "#151515", "#F04D36", "#151515", "#FCF9F2"),
            "riso-print": ("#F4EEDF", "#FBF5E8", "#181818", "#FF3FA4", "#1A3D97", "#181818"),
            "dial-index": ("#F3F0E9", "#FAF7F1", "#151515", "#E34732", "#151515", "#B7B1A7"),
        }
        bg, panel, ink, accent, accent2, accent3 = fallbacks.get(
            theme, fallbacks["parasol-passing"]
        )
        return {
            "bg": bg,
            "panel": panel,
            "ink": ink,
            "accent": accent,
            "accent2": accent2,
            "accent3": accent3,
        }


def _extract_root(svg_text: str) -> tuple[str, str, str, list[tuple[str, str]]]:
    root_match = re.match(r"\s*(<svg\b[^>]*>)", svg_text)
    if not root_match:
        raise ValueError("输入不是完整的 SVG 文档")
    root_open = root_match.group(1)
    body_start = root_match.end()
    body_end = svg_text.rfind("</svg>")
    if body_end < body_start:
        raise ValueError("缺少 </svg> 结束标签")
    body = svg_text[body_start:body_end]
    view_box = re.search(r'viewBox="([^"]+)"', root_open)
    if not view_box:
        raise ValueError("输入 SVG 缺少 viewBox")
    direct_children: list[tuple[str, str]] = []
    pos = 0
    while pos < len(body):
        while pos < len(body) and body[pos].isspace():
            pos += 1
        if pos >= len(body):
            break
        if body.startswith("<!--", pos):
            end = body.find("-->", pos + 4)
            if end < 0:
                raise ValueError("SVG 注释未闭合")
            pos = end + 3
            continue
        opening = re.match(r"<([A-Za-z][A-Za-z0-9:_-]*)\b[^>]*>", body[pos:])
        if not opening:
            raise ValueError(f"无法解析顶层节点：{body[pos:pos + 60]}")
        name = opening.group(1)
        raw_open = opening.group(0)
        if raw_open.endswith("/>") or name in {
            "rect",
            "path",
            "circle",
            "ellipse",
            "line",
            "polygon",
            "polyline",
        }:
            direct_children.append((name, raw_open))
            pos += opening.end()
            continue
        if name != "g":
            raise ValueError(f"不支持的顶层节点 <{name}>")
        depth = 1
        content_start = pos + opening.end()
        end_pos = None
        for token in re.finditer(r"<g\b[^>]*>|</g>", body[content_start:]):
            if token.group(0).startswith("</g"):
                depth -= 1
            else:
                depth += 1
            if depth == 0:
                end_pos = content_start + token.end()
                break
        if end_pos is None:
            raise ValueError("顶层 <g> 未闭合")
        direct_children.append((name, body[pos:end_pos]))
        pos = end_pos
    return root_open, view_box.group(1), body, direct_children


def _build_cover_shapes(p: dict[str, str]) -> str:
    return (
        f'<rect width="1080" height="1920" fill="{p["panel"]}"/>'
        f'<path d="M0 1180L1080 760V1060L0 1480Z" fill="{p["accent"]}" opacity="0.92"/>'
        f'<path d="M0 1530L1080 1110V1160L0 1580Z" fill="{p["accent2"]}" opacity="0.68"/>'
        f'<circle cx="540" cy="588" r="214" fill="none" stroke="{p["ink"]}" stroke-width="3" opacity="0.12"/>'
        f'<circle cx="540" cy="588" r="142" fill="{p["accent3"]}" opacity="0.26"/>'
        f'<path d="M120 300H960M120 1640H960" stroke="{p["ink"]}" stroke-width="2" opacity="0.12"/>'
    )


def _cover_markup(
    p: dict[str, str],
    page_index: int,
    screen_seconds: float,
    open_seconds: float,
    close_seconds: float,
    period: float,
) -> str:
    shapes = _build_cover_shapes(p)
    vertical = page_index % 2 == 0
    if vertical:
        offscreen_open = "0 -1920"
        offscreen_close = "0 1920"
    else:
        offscreen_open = "-1080 0"
        offscreen_close = "1080 0"
    if page_index == 0:
        hold_seconds = screen_seconds - open_seconds - close_seconds
        close_end = screen_seconds - close_seconds
        open_start = period - close_seconds
        open_values = f"{offscreen_open};0 0;{offscreen_open}"
        open_times = f"0;{_fmt(open_start / period, 5)};1"
        open_splines = "0 0 1 1;0.2 0.75 0.2 1"
        close_values = f"{offscreen_close};{offscreen_close};0 0;0 0"
        close_times = (
            f"0;{_fmt(hold_seconds / period, 5)};"
            f"{_fmt(close_end / period, 5)};1"
        )
        close_splines = "0 0 1 1;0.2 0.75 0.2 1;0 0 1 1"
        duration = period
        begin = "0s"
        close_gate = (
            '<animate attributeName="opacity" values="0;1;0;0" '
            f'keyTimes="0;{_fmt(hold_seconds / period, 5)};'
            f'{_fmt(close_end / period, 5)};1" dur="{period:g}s" '
            'begin="0s" repeatCount="indefinite" calcMode="discrete"/>'
        )
    else:
        open_values = f"0 0;{offscreen_open};{offscreen_open}"
        open_times = f"0;{_fmt(open_seconds / screen_seconds, 5)};1"
        open_splines = "0.2 0.75 0.2 1;0 0 1 1"
        close_values = f"{offscreen_close};{offscreen_close};0 0"
        close_times = f"0;{_fmt((screen_seconds - close_seconds) / screen_seconds, 5)};1"
        close_splines = "0 0 1 1;0.2 0.75 0.2 1"
        duration = screen_seconds
        begin = f"{_fmt(screen_seconds - close_seconds)}s"
        close_gate = ""
    open_cover = (
        "<g>"
        + shapes
        + f'<animateTransform attributeName="transform" type="translate" values="{open_values}" '
        f'keyTimes="{open_times}" dur="{duration:g}s" begin="{begin}" repeatCount="indefinite" '
        f'calcMode="spline" keySplines="{open_splines}"/>'
        "</g>"
    )
    close_cover = (
        ('<g opacity="0">' + close_gate if close_gate else "<g>")
        + shapes
        + f'<animateTransform attributeName="transform" type="translate" values="{close_values}" '
        f'keyTimes="{close_times}" dur="{duration:g}s" begin="{begin}" repeatCount="indefinite" '
        f'calcMode="spline" keySplines="{close_splines}"/>'
        "</g>"
    )
    return close_cover + open_cover


def _shift_indefinite_begins(piece: str, delta: float) -> str:
    if not delta:
        return piece

    def repl(match: re.Match[str]) -> str:
        tag = match.group(0)
        if 'repeatCount="indefinite"' not in tag:
            return tag
        begin = re.search(r'begin="([0-9.]+)s"', tag)
        if begin:
            return tag.replace(
                begin.group(0),
                f'begin="{_fmt(float(begin.group(1)) + delta)}s"',
                1,
            )
        return tag[:-2] + f' begin="{_fmt(delta)}s"' + tag[-2:]

    return re.sub(r"<(?:animate|animateTransform)\b[^>]*/>", repl, piece)


def _ambient_markup(theme: str, page_index: int, screen_seconds: float) -> str:
    if theme == "parasol-passing":
        colors = ("#C8442A", "#DD6A35", "#E9893F", "#718B76")
        left = page_index % 2 == 0
        x = 46 if left else 1004
        y = 1748 - (page_index % 3) * 18
        rotation = -24 if left else 148
        drift = 12 if left else -12
        duration = 5.4 + (page_index % 4) * 0.3
        return (
            f'<g transform="translate({x} {y}) rotate({rotation})" opacity="0.78">'
            '<g><animateTransform attributeName="transform" type="translate" '
            f'values="0 0;{drift} -7;{-drift} 8;0 0" dur="{duration:.1f}s" '
            'repeatCount="indefinite" calcMode="spline" '
            'keySplines="0.4 0 0.2 1;0.4 0 0.2 1;0.4 0 0.2 1"/>'
            f'<path d="M0 0C8 -15 25 -17 40 -3C25 14 8 12 0 0Z" fill="{colors[page_index % 4]}"/>'
            '<path d="M-10 8C2 5 15 1 37 -3" fill="none" stroke="#7A3524" '
            'stroke-width="2" opacity="0.46"/></g></g>'
        )
    try:
        from render_year_v2 import ambient_overlay

        return _shift_indefinite_begins(
            ambient_overlay(theme, page_index), page_index * screen_seconds
        )
    except Exception:
        return ""


def _rewrite_animations(
    body: str,
    *,
    page_index: int,
    screen_seconds: float,
    close_seconds: float,
) -> tuple[str, int, int]:
    if page_index == 0:
        return body, 0, 0
    slot_start = page_index * screen_seconds
    cycle_seconds = screen_seconds
    cycle_begin = screen_seconds - close_seconds
    close_at = screen_seconds - close_seconds
    rewritten = 0
    compressed = 0

    def repl(match: re.Match[str]) -> str:
        nonlocal rewritten, compressed
        tag = match.group(0)
        attrs = _parse_attrs(tag)
        values_map = _attr_dict(attrs)
        if values_map.get("repeatCount") == "indefinite":
            return tag
        raw_values = [item for item in values_map.get("values", "").split(";") if item != ""]
        if not raw_values:
            return tag
        begin_match = re.fullmatch(r"([0-9.]+)s", values_map.get("begin", "0s"))
        dur_match = re.fullmatch(r"([0-9.]+)s", values_map.get("dur", "1s"))
        if not begin_match or not dur_match:
            return tag
        begin = float(begin_match.group(1))
        duration = float(dur_match.group(1))
        offset = max(0.0, begin - slot_start)
        start = offset
        end = start + duration
        if end > close_at:
            if start >= close_at:
                start = max(0.0, close_at - 0.05)
            duration = max(0.05, close_at - start)
            end = start + duration
            compressed += 1

        raw_key_times = values_map.get("keyTimes")
        if raw_key_times:
            key_times = [float(item) for item in raw_key_times.split(";")]
            if len(key_times) != len(raw_values):
                key_times = [i / (len(raw_values) - 1) for i in range(len(raw_values))]
        else:
            key_times = [i / (len(raw_values) - 1) for i in range(len(raw_values))]
        if key_times[0] != 0.0 or key_times[-1] != 1.0:
            span = key_times[-1] - key_times[0]
            if span <= 0:
                key_times = [i / (len(raw_values) - 1) for i in range(len(raw_values))]
            else:
                key_times = [(item - key_times[0]) / span for item in key_times]

        keep_spline = values_map.get("calcMode") == "spline"
        raw_splines = values_map.get("keySplines", "")
        if keep_spline:
            splines = [item for item in raw_splines.split(";") if item.strip()]
            if len(splines) != len(raw_values) - 1:
                splines = ["0.2 0.7 0.2 1"] * (len(raw_values) - 1)
        else:
            splines = ["0 0 1 1"] * (len(raw_values) - 1)
        if len(raw_values) == 1:
            return tag

        points: list[tuple[float, str]] = []
        segments: list[str] = []
        points.append((0.0, raw_values[0]))
        if start > 1e-4:
            points.append((start / cycle_seconds, raw_values[0]))
            segments.append("0 0 1 1")
        for index in range(1, len(raw_values)):
            points.append(
                ((start + key_times[index] * duration) / cycle_seconds, raw_values[index])
            )
            segments.append(splines[index - 1])
        points.append((1.0, raw_values[-1]))
        segments.append("0 0 1 1")
        if len(segments) != len(points) - 1:
            raise ValueError(
                f"keyframe 调度数量异常：points={len(points)} segments={len(segments)}"
            )

        new_key_times = [_fmt(time, 5) for time, _ in points]
        new_values = [value for _, value in points]
        new_splines = ";".join(segments)
        new_begin = f"{_fmt(cycle_begin)}s"

        output = {
            "attributeName": values_map.get("attributeName", "opacity"),
            "type": values_map.get("type"),
            "values": ";".join(new_values),
            "keyTimes": ";".join(new_key_times),
            "calcMode": "spline" if keep_spline else None,
            "keySplines": new_splines if keep_spline else None,
            "dur": f"{cycle_seconds:g}s",
            "begin": new_begin,
            "repeatCount": "indefinite",
        }
        tag_name = "animateTransform" if tag.startswith("<animateTransform") else "animate"
        ordered_keys = (
            ["attributeName", "type"]
            if tag_name == "animateTransform"
            else ["attributeName"]
        ) + [
            "values",
            "keyTimes",
            "calcMode",
            "keySplines",
            "dur",
            "begin",
            "repeatCount",
        ]
        fields = []
        for key in ordered_keys:
            value = output.get(key)
            if value is None or value == "":
                continue
            fields.append(f'{key}="{value}"')
        rewritten += 1
        return f"<{tag_name} {' '.join(fields)}/>"

    updated = re.sub(r"<(?:animate|animateTransform)\b[^>]*/>", repl, body)
    return updated, rewritten, compressed


def build_wechat_slideshow(
    timeline_svg: str,
    theme: str,
    *,
    screen_seconds: float = DEFAULT_SCREEN_SECONDS,
    open_seconds: float = DEFAULT_OPEN_SECONDS,
    close_seconds: float = DEFAULT_CLOSE_SECONDS,
    ambient: bool = True,
    compact_paths: bool = True,
    target_kb: int = 640,
) -> tuple[str, dict]:
    if screen_seconds <= 0 or open_seconds <= 0 or close_seconds <= 0:
        raise ValueError("时长参数必须大于 0")
    if open_seconds + close_seconds > screen_seconds:
        raise ValueError("转场总时长不能超过单屏时长")
    root_open, view_box, _body, children = _extract_root(timeline_svg)
    parts = [float(item) for item in view_box.replace(",", " ").split()]
    if len(parts) != 4:
        raise ValueError(f"无效 viewBox：{view_box}")
    width, height = int(parts[2]), int(parts[3])
    if width != 1080 or height % 1920:
        raise ValueError(f"需要 1080 宽且高度为 1920 倍数的长图，实际 {view_box}")
    page_groups = []
    background = "#F4E4C7"
    for name, raw in children:
        if name == "rect":
            fill = re.search(r'fill="([^"]+)"', raw)
            if fill:
                background = fill.group(1)
            continue
        if name != "g":
            continue
        match = re.match(r'<g\b[^>]*transform="translate\(0 ([0-9]+)\)"[^>]*>', raw)
        if not match:
            continue
        page_groups.append((int(match.group(1)), raw[match.end() : -4]))
    expected = height // 1920
    if len(page_groups) != expected:
        raise ValueError(f"页数不匹配：viewBox={expected}，实际={len(page_groups)}")
    for index, (offset, _) in enumerate(page_groups):
        if offset != index * 1920:
            raise ValueError(f"第 {index} 页偏移异常：{offset}")
    if compact_paths:
        timeline_svg_pages = [
            _compact_path_data(page_body) for _, page_body in page_groups
        ]
    else:
        timeline_svg_pages = [page_body for _, page_body in page_groups]

    palette = _theme_palette(theme)
    period = len(page_groups) * screen_seconds
    wrappers = []
    rewritten_total = 0
    compressed_total = 0
    for index, page_body in enumerate(timeline_svg_pages):
        converted, rewritten, compressed = _rewrite_animations(
            page_body,
            page_index=index,
            screen_seconds=screen_seconds,
            close_seconds=close_seconds,
        )
        rewritten_total += rewritten
        compressed_total += compressed
        ambient_piece = _ambient_markup(theme, index, screen_seconds) if ambient else ""
        cover_piece = _cover_markup(
            palette, index, screen_seconds, open_seconds, close_seconds, period
        )
        base_opacity = "1" if index == 0 else "0"
        if index == 0:
            close_end = screen_seconds - close_seconds
            reopen_start = period - close_seconds
            visibility = (
                f'<animate attributeName="opacity" values="1;0;1;1" '
                f'keyTimes="0;{_fmt(close_end / period, 5)};'
                f'{_fmt(reopen_start / period, 5)};1" dur="{period:g}s" '
                'begin="0s" repeatCount="indefinite" calcMode="discrete"/>'
            )
        else:
            slot_start = index * screen_seconds - close_seconds
            visibility = (
                f'<animate attributeName="opacity" values="1;0;0" '
                f'keyTimes="0;{_fmt(screen_seconds / period, 5)};1" dur="{period:g}s" '
                f'begin="{_fmt(slot_start)}s" repeatCount="indefinite" calcMode="discrete"/>'
            )
        wrappers.append(
            f'<g opacity="{base_opacity}">{visibility}{converted}{ambient_piece}{cover_piece}</g>'
        )

    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        'viewBox="0 0 1080 1920" preserveAspectRatio="xMidYMid meet" overflow="hidden" '
        'style="display:block;width:100%;height:auto;line-height:0;">'
        f'<rect width="1080" height="1920" fill="{background}"/>'
        + "".join(wrappers)
        + "</svg>"
    )
    if compact_paths:
        svg = _compact_path_data(svg)
    size_bytes = len(svg.encode("utf-8"))
    size_kb = round(size_bytes / 1024, 1)
    if size_kb > target_kb:
        raise ValueError(
            f"生成结果 {size_kb} KB 超过目标 {target_kb} KB；可减少 --ambient 或调整 --target-kb"
        )
    initial_page = (
        f'<animate attributeName="opacity" values="1;0;1;1" '
        f'keyTimes="0;{_fmt((screen_seconds - close_seconds) / period, 5)};'
        f'{_fmt((period - close_seconds) / period, 5)};1" dur="{period:g}s" '
        'begin="0s" repeatCount="indefinite" calcMode="discrete"/>'
    )
    if initial_page not in svg:
        raise ValueError("首屏可见性调度未写入")
    if "clipPath" in svg or "<script" in svg or "<style" in svg:
        raise ValueError("输出包含公众号不兼容节点")
    report = {
        "viewBox": "0 0 1080 1920",
        "screens": len(page_groups),
        "screen_seconds": screen_seconds,
        "open_seconds": open_seconds,
        "close_seconds": close_seconds,
        "transition_seconds": open_seconds + close_seconds,
        "hold_seconds": screen_seconds - open_seconds - close_seconds,
        "cycle_seconds": period,
        "rewritten_animations": rewritten_total,
        "compressed_animation_ends": compressed_total,
        "ambient": ambient,
        "path_compaction": compact_paths,
        "bytes": size_bytes,
        "size_kb": size_kb,
        "target_kb": target_kb,
    }
    return svg, report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        type=Path,
        required=True,
        help="Path to timeline-long.svg (1080 wide, height = 1920 × screens)",
    )
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--theme", default="parasol-passing")
    parser.add_argument("--screen-seconds", type=float, default=DEFAULT_SCREEN_SECONDS)
    parser.add_argument("--open-seconds", type=float, default=DEFAULT_OPEN_SECONDS)
    parser.add_argument("--close-seconds", type=float, default=DEFAULT_CLOSE_SECONDS)
    parser.add_argument("--target-kb", type=int, default=640)
    parser.add_argument("--no-ambient", action="store_true")
    parser.add_argument("--no-compact-paths", action="store_true")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    svg, report = build_wechat_slideshow(
        args.input.read_text(encoding="utf-8"),
        args.theme,
        screen_seconds=args.screen_seconds,
        open_seconds=args.open_seconds,
        close_seconds=args.close_seconds,
        ambient=not args.no_ambient,
        compact_paths=not args.no_compact_paths,
        target_kb=args.target_kb,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(svg, encoding="utf-8")
    if args.report:
        args.report.write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
