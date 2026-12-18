"""Run the real nginx fragments on loopback when nginx is available."""
from contextlib import closing
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import unittest

import collector as c

HERE = Path(__file__).resolve().parent
NGINX = os.environ.get('NGINX_BIN') or shutil.which('nginx')


@unittest.skipUnless(NGINX, 'Set NGINX_BIN or put the executable on PATH')
class Proxy(unittest.TestCase):
    def test_forwarding(self):
        seen = []

        class Handler(c.Collector):
            def do_POST(self):
                seen.append({k.lower() for k in self.headers.keys()})
                return super().do_POST()

        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root/'logs').mkdir()
            db = root/'test.db'
            backend = c.LoopbackServer(('127.0.0.1', 0), Handler)
            backend.last_prune = None

            def serve():
                with closing(c.connect(db)) as backend.db:
                    backend.serve_forever(poll_interval=.04)

            worker = threading.Thread(target=serve, daemon=True)
            worker.start()
            proxy = None
            try:
                with socket.socket() as sock:
                    sock.bind(('127.0.0.1', 0))
                    port = sock.getsockname()[1]
                loc = (HERE/'collector.nginx').read_text().replace(':18649;', f':{backend.server_port};')
                limits = (HERE/'limit.nginx').read_text()
                conf = root/'nginx.conf'
                conf.write_text(f"""daemon off;
master_process off;
events {{}}
http {{
    {limits}
    server {{
        listen 127.0.0.1:{port};
        {loc}
        location / {{ return 404; }}
    }}
}}
""")
                cmd = [NGINX, '-p', d + '/', '-c', str(conf)]
                subprocess.run([*cmd, '-t'], check=True, capture_output=True)
                proxy = subprocess.Popen(cmd)

                def send(method='POST', path=c.PATH, origin=c.ORIGIN, body=None):
                    if body is None:
                        body = json.dumps(dict(id='a'*32, channel='xueqiu', action='used'))
                    with closing(HTTPConnection('127.0.0.1', port, timeout=2)) as conn:
                        conn.request(method, path, body, {'Origin': origin, 'Content-Type':'text/plain;charset=UTF-8',
                            'Cookie':'not-a-real-cookie', 'Referer':'https://example.invalid/?test',
                            'X-Forwarded-For':'192.0.2.1', 'User-Agent':'test-agent'})
                        res = conn.getresponse()
                        if res.status == 204:
                            self.assertEqual(res.getheader('Access-Control-Allow-Origin'), c.ORIGIN)
                        res.read()
                        return res.status

                for _ in range(100):
                    try:
                        status = send()
                        break
                    except ConnectionRefusedError:
                        time.sleep(.025)
                else:
                    self.fail('nginx did not start')
                self.assertEqual(status, 204)
                self.assertEqual(send(), 204)
                self.assertEqual(send('GET'), 405)
                self.assertEqual(send(path=c.PATH+'?private=yes'), 400)
                self.assertEqual(send(origin='https://example.invalid'), 403)
                self.assertEqual(send(body='x'*161), 413)
                self.assertEqual(send(body='{}'), 400)
                self.assertEqual(send(path='/chart-lab/v1/report'), 404)
                self.assertEqual(len(seen), 3)
                for h in seen:
                    self.assertTrue(h.isdisjoint({'x-forwarded-for','cookie','referer','user-agent'}))
                with closing(c.connect(db)) as conn:
                    self.assertEqual(conn.execute('SELECT flags FROM daily').fetchall(), [(4,)])
                self.assertNotIn(c.PATH, (root/'logs/access.log').read_text())
            finally:
                if proxy is not None:
                    proxy.terminate()
                    proxy.wait(timeout=3)
                backend.shutdown()
                worker.join(timeout=2)
                backend.server_close()


if __name__ == '__main__':
    unittest.main()
