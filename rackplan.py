#!/usr/bin/env python3
"""Rack-Patchplan – kleiner lokaler Dienst für rackplan.html.

Start:  python3 rackplan.py            (öffnet den Browser, wenn eine grafische Sitzung da ist)
        python3 rackplan.py --no-browser --port 8765

Die Daten liegen in rackplan-data.json neben diesem Skript (lesbares JSON). Switch-Modelle stehen in
switches.json, eigene Modelle optional in switches.local.json. Vor der ersten
Änderung je Start wird die vorherige Fassung als rackplan-data.json.bak gesichert.
Der Dienst lauscht nur auf 127.0.0.1 und beendet sich von selbst, wenn kein Browser-Tab
mehr offen ist (oder mit Strg+C bzw. dem Knopf „Beenden“ in der Seite).
Nur Python-Standardbibliothek, keine Zusatzpakete.
"""
import argparse, json, os, re, shutil, sys, tempfile, threading, time, webbrowser
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.request import urlopen

HERE = os.path.dirname(os.path.abspath(__file__))
COLLECTIONS = ("rooms", "ports", "cables", "settings")
ID_RE = re.compile(r"^[A-Za-z0-9_.:\-]{1,80}$")
SIGNATURE = "rackplan-1"
IDLE_AFTER_BYE = 15      # s nach dem Schließen des letzten Tabs
IDLE_NO_PING = 300       # s ohne Lebenszeichen (Hintergrund-Tabs pingen gedrosselt)


class Store:
    def __init__(self, path):
        self.path = path
        self.lock = threading.Lock()
        self.backed_up = False
        self.rev = 0
        self.mtime = None
        self.data = self._load()

    def _stat(self):
        try:
            return os.stat(self.path).st_mtime_ns
        except OSError:
            return None

    def _load(self):
        self.rev += 1
        self.mtime = self._stat()
        if self.mtime is None:
            return {c: {} for c in COLLECTIONS}
        with open(self.path, encoding="utf-8") as f:
            d = json.load(f)
        for c in COLLECTIONS:
            d.setdefault(c, {})
        return d

    def _refresh(self):
        """Wurde die Datei von außen geändert (Editor, anderes Programm), neu einlesen statt sie zu überschreiben."""
        if self._stat() != self.mtime:
            self.data = self._load()
            return True
        return False

    def _save(self):
        if not self.backed_up and os.path.exists(self.path):
            shutil.copy2(self.path, self.path + ".bak")
            self.backed_up = True
        self.data["_format"] = SIGNATURE
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(self.path), prefix=".rackplan-", suffix=".tmp")
        try:
            try:
                os.chmod(tmp, os.stat(self.path).st_mode & 0o777 if os.path.exists(self.path) else 0o644)
            except OSError:
                pass
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=1, sort_keys=True)
                f.write("\n")
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.path)
            self.mtime = self._stat()
            self.rev += 1
        except BaseException:
            try: os.unlink(tmp)
            except OSError: pass
            raise

    def snapshot(self):
        with self.lock:
            self._refresh()
            return {"rev": self.rev, **{c: self.data[c] for c in COLLECTIONS}}

    def current_rev(self):
        with self.lock:
            self._refresh()
            return self.rev

    def _port_conflict(self, cid, cable):
        """Ein Kabel je Port: liefert eine Fehlermeldung oder None."""
        ends = [e for e in (cable.get("a"), cable.get("b")) if e and not str(e).startswith("ext:")]
        if len(ends) == 2 and ends[0] == ends[1]:
            return "Ein Kabel kann nicht zweimal am selben Port stecken."
        for other_id, other in self.data["cables"].items():
            if other_id == cid:
                continue
            for e in ends:
                if e in (other.get("a"), other.get("b")):
                    return f"Port {e} ist schon mit Kabel {other.get('nr', other_id)} belegt."
        return None

    def write(self, op, coll, doc_id, body):
        with self.lock:
            self._refresh()
            col = self.data[coll]
            if op == "delete":
                col.pop(doc_id, None)
            else:
                new = dict(body) if op == "set" else {**col.get(doc_id, {}), **body}
                if coll == "cables":
                    err = self._port_conflict(doc_id, new)
                    if err:
                        return err
                col[doc_id] = new
            self._save()
            return None


