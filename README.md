# 库存和基差一定同向吗？

[打开周表试算器](https://jeffliu05042.github.io/research-chart-lab/?src=github) · [下载单文件 HTML](https://raw.githubusercontent.com/jeffliu05042/research-chart-lab/main/index.html) · [交流实际做图流程](https://github.com/jeffliu05042/research-chart-lab/issues/1)

这是 Dashboard Graph 本地投研工作台的一个独立、免费练习工具。适合拿 Excel 跟踪库存和期现价格、每周要重画同一套图的人。浏览器打开即可，也可以把 `index.html` 保存到电脑，断网使用。

## 先做一次复核

1. 看第一周笔记，想想库存继续下降时，基差会怎么变。
2. 点「换入第二周」。对比两个周五，模拟库存从 410 降至 398 万吨，基差从 80 缩至 25 元/吨。点周三，可以同时核对两张图的读数。
3. 现货下跌 20 元/吨，期货上涨 35 元/吨，按「现货价 − 期货价」计算，基差变化为 −55 元/吨。

![模拟周表、库存与基差联动](example.png)

## 换成自己的数字

从 Excel 选中连续两周的 10 行数据，每周从周一排到周五。依次放入库存（万吨）、现货价、期货价（元/吨）三列，不含日期、表头和千分位。每个输入允许 0 至 99999.99，最多两位小数。使用同一现货口径和合约，遇到节假日或换月请先检查可比性。不要把缺失价格当成零。

展开页面中的「用自己的数字试算」，选中样例并粘贴，点「更新两张图」。本页只做本地计算，不保存输入。请使用脱敏数字，在公开讨论区不要提交原表、敏感信息或联系方式。

## 关于这个练习

页面使用虚构行情，只演示两周表格对比，不提供行情、交易信号或投资建议。完整的 Dashboard Graph 工作台另支持 Excel 数据导入、指标配方、保存图库及关联研究笔记。本仓库包含独立练习页和可选的匿名统计程序，使用它无需工作台账号。

如果你要维护同类周报，可以在[这里](https://github.com/jeffliu05042/research-chart-lab/issues/1)留下一项最费时的步骤，或说明想看哪种本地演示。

## 隐私与使用统计

下载的单文件离线使用时不会发送统计请求。线上版只向统计服务发送随机标识、渠道代号和操作类型，不发送表格、输入值或来源网址。可以用页脚开关关闭，也尊重浏览器的 Do Not Track 和 Global Privacy Control 隐私设置。随机标识 30 天后更换，统计记录最多保留 35 天。

只有改动过数字且两张图都成功更新，才算一次有效试算。切换样例、原样提交和打开输入区单独统计。详见[统计口径和验证方法](_metrics/README.md)。

## 更新日志（Changelog）

### v1.1.0 · 2026-12-18 · [#2](https://github.com/jeffliu05042/research-chart-lab/pull/2)

- `index.html` 新增可关闭的渠道、样例及有效试算统计，修正空列校验。离线文件不联网。
- `_metrics/collector.py` 汇总匿名操作，`_metrics/daily.py` 核对采集状态并生成本地日报。测试渠道不纳入正式统计。
- 验证覆盖 `_metrics/test_*.py`、`_metrics/browser_test.cjs` 和 `_metrics/offline_test.cjs`。运行方法见[统计说明](_metrics/README.md)。
