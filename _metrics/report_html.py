#!/usr/bin/env python3
"""Build a self-contained, script-free report from channel aggregates."""
from __future__ import annotations

import argparse
import json
import sys
from html import escape
from pathlib import Path

FIELDS = (("visitors", "访客"), ("demo", "体验样例"), ("opened", "展开整表"),
          ("used", "成功试算"), ("cta", "点击留言入口"))
STYLE = """
:root{color-scheme:light;--ink:#153f39;--muted:#4c6661;--paper:#f8f6ee;--copper:#98481f;--line:#d6dfd8}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:15px/1.6 -apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
main{width:min(1100px,92%);margin:auto;padding:36px 0}
header,.line,.headline,.byline{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px 22px}
header{padding-bottom:20px;border-bottom:1px solid #bdcac1}
.tag{display:flex;align-items:center;gap:10px;font-weight:650;letter-spacing:.08em;color:var(--copper);font-size:13px}
.tag:before{content:"";width:22px;height:10px;border-top:3px solid currentColor;border-bottom:3px solid currentColor}
h1,h2,p{margin:0}h1{font-size:clamp(25px,3vw,34px);letter-spacing:-.03em;font-weight:700}h2{font-size:20px}
small,.note,time{font-size:13px;color:var(--muted)}
.periods{display:flex;flex-wrap:wrap;gap:8px;margin:22px 0}
input{position:absolute;opacity:0;width:1px;height:1px}
label{cursor:pointer;border:1px solid #acbdb5;border-radius:28px;padding:8px 18px;line-height:1.5;max-width:100%;font-weight:600}
label:hover{background:#e7eee7}
section{display:none;width:100%;min-width:0;order:2;padding-top:12px}
.line{margin:0 0 12px}
.headline{background:#163f39;color:#fffdf5;border-radius:16px;padding:25px 30px;justify-content:flex-start;gap:24px 56px}
.headline strong{display:block;font-size:clamp(35px,5vw,52px);line-height:1.25;font-weight:600;letter-spacing:-.035em}
.headline small{color:#d5e5e0}
.headline .rate strong{color:#f1c494}
.group{min-width:0}
.activity{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));margin:12px 0;gap:12px}
.metric{background:#fffef9;border:1px solid var(--line);border-radius:12px;padding:18px}
.metric b{font-weight:600;font-size:14px}.metric strong{display:block;font-size:30px;line-height:1.3;margin:3px 0}
.metric.used{border-color:#b5744d;color:#87411f;background:#fdf2e4}
.byline{margin:28px 0 12px}
table{width:100%;border-collapse:collapse;table-layout:fixed;background:#fffef9}
th,td{text-align:right;padding:13px 11px;border-bottom:1px solid var(--line);vertical-align:middle}
thead th{background:#e6ede6;font-size:13px;color:#37534e}
th:first-child{text-align:left;width:23%}
tbody th small{display:block;font-weight:400}
td:last-child{color:var(--copper);font-weight:650}
.empty{padding:25px;background:#fffef9;border:1px dashed #b1c3b8;border-radius:12px;text-align:center;color:var(--muted)}
.warning{color:#854418;background:#fbe9d8;padding:9px 14px;margin:10px 0;border-radius:6px}
footer{border-top:1px solid #bdcac1;padding-top:15px;color:var(--muted);font-size:13px}
footer p+p{margin-top:4px}
@media(max-width:760px){
main{padding:18px 0;width:92%}.headline{padding:18px;gap:14px 30px}.headline .group{flex:1 1 110px}.headline .explain{width:100%}
.activity{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}.metric{padding:13px}
table,tbody{display:block;background:none}thead{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
tr{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));border:1px solid var(--line);border-radius:12px;margin:10px 0;background:#fffef9;padding:10px 15px;gap:0 18px}
th:first-child{width:auto;grid-column:1/-1;padding:3px 0 8px}tbody th small{display:inline;margin-left:8px}
td{display:flex;align-items:baseline;justify-content:space-between;gap:4px;flex-wrap:wrap;padding:8px 0;border:0;font-weight:600}
td:before{content:attr(data-label);font-size:12px;font-weight:400;color:var(--muted)}
label{padding:8px 14px}.byline{margin-top:21px}
}
@media print{body{background:#fff}main{width:100%;padding:0}label,input{display:none}.headline{background:#fff;border:1px solid var(--line)}.headline,.headline .rate strong,.headline small{color:var(--ink)}tr,.activity,.headline{break-inside:avoid}}
"""


def clean(value: object, default: str = "—") -> str:
    return escape(value.strip()) if isinstance(value, str) and value.strip() else default


def number(row: dict, field: str) -> int | None:
    value = row.get(field)
    return value if type(value) is int and 0 <= value <= 2**63 - 1 else None


def display(n: int | None) -> str:
    return "—" if n is None else f"{n:,}"


def rate(row: dict) -> str:
    used, visits = number(row, "used"), number(row, "visitors")
    return f"{used / visits:.1%}" if visits and used is not None and used <= visits else "—"


def abnormal(row: dict) -> bool:
    counts = [number(row, key) for key, _ in FIELDS]
    return None in counts or counts[3] > counts[0]


def table(rows: list[dict]) -> str:
    labels = [label for _, label in FIELDS] + ["有效试算率"]
    headers = "".join(f'<th scope="col">{label}</th>' for label in ["渠道", *labels])
    output = [f'<table aria-label="各渠道浏览器数与使用率"><thead><tr>{headers}</tr></thead><tbody>']
    for row in rows:
        code = clean(row.get("channel"), "")
        name = clean(row.get("name"), code or "未标记渠道")
        extra = f"<small>{code}</small>" if code and code != name else ""
        values = [display(number(row, key)) for key, _ in FIELDS] + [rate(row)]
        output.append(f'<tr><th scope="row">{name}{extra}</th>')
        output.extend(f'<td data-label="{k}">{v}</td>' for k, v in zip(labels, values))
        output.append("</tr>")
    return "".join(output) + "</tbody></table>"


