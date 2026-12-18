# Dashboard Graph MCP · 用 AI 画研究图

**只想看效果？** 直接[打开双轴图与模拟 Excel](https://jeffliu05042.github.io/research-chart-lab/?src=github#ai)。想用自己的列名看样图，在[这里](https://github.com/jeffliu05042/research-chart-lab/issues/1)说“产量、发运量，按春节对齐”这样的需求就行。请勿上传原表。

## 免费本地工具

[下载单文件 Python 工具和示例](local-starter/README.md)。支持本地 stdio 的 AI 客户端可以调用 `chart_monthly_yoy`，传入月份和数值，得到同比明细与 SVG。无需 Dashboard Graph 的服务密钥。工具本身不联网。你粘贴到 AI 客户端的数据如何处理，取决于客户端和所选模型。

## 远程版 · 申请接入

[留言写 MCP 和使用的 AI 客户端](https://github.com/jeffliu05042/research-chart-lab/issues/1)，可先用模拟数据讨论需要的图。获取授权后，在支持自定义身份验证请求头的客户端配置以下参数。

| 配置项 | 值 |
| --- | --- |
| 传输 | Streamable HTTP |
| 服务地址 | `https://dashboard-graph-mcp-mcctrpndiq-de.a.run.app/mcp` |
| 请求头 | `Authorization` |
| 值 | `Bearer <单独获得的密钥>` |

只在客户端的安全凭据设置中保存密钥，不要写进聊天、截图、公开文件或 Issue。完整 Excel 会发送到远程服务，工作表筛选发生在上传后。请先移除无关工作表和敏感内容，只用获准发送的文件。服务使用自己的数据做计算，不提供行情账户。

## 能做哪些图

| 需求 | 工具 |
| --- | --- |
| 读取自带 Excel，识别日期和指标，文件上限 10 MiB | `parse_workbook` |
| 同比、环比、标准化或平移时间序列 | `transform_series` |
| 计算总量、价差、移动平均等指标 | `compute_derived_formula` |
| 按公历、周或农历对齐不同年份 | `compute_seasonality` |
| 在指定假设下做外推测算 | `forecast_series` |
| 生成折线图、柱图、双轴组合图或季节性图 | `render_chart` |
| 一次生成 1–6 张候选图，查看带编号的总览 | `render_chart_batch` |

[模拟 Excel、完整指令与 24 个同比的核对示例](samples/prompt.md)。本地研究工作台另支持保存图库、指标配方、研究笔记和 PPT 排版。这些工作台功能不包含在免费 Python 工具内。

## English

The [local stdio example](local-starter/README.md) accepts monthly observations and returns a year-over-year table and SVG chart. It needs Python 3.10+ and no service key. The separate hosted MCP server uses a bearer token and processes supplied workbooks remotely. To discuss access, [tell us which client and chart type you need](https://github.com/jeffliu05042/research-chart-lab/issues/1). Please share only column names, never private values or credentials.
