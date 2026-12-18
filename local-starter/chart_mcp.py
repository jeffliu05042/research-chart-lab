"""Dashboard Graph • Local Starter. One stdio MCP tool, Python standard library only."""
import json
import re
import sys
from decimal import Decimal, ROUND_FLOOR, ROUND_HALF_UP
from html import escape

VERSIONS = ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25")
TOOL = {
    "name": "chart_monthly_yoy",
    "description": (
        "用用户粘贴的月度数据计算上年同月同比，返回数值摘要和可单独保存的完整 SVG 双轴图。"
        "不接受路径或 URL。仅在用户要求时，由客户端把第二段文本原样保存为 .svg。"
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "rows": {"type": "string", "maxLength": 8192, "description":
                     "每行 YYYY-MM 和一个数值，以逗号、制表符或空格隔开，不含表头和千分位。"
                     "2 至 60 个月，至少跨 13 个月才能算同比。"},
            "title": {"type": "string", "minLength": 1, "maxLength": 24,
                      "description": "指标名，例如月度发运量。"},
            "unit": {"type": "string", "minLength": 1, "maxLength": 8,
                     "description": "原值单位，例如万吨。"},
        },
        "required": ["rows"],
        "additionalProperties": False,
    },
    "annotations": {"readOnlyHint": True, "openWorldHint": False, "idempotentHint": True},
}
ROW = re.compile(r"([1-9][0-9]{3})-(0[1-9]|1[0-2])(?:[ \t]*[,，][ \t]*|[ \t]+)([+-]?[0-9]{1,10}(?:\.[0-9]{1,6})?)")


def month_name(k):
    return f"{k // 12:04d}-{k % 12 + 1:02d}"


def parse(rows):
    if not isinstance(rows, str) or len(rows) > 8192:
        raise ValueError("rows 须为不超过 8192 个字符的文本。")
    values = {}
    for n, line in enumerate(rows.strip().splitlines(), 1):
        match = ROW.fullmatch(line.strip())
        if not match:
            raise ValueError(f"第 {n} 行格式错误。示例 2025-01,123.45，每行一条，最多 10 位整数和 6 位小数。")
        year, month, raw = match.groups()
        key = int(year) * 12 + int(month) - 1
        if key in values:
            raise ValueError(f"第 {n} 行月份重复，请核对。")
        values[key] = Decimal(raw)
    if len(values) < 2 or max(values) - min(values) >= 60:
        raise ValueError("请提供至少两个月的数据，首尾合计最多跨 60 个月。")
    return values


def calculate(values):
    result = []
    for k in range(min(values), max(values) + 1):
        current, previous = values.get(k), values.get(k - 12)
        yoy = None
        if current is not None and previous not in (None, 0):
            yoy = ((current - previous) * 100 / previous).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
        result.append((month_name(k), current, previous, yoy))
    return result


def fmt(v):
    if v is None:
        return "—"
    if not v:
        return "0"
    text = format(v, ",f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def chart(points, title, unit):
    # Both axes are labelled separately. Only the right scale uses the zero baseline.
    navy, green, orange, muted = "#153943", "#087962", "#be572d", "#4f646b"
    n = len(points)
    last, value, _, yoy = points[-1]
    ys = [p[1] for p in points if p[1] is not None]
    rates = [p[3] for p in points if p[3] is not None]
    lo, hi = min(ys), max(ys)
    pad = (hi - lo) / 20 if hi > lo else abs(hi) / 10 or Decimal(1)
    lo, hi = lo - pad, hi + pad

    def steps(wanted):
        scale = Decimal(10) ** wanted.adjusted()
        for factor in (1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10, 15):
            tick = Decimal(factor) * scale
            if tick >= wanted:
                yield tick

    for tick in steps((hi - lo) / 4):
        low = (lo / tick).to_integral_value(rounding=ROUND_FLOOR) * tick
        if low + 4 * tick >= hi:
            break
    peak = max(map(abs, rates), default=Decimal(0)) or Decimal(1)
    maximum = next(steps(max(Decimal(".01"), peak * Decimal(".55")))) * 2
    step = 880 / n
    x = lambda i: 160 + step * (i + .5)
    y = lambda v: 486 - float((v - low) / tick) * 80
    result = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="620" viewBox="0 0 1200 620" role="img" aria-labelledby="title desc">',
        f'<title id="title">{escape(title)} · 月度原值与同比</title>',
        '<desc id="desc">折线使用左轴，柱状使用右轴。缺失月份断线，不补零。</desc>',
        '<rect width="1200" height="620" fill="white"/>',
        '<g font-family="Arial, PingFang SC, Microsoft YaHei, sans-serif">',
    ]
    add = result.append

    def label(x0, y0, content, size=16, color=muted, anchor="start", weight=400):
        add(f'<text x="{x0:.1f}" y="{y0}" fill="{color}" text-anchor="{anchor}" '
            f'font-size="{size}" font-weight="{weight}">{escape(str(content))}</text>')

    def rule(x1, y1, x2, y2, color, width=1):
        add(f'<line x1="{x1:.1f}" y1="{y1}" x2="{x2:.1f}" y2="{y2}" stroke="{color}" stroke-width="{width}"/>')

    label(48, 53, title, 30, navy, weight=700)
    label(1152, 50, "Dashboard Graph   /   LOCAL STARTER", 16, green, "end", 600)
    change = fmt(yoy) + "%" if yoy is not None else "暂无可比值"
    label(48, 96, f"{last}　{fmt(value)} {unit}　　同比 {change}", 20, navy, weight=600)
    rule(48, 118, 1152, 118, "#c9d8d7")
    rule(160, 143, 187, 143, navy, 4)
    label(199, 149, f"原值 · 左轴（{unit}）", 16, navy)
    label(1040, 149, "同比 · 右轴（%）", 16, muted, "end")
    for i in range(5):
        yy = 166 + i * 80
        rule(160, yy, 1040, yy, "#a0b6b9" if i == 2 else "#e1e9e8")
        left = fmt(low + tick * (4 - i))
        label(148, yy + 5, left, 11 if len(left) > 16 else 14, navy, "end")
        if rates:
            right = maximum * (2 - i) / 2
            label(1052, yy + 5, fmt(right) if len(fmt(right)) <= 16 else f"{right:.3E}", 14)
    width = min(step * .58, 52)
    for i, (_, _, _, rate) in enumerate(points):
        if rate is None:
            continue
        height = float(rate / maximum) * 160
        add(f'<rect x="{x(i)-width/2:.2f}" y="{326-max(height,0):.2f}" width="{width:.2f}" '
            f'height="{abs(height):.2f}" fill="{green if rate >= 0 else orange}" opacity=".76">'
            f'<title>{points[i][0]}　同比 {fmt(rate)}%</title></rect>')
        if not rate:
            rule(x(i)-width/2, 326, x(i)+width/2, 326, green, 3)
    path = []
    markers = []
    move = True
    for i, (month, amount, _, _) in enumerate(points):
        if amount is None:
            move = True
            continue
        xx, yy = x(i), y(amount)
        path.append(f'{"M" if move else "L"}{xx:.2f} {yy:.2f}')
        move = False
        markers.append(f'<circle cx="{xx:.2f}" cy="{yy:.2f}" r="{4 if n <= 30 else 2.2}" '
                       f'fill="white" stroke="{navy}" stroke-width="2"><title>{month}　{fmt(amount)}</title></circle>')
    add(f'<path d="{" ".join(path)}" fill="none" stroke="{navy}" stroke-width="3" stroke-linejoin="round"/>')
    result.extend(markers)
    intervals = min(7, n - 1)
    for i in range(intervals + 1):
        index = round(i * (n - 1) / intervals)
        label(x(index), 518, points[index][0], 15, muted, "middle")
    rule(48, 546, 1152, 546, "#d3dfdf")
    label(48, 577, "来源为本次输入。同比按上年同月计算，缺月断线，缺少基期或基期为零时不画同比柱。", 15)
    if rates:
        label(1152, 577, "绿色为正或零，橙色为负", 15, muted, "end")
    else:
        label(1152, 577, "当前无可比月份", 15, orange, "end")
    add('</g></svg>')
    return "".join(result)


