---
name: ai-summary-svg
slug: ai-summary-svg
displayName: "AI 年度总结 SVG"
display_name: "AI 年度总结 SVG"
display_name_en: "AI Summary SVG"
category: Design Tools
description: "当用户想做年度总结、年终项目回顾，或把过去一年在任一 AI Agent（WorkBuddy、DeepSeek、Tree/Trae、豆包、通义千问、Codex、Claude Code 等）上的项目、会话与交付记录做成会自动向下长高的微信公众号动态 SVG 长图时使用。默认自动脱敏，先出 8 套风格让用户挑一套再定稿；用户已指定风格时直接按该风格定稿。"
description_zh: "把任意 AI Agent 的年度项目记录，一句直出成带动画的微信公众号 SVG 长图。"
description_en: "Turn a year of AI Agent work into an auto-growing animated WeChat SVG long-form report."
summary: "把任意 AI Agent 的年度项目、会话与交付记录，自动脱敏并确定性聚合，生成 8 套自动向下长高的微信公众号动态 SVG 长图。"
examples_zh:
  - "用 ai-summary-svg，总结我 2026 年在 WorkBuddy 上的全部项目和开发记录。"
  - "把我在 DeepSeek 这一年的项目和会话导出，做成一张公众号年度总结长图。"
examples_en:
  - "Summarize my 2026 WorkBuddy projects into a WeChat SVG year-in-review."
  - "Turn my DeepSeek project export into an animated annual review long image."
version: "1.1.1"
author: "nexsjournal"
license: MIT
homepage: https://github.com/nexsjournal/AISummary-longSVG
tags: [annual-review, wechat, svg, smil, data-visualization, agent-agnostic, workbuddy, deepseek]
---

# AI 年度总结 SVG

## 核心能力

- 总结对象是用户指定的 Agent，不在模板里写死 Codex。
- 先做确定性事实聚合，再进入视觉叙事；数字不猜、不补造。
- 先出 8 套风格供选择：用户已指定风格时直接定稿；未指定时先展示 8 套，等用户选定后用该风格生成 `final/`（用户说“你帮我选”时用默认推荐 `xdr-noir`）。每套自动生成公众号自动增长版（默认）、手动滚动备份、定时叙事版和静态终态。
- 公众号正文不使用 JS、`<style>`、渐变、滤镜、mask、clipPath 或跨对象交互。
- 公众号默认自动增长版从首屏一屏开始，每 6 秒向下长高一屏并最终保持完整长图；手动滚动备份版全页始终存在，打开即可下滑。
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

需要固定展示名或项目索引槽位时，可加 `--visibility path/to/visibility.json`（或在 records JSON 顶层放 `project_visibility`），聚合时会把策略应用到快照并写入 `project_visibility`，后续重渲染不会回退；`--profile path/to/profile.json` 可同步保留个人页资料。`display_replacements` 用于展示名改写，`project_atlas_overrides` 用于覆盖某个索引分组。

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
- `final/wechat-growing-preview.html`：390px 公众号自动增长默认预览（首屏一屏，约 60s 到 11 屏，66s 后保持）
- `final/wechat-growing-article.html`：复制到公众号编辑器的自动增长 HTML
- `final/wechat-growing.svg` + `final/wechat-grow-canvas.svg`：纯矢量长图与透明宽度撑高画布
- `final/article.html`：复制到公众号编辑器的手动滚动正文 HTML
- `final/preview.html`：390px 手动滚动备份预览
- `final/long.svg`：10–11 屏（含个人介绍时 11 屏）全页始终存在、装饰持续运行的主 SVG
- `final/timeline-preview.html`：可选的定时叙事预览
- 8 套独立风格目录与 `gallery.html`；每个主题目录都包含同类的 `wechat-growing*`、`timeline-*`、`static-long.svg` 与预览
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

### 公众号自动增长长图版（逐屏展开默认方案）

`render_year.py` 会为每个主题自动生成，不需要手工追加一步。若要单独调试或重跑某个 `timeline-long.svg`，使用：

```bash
python3 scripts/build_wechat_growing.py \
  --input path/to/timeline-long.svg \
  --output path/to/wechat-growing-long.svg \
  --canvas-output path/to/wechat-grow-canvas.svg
```

生成一对纯 inline SVG：

