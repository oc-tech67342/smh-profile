# -*- coding: utf-8 -*-
"""مشغّل البروفايل على Render — منفذ صحة + مشرف يعيد تشغيل app.py تلقائياً."""

import os
import subprocess
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(os.environ.get("PORT", "10000"))
URL = (os.environ.get("RENDER_EXTERNAL_URL") or "").rstrip("/")


class Health(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(b"alive")

    def do_HEAD(self):
        self.do_GET()

    def log_message(self, *args):
        pass


def serve():
    ThreadingHTTPServer(("0.0.0.0", PORT), Health).serve_forever()


def keep_alive():
    if not URL:
        print("[wrapper] RENDER_EXTERNAL_URL not set", flush=True)
        return
    while True:
        time.sleep(240)
        try:
            urllib.request.urlopen(URL + "/", timeout=60).read()
            print("[wrapper] keep-alive ok", flush=True)
        except Exception as exc:
            print("[wrapper] keep-alive failed:", repr(exc)[:200], flush=True)


def supervise():
    while True:
        print("[wrapper] starting app.py", flush=True)
        started = time.time()
        try:
            code = subprocess.call([sys.executable, "-u", "app.py"])
        except Exception as exc:
            print("[wrapper] spawn error:", repr(exc)[:200], flush=True)
            code = -1
        alive_for = int(time.time() - started)
        print(f"[wrapper] app.py exited code={code} after {alive_for}s", flush=True)
        time.sleep(5)


threading.Thread(target=serve, daemon=True).start()
threading.Thread(target=keep_alive, daemon=True).start()
supervise()