def run_tool(args):
    if not isinstance(args, dict) or set(args) - {"rows", "title", "unit"}:
        raise ValueError("仅接受 rows、title 和 unit。")
    title, unit = args.get("title", "月度指标"), args.get("unit", "单位未指定")
    for label, value, limit in [("标题", title, 24), ("单位", unit, 8)]:
        if not isinstance(value, str) or not 1 <= len(value.strip()) <= len(value) <= limit or not value.isprintable():
            raise ValueError(f"{label}须为 1 至 {limit} 个可显示字符。")
    points = calculate(parse(args.get("rows")))
    rows = [{"month": m, "value": float(v) if v is not None else None,
             "prior_year_value": float(b) if b is not None else None,
             "yoy_pct": float(r) if r is not None else None} for m, v, b, r in points]
    summary = {"title": title, "unit": unit, "latest": rows[-1], "monthly": rows,
               "method": "(本月值 − 上年同月值) ÷ 上年同月值 × 100，四舍五入到两位小数。"
                         "缺失月份、缺少基期或基期为零时为 null。负基期沿用带符号分母。"}
    return {"content": [{"type": "text", "text": json.dumps(summary, ensure_ascii=False)},
                        {"type": "text", "text": chart(points, title, unit)}]}


def dispatch(request):
    def error(code, message):
        return {"jsonrpc": "2.0", "id": uid, "error": {"code": code, "message": message}}

    uid = None
    if not isinstance(request, dict) or request.get("jsonrpc") != "2.0" or not isinstance(request.get("method"), str):
        return error(-32600, "Invalid Request")
    if "id" not in request:
        return None
    if type(request["id"]) not in (str, int):
        return error(-32600, "Invalid request id")
    uid = request["id"]
    method, params = request["method"], request.get("params", {})
    if not isinstance(params, dict):
        return error(-32602, "Invalid params")
    if method == "initialize":
        version = params.get("protocolVersion")
        result = {"protocolVersion": version if version in VERSIONS else VERSIONS[-1],
                  "capabilities": {"tools": {"listChanged": False}},
                  "serverInfo": {"name": "dashboard-graph-local-starter", "version": "1.0.0"}}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": [TOOL]}
    elif method == "tools/call":
        if params.get("name") != TOOL["name"]:
            return error(-32602, "Unknown tool")
        try:
            result = run_tool(params.get("arguments", {}))
        except ValueError as exc:
            result = {"isError": True, "content": [{"type": "text", "text": str(exc)}]}
    else:
        return error(-32601, "Method not found")
    return {"jsonrpc": "2.0", "id": uid, "result": result}


def serve(reader, writer):
    limit = 65536
    while raw := reader.readline(limit + 1):
        if len(raw) > limit:
            while raw and not raw.endswith(b"\n"):
                raw = reader.readline(limit + 1)
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Message too large"}}
        else:
            try:
                reply = dispatch(json.loads(raw.decode("utf-8")))
            except (ValueError, RecursionError):
                reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
        if reply is not None:
            writer.write(json.dumps(reply, ensure_ascii=True, allow_nan=False, separators=(",", ":")).encode() + b"\n")
            writer.flush()


if __name__ == "__main__":
    serve(sys.stdin.buffer, sys.stdout.buffer)
