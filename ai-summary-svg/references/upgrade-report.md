# 8 套模板与公众号自动增长能力升级报告

日期：2026-12-25

## 结论

- 8 套主题均完成视觉层级、逐页大转场、内容微动效与贴图落位升级，并保留 `parasol-passing` 的杏色穿行体系。
- `render_year_v2.py` 已把所有主题的公众号自动增长产物纳入默认渲染链路：每套自动输出 `wechat-growing.svg`、`wechat-grow-canvas.svg`、`wechat-growing-article.html`、`wechat-growing-preview.html` 与两份 JSON 报告。
- 自动增长版在 390px 测试页中从 `693.33px` 依次长到 `1386.66 / 2080 / 4160 / 7626.66px`（对应 1 / 2 / 3 / 6 / 11 屏），60s 达到完整 11 屏，66s 与 72s 保持不回缩、不循环。
- 8 套 `wechat-growing.svg` 均为 11 屏、`1080×21120`、0 `<image>`、无脚本/样式表/裁剪遮罩/滤镜，体积 255.3–423.4 KB；全部 45 个 SVG 产物通过 `validate_svg.py --target-kb 640`。
- 本轮未修改 `/Users/lex/Work/Marketing/wxgzh` 文章目录，未更新微信公众号草稿，也未发布；真实公众号保存回读与手机微信试播仍需由协调方同步验证。

## 通用公众号自动增长能力

### 实现结构

自动增长不依赖动画化根 `height` 或 `viewBox`，而是采用两层 SVG 与文档流配合：

```html
<section style="width:100%;overflow:hidden;line-height:0;text-align:center;">
  <section style="height:0;overflow:visible;line-height:0;width:100%;">
    <!-- 固定 1080×N×1920 viewBox 的纯矢量长图 SVG -->
  </section>
  <!-- viewBox=0 0 1080 1920、width 从 100% 动画到 N×100% 的透明画布 SVG -->
</section>
```

- 透明画布执行一次 `width: 100% → 1100%`、`dur="66s"`、`fill="freeze"` 的 SMIL 动画；每 6 秒完成一次 `100%` 增长，最后 0.8 秒为展开段，之前保留约 5.2 秒可读停留。
- 长图放在 `height:0;overflow:visible` 的内层，由外层 `overflow:hidden` 裁切；画布按自身比例撑高外层并自然下推正文。
- 第 2–11 页的逐页动画默认提前 0.4 秒触发，使长图开始时转场已经开始、页面完全露出后仍能看到关键入画，不会被展开边界截断。
- 动画仅使用 `opacity`、`transform`、`width`、`height`、`y`、`stroke-dashoffset`；不使用 JS、`<style>`、`filter`、`mask`、`clipPath`、`pattern`、渐变或外部图片。
- 自动增长文件不回缩、不循环；60s 到达 11 屏，66s 完成最后一轮页面动画，后续保持完整长图。

### 纯矢量与微信清洗

- `vectorize_wechat_assets.py` 在渲染时仅用 Python 标准库，按 SHA-256 把内嵌 `<image>` 换成 `assets/wechat-vectors.json` 中的 `<g><path .../></g>`，保留 `meet` / `slice` 与对齐方式。
- `build_vector_assets.py` 是离线维护脚本，用项目已有的 Pillow + vtracer 重建纯矢量映射；当前映射含 84 个素材，约 412 KB，不计入正文大小。
- `sanitize_wechat_svg.py` 做保守清洗模拟：删除脚本、样式、`<image>`、裁剪/遮罩/滤镜、ID/class、外链与事件属性，仅保留白名单 SVG/HTML 结构。8 套 `wechat-growing-article.html` 清洗后均保留 2 个 SVG、全部文字与动画。
- 该清洗器用于本地边界验证，不等价于微信服务器最终实现；根节点/嵌套结构在真实保存时是否保持，仍需真草稿回读确认。

### 输出模式

| 模式 | 入口 | 行为 |
|---|---|---|
| 公众号自动增长版（默认） | `wechat-growing-preview.html` / `wechat-growing-article.html` | 首屏一屏，约每 6 秒展开下一屏，60s 到 11 屏，66s 后保持 |
| 手动滚动备份 | `preview.html` / `long.svg` | 完整 11 屏从一开始存在，立即可下滑；保留装饰微动效 |
| 定时叙事版 | `timeline-preview.html` / `timeline-long.svg` | 完整长图按页触发大转场，用于开发核对、录屏和兼容备选 |
| 静态终态 | `static-long.svg` | 无动画的完整可读版 |

