# 2026 Demo Agent 年度项目总结

这是完全虚构的 Demo Agent 示例，用于展示 8 套公众号 SVG 长图、自动增长默认版、手动滚动备份、定时叙事版、静态终态和隐私边界。项目名称、会话数、时长与摘要均由 [generate_demo.py](generate_demo.py) 确定性生成，不对应任何真实用户或项目。

## 生成后的成品

仓库只保留生成脚本、示例数据和 `docs/previews/` 预览图；下面的目录在本地运行后生成，已加入 `.gitignore`，不会再次提交进仓库。

- `style-library/final/wechat-growing-preview.html`：推荐 XDR 风格的公众号自动增长默认预览（首屏一屏，每 6 秒长高一屏）。
- `style-library/final/wechat-growing-article.html`：可复制到公众号编辑器的自动增长正文。
- `style-library/final/wechat-growing.svg` + `wechat-grow-canvas.svg`：纯矢量长图与透明撑高画布。
- `style-library/final/preview.html`：手动滚动备份预览。
- `style-library/final/article.html`：可复制到公众号编辑器的手动滚动正文。
- `style-library/final/long.svg`：完整 11 屏（含个人介绍）始终可手动滚动的主版。
- `style-library/final/timeline-preview.html`：可选定时叙事版。
- `style-library/gallery.html`：8 套风格入口，每套都带自动增长版、手动滚动版与定时叙事版。
- `privacy-demo/gallery.html`：隐藏、别名和区间展示示例（可选运行下方第二条渲染命令）。
- `data/demo_records.json`：通用会话记录输入。
- `data/year_snapshot.json`：聚合后的规范快照。

## 重新生成

```bash
python3 generate_demo.py

python3 ../../ai-summary-svg/scripts/render_year.py \
  --data data/year_snapshot.json \
  --out style-library \
  --gallery

python3 ../../ai-summary-svg/scripts/render_year.py \
  --data data/year_snapshot.json \
  --out privacy-demo \
  --visibility ../../ai-summary-svg/references/project-visibility.example.json \
  --gallery
```

更多数据边界与复用方式见 [示例数据说明.md](示例数据说明.md)。
