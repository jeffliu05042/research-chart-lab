"""Offline regression tests. Run python3 -B -m unittest -v test_chart_mcp."""
import io
import json
import unittest
from xml.etree import ElementTree as ET

import chart_mcp as app

NS = "{http://www.w3.org/2000/svg}"
SAMPLE = """2024-01,100
2024-02,105
2024-03,110
2024-04,104
2024-05,108
2024-06,114
2024-07,116
2024-08,118
2024-09,112
2024-10,120
2024-11,123
2024-12,125
2025-01,115
2025-02,105
2025-03,99
2025-04,117"""


def call(rows=SAMPLE, **extra):
    summary, svg = app.run_tool({"rows": rows, **extra})["content"]
    return json.loads(summary["text"]), ET.fromstring(svg["text"])


class ChartTests(unittest.TestCase):
    def test_yoy_svg(self):
        data, svg = call()
        self.assertEqual(data["latest"], {"month": "2025-04", "value": 117,
                                          "prior_year_value": 104, "yoy_pct": 12.5})
        self.assertEqual([p["yoy_pct"] for p in data["monthly"]][-4:], [15, 0, -10, 12.5])
        self.assertEqual(len(svg.findall(f".//{NS}circle")), 16)
        self.assertEqual(len(svg.findall(f".//{NS}rect")), 5)  # background + four bars
        self.assertEqual(svg.tag, NS + "svg")

    def test_sorted_with_gaps_and_no_rolling_substitute(self):
        data, svg = call("2025-03 6\n2024-01 2\n2024-03 4")
        self.assertEqual(data["latest"]["yoy_pct"], 50)
        self.assertIsNone(data["monthly"][1]["value"])
        self.assertIsNone(data["monthly"][-3]["yoy_pct"])
        self.assertEqual(svg.find(f".//{NS}path").get("d").count("M"), 3)

    def test_zero_negative_fraction_and_flat(self):
        data, _ = call("2024-01 0\n2025-01 123")
        self.assertIsNone(data["latest"]["yoy_pct"])
        data, _ = call("2024-01\t-100\r\n2025-01\t-90")
        self.assertEqual(data["latest"]["yoy_pct"], -10)
        data, _ = call("2024-01，32\n2025-01，33")
        self.assertEqual(data["latest"]["yoy_pct"], 3.13)
        data, svg = call("2024-01 0\n2024-02 0")
        self.assertIsNone(data["latest"]["yoy_pct"])
        self.assertNotRegex(ET.tostring(svg, encoding="unicode"), r"(?i)nan|infinity")

    def test_bad_input(self):
        for rows in ["", "2024-01 2", "2024-01 1\n2024-01 2", "2024-13 1\n2024-02 2",
                     "2024-01 1\n2029-01 2", "2025-01 NaN\n2025-02 3",
                     "2024-01,1,200\n2024-02,99", "2024-01 1\n2024-02 =2+2",
                     "sample.xlsx", "https://example.invalid/", "9" * 8193]:
            with self.subTest(rows=rows[:15]), self.assertRaises(ValueError):
                call(rows)
        for extra in [{"title": "a\nscript"}, {"unit": " "}, {"file": "/tmp/data.xlsx"}]:
            with self.assertRaises(ValueError):
                call(**extra)

    def test_svg_is_data_only(self):
        title = '<script>bad()</script>&'
        _, svg = call(title=title, unit='X & Y')
        self.assertIn(title, svg.find(NS + "title").text)
        for element in svg.iter():
            self.assertIn(element.tag[len(NS):], {"svg", "g", "title", "desc", "text", "path", "line", "rect", "circle"})
            self.assertFalse(any(k.startswith("on") or "href" in k for k in element.attrib))

    def test_stdio_stream(self):
        def request(uid, method, params=None):
            message = {"jsonrpc": "2.0", "method": method, "params": params or {}}
            if uid is not None:
                message["id"] = uid
            return json.dumps(message).encode() + b"\n"
        req = b"bad json\n" + b"x" * 67000 + b"\n"
        req += request(0, "initialize", {"protocolVersion": "2025-06-18"})
        req += request(None, "notifications/initialized") + request("list", "tools/list")
        req += request(2, "tools/call", {"name": "unknown"})
        req += request(3, "tools/call", {"name": app.TOOL["name"], "arguments": {"rows": "oops"}})
        req += request(4, "tools/call", {"name": app.TOOL["name"], "arguments": {"rows": SAMPLE}})
        req += request(5, "ping")
        out = io.BytesIO()
        app.serve(io.BytesIO(req), out)
        replies = [json.loads(line) for line in out.getvalue().splitlines()]
        self.assertEqual([r["id"] for r in replies], [None, None, 0, "list", 2, 3, 4, 5])
        self.assertEqual(replies[2]["result"]["protocolVersion"], "2025-06-18")
        self.assertEqual(len(replies[3]["result"]["tools"]), 1)
        self.assertEqual(replies[4]["error"]["code"], -32602)
        self.assertTrue(replies[5]["result"]["isError"])
        self.assertEqual(len(replies[6]["result"]["content"]), 2)
        self.assertEqual(replies[7]["result"], {})


if __name__ == "__main__":
    unittest.main()
