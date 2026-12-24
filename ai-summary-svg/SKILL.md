---
name: ai-summary-svg
display_name: "AI 年度总结 SVG"
display_name_en: "AI Summary SVG"
description: "当用户想做年度总结、年终项目回顾，或把过去一年在任一 AI Agent（WorkBuddy、DeepSeek、Tree/Trae、豆包、通义千问、Codex、Claude Code 等）上的项目、会话与交付记录做成可手动滚动的微信公众号动态 SVG 长图时使用。默认自动脱敏，先出 8 套风格让用户挑一套再定稿；用户已指定风格时直接按该风格定稿。"
description_zh: "把任意 AI Agent 的年度项目记录，一句直出成带动画的微信公众号 SVG 长图。"
description_en: "Turn a year of AI Agent work into an animated, scrollable WeChat SVG long-form report."
examples_zh:
  - "用 ai-summary-svg，总结我 2026 年在 WorkBuddy 上的全部项目和开发记录。"
  - "把我在 DeepSeek 这一年的项目和会话导出，做成一张公众号年度总结长图。"
examples_en:
  - "Summarize my 2026 WorkBuddy projects into a WeChat SVG year-in-review."
  - "Turn my DeepSeek project export into an animated annual review long image."
version: "1.0.0"
author: "nexsjournal"
---

# AI 年度总结 SVG

## 核心能力

- 总结对象是用户指定的 Agent，不在模板里写死 Codex。
- 先做确定性事实聚合，再进入视觉叙事；数字不猜、不补造。
- 先出 8 套风格供选择：用户已指定风格时直接定稿；未指定时先展示 8 套，等用户选定后用该风格生成 `final/`（用户说“你帮我选”时用默认推荐 `xdr-noir`）。同时提供手动滚动主版、定时叙事版和静态终态。
- 公众号正文不使用 JS、`<style>`、渐变、滤镜、mask、clipPath 或跨对象交互。
- 主交付版全页始终存在并可手动滚动，不会要求用户等待计时器把下一页展开。
- 敏感项目默认自动隐藏或改为别名与区间；用户可补充不展示、仅展示或只给区间的项目。

## 开始前确认

只确认真正缺失的信息：

1. **总结对象 `agent.name`**：WorkBuddy、DeepSeek、Tree/Trae、豆包、通义千问、Codex 等。可从用户原话、当前工作区或提供的数据中识别时，直接采用并在结果中说明，不再追问。
2. **调用环境 `agent.invoked_in`**：Skill 当前运行平台。无法自动识别时才询问。
3. **年份**：从用户原话或数据日期识别；用户说“今年”而当前年份尚未结束时，采用用户明确范围，不自行截断。
4. **个人介绍（可选）**：只问一次：“封面之后要不要加一页个人介绍？可以给我昵称/名字、身份或在做的事，以及一句简介（都可选）；不想展示就跳过。” 用户在对话、工作区资料或历史中已给出时直接使用，不重复追问。

前三项明确就直接继续。个人介绍只使用用户提供的内容，不猜测、不补造；`profile` 为空或 `"enabled": false` 时不生成这一页。用户已说“直接做/别问”或平台是一次性任务模式时，默认跳过个人介绍页；AI 展望页始终生成。

风格：如果用户在最初请求里已经点名了风格（如“用杏色穿行”），直接把它作为 `--final-theme` 生成，不再追问。没有指定时，先运行一次 `--gallery` 生成 8 套，把 `gallery.html` 或各套 `preview.html` 给用户，并问一句：“你更喜欢哪一套？告诉我名字就行（比如杏色穿行、XDR 夜场），我用它定稿。” 用户选定后，再用 `--final-theme <key>` 重新生成，把该套复制到 `final/`。如果用户说“你帮我选 / 随便”，默认用推荐风格 `xdr-noir`。

## 展示边界

数据中若出现客户名、内部系统、未发布产品或用户标记为敏感的项目，给出一行可跳过的确认：

> 将自动脱敏后直出。如需调整，请一次补充：不展示的项目、仅展示的项目、只显示别名和指标区间的项目。

用户已说“直接做/别问/按默认”，或平台是一次性任务模式时，不等待回复，直接启用保守默认：

