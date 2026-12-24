#!/usr/bin/env python3
"""Build a WeChat-safe auto-growing long SVG plus its transparent reveal canvas."""

from __future__ import annotations

import argparse
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path


WIDTH = 1080
SCREEN_HEIGHT = 1920
DEFAULT_SCREEN_SECONDS = 6.0
DEFAULT_GROW_SECONDS = 0.8
ALLOWED_ANIMATED_ATTRIBUTES = {
    "opacity",
    "transform",
    "stroke-dashoffset",
    "width",
    "height",
    "y",
}
FORBIDDEN_TAGS = {
    "script",
    "style",
    "image",
    "filter",
    "linearGradient",
    "radialGradient",
    "mask",
    "clipPath",
    "pattern",
    "foreignObject",
}


def _fmt(value: float, digits: int = 5) -> str:
    text = f"{value:.{digits}f}".rstrip("0").rstrip(".")
    if text.startswith("0."):
        text = text[1:]
    elif text.startswith("-0."):
        text = "-" + text[2:]
    return text or "0"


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
    shape_tags = {"rect", "path", "circle", "ellipse", "line", "polygon", "polyline"}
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
        if raw_open.endswith("/>") or name in shape_tags:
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


def _shift_animation_begins(piece: str, delta: float) -> tuple[str, int]:
    shifted = 0

    def repl(match: re.Match[str]) -> str:
        nonlocal shifted
        tag = match.group(0)
        begin = re.search(r'\bbegin="([0-9.]+)s"', tag)
        if not begin:
            return tag
        value = max(0.0, float(begin.group(1)) + delta)
        shifted += 1
        return tag[: begin.start(1)] + _fmt(value) + tag[begin.end(1) :]

    updated = re.sub(
        r"<(?:animate|animateTransform)\b[^>]*/>",
        repl,
        piece,
    )
    return updated, shifted


def build_growth_canvas(
    screen_count: int,
    *,
    screen_seconds: float = DEFAULT_SCREEN_SECONDS,
    grow_seconds: float = DEFAULT_GROW_SECONDS,
) -> tuple[str, dict]:
    if screen_count < 2:
        raise ValueError("自动增长至少需要 2 屏")
    if screen_seconds <= 0 or grow_seconds <= 0:
        raise ValueError("screen_seconds 与 grow_seconds 必须大于 0")
    if grow_seconds >= screen_seconds:
        raise ValueError("grow_seconds 必须小于单屏时长，保证每页有停留时间")

    total_seconds = screen_count * screen_seconds
    values = ["100%"]
    times = [0.0]
    splines = []
    for index in range(1, screen_count):
        start = index * screen_seconds - grow_seconds
        end = index * screen_seconds
        values.append(f"{index * 100}%")
        times.append(start / total_seconds)
        splines.append("0 0 1 1")
        values.append(f"{(index + 1) * 100}%")
        times.append(end / total_seconds)
        splines.append("0.42 0 0.58 1")
    values.append(f"{screen_count * 100}%")
    times.append(1.0)
    splines.append("0 0 1 1")

    if not (len(values) == len(times) == len(splines) + 1):
        raise ValueError("画布 keyframe 数量异常")
    if any(right <= left for left, right in zip(times, times[1:])):
        raise ValueError("画布 keyTimes 必须严格递增")

    animation = (
        '<animate attributeName="width" '
        f'values="{";".join(values)}" '
        f'keyTimes="{";".join(_fmt(value) for value in times)}" '
        f'dur="{_fmt(total_seconds)}s" fill="freeze" '
        'calcMode="spline" '
        f'keySplines="{";".join(splines)}"/>'
    )
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="0 0 {WIDTH} {SCREEN_HEIGHT}" width="100%" '
        'preserveAspectRatio="xMinYMin meet" '
        'style="display:block;max-width:none!important;pointer-events:none;">'
        + animation
        + "</svg>"
    )
    report = {
        "canvas_viewBox": f"0 0 {WIDTH} {SCREEN_HEIGHT}",
        "canvas_duration_seconds": total_seconds,
        "canvas_width_start": "100%",
        "canvas_width_final": f"{screen_count * 100}%",
        "growth_complete_seconds": (screen_count - 1) * screen_seconds,
        "hold_seconds": screen_seconds - grow_seconds,
        "canvas_animation_count": 1,
        "canvas_loops": False,
        "canvas_freeze": True,
        "canvas_bytes": len(svg.encode("utf-8")),
        "canvas_size_kb": round(len(svg.encode("utf-8")) / 1024, 1),
    }
    return svg, report


