import json
import os
import socket
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

STATE = "/tmp/.testbox"
AUDIENCE = "xenoci-testbox"
SSHD = ("127.0.0.1", 22)


def state(name):
    with open(os.path.join(STATE, name)) as f:
        return f.read().strip()


API = state("api_url")
TESTBOX = state("testbox_id")
BASE = "%s/v1/testboxes/%s" % (API, urllib.parse.quote(TESTBOX))
token_lock = threading.Lock()
cached_token = [""]
cached_at = [0.0]
stop = threading.Event()


def oidc_token():
    with token_lock:
        if cached_token[0] and time.time() - cached_at[0] < 120:
            return cached_token[0]
        url = state("oidc_url")
        url += ("&" if "?" in url else "?") + "audience=" + AUDIENCE
        req = urllib.request.Request(url, headers={"authorization": "Bearer " + state("oidc_request_token")})
        with urllib.request.urlopen(req, timeout=20) as r:
            cached_token[0] = str(json.load(r)["value"])
        cached_at[0] = time.time()
        return cached_token[0]


def call(path, data=None, timeout=60, kind="application/octet-stream"):
    headers = {"authorization": "Bearer " + oidc_token()}
    if data is not None:
        headers["content-type"] = kind
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method="POST" if data is not None else "GET")
    return urllib.request.urlopen(req, timeout=timeout)


def post_json(path, payload, timeout=30):
    return call(path, json.dumps(payload).encode(), timeout, "application/json")


def phone_home(status, out):
    body = {"status": status, "working_directory": os.environ.get("GITHUB_WORKSPACE") or state("working_directory"),
            "adopted_run_id": os.environ.get("GITHUB_RUN_ID") or state("adopted_run_id")}
    try:
        with post_json("/phone-home", body) as r:
            data, code = r.read(), r.status
    except urllib.error.HTTPError as e:
        data, code = e.read(), e.code
    except Exception as e:
        data, code = str(e).encode(), 0
    if out:
        with open(out, "wb") as f:
            f.write(data)
    print("%03d" % code)


def pump(tid):
    try:
        sock = socket.create_connection(SSHD, 10)
    except OSError:
        try:
            call("/vm/tun/%s/close" % tid, b"", 10).read()
        except Exception:
            pass
        return
    sock.settimeout(None)
    done = threading.Event()

    def finish():
        if done.is_set():
            return
        done.set()
        try:
            sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            call("/vm/tun/%s/close" % tid, b"", 10).read()
        except Exception:
            pass

    def up():
        seq = 0
        try:
            while not done.is_set():
                b = sock.recv(128 * 1024)
                if not b:
                    break
                seq += 1
                for _ in range(600):
                    try:
                        call("/vm/tun/%s/up?seq=%d" % (tid, seq), b).read()
                        break
                    except urllib.error.HTTPError as e:
                        if e.code == 429:
                            time.sleep(min(5, int(e.headers.get("retry-after") or 1)) / 4)
                            continue
                        return
                    except OSError:
                        time.sleep(0.5)
                else:
                    return
        except OSError:
            pass
        finally:
            finish()

    def down():
        after, fails = 0, 0
        try:
            while not done.is_set():
                try:
                    r = call("/vm/tun/%s/down?after=%d" % (tid, after), None, 60)
                    body = r.read()
                    fails = 0
                except urllib.error.HTTPError:
                    return
                except OSError:
                    fails += 1
                    if fails > 20:
                        return
                    time.sleep(0.5)
                    continue
                if body:
                    sock.sendall(body)
                after = int(r.headers.get("x-box-seq") or after)
                if r.headers.get("x-box-eof"):
                    return
        except OSError:
            pass
        finally:
            finish()

    t = threading.Thread(target=up, daemon=True)
    t.start()
    down()
    t.join(5)


def heartbeat():
    while not stop.wait(30):
        try:
            with post_json("/heartbeat", {}, 10) as r:
                if json.load(r).get("stop"):
                    stop.set()
        except urllib.error.HTTPError as e:
            if e.code in (401, 404, 409):
                stop.set()
        except Exception:
            pass


def serve():
    threading.Thread(target=heartbeat, daemon=True).start()
    fails = 0
    while not stop.is_set():
        try:
            with call("/vm/tun", None, 60) as r:
                data = json.load(r)
            fails = 0
        except urllib.error.HTTPError as e:
            if e.code in (401, 404, 409):
                return
            fails += 1
            time.sleep(min(30, fails))
            continue
        except Exception:
            fails += 1
            time.sleep(min(30, fails))
            continue
        for tid in data.get("tunnels", []):
            threading.Thread(target=pump, args=(tid,), daemon=True).start()
        if data.get("stop"):
            stop.set()


if __name__ == "__main__":
    if sys.argv[1] == "phone-home":
        phone_home(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
    elif sys.argv[1] == "serve":
        serve()
