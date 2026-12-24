# 位图资产策略

## 核心原则

每套风格不是「一张封面大图」，而是一组可拆开摆放的视觉素材：

- **整屏背景**：一张压缩后的 JPEG，用于封面或收尾的大面积场景。
- **透明抠图**：一组透明 PNG（物件、纸片、贴纸、表盘零件），可以放在背景边缘、卡片内部、标题旁或页脚。
- **分散落位**：同一套素材至少在 6 屏出现（当前实现为 6–11 屏，每套 14–27 处），不能把全部图片堆在封面。
- **图片让位于信息**：正文、数字、图表、标签永远由 SVG 原生绘制且保持可读；图片只做场景、材质、强调与节奏，不压住正文。

提示词禁止文字、字母、Logo、水印和现成品牌产品；不把项目名、客户名或敏感数据写进提示词。生成后用 `pngquant` / JPEG 压缩，放入 `assets/`，运行时以 Base64 内嵌。

## 8 套素材与落位

| theme | 整图 / 透明抠图 | 多屏落位 |
|---|---|---|
| `xdr-noir` | `xdr-lightfield.jpg`；`xdr-lens.png`、`xdr-ribbon.png`、`xdr-prism.png`、`xdr-ring.png`、`xdr-orb.png`、`xdr-gleam.png` | 封面显示屏内嵌光场图与右下棱镜；光带落在封面下方；圆形镜片与光带进入尺度卡、月度背景、去向边缘、项目卡、产品卡与收尾小屏；光球进入尺度卡，光环落在去向页，尾光片落在月度页 |
| `orvane-swiss` | `orvane-fold.png`、`orvane-ink-strip.png`、`orvane-sage-disc.png`、`orvane-bookmark.png`、`orvane-ring.png`、`orvane-scrap.png`、`orvane-arrow.png` | 红色折纸作为图版分布在封面、尺度、去向、项目、方法、收尾；墨痕条与灰绿圆章穿插在封面、月度、索引与项目页；书签落在封面与方法页，撕纸片进入尺度页，红色箭头落在月度页，压纹圆章落在去向页 |
| `quad-montage` | `quad-browser.png`、`quad-terminal.png`、`quad-check.png`、`quad-arrow.png`、`quad-tape.png`、`quad-scissors.png`、`quad-burst.png` | 浏览器窗落在封面、尺度、去向；终端卡落在封面、产品索引、收尾；审批贴纸落在月度等页面；爆裂贴纸落在封面，胶带落在尺度页，橙色箭头落在月度页，剪刀落在去向页 |
| `parasol-passing` | `parasol-cover.jpg`；`parasol-umbrella.png`、`parasol-branch.png`、`parasol-boat.png`、`parasol-cat.png`、`parasol-stamp.png`、`parasol-cup.png`、`parasol-letter.png` | 封面整幅街景；雨伞在封面与收尾；枝叶落在月度页；纸船落在尺度与项目页；手绘小猫落在月度与收尾页，咖啡杯落在尺度与产品索引，邮票落在去向/街角/逐日页，信封落在个人页 |
| `kern-type` | `kern-ribbon.png`、`kern-shard.png`、`kern-strip.png`、`kern-clip.png`、`kern-block.png`、`kern-coil.png`、`kern-burst.png` | 缎带落在封面、月度、去向、项目、收尾；碎片落在封面、项目、工具页；荧光纸条落在尺度、去向、产品索引、收尾；回形针落在封面，弹簧卷落在尺度页，蓝纸块落在月度与项目页，荧光爆裂落在去向页 |
| `shutter-spread` | `shutter-curl.png`、`shutter-strip.png`、`shutter-tab.png`、`shutter-paper.png`、`shutter-wax.png`、`shutter-clip.png` | 卷角落在封面红页、尺度、月度、项目、工具、收尾；撕纸带落在封面、月度、产品索引、工具与收尾；书签落在封面，撕纸条落在尺度页，火漆印落在去向页，黄铜回形针落在产品索引 |
| `riso-print` | `riso-sun.png`、`riso-checker.png`、`riso-arrow.png`、`riso-flower.png`、`riso-moon.png`、`riso-strip.png`、`riso-rings.png` | 太阳贴纸落在封面、月度、去向、收尾；棋盘格纸带落在封面、尺度、产品索引；箭头落在封面、去向、收尾；网点花朵落在封面，月牙落在尺度页，撕纸胶带落在月度页，套印圆章落在去向页 |
| `dial-index` | `dial-face-clean.png`、`dial-face.png`、`dial-hand.png`、`dial-index.png`、`dial-crown.png`、`dial-gear.png`、`dial-glass.png`、`dial-pin.png` | 无指针的干净表盘用于封面与尺度页；带红针表盘用于月度、项目、产品索引与方法分区；独立红针与刻度小条贯穿多页；齿轮落在封面，表冠落在尺度页，玻璃表镜落在月度页，红色指针落在去向页 |