## 8 套主题升级

| 主题 | 大范围逐页转场 | 页内内容微动效 | 新增/调整贴图 |
|---|---|---|---|
| `xdr-noir` | `launch-screen-switch`：440px 黑色玻璃光带横扫、全幅蓝色扫描线下压、玻璃聚焦环旋转放大 | 数值滚动、注意力条形增长、项目纵轴游标、工作流光点、峰值脉冲、边缘扫描轨 | 新增 `xdr-cursor.png`（尺度页）、`xdr-portal.png`（产品索引舞台）、`xdr-beam.png`（工具页底部） |
| `orvane-swiss` | `grid-bookmark`：900×1920 网格图版滑入、五条极细构造线交替横切、红/黑/灰绿书签页签垂落回弹 | 数字与环形图绘制、月度柱状生长、项目索引游标、工作流光点、峰值脉冲、边缘索引轨 | 新增 `orvane-index-tab.png`（封面）、`orvane-grid-leaflet.png`（尺度页）、`orvane-ink-roller.png`（产品索引舞台） |
| `quad-montage` | `collage-paste`：橙黑纸带错拍横切、浏览器窗落位、胶带甩入、审批圆章弹压 | 卡片错拍落位、项目/工作流游标、贴纸轻晃、峰值脉冲、胶带与审批贴纸弹入 | 新增 `quad-window-stack.png`（封面）、`quad-torn-memo.png`（尺度页）、`quad-cursor.png`（产品索引舞台）；压缩高频 `quad-check.png` |
| `parasol-passing` | 保留并复核 10 页专属叙事：中缝撕纸、卷尺扫过、月份/项目纸条成堆掉落、雨棚、路牌、圆章、日历翻页与红圈、横向撕纸、日出与纸飞机 | 纸条错拍落位、红圈 `stroke-dashoffset` 绘制、峰值脉冲、工作流游标、落叶/纸飞机环境循环 | 保留上一阶段 6 个新素材（街鸽、纸飞机、街店、路牌、票根、撑伞行人）并复核落位；全主题说明性中文 ≥32 SVG px |
| `kern-type` | `glyph-slice`：巨型 `K/R/X` 字块、钴蓝与荧光竖板、荧光斜线横切、数字印章弹压 | 数字与柱条生长、项目/工作流游标、峰值脉冲、边缘闪点、几何字块重排 | 新增 `kern-acid-slash.png` 与 `kern-cobalt-stair.png`（产品索引舞台）、`kern-checker-shard.png`（封面） |
| `shutter-spread` | `venetian-blinds`：12 片 90×1920 百叶依次纵向压缩/展开，形成真实百叶开合而非整页淡入 | 暖白/朱红页面交替、贴纸弹入轻晃、项目/工作流游标、峰值脉冲、边缘微型百叶 | 新增 `shutter-stamp-ring.png`、`shutter-brass-corner.png`、`shutter-ribbon.png` 于产品索引舞台 |
| `riso-print` | `dual-plate-press`：粉/蓝错版纸张反向横移、滚筒自上而下压过、18 点网点圆章旋转套印 | 双版标题错位、图表生长、项目/工作流游标、峰值脉冲、套印十字与网点微动 | 新增 `riso-ink-roller.png`（月度页）、`riso-registration.png` 与 `riso-halftone-scrap.png`（产品索引舞台）；压缩 `riso-sun.png`、`riso-arrow.png` |
| `dial-index` | `dial-sweep`：巨型刻度盘转动、红针大角度扫读、玻璃镜头缩放、`2026 / NOW / 2027` 索引卡错拍滑入 | 独立红针扫读、脉冲圆环、项目/工作流游标、峰值脉冲、边缘刻度盘微动 | 新增 `dial-loupe.png`、`dial-scale-arc.png`、`dial-balance-wheel.png` 于产品索引舞台；压缩 `dial-face*.png` |

### 素材生成与整理

