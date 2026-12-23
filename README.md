# Dashboard Graph · Excel 研究图表与 AI 画图

[改一个数，试画库存和基差图](https://jeffliu05042.github.io/research-chart-lab/?src=github) · [看 AI 画图案例](https://jeffliu05042.github.io/research-chart-lab/?src=github#ai) · [免费本地 MCP](local-starter/README.md) · [完整 MCP 接入](MCP.md) · [下载 v1.2.1 体验包](https://github.com/jeffliu05042/research-chart-lab/releases/download/v1.2.1/Dashboard-Graph-Starter.zip)

**每次更新 Excel，你都要重新画哪张图？** [留两个列名和想看的图](https://github.com/jeffliu05042/research-chart-lab/issues/1)，比如“产量、销量，按春节对齐最近三年”。我用模拟数演示，不需要你的文件。

## 库存只多了 17 万吨，同比怎么从 0.9% 升到 12%？

看右侧两根橙色柱子。模拟表里今年 10 月到 11 月库存从 543 升到 560 万吨，去年同期却从 538 降到 500。同比的分母也在变。

![由 Dashboard Graph MCP 本地工具导出的总库存与同比双轴图，模拟数据](samples/steel-inventory-yoy.png)

[下载 36 个月的模拟 Excel](https://jeffliu05042.github.io/research-chart-lab/samples/steel-inventory-demo.xlsx) · [下载高清 PNG](https://jeffliu05042.github.io/research-chart-lab/samples/steel-inventory-yoy.png) · [看可复制的 AI 指令与原表复算](samples/prompt.md)

| 我想做的事 | 从这里开始 |
| --- | --- |
| 让 AI 用两列月度数据计算同比、画 SVG 双轴图 | [免费本地 MCP](local-starter/README.md)，单个 Python 文件，无服务密钥 |
| 直接读 Excel、做价差和季节性、一次选看最多 6 张候选图 | [完整 MCP](MCP.md)，需单独授权，远程服务会收到提交的文件 |
| 在浏览器核对库存和期现基差 | [打开免费试算页](https://jeffliu05042.github.io/research-chart-lab/?src=github)，也可[下载 HTML](https://raw.githubusercontent.com/jeffliu05042/research-chart-lab/main/index.html) 离线试算 |
| 每周复用指标和图库，保留研究笔记，把图放进 PPT | [留言约看本地研究工作台](https://github.com/jeffliu05042/research-chart-lab/issues/1)，工作台与完整服务的源码未在此发布 |

**Excel charts for commodity research.** Compare inventory and spot–futures basis in a [free offline-capable worksheet](https://jeffliu05042.github.io/research-chart-lab/?src=github). The [local Python MCP tool](local-starter/README.md) turns monthly data into a year-over-year SVG without a service key. The chart above was rendered with the full MCP toolset on simulated data. [Ask for a sample with your column names](https://github.com/jeffliu05042/research-chart-lab/issues/1). Please omit private data.

## 免费周表试算

这是 Dashboard Graph 本地投研工作台的一个独立、免费练习工具。适合拿 Excel 跟踪库存和期现价格、每周要重画同一套图的人。浏览器打开即可，也可以把 `index.html` 保存到电脑，断网使用。

### 试着把周五现货价调低 50 元

1. [打开试算页](https://jeffliu05042.github.io/research-chart-lab/?src=github)，点第一周的「现货价」，把 3440 改成 3390，按回车或点「更新两张图」。无需登录或准备文件。
2. 周五期货价仍为 3360 元/吨，基差从 80 变为 30 元/吨。与周一的 40 元/吨相比，基差收窄了 10 元/吨。库存读数保持不变。
3. 点「重置」恢复两周模拟值，再点「换入第二周」。两个周五的库存从 410 降至 398 万吨，基差从 80 缩至 25 元/吨。点周三可以同时核对两张图。

![模拟周表、库存与基差联动](example.png)

### 换成自己的数字

从 Excel 选中连续两周的 10 行数据，每周从周一排到周五。依次放入库存（万吨）、现货价、期货价（元/吨）三列，不含日期、表头和千分位。每个输入允许 0 至 99999.99，最多两位小数。使用同一现货口径和合约，遇到节假日或换月请先检查可比性。不要把缺失价格当成零。

展开「从 Excel 粘贴两周数据」，选中原有内容再粘贴，点「更新两张图」。收起粘贴区后，可以单独改任一周的周五数据，其余日期保留。整表更新会替换两周的内容。计算在本页完成，刷新后清空。请使用脱敏数字，在公开讨论区不要提交原表、敏感信息或联系方式。

## 关于这个练习

周表和月报均使用模拟数据，不提供行情、交易信号或投资建议。完整的 Dashboard Graph 工作台另支持 Excel 数据导入、指标配方、保存图库及关联研究笔记。使用周表试算页无需工作台账号。

需要新版快捷试算时，下载当前主分支的 [index.html](https://raw.githubusercontent.com/jeffliu05042/research-chart-lab/main/index.html) 即可离线使用。v1.2.1 体验包保留原版周表粘贴功能，模拟 Excel、月报高清图在 `samples` 内，本地 MCP 说明在 `local-starter` 内。

如果你要维护同类周报，可以在[这里](https://github.com/jeffliu05042/research-chart-lab/issues/1)留下一项最费时的步骤，或说明想看哪种本地演示。

## 隐私与使用统计

下载的单文件离线使用时不会发送统计请求。线上版只向统计服务发送随机标识、渠道代号和操作类型，不发送表格、输入值或来源网址。可以用页脚开关关闭，也尊重浏览器的 Do Not Track 和 Global Privacy Control 隐私设置。随机标识 30 天后更换，统计记录最多保留 35 天。

只有提交了至少一个与样例不同的数字且两张图都成功更新，才算有效试算。快捷试算无需展开整表。访客包含只看 AI 月报的人。详见[统计口径和验证方法](_metrics/README.md)。

## 更新日志（Changelog）

### v1.3.0 · 2026-12-23 · [#5](https://github.com/jeffliu05042/research-chart-lab/pull/5)

- 在线周表和新版单文件支持直接修改当前周五的数据。手机优先显示对应图表，原有两周 Excel 导入仍可用。
- AI 案例新增周表试算入口，试算结果旁提供按列名申请样图的说明。
- 日报区分展开整表与成功试算。快捷试算和整表试算沿用同一有效标准，输入值只留在浏览器内。

### v1.2.1 · 2026-12-18 · [#4](https://github.com/jeffliu05042/research-chart-lab/pull/4)

- `index.html` 按进入页面时的周表或月报链接返回 X、知乎或雪球对应的原帖，切换示例后仍可回原处提问。
- [离线体验包](https://github.com/jeffliu05042/research-chart-lab/releases/download/v1.2.1/Dashboard-Graph-Starter.zip)包含周表、月报模拟数据、高清图与本地 MCP。使用免费周表无需安装 Python。
- `_metrics/case_test.cjs` 核对六个原帖地址、GitHub 留言入口和下载地址。另运行 `_metrics/browser_test.cjs` 和 `_metrics/offline_test.cjs`。

### v1.2.0 · 2026-12-18 · [#3](https://github.com/jeffliu05042/research-chart-lab/pull/3)

- `index.html#ai` 可查看模拟 Excel 与 MCP 生成的高清图、复制指令、回原渠道提问。周表试算仍可离线使用。
- `local-starter/chart_mcp.py` 提供免费的本地月度同比制图工具。[接入说明](MCP.md)区分本地示例与需授权的完整服务。
- 验证使用 `local-starter/test_chart_mcp.py`、`_metrics/case_test.cjs`、`_metrics/browser_test.cjs` 和 `_metrics/offline_test.cjs`。

### v1.1.0 · 2026-12-18 · [#2](https://github.com/jeffliu05042/research-chart-lab/pull/2)

- `index.html` 新增可关闭的渠道、样例及有效试算统计，修正空列校验。离线文件不联网。
- `_metrics/collector.py` 汇总匿名操作，`_metrics/daily.py` 核对采集状态并生成本地日报。测试渠道不纳入正式统计。
- 验证覆盖 `_metrics/test_*.py`、`_metrics/browser_test.cjs` 和 `_metrics/offline_test.cjs`。运行方法见[统计说明](_metrics/README.md)。