## 风格语法

- `xdr-noir`：显示屏外框由 SVG 绘制，图片只嵌入屏幕内部；收尾的小屏同样复用外框，屏幕内容用抠图合成，不用整张黑底图直接替代设备。页面入场由冷色光带扫过与光环扩散引导。
- `orvane-swiss`：保持瑞士网格与字体主体。折纸、墨痕、圆章是「图版标本」，配一行小图注，随时可被正文裁切但不抢字。页面入场由左侧红色书签页签垂落引导。
- `quad-montage`：采用错拍剪辑语法，不做字面上的 2×2 四宫格背景。使用错位卡片、旋转贴纸、整幅色带与跨屏顿挫。页面入场由橙色剪纸箭头横向切过。
- `parasol-passing`：整幅街景只在封面出现一次；其余页面用雨伞、纸船、枝叶、手绘小猫、秋叶邮票、咖啡杯与信封作为「穿行道具」，配合纸卡、分屏变化的街道底纹（远山/屋顶/斑马线/水洼/落叶枝）与纸卡；动态版每页由一片从顶部飘落的树叶沿虚线弧线引导入场，主版两侧边距有循环落下的树叶。
- `kern-type`：不做固定左右分栏。底色按页变化为局部钴蓝块、荧光色块、整幅底栏与几何块；缎带/碎片/纸条成为海报雕塑。页面入场由钴蓝纸块与荧光斜线切入。
- `shutter-spread`：不做持续左右跨页分栏。页面在整幅暖白与整幅朱红之间交替，卷角与撕纸带承担「翻页」动作。页面入场由顶部百叶逐片上掀。
- `riso-print`：平面粉色与蓝色改为剪纸、棋盘格、撕纸贴纸 + 套印错位并置；错位用于标题和贴纸，不牺牲正文。页面入场由粉蓝双版错位横移与套印网点旋转引导。
- `dial-index`：表盘不是封面一次性的图案。真实表盘图、独立红针、刻度小条在多个页面反复「出现—退场」，数字落在表盘上，收尾用 SVG 刻度环 + 独立红针。页面入场由红针扫过刻度弧线引导。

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

1. 内置 `image_gen` 生成透明背景 PNG（`transparent_background=true`）：一次生成一个主题的 2×2 独立贴纸表再按象限裁切，或生成单个元素；按「主体 / 轮廓 / 材质 / 光线 / 色板 / 透明背景 / 禁止项」写完整提示词，裁切后用最大连通区域去掉相邻象限的碎片。
2. 透明素材先裁掉多余透明边，再用 `pngquant` 压缩；单张贴纸尽量控制在 30 KB 内。整幅背景 JPEG 控制在 120 KB 内（`parasol-cover.jpg` 为 720×900、约 93 KB）。
3. 每次内嵌都会重复一份 Base64：同一素材在一套内使用 2–9 次时要核算总量；`long.svg` 必须 `<640 KB`。
4. 文件名和清单平铺在 `assets/` 下（不再放 `cutouts/` 子目录，以满足 WorkBuddy 等平台“根目录/二级目录/文件”的层级限制）；只保留实际内嵌的 `xdr-lightfield.jpg` 与 `parasol-cover.jpg`，不再保留未使用的旧版大图。

当前匿名 Demo Agent 示例（含个人介绍，共 11 屏）的 8 套主交付手动滚动版为 330–504 KB，定时叙事版为 387–563 KB，静态版为 325–498 KB，全部低于 640 KB 上限。个人介绍页、AI 展望页与逐日热力页以字体、图形和数据密度为主，部分主题复用整屏场景而不额外叠加抠图，避免重复 Base64 挤压体积余量。

## 校验

- `validate_svg.py` 统计 `<image>` 数量，并拒绝非 `data:image/` 的内嵌地址；主版、定时版与静态版 SVG 全部通过。
- 结构性检查：按 10–11 个屏幕分组，每套包含 14–27 处图片，覆盖 6–11 屏；不允许「只有封面有图」。
- 390px 宽逐套检查：`document.scrollWidth == innerWidth`，文字无越界，文字不超出其所在卡片/面板；除 Kern 海报紧排与 Riso 套印层的预期字框重叠外，无正文碰撞。
- 摘要换行走 `wrap_text_smart()`：中文按字、英文按词换行，避免 `Passport` 一类单词被拆成两行；数字、单位、标签分列对齐，单位不脱离数值。
- 图片与文字：正文不得压在图片主体上（Dial「数字落在表盘上」、XDR「文字位于设备之外」、Parasol「文字在纸卡上」等设计性叠放除外）。
