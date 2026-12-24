# 商业短剧全自动创作 Skill V3.2

[打开 V3.2 完整目录](write-short-drama/) · [阅读主指令](write-short-drama/SKILL.md) · [Notion 原页](https://app.notion.com/p/43e8b5a31b12819d8731d78ba2e12854) · [Notion 快照](docs/NOTION-V3.md)

将 `write-short-drama/` 整个目录导入支持 Agent Skills 的工具。选用 `write-short-drama` 后，粘贴提案或上传文件即可。旧版 V2.0 工作流移至 [`legacy/v2/`](legacy/v2/)。脚本测试运行 `python3 -m unittest discover -s tests`，依赖见 `requirements.txt`。

默认创作 60 集，每集 2 分钟，提案指定的规格优先。逐集检查前三秒、节奏、尾钩和下一集的兑现。局部修补无法解决关键硬伤时，可调整创意并记录原因，保留明确锁定的内容。

- V3.2 将分集大纲简化为“集数、标题、完整梗概”，围绕人物动机、行动和后果写成连贯故事。复审时对照原提案检查核心看点和因果。旧版七栏笔记可分批续改，导出前需改写为完整梗概。详见[从提案到分集](write-short-drama/references/development.md)。
- 延续 V3.1 的场景规则，每个场头后紧跟 `△【场景】`，用一两句写清空间、人物或物件位置和影响行动的环境细节。切回旧场写变化。旧稿先补齐描述，缺行、错位或常见占位词会阻止导出。详见[写作示例](write-short-drama/references/writing.md)。
- 自动交付人物小传与完整故事大纲、全剧文学剧本、质量检查与修订报告三份 Word。
- 写作与复审由 AI 助手执行。检查、估时及导出脚本需要 Python 3.9 或以上版本，导出 Word 另需 `python-docx`。详见[工作文件与交付](write-short-drama/references/files.md)。
- 已完成短篇试写、60 集模拟数据检查与导出测试。真实 60 集商业项目的全流程创作仍待验证。

---

# 商业短剧剧本创作 Skill V2.0

> 商业开发、强戏剧引擎、剧情连续性、情绪兑现与制片级审核版。

本 Skill 基于 `0xsline/short-drama` 原始项目的阶段式短剧创作流程进行独立适配升级。原始 MIT License 随包保留。V2.0 保留原有题材、开篇、节奏、钩子、付费卡点、爽点、反派和合规知识库，并针对真实创作中暴露的三类核心问题重构工作流程：

1. 画面/剧情重复；
2. 剧情跳跃、因果断裂；
3. 开篇钩子、戏剧张力和情绪兑现不足。

## V2.0 核心能力

| 核心引擎 | 解决的问题 | 强制动作 |
|---|---|---|
| 剧情与画面去重 | 重复画面、事件、信息、情绪和场景功能 | 建立事件ID与复现价值记录 |
| 因果连续性 | 人物突然到场、行动无过程、时间空间断裂 | 检查触发—动机—行动—结果链 |
| 戏剧张力与钩子 | 开篇平、冲突弱、结尾无追更动力 | 设计目标、阻碍、风险、信息差、选择和兑现 |
| 情绪与爽点兑现 | 有冲突却不激动，有反转却无情绪释放 | 设计情绪触发、升级、选择、峰值、兑现和余波 |

## 版本原则

- 不重复已经完成且没有新增价值的剧情事件或画面。
- 不省略影响观众理解的关键行动、因果、人物认知、时间、空间和道具转移。
- 不以强行反转、重复羞辱、重复误会或突然降智制造刺激。
- 不以喊叫、震惊表情或群众反应代替真正的情绪兑现。
- 不强制固定字数、场次数、钩子比例、爽点比例或付费卡点集数。
- 用户已确认的项目正史优先于任何参考模板。

## 工作流

```text
/start
  ↓
/plan
  ↓
/characters
  ↓
/outline
  ↓
/episode {N}
  ↓
/review {N|范围|all}
  ↓
/ledger
  ↓
/production-check
  ↓
/compliance
  ↓
/overseas（如适用）
  ↓
/export
```

每阶段设置质量闸门。存在P0阻断问题时，先修复再进入下一阶段。每5集做连续性和去重复盘，每10集做阶段性剧情价值复盘。

## 目录结构

```text
legacy/v2/
├── SKILL.md
├── README.md
├── CHANGELOG.md
├── LICENSE
└── references/
    ├── genre-guide.md
    ├── opening-rules.md
    ├── rhythm-curve.md
    ├── hook-design.md
    ├── paywall-design.md
    ├── satisfaction-matrix.md
    ├── villain-design.md
    ├── compliance-checklist.md
    ├── plot-deduplication.md
    ├── causal-continuity.md
    ├── dramatic-tension.md
    ├── emotional-payoff.md
    ├── project-bible-ledger.md
    └── production-feasibility.md
```

## 参考知识库加载规则

| 阶段 | 必须加载 |
|---|---|
| `/start` | genre-guide.md |
| `/plan` | genre-guide.md、opening-rules.md、rhythm-curve.md、satisfaction-matrix.md、dramatic-tension.md |
| `/characters` | villain-design.md、project-bible-ledger.md |
| `/outline` | plot-deduplication.md、causal-continuity.md、dramatic-tension.md、emotional-payoff.md、rhythm-curve.md、hook-design.md、paywall-design.md（仅付费模式） |
| `/episode {N}` | plot-deduplication.md、causal-continuity.md、dramatic-tension.md、emotional-payoff.md、opening-rules.md、hook-design.md、project-bible-ledger.md |
| `/review` | 去重、连续性、戏剧张力、情绪兑现、节奏和爽点参考 |
| `/ledger` | project-bible-ledger.md、plot-deduplication.md、causal-continuity.md |
| `/production-check` | production-feasibility.md |
| `/compliance` | compliance-checklist.md |
| `/overseas` | genre-guide.md、compliance-checklist.md，并核验目标市场资料 |

## 核心质量闸门

### P0：必须修复
- 关键因果断裂；
- 人物不可能知道的信息；
- 关键道具/证据无来源；
- 场景跳转导致关键行动无法解释；
- 核心设定冲突；
- 重要剧情事件无效重复；
- 核心钩子没有后续回应。

### P1：原则上修复后再推进
- 连续集数重复同一冲突机制；
- 情绪没有建立或释放；
- 反转缺少铺垫；
- 结尾只有形式悬念，没有实际观看理由；
- 人物选择没有代价或后果。

### P2：集中优化
- 台词、措辞、节奏、格式和局部视觉表达。

## 单集预演卡

每集写正文前，先内部明确：
- 上集承接；
- 本集目标；
- 核心事件；
- 对抗与阻碍；
- 关键行动；
- 转折/选择；
- 本集结果；
- 新增信息；
- 人物变化；
- 情绪路径；
- 视觉记忆点；
- 结尾钩子；
- 下一集承接；
- 与前3—5集相比的差异化价值。

## 项目文件

推荐为每个剧本项目维护：
- `project-bible.md`
- `characters.md`
- `episode-directory.md`
- `plot-event-ledger.md`
- `continuity-ledger.md`
- `hook-payoff-ledger.md`
- `emotion-map.md`
- `production-feasibility.md`
- `changelog.md`

缺少资料时标记“待补录”，不得假装已经追踪。

## 状态

**V2.0｜待验证。** 本版本已完成规则整合和文档自检，但尚未通过真实项目的端到端测试。建议使用一个完整项目测试：立项→全季大纲→连续5集剧本→审核→修订→导出，再根据实际暴露的问题迭代。


## Notion 同步快照

- [Notion 页面完整说明](docs/NOTION.md)（2026-12-07）
- [Notion 原始附件](original/notion-attachments/)：原始完整 ZIP、主文件及 8 份参考文件，原样保留。
- 上游来源：[0xsline/short-drama](https://github.com/0xsline/short-drama)，MIT License；详见 [LICENSE](LICENSE)。
- 本仓库主目录为 V2.0 升级版；原始附件与升级版独立保存。