- 使用内置 `image_gen` 为除 `parasol-passing` 外的 7 套主题各生成 1 张透明 2×2 贴纸表，裁切后每套保留 3 个，共新增 21 个透明 PNG：`xdr-*` 3、`orvane-*` 3、`quad-*` 3、`kern-*` 3、`shutter-*` 3、`riso-*` 3、`dial-*` 3。
- 生成提示词均要求无文字、无 Logo、无水印，按主题色板、纸张/玻璃/金属/油墨材质统一；落位避开正文、主要数字与第三张产品卡。
- 新素材裁掉透明边，最长边缩至 180px，`pngquant` 压到 40–48 色；单张约 2.9–12.2 KB，alpha 通道已核对。
- 高频旧素材 `dial-face.png`、`dial-face-clean.png`、`quad-check.png`、`riso-sun.png`、`riso-arrow.png` 重新压小以腾出体积；`wechat-vectors.json` 重新生成。
- 完整清单与落位说明见 `ai-summary-svg/references/image-assets.md`。

## 最终产物与体积

以 `examples/demo-agent-2026` 快照在临时目录渲染全部 8 套，11 屏均为 `1080×1920`，总 viewBox 为 `1080×21120`。单位：KB。

| 主题 | `long.svg` | `timeline-long.svg` | `static-long.svg` | `wechat-growing.svg` | 增长版 text / path / animations |
|---|---:|---:|---:|---:|---:|
| `xdr-noir` | 368.5 | 464.8 | 361.8 | 295.9 | 274 / 199 / 506 |
| `orvane-swiss` | 359.2 | 493.3 | 352.4 | 255.3 | 300 / 183 / 622 |
| `quad-montage` | 466.5 | 574.3 | 460.7 | 274.3 | 321 / 151 / 510 |
| `parasol-passing` | 530.6 | 637.7 | 508.2 | 423.4 | 305 / 556 / 581 |
| `kern-type` | 333.3 | 431.6 | 327.6 | 294.7 | 292 / 200 / 487 |
| `shutter-spread` | 420.5 | 568.3 | 414.7 | 286.3 | 293 / 103 / 585 |
| `riso-print` | 413.0 | 529.9 | 406.5 | 385.0 | 327 / 251 / 532 |
| `dial-index` | 371.3 | 529.6 | 365.5 | 294.0 | 307 / 525 / 608 |

- 8 套 `wechat-grow-canvas.svg` 均约 0.8 KB，含且仅含 1 个宽度增长动画。
- `parasol-passing/timeline-long.svg` 为最大的非增长版文件（637.7 KB），仍低于 640 KB 目标；所有 `wechat-growing.svg` 为 255.3–423.4 KB。
- 每套 `final/` 同步包含 `cover.svg`、`long.svg`、`timeline-long.svg`、`static-long.svg`、`wechat-growing.svg`、`wechat-grow-canvas.svg`、对应预览/文章 HTML 与 JSON 报告；`gallery.html` 同时提供自动增长、手动滚动和定时叙事入口。

## 390px 浏览器与帧差验收

使用 `ego-browser` 在 390×844、DPR 2 的 Chromium 页面逐时刻暂停 SMIL 取帧。测试页面正文容器宽度为 390px，因此单屏高度为 `390 × 1920 / 1080 = 693.33px`；若文章容器为 350px，则等比对应 `350×622.22px`。

### 自动增长高度（8 套一致）

| 时刻 | 外层 DOM 高度 | 透明画布宽度 | 可见屏数 |
|---:|---:|---:|---:|
| 0.2s | 693.33px | 390px | 1 |
| 5.2s | 693.33px | 390px | 1 |
| 6.5s | 1386.66px | 780px | 2 |
| 11.2s | 1386.66px | 780px | 2 |
| 12.5s | 2080.00px | 1170px | 3 |
| 30.0s | 4160.00px | 2340px | 6 |
| 60.0s | 7626.66px | 4290px | 11 |
| 66.0s | 7626.66px | 4290px | 11 |
| 72.0s | 7626.66px | 4290px | 11 |

- 每套 `document.documentElement.scrollWidth = 390`，横向溢出为 0；最终高度精确对应 `390 × 21120 / 1080 = 7626.66px`。
- 清洗模拟后的 8 套页面仍为 `693.33 → 7626.66 → 7626.66px`（0.2s / 66s / 72s），保留 2 个 SVG、全部文字与动画，无禁用节点。
- 截图采样点：自动增长版 0.2 / 5.2 / 6.5 / 11.2 / 12.5 / 30 / 60 / 66 / 72s；定时叙事版 0.2 / 1.0 / 5.5 / 6.5 / 7.4 / 12 / 13.2s。临时 QA 目录共生成 56 张定时帧、73 张增长帧（含 parasol 完整长图）与清洗模拟页面。

### 转场帧差

