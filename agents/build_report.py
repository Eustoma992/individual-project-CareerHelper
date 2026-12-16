#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""确定性拼装脚本：把 sections/ 片段拼成单文件 HTML 报告。

职责边界（刻意设计成无第三方依赖、无网络、无 AI）：
  1. 按固定顺序拼接 sections/*.html 与 card.html；
  2. 把片段里 <img src="figs/xxx.png"> 内联为 base64 data URI（片段保持相对路径、小巧）；
  3. 注入统一样式与固定风险提示/免责声明；
  4. 写出 reports/<岗位>/report.html 并打印拼装清单与失效引用。

用法：python .opencode/agents/career-prep/build_report.py reports/<岗位>
"""
import base64
import mimetypes
import os
import re
import sys
from pathlib import Path

# 固定顺序：片段按此排列，未列出的追加在后
ORDER = ["data", "profile", "questions", "diagnosis", "review"]

STYLE = """
:root{--primary:#1F4E79;--accent:#2E75B6;--ink:#1a2b3c;--muted:#5b6b7b;--line:#d8e2ec;--bg:#f5f8fb}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);
 font-family:"Microsoft YaHei","PingFang SC",system-ui,sans-serif;line-height:1.7}
.wrap{max-width:860px;margin:0 auto;padding:32px 24px 64px}
header{background:linear-gradient(135deg,#0B2038,#123A5E,#1F4E79);color:#fff;border-radius:14px;padding:28px 30px;margin-bottom:24px}
header h1{margin:0 0 8px;font-size:26px}header .meta{opacity:.82;font-size:13px}
.badge{display:inline-block;padding:3px 12px;border-radius:999px;font-size:13px;font-weight:600;margin-right:8px}
.badge-bull{background:#c0392b;color:#fff}.badge-neutral{background:#7f8c8d;color:#fff}.badge-bear{background:#27865a;color:#fff}
.card,.section{background:#fff;border:1px solid var(--line);border-radius:12px;padding:22px 26px;margin-bottom:18px}
.section h2{margin-top:0;color:var(--primary);font-size:20px;border-bottom:2px solid var(--accent);padding-bottom:8px}
table{border-collapse:collapse;width:100%;margin:12px 0;font-size:14px}
th,td{border:1px solid var(--line);padding:7px 10px;text-align:left}th{background:#eef4fa;color:var(--primary)}
img{max-width:100%;height:auto;border-radius:8px;display:block;margin:12px auto}
code{background:#eef2f6;padding:1px 5px;border-radius:4px;font-size:13px}
.footer{color:var(--muted);font-size:12px;text-align:center;margin-top:30px;border-top:1px solid var(--line);padding-top:16px}
.risk{background:#fff8e6;border-left:4px solid #e0a800;padding:12px 16px;border-radius:6px;font-size:13px;color:#6b5310}
"""

DISCLAIMER = (
    "<div class='risk'>风险提示：本报告由 AI 多智能体辅助生成，题目为示例题而非真题，"
    "考情结论为公开面经统计推断，不等于个人掌握度评估。仅供学习备考参考，"
    "不构成任何考试结果承诺或求职建议。</div>"
)


def inline_images(html: str, report_dir: Path, missing: list) -> str:
    """把 <img src="figs/..."> 内联为 base64；缺失的记入 missing 并原样保留。"""
    pat = re.compile(r'<img\s+src="(figs/[^"]+)"', re.I)

    def repl(m):
        rel = m.group(1)
        img = report_dir / rel
        if not img.exists():
            missing.append(rel)
            return m.group(0)
        mime = mimetypes.guess_type(img.name)[0] or "image/png"
        data = base64.b64encode(img.read_bytes()).decode("ascii")
        return 'src="data:%s;base64,%s"' % (mime, data)

    return pat.sub(repl, html)


def main():
    if len(sys.argv) != 2:
        print("用法: python build_report.py reports/<岗位>")
        sys.exit(2)
    report_dir = Path(sys.argv[1])
    if not report_dir.is_dir():
        print("错误: 输出目录不存在:", report_dir)
        sys.exit(2)

    sections_dir = report_dir / "sections"
    files = sorted(sections_dir.glob("*.html")) if sections_dir.exists() else []
    if not files:
        print("错误: 未找到 sections/*.html，无可拼装内容")
        sys.exit(2)

    def key(p):
        stem = p.stem
        return ORDER.index(stem) if stem in ORDER else len(ORDER)

    files.sort(key=key)

    missing = []
    parts = []
    for f in files:
        html = f.read_text(encoding="utf-8")
        html = inline_images(html, report_dir, missing)
        cls = "card" if f.stem == "card" else "section"
        parts.append('<div class="%s">%s</div>' % (cls, html))

    card_path = report_dir / "card.html"
    title = report_dir.name
    if card_path.exists():
        m = re.search(r"<h1[^>]*>(.*?)</h1>", card_path.read_text(encoding="utf-8"), re.S)
        if m:
            title = re.sub(r"<[^>]+>", "", m.group(1)).strip() or title

    out = (
        "<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<title>%s · 备考报告</title><style>%s</style></head><body><div class='wrap'>"
        "<header><h1>%s</h1><div class='meta'>CareerHelper 多智能体备考报告 · 生成日期见摘要卡片</div></header>"
        "%s%s<div class='footer'>CareerHelper · AI 辅助生成 · 数据来自公开面经与本地练习记录</div>"
        "</div></body></html>"
    ) % (title, STYLE, title, "\n".join(parts), DISCLAIMER)

    dest = report_dir / "report.html"
    dest.write_text(out, encoding="utf-8")

    print("=== 拼装清单 ===")
    for f in files:
        print("  -", f.relative_to(report_dir))
    print("=== 失效图片引用 ===")
    print("  ", missing if missing else "无")
    print("=== 输出 ===")
    print("  ", dest, "(%d KB)" % (dest.stat().st_size // 1024))


if __name__ == "__main__":
    main()
