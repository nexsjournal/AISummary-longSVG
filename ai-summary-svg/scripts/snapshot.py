#!/usr/bin/env python3
"""Normalize and validate agent-neutral annual-review snapshots."""

from __future__ import annotations

import calendar
import copy
import re
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path


DEFAULT_AGENT_NAME = "AI Agent"
MONTH_NAMES_ZH = {
    "01": "一",
    "02": "二",
    "03": "三",
    "04": "四",
    "05": "五",
    "06": "六",
    "07": "七",
    "08": "八",
    "09": "九",
    "10": "十",
    "11": "十一",
    "12": "十二",
}
MONTH_NAMES_EN = {
    "01": "JAN",
    "02": "FEB",
    "03": "MAR",
    "04": "APR",
    "05": "MAY",
    "06": "JUN",
    "07": "JUL",
    "08": "AUG",
    "09": "SEP",
    "10": "OCT",
    "11": "NOV",
    "12": "DEC",
}


def _as_number(value, default=0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _as_int(value, default=0):
    return int(round(_as_number(value, default)))


def _parse_date(value: str) -> date:
    text = str(value).strip().replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(text).date()
    except ValueError:
        return date.fromisoformat(text[:10])


def _agent_block(raw: dict, agent_override: str | None) -> dict:
    raw_agent = raw.get("agent")
    if isinstance(raw_agent, str):
        agent = {"name": raw_agent}
    elif isinstance(raw_agent, dict):
        agent = copy.deepcopy(raw_agent)
    else:
        agent = {}
    name = (
        agent_override
        or agent.get("name")
        or raw.get("agent_name")
        or DEFAULT_AGENT_NAME
    )
    agent["name"] = re.sub(r"\s+", " ", str(name)).strip() or DEFAULT_AGENT_NAME
    agent.setdefault("source", "user-provided annual records")
    return agent


def _clean_short(value, limit: int) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()[:limit]


def _clean_profile(raw) -> dict | None:
    if not isinstance(raw, dict) or raw.get("enabled") is False:
        return None
    profile = {
        "name": _clean_short(raw.get("name") or raw.get("nickname") or raw.get("display_name"), 40),
        "role": _clean_short(raw.get("role") or raw.get("title") or raw.get("identity"), 60),
        "bio": _clean_short(raw.get("bio") or raw.get("intro") or raw.get("about"), 160),
    }
    focus_raw = raw.get("focus") or raw.get("tags") or raw.get("skills") or []
    if isinstance(focus_raw, str):
        focus_items = re.split(r"[·/、,，|]+", focus_raw)
    elif isinstance(focus_raw, (list, tuple)):
        focus_items = [str(item) for item in focus_raw]
    else:
        focus_items = []
    profile["focus"] = []
    for item in focus_items:
        cleaned = _clean_short(item, 24)
        if cleaned and cleaned not in profile["focus"]:
            profile["focus"].append(cleaned)
        if len(profile["focus"]) == 4:
            break
    if not any((profile["name"], profile["role"], profile["bio"], profile["focus"])):
        return None
    return profile


def _clean_outlook(raw) -> dict | None:
    if not isinstance(raw, dict):
        return None
    outlook = {
        "title": _clean_short(raw.get("title") or raw.get("headline"), 60),
        "lead": _clean_short(raw.get("lead") or raw.get("subtitle"), 120),
        "closing": _clean_short(raw.get("closing"), 60),
    }
    raw_points = raw.get("points") or []
    if isinstance(raw_points, (str, dict)):
        raw_points = [raw_points]
    points = []
    if isinstance(raw_points, list):
        for item in raw_points[:3]:
            if isinstance(item, dict):
                title = _clean_short(item.get("title") or item.get("name"), 24)
                text_value = _clean_short(item.get("text") or item.get("body") or item.get("description"), 80)
            else:
                title, text_value = "", _clean_short(item, 80)
            if title or text_value:
                points.append({"title": title, "text": text_value})
    outlook["points"] = points
    if not any((outlook["title"], outlook["lead"], outlook["closing"], outlook["points"])):
        return None
    return outlook


def normalize_snapshot(
    raw: dict,
    agent_override: str | None = None,
    year_override: str | int | None = None,
) -> dict:
    """Return a schema-v2 copy while preserving legacy Codex field aliases."""
    data = copy.deepcopy(raw)
    data["schema_version"] = 2

    agent = _agent_block(data, agent_override)
    data["agent"] = agent
    agent_name = agent["name"]
    data["_agent"] = {
        "name": agent_name,
        "mark": agent_name.upper(),
    }

    range_data = dict(data.get("range") or {})
    first_session = str(range_data.get("first_session") or "")
    detected_year = first_session[:4] if re.fullmatch(r"\d{4}.*", first_session) else ""
    year = str(year_override or data.get("year") or range_data.get("year") or detected_year)
    if year:
        data["year"] = year
        range_data["year"] = int(year) if year.isdigit() else year
    data["range"] = range_data

    totals = dict(data.get("totals") or {})
    runtime = totals.get("agent_turn_runtime_hours")
    if runtime is None:
        runtime = totals.get("codex_turn_runtime_hours", 0)
    totals["agent_turn_runtime_hours"] = _as_number(runtime)
    totals["codex_turn_runtime_hours"] = totals["agent_turn_runtime_hours"]
    for key in (
        "valid_top_level_sessions",
        "normalized_workspaces",
        "raw_working_directories",
        "workspaces_with_at_least_3_sessions",
        "active_days",
        "valid_completed_turns_excluding_imported_outlier",
        "own_or_collaborative_git_repositories",
    ):
        totals[key] = _as_int(totals.get(key))
    data["totals"] = totals

    data["monthly"] = [
        {
            **item,
            "month": str(item.get("month", "")).zfill(2)[:2],
            "sessions": _as_int(item.get("sessions")),
            "active_days": _as_int(item.get("active_days")),
        }
        for item in data.get("monthly", [])
    ]
    data["categories"] = [
        {**item, "sessions": _as_int(item.get("sessions"))}
        for item in data.get("categories", [])
    ]
    data["daily"] = []
    for item in raw.get("daily", []):
        day = str(item.get("date") or item.get("day") or "").strip()
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
            continue
        daily_item = {
            **item,
            "date": day,
            "sessions": _as_int(item.get("sessions")),
        }
        if item.get("tokens") is not None:
            daily_item["tokens"] = max(0, _as_int(item.get("tokens")))
        else:
            daily_item.pop("tokens", None)
        data["daily"].append(daily_item)
    data["profile"] = _clean_profile(raw.get("profile"))
    data["outlook"] = _clean_outlook(raw.get("outlook"))
    data["flagship_lines"] = []
    for item in raw.get("flagship_lines", []):
        line = copy.deepcopy(item)
        line["sessions"] = _as_int(line.get("sessions"))
        line["hours"] = _as_number(line.get("hours"))
        line["completed_turns"] = _as_int(line.get("completed_turns"))
        data["flagship_lines"].append(line)

    title = str(data.get("title") or "").strip()
    if not title:
        year_prefix = f"{year} " if year else ""
        title = f"{year_prefix}{agent_name} 年度项目总结"
    elif agent_name != "Codex" and title == "2026 Codex 年度项目总结":
        title = title.replace("Codex", agent_name, 1)
    elif year_override and "Codex" in title and agent_name != "Codex":
        title = title.replace("Codex", agent_name, 1)
    if year and re.match(r"^\d{4}", title) and not title.startswith(year):
        title = f"{year}{title[4:]}"
    data["title"] = title
    if not data.get("subtitle") and totals["valid_top_level_sessions"]:
        data["subtitle"] = (
            f"{totals['valid_top_level_sessions']} 次协作与 "
            f"{totals['normalized_workspaces']} 个工作现场"
        )
    data.setdefault("subtitle", "")
    data.setdefault("as_of", range_data.get("last_session") or "")
    data.setdefault("project_atlas", {})
    return data


def validate_snapshot(data: dict) -> list[str]:
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["快照必须是 JSON object"]
    required = ("title", "subtitle", "as_of", "range", "totals", "monthly", "categories", "flagship_lines")
    for key in required:
        if key not in data:
            errors.append(f"缺少字段：{key}")
    totals = data.get("totals") or {}
    for key in (
        "valid_top_level_sessions",
        "normalized_workspaces",
        "active_days",
        "agent_turn_runtime_hours",
    ):
        if key not in totals:
            errors.append(f"totals 缺少字段：{key}")
    monthly = data.get("monthly") or []
    if not monthly:
        errors.append("monthly 至少需要一条月度记录")
    elif len(monthly) > 12:
        errors.append("monthly 最多支持 12 个月")
    else:
        months = [str(item.get("month", "")) for item in monthly]
        if len(months) != len(set(months)):
            errors.append("monthly 月份不能重复")
        if any(not re.fullmatch(r"(0[1-9]|1[0-2])", month) for month in months):
            errors.append("monthly.month 必须是 01–12")
    if not data.get("categories"):
        errors.append("categories 至少需要一个方向")
    elif len(data["categories"]) > 7:
        errors.append("categories 最多 7 项，请先合并为前 6 项加“其他”")
    if len(data.get("flagship_lines") or []) > 4:
        errors.append("flagship_lines 最多保留 4 个项目")
    daily = data.get("daily") or []
    if daily:
        dates = []
        for item in daily:
            day = str(item.get("date") or "")
            try:
                if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
                    raise ValueError
                date.fromisoformat(day)
            except ValueError:
                errors.append(f"daily.date 非法：{day or '空值'}")
            dates.append(day)
            if _as_int(item.get("sessions")) < 0:
                errors.append(f"{day} 的 sessions 不能为负数")
            if item.get("tokens") is not None and _as_int(item.get("tokens")) < 0:
                errors.append(f"{day} 的 tokens 不能为负数")
        if len(dates) != len(set(dates)):
            errors.append("daily.date 不能重复")
    if data.get("profile") is not None and not isinstance(data.get("profile"), dict):
        errors.append("profile 必须是 JSON object")
    if data.get("outlook") is not None and not isinstance(data.get("outlook"), dict):
        errors.append("outlook 必须是 JSON object")
    return errors


def _top_with_other(counts: dict[str, int], limit: int) -> list[tuple[str, int]]:
    ordered = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    if len(ordered) <= limit:
        return ordered
    kept = ordered[: limit - 1]
    kept.append(("其他", sum(value for _, value in ordered[limit - 1 :])))
    return kept


def _atlas_group(category: str) -> str:
    if any(token in category for token in ("产品", "应用", "开发")):
        return "产品与应用"
    if any(token in category for token in ("研究", "Skill", "Agent", "工具")):
        return "AI · Skill · Agent"
    if any(token in category for token in ("内容", "品牌", "营销", "分享")):
        return "内容与品牌"
    if any(token in category for token in ("游戏", "3D", "实验")):
        return "游戏 · 3D · 实验"
    return "AI · Skill · Agent"


def _project_summary(rows: list[dict]) -> str:
    summaries = []
    for row in sorted(rows, key=lambda item: item["_date"], reverse=True):
        summary = str(row.get("summary") or "").strip(" 。；")
        if summary and summary not in summaries:
            summaries.append(summary)
        if len(summaries) == 3:
            break
    return "；".join(summaries) if summaries else "全年持续迭代与交付"


def aggregate_records(
    payload: dict | list,
    agent_name: str,
    year: str | int,
    title: str | None = None,
    invoked_in: str | None = None,
) -> dict:
    """Aggregate platform-neutral session records into a renderable snapshot."""
    if isinstance(payload, list):
        raw_records = payload
        metadata = {}
    else:
        raw_records = payload.get("records") or []
        metadata = payload.get("agent") if isinstance(payload.get("agent"), dict) else {}
    if not isinstance(raw_records, list):
        raise ValueError("records 必须是数组")

    year_text = str(year)
    records = []
    skipped = 0
    for index, raw in enumerate(raw_records):
        if not isinstance(raw, dict) or raw.get("valid") is False or raw.get("excluded") is True:
            skipped += 1
            continue
        try:
            session_date = _parse_date(raw.get("started_at") or raw.get("date") or raw.get("timestamp"))
        except (TypeError, ValueError):
            skipped += 1
            continue
        if str(session_date.year) != year_text:
            skipped += 1
            continue
        project = str(raw.get("project") or raw.get("workspace") or "").strip()
        if not project:
            skipped += 1
            continue
        category = str(raw.get("category") or raw.get("direction") or "其他").strip() or "其他"
        token_raw = raw.get("tokens", raw.get("total_tokens"))
        tokens = None if token_raw is None else max(0, _as_int(token_raw))
        records.append(
            {
                **raw,
                "_date": session_date,
                "project": project,
                "category": category,
                "workspace_dir": str(raw.get("workspace_dir") or project),
                "duration_hours": max(0.0, _as_number(raw.get("duration_hours", raw.get("hours")))),
                "turns": max(0, _as_int(raw.get("turns", raw.get("completed_turns")))),
                "tokens": tokens,
            }
        )
    if not records:
        raise ValueError(f"没有找到 {year_text} 年的有效会话记录")

    records.sort(key=lambda item: item["_date"])
    dates = sorted({item["_date"] for item in records})
    first, last = dates[0], dates[-1]
    calendar_days = (last - first).days + 1

    monthly_counts = Counter(item["_date"].strftime("%m") for item in records)
    monthly_days = defaultdict(set)
    monthly_categories = defaultdict(Counter)
    for item in records:
        month = item["_date"].strftime("%m")
        monthly_days[month].add(item["_date"])
        monthly_categories[month][item["category"]] += 1

    month_keys = sorted(monthly_counts, key=int)
    monthly = []
    for index, month in enumerate(month_keys):
        incomplete = False
        if index == 0 and first.day > 1:
            incomplete = True
        if index == len(month_keys) - 1 and last.day < calendar.monthrange(last.year, last.month)[1]:
            incomplete = True
        theme = monthly_categories[month].most_common(1)[0][0]
        monthly.append(
            {
                "month": month,
                "sessions": monthly_counts[month],
                "active_days": len(monthly_days[month]),
                "theme": theme,
                "incomplete": incomplete,
            }
        )

    category_counts = Counter(item["category"] for item in records)
    categories = [
        {"name": name, "sessions": count}
        for name, count in _top_with_other(category_counts, 7)
    ]

    daily_rows = defaultdict(list)
    for item in records:
        daily_rows[item["_date"].isoformat()].append(item)
    daily = []
    for day in sorted(daily_rows):
        rows = daily_rows[day]
        entry = {
            "date": day,
            "sessions": len(rows),
        }
        if all(row["tokens"] is not None for row in rows):
            entry["tokens"] = sum(row["tokens"] for row in rows)
        daily.append(entry)

    project_rows = defaultdict(list)
    project_category = {}
    for item in records:
        project_rows[item["project"]].append(item)
        project_category.setdefault(item["project"], Counter())[item["category"]] += 1

    project_stats = []
    for project, rows in project_rows.items():
        project_stats.append(
            {
                "name": project,
                "sessions": len(rows),
                "hours": round(sum(item["duration_hours"] for item in rows), 1),
                "completed_turns": sum(item["turns"] for item in rows),
                "period": f"{min(item['_date'] for item in rows)}—{max(item['_date'] for item in rows)}",
                "summary": _project_summary(rows),
                "category": project_category[project].most_common(1)[0][0],
            }
        )
    project_stats.sort(key=lambda item: (-item["sessions"], item["name"]))
    flagship = [
        {key: value for key, value in item.items() if key != "category"}
        for item in project_stats[:4]
    ]

    atlas_lists = defaultdict(list)
    for item in project_stats:
        atlas_lists[_atlas_group(item["category"])].append(item["name"])
    atlas_limits = {
        "产品与应用": 8,
        "AI · Skill · Agent": 6,
        "内容与品牌": 6,
        "游戏 · 3D · 实验": 6,
    }
    project_atlas = {}
    for group in ("产品与应用", "AI · Skill · Agent", "内容与品牌", "游戏 · 3D · 实验"):
        names = atlas_lists.get(group, [])
        limit = atlas_limits[group]
        if len(names) > limit:
            names = names[: limit - 1] + ["…"]
        project_atlas[group] = names

    sessions_total = len(records)
    workspaces = len(project_rows)
    agent = {
        "name": agent_name,
        "invoked_in": invoked_in or metadata.get("invoked_in") or agent_name,
        "vendor": metadata.get("vendor", ""),
        "surface": metadata.get("surface", ""),
        "source": metadata.get("source") or "user-provided session records",
    }
    snapshot = {
        "schema_version": 2,
        "title": title or f"{year_text} {agent_name} 年度项目总结",
        "subtitle": f"{sessions_total} 次协作与 {workspaces} 个工作现场",
        "as_of": last.isoformat(),
        "year": year_text,
        "range": {
            "first_session": first.isoformat(),
            "last_session": last.isoformat(),
            "calendar_days": calendar_days,
            "year": int(year_text) if year_text.isdigit() else year_text,
        },
        "agent": agent,
        "totals": {
            "valid_top_level_sessions": sessions_total,
            "normalized_workspaces": workspaces,
            "raw_working_directories": len({item["workspace_dir"] for item in records}),
            "workspaces_with_at_least_3_sessions": sum(
                1 for rows in project_rows.values() if len(rows) >= 3
            ),
            "active_days": len(dates),
            "agent_turn_runtime_hours": round(
                sum(item["duration_hours"] for item in records), 1
            ),
            "valid_completed_turns_excluding_imported_outlier": sum(
                item["turns"] for item in records
            ),
            "own_or_collaborative_git_repositories": len(
                {
                    str(item.get("repository") or item["project"])
                    for item in records
                    if item.get("is_git_repo") is True or item.get("repository")
                }
            ),
        },
        "monthly": monthly,
        "categories": categories,
        "daily": daily,
        "flagship_lines": flagship,
        "project_atlas": project_atlas,
        "source_audit": {
            "input_records": len(raw_records),
            "used_records": len(records),
            "skipped_records": skipped,
            "coverage": "records supplied by the host platform or user export",
        },
    }
    if isinstance(payload, dict):
        for key in ("profile", "outlook", "project_visibility"):
            if key in payload:
                snapshot[key] = copy.deepcopy(payload[key])
    return normalize_snapshot(
        snapshot,
        agent_override=agent_name,
        year_override=year_text,
    )


def month_range_label(data: dict, english: bool = False, spaced: bool = False) -> str:
    months = data.get("monthly") or []
    if not months:
        return ""
    names = MONTH_NAMES_EN if english else MONTH_NAMES_ZH
    first = months[0]["month"]
    last = months[-1]["month"]
    left = names.get(first, first)
    right = names.get(last, last)
    separator = " → " if spaced else "→"
    return f"{left}{separator}{right}"


def month_note(data: dict) -> str:
    months = data.get("monthly") or []
    incomplete = [item["month"] for item in months if item.get("incomplete")]
    if incomplete:
        labels = "、".join(f"{MONTH_NAMES_ZH.get(month, month)}月" for month in incomplete)
        return f"{labels}为不完整月份，口径可能受导出日期影响。"
    return "各月份使用同一统计口径。"


def read_json(path: str | Path) -> dict:
    return __import__("json").loads(Path(path).read_text(encoding="utf-8"))
