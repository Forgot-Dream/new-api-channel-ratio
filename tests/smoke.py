#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Exercise actual selection, upstream failure, retries and wallet settlement on loopback."""
import json
import os
from pathlib import Path
import secrets
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib import request, error


def check(condition, description):
    if not condition:
        raise RuntimeError(description)


class Upstream(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        label = self.headers["Authorization"].split()[-1]
        self.server.calls.append(label)
        with sqlite3.connect(self.server.dbfile) as connection:
            current = connection.execute("SELECT quota FROM users WHERE id=?", (self.server.uid,)).fetchone()[0]
        self.server.holds.append(self.server.start - current)
        if label in self.server.fail:
            code = 503
            result = {"error": {"message": "simulated upstream failure", "type": "server_error"}}
        else:
            code = 200
            usage = {"prompt_tokens": 1000, "completion_tokens": 0, "total_tokens": 1000}
            result = {
                "id": "chatcmpl-local", "object": "chat.completion",
                "created": int(time.time()), "model": body["model"], "usage": usage,
                "choices": [{"index": 0, "finish_reason": "stop",
                             "message": {"role": "assistant", "content": "ok"}}],
            }
        raw = json.dumps(result).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


def test(api, db, mock):
    headers = {"Content-Type": "application/json", "Origin": api}
    opener = request.build_opener(request.ProxyHandler({}))

    def call(method, path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = request.Request(api + path, data=data, headers=headers, method=method)
        try:
            with opener.open(req, timeout=12) as res:
                obj = json.load(res)
        except error.HTTPError as exc:
            raise RuntimeError(f"{path} HTTP {exc.code}") from None
        if path.startswith("/api/"):
            if not obj.get("success") and path == "/api/option/":
                if body["key"] != "ChannelGroupRatio":
                    print("Option error", body["key"], obj.get("message"))
            check(obj.get("success"), f"{path} was not accepted")
            return obj.get("data")
        return obj

    for _ in range(120):
        try:
            call("GET", "/api/status")
            break
        except error.URLError:
            time.sleep(0.25)
    else:
        raise RuntimeError("test server did not start")

    password = secrets.token_hex(16) + "Az9"
    login = {"username": "localadmin", "password": password}
    call("POST", "/api/setup", {**login, "confirmPassword": password, "SelfUseModeEnabled": True})
    me = call("POST", "/api/user/login", login)
    mock.uid = me["user"]["id"]
    headers.update({"Authorization": "Bearer " + me["access_token"], "New-Api-User": str(me["user"]["id"])})
    def saved_rules():
        values = call("GET", "/api/option/")
        return json.loads(next(row["value"] for row in values if row["key"] == "ChannelGroupRatio"))

    check(saved_rules() == {"default": {"1": 0.5}}, "initial environment not visible")
    call("PUT", "/api/option/", {"key": "ChannelGroupRatio", "value": "{}"})
    check(saved_rules() == {}, "unable to clear environment rules")
    rules = {"default": {"1": 0.13, "2": 0.16}}
    call("PUT", "/api/option/", {"key": "ChannelGroupRatio", "value": json.dumps(rules)})
    for invalid in ['{"default":{"1":0}}', '{"default":{"1":1,"1":2}}', 'null', '']:
        try:
            call("PUT", "/api/option/", {"key": "ChannelGroupRatio", "value": invalid})
        except RuntimeError:
            pass
        else:
            raise RuntimeError("invalid online rule was accepted")
    check(saved_rules() == rules, "invalid edit overwrote live rules")
    row = db.execute("SELECT value FROM options WHERE key='ChannelGroupRatio'").fetchone()
    check(row and json.loads(row[0]) == rules, "rules not persisted")
    print("PASS initial settings, delete, validation and persisted changes")
    for key, value in [
        ("GroupRatio", {"default": 0.3}),
        ("ModelRatio", {"local-legacy": 1, "local-tiered": 1}),
        ("billing_setting.billing_expr", {"local-tiered": 'tier("base",p * 2)'}),
        ("billing_setting.billing_mode", {"local-tiered": "tiered_expr"}),
        ("RetryTimes", 2),
        ("quota_setting.trust_quota_usd", 0),
    ]:
        call("PUT", "/api/option/", {"key": key, "value": json.dumps(value)})
    for number, label in enumerate(("first", "second", "third"), 1):
        channel = {
            "name": label, "key": label, "type": 1, "group": "default",
            "models": "local-legacy,local-tiered", "priority": 40 - number * 10,
            "weight": 100, "base_url": f"http://127.0.0.1:{mock.server_port}",
            "status": 1, "auto_ban": 0, "setting": "{}", "settings": "{}",
        }
        call("POST", "/api/channel/", {"mode": "single", "channel": channel})
    call("POST", "/api/token/", {"group": "default", "name": "smoke",
                                    "unlimited_quota": True, "expired_time": -1})
    tid = call("GET", "/api/token/")["items"][0]["id"]
    token = call("POST", f"/api/token/{tid}/key", {})["key"]
    admin = headers.copy()
    headers["Authorization"] = "Bearer sk-" + token.removeprefix("sk-")

    def quota():
        return db.execute("SELECT quota FROM users WHERE id = ?", (me["user"]["id"],)).fetchone()[0]

    client = headers.copy()
    for model in ("local-legacy", "local-tiered"):
        headers.update(admin)
        call("PUT", "/api/option/", {"key": "GroupRatio", "value": '{"default":0.3}'})
        headers.update(client)
        for idx, rate in [(1, 0.13), (2, 0.16), (3, 0.30), (3, 0.10)]:
            if rate == 0.10:
                headers.update(admin)
                call("PUT", "/api/option/", {"key": "GroupRatio", "value": '{"default":0.1}'})
                headers.update(client)
            mock.calls = []
            expected = ["first", "second", "third"][:idx]
            mock.fail = set(expected[:-1])
            start = mock.start = quota()
            mock.holds = []
            last_log = db.execute("SELECT coalesce(max(id),0) FROM logs").fetchone()[0]
            result = call("POST", "/v1/chat/completions", {
                "model": model, "messages": [{"role": "user", "content": "hello " * 160}],
            })
            check(result["choices"][0]["message"]["content"] == "ok", "bad response")
            check(mock.holds[0] > 0 and mock.holds == sorted(mock.holds), f"bad holds: {mock.holds}")
            if idx >= 2:
                check(mock.holds[1] > mock.holds[0], f"no top-up: {mock.holds}")
            if rate == 0.10:
                check(mock.holds[2] == mock.holds[1], f"early refund: {mock.holds}")
            check(mock.calls == expected, f"wrong attempt order: {mock.calls}")
            for _ in range(100):
                row = db.execute("SELECT channel_id, quota, other FROM logs WHERE type=2 AND id>?", (last_log,)).fetchone()
                if row:
                    break
                time.sleep(0.05)
            check(row and row[0] == idx, f"wrong log channel: {idx}")
            fields = json.loads(row[2])
            check(fields["group_ratio"] == rate, f"unexpected log rate {fields['group_ratio']}")
            check((fields.get("billing_mode") == "tiered_expr") == (model == "local-tiered"), "wrong pricing mode")
            charged = start - quota()
            check(row[1] == charged == int(1000 * rate), f"wrong cost (wallet {charged}, log {row[1]})")
            print(f"PASS {model} / {mock.calls} / rate {rate} / held {mock.holds} / charge {charged}")

        mock.calls = []
        mock.fail = {"first", "second", "third"}
        start = mock.start = quota()
        mock.holds = []
        try:
            call("POST", "/v1/chat/completions", {
                "model": model, "messages": [{"role": "user", "content": "hello " * 160}],
            })
        except RuntimeError as exc:
            check("HTTP 5" in str(exc), str(exc))
        else:
            raise RuntimeError("failed upstream unexpectedly succeeded")
        check(mock.calls == ["first", "second", "third"], "retry sequence changed")
        for _ in range(120):
            if quota() == start:
                break
            time.sleep(0.05)
        check(quota() == start, "failed request left a debit")
        print(f"PASS {model} / failed all attempts / no debit")


def main(binary):
    with tempfile.TemporaryDirectory() as directory, ThreadingHTTPServer(("127.0.0.1", 0), Upstream) as mock:
        threading.Thread(target=mock.serve_forever, daemon=True).start()
        dbfile = Path(directory) / "smoke.db"
        mock.dbfile = dbfile
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        env = {
            "PATH": os.environ["PATH"], "HOME": directory, "SQLITE_PATH": str(dbfile),
            "HOST": "127.0.0.1", "PORT": str(port), "GIN_MODE": "release",
            "NEW_API_CHANNEL_RATIOS": '{"default":{"1":0.5}}',
            "MEMORY_CACHE_ENABLED": "false", "BATCH_UPDATE_ENABLED": "false",
        }
        proc = subprocess.Popen([binary, "--log-dir", directory], cwd=directory, env=env,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            with sqlite3.connect(dbfile) as db:
                test(f"http://127.0.0.1:{port}", db, mock)
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            mock.shutdown()


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(strict=True))
