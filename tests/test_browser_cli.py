"""Unit and live headless Chrome CDP integration tests for scripts/browser.py."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from urllib.request import urlopen

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = REPO_ROOT / "scripts" / "browser.py"
sys.path.insert(0, str(REPO_ROOT / "scripts"))
import browser as browser_cli  # noqa: E402


def find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


FIXTURE_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Browser Automation Test Fixture</title>
  <style>
    body { font-family: sans-serif; padding: 20px; }
    .box { width: 120px; height: 40px; background: #2563eb; color: #fff; padding: 8px; }
  </style>
</head>
<body>
  <main>
    <h1>Fixture Heading</h1>
    <label for="username">Username</label>
    <input id="username" type="text" placeholder="Enter name" />

    <label for="plan">Plan</label>
    <select id="plan">
      <option value="free">Free</option>
      <option value="pro">Pro</option>
    </select>

    <button id="submit-btn" type="button">Submit</button>
    <div id="output">idle</div>
    <img src="/missing.png" />
    <a id="next-link" href="/page2">Go Page 2</a>
  </main>
  <script>
    console.log("fixture-loaded");
    document.getElementById("submit-btn").addEventListener("click", () => {
      const name = document.getElementById("username").value;
      const plan = document.getElementById("plan").value;
      document.getElementById("output").textContent = `saved:${name}:${plan}`;
    });
  </script>
</body>
</html>
"""

PAGE2_HTML = """<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8" /><title>Fixture Page 2</title></head>
<body><main><h1>Page Two</h1><p>Reached second page.</p></main></body>
</html>
"""


class FixtureHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/":
            body = FIXTURE_HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/page2":
            body = PAGE2_HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        return


class TestBrowserCLIUnit(unittest.TestCase):
    def test_resolve_cdp_candidates_adds_ipv4_fallback(self):
        cands = browser_cli.resolve_cdp_candidates("http://localhost:9222")
        self.assertEqual(cands, ["http://localhost:9222", "http://127.0.0.1:9222"])

    def test_resolve_cdp_candidates_keeps_ip_single(self):
        cands = browser_cli.resolve_cdp_candidates("http://127.0.0.1:9333")
        self.assertEqual(cands, ["http://127.0.0.1:9333"])

    def test_parser_backward_compatible_commands(self):
        parser = browser_cli.build_parser()
        args = parser.parse_args(["click", "120", "340"])
        self.assertEqual(args.command, "click")
        self.assertEqual(args.coords, [120.0, 340.0])

        args_ref = parser.parse_args(["click", "--ref", "e2", "--double"])
        self.assertEqual(args_ref.ref, "e2")
        self.assertTrue(args_ref.double)

        args_ss = parser.parse_args(["screenshot", "https://example.com", "-o", "out.png", "--full"])
        self.assertEqual(args_ss.url, "https://example.com")
        self.assertEqual(args_ss.output, "out.png")
        self.assertTrue(args_ss.full)

        args_emu = parser.parse_args(
            ["emulate", "--preset", "mobile", "--network", "slow-3g", "--cpu", "4", "--color-scheme", "dark"]
        )
        self.assertEqual(args_emu.preset, "mobile")
        self.assertEqual(args_emu.network, "slow-3g")
        self.assertEqual(args_emu.cpu, 4.0)
        self.assertEqual(args_emu.color_scheme, "dark")


def _chrome_binary() -> str | None:
    for name in ("google-chrome", "chromium", "chromium-browser"):
        found = shutil.which(name)
        if found:
            return found
    return None


def _has_playwright() -> bool:
    try:
        import playwright  # noqa: F401
        return True
    except ImportError:
        return False


