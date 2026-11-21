#!/usr/bin/env python3
"""Build one small Gemini Apps upload ZIP per Skill.

Usage:
    python scripts/package_gemini_skills.py

Each ZIP has SKILL.md at its root. Text-based references (.md/.txt) are
included, but large JSONL corpora and executable scripts are excluded from the
Gemini Apps package. The repository stays the source of truth for Codex/CLI.
"""
from __future__ import annotations

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / ".agents" / "skills"
OUT = ROOT / "dist" / "gemini-skills"
ALLOWED_EXT = {".md", ".txt"}
SKIP_NAME = {".DS_Store", "Thumbs.db"}
MAX_TOTAL_BYTES = 100 * 1024 * 1024


def build(skill_dir: Path) -> tuple[Path, int]:
    entry = skill_dir / "SKILL.md"
    if not entry.is_file():
        raise RuntimeError(f"{skill_dir.name}: SKILL.md is missing")
    files = [entry]
    ref_dir = skill_dir / "references"
    if ref_dir.exists():
        files.extend(
            p for p in ref_dir.rglob("*")
            if p.is_file()
            and p.suffix.lower() in ALLOWED_EXT
            and p.name not in SKIP_NAME
        )
    total_bytes = sum(p.stat().st_size for p in files)
    if total_bytes > MAX_TOTAL_BYTES:
        raise RuntimeError(f"{skill_dir.name}: exceeds Gemini upload limit")
    output = OUT / f"{skill_dir.name}.zip"
    with ZipFile(output, "w", compression=ZIP_DEFLATED, compresslevel=8) as zipf:
        for file in files:
            zipf.write(file, arcname=file.relative_to(skill_dir).as_posix())
        assert "SKILL.md" in zipf.namelist()
    return output, len(files)


def main() -> None:
    if not SKILLS.is_dir():
        raise SystemExit("Cannot find .agents/skills; run from a cloned repository.")
    OUT.mkdir(parents=True, exist_ok=True)
    result = []
    for skill_dir in sorted(SKILLS.iterdir()):
        if skill_dir.is_dir() and (skill_dir / "SKILL.md").exists():
            result.append(build(skill_dir))
    for path, count in result:
        print(f"Created: {path.relative_to(ROOT)} ({count} text files)")
    print(f"Done: {len(result)} ZIP packages. Upload each ZIP separately in Gemini > Skills.")
    print("Note: Gemini Apps ZIPs intentionally omit JSONL databases and scripts.")
    print("Use the full GitHub checkout in Codex/Gemini CLI for local import and lookup scripts.")


if __name__ == "__main__":
    main()