class Handler(BaseHTTPRequestHandler):
    server_version = "rackplan/1"

    def log_message(self, fmt, *args):
        if self.server.verbose:
            super().log_message(fmt, *args)

    # Schutz: nur localhost-Hosts (gegen DNS-Rebinding), Schreibzugriffe nur mit eigenem Header
    def _host_ok(self):
        host = (self.headers.get("Host") or "").split(":")[0]
        return host in ("127.0.0.1", "localhost")

    def _send(self, code, body=b"", ctype="application/json; charset=utf-8"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode()
        elif isinstance(body, str):
            body = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _route(self):
        parts = self.path.split("?")[0].strip("/").split("/")
        return parts

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, {"error": "host"})
        p = self._route()
        if p == [""] or p == ["index.html"]:
            with open(os.path.join(HERE, "rackplan.html"), "rb") as f:
                return self._send(200, f.read(), "text/html; charset=utf-8")
        if p == ["api", "data"]:
            self.server.touch()
            return self._send(200, self.server.store.snapshot())
        if p == ["api", "ping"]:
            return self._send(200, {"app": SIGNATURE, "rev": self.server.store.current_rev()})
        if p == ["api", "switches"]:
            return self._send(200, load_switches())
        return self._send(404, {"error": "not found"})

    def _write_allowed(self):
        return self._host_ok() and self.headers.get("X-Rackplan") == "1"

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > 1_000_000:
            raise ValueError("zu groß")
        raw = self.rfile.read(n) if n else b"{}"
        d = json.loads(raw.decode("utf-8"))
        if not isinstance(d, dict):
            raise ValueError("kein Objekt")
        return d

    def _doc(self, op):
        if not self._write_allowed():
            return self._send(403, {"error": "forbidden"})
        p = self._route()
        if len(p) != 3 or p[0] != "api" or p[1] not in COLLECTIONS or not ID_RE.match(p[2]):
            return self._send(404, {"error": "not found"})
        try:
            body = self._body() if op != "delete" else {}
        except (ValueError, UnicodeDecodeError) as e:
            return self._send(400, {"error": str(e)})
        try:
            err = self.server.store.write(op, p[1], p[2], body)
        except OSError as e:
            return self._send(500, {"error": f"Datei nicht schreibbar: {e}"})
        if err:
            return self._send(409, {"error": err})
        self.server.touch()
        return self._send(204)

    def do_PUT(self): self._doc("set")
    def do_PATCH(self): self._doc("update")
    def do_DELETE(self): self._doc("delete")

    def do_POST(self):
        p = self._route()
        if p == ["api", "bye"] and self._host_ok():      # sendBeacon beim Schließen des Tabs
            self.server.bye()
            return self._send(204)
        if not self._write_allowed():
            return self._send(403, {"error": "forbidden"})
        if p == ["api", "ping"]:
            self.server.touch()
            return self._send(200, {"app": SIGNATURE, "rev": self.server.store.current_rev()})
        if p == ["api", "quit"]:
            self._send(204)
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        return self._send(404, {"error": "not found"})


def load_switches():
    """Switch-Modelle aus switches.json (im Repo) und switches.local.json (eigene, optional).
    Gleiche Schlüssel in der lokalen Datei ersetzen die mitgelieferten."""
    models, errors = {}, []
    for name in ("switches.json", "switches.local.json"):
        path = os.path.join(HERE, name)
        if not os.path.exists(path):
            continue
        try:
            with open(path, encoding="utf-8") as f:
                d = json.load(f)
            m = d.get("models") if isinstance(d, dict) else None
            if not isinstance(m, dict):
                raise ValueError("Schlüssel \"models\" fehlt")
            models.update({k: v for k, v in m.items() if isinstance(v, dict) and ID_RE.match(k)})
        except (OSError, ValueError) as e:
            errors.append(f"{name}: {e}")
    return {"models": models, "errors": errors}


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, addr, store, verbose, idle):
        super().__init__(addr, Handler)
        self.store, self.verbose, self.idle = store, verbose, idle
        self.last = None          # letztes Lebenszeichen eines Tabs
        self.bye_at = None

    def touch(self):
        self.last = time.time(); self.bye_at = None

    def bye(self):
        self.bye_at = time.time()

    def watch(self):
        while True:
            time.sleep(5)
            if not self.idle or self.last is None:
                continue
            now = time.time()
            if (self.bye_at and now - self.bye_at > IDLE_AFTER_BYE and self.bye_at >= self.last) or now - self.last > IDLE_NO_PING:
                print("Kein Browser-Tab mehr offen – Dienst beendet.")
                self.shutdown()
                return


def has_gui():
    if sys.platform in ("darwin", "win32"):
        return True
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def already_running(port):
    try:
        with urlopen(f"http://127.0.0.1:{port}/api/ping", timeout=1) as r:
            return json.load(r).get("app") == SIGNATURE
    except Exception:
        return False


def main():
    ap = argparse.ArgumentParser(description="Rack-Patchplan lokal starten")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--data", default=os.path.join(HERE, "rackplan-data.json"), help="Datendatei (JSON)")
    ap.add_argument("--no-browser", action="store_true", help="Browser nicht öffnen")
    ap.add_argument("--keep", action="store_true", help="nicht automatisch beenden")
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args()
    try: sys.stdout.reconfigure(line_buffering=True)
    except Exception: pass

    open_browser = not a.no_browser and has_gui()
    if already_running(a.port):
        url = f"http://127.0.0.1:{a.port}/"
        print(f"Läuft bereits: {url}")
        if open_browser:
            webbrowser.open(url)
        return

    store = Store(os.path.abspath(a.data))
    srv = None
    for port in range(a.port, a.port + 20):
        try:
            srv = Server(("127.0.0.1", port), store, a.verbose, not a.keep)
            break
        except OSError:
            continue
    if not srv:
        sys.exit("Kein freier Port gefunden.")
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    print(f"Rack-Patchplan: {url}\nDaten: {store.path}\nBeenden mit Strg+C oder „Beenden“ in der Seite.")
    threading.Thread(target=srv.watch, daemon=True).start()
    if open_browser:
        threading.Timer(0.3, webbrowser.open, args=(url,)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print()
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