def period(data: dict, label: str, index: int) -> str:
    start, end = clean(data.get("start")), clean(data.get("end"))
    dates = start if start == end else f"{start} 至 {end}"
    total = data.get("total")
    total = total if isinstance(total, dict) else {}
    source = data.get("channels")
    rows = [row for row in source if isinstance(row, dict)] if isinstance(source, list) else []
    visits = number(total, "visitors")
    details = ["切换第二周或提交原样例", "打开 Excel 粘贴区", "自填数值并成功更新两图", "不代表已留言或预约"]
    blocks = [f'<section id="p{index}" aria-labelledby="l{index}"><div class="line"><h2>{label}</h2><time>{dates}</time></div>']
    if data.get("coverage") == "untracked":
        return "".join(blocks) + '<p class="empty">该时段尚未启用统计，无法回溯访客数。</p></section>'
    if data.get("coverage") == "partial":
        blocks.append('<p class="warning">本时段仅覆盖启用统计后的时间。</p>')
    if (not isinstance(source, list) or len(source) != len(rows)
            or any(abnormal(row) for row in [total, *rows])):
        blocks.append('<p class="warning">部分数据缺失或异常，请核对原始记录。无法计算的数值以“—”显示。</p>')
    if visits == 0:
        blocks.append('<p class="empty">本时段未记录到访客，无法计算有效试算率。</p>')
    blocks.append(f"""<div class="headline">
        <div class="group">访客数<strong>{display(visits)}</strong></div>
        <div class="group rate">有效试算率<strong>{rate(total)}</strong></div>
        <div class="explain"><b>成功试算的浏览器数 ÷ 访客数</b><br><small>同一浏览器在这个时段内只计一次。</small></div></div><div class="activity">""")
    for (key, title), note in zip(FIELDS[1:], details):
        blocks.append(f'<div class="metric {key}"><b>{title}</b><strong>{display(number(total, key))}</strong><small>{note}</small></div>')
    blocks.append('</div><p class="note">各项操作可独立发生，同一浏览器可以计入多项。</p>')
    blocks.append('<div class="byline"><h2>渠道明细</h2><small>跨渠道访客已在总数中去重，请勿直接相加。</small></div>')
    blocks.append(table(rows) if rows else '<p class="empty">本时段暂无渠道明细。</p>')
    return "".join(blocks) + "</section>"


def render(report: dict) -> str:
    items = report.get("periods")
    if not isinstance(items, list) or any(not isinstance(p, dict) for p in items):
        raise ValueError("periods 必须是由时段对象组成的列表")
    rules, buttons, panels = [], [], []
    banner = '<p class="warning"><b>模拟数据 · 仅供预览，未接入实际流量</b></p>' if report.get("example") else ""
    preferred = 1 if len(items) > 1 and items[1].get("label") == "昨天" and items[1].get("coverage") != "untracked" else 0
    for index, data in enumerate(items):
        label = clean(data.get("label"), f"时段 {index + 1}")
        checked = " checked" if index == preferred else ""
        buttons.append(f'<input type="radio" name="period" id="t{index}" aria-controls="p{index}"{checked}><label id="l{index}" for="t{index}">{label}</label>')
        rules.append(f"#t{index}:checked~#p{index}{{display:block}}")
        panels.append(period(data, label, index))
    if not panels:
        panels.append('<p class="empty">当前没有可展示的时段。</p>')
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline';base-uri 'none';form-action 'none'">
<title>本地投研工具 | 渠道效果</title><style>{STYLE}
input:checked+label{{background:var(--ink);border-color:var(--ink);color:white}}
input:focus-visible+label{{outline:3px solid #b46433;outline-offset:3px}}
{''.join(rules)}</style></head><body><main>
<header><div><div class="tag">本地投研工具</div><h1>渠道效果</h1></div>
<time>北京时间　{clean(report.get('generated_at'))}<br>统计起点　{clean(report.get('started_at'))}</time></header>
{banner}
<div class="periods" role="group" aria-label="统计时段">{''.join(buttons)}{''.join(panels)}</div>
<footer><p>统计单位为去重浏览器。跨设备、清除存储或更换浏览器可能重复计数。关闭统计、离线或被拦截的使用无法统计。</p>
<p>渠道优先按推广链接标记，其次按可识别的来路归类。未提供来源的访问归入“直接或未知”。</p>
<p>访客包含周表和 AI 月报。快捷试算无需展开整表。两种输入方式均须改动样例数值并成功更新两图才计入有效试算。留言点击无法确认预约或成交。</p></footer>
</main></body></html>"""


def main() -> int:
    parser = argparse.ArgumentParser(description="将渠道统计 JSON 转成离线 HTML")
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        if args.source.resolve() == args.output.resolve() or (args.output.exists() and args.source.samefile(args.output)):
            raise ValueError("输入与输出文件不能相同")
        report = json.loads(args.source.read_text(encoding="utf-8-sig"))
        if not isinstance(report, dict):
            raise ValueError("根节点必须是 JSON 对象")
        args.output.write_text(render(report), encoding="utf-8")
    except (OSError, ValueError, RecursionError) as exc:
        parser.exit(1, f"无法生成报表：{exc}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
