"""Local booth: durable sessions, safe galleries and a polling JPEG importer."""
import csv
import hashlib
import io
import ipaddress
import logging
import re
import secrets
import shutil
import sqlite3
import threading
import time
import tomllib
import uuid
import zipfile
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

import qrcode
from flask import Flask, abort, jsonify, redirect, render_template, request, send_file, url_for
from branding import render

ROOT = Path(__file__).resolve().parent
LOG = logging.getLogger(__name__)
TEAM_RE = re.compile(r"[A-Z0-9][A-Z0-9_-]{0,39}")
KINDS = ("clean.jpg", "social.jpg", "story.jpg", "hacker-id.jpg")


def config(path=ROOT / "config.toml"):
    path = Path(path).resolve()
    defaults = tomllib.loads((ROOT / "config.example.toml").read_text(encoding="utf-8"))
    if path.exists():
        defaults.update(tomllib.loads(path.read_text(encoding="utf-8")))
    for key in ("inbox", "data", "assets", "backup"):
        defaults[key] = (path.parent / defaults[key]).resolve()
    for key in ("public_url", "display_url"):
        if not defaults[key]:
            defaults[key] = defaults["public_url"] if defaults["public_url"].startswith("http://") else f"http://127.0.0.1:{defaults['port']}"
        url = urlsplit(defaults[key])
        if url.scheme not in ("http", "https") or not url.hostname or url.path not in ("", "/") or url.query or url.fragment or url.username:
            raise ValueError(f"{key} must be an HTTP(S) origin")
        if key == "display_url" and (url.scheme != "http" or url.port != defaults["port"]):
            raise ValueError("display_url must be the local HTTP origin on port")
        defaults[key] = defaults[key].rstrip("/")
    if defaults["gallery_port"] == defaults["port"]:
        raise ValueError("gallery_port must differ from port")
    if defaults["backup_interval"] <= 0:
        raise ValueError("backup_interval must be positive")
    for key in ("data", "inbox", "assets"):
        b, d = defaults["backup"], defaults[key]
        if b == d or b in d.parents or d in b.parents:
            raise ValueError("Backup must be separate from data, inbox and assets")
    if defaults["poll_seconds"] <= 0 or defaults["stable_seconds"] < 0:
        raise ValueError("Invalid polling settings")
    if any(defaults["inbox"] == defaults[k] or defaults["inbox"] in defaults[k].parents
           or defaults[k] in defaults["inbox"].parents for k in ("data", "assets")):
        raise ValueError("Keep inbox, data and assets in separate folders")
    defaults["public_url"] = defaults["public_url"].rstrip("/")
    return defaults


