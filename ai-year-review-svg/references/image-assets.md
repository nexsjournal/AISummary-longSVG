# 位图资产策略

## 核心原则

每套风格不是「一张封面大图」，而是一组可拆开摆放的视觉素材：

- **整屏背景**：一张压缩后的 JPEG，用于封面或收尾的大面积场景。
- **透明抠图**：一组透明 PNG（物件、纸片、贴纸、表盘零件），可以放在背景边缘、卡片内部、标题旁或页脚。
- **分散落位**：同一套素材至少在 5 屏出现（当前实现为 5–9 屏，每套 8–22 处），不能把全部图片堆在封面。
- **图片让位于信息**：正文、数字、图表、标签永远由 SVG 原生绘制且保持可读；图片只做场景、材质、强调与节奏，不压住正文。

提示词禁止文字、字母、Logo、水印和现成品牌产品；不把项目名、客户名或敏感数据写进提示词。生成后用 `pngquant` / JPEG 压缩，放入 `assets/`，运行时以 Base64 内嵌。

## 8 套素材与落位

| theme | 整图 / 透明抠图 | 多屏落位 |
|---|---|---|
| `xdr-noir` | `xdr-lightfield.jpg`；`cutouts/xdr-lens.png`、`cutouts/xdr-ribbon.png` | 封面显示屏内嵌光场图；光带落在封面下方；圆形镜片与光带进入尺度卡、月度图背景、去向页边缘、项目卡、产品卡、收尾小屏 |
| `orvane-swiss` | `cutouts/orvane-fold.png`、`cutouts/orvane-ink-strip.png`、`cutouts/orvane-sage-disc.png` | 红色折纸作为图版分布在封面、尺度、去向、项目、方法、收尾；墨痕条与灰绿圆章穿插在封面、月度、索引与项目页 |
| `quad-montage` | `cutouts/quad-browser.png`、`cutouts/quad-terminal.png`、`cutouts/quad-check.png` | 浏览器窗落在封面、尺度、去向；终端卡落在封面、产品索引、收尾；审批贴纸落在封面、月度与项目标题 |
| `parasol-passing` | `parasol-cover.jpg`；`cutouts/parasol-umbrella.png`、`cutouts/parasol-branch.png`、`cutouts/parasol-boat.png` | 封面整幅街景；雨伞在封面与收尾；枝叶在尺度与月度页；纸船在尺度、月度、项目收束条 |
| `kern-type` | `cutouts/kern-ribbon.png`、`cutouts/kern-shard.png`、`cutouts/kern-strip.png` | 缎带落在封面、月度、去向、项目、收尾；碎片落在封面、项目、工具页；荧光纸条落在尺度、去向、产品索引、收尾 |
| `shutter-spread` | `cutouts/shutter-curl.png`、`cutouts/shutter-strip.png` | 卷角落在封面红页、尺度、月度、项目、工具、收尾；撕纸带落在封面、月度、产品索引、工具与收尾 |
| `riso-print` | `cutouts/riso-sun.png`、`cutouts/riso-checker.png`、`cutouts/riso-arrow.png` | 太阳贴纸落在封面、月度、去向、收尾；棋盘格纸带落在封面、尺度、产品索引；箭头落在封面、去向、收尾 |
| `dial-index` | `cutouts/dial-face-clean.png`、`cutouts/dial-face.png`、`cutouts/dial-hand.png`、`cutouts/dial-index.png` | 无指针的干净表盘用于封面与尺度页（数字落入表盘但不与红针、轴心打架）；带红针表盘用于月度、项目、产品索引与方法分区；独立红针用于去向页仪表与收尾；刻度小条落在封面、尺度、月度、项目、索引与收尾 |

## 风格语法

