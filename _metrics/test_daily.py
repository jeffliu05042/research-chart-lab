from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
from io import StringIO
from pathlib import Path
import tempfile
import json
from subprocess import CompletedProcess
import unittest
from unittest.mock import patch
from datetime import datetime, timedelta

import collector as c
import daily
from report_html import render


class DailyReport(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dest = Path(folder.name, 'report.html')
        self.dest.write_text('last good')
        self.cfg = Path(folder.name, 'config.json')
        self.now = datetime.now(c.BJT)
        db = c.connect(':memory:')
        self.addCleanup(db.close)
        self.report = c.report(db, self.now)
        self.cli = ['daily.py', '--config', str(self.cfg), '--output', str(self.dest)]

    def test_untracked_and_zero(self):
        daily.save(self.report, self.dest, self.now)
        html = self.dest.read_text()
        self.assertIn('该时段尚未启用统计', html)
        self.assertIn('本时段未记录到访客', html)
        self.assertIn('展开整表', html)
        self.assertIn('快捷试算无需展开整表', html)
        self.assertNotIn('qa_today', html)
        self.assertNotIn('<script', html)

    def test_disabled_and_offline(self):
        self.cfg.write_text('{"enabled":false}')
        with patch('sys.argv', self.cli), patch('daily.fetch') as fetch:
            output = StringIO()
            with redirect_stdout(output):
                daily.main()
            self.assertIn('待启用', output.getvalue())
            fetch.assert_not_called()
            self.cfg.write_text('{"enabled":true,"ssh_host":"counter"}')
            fetch.side_effect = OSError()
            with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as error:
                daily.main()
            self.assertEqual(error.exception.code, 1)
            self.assertEqual(self.dest.read_text(), 'last good')

    def test_live_with_stub(self):
        self.cfg.write_text('{"enabled":true,"ssh_host":"counter"}')
        with patch('sys.argv', self.cli), patch('daily.fetch', return_value=self.report):
            output = StringIO()
            with redirect_stdout(output):
                daily.main()
            self.assertIn('尚未启用统计', output.getvalue())
            self.assertIn('渠道去重合计 | 0 | 0 | 0 | 0 | 0 | —', output.getvalue())
            self.assertIn('有效试算率', self.dest.read_text())

    def test_probe_and_private_config(self):
        page = CompletedProcess([], 0, stdout=(daily.ENDPOINT + ' startCounters()').encode())
        with patch('daily.subprocess.run', side_effect=[page, CompletedProcess([], 0, stdout=b'204'),
                                                      CompletedProcess([], 0, stdout=b'{}')]) as run:
            daily.probe()
            payload = json.loads(run.call_args_list[1].kwargs['input'])
            self.assertEqual(c.parse(json.dumps(payload).encode())[0], 'qa')
            self.assertEqual(payload['action'], 'visit')
            self.assertEqual(daily.fetch('lab', '/private/ssh_config', True), {})
            cmd = run.call_args_list[-1].args[0]
            self.assertEqual(cmd[:3], ['ssh', '-F', '/private/ssh_config'])
            self.assertTrue(cmd[-1].endswith('sudo -n ' + daily.REPORT))
        with patch('daily.subprocess.run', side_effect=[page, CompletedProcess([], 0, stdout=b'200')]):
            with self.assertRaises(ValueError):
                daily.probe()

    def test_probe_never_creates_a_zero_on_failure(self):
        self.cfg.write_text('{"enabled":true,"ssh_host":"counter","check_live":true}')
        with patch('sys.argv', self.cli), patch('daily.probe'), patch('daily.fetch', return_value=self.report):
            with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                daily.main()
            self.assertEqual(self.dest.read_text(), 'last good')

    def test_invalid(self):
        for alias in ['-v', 'example.invalid; test', 'user@foo', None]:
            with self.assertRaises(ValueError):
                daily.fetch(alias)
        for edit in ('example', 'missing', 'stale', 'bad-total', 'bad-usage'):
            data = deepcopy(self.report)
            current = data['periods'][0]
            if edit == 'example':
                data['example'] = True
                self.assertIn('模拟数据', render(data))
            if edit == 'missing':
                current['channels'].pop()
            if edit == 'stale':
                data['generated_at'] = (self.now - timedelta(hours=1)).strftime('%F %T')
            if edit == 'bad-total':
                current['total']['visitors'] += 1
            if edit == 'bad-usage':
                current['channels'][0]['used'] = 123
            with self.assertRaises(ValueError):
                daily.save(data, self.dest, self.now)
            self.assertEqual(self.dest.read_text(), 'last good')


if __name__ == '__main__':
    unittest.main()
