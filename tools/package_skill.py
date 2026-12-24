#!/usr/bin/env python3
"""Build SkillHub and WorkBuddy upload packages for ai-summary-svg."""

from __future__ import annotations

import argparse
import base64
import json
import re
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "ai-summary-svg"
DIST_DIR = ROOT / "dist"
SKILL_NAME = "ai-summary-svg"
MAX_UNCOMPRESSED = 10 * 1024 * 1024
STABLE_TIME = (2026, 1, 1, 0, 0, 0)
RASTER_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico"}
BINARY_SUFFIXES = RASTER_SUFFIXES | {
    ".woff",
    ".woff2",
    ".ttf",
    ".otf",
    ".pdf",
    ".zip",
}
EXCLUDED_NAMES = {".DS_Store", "Thumbs.db", "asset-bundle.json"}
INTERNAL_REFERENCES = {"upgrade-report.md"}


def _read_frontmatter() -> dict[str, str]:
    text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
    parts = text.splitlines()
    if not parts or parts[0].strip() != "---":
        raise SystemExit("SKILL.md 缺少 front matter")
    metadata: dict[str, str] = {}
    for line in parts[1:]:
        if line.strip() == "---":
            break
        if ":" not in line or line.startswith((" ", "\t")):
            continue
        key, _, value = line.partition(":")
        metadata[key.strip()] = value.strip().strip("\"'")
    return metadata


def _runtime_files() -> dict[str, bytes]:
    files = {"SKILL.md": (SKILL_DIR / "SKILL.md").read_bytes()}
    for directory in ("scripts", "references", "assets"):
        for path in sorted((SKILL_DIR / directory).rglob("*")):
            if not path.is_file():
                continue
            if path.name in EXCLUDED_NAMES:
                continue
            if "__pycache__" in path.parts or path.suffix in {".pyc", ".pyo"}:
                continue
            relative = path.relative_to(SKILL_DIR)
            if (
                relative.parent == Path("references")
                and path.name in INTERNAL_REFERENCES
            ):
                continue
            files[relative.as_posix()] = path.read_bytes()
    return files


def _skillhub_entries(files: dict[str, bytes]) -> dict[str, bytes]:
    entries: dict[str, bytes] = {}
    assets: dict[str, str] = {}
    for relative, content in files.items():
        path = Path(relative)
        if path.suffix.lower() in RASTER_SUFFIXES:
            mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
            assets[path.name] = (
                f"data:{mime};base64,"
                + base64.b64encode(content).decode("ascii")
            )
            continue
        entries[relative] = content
    if not assets:
        raise SystemExit("没有可写入纯文本素材包的位图素材")
    bundle = {
        "format": "data-uri-assets-v1",
        "assets": assets,
    }
    entries["assets/asset-bundle.json"] = json.dumps(
        bundle, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    return entries


def _write_zip(output: Path, entries: dict[str, bytes]) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(
        output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9
    ) as archive:
        for relative, content in sorted(entries.items()):
            path = Path(relative)
            info = zipfile.ZipInfo(relative, date_time=STABLE_TIME)
            info.create_system = 3
            info.compress_type = zipfile.ZIP_DEFLATED
            mode = 0o755 if path.suffix == ".py" else 0o644
            info.external_attr = (0o100000 | mode) << 16
            archive.writestr(info, content)


def _validate_zip(path: Path, *, text_only: bool) -> None:
    with zipfile.ZipFile(path) as archive:
        bad_entry = archive.testzip()
        if bad_entry:
            raise SystemExit(f"{path} 压缩项损坏：{bad_entry}")
        names = archive.namelist()
        if "SKILL.md" not in names:
            raise SystemExit(f"{path} 根目录缺少 SKILL.md")
        if any(len(Path(name).parts) > 2 for name in names):
            raise SystemExit(f"{path} 超过两级目录限制")
        total = sum(info.file_size for info in archive.infolist())
        if total > MAX_UNCOMPRESSED:
            raise SystemExit(f"{path} 解压后超过 10MB：{total} bytes")
        for name in names:
            content = archive.read(name)
            if text_only:
                if Path(name).suffix.lower() in BINARY_SUFFIXES:
                    raise SystemExit(f"{path} 仍含二进制扩展名：{name}")
                try:
                    content.decode("utf-8")
                except UnicodeDecodeError as error:
                    raise SystemExit(f"{path} 含非 UTF-8 内容：{name}") from error
        print(
            f"✓ {path}: {len(names)} files, "
            f"{total / 1024 / 1024:.2f} MB unpacked, "
            f"{path.stat().st_size / 1024:.1f} KB zipped"
        )


def build(target: str) -> None:
    metadata = _read_frontmatter()
    slug = metadata.get("slug", "")
    version = metadata.get("version", "")
    if slug != SKILL_NAME or not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise SystemExit(f"SKILL.md 发布元数据无效：slug={slug}, version={version}")

    runtime = _runtime_files()
    targets: list[str]
    if target == "all":
        targets = ["skillhub", "workbuddy"]
    else:
        targets = [target]

    for platform in targets:
        if platform == "skillhub":
            entries = _skillhub_entries(runtime)
            output = DIST_DIR / f"{SKILL_NAME}-{version}.zip"
            _write_zip(output, entries)
            _validate_zip(output, text_only=True)
        else:
            output = DIST_DIR / f"{SKILL_NAME}.zip"
            _write_zip(output, runtime)
            _validate_zip(output, text_only=False)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--target",
        choices=("all", "skillhub", "workbuddy"),
        default="all",
    )
    args = parser.parse_args()
    build(args.target)


if __name__ == "__main__":
    main()