class Booth:
    def __init__(self, cfg):
        self.cfg = cfg
        self.inbox, self.data = cfg["inbox"], cfg["data"]
        self.inbox.mkdir(parents=True, exist_ok=True)
        self.data.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.seen = {}
        self.error = ""
        self.backup_status = "Waiting for first backup"
        with self.db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS teams (
                id TEXT PRIMARY KEY, name TEXT NOT NULL, token TEXT UNIQUE NOT NULL);
            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT, team TEXT NOT NULL REFERENCES teams(id),
                label TEXT NOT NULL, expected INTEGER NOT NULL, card INTEGER NOT NULL,
                state TEXT NOT NULL CHECK(state IN ('active','finished')),
                started REAL NOT NULL);
            CREATE UNIQUE INDEX IF NOT EXISTS one_active ON sessions(state) WHERE state='active';
            CREATE TABLE IF NOT EXISTS shots (
                id TEXT PRIMARY KEY, session INTEGER NOT NULL REFERENCES sessions(id),
                digest TEXT UNIQUE NOT NULL, filename TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            """)
            db.execute("INSERT OR IGNORE INTO settings VALUES ('display', ?)", (secrets.token_urlsafe(24),))
            self.display_token = db.execute("SELECT value FROM settings WHERE key='display'").fetchone()[0]

    @contextmanager
    def db(self):
        db = sqlite3.connect(self.data / "booth.sqlite3", timeout=15)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def pending(self):
        return sorted(p for p in self.inbox.iterdir()
                      if p.is_file() and not p.is_symlink() and p.suffix.lower() in (".jpg", ".jpeg"))

    def active(self, db):
        return db.execute("""SELECT s.*,t.name,t.token,
            (SELECT count(*) FROM shots WHERE session=s.id) AS count
            FROM sessions s JOIN teams t ON t.id=s.team WHERE state='active'""").fetchone()

    def import_teams(self, text):
        reader = csv.DictReader(io.StringIO(text))
        if not reader.fieldnames or not {"team_id", "team_name"}.issubset(reader.fieldnames):
            raise ValueError("CSV needs team_id,team_name columns")
        rows = {}
        for line, row in enumerate(reader, 2):
            team = (row.get("team_id") or "").strip().upper()
            name = (row.get("team_name") or "").strip()
            if not TEAM_RE.fullmatch(team) or not name or len(name) > 80:
                raise ValueError(f"Invalid team on CSV row {line}")
            if team in rows and rows[team] != name:
                raise ValueError(f"Conflicting names for {team}")
            rows[team] = name
            if len(rows) > 5000:
                raise ValueError("Maximum 5000 teams per import")
        with self.lock, self.db() as db:
            added = 0
            for team, name in rows.items():
                existing = db.execute("SELECT name FROM teams WHERE id=?", (team,)).fetchone()
                if existing and existing["name"] != name:
                    raise ValueError(f"Conflicting existing team {team}; import rolled back")
                if not existing:
                    db.execute("INSERT INTO teams VALUES (?,?,?)", (team, name, secrets.token_urlsafe(24)))
                    added += 1
            return added

    def lookup(self, payload):
        payload = payload.strip().upper().removeprefix("PBOOTH:")
        if not TEAM_RE.fullmatch(payload):
            return None
        with self.db() as db:
            row = db.execute("SELECT id,name FROM teams WHERE id=?", (payload,)).fetchone()
            return dict(row) if row else None

    def backup(self):
        """Incremental immutable photo copies + atomic SQLite snapshot."""
        with self.lock:
            target = self.cfg["backup"]
            try:
                target.mkdir(parents=True, exist_ok=True)
                for category in ("photos", "exports", "duplicates"):
                    source = self.data / category
                    if not source.exists():
                        continue
                    for path in source.rglob("*"):
                        if not path.is_file() or path.is_symlink():
                            continue
                        dest = target / category / path.relative_to(source)
                        if dest.exists() and dest.stat().st_size == path.stat().st_size:
                            continue
                        dest.parent.mkdir(parents=True, exist_ok=True)
                        tmp = dest.with_suffix(dest.suffix + ".tmp")
                        shutil.copy2(path, tmp)
                        tmp.replace(dest)
                tmpdb = target / "booth.sqlite3.tmp"
                with self.db() as src:
                    dst = sqlite3.connect(tmpdb)
                    try:
                        src.backup(dst)
                    finally:
                        dst.close()
                tmpdb.replace(target / "booth.sqlite3")
                self.backup_status = "Last backup: " + time.strftime("%Y-%m-%d %H:%M:%S")
            except Exception as exc:
                self.backup_status = "Backup failed: " + str(exc)
                LOG.warning("%s", self.backup_status)

    def start(self, team, name, label, expected, card):
        team = team.strip().upper()
        name = name.strip()
        if not TEAM_RE.fullmatch(team) or len(name) > 80 or label not in ("main", "before", "after") or not 1 <= expected <= 20:
            raise ValueError("Use a valid team ID, name, session type and photo count (1–20).")
        with self.lock, self.db() as db:
            if self.active(db):
                raise ValueError("Finish the active session first.")
            if self.pending():
                raise ValueError("Inbox is not empty. Move old/unassigned JPEGs elsewhere before starting.")
            existing = db.execute("SELECT * FROM teams WHERE id=?", (team,)).fetchone()
            if not existing:
                db.execute("INSERT INTO teams VALUES (?,?,?)", (team, name or team, secrets.token_urlsafe(24)))
            elif name and name != existing["name"]:
                raise ValueError("Team ID already exists with a different name; leave name blank to reopen.")
            db.execute("INSERT INTO sessions(team,label,expected,card,state,started) VALUES (?,?,?,?,'active',?)",
                       (team, label, expected, int(card), time.time()))
            self.error = ""

    def finish(self):
        with self.lock, self.db() as db:
            session = self.active(db)
            if not session or session["count"] != session["expected"] or self.pending():
                raise ValueError("Wait for the exact expected photo count and an empty inbox.")
            db.execute("UPDATE sessions SET state='finished' WHERE id=?", (session["id"],))

    def set_expected(self, count):
        with self.lock, self.db() as db:
            s = self.active(db)
            if not s or not max(1, s["count"]) <= count <= 20:
                raise ValueError("Count must be 1–20 and at least the number already processed.")
            db.execute("UPDATE sessions SET expected=? WHERE id=?", (count, s["id"]))

    def snapshot(self):
        with self.lock, self.db() as db:
            active = self.active(db)
            teams = db.execute("""SELECT t.id,t.name,t.token,
            (SELECT count(*) FROM shots sh JOIN sessions s ON s.id=sh.session
             WHERE s.team=t.id AND s.state='finished') AS count FROM teams t ORDER BY t.id""").fetchall()
            return {"active": dict(active) if active else None, "pending": len(self.pending()),
                    "error": self.error, "backup": self.backup_status, "teams": [dict(t) for t in teams]}

    def scan(self):
        """Wait for stable file size/mtime; only process newly exported JPEGs in an active session."""
        with self.lock:
            files = self.pending()
            self.seen = {p: v for p, v in self.seen.items() if p in files}
            for path in files:
                try:
                    st = path.stat()
                    sig = (st.st_size, st.st_mtime_ns)
                    old = self.seen.get(path)
                    now = time.monotonic()
                    if not old or old[0] != sig:
                        self.seen[path] = (sig, now)
                        if self.cfg["stable_seconds"] > 0:
                            continue
                    elif now - old[1] < self.cfg["stable_seconds"]:
                        continue
                    self.process(path)
                except Exception as exc:
                    self.error = f"{path.name}: {exc}"
                    LOG.warning("Import problem: %s", self.error)

    def process(self, path):
        with self.db() as db:
            s = self.active(db)
            if not s:
                return
            with path.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            duplicate = db.execute("SELECT id FROM shots WHERE digest=?", (digest,)).fetchone()
            if duplicate:
                # Keep duplicate files in an archive, never attach to another team.
                self.archive(path, "duplicates")
                self.error = "Duplicate export archived; check expected count."
                return
            if s["count"] >= s["expected"]:
                self.error = "Expected count reached. Increase count or move extra exports out of inbox."
                return
            shot = uuid.uuid4().hex
            dest = self.data / "photos" / s["team"] / shot
            tmp = self.data / "staging" / shot
            try:
                render(path, tmp, s["name"], s["team"], s["label"], self.cfg["event_name"],
                       self.cfg["event_tagline"], self.cfg["assets"], bool(s["card"] and s["count"] == 0))
                dest.parent.mkdir(parents=True, exist_ok=True)
                tmp.rename(dest)
                db.execute("INSERT INTO shots VALUES (?,?,?,?)", (shot, s["id"], digest, path.name))
                db.commit()
            except Exception:
                shutil.rmtree(tmp, ignore_errors=True)
                # If a crash occurred before DB commit, orphaned outputs are not served.
                raise
            self.archive(path, "exports")
            self.error = ""

    def archive(self, path, category):
        target = self.data / category
        target.mkdir(exist_ok=True)
        shutil.move(str(path), str(target / (uuid.uuid4().hex + "-" + path.name)))

    def gallery(self, token):
        with self.db() as db:
            team = db.execute("SELECT * FROM teams WHERE token=?", (token,)).fetchone()
            if not team:
                return None, []
            shots = db.execute("""SELECT sh.id,s.label,sh.filename FROM shots sh
                JOIN sessions s ON s.id=sh.session WHERE s.team=? AND s.state='finished'
                ORDER BY s.id,sh.rowid""", (team["id"],)).fetchall()
            return dict(team), [dict(s) for s in shots]

    def display(self):
        with self.db() as db:
            if self.active(db):
                return None
            row = db.execute("""SELECT t.* FROM teams t JOIN sessions s ON t.id=s.team
                WHERE s.state='finished' ORDER BY s.id DESC LIMIT 1""").fetchone()
            return dict(row) if row else None


def create_app(booth, gallery_only=False):
    app = Flask(__name__)
    csrf = secrets.token_urlsafe(32)
    app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024

    @app.before_request
    def restrict_public_server():
        if gallery_only and (request.method not in ("GET", "HEAD") or request.endpoint not in
                             {"gallery", "photo", "qr", "all_zip", "static"}):
            abort(404)

    def local_only():
        try:
            if (not ipaddress.ip_address(request.remote_addr).is_loopback
                    or urlsplit("//" + request.host).hostname not in ("localhost", "127.0.0.1", "::1")):
                abort(403)
        except ValueError:
            abort(403)

    def valid_display(key):
        if not secrets.compare_digest(key, booth.display_token):
            abort(404)

    def get_gallery(token):
        team, shots = booth.gallery(token)
        if not team or not shots:
            abort(404)
        for shot in shots:
            folder = booth.data / "photos" / team["id"] / shot["id"]
            shot["kinds"] = [k for k in KINDS if (folder / k).is_file()]
        return team, shots

    @app.after_request
    def headers(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        return response

    @app.get("/")
    def admin():
        local_only()
        return render_template("admin.html", state=booth.snapshot(), csrf=csrf,
                               display_url=booth.cfg["display_url"] + "/display/" + booth.display_token,
                               error=request.args.get("error", ""), message=request.args.get("message", ""), cfg=booth.cfg)

    @app.get("/status")
    def status():
        local_only()
        return jsonify(booth.snapshot())

    @app.post("/action")
    def action():
        local_only()
        if not secrets.compare_digest(request.form.get("csrf", ""), csrf):
            abort(403)
        try:
            cmd = request.form.get("cmd")
            if cmd == "start":
                booth.start(request.form.get("team", ""), request.form.get("name", ""),
                            request.form.get("label", "main"), int(request.form.get("expected", "1")),
                            request.form.get("card") == "yes")
            elif cmd == "finish":
                booth.finish()
            elif cmd == "count":
                booth.set_expected(int(request.form.get("expected", "1")))
            else:
                abort(400)
        except ValueError as exc:
            return redirect(url_for("admin", error=str(exc)))
        return redirect(url_for("admin"))

    @app.post("/registrations")
    def registrations():
        local_only()
        if not secrets.compare_digest(request.form.get("csrf", ""), csrf):
            abort(403)
        try:
            upload = request.files.get("csv")
            if not upload:
                raise ValueError("Choose a CSV file")
            added = booth.import_teams(upload.read().decode("utf-8-sig"))
            return redirect(url_for("admin", message=f"Imported {added} new teams"))
        except (ValueError, UnicodeError, csv.Error) as exc:
            return redirect(url_for("admin", error=str(exc)))

    @app.get("/checkin/<team>/qr.png")
    def checkin_qr(team):
        local_only()
        found = booth.lookup(team)
        if not found:
            abort(404)
        buf = io.BytesIO()
        qrcode.make("PBOOTH:" + found["id"]).save(buf, format="PNG")
        buf.seek(0)
        return send_file(buf, mimetype="image/png")

    @app.post("/checkin")
    def checkin():
        local_only()
        if not secrets.compare_digest(request.headers.get("X-CSRF", ""), csrf):
            abort(403)
        payload = request.form.get("payload", "")
        frame = request.files.get("frame")
        if frame:
            import cv2
            import numpy as np
            img = cv2.imdecode(np.frombuffer(frame.read(), dtype=np.uint8), cv2.IMREAD_COLOR)
            if img is not None:
                payload, _, _ = cv2.QRCodeDetector().detectAndDecode(img)
        row = booth.lookup(payload)
        return jsonify(team=row, error="" if row else "No matching registration")

    @app.get("/display/<key>")
    def display(key):
        valid_display(key)
        return render_template("display.html", key=key, event=booth.cfg["event_name"], online=booth.cfg["public_url"].startswith("https://"))

    @app.get("/display/<key>/status")
    def display_status(key):
        valid_display(key)
        team = booth.display()
        if not team:
            return jsonify(team=None)
        _, shots = booth.gallery(team["token"])
        if not shots:
            return jsonify(team=None)
        return jsonify(team=team["name"], count=len(shots),
                       qr=url_for("qr", token=team["token"]),
                       preview=url_for("photo", token=team["token"], shot=shots[-1]["id"], kind="social.jpg"))

    @app.get("/g/<token>/qr.png")
    def qr(token):
        get_gallery(token)
        img = qrcode.make(booth.cfg["public_url"] + url_for("gallery", token=token))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)
        return send_file(buf, mimetype="image/png")

    @app.get("/g/<token>")
    def gallery(token):
        team, shots = get_gallery(token)
        return render_template("gallery.html", team=team, shots=shots, event=booth.cfg["event_name"], online=booth.cfg["public_url"].startswith("https://"))

    @app.get("/g/<token>/<shot>/<kind>")
    def photo(token, shot, kind):
        team, shots = get_gallery(token)
        row = next((s for s in shots if s["id"] == shot), None)
        if not row or kind not in row["kinds"]:
            abort(404)
        return send_file(booth.data / "photos" / team["id"] / shot / kind,
                         mimetype="image/jpeg", as_attachment=request.args.get("download") == "1",
                         download_name=f"{team['id']}-{shot[:8]}-{kind}")

    @app.get("/g/<token>/all.zip")
    def all_zip(token):
        team, shots = get_gallery(token)
        # Spooled to disk beyond 8 MiB rather than allocating entire galleries in RAM.
        from tempfile import SpooledTemporaryFile
        buf = SpooledTemporaryFile(max_size=8 * 1024 * 1024)
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
            for index, shot in enumerate(shots, 1):
                for kind in shot["kinds"]:
                    p = booth.data / "photos" / team["id"] / shot["id"] / kind
                    z.write(p, f"{index:02d}-{shot['label']}/{kind}")
        buf.seek(0)
        return send_file(buf, mimetype="application/zip", as_attachment=True, download_name=team["id"] + ".zip")

    return app
