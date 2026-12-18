"""Small write-only collector. Read reports only on the host, never over HTTP."""
import argparse
import hashlib
import json
import os
from contextlib import closing
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
import re
import sqlite3

BJT = timezone(timedelta(hours=8))
ORIGIN = 'https://jeffliu05042.github.io'
PATH = '/chart-lab/v1/event'
CHANNELS = {
    'xueqiu': '雪球', 'zhihu': '知乎', 'x': 'X', 'outbring': 'Outbring',
    'weekly': '科技爱好者周刊', 'quant': '量化金融资源清单', 'github': 'GitHub 其他',
    '7hcn': '七禾网', 'sspai': '少数派', 'jisilu': '集思录',
    'wechat': '微信链接', 'other': '其他网站', 'direct': '直接或未知',
}
EVENTS = {'visit': 0, 'demo': 1, 'opened': 2, 'used': 4, 'cta': 8}
FIELDS = ('visitors', 'demo', 'opened', 'used', 'cta')
KEEP_DAYS = 35
SCHEMA = """
CREATE TABLE IF NOT EXISTS daily (
 day TEXT NOT NULL, channel TEXT NOT NULL, browser TEXT NOT NULL, flags INTEGER NOT NULL,
 PRIMARY KEY(day, channel, browser)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS setup (started TEXT NOT NULL);
INSERT INTO setup SELECT datetime('now','+8 hours') WHERE NOT EXISTS (SELECT 1 FROM setup);
"""


def connect(path):
    db = sqlite3.connect(path, timeout=3)
    db.execute('PRAGMA journal_mode=WAL')
    db.execute('PRAGMA secure_delete=ON')
    db.executescript(SCHEMA)
    return db


def no_duplicates(items):
    if len(dict(items)) != len(items):
        raise ValueError('duplicate field')
    return dict(items)


def parse(raw):
    if len(raw) > 160:
        raise ValueError('size')
    data = json.loads(raw.decode('ascii'), object_pairs_hook=no_duplicates)
    if not isinstance(data, dict) or data.keys() != {'id', 'channel', 'action'}:
        raise ValueError('schema')
    if not all(isinstance(v, str) for v in data.values()):
        raise ValueError('type')
    if not re.fullmatch(r'[0-9a-f]{32}', data['id']):
        raise ValueError('id')
    if data['channel'] not in CHANNELS and data['channel'] != 'qa':
        raise ValueError('channel')
    if data['action'] not in EVENTS:
        raise ValueError('action')
    digest = hashlib.sha256(('chart-lab/1/' + data['id']).encode()).hexdigest()[:32]
    return data['channel'], digest, EVENTS[data['action']]


def prune(db, today):
    with db:
        db.execute("DELETE FROM daily WHERE day < ?",
                   ((today - timedelta(days=KEEP_DAYS - 1)).isoformat(),))
        db.execute("DELETE FROM daily WHERE channel = 'qa' AND day < ?", (today.isoformat(),))


def record(db, raw, today):
    channel, browser, flag = parse(raw)
    # Every action implies a visit even if requests are delayed, reordered or retried.
    with db:
        db.execute('''INSERT INTO daily(day,channel,browser,flags) VALUES(?,?,?,?)
            ON CONFLICT(day,channel,browser) DO UPDATE SET flags = flags | excluded.flags
            WHERE (flags | excluded.flags) != flags''', (today.isoformat(), channel, browser, flag))


def report(db, now):
    day = now.date()
    result = {'generated_at': now.strftime('%Y-%m-%d %H:%M:%S'),
              'started_at': db.execute('SELECT started FROM setup').fetchone()[0],
              'periods': []}
    started = datetime.fromisoformat(result['started_at'])

    def stats(a, b, qa=False):
        where = "channel='qa'" if qa else "channel!='qa'"
        counts = ','.join(['COUNT(DISTINCT browser)'] + [
            f'COUNT(DISTINCT CASE WHEN flags & {bit} THEN browser END)'
            for bit in (1, 2, 4, 8)])
        base = f'FROM daily WHERE {where} AND day BETWEEN ? AND ?'
        params = (a.isoformat(), b.isoformat())
        total = db.execute(f'SELECT {counts} {base}', params).fetchone()
        rows = db.execute(f'SELECT channel, {counts} {base} GROUP BY channel', params)
        return dict(zip(FIELDS, total)), {r[0]: dict(zip(FIELDS, r[1:])) for r in rows}
    result['qa_today'] = stats(day, day, True)[0]
    for label, offset, length in [('今天', 0, 1), ('昨天', 1, 1), ('近7天', 0, 7), ('近30天', 0, 30)]:
        end = day - timedelta(days=offset)
        start = end - timedelta(days=length - 1)
        total, counts = stats(start, end)
        channels = [{'channel': k, 'name': name, **counts.get(k, dict.fromkeys(FIELDS, 0))}
                    for k, name in CHANNELS.items()]
        channels.sort(key=lambda c: (-c['visitors'], -c['used']))
        if end < started.date():
            coverage = 'untracked'
        elif start <= started.date() and started > datetime.combine(start, datetime.min.time()):
            coverage = 'partial'
        else:
            coverage = 'tracked'
        result['periods'].append({'label': label, 'start': start.isoformat(),
                                  'end': end.isoformat(), 'coverage': coverage,
                                  'total': total if coverage != 'untracked' else None,
                                  'channels': channels if coverage != 'untracked' else []})
    return result


class Collector(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def finish_with(self, code):
        self.send_response(code)
        if self.headers.get('Origin') == ORIGIN:
            self.send_header('Access-Control-Allow-Origin', ORIGIN)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', '0')
        self.end_headers()

    def do_POST(self):
        if self.path != PATH or self.headers.get('Origin') != ORIGIN:
            return self.finish_with(403)
        if self.headers.get_content_type() != 'text/plain':
            return self.finish_with(415)
        try:
            n = int(self.headers.get('Content-Length', '0'))
            if not 0 < n <= 160:
                return self.finish_with(413)
            today = datetime.now(BJT).date()
            if today != self.server.last_prune:
                prune(self.server.db, today)
                self.server.last_prune = today
            record(self.server.db, self.rfile.read(n), today)
        except (ValueError, RecursionError):
            return self.finish_with(400)
        except sqlite3.Error:
            return self.finish_with(503)
        return self.finish_with(204)


class LoopbackServer(HTTPServer):
    def get_request(self):
        sock, peer = super().get_request()
        sock.settimeout(4)
        return sock, peer

    def service_actions(self):
        today = datetime.now(BJT).date()
        if self.last_prune != today:
            prune(self.db, today)
            self.last_prune = today


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['serve', 'report'])
    parser.add_argument('--db', required=True)
    parser.add_argument('--port', type=int, default=18649)
    args = parser.parse_args()
    os.umask(0o077)
    if args.mode == 'report':
        # Refuse to create a blank database when a path is wrong or storage is missing.
        from pathlib import Path
        uri = Path(args.db).resolve().as_uri() + '?mode=ro'
        with closing(sqlite3.connect(uri, uri=True)) as db, db:
            db.execute('BEGIN')
            print(json.dumps(report(db, datetime.now(BJT)), ensure_ascii=False))
        return
    with closing(connect(args.db)) as db, LoopbackServer(('127.0.0.1', args.port), Collector) as server:
        server.db = db
        server.last_prune = None
        server.serve_forever(poll_interval=5)


if __name__ == '__main__':
    main()
