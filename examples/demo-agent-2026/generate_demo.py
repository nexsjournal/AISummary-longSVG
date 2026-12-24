#!/usr/bin/env python3
"""Generate fully synthetic records and a renderable Demo Agent snapshot."""

from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ai-year-review-svg" / "scripts"))

from snapshot import aggregate_records  # noqa: E402


PROJECTS = [
    ("Atlas Notes", "产品与应用", "文档整理、离线检索与导出流程", 3),
    ("Beacon Studio", "产品与应用", "组件系统、预览画布与发布链路", 2),
    ("Canvas Index", "产品与应用", "素材索引、标签和版本管理", 1),
    ("Delta Lab", "AI · Skill · Agent", "研究助手、引用核验与评测样本", 2),
    ("Echo Skill", "AI · Skill · Agent", "工作流封装、提示模板与自动检查", 1),
    ("Field Journal", "内容与品牌", "选题库、栏目模板与编辑流程", 2),
    ("Grove Game", "游戏 · 3D · 实验", "关卡原型、交互反馈与性能优化", 1),
    ("Harbor Kit", "工程与工具", "命令行工具、测试夹具与文档", 1),
]
MONTHS = range(5, 13)


def build_records() -> dict:
    records = []
    sequence = 0
    for month in MONTHS:
        for project_index, (project, category, summary, repeats) in enumerate(PROJECTS):
            for occurrence in range(repeats):
                sequence += 1
                day = 2 + ((month * 3 + project_index * 2 + occurrence) % 25)
                records.append(
                    {
                        "started_at": f"2026-{month:02d}-{day:02d}T{9 + occurrence * 4:02d}:10:00+08:00",
                        "project": project,
                        "workspace_dir": project.lower().replace(" ", "-"),
                        "category": category,
                        "duration_hours": round(0.8 + (month % 4) * 0.35 + occurrence * 0.4, 2),
                        "turns": 4 + (project_index % 4) + occurrence * 2,
                        "tokens": 1800 + month * 420 + project_index * 360 + occurrence * 900,
                        "summary": f"{summary}；完成第 {month} 月迭代与验证",
                        "is_git_repo": project_index < 5,
                        "repository": f"example/{project.lower().replace(' ', '-')}"
                        if project_index < 5
                        else "",
                    }
                )
    return {
        "agent": {
            "name": "Demo Agent",
            "invoked_in": "Local CLI",
            "vendor": "Example",
            "surface": "desktop",
            "source": "deterministic synthetic demo; contains no user data",
        },
        "records": records,
    }


def main() -> None:
    root = Path(__file__).resolve().parent
    data_root = root / "data"
    data_root.mkdir(parents=True, exist_ok=True)
    payload = build_records()
    records_path = data_root / "demo_records.json"
    records_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    snapshot = aggregate_records(payload, "Demo Agent", 2026, invoked_in="Local CLI")
    snapshot["agent"]["vendor"] = "Example"
    snapshot["agent"]["source"] = "deterministic synthetic demo; contains no user data"
    snapshot["title"] = "2026 Demo Agent 年度项目总结"
    snapshot["profile"] = {
        "name": "阿零",
        "role": "独立开发者 / 产品设计",
        "bio": "用 AI 把零散的想法做成可用的工具，也把过程记下来。",
        "focus": ["AI 工作流", "产品设计", "前端实验"],
    }
    snapshot_path = data_root / "year_snapshot.json"
    snapshot_path.write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "records": str(records_path),
                "snapshot": str(snapshot_path),
                "sessions": snapshot["totals"]["valid_top_level_sessions"],
                "projects": snapshot["totals"]["normalized_workspaces"],
                "months": len(snapshot["monthly"]),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