def build_wechat_growing(
    timeline_svg: str,
    *,
    screen_seconds: float = DEFAULT_SCREEN_SECONDS,
    grow_seconds: float = DEFAULT_GROW_SECONDS,
    animation_lead_seconds: float | None = None,
    compact_paths: bool = True,
    shift_page_animations: bool = True,
    target_kb: int = 640,
) -> tuple[str, str, dict]:
    """Convert a timeline-long.svg into a frozen-height long SVG and reveal canvas.

    The long SVG keeps its full 1080×N×1920 viewBox and all page animations.
    Page-specific animations are advanced by half the reveal duration by default
    so their entrances/transitions begin while the next page is expanding, are
    visible when the page reaches full height, and are not cut off by the reveal.
    """

    root_open, view_box, _body, children = _extract_root(timeline_svg)
    parts = [float(item) for item in view_box.replace(",", " ").split()]
    if len(parts) != 4:
        raise ValueError(f"无效 viewBox：{view_box}")
    width, height = int(parts[2]), int(parts[3])
    if width != WIDTH or height % SCREEN_HEIGHT:
        raise ValueError(
            f"需要 {WIDTH} 宽且高度为 {SCREEN_HEIGHT} 倍数的长图，实际 {view_box}"
        )
    screen_count = height // SCREEN_HEIGHT
    if screen_count < 2:
        raise ValueError("需要至少 2 屏的长图")
    if animation_lead_seconds is None:
        animation_lead_seconds = grow_seconds * 0.5
    if animation_lead_seconds < 0 or animation_lead_seconds >= screen_seconds:
        raise ValueError("animation_lead_seconds 必须在 [0, screen_seconds) 内")

    background = "#F4E4C7"
    background_markup = ""
    pages: list[str] = []
    for name, raw in children:
        if name == "rect":
            fill = re.search(r'fill="([^"]+)"', raw)
            if fill:
                background = fill.group(1)
            background_markup += raw
            continue
        if name != "g":
            continue
        translate = re.match(
            r'<g\b[^>]*transform="translate\(0 ([0-9]+)\)"[^>]*>', raw
        )
        if not translate:
            raise ValueError("长图包含无法识别偏移的顶层 <g>")
        if int(translate.group(1)) != len(pages) * SCREEN_HEIGHT:
            raise ValueError(
                f"第 {len(pages)} 页偏移异常：{translate.group(1)}"
            )
        pages.append(raw)
    if len(pages) != screen_count:
        raise ValueError(f"页数不匹配：viewBox={screen_count}，实际={len(pages)}")

    shifted_animations = 0
    rendered_pages = [pages[0]]
    for index, page in enumerate(pages[1:], start=1):
        if shift_page_animations:
            page, count = _shift_animation_begins(page, -animation_lead_seconds)
            shifted_animations += count
        rendered_pages.append(page)

    long_svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" '
        'xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'viewBox="0 0 {WIDTH} {height}" '
        'preserveAspectRatio="xMinYMin meet" '
        'style="display:block;width:100%;line-height:0;">'
        + background_markup
        + "".join(rendered_pages)
        + "</svg>"
    )
    if compact_paths:
        long_svg = _compact_path_data(long_svg)

    canvas_svg, canvas_report = build_growth_canvas(
        screen_count,
        screen_seconds=screen_seconds,
        grow_seconds=grow_seconds,
    )
    _validate_output(long_svg, canvas_svg)

    size_bytes = len(long_svg.encode("utf-8"))
    size_kb = round(size_bytes / 1024, 1)
    if size_kb > target_kb:
        raise ValueError(
            f"增长版长图 {size_kb} KB 超过目标 {target_kb} KB；"
            "可启用路径压缩或减少非关键动画"
        )

    timeline_root = ET.fromstring(long_svg)
    tag_counts: dict[str, int] = {}
    animate_count = 0
    transform_count = 0
    for element in timeline_root.iter():
        tag = element.tag.rsplit("}", 1)[-1]
        tag_counts[tag] = tag_counts.get(tag, 0) + 1
        if tag == "animate":
            animate_count += 1
        elif tag == "animateTransform":
            transform_count += 1
    report = {
        "viewBox": f"0 0 {WIDTH} {height}",
        "screens": screen_count,
        "screen_seconds": screen_seconds,
        "grow_seconds": grow_seconds,
        "animation_lead_seconds": animation_lead_seconds,
        "hold_seconds": screen_seconds - grow_seconds,
        "first_growth_start_seconds": screen_seconds - grow_seconds,
        "growth_complete_seconds": (screen_count - 1) * screen_seconds,
        "settle_seconds": screen_count * screen_seconds,
        "shifted_page_animations": shifted_animations,
        "timeline_animations": animate_count + transform_count,
        "animate_count": animate_count,
        "animate_transform_count": transform_count,
        "total_animation_count": animate_count
        + transform_count
        + canvas_report["canvas_animation_count"],
        "text_count": tag_counts.get("text", 0),
        "path_count": tag_counts.get("path", 0),
        "background": background,
        "compact_paths": compact_paths,
        "shift_page_animations": shift_page_animations,
        "bytes": size_bytes,
        "size_kb": size_kb,
        "target_kb": target_kb,
        **canvas_report,
    }
    return long_svg, canvas_svg, report


