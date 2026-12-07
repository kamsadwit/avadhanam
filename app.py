#!/usr/bin/env python3
"""Windows: double-click start.bat     Linux: python3 app.py     Stop: Ctrl+C
Serves index.html to this computer only and saves everything in data.json beside this file."""
import json, os, shutil, subprocess, sys, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock

HERE = Path(__file__).resolve().parent
DATA = HERE / "data.json"
PORT = 8765
HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
URL = f"http://127.0.0.1:{PORT}/"
lock, latest = Lock(), {}


def load():
    try:
        return json.loads(DATA.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except ValueError:
        os.replace(DATA, DATA.with_suffix(".damaged"))   # keep it, do not overwrite
        print("data.json was damaged; kept as data.damaged")
        return {}


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, body=b"", kind="text/plain"):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get("Host") not in HOSTS:
            return self.reply(403)
        if self.path == "/":
            return self.reply(200, (HERE / "index.html").read_bytes(), "text/html; charset=utf-8")
        if self.path == "/data":
            with lock:
                return self.reply(200, json.dumps(load()).encode(), "application/json")
        self.reply(404)

    def do_POST(self):
        # JSON-only requests from our own address: other websites cannot write here
        if (self.path != "/data" or self.headers.get("Host") not in HOSTS
                or self.headers.get("Content-Type") != "application/json"):
            return self.reply(403)
        try:
            msg = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            key, value, seq = msg["key"], msg["value"], int(msg["seq"])
        except (ValueError, KeyError, TypeError):
            return self.reply(400)
        with lock:
            if seq > latest.get(key, 0):          # ignore a late, older save
                latest[key] = seq
                data = load()
                if value is None:
                    data.pop(key, None)
                else:
                    data[key] = value
                tmp = DATA.with_suffix(".tmp")
                tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
                os.replace(tmp, DATA)             # never leaves a half-written file
        self.reply(204)

    def log_message(self, *args):
        pass


def find_browser():
    if os.name == "nt":                           # Windows does not list browsers on PATH
        roots = [os.environ.get(v) for v in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
        for sub in (r"Google\Chrome\Application\chrome.exe", r"Microsoft\Edge\Application\msedge.exe"):
            for root in filter(None, roots):
                path = os.path.join(root, sub)
                if os.path.isfile(path):
                    return path
        return None
    names = ("google-chrome", "chromium", "chromium-browser", "brave-browser", "microsoft-edge")
    return next(filter(None, map(shutil.which, names)), None)


def open_window():
    if "--no-browser" in sys.argv:
        return
    browser = find_browser()
    if browser:                                   # its own window, without tabs or address bar
        subprocess.Popen([browser, f"--app={URL}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        webbrowser.open(URL)


class Server(ThreadingHTTPServer):
    allow_reuse_address = os.name != "nt"         # on Windows this would allow two copies at once


if __name__ == "__main__":
    try:
        server = Server(("127.0.0.1", PORT), Handler)
    except OSError:
        sys.exit(f"Port {PORT} is busy. Is the app already running? Open {URL}")
    print(f"Running at {URL}\nSaving to {DATA}\nKeep this terminal open. Press Ctrl+C to stop.")
    open_window()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