- `wechat-growing-long.svg`（渲染器落盘为 `wechat-growing.svg`）：保留完整 `1080×N×1920` viewBox 与全部页面动画；第 2–N 页的入场/专属转场默认提前 0.4s（露出时长 0.8s 的一半），让页面长高时转场已开始、完全露出后不被裁切；可用 `--animation-lead-seconds` 调整。路径只做语义不变的空格/前导零压缩。
- `wechat-grow-canvas.svg`：`viewBox="0 0 1080 1920"` 的透明画布，用一条 `width` SMIL 从 `100%` 逐段增至 `N×100%`（每 6s 边界前 0.8s 增长），`dur="N×6s"`、`fill="freeze"`、不循环。因为宽高比固定，画布高度和文档流会真实增长。

公众号粘贴版外壳（不要把长图包进固定高度容器）：

```html
<section style="width:100%;overflow:hidden;line-height:0;text-align:center;background-color:#F4E4C7;margin:0 0 28px;">
  <section style="height:0;overflow:visible;line-height:0;width:100%;"><!-- wechat-growing-long.svg --></section>
  <!-- wechat-grow-canvas.svg -->
</section>
```

该结构避开根 `height`/`viewBox` 动画：长图层在零高、可溢出容器中铺满全图，由外层 `overflow:hidden` 裁切；透明画布按 `width` 增长撑开外层高度，从而逐屏露出长图并把正文自然下推。页面过完后只保留最终 `fill="freeze"` 状态，不回缩、不重播。11 屏时画布在 60s 达到 `1100%`，第 11 屏动画在 66s 左右播完并保持完整长图。

本地兼容性复核可用保守清洗模拟器（仅保留白名单 SVG 标签/属性，删除 `id`/`class`/事件/脚本/样式表/外部图片等）：

```bash
python3 scripts/sanitize_wechat_svg.py path/to/article-fragment.html \
  --output path/to/sanitized.html \
  --report path/to/sanitize-report.json
```

自动增长版在渲染器内先调用 `vectorize_wechat_assets.py`，按 `assets/wechat-vectors.json` 把 `<image>` 替换成内联路径组，因此 8 套主题的 `wechat-growing.svg` 均为纯矢量、0 个 `<image>`；运行时仍只依赖 Python 标准库。修改位图素材后，用维护脚本重建清单：

```bash
python3 scripts/build_vector_assets.py --quality compact --max-dim 420
```

SkillHub 纯文本包不携带 PNG/JPEG，而是把它们写入 `assets/asset-bundle.json` 的 data URI；`asset_data_uri()` 在找不到原图时会自动读取该文件，不需要改成外链或转义路径。

没有公众号草稿权限或用户禁止同步时，只能报告本地清洗与浏览器实测结论；真机微信保存后回读仍需号主确认。

### 公众号固定单屏翻页版（可选取代方案）

需要把长图变成固定一屏、自动翻页的公众号 SVG 时，用通用转换脚本：

```bash
python3 scripts/build_wechat_slideshow.py \
  --input path/to/timeline-long.svg \
  --output path/to/wechat-auto-slideshow.svg \
  --theme parasol-passing
```

输出固定 `viewBox="0 0 1080 1920"`，每屏 6 秒（约 5 秒停留 + 1 秒整页纸页扫过转场），11 屏共 66 秒并循环；原逐页入场、专属转场与可用的环境循环全部改为 `repeatCount="indefinite"` 调度，不依赖 JS/CSS/`<style>`/`<image>`（输入已矢量化的 SVG 时）。如原 `timeline-long.svg` 仍含 `<image>`，先用对应主题的素材处理流程转成纯矢量，再生成公众号自动版。

## 动效契约

### 自动增长长图（文章顶部默认）

- 首屏只显示一屏；透明画布的 `getBoundingClientRect().height` 与文章 SVG 外壳高度每 6 秒增长一屏，正文随文档流下移。
- 长图层始终是完整 `1080×N×1920` 的纯矢量 SVG，页面入场与专属转场沿用 `timeline-long.svg`；每套转场必须风格独立：XDR 光带/扫描、Orvane 网格书签、Quad 拼贴纸带与审批贴纸、Parasol 撕纸/落叶/日历红圈、Kern 字形切片、Shutter 十二片百叶、Riso 粉蓝双版与滚筒、Dial 红针与刻度弧。不通过 JS、`<style>`、`clipPath`、`mask`、`filter` 或外部图片实现。
- 画布动画只播放一次并 `fill="freeze"`；到最终一屏后保持完整长图，不回到首屏、不回缩。
- 最终尺寸与单屏比例一致：390px 页面（内容宽 350px）从约 `350×622.22` 增长到约 `350×N×622.22`，页面无横向溢出。
- 每页除专属转场外，还有内容相关微动效（项目流线游标、工作流轨道光点、逐日峰值脉冲、数字滚动、柱条生长、索引舞台、边缘主题特征）；不要所有页面只做同一套 fade/rise。

