# 2026 Demo Agent 年度项目总结

这是完全虚构的 Demo Agent 示例，用于展示 8 套公众号 SVG 长图、手动滚动主版、定时叙事版、静态终态和隐私边界。项目名称、会话数、时长与摘要均由 [generate_demo.py](generate_demo.py) 确定性生成，不对应任何真实用户或项目。

## 成品

- `style-library/final/preview.html`：推荐 XDR 风格的直出预览。
- `style-library/final/article.html`：可复制到公众号编辑器的正文。
- `style-library/final/long.svg`：完整 11 屏（含个人介绍）始终可手动滚动的主版。
- `style-library/final/timeline-preview.html`：可选定时叙事版。
- `style-library/gallery.html`：8 套风格入口。
- `privacy-demo/gallery.html`：隐藏、别名和区间展示示例。
- `data/demo_records.json`：通用会话记录输入。
- `data/year_snapshot.json`：聚合后的规范快照。

## 重新生成

```bash
python3 generate_demo.py

python3 ../../ai-year-review-svg/scripts/render_year.py \
  --data data/year_snapshot.json \
  --out style-library \
  --gallery

python3 ../../ai-year-review-svg/scripts/render_year.py \
  --data data/year_snapshot.json \
  --out privacy-demo \
  --visibility ../../ai-year-review-svg/references/project-visibility.example.json \
  --gallery
```

更多数据边界与复用方式见 [示例数据说明.md](示例数据说明.md)。
