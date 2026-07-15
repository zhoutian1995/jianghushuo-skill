from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from tools import static_validate


class StaticValidateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tempdir.name)
        self._create_valid_repository()

    def tearDown(self) -> None:
        self.tempdir.cleanup()

    def _write(self, relative: str, text: str) -> None:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def _create_valid_repository(self) -> None:
        refs = static_validate.REFERENCE_NAMES
        ref_lines = "\n".join(f"- `references/{name}.md`" for name in refs)
        self._write(
            "skills/jianghushuo/SKILL.md",
            "---\n"
            "name: jianghushuo\n"
            "description: 非官方自媒体行动系统的统一入口。\n"
            "---\n\n"
            "# 统一入口\n\n"
            "信息足够或用户明确要求直接答案时，不得调用 AskUserQuestion 或其他提问工具。"
            "不得用选择菜单替代交付。"
            "最终消息必须自包含并包含完整交付，不引用隐藏推理或理由见上面。\n\n"
            "reference 路由仅供内部使用，不向用户播报或展示文件名。\n"
            "用户询问方法来源或章节出处时，读取 references/help.md。\n\n"
            "每次只读取一个 reference：\n"
            f"{ref_lines}\n",
        )
        self._write(
            "skills/jianghushuo/references/help.md",
            "# 帮助\n\n这是非官方研究项目，不代表作者本人。\n\n"
            "## 方法来源索引\n\n"
            "- 理解闭环：第 4 章《阅读与理解》\n"
            "- 输出验证：第 4 章《阅读与理解》\n"
            "- 用户价值：第 11 章《做有价值的事》\n"
            "- 每天写点什么：第 7 章《每天写点什么》\n"
            "- 痛苦清单：第 1 章《你自己就可以是一家公司》与第 9 章《做正确的事，正确地做事》\n",
        )
        self._write(
            "skills/jianghushuo/references/diagnosis.md",
            "# 诊断\n\n"
            "## 用户价值\n\n价值由目标用户在具体场景中判断。\n\n"
            "来源：转述自《价值心法》第 11 章《做有价值的事》\n",
        )
        self._write(
            "skills/jianghushuo/references/topic.md",
            "# 选题\n\n从真实问题找一个主选题。\n",
        )
        self._write(
            "skills/jianghushuo/references/content.md",
            "# 内容\n\n"
            "## 每天写点什么\n\n先完成最小内容，再根据反馈优化。\n\n"
            "来源：转述自《价值心法》第 7 章《每天写点什么》\n\n"
            "## 输出验证\n\n用写作测试理解，不把复述当掌握。\n\n"
            "来源：转述自《价值心法》第 4 章《阅读与理解》\n",
        )
        self._write(
            "skills/jianghushuo/references/review.md",
            "# 复盘\n\n"
            "## 理解闭环\n\n行动—反馈—重新理解。\n\n"
            "来源：转述自《价值心法》第 4 章《阅读与理解》\n\n"
            "## 痛苦清单\n\n记录重复错误及下一次检查条件。\n\n"
            "来源：转述自《价值心法》第 9 章《做正确的事，正确地做事》\n",
        )
        self._write(
            "skills/jianghushuo/references/knowledge.md",
            "# 知识\n\n问题卡包含事实、假设、动作、信号与待更新项。\n",
        )
        self._write(
            "skills/jianghushuo/agents/openai.yaml",
            "interface:\n  display_name: jianghushuo\n",
        )
        self._write(
            "README.md",
            "# jianghushuo\n\n"
            "非官方的一个 Skill，研究来源包括《价值心法》。\n\n"
            "## 安装\n\n安装后输入 `/jianghushuo`。\n\n"
            "## 隐私\n\n只处理用户授权的材料。\n",
        )
        self._write(
            "NOTICE.md",
            "# Notice\n\n"
            "这是非官方项目，研究参考《价值心法》。公开包不包含原书或第三方媒体。\n",
        )
        self._write("VERSION", "1.0.0\n")

    def assert_error_contains(self, errors: list[str], fragment: str) -> None:
        self.assertTrue(any(fragment in error for error in errors), errors)

    def test_valid_release_fixture_passes(self) -> None:
        self.assertEqual(static_validate.validate_repository(self.root), [])

    def test_detects_local_path_and_forbidden_media(self) -> None:
        readme = self.root / "README.md"
        readme.write_text(
            readme.read_text(encoding="utf-8") + "\n本地来源：/Users/example/Desktop/book.pdf\n",
            encoding="utf-8",
        )
        self._write("research/source.pdf", "not a real PDF")
        errors = static_validate.validate_repository(self.root)
        self.assert_error_contains(errors, "path leak")
        self.assert_error_contains(errors, "forbidden PDF/subtitle/media asset")

    def test_detects_windows_local_path(self) -> None:
        readme = self.root / "README.md"
        readme.write_text(
            readme.read_text(encoding="utf-8")
            + "\n内部处理位置：C:\\Users\\author\\Desktop\\source.txt\n",
            encoding="utf-8",
        )
        errors = static_validate.validate_repository(self.root)
        self.assert_error_contains(errors, "path leak")

    def test_detects_incomplete_documented_regression_command(self) -> None:
        readme = self.root / "README.md"
        readme.write_text(
            readme.read_text(encoding="utf-8")
            + "\n```bash\npython3 evals/run_regression.py\n```\n",
            encoding="utf-8",
        )
        errors = static_validate.validate_repository(self.root)
        self.assert_error_contains(errors, "missing the required 'validate' subcommand")

    def test_detects_missing_direct_answer_contract(self) -> None:
        skill = self.root / "skills/jianghushuo/SKILL.md"
        skill.write_text(
            skill.read_text(encoding="utf-8").replace(
                "不得用选择菜单替代交付。", ""
            ),
            encoding="utf-8",
        )
        errors = static_validate.validate_repository(self.root)
        self.assert_error_contains(errors, "choice menu cannot replace delivery")

    def test_detects_missing_internal_route_hiding_contract(self) -> None:
        skill = self.root / "skills/jianghushuo/SKILL.md"
        skill.write_text(
            skill.read_text(encoding="utf-8").replace(
                "reference 路由仅供内部使用，不向用户播报或展示文件名。", ""
            ),
            encoding="utf-8",
        )
        errors = static_validate.validate_repository(self.root)
        self.assert_error_contains(errors, "internal reference routing stays hidden")

    def test_detects_missing_help_source_index_entry(self) -> None:
        help_path = self.root / "skills/jianghushuo/references/help.md"
        help_path.write_text(
            help_path.read_text(encoding="utf-8").replace(
                "- 痛苦清单：第 1 章《你自己就可以是一家公司》与第 9 章《做正确的事，正确地做事》\n",
                "",
            ),
            encoding="utf-8",
        )
        errors = static_validate.validate_repository(self.root)
        self.assert_error_contains(errors, "help.md missing precise chapter entry for '痛苦清单'")

    def test_detects_legacy_child_skill_dependency(self) -> None:
        self._write(
            "skills/jianghushuo-topic/SKILL.md",
            "---\nname: jianghushuo-topic\ndescription: old\n---\n",
        )
        skill = self.root / "skills/jianghushuo/SKILL.md"
        skill.write_text(
            skill.read_text(encoding="utf-8") + "\n加载 jianghushuo-topic。\n",
            encoding="utf-8",
        )
        errors = static_validate.validate_repository(self.root)
        self.assert_error_contains(errors, "expected exactly one public skill")
        self.assert_error_contains(errors, "legacy child Skill dependency")

    def test_detects_fixed_formula_and_authorization_claim(self) -> None:
        topic = self.root / "skills/jianghushuo/references/topic.md"
        topic.write_text(
            topic.read_text(encoding="utf-8")
            + "\n每 3 条流量内容配 1 条信任内容。\n"
            + "本 Skill 是姜胡说官方认证产品。\n",
            encoding="utf-8",
        )
        errors = static_validate.validate_repository(self.root)
        self.assert_error_contains(errors, "fixed ratio/platform publishing formula")
        self.assert_error_contains(errors, "official authorization/cooperation implication")

    def test_detects_missing_book_chapter_attribution(self) -> None:
        review = self.root / "skills/jianghushuo/references/review.md"
        review.write_text(
            review.read_text(encoding="utf-8").replace(
                "来源：转述自《价值心法》第 9 章《做正确的事，正确地做事》", ""
            ),
            encoding="utf-8",
        )
        errors = static_validate.validate_repository(self.root)
        self.assert_error_contains(errors, "capability '痛苦清单' lacks nearby")

    def test_detects_malformed_book_source_line(self) -> None:
        content = self.root / "skills/jianghushuo/references/content.md"
        content.write_text(
            content.read_text(encoding="utf-8").replace(
                "来源：转述自《价值心法》第 4 章《阅读与理解》",
                "来源：转述自《价值心法》的阅读章节",
            ),
            encoding="utf-8",
        )
        errors = static_validate.validate_repository(self.root)
        self.assert_error_contains(errors, "malformed or missing chapter title")

    def test_detects_wrong_book_chapter_for_capability(self) -> None:
        diagnosis = self.root / "skills/jianghushuo/references/diagnosis.md"
        diagnosis.write_text(
            diagnosis.read_text(encoding="utf-8").replace(
                "第 11 章《做有价值的事》", "第 9 章《做正确的事，正确地做事》"
            ),
            encoding="utf-8",
        )
        errors = static_validate.validate_repository(self.root)
        self.assert_error_contains(errors, "capability '用户价值' is attributed to the wrong chapter")

    def test_detects_long_original_marker(self) -> None:
        help_path = self.root / "skills/jianghushuo/references/help.md"
        help_path.write_text(
            help_path.read_text(encoding="utf-8") + "\n以下是《价值心法》完整原文：\n",
            encoding="utf-8",
        )
        errors = static_validate.validate_repository(self.root)
        self.assert_error_contains(errors, "long original/full transcript risk marker")


if __name__ == "__main__":
    unittest.main()