- `xdr-noir`：显示屏外框由 SVG 绘制，图片只嵌入屏幕内部；收尾的小屏同样复用外框，屏幕内容用抠图合成，不用整张黑底图直接替代设备。
- `orvane-swiss`：保持瑞士网格与字体主体。折纸、墨痕、圆章是「图版标本」，配一行小图注，随时可被正文裁切但不抢字。
- `quad-montage`：参考的是四格蒙太奇的错拍剪辑语法，不做字面上的 2×2 四宫格背景。使用错位卡片、旋转贴纸、整幅色带与跨屏顿挫。
- `parasol-passing`：整幅街景只在封面出现一次；其余页面用雨伞、纸船、枝叶作为「穿行道具」，配合街道底纹与纸卡。
- `kern-type`：不做固定左右分栏。底色按页变化为局部钴蓝块、荧光色块、整幅底栏与几何块；缎带/碎片/纸条成为海报雕塑。
- `shutter-spread`：不做持续左右跨页分栏。页面在整幅暖白与整幅朱红之间交替，卷角与撕纸带承担「翻页」动作。
- `riso-print`：平面粉色与蓝色改为剪纸、棋盘格、撕纸贴纸 + 套印错位并置；错位用于标题和贴纸，不牺牲正文。
- `dial-index`：表盘不是封面一次性的图案。真实表盘图、独立红针、刻度小条在多个页面反复「出现—退场」，数字落在表盘上，收尾用 SVG 刻度环 + 独立红针。

## 透明图与整图的内嵌方式

```html
<!-- 透明抠图：完整显示，不裁切 -->
<image x="64" y="400" width="320" height="280"
       xlink:href="data:image/png;base64,..."
       preserveAspectRatio="xMidYMid meet"/>

<!-- 整屏照片 / 背景：允许裁切铺满 -->
<image x="0" y="0" width="1080" height="1350"
       xlink:href="data:image/jpeg;base64,..."
       preserveAspectRatio="xMidYMid slice"/>
```

- 透明 PNG 一律走 `cutout_image()`，使用 `xMidYMid meet`，不加边框，避免裁掉主角或露出边缘。
- 整幅照片走 `raster_image()`，使用 `xMidYMid slice`；只有背景、图版或封面大图可以使用 `slice`。
- 根 `<svg>` 声明 `xmlns:xlink`；同一个 `<image>` 不要同时写 `href` 与 `xlink:href`。
- 动效只通过 `opacity` 与 `transform` 包装：
  - `rise`：淡入并上移；
  - `zoom`：从 0.9 轻微放大；
  - `pop`：从 0.8 弹入；
  - `settle`：从 `rotate-9°` 旋转落位；
  - `dial_hand_image()`：红针绕轴心从 `target-sweep` 扫入。
- 不给图片加 `filter`、`mask`、`clipPath`、渐变、`pattern` 或脚本。

## 生成与压缩

1. 内置 `image_gen` 生成透明背景 PNG（`transparent_background=true`），一次只生成一个主题元素；按「主体 / 轮廓 / 材质 / 光线 / 色板 / 透明背景 / 禁止项」写完整提示词。
2. 透明素材先裁掉多余透明边，再用 `pngquant` 压缩；单张尽量控制在 50 KB 内。整幅背景 JPEG 控制在 150 KB 内（`parasol-cover.jpg` 为 810×1013、约 150 KB）。
3. 每次内嵌都会重复一份 Base64：同一素材在一套内使用 3–9 次时要核算总量；`long.svg` 必须 `<640 KB`。
4. 文件名和清单放在 `assets/cutouts/`；旧版完整大图（`assets/*.jpg`）保留但不再作为唯一主视觉。

当前匿名 Demo Agent 示例（含个人介绍，共 11 屏）的 8 套主交付手动滚动版为 396–583 KB，定时叙事版为 449–626 KB，静态版为 389–577 KB，全部低于 640 KB 上限。个人介绍页、AI 展望页与逐日热力页以字体、图形和数据密度为主，部分主题复用整屏场景而不额外叠加抠图，避免重复 Base64 挤压体积余量。

## 校验

- `validate_svg.py` 统计 `<image>` 数量，并拒绝非 `data:image/` 的内嵌地址；主版、定时版与静态版 SVG 全部通过。
- 结构性检查：按 10–11 个屏幕分组，每套包含 8–22 处图片，覆盖 5–9 屏；个人介绍页与 AI 展望页以字体和图形为主，不强制放图；不允许「只有封面有图」。
- 390px 宽逐套检查：`document.scrollWidth == innerWidth`，文字无越界，文字不超出其所在卡片/面板；除 Kern 海报紧排与 Riso 套印层的预期字框重叠外，无正文碰撞。
- 摘要换行走 `wrap_text_smart()`：中文按字、英文按词换行，避免 `Passport` 一类单词被拆成两行；数字、单位、标签分列对齐，单位不脱离数值。
- 图片与文字：正文不得压在图片主体上（Dial「数字落在表盘上」、XDR「文字位于设备之外」、Parasol「文字在纸卡上」等设计性叠放除外）。