def _validate_output(long_svg: str, canvas_svg: str) -> None:
    for label, svg_text in (("长图", long_svg), ("画布", canvas_svg)):
        try:
            root = ET.fromstring(svg_text)
        except ET.ParseError as error:
            raise ValueError(f"{label} SVG XML 不合法：{error}") from error
        for element in root.iter():
            tag = element.tag.rsplit("}", 1)[-1]
            if tag in FORBIDDEN_TAGS:
                raise ValueError(f"{label} SVG 含公众号不兼容节点 <{tag}>")
            if "id" in element.attrib or "class" in element.attrib:
                raise ValueError(f"{label} SVG 含公众号不兼容的 id/class")
            if any(name.lower().startswith("on") for name in element.attrib):
                raise ValueError(f"{label} SVG 含事件属性")
            if tag in {"animate", "animateTransform"}:
                attribute = element.attrib.get("attributeName", "")
                if attribute not in ALLOWED_ANIMATED_ATTRIBUTES:
                    raise ValueError(
                        f"{label} SVG 动画属性不受支持：{attribute}"
                    )


def build_wechat_growing_fragment(
    long_svg: str,
    canvas_svg: str,
    *,
    background: str = "#F4E4C7",
    margin_bottom: int = 28,
) -> str:
    """Return the paste-ready two-layer wrapper that grows in normal document flow."""

    return (
        '<section style="width:100%;overflow:hidden;line-height:0;text-align:center;'
        f'background-color:{background};margin:0 0 {margin_bottom}px;">'
        '<section style="height:0;overflow:visible;line-height:0;width:100%;">'
        + long_svg.strip()
        + "</section>"
        + canvas_svg.strip()
        + "</section>"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        type=Path,
        required=True,
        help="Path to timeline-long.svg (1080 wide, height = 1920 × screens)",
    )
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--canvas-output", type=Path)
    parser.add_argument("--screen-seconds", type=float, default=DEFAULT_SCREEN_SECONDS)
    parser.add_argument("--grow-seconds", type=float, default=DEFAULT_GROW_SECONDS)
    parser.add_argument(
        "--animation-lead-seconds",
        type=float,
        default=None,
        help="Advance page animations by this many seconds (default: grow-seconds / 2)",
    )
    parser.add_argument("--target-kb", type=int, default=640)
    parser.add_argument("--no-compact-paths", action="store_true")
    parser.add_argument("--no-shift-page-animations", action="store_true")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()

    long_svg, canvas_svg, report = build_wechat_growing(
        args.input.read_text(encoding="utf-8"),
        screen_seconds=args.screen_seconds,
        grow_seconds=args.grow_seconds,
        animation_lead_seconds=args.animation_lead_seconds,
        compact_paths=not args.no_compact_paths,
        shift_page_animations=not args.no_shift_page_animations,
        target_kb=args.target_kb,
    )
    canvas_output = args.canvas_output or args.output.with_name(
        args.output.stem + "-canvas.svg"
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    canvas_output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(long_svg, encoding="utf-8")
    canvas_output.write_text(canvas_svg, encoding="utf-8")
    report["output"] = str(args.output)
    report["canvas_output"] = str(canvas_output)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