- `auto_mask_sensitive=true`
- 客户、内部、机密、未发布项目默认改为别名与区间
- 清除邮箱、手机号、密钥、Bearer Token 与超长令牌
- 明确不展示的项目不进入任何 SVG 文本

规则见 [references/project-visibility.md](references/project-visibility.md)。

## 数据采集

先读 [references/agent-adapters.md](references/agent-adapters.md)。按以下顺序取数：

1. 当前平台或工作区可用且用户授权的会话、项目、任务、工时与 Git 记录。
2. 用户提供的导出文件、表格或粘贴记录。
3. 用户明确给出的项目和指标清单。

不要假设 WorkBuddy、DeepSeek、Tree/Trae、豆包、通义千问在每台设备上都有固定日志目录，也不要编造平台 API。没有可读记录时，只要求用户提供导出文件或最小事实清单。

### 通用记录 → 年度快照

把有效顶层会话整理为 `records`，最短只需 `started_at`、`project`、`category`；可选的 `tokens` 会按日聚合用于逐日热力分档。记录示例见 [references/agent-records.example.json](references/agent-records.example.json)。

```bash
python3 scripts/aggregate_records.py \
  --records path/to/records.json \
  --agent WorkBuddy \
  --invoked-in DeepSeek \
  --year 2026 \
  --out path/to/year_snapshot.json
```

聚合器会确定性生成：

- 总会话、活跃日、项目/工作现场、Agent 回合时长、完成回合和 Git 仓库
- 1–12 个月的月度会话与活跃日
- 逐日活跃记录 `daily`（`date`、`sessions`，以及 Token 完整时的 `tokens`）
- 最多 7 个方向；超出时合并为前 6 项加“其他”
- 4 个核心项目
- 产品、AI/Skill、内容品牌、游戏/实验四组项目索引

已有汇总数据时，可直接按 [references/year-snapshot.schema.json](references/year-snapshot.schema.json) 生成快照。`daily`、`profile`、`outlook` 都是可选字段：`daily` 中若某天只有部分会话带 Token，该天不写入 `tokens`，整张热力图退化为“有记录 / 无记录”二元显示；`profile` 用于封面后的个人介绍；`outlook` 用于覆盖结尾展望的标题、要点与结语。旧版 `codex_turn_runtime_hours` 仍兼容，但新数据统一使用 `agent_turn_runtime_hours` 与 `agent.name`。

## 直出命令

```bash
python3 scripts/render_year.py \
  --data path/to/year_snapshot.json \
  --out path/to/output \
  --gallery
```

这会生成：

- `final/`：默认推荐风格的发布直出版
- `final/article.html`：复制到公众号编辑器的正文 HTML
- `final/preview.html`：390px 手动滚动预览
- `final/long.svg`：10–11 屏（含个人介绍时 11 屏）全页始终存在、装饰持续运行的主 SVG
- `final/timeline-preview.html`：可选的定时叙事预览
- 8 套独立风格目录与 `gallery.html`
- `manifest.json`：Agent、年份、动效模式、最终风格与可见性摘要

用户已经指定风格（或用户已选定风格）时，用 `--final-theme` 生成：

```bash
python3 scripts/render_year.py \
  --data path/to/year_snapshot.json \
  --out path/to/output \
  --gallery \
  --final-theme xdr-noir
```

可用值：`xdr-noir`、`orvane-swiss`、`quad-montage`、`parasol-passing`、`kern-type`、`shutter-spread`、`riso-print`、`dial-index`。省略 `--final-theme` 时仍会生成全部 8 套并把推荐款放进 `final/`，但向用户交付前应确认最终风格——未指定时按上面的“先展示 8 套再问一句”处理。

## 动效契约

### 主版：手动滚动

- `long.svg` 直接包含完整的 10 或 11 屏，不靠零高容器和定时画布撑开。
- 每个页面在打开时就处于最终可读状态。
- 每屏保留一个不遮挡正文的 SMIL 装饰循环；用户可以立即下滑，不必等待 6 秒。
- `article.html` 直接把完整长 SVG 放进正常文档流。

### 备选：定时叙事