下表为 390px 截图中 RGB 单通道差绝对值 `>8` 的像素占比，证明每套在跨页时刻均有明显画面变化，且 6.5s 后仍继续完成页内入场：

| 主题 | 5.5s → 6.5s | 6.5s → 7.4s | 12.0s → 13.2s |
|---|---:|---:|---:|
| `xdr-noir` | 26.8% | 29.8% | 29.3% |
| `orvane-swiss` | 28.8% | 10.4% | 10.5% |
| `quad-montage` | 53.5% | 34.4% | 31.2% |
| `parasol-passing` | 88.5% | 41.2% | 60.2% |
| `kern-type` | 28.9% | 19.4% | 8.5% |
| `shutter-spread` | 95.4% | 35.9% | 79.1% |
| `riso-print` | 44.4% | 34.5% | 10.7% |
| `dial-index` | 23.3% | 14.2% | 11.2% |

### 可读性与边界

- 8 套均通过 11 屏、每屏 `1080×1920`、文本边界与 390px 横向溢出检测；`overflow = 0`。
- `parasol-passing` 最小字号为 32 SVG px；其余 7 套的最小字号为 14–18 SVG px，只用于章节眉题/规格标签，说明、正文与数据注记均 ≥32 SVG px。
- 粗略交叠检测提示数：XDR 1、Orvane 2、Kern 1、Shutter 1、Riso 3，其余 3 套为 0；逐图确认为展示性大字叠层或 Riso 套印层，不是正文/卡片碰撞。关键说明、图表标签、贴纸与正文均经截图目检，无越界、贴边遮挡或低对比正文。
- `docs/previews/` 的 8 张封面 SVG 与 `gallery-preview.png` 已由最新渲染结果更新；README 展示新封面与新版入口。

## 校验命令与结果

```bash
cd /Users/lex/Code/ProjStudy/AISummary-longSVG-skill
python3 -m py_compile ai-summary-svg/scripts/*.py
python3 -m unittest discover -s ai-summary-svg/tests
python3 ai-summary-svg/scripts/validate_svg.py /tmp/aisummary-final.sWAy8d --target-kb 640
git diff --check
```

- `py_compile`：通过。
- `unittest`：19/19 通过，新增覆盖 8 套主题专属转场标识、21 个新素材存在且被内嵌、每套自动增长文件 11 屏/0 图片/冻结不循环、清洗模拟保留 2 个 SVG 与全部文字/动画、固定轮播备选仍可循环。
- `validate_svg.py --target-kb 640`：45 个 SVG 文件全部通过。
- `git diff --check`：通过。

## 主要改动文件

- 通用生成与校验：`ai-summary-svg/scripts/render_year_v2.py`、`renderer_core.py`、`build_wechat_growing.py`、`build_wechat_slideshow.py`、`vectorize_wechat_assets.py`、`build_vector_assets.py`、`sanitize_wechat_svg.py`、`validate_svg.py`、`snapshot.py`、`aggregate_records.py`。
- 测试：`ai-summary-svg/tests/test_snapshot_and_outputs.py`。
- 文档：`README.md`、`ai-summary-svg/SKILL.md`、`ai-summary-svg/references/style-library.md`、`image-assets.md`、`project-visibility.md`、本报告、`docs/wechat-svg-compatibility.md`、`examples/demo-agent-2026/README.md`、`docs/previews/*`。
- 素材：21 个本轮新增透明贴纸、6 个保留的 parasol 新素材、5 个重新压缩的高频旧素材、`assets/wechat-vectors.json`。

## 未解决项与边界

1. 未在真实微信公众号草稿中保存并回读，也未在手机微信中实机播放；本地清洗模拟只能证明当前输出满足既定白名单，不能替代平台最终验收。协调方同步后应重点核对两层 `<section>`、两个 inline SVG 与 66s 宽度 SMIL 是否完整保留。
2. 若微信编辑器改写 `<section>` 的零高结构或限制同一片段内多个 inline SVG，自动增长会退化；此时应切到始终可读的 `long.svg` / 手动滚动版。
3. 自动增长版的所有位图均已路径化，因此视觉效果是扁平化矢量近似，不等同于位图原图的连续色阶；若主题素材更新，必须重建 `wechat-vectors.json`，否则生成器会报错以防静默丢图。
4. 粗略自动叠字检测的少量展示字/套印提示属于预期设计，仍建议在真实草稿同步后做一次 390px 目检。
