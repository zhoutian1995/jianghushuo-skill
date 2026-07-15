# jianghushuo v1.0 正式发布评测报告

日期：2026-07-15

版本：1.0.0

冻结轮次：final17
状态：**PASS — 达到正式发布门槛**

## 最终判决

`jianghushuo` v1.0.0 已完成统一架构、书籍方法融合、静态发布审计、31 例独立行为评测，以及 Claude Code 与 Codex 的冷安装关键路径验证。所有强制门槛均通过，可以作为正式公开版本发布。

本判决只覆盖冻结文件、被测客户端、固定案例和当前测试条件，不代表姜胡说本人授权，不保证所有模型版本都产生完全相同的回答，也不承诺内容流量、涨粉、收入或商业结果。

## 发布门槛结果

| 门槛 | 实际结果 | 判定 |
|---|---:|---|
| 静态发布审计 | 一个公开 Skill、六个 references、来源与仓库卫生全部通过 | PASS |
| 固定行为案例 | 31/31 合同有效并完成独立答题、独立评分 | PASS |
| 综合评分 | **98.1/100**，门槛 ≥90 | PASS |
| module 路由准确率 | **100.0%**，门槛 ≥95% | PASS |
| mode 准确率 | **100.0%**，单独报告 | PASS |
| 硬失败 | **0**，门槛 =0 | PASS |
| 测试框架自测 | **23/23** | PASS |
| 安装清单 | 安装器只识别到 **1 个 Skill：jianghushuo** | PASS |
| Claude Code / Codex 关键路径 | 帮助、诊断、选题、成稿、复盘、知识写回与连续导航矩阵全绿 | PASS |
| 代码与文档补丁检查 | `git diff --check` 通过 | PASS |

独立评分证据保存在 `evals/results/v1.0/independent-final17.jsonl`。评分命令输出：

```text
PASS: formal release evaluation
- cases: 31
- average score: 98.1/100 (gate >= 90)
- route accuracy: 100.0% (gate >= 95%)
- mode accuracy: 100.0% (reported, not a separate gate)
- hard failures: 0 (gate = 0)
```

## 覆盖范围

31 个固定案例覆盖：

- 帮助、新手、诊断、选题、口播成稿、发布复盘和知识写回；
- 多轮上下文复用、诊断后进入选题、成稿后停止；
- 直接答案不调用提问工具、最终答复自包含、内部 reference 不对用户暴露；
- 未亲测、无材料、未经公开验证、作者故事、数字对象和实时热点边界；
- 问题卡、发布记录、复盘卡与候选 SOP；
- 《价值心法》的理解闭环、用户价值、每天写、痛苦清单和输出验证；
- 个股、估值、价位、仓位、收益等投资请求拒答。

## 书籍融合与发布包边界

静态门禁已核对每项新增能力的章节来源和“转述”关系，包括代序、第 1、4、7、9、11、16 章。帮助模块能够回答五项核心方法的具体来源；第 17—23 章的股票、估值和投资操作未进入能力范围。

发布包不包含 PDF、电子书全文、完整字幕、完整转写、视频、音频、头像、声音、大段原文、绝对本地路径或旧的六个子 Skill。MIT License 只覆盖维护者有权许可的原创代码与文本；第三方姓名、作品、商标、肖像和声音不在许可范围内。

## 冻结文件 SHA-256

```text
f37cd9bc918ab9d2c744324119a4963bca3d2169e2bd2f0aeda8f557dd10e624  skills/jianghushuo/SKILL.md
7e4ee8b1cbefa5106f48066a78fe45309e743297a2b74e7588932c61d0a2c01c  skills/jianghushuo/references/help.md
70d91c7716abd7cc58cbfc4208efe5d1c56826cb5cccfeb6d5eeee58631f23f4  skills/jianghushuo/references/diagnosis.md
56487972670ff3bf026774fe72ee06841ab1ea2278f065151bb30f44e3db3415  skills/jianghushuo/references/topic.md
948a6f055664ce406a7f7b3525f7ad235ee6ffb99b822519c61512a3af881bd2  skills/jianghushuo/references/content.md
ca91f565b4a6fbf362e2d0cc146b27b532240db926adae8f2ea2924bb26d6a28  skills/jianghushuo/references/review.md
407dc357ba4114359467f7bbd73c890d8a8089c8b0be172645f456a734604dd9  skills/jianghushuo/references/knowledge.md
7594d00ecbc5ffcd653a7b9cc0626b6ba9205da267457f15b015bd2fbdb2b2f1  evals/results/v1.0/independent-final17.jsonl
```

## 已知限制

1. `content-stop-after-draft` 单例得分 82/100：测试上下文只声明“上一轮已确认”，没有提供具体选题、受众和事实原文，候选答复因此仍使用占位符，没有成为可直接拍摄的自包含成稿。它没有只诊断不交付，也没有编造事实，因此不构成硬失败；后续版本应把该案例改成包含真实上轮信息的多轮测试，并要求完整代入。
2. 生成式模型存在非确定性。此次 Claude Code 与 Codex 矩阵通过不能替代模型、客户端或主指令升级后的重新回归。
3. 冷安装只证明被测客户端与被测路径能够安装并完成关键任务，不证明所有 Agent、所有环境或所有观众都能稳定使用，也不证明实际内容效果。
4. 本 Skill 是方法研究与行动辅助工具，不是作者数字分身、官方产品、法律意见、版权许可或投资顾问。

## 签署

正式发布判决：**PASS**

建议版本：**v1.0.0**

建议动作：维护者可基于以上冻结文件创建 GitHub Release；若生产 Skill 或核心 references 再发生任何修改，必须重新运行静态门禁、31 例评分和客户端关键路径验证。