@unittest.skipUnless(
    _chrome_binary() and _has_playwright(),
    "Requires local Google Chrome/Chromium and playwright installed",
)
class TestBrowserCLILiveCDP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.http_port = find_free_port()
        cls.server = HTTPServer(("127.0.0.1", cls.http_port), FixtureHandler)
        cls.server_thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.server_thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.http_port}"

        cls.cdp_port = find_free_port()
        cls.cdp_url = f"http://127.0.0.1:{cls.cdp_port}"
        cls.user_data_dir = tempfile.mkdtemp(prefix="ba_chrome_test_")
        chrome_bin = _chrome_binary()
        assert chrome_bin is not None
        cls.chrome_proc = subprocess.Popen(
            [
                chrome_bin,
                "--headless=new",
                "--no-sandbox",
                "--disable-gpu",
                "--disable-dev-shm-usage",
                f"--remote-debugging-port={cls.cdp_port}",
                f"--user-data-dir={cls.user_data_dir}",
                "about:blank",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        # Wait until CDP endpoint responds
        deadline = time.time() + 15
        ready = False
        while time.time() < deadline:
            try:
                with urlopen(f"{cls.cdp_url}/json/version", timeout=1) as resp:
                    if resp.status == 200:
                        ready = True
                        break
            except Exception:
                time.sleep(0.2)
        if not ready:
            cls.tearDownClass()
            raise RuntimeError("Headless Chrome CDP did not become ready in time")

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "chrome_proc") and cls.chrome_proc.poll() is None:
            cls.chrome_proc.terminate()
            try:
                cls.chrome_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                cls.chrome_proc.kill()
        if hasattr(cls, "server"):
            cls.server.shutdown()
            cls.server.server_close()
        if hasattr(cls, "user_data_dir") and os.path.exists(cls.user_data_dir):
            shutil.rmtree(cls.user_data_dir, ignore_errors=True)

    def run_cli(self, *args: str, expect_ok: bool = True) -> subprocess.CompletedProcess[str]:
        cmd = [sys.executable, str(SCRIPT_PATH), "--cdp", self.cdp_url, *args]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if expect_ok and proc.returncode != 0:
            self.fail(
                f"CLI failed ({proc.returncode}): {' '.join(args)}\nSTDOUT: {proc.stdout}\nSTDERR: {proc.stderr}"
            )
        return proc

    def test_end_to_end_workflow(self):
        # 1. Status & Navigate
        status = json.loads(self.run_cli("status").stdout)
        self.assertEqual(status["status"], "connected")

        nav = json.loads(self.run_cli("navigate", self.base_url + "/").stdout)
        self.assertEqual(nav["title"], "Browser Automation Test Fixture")

        # 2. Snapshot & Ref-based Interaction (fill, select, click)
        snap = json.loads(self.run_cli("snapshot", "--interactive", "--format", "json").stdout)
        refs_by_role = {(e["role"], e["name"]): e["ref"] for e in snap["elements"]}
        self.assertIn(("textbox", "Username"), refs_by_role)
        self.assertIn(("combobox", "Plan"), refs_by_role)
        self.assertIn(("button", "Submit"), refs_by_role)

        self.run_cli("fill", "Antigravity", "--ref", refs_by_role[("textbox", "Username")])
        self.run_cli("select", "pro", "--ref", refs_by_role[("combobox", "Plan")])
        self.run_cli("click", "--ref", refs_by_role[("button", "Submit")])

        out_text = self.run_cli("text", "--selector", "#output").stdout.strip()
        self.assertEqual(out_text, "saved:Antigravity:pro")

        # 3. Lock overlay + clean screenshot + Stop takeover detection (exit code 2)
        lock_res = json.loads(self.run_cli("lock", "--block-input", "--label", "QA Run").stdout)
        self.assertTrue(lock_res["block_input"])

        with tempfile.TemporaryDirectory() as tmpdir:
            shot_path = os.path.join(tmpdir, "shot.png")
            ss_res = json.loads(self.run_cli("screenshot", "-o", shot_path).stdout)
            self.assertTrue(os.path.exists(ss_res["path"]))
            self.assertGreater(os.path.getsize(ss_res["path"]), 100)

            elem_shot = os.path.join(tmpdir, "btn.png")
            self.run_cli("screenshot", "--selector", "#submit-btn", "-o", elem_shot)
            self.assertTrue(os.path.exists(elem_shot))

        # Programmatic click still works while --block-input shield is active
        self.run_cli("fill", "ShieldOK", "--selector", "#username")
        self.run_cli("click", "--selector", "#submit-btn")
        self.assertEqual(self.run_cli("text", "--selector", "#output").stdout.strip(), "saved:ShieldOK:pro")

        # Simulate user clicking Stop button -> next interaction must abort cleanly with exit code 2
        self.run_cli("eval", "document.getElementById('__ba_stop_btn').click()")
        stopped_proc = self.run_cli("click", "--selector", "#submit-btn", expect_ok=False)
        self.assertEqual(stopped_proc.returncode, 2)
        self.assertEqual(json.loads(stopped_proc.stdout)["status"], "stopped_by_user")
        self.run_cli("unlock")

        # 4. Network & Console: default non-reloading preserves DOM state; --reload captures initial load
        self.run_cli("fill", "KeepState", "--selector", "#username")
        net_live = json.loads(self.run_cli("network", "--wait", "200").stdout)
        self.assertEqual(net_live["status"], "ok")
        self.assertEqual(
            json.loads(self.run_cli("eval", "document.getElementById('username').value").stdout)["result"],
            "KeepState",
        )

        net = json.loads(self.run_cli("network", "--reload", "--failed", "--wait", "500").stdout)
        self.assertGreaterEqual(net["failed_http_count"], 1)
        self.assertTrue(any("missing.png" in r["url"] for r in net["requests"]))

        con = json.loads(self.run_cli("console", "--reload", "--wait", "500").stdout)
        self.assertTrue(any("fixture-loaded" in entry["text"] for entry in con["logs"]))

        # Navigation history (click link -> back -> forward) & hover/wait
        self.run_cli("hover", "--selector", "#next-link")
        self.run_cli("click", "--selector", "#next-link")
        self.run_cli("wait", "--text", "Page Two")
        back_res = json.loads(self.run_cli("back").stdout)
        self.assertEqual(back_res["title"], "Browser Automation Test Fixture")
        fwd_res = json.loads(self.run_cli("forward").stdout)
        self.assertEqual(fwd_res["title"], "Fixture Page 2")
        self.run_cli("back")

        perf = json.loads(self.run_cli("perf").stdout)
        self.assertEqual(perf["status"], "ok")
        self.assertIsNotNone(perf["navigation"])

        a11y = json.loads(self.run_cli("a11y").stdout)
        self.assertTrue(any(issue["rule"] == "image-alt" for issue in a11y["issues"]))

        emu = json.loads(
            self.run_cli("emulate", "--preset", "mobile", "--network", "slow-3g", "--color-scheme", "dark").stdout
        )
        self.assertEqual(emu["applied"]["preset"], "mobile")
        self.run_cli("emulate", "--reset")

        # 5. Tabs + Batch execution
        tabs_before = json.loads(self.run_cli("tabs", "list").stdout)
        new_tab = json.loads(self.run_cli("tabs", "new", "--url", self.base_url + "/page2").stdout)
        self.assertEqual(new_tab["title"], "Fixture Page 2")
        tabs_after = json.loads(self.run_cli("tabs", "list").stdout)
        self.assertEqual(tabs_after["count"], tabs_before["count"] + 1)

        batch_steps = json.dumps(
            [
                {"action": "navigate", "url": self.base_url + "/"},
                {"action": "eval", "expression": "Boolean(document.getElementById('__browser_automation_overlay'))"},
                {"action": "fill", "selector": "#username", "value": "BatchUser"},
                {"action": "click", "selector": "#submit-btn"},
                {"action": "eval", "expression": "document.getElementById('output').textContent"},
            ]
        )
        batch_res = json.loads(self.run_cli("batch", "--json", batch_steps, "--lock").stdout)
        self.assertEqual(batch_res["status"], "ok")
        self.assertEqual(batch_res["completed_steps"], 5)
        self.assertTrue(batch_res["results"][1]["result"]["result"])
        self.assertEqual(batch_res["results"][4]["result"]["result"], "saved:BatchUser:free")

        # 6. Record frame sequence + manifest
        with tempfile.TemporaryDirectory() as rec_dir:
            rec_res = json.loads(
                self.run_cli("record", "--duration", "0.8", "--fps", "2", "--output-dir", rec_dir).stdout
            )
            self.assertEqual(rec_res["status"], "ok")
            self.assertGreaterEqual(rec_res["frame_count"], 1)
            self.assertTrue(os.path.exists(rec_res["manifest"]))

        # Close the extra tab cleanly
        self.run_cli("tabs", "close", "--index", str(new_tab["index"]))


if __name__ == "__main__":
    unittest.main()
