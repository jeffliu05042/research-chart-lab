import http.client
import json
import tempfile
import threading
import unittest
from datetime import datetime, timedelta
from pathlib import Path

import collector as c

NOW = datetime(2026, 12, 18, 0, 1, tzinfo=c.BJT)
TODAY = NOW.date()


def event(action='visit', channel='x', visitor='1'):
    return json.dumps({'id': visitor*32, 'channel': channel, 'action': action}).encode()


class Metrics(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = str(Path(temp.name) / 'counter.sqlite')
        self.db = c.connect(self.path)
        self.addCleanup(self.db.close)
        with self.db:
            self.db.execute("UPDATE setup SET started='2026-10-01 09:30:00'")

    def test_coverage(self):
        with self.db:
            self.db.execute("UPDATE setup SET started='2026-12-18 00:00:10'")
        today, yesterday, week, month = c.report(self.db, NOW)['periods']
        self.assertEqual(today['coverage'], 'partial')
        self.assertEqual(today['total']['visitors'], 0)
        self.assertEqual(yesterday['coverage'], 'untracked')
        self.assertIsNone(yesterday['total'])
        self.assertEqual(yesterday['channels'], [])
        self.assertEqual(week['coverage'], 'partial')
        self.assertEqual(month['coverage'], 'partial')

    def test_aggregates(self):
        for act in ('used', 'used', 'opened', 'visit', 'demo', 'visit'):
            c.record(self.db, event(act), TODAY)
        c.record(self.db, event('cta', 'zhihu'), TODAY)
        c.record(self.db, event('visit', 'zhihu', '2'), TODAY)
        c.record(self.db, event('used', 'qa', '3'), TODAY)
        c.record(self.db, event('used', 'x', '2'), TODAY - timedelta(days=1))
        c.record(self.db, event('used', 'direct', '4'), TODAY - timedelta(days=7))
        stats = c.report(self.db, NOW)
        day, yesterday, week, month = stats['periods']
        self.assertEqual(stats['qa_today']['visitors'], 1)
        self.assertEqual(day['total'], dict(visitors=2,demo=1,opened=1,used=1,cta=1))
        self.assertEqual(sum(x['visitors'] for x in day['channels']), 3)
        self.assertEqual(yesterday['total']['used'], 1)
        self.assertEqual(week['total']['visitors'], 2)
        self.assertEqual(week['total']['used'], 2)
        self.assertEqual(month['total']['visitors'], 3)
        self.assertNotIn('1'*32, json.dumps(stats))
        self.assertNotIn('1'*32, self.db.execute('SELECT browser FROM daily LIMIT 1').fetchone()[0])

    def test_retention(self):
        for days in [34,35,36]:
            c.record(self.db, event(), TODAY-timedelta(days=days))
        c.record(self.db, event(channel='qa'), TODAY-timedelta(days=1))
        c.prune(self.db, TODAY)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM daily').fetchone()[0], 1)

    def test_http(self):
        srv = c.LoopbackServer(('127.0.0.1', 0), c.Collector)
        self.addCleanup(srv.server_close)
        srv.last_prune = None

        def serve():
            srv.db = c.connect(self.path)
            try:
                srv.serve_forever(poll_interval=.03)
            finally:
                srv.db.close()

        worker = threading.Thread(target=serve, daemon=True)
        worker.start()
        self.addCleanup(worker.join, 2)
        self.addCleanup(srv.shutdown)

        def post(payload, path=c.PATH, origin=c.ORIGIN, method='POST', kind='text/plain;charset=UTF-8'):
            conn = http.client.HTTPConnection(*srv.server_address, timeout=3)
            try:
                conn.request(method, path, payload, {'Origin': origin, 'Content-Type': kind})
                response = conn.getresponse()
                if response.status==204:
                    self.assertEqual(response.getheader('Access-Control-Allow-Origin'), c.ORIGIN)
                    self.assertEqual(response.read(), b'')
                return response.status
            finally:
                conn.close()

        self.assertEqual(post(event(),origin='https://example.org'),403)
        self.assertEqual(post(event(),path=c.PATH+'?raw=secret'),403)
        self.assertEqual(post(event(),kind='application/json'),415)
        self.assertEqual(post(b'z'*170),413)
        self.assertNotEqual(post(b'',method='GET'),200)
        for bad in [event('anything'), event(channel='unknown'), event(visitor='z'),
                    event()[:-1]+b',"extra":"bad"}', event()[:-1]+b',"action":"visit"}',
                    b'{', b'[]', b'null', b'\xff', b'{"action":{}}']:
            self.assertEqual(post(bad),400)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM daily').fetchone()[0],0)
        self.assertEqual(post(event()),204)
        self.assertEqual(post(event('used')),204)
        self.assertEqual(self.db.execute('SELECT flags FROM daily').fetchall(), [(4,)])


if __name__ == '__main__':
    unittest.main()
