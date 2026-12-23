"""Fetch read-only aggregates from a configured SSH alias and replace a local HTML report."""
import argparse
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
from tempfile import NamedTemporaryFile

from collector import BJT, CHANNELS, FIELDS, ORIGIN, PATH
from report_html import render, rate

REPORT = ('/usr/bin/python3 -I -B /opt/chart-lab-metrics/collector.py report '
          '--db /var/lib/chart-lab-metrics/usage.sqlite3')
ENDPOINT = 'https://huatudlc.online' + PATH


def probe():
    """One synthetic QA-only visit. Never send table contents or create a business visit."""
    curl = ['curl', '--disable', '--silent', '--show-error', '--fail', '--max-time', '15',
            '--proto', '=https']
    page = subprocess.run([*curl, ORIGIN + '/research-chart-lab/?src=qa'], check=True,
                          timeout=20, capture_output=True)
    if ENDPOINT.encode() not in page.stdout or b'startCounters()' not in page.stdout:
        raise ValueError('线上试算页未启用统计')
    payload = json.dumps(dict(channel='qa', action='visit', id=secrets.token_hex(16))).encode()
    result = subprocess.run([*curl, '-H', 'Content-Type: text/plain', '-H', 'Origin: ' + ORIGIN,
                             '--data-binary', '@-', '--write-out', '%{http_code}', ENDPOINT],
                            check=True, capture_output=True, input=payload, timeout=20)
    if result.stdout != b'204':
        raise ValueError('监测请求未被确认')


def fetch(alias, ssh_config=None, sudo_report=False):
    if not isinstance(alias, str) or not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9.-]{0,127}', alias):
        raise ValueError('请核对统计服务的 SSH 别名')
    config = ['-F', str(ssh_config)] if ssh_config else []
    remote = 'systemctl is-active --quiet chart-lab-metrics.service && '
    remote += ('sudo -n ' if sudo_report else '') + REPORT
    result = subprocess.run(
        ['ssh', *config, '-oBatchMode=yes', '-oStrictHostKeyChecking=yes', '-oConnectTimeout=10',
         '-oClearAllForwardings=yes', '-T', alias, remote],
        check=True, capture_output=True, timeout=35)
    return json.loads(result.stdout)


def validate(data, now):
    if data.get('example') or len(data['periods']) != 4:
        raise ValueError('模拟数据或时段缺失')
    generated = datetime.fromisoformat(data['generated_at']).replace(tzinfo=BJT)
    start = datetime.fromisoformat(data['started_at']).replace(tzinfo=BJT)
    if abs(now - generated) > timedelta(minutes=5) or start > generated:
        raise ValueError('报表时间异常')
    for item, label, offset, size in zip(data['periods'], ['今天', '昨天', '近7天', '近30天'],
                                          [0, 1, 0, 0], [1, 1, 7, 30]):
        end = generated.date() - timedelta(days=offset)
        first = end - timedelta(days=size - 1)
        if (item['label'], item['start'], item['end']) != (label, first.isoformat(), end.isoformat()):
            raise ValueError('统计日期不匹配')
        if end < start.date():
            if item['coverage'] != 'untracked' or item['total'] is not None or item['channels']:
                raise ValueError('统计起点之前不应有数字')
            continue
        if item['coverage'] not in ('tracked', 'partial'):
            raise ValueError('缺少覆盖范围')
        rows, total = item['channels'], item['total']
        if len(rows) != len(CHANNELS) or {r['channel']: r['name'] for r in rows} != CHANNELS:
            raise ValueError('渠道不全')
        for row in [total, *rows]:
            if any(type(row[k]) is not int or not 0 <= row[k] <= row['visitors'] for k in FIELDS):
                raise ValueError('数量异常')
        for k in FIELDS:
            if not max(row[k] for row in rows) <= total[k] <= sum(row[k] for row in rows):
                raise ValueError('各渠道与合计不符')


def save(data, path, now):
    validate(data, now)
    html = render(data)
    with NamedTemporaryFile(mode='w', dir=path.parent, encoding='utf-8', delete=False) as f:
        temp = Path(f.name)
        try:
            f.write(html)
            f.flush()
            os.fsync(f.fileno())
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


def describe(data):
    print('北京时间', data['generated_at'], '统计起点', data['started_at'])
    print('渠道 | 访客 | 样例 | 展开整表 | 有效试算 | 留言入口点击 | 有效试算率')
    for index in (1, 0, 2, 3):
        p = data['periods'][index]
        print(p['label'], p['start'], '至', p['end'])
        if p['coverage'] == 'untracked':
            print('尚未启用统计，无法回溯')
            continue
        if p['coverage'] == 'partial':
            print('仅含统计启用后的时间')
        for r in [p['total'], *p['channels']]:
            if r is p['total'] or r['visitors']:
                print(r.get('name', '渠道去重合计'), *(r[k] for k in FIELDS), rate(r), sep=' | ')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    try:
        if args.output.suffix.lower() != '.html' or args.output.resolve() == args.config.resolve():
            raise ValueError('报表输出路径异常')
        cfg = json.loads(args.config.read_text(encoding='utf-8'))
        if cfg['enabled'] is False:
            print('待启用。没有可核实的访客或有效试算数据，不得填零。')
            return
        if cfg['enabled'] is not True:
            raise ValueError('统计开关错误')
        local = args.config.with_name('ssh_config') if cfg.get('local_ssh_config') is True else None
        check = cfg.get('check_live') is True
        if check:
            probe()
        data = fetch(cfg['ssh_host'], local, cfg.get('sudo_report') is True)
        if check and data['qa_today']['visitors'] < 1:
            raise ValueError('测试渠道未收到访问')
        if check:
            print('试算页、采集接口及测试渠道均已核验，以下合计已排除测试流量。')
        save(data, args.output, datetime.now(BJT))
        describe(data)
    except (ValueError, AttributeError, KeyError, TypeError, OSError, subprocess.SubprocessError) as exc:
        parser.exit(1, f'统计未核实，保留上次成功报表。请检查连接、服务和报表格式（{type(exc).__name__}）。\n')


if __name__ == '__main__':
    main()