### 手动滚动备份

- `long.svg` 直接包含完整的 10 或 11 屏，不靠零高容器和定时画布撑开。
- 每个页面在打开时就处于最终可读状态。
- 每屏保留一个不遮挡正文的 SMIL 装饰循环；用户可以立即下滑，不必等待 6 秒。
- `article.html` 直接把完整长 SVG 放进正常文档流。

### 备选：定时叙事 / 固定翻页

- `timeline-long.svg` 保留逐屏转场、入场和数字动画：标题与结语逐字显影，贴纸与卡片弹性落位并轻微回弹，装饰加入循环微光；每套使用不同的页面转场引导（如杏色穿行的落叶、百叶跨页的百叶上掀、套印错位的双版横移），全部只使用 SMIL。
- `build_wechat_growing.py` 生成自动增长版与零高容器 + 定时画布；`build_wechat_slideshow.py` 仍可生成固定 `1080×1920`、66 秒循环的单屏翻页备选。
- 两种定时版均保留逐页专属转场；固定翻页版会重写页面动画为循环调度，增长版保留一次性入场并最终停在完整长图。

### 静态降级

- `static-long.svg` 不带动画，作为平台规则变化、低端设备和关闭动画时的终态。

## 视觉系统

8 套原创方向及其气质见 [references/style-library.md](references/style-library.md)。图片策略见 [references/image-assets.md](references/image-assets.md)。

- 每套同时使用透明抠图素材、必要的整幅场景与 SVG 图形，不以代码硬画人物、纸张或立体物。
- 每套新增的 2–4 个贴纸素材按主题材质生成并分散落位；自动增长版对这些素材做路径化，避免 `<image>` 在微信保存时被清除。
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
2. 打开 `final/wechat-growing-preview.html`，在 390px 宽确认首屏一屏、约 6/12/60/66s 时逐次长高到 2/3/11 屏，72s 仍保持不回缩；同时检查 `final/preview.html` 手动滚动备份。
3. 检查文字是否越界、卡片溢出、标题碰撞、图片压字、柱状图图例与颜色。
4. 检查逐日热力页：全年日期完整、上下两段月份标签不重叠、图例与峰值说明不压格、活跃格供深仅来自完整每日 Token。
5. 检查月度索引、错位票据与三步工作流的对齐、内边距和文字截断；装饰不得压住正文。
6. 杏色穿行按 350px 展示宽度检查说明与标签字号，不得出现低于 32 SVG px（约 10.4 CSS px）的说明性文字；个人页、去向页、工具页与逐日/展望页的贴纸和插画需避开正文。
7. 检查封面在最前、个人页只在提供 `profile` 时出现在封面之后；展望页位于最后且包含下一年的“`YYYY` 见。”。
8. 检查 Agent 名称和年份是否替换完整，除项目专名外不应残留示例中的 `CODEX`。
9. 检查隐藏项目是否进入 SVG、HTML 或 `manifest.json`。
10. 检查 `final/wechat-growing-article.html` 含零高容器 + 透明宽度画布且无 `<image>`；`final/article.html` 不包含撑高画布。
11. 运行 `sanitize_wechat_svg.py` 做保守清洗模拟，确认保留全部文本、路径、动画与增长画布；真实公众号草稿保存后回读仍需号主确认。

## 公众号硬约束

- 正文 SVG 不写 `id`、脚本、`<style>`、渐变、滤镜、`mask`、`clipPath`、`pattern`。
- 动画只动 `opacity`、`transform`、`stroke-dashoffset`、`width`、`height`、`y`。
- 不依赖自定义字体；标题长度按 1080 画布保守排版。
- 每屏只讲一个数字、关系、项目或转折；关键事实在静态终态也完整可读。
- 动态正文保守目标 `<640 KB`。
- 手动滚动/定时叙事版可用 `data:image` 内嵌；公众号默认自动增长版必须先生成纯矢量路径（`wechat-vectors.json`），不得含 `<image>`。
- 未提供公众号凭据时只交付可粘贴素材，不声称已经发布；发布前必须在手机微信真机试播。

## 隐私

- 原始会话、源码、客户名、密钥和内部链接留在本地。
- `AppSecret` 不进入提示词、快照、分镜、SVG 或仓库。
- `hide` 项目不进入公开稿；核心项目不足四张时用“…”保持版式。
- `mask` 项目只显示别名、脱敏摘要与区间，不显示精确会话数和小时数。
- 发布、群发和对外授权始终交给号主；Skill 最多生成草稿素材。
