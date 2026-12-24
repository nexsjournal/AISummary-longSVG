# AI Summary SVG

**把你在任意 AI Agent 上过去一年的项目记录，一句直出成会自动向下长高的微信公众号动态 SVG 长图。**

[![MIT License](https://img.shields.io/badge/license-MIT-111111.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%2B-3776AB.svg)](https://www.python.org/)
[![WeChat SVG](https://img.shields.io/badge/output-WeChat%20SVG-07C160.svg)](#公众号兼容)
[![SMIL](https://img.shields.io/badge/animation-pure%20SMIL-EA4AAA.svg)](#动效设计)
[![Agent Agnostic](https://img.shields.io/badge/agent-WorkBuddy%20%7C%20DeepSeek%20%7C%20Tree%20%7C%20Doubao%20%7C%20Qwen-6C5CE7.svg)](#支持的-agent)

AI Summary SVG（`ai-summary-svg`）是一套 Agent 中立的开源 Skill。它先确定你要总结的 Agent 与年份，再把会话导出、项目清单或工作区记录聚合成统一事实快照，最后生成 8 套原创视觉系统和一份推荐发布版。

它不绑定 Codex。WorkBuddy、DeepSeek、Tree/Trae、豆包、通义千问、Codex、Claude Code 等平台都可以使用同一套 Skill；真正的限制只有平台能否读取用户授权的数据并执行本仓库脚本。

![8 套年度总结模板](docs/previews/gallery-preview.png)

## 为什么是它

- **先选风格再定稿**：一次生成 8 套模板；用户已指定风格就直接定稿，没指定时看完全部 8 套挑一套，再把选中的方案复制到 `final/`。
- **公众号自动增长为默认**：首屏只显示第一屏，每 6 秒向下长高一屏，60 秒展开到 11 屏并保持完整长图；同时输出手动滚动、定时叙事和静态终态备份。
- **可选个人页**：快照包含 `profile` 时，封面之后会生成一页个人介绍；没有提供就跳过，不编造姓名与身份。
- **AI 展望收尾**：每套最后都有一页对 AI 的展望，并自动写出下一年的“`YYYY` 见。”；可用 `outlook` 覆盖标题、要点与结语。
- **逐日活跃热力**：每套模板都包含一整页两段式年度日历矩阵；有记录即点亮，每日 Token 完整时按消耗深浅分档，缺失时只区分有无记录，不伪造深浅。活跃日数字滚动，格子按批次点亮，并带主题专属的扫光或针/叶引导。
- **反卡片堆叠**：月度页改为编号式月份索引，核心项目页是沿流线错位的票据卡，工具页是带连接线的三步工作流；不同主题沿用各自字体、色块与材质，不再把同一套卡片样式套到所有风格。
- **仍然带动画**：8 套模板各有专属整页转场（XDR 光带、瑞士网格书签、拼贴纸带、杏色撕纸/落叶、字形切片、十二片百叶、粉蓝双版、红针刻度），并加入页内内容微动效、逐字显影、弹性落位和循环微光；每套模板配多组透明贴纸分散在多屏，自动增长版全部转成纯矢量路径。
- **Agent 无关**：`agent.name` 是总结对象，`agent.invoked_in` 是当前调用平台，模板自动替换名称与年份。
- **事实驱动**：数字来自原始记录或确定性聚合，不把缺失值编成“完整统计”。
- **隐私先行**：支持隐藏项目、仅展示项目、别名和指标区间；默认清除邮箱、手机号、密钥与长令牌。
- **可核验产物**：提供 SVG 校验器、8 套动态/静态成品、本地预览和可复制的公众号 HTML。

## 支持的 Agent

| Agent / 平台 | 推荐输入 | 使用方式 |
|---|---|---|
| WorkBuddy | 当前任务、项目、导出的年度会话记录 | 直接调用，或先把记录整理为通用 JSON |
| DeepSeek | 历史会话导出、工作区文件、API 返回记录 | 在 DeepSeek 中调用 Skill；记录缺失时导入导出文件 |
| Tree / Trae | 项目清单、会话导出、Git 与任务完成记录 | 将 `records` 交给聚合器 |
| 豆包 | 导出的对话/任务记录或可访问的业务数据 | 整理为统一快照后渲染 |
| 通义千问 | 导出记录、知识库/应用日志或核验后的数据 | 整理为统一快照后渲染 |
| Codex / Claude Code | 本地会话、项目目录、Git 和用户授权汇总 | 可直接生成快照与整套模板 |

不同版本的可导出字段可能不同。Skill 不会假设某家平台在每台设备上都有固定日志路径，也不伪造平台 API。适配说明与能力边界见 [`references/agent-adapters.md`](ai-summary-svg/references/agent-adapters.md)。

## 快速开始

要求 Python 3.10 或更高版本；渲染与校验只使用标准库。

```bash
git clone https://github.com/nexsjournal/AISummary-longSVG.git
cd AISummary-longSVG
```

### 1. 从通用记录生成快照

`records.json` 中每条记录至少提供 `started_at`、`project` 和 `category`；可选提供 `tokens`（或 `total_tokens`）用于逐日热力的深浅分档。个人介绍（`profile`）与展望文案（`outlook`）直接写在年度快照中，均为可选。完整记录示例见 [`agent-records.example.json`](ai-summary-svg/references/agent-records.example.json)。

```bash
python3 ai-summary-svg/scripts/aggregate_records.py \
  --records path/to/records.json \
  --agent WorkBuddy \
  --invoked-in DeepSeek \
  --year 2026 \
  --out path/to/year_snapshot.json
```

也可以直接使用完全虚构、可重复生成的 Demo Agent 示例快照：

```text
examples/demo-agent-2026/data/year_snapshot.json
```

### 2. 一次性直出

```bash
python3 ai-summary-svg/scripts/render_year.py \
  --data path/to/year_snapshot.json \
  --out path/to/output \
  --gallery
```

打开 `path/to/output/final/wechat-growing-preview.html` 查看 390px 公众号自动增长默认版：首屏一屏，每 6 秒向下长高一屏，约 60 秒到达 11 屏并在 66 秒后保持完整长图。`path/to/output/final/preview.html` 保留为手动滚动备份；把 `final/wechat-growing-article.html` 的内容粘贴到微信公众号编辑器即可继续排版。

### 3. 校验

```bash
python3 ai-summary-svg/scripts/validate_svg.py path/to/output
```

校验器会检查禁用标签、事件属性、动画属性、内嵌图片、尺寸、屏数与单文件体积。

## 一句话调用 Skill

把 `ai-summary-svg/` 复制到平台的 Skill / 工作区目录，然后发送：

```text
用 ai-summary-svg，总结我 2026 年在 WorkBuddy 上的全部项目和开发记录。
敏感项目自动脱敏，不用让我选风格，直接生成最终公众号 SVG。
```

换平台时只改“总结对象”和 `invoked_in`：

```text
在 DeepSeek 里调用 ai-summary-svg，总结我 2026 年在豆包上的记录；
客户项目只显示别名和区间，直接直出。
```

基本流程：

1. 识别或确认 `agent.name`、`agent.invoked_in` 与年份。
2. 读取用户授权的记录；缺失时要求导出文件或最小事实清单。
3. 默认执行敏感项目保护，用户可一次补充隐藏或区间展示规则。
4. 确定性聚合为 `year_snapshot.json`。
5. 渲染 8 套模板，并为每套自动生成公众号自动增长版、手动滚动版、定时叙事版与静态版。
6. 校验并交付 `final/`、完整风格库和本地画廊。

完整 Agent 指令见 [`ai-summary-svg/SKILL.md`](ai-summary-svg/SKILL.md)。

## 8 套视觉系统

<table>
  <tr>
    <td align="center"><img src="docs/previews/xdr-noir.svg" width="150"><br><b>XDR 夜场</b></td>
    <td align="center"><img src="docs/previews/orvane-swiss.svg" width="150"><br><b>瑞士字标</b></td>
    <td align="center"><img src="docs/previews/quad-montage.svg" width="150"><br><b>四格蒙太奇</b></td>
    <td align="center"><img src="docs/previews/parasol-passing.svg" width="150"><br><b>杏色穿行</b></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/previews/kern-type.svg" width="150"><br><b>实验字体海报</b></td>
    <td align="center"><img src="docs/previews/shutter-spread.svg" width="150"><br><b>百叶跨页</b></td>
    <td align="center"><img src="docs/previews/riso-print.svg" width="150"><br><b>套印错位</b></td>
    <td align="center"><img src="docs/previews/dial-index.svg" width="150"><br><b>表盘落字</b></td>
  </tr>
</table>

完整 Demo 与画廊在本地生成，步骤见 [`examples/demo-agent-2026/README.md`](examples/demo-agent-2026/README.md)。

## 输出结构

```text
output/
├── final/                    # 可直接进入发布流程的推荐方案
│   ├── wechat-growing-preview.html # 390px 自动增长默认版
│   ├── wechat-growing-article.html # 复制到公众号的自动增长 HTML
│   ├── wechat-growing.svg          # 纯矢量 10–11 屏长图
│   ├── wechat-grow-canvas.svg      # 透明宽度动画画布
│   ├── preview.html                # 390px 手动滚动备份
│   ├── article.html
│   ├── long.svg
│   ├── timeline-preview.html       # 定时叙事 / 开发核对
│   ├── timeline-article.html
│   ├── timeline-long.svg
│   ├── static-long.svg
│   └── cover.svg
├── gallery.html              # 全部风格选择入口
├── manifest.json             # Agent、年份、动效与可见性摘要
└── <theme>/                  # 8 套完整风格的同类产物
```

### 动效设计

| 模式 | 文件 | 行为 |
|---|---|---|
| 公众号自动增长版（默认） | `wechat-growing.svg` + `wechat-grow-canvas.svg` / `wechat-growing-article.html` | 11 屏约 66 秒：首屏 1 屏起，透明画布宽度从 `100%` 每 6 秒增加 `100%`，60s 达到 `1100%`，66s 后保持完整长图；不回缩、不循环，正文随文档流下移 |
| 手动滚动备份 | `long.svg` / `article.html` | 10–11 屏从一开始就处于最终可读状态；每屏保留不遮挡正文的 SMIL 装饰循环 |
| 定时叙事版 | `timeline-long.svg` / `timeline-article.html` | 约 57–63 秒逐屏展开：零高容器内的长 SVG 由定时画布按宽度分段撑开，场景内再分批入场（月份索引逐条落位、票据缩放错拍、工作流节点连线、年历逐批点亮与数字滚动），不是整页统一上滑 |
| 静态终态 | `static-long.svg` | 无动画，作为兼容性降级与审稿底稿 |

公众号不会执行外部 JavaScript。自动增长版通过“零高、可溢出内层 + 透明宽度画布撑高外层”实现真实文档流增长，不依赖根 `height`/`viewBox` 动画、滚动监听或脚本注入；手动滚动版作为兼容备份保留。

## 数据格式

统一快照使用 `schema_version: 2`，核心字段：

```json
{
  "schema_version": 2,
  "title": "2026 WorkBuddy 年度项目总结",
  "year": 2026,
  "agent": {
    "name": "WorkBuddy",
    "invoked_in": "DeepSeek",
    "source": "user-exported records"
  },
  "totals": {
    "valid_top_level_sessions": 320,
    "active_days": 146,
    "normalized_workspaces": 28,
    "agent_turn_runtime_hours": 218.4
  },
  "monthly": [],
  "categories": [],
  "daily": [
    {"date": "2026-01-02", "sessions": 2, "tokens": 12000}
  ],
  "profile": {
    "name": "你的昵称",
    "role": "你在做的事",
    "bio": "一句话介绍",
    "focus": ["关键词 1", "关键词 2"]
  },
  "outlook": {
    "title": "AI 会继续向前。",
    "lead": "方向、判断与作品，仍然由人给出。",
    "points": [
      {"title": "更深的协作", "text": "从问答到一起把事做完。"}
    ]
  },
  "flagship_lines": [],
  "project_atlas": {}
}
```

完整 JSON Schema：[`year-snapshot.schema.json`](ai-summary-svg/references/year-snapshot.schema.json)。

旧字段 `codex_turn_runtime_hours` 仍可读取；新数据统一使用 `agent_turn_runtime_hours`。

`daily` 是可选字段：可由聚合器从带 `tokens` 的记录自动生成，也可直接写入快照。只有当一年内每个有记录的日期都带 `tokens` 时，热力页才启用 4 级 token 深浅；否则整张图退化为“有记录 / 无记录”二元显示。缺少 `daily` 时仍会生成空白年历，但不会估算每日数据。

`profile` 与 `outlook` 都是可选字段。没有 `profile`（或 `"enabled": false`）时不会生成个人介绍页；没有 `outlook` 时使用内置的展望文案。最后页会自动写出下一年的“`YYYY` 见。”。

## 隐私与展示边界

使用 `--visibility` 指定展示策略：

```bash
python3 ai-summary-svg/scripts/render_year.py \
  --data path/to/year_snapshot.json \
  --out path/to/output \
  --visibility ai-summary-svg/references/project-visibility.example.json \
  --gallery
```

- `hide`：项目名与事实不进入任何 SVG 文本。
- `mask`：只展示别名、脱敏摘要、会话/时长区间与模糊周期。
- `only_show`：只展示白名单项目。
- 未指定策略时仍自动遮蔽客户、内部、机密与未发布标记，并清除邮箱、手机号、密钥与长令牌。

规则文档：[`project-visibility.md`](ai-summary-svg/references/project-visibility.md)。

## 公众号兼容

- 正文 SVG 禁止 `id`、脚本、`<style>`、渐变、滤镜、`mask`、`clipPath`、`pattern` 与外部资源。
- 动画只使用 `opacity`、`transform`、`stroke-dashoffset`、`width`、`height`、`y`；自动增长版不在根 `height`/`viewBox` 上做动画。
- 手动滚动与定时叙事版可内嵌 `data:image` 素材；自动增长版会自动把 `<image>` 替换为 `assets/wechat-vectors.json` 里的纯矢量路径组（运行时只依赖标准库）。维护素材时用 `scripts/build_vector_assets.py`（现有 Pillow + vtracer 开发环境）重建清单。
- 动态正文目标 `≤640 KB`；当前 8 套自动增长版约 255–424 KB。
- 不使用自定义字体，按 390px 手机宽度做排版审计。
- 未提供公众号凭据时不会声称已发布；提交前仍需在手机微信中真机试播。

## 仓库结构

```text
.
├── README.md
├── LICENSE
├── ai-summary-svg/
│   ├── SKILL.md
│   ├── scripts/
│   │   ├── aggregate_records.py
│   │   ├── snapshot.py
│   │   ├── render_year.py
│   │   ├── render_year_v2.py
│   │   ├── build_wechat_growing.py
│   │   ├── build_wechat_slideshow.py
│   │   ├── build_vector_assets.py
│   │   ├── vectorize_wechat_assets.py
│   │   ├── sanitize_wechat_svg.py
│   │   ├── renderer_core.py
│   │   └── validate_svg.py
│   ├── references/
│   └── assets/
├── examples/demo-agent-2026/
│   ├── generate_demo.py
│   └── data/year_snapshot.json
├── tools/
│   └── package_skill.py          # SkillHub / WorkBuddy 上传包构建与校验
└── docs/
    ├── previews/             # README 预览图与 8 套封面
    └── wechat-svg-compatibility.md
```

## 发布打包

```bash
python3 tools/package_skill.py
```

- SkillHub：`dist/ai-summary-svg-<version>.zip`。包内只保留 UTF-8 文本；PNG/JPEG 会转存到 `assets/asset-bundle.json`，渲染器缺失原图时自动回退读取。
- WorkBuddy：`dist/ai-summary-svg.zip`。文件名不带版本号，保留原始位图素材。
- 两个包都只包含运行文件，不包含测试、图标、内部升级报告、缓存或 `.DS_Store`。

## 开发与验证

```bash
python3 -m py_compile ai-summary-svg/scripts/*.py
python3 -m unittest discover -s ai-summary-svg/tests
python3 examples/demo-agent-2026/generate_demo.py
python3 ai-summary-svg/scripts/render_year.py \
  --data examples/demo-agent-2026/data/year_snapshot.json \
  --out examples/demo-agent-2026/style-library --gallery
python3 ai-summary-svg/scripts/validate_svg.py examples/demo-agent-2026/style-library
```

修改位图素材后，若要让 `wechat-growing` 继续输出纯矢量版本，先重建矢量清单，再跑测试：

```bash
python3 ai-summary-svg/scripts/build_vector_assets.py --quality compact --max-dim 420
python3 -m unittest discover -s ai-summary-svg/tests
```

验证重点：

- 任意 Agent 名称与年份不残留示例 `CODEX`。
- 1–12 个月的数据都能进入月度图。
- 8 套模板在 390px 下无横向溢出。
- `wechat-growing-preview.html` 约 60s 从 1 屏长高到 11 屏、66s 后保持；手动滚动备份不包含定时撑高画布。
- 隐藏、别名与区间项目不泄漏到 SVG、HTML 或 `manifest.json`。

## 贡献

欢迎提交新的 Agent 导入适配器、数据导出示例、模板修正与公众号兼容测试。请保持以下原则：

1. 数字可追溯，不引入演示数据冒充用户事实。
2. 正文继续满足微信 SVG 禁用项。
3. 新增模板必须在 390px 宽度检查叠字、越界和卡片溢出。
4. 涉及隐私的测试只使用合成数据。

## License

[MIT](LICENSE) © 2026 nexsjournal
