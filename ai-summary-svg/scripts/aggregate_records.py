#!/usr/bin/env python3
"""Aggregate platform-neutral AI session records into an annual-review snapshot."""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path

from snapshot import aggregate_records


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--records", required=True, help="JSON array or object containing a records array")
    parser.add_argument("--agent", required=True, help="Agent or platform being summarized, e.g. WorkBuddy")
    parser.add_argument(
        "--invoked-in",
        help="Platform where this Skill is running; defaults to --agent",
    )
    parser.add_argument("--year", required=True, type=int, help="Calendar year to summarize")
    parser.add_argument("--title", help="Optional report title")
    parser.add_argument(
        "--visibility",
        help="Optional JSON policy for show/hide/mask and display rewrites; applied before writing the snapshot.",
    )
    parser.add_argument(
        "--profile",
        help="Optional JSON file containing a profile object to keep in the snapshot.",
    )
    parser.add_argument("--out", required=True, help="Output snapshot JSON")
    args = parser.parse_args()

    payload = json.loads(Path(args.records).read_text(encoding="utf-8"))
    snapshot = aggregate_records(
        payload,
        args.agent,
        args.year,
        args.title,
        invoked_in=args.invoked_in,
    )
    if args.profile:
        profile = json.loads(Path(args.profile).read_text(encoding="utf-8"))
        if not isinstance(profile, dict):
            raise SystemExit("--profile 必须是 JSON object")
        snapshot["profile"] = profile
    elif isinstance(payload, dict) and isinstance(payload.get("profile"), dict):
        snapshot["profile"] = payload["profile"]

    policy = {}
    if isinstance(payload, dict) and isinstance(payload.get("project_visibility"), dict):
        policy.update(payload["project_visibility"])
    if args.visibility:
        loaded_policy = json.loads(Path(args.visibility).read_text(encoding="utf-8"))
        if not isinstance(loaded_policy, dict):
            raise SystemExit("--visibility 必须是 JSON object")
        policy.update(loaded_policy)
    if policy:
        from renderer_core import apply_project_visibility

        snapshot["project_visibility"] = policy
        snapshot = apply_project_visibility(snapshot, policy)
        snapshot.pop("_visibility", None)

    out = Path(args.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "output": str(out),
                "agent": snapshot["agent"]["name"],
                "invoked_in": snapshot["agent"].get("invoked_in"),
                "year": snapshot["year"],
                "sessions": snapshot["totals"]["valid_top_level_sessions"],
                "projects": snapshot["totals"]["normalized_workspaces"],
                "months": len(snapshot["monthly"]),
                "has_profile": bool(snapshot.get("profile")),
                "visibility_policy": bool(policy),
                "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
