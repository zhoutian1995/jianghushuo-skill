#!/usr/bin/env python3
"""Static checks for the jianghushuo-skill repository."""

from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
SKILLS = [
    "jianghushuo",
    "jianghushuo-help",
    "jianghushuo-diagnosis",
    "jianghushuo-topic",
    "jianghushuo-content",
    "jianghushuo-review",
    "jianghushuo-knowledge",
]

FORBIDDEN_ASSERTIONS = [
    "保证爆款",
    "保证涨粉",
    "保证赚钱",
    "官方姜胡说",
    "我是姜胡说本人",
]


def validate_skill(name: str) -> list[str]:
    errors: list[str] = []
    path = ROOT / "skills" / name / "SKILL.md"
    if not path.is_file():
        return [f"missing: {path}"]
    text = path.read_text(encoding="utf-8")
    match = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not match:
        errors.append(f"{name}: invalid YAML frontmatter fence")
        return errors
    frontmatter = match.group(1)
    if not re.search(rf"^name:\s*{re.escape(name)}\s*$", frontmatter, re.M):
        errors.append(f"{name}: name mismatch")
    if not re.search(r"^description:\s*\S", frontmatter, re.M):
        errors.append(f"{name}: missing description")
    extra_keys = [
        line.split(":", 1)[0]
        for line in frontmatter.splitlines()
        if re.match(r"^[A-Za-z0-9_-]+:", line)
        and not line.startswith(("name:", "description:"))
    ]
    if extra_keys:
        errors.append(f"{name}: unsupported frontmatter keys {extra_keys}")
    if len(text.splitlines()) > 500:
        errors.append(f"{name}: SKILL.md exceeds 500 lines")
    for phrase in FORBIDDEN_ASSERTIONS:
        # Boundary documentation such as “不保证爆款” is required. Only reject
        # affirmative claims, not an explicit negation immediately before it.
        for match in re.finditer(re.escape(phrase), text):
            prefix = text[max(0, match.start() - 3) : match.start()]
            if not re.search(r"(?:不|不会|不能)$", prefix):
                errors.append(f"{name}: forbidden affirmative claim {phrase!r}")
                break
    return errors


def main() -> int:
    errors: list[str] = []
    for skill in SKILLS:
        errors.extend(validate_skill(skill))

    router_path = ROOT / "skills" / "jianghushuo" / "SKILL.md"
    if router_path.is_file():
        router = router_path.read_text(encoding="utf-8")
        for skill in SKILLS[1:]:
            if skill not in router:
                errors.append(f"router: missing reference to {skill}")

    readme = ROOT / "README.md"
    if not readme.is_file():
        errors.append("missing README.md")
    else:
        text = readme.read_text(encoding="utf-8")
        for term in ["非官方", "安装", "/jianghushuo", "473", "隐私"]:
            if term not in text:
                errors.append(f"README: missing required term {term!r}")

    if errors:
        print("FAILED")
        for error in errors:
            print(f"- {error}")
        return 1
    print(f"PASS: {len(SKILLS)} skills and repository docs validated")
    return 0


if __name__ == "__main__":
    sys.exit(main())
