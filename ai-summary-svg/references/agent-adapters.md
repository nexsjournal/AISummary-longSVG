# Agent 数据适配

Skill 不依赖某个 Agent 的私有日志目录。先确认两件事：

1. **总结对象**：要总结用户在哪一个 Agent 上产生的年度记录，例如 WorkBuddy、DeepSeek、Tree/Trae、豆包、通义千问、Codex 或 Claude Code。
2. **调用环境**：Skill 当前在哪里运行。写入 `agent.invoked_in`；平台无法自动判断时才询问。

## 输入优先级

1. 当前环境可直接读取、且用户允许使用的会话、项目、工时或任务记录。
2. 用户从平台导出的 JSON、CSV、Markdown 或表格。
3. 用户明确给出的项目与指标清单。

不得根据界面截图猜数字，不得把未读取的日志写成“完整统计”。输入不完整时，在 `source_audit` 中注明覆盖范围；缺失字段跳过或询问，不用估算值伪装成事实。

## 平台适配原则

| 环境 | 推荐采集方式 |
|---|---|
| WorkBuddy | 优先使用当前工作区可见任务、项目和导出记录；写入 `agent.invoked_in=WorkBuddy` |
| DeepSeek | 使用用户提供的历史会话导出、工作区文件或 API 返回记录 |
| Tree / Trae | 使用项目清单、会话导出、Git 记录和任务完成记录 |
| 豆包 | 使用用户导出的对话/任务记录或当前智能体可访问的业务数据 |
| 通义千问 | 使用用户导出记录、知识库/应用日志或当前工作区可核验数据 |
| Codex / Claude Code | 可使用本地会话、项目目录、Git 记录与用户授权的年度汇总 |

不同版本的 WorkBuddy、DeepSeek、Tree/Trae、豆包、通义千问可能没有公开的本地日志格式或导出接口。没有稳定接口时，直接接收用户导出文件，不写死厂商路径，也不假设 API 凭据存在。

## 通用记录格式

将收集到的有效顶层会话整理为 `records` 数组，每条至少包含：

- `started_at`：ISO 日期或时间。
- `project`：项目或工作现场名称。
- `category`：产品、研究/Skill、内容、游戏/实验等方向。

建议提供 `duration_hours`、`turns`、`summary`、`workspace_dir`、`is_git_repo` 与 `repository`。如果平台记录了每条会话的 Token 消耗，可加 `tokens`（或 `total_tokens`）；聚合器只在同一天所有会话都有 Token 时才写入该日 `tokens`。也可以直接提供 `daily: [{"date": "2026-05-12", "sessions": 2, "tokens": 12000}]`。不要在只有月度或年度总量时反推每日分布；缺失 Token 时热力页会自动退化为“有记录 / 无记录”二元显示。完整示例见 [agent-records.example.json](agent-records.example.json)。

年度快照还可包含两个可选的叙事字段：`profile` 用于封面之后的个人介绍，例如 `{"name": "阿零", "role": "独立开发者", "bio": "一句话简介", "focus": ["AI 工作流", "产品设计"]}`；`outlook` 用于覆盖最后一页“对 AI 的展望”的标题、引导句、最多 3 条要点与结语。两者都必须来自用户提供的内容；不要从聊天记录里臆测真实姓名、职业或观点。没有 `profile` 时跳过个人介绍页；没有 `outlook` 时使用内置的通用展望文案。

```bash
python3 scripts/aggregate_records.py \
  --records path/to/records.json \
  --agent WorkBuddy \
  --invoked-in DeepSeek \
  --year 2026 \
  --out path/to/year_snapshot.json
```

聚合器会确定性计算月度、方向、项目排行、活跃日、运行时长与项目索引。超过 7 个方向时自动合并为前 6 项加“其他”；超出画面容量的项目用省略号保留“还有更多”的信息。

## 能力边界

- 支持执行 Python 和工作区文件的平台：直接运行脚本，生成 8 套 SVG、直出目录与画廊。
- 只能对话的平台：Agent 可整理出规范 JSON 和每条渲染命令，但不能声称文件已经生成。
- 支持自定义指令但无脚本环境：导入 `SKILL.md`、`references/` 和示例 JSON，由平台 Agent 驱动具备执行能力的工作区完成渲染。
- 最终发布始终由用户确认；Skill 不保存或索取 `AppSecret`。
