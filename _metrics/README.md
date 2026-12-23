# 试算页统计与日报

## 统计范围

- 只在项目指定的 GitHub Pages 地址启用。来源优先采用 `src`，其次采用 `utm_source`，然后在浏览器内按来源路径和域名归类。无来源归为 `direct`，其他网站归为 `other`。分享链接可用 `?src=x`、`zhihu`、`xueqiu`、`outbring`、`weekly`、`quant`、`github`、`7hcn`、`sspai`、`jisilu` 或 `wechat`。渠道标记会随转发保留。
- 可见页面记录 visit，包括只查看 AI 月报的访客。切换到样例第二周或提交等值整表样例记录 demo。只有展开 Excel 粘贴区才记录 opened。快捷试算无需展开整表，聚焦、输入中、无变化的快捷提交、错误输入和重置均不算有效试算。
- 快捷试算只替换当前周五的一行，整表粘贴替换 10 行。两条路径共用数值校验，提交后至少一项数值与原始样例不同、两图成功更新才记录 used。留言入口点击记录 cta，页内跳转不计。各项指标可重叠。点击或自填数字都不能证明已有咨询。
- 客户端只发三个字段，分别为随机标识、渠道代号和操作代号。无表格、用户账号或完整来源。服务端按北京时间自然日、渠道和随机标识的摘要合并标志位，事件乱序或重发不会增加人数。每个有效操作也意味着当日访问。多渠道或多日合计独立去重。
- 去重标识有效期为 30 天。清除存储、跨设备、禁用统计、日界线附近的延迟、机器人、拦截和转发均会影响估算。浏览器的隐私信号或页脚开关可以关闭后续统计。本地文件不调用采集端。已失败的请求只在当前页面当天恢复可见或联网后再试，关闭页面后不再补传。
- 采集端使用独立 SQLite 文件。保留最近 35 个自然日，每日清理。测试来源 `?src=qa` 只保留当天，所有业务时段均排除。报表只包含汇总，不提供公开查询接口，无法还原启用前的数据。空白时段、已覆盖但未记录和无法读取要分别处理。

## 运行

Python 3.10+，仅依赖标准库。下列命令在仓库根目录运行。测试时将数据库和报表放在仓库外。

```sh
python3 -B _metrics/collector.py serve --db /path/to/private/usage.sqlite3 --port 18649
python3 -B _metrics/collector.py report --db /path/to/private/usage.sqlite3 > /path/to/private/report.json
python3 -B _metrics/report_html.py /path/to/private/report.json /path/to/private/report.html
```

服务器仅在回环地址侦听。用独立的 systemd 服务运行采集端，将 `collector.py` 放在服务文件指定的只读程序目录。需要 SQLite 3.24 或更高版本。先核对端口、服务名和现有站点配置，再将 `limit.nginx` 加入 HTTP 上下文，将 `collector.nginx` 加入对应的 HTTPS 站点。唯一入口是 `POST /chart-lab/v1/event`。Nginx 按来源地址在内存中限速，此路径不写访问日志，代理不转发浏览器 Cookie 和来源网址。Origin 校验和限速无法排除所有伪造流量。

使用 `nginx -t` 检查后平滑重载。用 `?src=qa` 核验访问、切换样例和自填试算，确认测试计数变化且不进入对外汇总。上线前后检查原站点和证书续签状态。只在验证成功后启用日报连接。

日报通过本机受信任的 SSH 别名调用远端只读汇总命令。远端身份需要能读取统计库。建议使用仅允许运行该命令的受限凭据，配置文件保存在仓库外。禁用配置为 `{"enabled":false}`。启用示例为 `{"enabled":true,"ssh_host":"your-ssh-alias"}`。没有密码或密钥字段。

```sh
python3 -B _metrics/daily.py --config /path/to/private/connection.json --output /path/to/private/report.html
```

本地连接可选三个布尔开关。设为真时，`local_ssh_config` 使用配置文件同目录下独立的 `ssh_config`，`sudo_report` 通过远端已有权限运行固定的只读汇总命令，`check_live` 用 curl 核验线上页面并发送一条专用 qa 访问，要求接口确认且日报能读到测试渠道。测试访问始终排除在业务计数之外。

程序检查服务状态、报表时间和各时段数量，验证通过后原子更新本地 HTML。读取失败会保留旧报表，日报必须以生成时间为准。检查时服务可用不能证明整天都无中断。不要把报表、数据库、SSH 配置或任何私人数据放进公开仓库。

## 本地验证

```sh
python3 -B -m unittest discover -s _metrics -v
node _metrics/browser_test.cjs
node _metrics/offline_test.cjs
node _metrics/quick_test.cjs
node _metrics/case_test.cjs
```

Nginx 测试在本机临时端口运行，找不到程序时跳过，可用环境变量 `NGINX_BIN` 指定。浏览器测试需要 Node 20+、Playwright 和 Chromium。使用临时数据库与本机请求拦截，不访问公开页面。