- `timeline-long.svg` 保留逐屏转场、入场和数字动画：标题与结语逐字显影，贴纸与卡片弹性落位并轻微回弹，装饰加入循环微光；每套使用不同的页面转场引导（如杏色穿行的落叶、百叶跨页的百叶上掀、套印错位的双版横移），全部只使用 SMIL。
- `timeline-article.html` 使用零高容器 + 定时画布：承载长 SVG 的区块初始高度为 0，第二个 SVG 通过 `width` 动画按屏拉高占位，让下一屏逐段露出；场景内部再按主题分批入场（月份索引逐条、票据缩放错拍、工作流节点与流线、年历逐批点亮与数字滚动），避免所有页面统一上滑。
- 该模式适合发布前录屏或喜欢自动叙事的用户，不作为默认主版。

### 静态降级

- `static-long.svg` 不带动画，作为平台规则变化、低端设备和关闭动画时的终态。

## 视觉系统

8 套原创方向及其气质见 [references/style-library.md](references/style-library.md)。图片策略见 [references/image-assets.md](references/image-assets.md)。

- 每套同时使用透明抠图素材、必要的整幅场景与 SVG 图形，不以代码硬画人物、纸张或立体物。
- 可选个人页位于封面之后，沿用同一套视觉语言，只展示用户提供的昵称、身份、简介与关键词；没有 `profile` 时整页省略。
- 最后一页固定为“对 AI 的展望”：标题、引导句、最多 3 个要点与结语，底部自动写出下一年的“`YYYY` 见。”。
- 透明图用 `meet` 完整显示，整幅照片才用 `slice`。
- 图片分散到封面、屏幕内部、背景边缘、卡片与贴纸位，至少覆盖 6 屏；同一贴纸不要在所有页面重复，按内容与留白选择位置。
- 文字不压住表盘、图片主体或正文；卡片摘要按中英文词界换行。
- 柱状图颜色表达明确语义，不靠难分辨的循环渐变。
- 月度节奏页统一为编号式月份索引（月份数字、英文缩写、会话量、活跃日、长度条），不再使用单张卡片包柱状图。
- 核心项目页使用两张错位票据/贴纸卡 + 中央流线；工具页使用三步编号、连接线与条目列表；年度活跃页使用上下两段周历矩阵，不套外框卡片。

## 校验

```bash
python3 scripts/validate_svg.py path/to/output
```

必须全部通过，并继续做可见检查：

1. 打开 `gallery.html` 看 8 套差异和推荐标识。
2. 打开 `final/preview.html`，在 390px 宽确认没有等待计时器才出现的页面。
3. 检查文字是否越界、卡片溢出、标题碰撞、图片压字、柱状图图例与颜色。
4. 检查逐日热力页：全年日期完整、上下两段月份标签不重叠、图例与峰值说明不压格、活跃格供深仅来自完整每日 Token。
5. 检查月度索引、错位票据与三步工作流的对齐、内边距和文字截断；装饰不得压住正文。
6. 检查封面在最前、个人页只在提供 `profile` 时出现在封面之后；展望页位于最后且包含下一年的“`YYYY` 见。”。
7. 检查 Agent 名称和年份是否替换完整，除项目专名外不应残留示例中的 `CODEX`。
8. 检查隐藏项目是否进入 SVG、HTML 或 `manifest.json`。
9. 检查 `final/article.html` 不包含定时撑高画布；`timeline-article.html` 才允许。

## 公众号硬约束

- 正文 SVG 不写 `id`、脚本、`<style>`、渐变、滤镜、`mask`、`clipPath`、`pattern`。
- 动画只动 `opacity`、`transform`、`stroke-dashoffset`、`width`、`height`、`y`。
- 不依赖自定义字体；标题长度按 1080 画布保守排版。
- 每屏只讲一个数字、关系、项目或转折；关键事实在静态终态也完整可读。
- 动态正文保守目标 `<640 KB`。
- 图片以 `data:image` 内嵌；若公众号接口要求图床，发布前再上传替换。
- 未提供公众号凭据时只交付可粘贴素材，不声称已经发布；发布前必须在手机微信真机试播。

## 隐私

- 原始会话、源码、客户名、密钥和内部链接留在本地。
- `AppSecret` 不进入提示词、快照、分镜、SVG 或仓库。
- `hide` 项目不进入公开稿；核心项目不足四张时用“…”保持版式。
- `mask` 项目只显示别名、脱敏摘要与区间，不显示精确会话数和小时数。
- 发布、群发和对外授权始终交给号主；Skill 最多生成草稿素材。
