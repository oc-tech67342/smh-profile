# -*- coding: utf-8 -*-
"""مشغّل البروفايل على Render — يفتح منفذ الصحة PORT ثم يشغّل app.py."""

import os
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
        return
    while True:
        time.sleep(600)
        try:
            urllib.request.urlopen(URL + "/", timeout=60).read()
        except Exception:
            pass


threading.Thread(target=serve, daemon=True).start()
threading.Thread(target=keep_alive, daemon=True).start()

with open("app.py", encoding="utf-8") as f:
    exec(f.read(), {"__name__": "__main__", "__file__": "app.py"})
