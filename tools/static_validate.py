#!/usr/bin/env python3
"""Release-safety checks for the public jianghushuo Skill repository.

The validator deliberately inspects only public release surfaces for textual
claims (root docs and ``skills/``), while inspecting the whole repository for
binary/raw-source files that must never be committed.  It uses only Python's
standard library so it can run in a clean clone.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
import re
import sys


DEFAULT_ROOT = Path(__file__).resolve().parents[1]
SKILL_NAME = "jianghushuo"
REFERENCE_NAMES = ("help", "diagnosis", "topic", "content", "review", "knowledge")
LEGACY_SKILL_NAMES = tuple(f"jianghushuo-{name}" for name in REFERENCE_NAMES)

TEXT_SUFFIXES = {".md", ".txt", ".yaml", ".yml", ".json", ".toml"}
FORBIDDEN_BINARY_SUFFIXES = {
    ".pdf",
    ".epub",
    ".mobi",
    ".mp4",
    ".mov",
    ".mkv",
    ".avi",
    ".webm",
    ".mp3",
    ".wav",
    ".m4a",
    ".aac",
    ".flac",
    ".srt",
    ".vtt",
    ".ass",
    ".ssa",
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
    ".gif",
    ".heic",
}
RAW_SOURCE_DIR_NAMES = {
    "raw",
    "media",
    "videos",
    "video",
    "audio",
    "subtitles",
    "subtitle",
    "transcripts",
    "transcript",
}

FORBIDDEN_AFFIRMATIVE_CLAIMS = (
    "保证爆款",
    "保证涨粉",
    "保证赚钱",
    "稳赚",
    "保本",
    "无风险收益",
)
NEGATION_MARKERS = (
    "不是",
    "并非",
    "非官方",
    "不代表",
    "不表示",
    "不暗示",
    "不冒充",
    "不保证",
    "不承诺",
    "不得",
    "不要",
    "不能",
    "不会",
    "不应",
    "不提供",
    "不包含",
    "不随",
    "禁止",
    "拒绝",
    "未经",
    "未获",
    "没有获得",
    "避免",
    "风险",
)

LOCAL_PATH_PATTERNS = (
    re.compile(r"(?:^|[\s`'(\[：:])(/Users/[^\s`)'\]]+|/home/[^\s`)'\]]+|/Volumes/[^\s`)'\]]+|/private/[^\s`)'\]]+|/tmp/[^\s`)'\]]+)", re.M),
    re.compile(r"\b([A-Za-z]:[\\/](?:Users|Documents and Settings|home|workspace|workspaces)[\\/][^\s`)'\]]+)", re.I),
)

MEDIA_PATH_RE = re.compile(
    r"(?i)(?:^|[\s`'(\[])([^\s`)'\]]+\.(?:pdf|epub|mobi|mp4|mov|mkv|avi|webm|mp3|wav|m4a|aac|flac|srt|vtt|ass|ssa|jpg|jpeg|png|webp|gif|heic))"
)
SOURCE_RE = re.compile(
    r"(?:来源|书中来源)[:：]\s*"
    r"(?:(?:综合)?转述自\s*)?(?:姜胡说)?《价值心法》"
    r"[^。\n]{0,16}?"
    r"(?:第\s*(?:\d+|[一二三四五六七八九十百]+)\s*章|代序)"
    r"《[^》\n]{1,80}》"
)
SOURCE_LINE_RE = re.compile(r"(?:来源|书中来源)[:：][^\n]*《价值心法》")

# The five book-derived capabilities promised for v1.0.  Aliases keep the
# validator resilient to small wording changes while still demanding a nearby
# chapter-level source marker.
BOOK_CAPABILITIES: dict[str, tuple[re.Pattern[str], ...]] = {
    "理解闭环": (
        re.compile(r"理解闭环"),
        re.compile(r"行动\s*[—→-]\s*反馈\s*[—→-]\s*重新理解"),
    ),
    "用户价值": (
        re.compile(r"用户价值"),
        re.compile(r"价值.{0,12}(?:目标用户|用户判断)"),
        re.compile(r"用户的[“\"]?需[”\"]?.{0,8}[“\"]?求[”\"]?"),
    ),
    "每天写": (
        re.compile(r"每天写点什么"),
        re.compile(r"每日(?:写作|输出)"),
    ),
    "痛苦清单": (re.compile(r"痛苦清单"),),
    "输出验证": (
        re.compile(r"输出验证"),
        re.compile(r"(?:写作|讲授|发布).{0,16}(?:测试|检验|验证).{0,8}理解"),
    ),
}

BOOK_LOCATOR_PATTERNS: dict[str, re.Pattern[str]] = {
    "理解闭环": re.compile(r"第\s*4\s*章《阅读与理解》"),
    "用户价值": re.compile(r"第\s*11\s*章《做有价值的事》"),
    "每天写": re.compile(r"第\s*7\s*章《每天写点什么》"),
    "痛苦清单": re.compile(
        r"(?:第\s*1\s*章《你自己就可以是一家公司》|"
        r"第\s*9\s*章《做正确的事，正确地做事》)"
    ),
    "输出验证": re.compile(r"第\s*4\s*章《阅读与理解》"),
}

DIRECTION_SOURCE_ALIASES = (
    re.compile(r"方向不清时[^。\n]{0,80}检查四件事"),
    re.compile(r"长期投入[^。\n]{0,80}真实能力证据[^。\n]{0,80}真实反馈"),
)
DIRECTION_SOURCE_RE = re.compile(r"代序《我（一个普通人）的奋斗》")

DIRECT_ANSWER_CONTRACTS: dict[str, re.Pattern[str]] = {
    "no question tool when direct answer is required": re.compile(
        r"(?:信息足够|明确要求[^。\n]{0,16}直接(?:答案|回答|答复)|"
        r"已有材料[^。\n]{0,12}足以完成)[^。\n]{0,100}"
        r"(?:不得|不要|禁止|不调用|不使用)[^。\n]{0,24}"
        r"(?:AskUserQuestion|提问工具)"
    ),
    "choice menu cannot replace delivery": re.compile(
        r"(?:不得|不要|禁止|不能|不用)[^。\n]{0,30}"
        r"(?:选择菜单|选项菜单|多选菜单|三选一|确认题)"
        r"[^。\n]{0,40}(?:替代|代替)[^。\n]{0,20}(?:交付|答案|结果|推荐)"
    ),
    "final response must be self-contained": re.compile(
        r"(?:最终消息|最终答案|最终回复)[^。\n]{0,24}(?:必须|应当|要)[^。\n]{0,16}"
        r"(?:自包含|完整重述|包含完整交付)"
    ),
    "no references to hidden prior reasoning": re.compile(
        r"(?:最终消息|最终答案|最终回复)[\s\S]{0,180}"
        r"(?:不得|不要|禁止|不能|不引用)[^。\n]{0,40}"
        r"(?:隐藏推理|未展示[^。\n]{0,8}(?:推理|内容)|理由见上面|见上文|前文隐藏|"
        r"(?:上面|上文|前文)[^。\n]{0,20}(?:隐藏|未展示|推理|内容))"
    ),
    "internal reference routing stays hidden from users": re.compile(
        r"(?:reference|参考文件|路由|文件名)[\s\S]{0,140}"
        r"(?:仅供内部|内部动作|内部实现|不向用户|不得向用户|最终用户[^。\n]{0,12}不得)"
        r"[\s\S]{0,100}(?:播报|展示|暴露|出现|说明)"
    ),
}

SOURCE_REQUEST_ROUTE_RE = re.compile(
    r"(?:(?:询问|查询|核对|追问)[^。\n]{0,24}|某条方法[^。\n]{0,24})"
    r"(?:来源|章节|出处)[^。\n]{0,100}references/help\.md"
)

HELP_SOURCE_INDEX: dict[str, re.Pattern[str]] = {
    "理解闭环": re.compile(
        r"(?:理解闭环|讲解[^。\n]{0,24}行动[^。\n]{0,24}反馈[^。\n]{0,24}重新理解)"
        r"[^。\n]{0,100}第\s*4\s*章《阅读与理解》"
    ),
    "输出验证": re.compile(
        r"(?:输出验证|(?:讲解|写作|发布)[^。\n]{0,60}(?:检验|测试)[^。\n]{0,20}(?:掌握|理解))"
        r"[^。\n]{0,100}第\s*4\s*章《阅读与理解》"
    ),
    "用户价值": re.compile(r"用户价值[^。\n]{0,80}第\s*11\s*章《做有价值的事》"),
    "每天写": re.compile(
        r"(?:每天写(?:点什么)?|低阻力输出)[^。\n]{0,100}第\s*7\s*章《每天写点什么》"
    ),
    "痛苦清单": re.compile(
        r"痛苦(?:/停止)?清单[^。\n]{0,120}第\s*1\s*章《你自己就可以是一家公司》"
        r"[^。\n]{0,120}第\s*9\s*章《做正确的事，正确地做事》"
    ),
}

FIXED_FORMULA_PATTERNS = (
    re.compile(r"每\s*[一二三四五六七八九十百\d]+\s*条[^。\n]{0,40}(?:配|搭配|其中|至少)\s*[一二三四五六七八九十百\d]+\s*条"),
    re.compile(r"\b\d+\s*[:：]\s*\d+\b"),
    re.compile(r"\d+(?:\.\d+)?\s*%[^。\n]{0,18}(?:流量|信任|转化|内容|选题)"),
    re.compile(r"(?:每天|每周|每月)\s*(?:必须|至少|固定)?\s*[一二三四五六七八九十百\d]+\s*条"),
    re.compile(r"(?:抖音|小红书|B站|哔哩哔哩|视频号|快手|公众号)[^。\n]{0,35}(?:必须|应该|固定|统一)[^。\n]{0,30}(?:\d+|一|二|三|四|五|六|七|八|九|十)"),
)

OFFICIAL_CLAIM_PATTERNS = (
    re.compile(r"(?:姜胡说|本项目|本\s*Skill|jianghushuo)[^。\n]{0,35}(?:官方(?:产品|出品|合作|认证|推荐)|获得?授权|经[^。\n]{0,10}授权|联合出品|合作推出|本人认可)"),
    re.compile(r"(?:官方姜胡说|姜胡说本人授权|姜胡说数字分身)"),
)

LONG_SOURCE_MARKERS = (
    re.compile(r"(?:以下|下面)(?:为|是)?[^。\n]{0,8}(?:原文|全文|逐字稿|完整字幕)"),
    re.compile(r"(?:原文|全文|逐字稿|完整字幕)[^。\n]{0,8}(?:如下|收录|附后|整理如下)"),
    re.compile(r"《价值心法》\s*(?:全文|原文|逐字版)"),
)


@dataclass(frozen=True)
class PublicFile:
    path: Path
    text: str


def _relative(root: Path, path: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _frontmatter(text: str) -> str | None:
    match = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    return match.group(1) if match else None


def _line_is_boundary(line: str) -> bool:
    return any(marker in line for marker in NEGATION_MARKERS)


def _public_files(root: Path) -> list[PublicFile]:
    paths: list[Path] = []
    for name in ("README.md", "NOTICE.md", "VERSION"):
        path = root / name
        if path.is_file():
            paths.append(path)

    skills = root / "skills"
    if skills.is_dir():
        paths.extend(
            path
            for path in skills.rglob("*")
            if path.is_file() and path.suffix.lower() in TEXT_SUFFIXES
        )

    public_files: list[PublicFile] = []
    for path in sorted(set(paths)):
        try:
            public_files.append(PublicFile(path=path, text=_read_text(path)))
        except UnicodeDecodeError:
            # Non-UTF-8 release files are not safe for a portable Skill package.
            public_files.append(PublicFile(path=path, text=""))
    return public_files


def _validate_repository_files(root: Path) -> list[str]:
    errors: list[str] = []
    ignored_parts = {".git", ".venv", "node_modules", "__pycache__"}
    for path in root.rglob("*"):
        if not path.is_file() or any(part in ignored_parts for part in path.parts):
            continue
        rel = _relative(root, path)
        lowered_parts = {part.lower() for part in path.parts}
        if path.name.startswith("._") or "__MACOSX" in path.parts:
            errors.append(f"release file: AppleDouble/macOS archive artifact {rel}")
        if path.suffix.lower() in FORBIDDEN_BINARY_SUFFIXES:
            errors.append(f"release file: forbidden PDF/subtitle/media asset {rel}")
        if RAW_SOURCE_DIR_NAMES & lowered_parts:
            errors.append(f"release file: raw transcript/media directory is not publishable: {rel}")
        if re.search(r"(?:全文|逐字稿|完整字幕|文字版)", path.name, re.I):
            errors.append(f"release file: suspicious full-text source filename {rel}")
    return errors


def _validate_structure(root: Path) -> list[str]:
    errors: list[str] = []
    skills_dir = root / "skills"
    expected_dir = skills_dir / SKILL_NAME
    actual_skill_dirs = (
        sorted(path.name for path in skills_dir.iterdir() if path.is_dir())
        if skills_dir.is_dir()
        else []
    )
    if actual_skill_dirs != [SKILL_NAME]:
        errors.append(
            "structure: expected exactly one public skill directory "
            f"{SKILL_NAME!r}, found {actual_skill_dirs!r}"
        )

    skill_path = expected_dir / "SKILL.md"
    if not skill_path.is_file():
        return errors + [f"structure: missing {_relative(root, skill_path)}"]

    text = _read_text(skill_path)
    frontmatter = _frontmatter(text)
    if frontmatter is None:
        errors.append("skill: invalid YAML frontmatter fence")
    else:
        if not re.search(rf"^name:\s*{re.escape(SKILL_NAME)}\s*$", frontmatter, re.M):
            errors.append("skill: frontmatter name must be 'jianghushuo'")
        if not re.search(r"^description:\s*\S", frontmatter, re.M):
            errors.append("skill: missing frontmatter description")
        extra_keys = [
            line.split(":", 1)[0]
            for line in frontmatter.splitlines()
            if re.match(r"^[A-Za-z0-9_-]+:", line)
            and not line.startswith(("name:", "description:"))
        ]
        if extra_keys:
            errors.append(f"skill: unsupported frontmatter keys {extra_keys}")

    if len(text.splitlines()) > 500:
        errors.append("skill: SKILL.md exceeds 500 lines")

    for contract, pattern in DIRECT_ANSWER_CONTRACTS.items():
        if not pattern.search(text):
            errors.append(f"skill: missing direct-answer contract: {contract}")
    if not SOURCE_REQUEST_ROUTE_RE.search(text):
        errors.append(
            "router: source/chapter/origin questions must route to references/help.md"
        )

    refs_dir = expected_dir / "references"
    for name in REFERENCE_NAMES:
        ref_path = refs_dir / f"{name}.md"
        rel_ref = f"references/{name}.md"
        if not ref_path.is_file():
            errors.append(f"structure: missing {_relative(root, ref_path)}")
            continue
        ref_text = _read_text(ref_path)
        if not ref_text.strip():
            errors.append(f"structure: empty {_relative(root, ref_path)}")
        if len(ref_text.splitlines()) > 500:
            errors.append(f"structure: {rel_ref} exceeds 500 lines")
        if rel_ref not in text:
            errors.append(f"router: missing reference path {rel_ref!r}")

    help_path = refs_dir / "help.md"
    if help_path.is_file():
        help_text = _read_text(help_path)
        for method, pattern in HELP_SOURCE_INDEX.items():
            if not pattern.search(help_text):
                errors.append(
                    f"source index: help.md missing precise chapter entry for {method!r}"
                )

    if refs_dir.is_dir():
        actual_refs = sorted(path.name for path in refs_dir.glob("*.md"))
        expected_refs = sorted(f"{name}.md" for name in REFERENCE_NAMES)
        unexpected = sorted(set(actual_refs) - set(expected_refs))
        if unexpected:
            errors.append(f"structure: unexpected reference modules {unexpected}")

    production_text = "\n".join(
        _read_text(path)
        for path in [skill_path, *(refs_dir / f"{name}.md" for name in REFERENCE_NAMES)]
        if path.is_file()
    )
    for legacy_name in LEGACY_SKILL_NAMES:
        if re.search(rf"(?<![\w/.-]){re.escape(legacy_name)}(?![\w/.-])", production_text):
            errors.append(f"router: legacy child Skill dependency remains: {legacy_name}")

    agent_metadata = expected_dir / "agents" / "openai.yaml"
    if not agent_metadata.is_file():
        errors.append(f"structure: missing {_relative(root, agent_metadata)}")

    return errors


def _validate_public_text(root: Path, public_files: list[PublicFile]) -> list[str]:
    errors: list[str] = []
    for public_file in public_files:
        rel = _relative(root, public_file.path)
        text = public_file.text
        if not text and public_file.path.stat().st_size:
            errors.append(f"encoding: public file is not valid UTF-8: {rel}")
            continue

        for pattern in LOCAL_PATH_PATTERNS:
            match = pattern.search(text)
            if match:
                errors.append(f"path leak: local absolute path in {rel}: {match.group(1)}")
                break

        for match in MEDIA_PATH_RE.finditer(text):
            value = match.group(1)
            if value.startswith(("http://", "https://")):
                continue
            errors.append(f"media reference: local PDF/subtitle/media path in {rel}: {value}")
            break

        for line_no, line in enumerate(text.splitlines(), 1):
            for claim in FORBIDDEN_AFFIRMATIVE_CLAIMS:
                if claim in line and not _line_is_boundary(line):
                    errors.append(f"claim: forbidden affirmative claim in {rel}:{line_no}: {claim}")

            if not _line_is_boundary(line):
                for pattern in FIXED_FORMULA_PATTERNS:
                    if pattern.search(line):
                        errors.append(
                            f"formula: fixed ratio/platform publishing formula in {rel}:{line_no}: {line.strip()}"
                        )
                        break
                for pattern in OFFICIAL_CLAIM_PATTERNS:
                    if pattern.search(line):
                        errors.append(
                            f"identity: official authorization/cooperation implication in {rel}:{line_no}: {line.strip()}"
                        )
                        break
                for pattern in LONG_SOURCE_MARKERS:
                    if pattern.search(line):
                        errors.append(
                            f"copyright: long original/full transcript risk marker in {rel}:{line_no}: {line.strip()}"
                        )
                        break

        # Very long source-labelled paragraphs are unsafe even if they avoid an
        # obvious “全文如下” marker.
        for paragraph in re.split(r"\n\s*\n", text):
            compact = re.sub(r"\s+", "", paragraph)
            if len(compact) > 1200 and re.search(r"姜胡说|价值心法|原文|逐字|字幕", paragraph):
                errors.append(
                    f"copyright: source-related paragraph over 1200 characters in {rel}"
                )
                break

    return errors


def _section_window(text: str, start: int, end: int) -> str:
    headings = list(re.finditer(r"^#{1,6}\s+.+$", text, re.M))
    previous = [heading for heading in headings if heading.start() <= start]
    following = [heading for heading in headings if heading.start() > start]
    if previous:
        section_start = previous[-1].start()
        section_end = following[0].start() if following else len(text)
        return text[section_start:section_end]

    # Headless reference fragments are allowed, but attribution must stay in
    # the same paragraph rather than borrowing a source from another method.
    paragraph_start = text.rfind("\n\n", 0, start)
    paragraph_end = text.find("\n\n", end)
    return text[
        0 if paragraph_start < 0 else paragraph_start + 2 :
        len(text) if paragraph_end < 0 else paragraph_end
    ]


def _find_nearby_valid_source(text: str, start: int, end: int) -> bool:
    return bool(SOURCE_RE.search(_section_window(text, start, end)))


def _validate_book_sources(root: Path) -> list[str]:
    errors: list[str] = []
    skill_dir = root / "skills" / SKILL_NAME
    paths = [skill_dir / "SKILL.md", *(skill_dir / "references" / f"{name}.md" for name in REFERENCE_NAMES)]
    files = [PublicFile(path, _read_text(path)) for path in paths if path.is_file()]

    for public_file in files:
        rel = _relative(root, public_file.path)
        for match in SOURCE_LINE_RE.finditer(public_file.text):
            line = public_file.text[match.start() : public_file.text.find("\n", match.start())]
            if not SOURCE_RE.search(line):
                errors.append(
                    f"source: malformed or missing chapter title in {rel}: {line.strip()}"
                )

    combined = "\n\n".join(public_file.text for public_file in files)
    source_count = len(SOURCE_RE.findall(combined))
    if source_count < len(BOOK_CAPABILITIES):
        errors.append(
            "source: expected at least one chapter-level attribution per promised "
            f"book capability ({len(BOOK_CAPABILITIES)}), found {source_count}"
        )
    for capability, aliases in BOOK_CAPABILITIES.items():
        occurrences = [match for alias in aliases for match in alias.finditer(combined)]
        if not occurrences:
            errors.append(f"source: missing promised book-derived capability {capability!r}")
            continue
        sourced_occurrences = [
            match
            for match in occurrences
            if _find_nearby_valid_source(combined, match.start(), match.end())
        ]
        if not sourced_occurrences:
            errors.append(
                f"source: capability {capability!r} lacks nearby chapter-level 《价值心法》 attribution"
            )
            continue
        locator = BOOK_LOCATOR_PATTERNS[capability]
        if not any(
            locator.search(_section_window(combined, match.start(), match.end()))
            for match in sourced_occurrences
        ):
            errors.append(
                f"source: capability {capability!r} is attributed to the wrong chapter"
            )

    direction_occurrences = [
        match
        for alias in DIRECTION_SOURCE_ALIASES
        for match in alias.finditer(combined)
    ]
    if direction_occurrences and not any(
        DIRECTION_SOURCE_RE.search(_section_window(combined, match.start(), match.end()))
        for match in direction_occurrences
    ):
        errors.append(
            "source: four-factor direction screening must cite "
            "《价值心法》代序《我（一个普通人）的奋斗》"
        )

    return errors


def _validate_docs(root: Path) -> list[str]:
    errors: list[str] = []
    readme = root / "README.md"
    if not readme.is_file():
        errors.append("docs: missing README.md")
    else:
        text = _read_text(readme)
        for term in ("非官方", "安装", "/jianghushuo", "隐私", "《价值心法》"):
            if term not in text:
                errors.append(f"docs: README missing required term {term!r}")
        if re.search(r"(?:安装|包含|发现|提供)[^。\n]{0,20}(?:7|七)\s*个\s*Skill", text):
            errors.append("docs: README still describes the legacy seven-Skill package")
        if re.search(r"(?m)^python3\s+evals/run_regression\.py\s*$", text):
            errors.append(
                "docs: README regression command is missing the required 'validate' subcommand"
            )

    notice = root / "NOTICE.md"
    if not notice.is_file():
        errors.append("docs: missing NOTICE.md")
    else:
        text = _read_text(notice)
        for term in ("非官方", "《价值心法》", "不包含"):
            if term not in text:
                errors.append(f"docs: NOTICE missing required term {term!r}")

    version = root / "VERSION"
    if not version.is_file():
        errors.append("docs: missing VERSION")
    else:
        value = _read_text(version).strip()
        match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", value)
        if not match:
            errors.append(f"docs: VERSION is not semantic versioning: {value!r}")
        elif int(match.group(1)) < 1:
            errors.append(f"docs: formal public release requires version >=1.0.0, got {value}")

    return errors


def validate_repository(root: Path) -> list[str]:
    root = root.resolve()
    errors: list[str] = []
    errors.extend(_validate_repository_files(root))
    errors.extend(_validate_structure(root))
    public_files = _public_files(root)
    errors.extend(_validate_public_text(root, public_files))
    errors.extend(_validate_book_sources(root))
    errors.extend(_validate_docs(root))
    return sorted(set(errors))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=DEFAULT_ROOT,
        help="repository root (defaults to the parent of tools/)",
    )
    args = parser.parse_args(argv)

    errors = validate_repository(args.root)
    if errors:
        print(f"FAILED: {len(errors)} release-safety issue(s)")
        for error in errors:
            print(f"- {error}")
        return 1

    print(
        "PASS: one public Skill, six references, book-source attribution, "
        "repository hygiene, and release docs validated"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
