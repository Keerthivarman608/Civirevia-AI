"""Start a localhost-only officer desk, supervisor console and receipt tracker."""
import argparse
import hmac
import json
import os
import secrets
import sqlite3
import threading
import time
import webbrowser
from http.cookies import SimpleCookie, CookieError
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from civirevia.config import ROOT, DEPTS
from civirevia.model import Model
from civirevia.store import Store, Conflict, IntegrityError, NEXT

FILES = {"/": ("index.html", "text/html"), "/desk.js": ("desk.js", "text/javascript"),
         "/desk.css": ("desk.css", "text/css")}


class Sessions:
    def __init__(self):
        self.keys = {r: secrets.token_urlsafe(12) for r in ["Officer","Supervisor"]}
        self.live = {}
        self.failures = []
        self.lock = threading.Lock()

    def login(self, code):
        if not isinstance(code, str) or not code.isascii():
            raise PermissionError("Invalid access code.")
        with self.lock:
            stamp = time.monotonic()
            self.failures = [t for t in self.failures if stamp - t < 60]
            if len(self.failures) >= 10:
                raise PermissionError("Too many attempts. Wait one minute.")
            for name, value in self.keys.items():
                if hmac.compare_digest(code, value):
                    sid = secrets.token_urlsafe(32)
                    self.live[sid] = (name, stamp+3600)
                    return sid, name
            self.failures.append(stamp)
            raise PermissionError("Check the access code in this server’s terminal.")

    def role(self, sid):
        with self.lock:
            name, expiry = self.live.get(sid, (None, 0))
            if time.monotonic() >= expiry:
                self.live.pop(sid, None)
                return None
            return name


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def host(self):
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

    def send(self, result, code=200, mime="application/json", cookie=None):
        content = result if isinstance(result, bytes) else json.dumps(result,ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type",mime+"; charset=utf-8")
        self.send_header("Content-Length",str(len(content)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Content-Security-Policy","default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        if cookie is not None:
            self.send_header("Set-Cookie",f"{self.server.cookie}={cookie}; HttpOnly; Path=/; SameSite=Strict; Max-Age={3600 if cookie else 0}")
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        if self.path not in FILES or not self.host():
            return self.send({"error":"Unknown page."},404)
        name, mime = FILES[self.path]
        self.send((ROOT/"web"/name).read_bytes(),mime=mime)

    def do_POST(self):
        if not self.host() or self.headers.get("Origin") != "http://"+self.headers["Host"]:
            return self.send({"error":"Open this desk from the local startup link."},403)
        try:
            size = int(self.headers.get("Content-Length","0"))
            if self.headers.get_content_type() != "application/json" or not 0 < size <= 24000:
                raise ValueError("Use a smaller request in JSON format.")
            body = json.loads(self.rfile.read(size))
            if not isinstance(body,dict):
                raise ValueError("Invalid input.")
            action = self.path.removeprefix("/api/")
            sessions, store = self.server.sessions, self.server.store
            cookies = SimpleCookie(self.headers.get("Cookie",""))
            sid = cookies[self.server.cookie].value if self.server.cookie in cookies else ""
            role = sessions.role(sid)
            if action == "login":
                key, name = sessions.login(body.get("code"))
                with sessions.lock:
                    sessions.live.pop(sid,None)
                return self.send({"role":name},cookie=key)
            if action == "logout":
                with sessions.lock:
                    sessions.live.pop(sid,None)
                return self.send({},cookie="")
            if action == "track":
                return self.send(store.track(body.get("receipt")))
            if action == "session":
                return self.send({"role":role, "departments":DEPTS})
            if role is None:
                return self.send({"error":"Sign in with the current local access code."},401)
            if action in ("submit","decide","progress"):
                return self.send(store.write(role,action,body))
            reports, journal = store.snapshot()
            if action == "register":
                rows = []
                for r in reports.values():
                    item = {k:r.get(k) for k in ("id","reported_at","text","landmark","ward","priority",
                                               "department","status","link","relation","rev")}
                    item["updated"] = r["timeline"][-1]["at"]
                    rows.append(item)
                return self.send(dict(rows=rows[::-1], audit=journal))
            if action == "detail":
                row = reports.get(str(body.get("id")))
                if not row:
                    return self.send({"error":"Unknown report."},404)
                return self.send(dict(row=row, transitions=NEXT.get(row["status"],[])))
            if action == "inspect":
                return self.send(store.insight(reports,body))
            if action == "metrics":
                return self.send(json.loads((ROOT/"models"/"metrics.json").read_text(encoding="utf8")))
            return self.send({"error":"Unknown operation."},404)
        except PermissionError as exc:
            self.send({"error":str(exc)},403)
        except Conflict as exc:
            self.send({"error":str(exc)},409)
        except IntegrityError as exc:
            self.send({"error":str(exc)},503)
        except (ValueError,TypeError,CookieError,RecursionError) as exc:
            self.send({"error":str(exc) if type(exc) is ValueError else "Invalid input."},400)
        except (OSError,sqlite3.Error):
            self.send({"error":"Local storage unavailable. Check the database and model files."},503)


def serve(directory, port):
    store = Store(directory, Model())
    server = ThreadingHTTPServer(("127.0.0.1",port),Handler)
    server.cookie = "cv_"+str(server.server_port)
    server.sessions = Sessions()
    server.store = store
    return server


if __name__ == "__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--no-browser",action="store_true")
    ap.add_argument("--port",type=int,default=8502)
    args=ap.parse_args()
    location=os.getenv("CIVI_HOME", ROOT / "local")
    try:
        server=serve(location,args.port)
    except OSError as error:
        import errno
        if error.errno != errno.EADDRINUSE:
            raise
        server=serve(location,0)
    url=f"http://127.0.0.1:{server.server_port}/"
    print("Civirevia |",url)
    for role, code in server.sessions.keys.items():
        print(role, "code", code)
    print("Codes rotate on restart. Use fictional reports only. Stop with Ctrl+C.",flush=True)
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
