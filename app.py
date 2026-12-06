"""
Podshelf - lecteur web podcast, Flask + SQLite.
Dependances : Flask (pip install flask). Optionnel : mutagen
(pip install mutagen) pour lire les durées à l'import du scanner de dossiers.
Demarrage : python app.py  -> http://127.0.0.1:5000
"""
import os
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from xml.etree import ElementTree as ET

from flask import (
    Flask, abort, flash, g, jsonify, redirect, render_template,
    request, send_file, session, url_for,
)

DB_PATH = os.environ.get("PODCAST_DB", os.path.join(os.path.dirname(__file__), "data", "library.db"))
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "changeme")
LOCAL_AUDIO_ROOT = os.environ.get("PODCAST_AUDIO_ROOT", "")  # ex: /mnt/nas/podcasts

app = Flask(__name__)
PODSHELF_VERSION = "1.4.0"
app.secret_key = os.environ.get("SECRET_KEY", uuid.uuid4().hex)


# ---------------------------------------------------------------- database
def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
        g.db.execute("PRAGMA busy_timeout = 5000")
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


SCHEMA = """
CREATE TABLE IF NOT EXISTS podcasts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    feed_url TEXT NOT NULL UNIQUE,
    link TEXT DEFAULT '',
    description TEXT DEFAULT '',
    image TEXT DEFAULT '',
    status TEXT DEFAULT 'active',           -- active | archived
    last_import TEXT DEFAULT '',
    auto_download INTEGER DEFAULT 0      -- 1 = telecharger les nouveaux episodes
);
CREATE TABLE IF NOT EXISTS episodes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    podcast_id INTEGER NOT NULL REFERENCES podcasts(id) ON DELETE CASCADE,
    guid TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT DEFAULT '',
    audio_url TEXT DEFAULT '',
    local_path TEXT DEFAULT '',
    pub_date TEXT DEFAULT '',
    duration INTEGER DEFAULT 0,             -- secondes
    notes TEXT DEFAULT '',
    position REAL DEFAULT 0,               -- position de lecture (s)
    status TEXT DEFAULT 'unread',          -- unread | in_progress | finished
    last_played TEXT DEFAULT '',
    missing INTEGER DEFAULT 0,             -- fichier local introuvable (deplace/supprime)
    UNIQUE (podcast_id, guid)
);
CREATE INDEX IF NOT EXISTS idx_episodes_podcast ON episodes(podcast_id);
CREATE INDEX IF NOT EXISTS idx_episodes_status ON episodes(status);
CREATE TABLE IF NOT EXISTS queue (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    episode_id INTEGER NOT NULL UNIQUE REFERENCES episodes(id) ON DELETE CASCADE,
    sort_key INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_queue_order ON queue(sort_key);
"""


def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.executescript(SCHEMA)
        # migrations des bases existantes : une par try (la 1re echoue si deja
        # migree, elle ne doit pas masquer les suivantes)
        try:
            conn.execute("ALTER TABLE podcasts ADD COLUMN auto_download INTEGER DEFAULT 0")
        except sqlite3.OperationalError:
            pass
        try:
            conn.execute("ALTER TABLE episodes ADD COLUMN missing INTEGER DEFAULT 0")
        except sqlite3.OperationalError:
            pass


# ---------------------------------------------------------------- helpers
def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def parse_duration(raw):
    """iTunes:duration peut être '3600', '1:02:03' ou '02:03'."""
    if not raw:
        return 0
    raw = raw.strip()
    if ":" in raw:
        parts = [int(p) for p in raw.split(":") if p.strip().isdigit()]
        sec = 0
        for p in parts:
            sec = sec * 60 + p
        return sec
    try:
        return int(float(raw))
    except ValueError:
        return 0


def parse_date(raw):
    """RSS : 'Wed, 04 Dec 2026 08:00:00 +0000' ou ISO -> ISO court."""
    if not raw:
        return ""
    from email.utils import parsedate_to_datetime
    try:
        dt = parsedate_to_datetime(raw)
    except (TypeError, ValueError):
        try:
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError:
            return raw
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M")


def fetch_feed(feed_url):
    import urllib.request
    req = urllib.request.Request(feed_url, headers={"User-Agent": "PodcastLibrary/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read()


def import_feed(feed_url, add_podcast=False):
    """Parse un flux RSS ; si add_podcast, crée le podcast s'il n'existe pas.
    Retourne (podcast_id, nb_nouveaux)."""
    data = fetch_feed(feed_url)
    root = ET.fromstring(data)
    chan = root.find("channel")
    if chan is None:
        raise ValueError("Ceci ne ressemble pas à un flux RSS (pas de <channel>).")

    def txt(node, *path):
        el = node.find("/".join(path))
        return (el.text or "").strip() if el is not None and el.text else ""

    def itunes(node, name):
        for el in node.iter():
            if el.tag.endswith("}" + name):
                return (el.text or "").strip()
        return ""

    conn = db()
    pod = conn.execute("SELECT * FROM podcasts WHERE feed_url = ?", (feed_url,)).fetchone()
    if pod is None:
        if not add_podcast:
            raise ValueError("Podcast inconnu. Importez-le d'abord depuis l'admin.")
        image = txt(chan, "image", "url")
        if not image:
            for el in chan.iter():
                if el.tag.endswith("}image") and el.get("href"):
                    image = el.get("href")
                    break
        cur = conn.execute(
            "INSERT INTO podcasts (title, feed_url, link, description, image)"
            " VALUES (?,?,?,?,?)",
            (txt(chan, "title") or feed_url, feed_url, txt(chan, "link"),
             txt(chan, "description"), image),
        )
        pod_id = cur.lastrowid
    else:
        pod_id = pod["id"]
        conn.execute(
            "UPDATE podcasts SET title=?, link=?, description=?, image=?, last_import=?"
            " WHERE id=?",
            (txt(chan, "title") or pod["title"], txt(chan, "link") or pod["link"],
             txt(chan, "description") or pod["description"],
             pod["image"], now_iso(), pod_id),
        )

    new_count = 0
    new_ids = []
    for item in chan.findall("item"):
        guid = txt(item, "guid") or txt(item, "link") or txt(item, "title")
        if not guid:
            continue
        enclosure = item.find("enclosure")
        audio_url = enclosure.get("url") if enclosure is not None else ""
        existing = conn.execute(
            "SELECT id FROM episodes WHERE podcast_id=? AND guid=?", (pod_id, guid)
        ).fetchone()
        if existing:
            continue
        cur = conn.execute(
            "INSERT INTO episodes (podcast_id, guid, title, description, audio_url,"
            " pub_date, duration) VALUES (?,?,?,?,?,?,?)",
            (pod_id, guid, txt(item, "title"),
             txt(item, "description") or itunes(item, "summary"),
             audio_url, parse_date(txt(item, "pubDate")),
             parse_duration(itunes(item, "duration"))),
        )
        new_count += 1
        new_ids.append(cur.lastrowid)
    conn.execute("UPDATE podcasts SET last_import=? WHERE id=?", (now_iso(), pod_id))
    conn.commit()

    # auto-telechargement des nouveaux episodes (hors transaction)
    pod_row = conn.execute("SELECT auto_download FROM podcasts WHERE id=?",
                           (pod_id,)).fetchone()
    if pod_row and pod_row["auto_download"]:
        for eid in new_ids:
            try:
                download_episode(eid)
            except Exception:
                pass  # meilleur effort : l'episode reste disponible en flux
    return pod_id, new_count


def safe_name(s):
    import unicodedata
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    keep = "-_.() abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    return "".join(c for c in s if c in keep).strip()[:80] or "sans-titre"


# ------------------------------------------------ scanner de dossiers
AUDIO_EXTS = {".mp3", ".m4a", ".ogg", ".opus"}


def read_duration(path):
    """Durée en secondes via mutagen si installé (sinon 0 : remplie à l'écoute).
    « pip install mutagen » est recommandé pour des durées exactes à l'import."""
    try:
        from mutagen import File as MutagenFile
    except ImportError:
        return 0
    try:
        m = MutagenFile(path)
        if m is not None and m.info is not None:
            return int(getattr(m.info, "length", 0) or 0)
    except Exception:  # noqa: BLE001 - fichier illisible : durée 0
        pass
    return 0


def scan_audio_root():
    """Parcourt PODCAST_AUDIO_ROOT avec la règle du dossier-feuille :
    TOUT dossier contenant directement des fichiers audio devient un podcast,
    quelle que soit sa profondeur ; les dossiers parents ne servent qu'à ranger.
    Rapprochement insensible à la casse (« noir » vs « Noir » = même fichier).
    Retourne None si non configuré."""
    if not LOCAL_AUDIO_ROOT:
        return None
    groups = []
    for dirpath, dirnames, filenames in os.walk(LOCAL_AUDIO_ROOT):
        dirnames[:] = [d for d in dirnames if not d.startswith(".")]
        audio = [fn for fn in filenames
                 if os.path.splitext(fn)[1].lower() in AUDIO_EXTS]
        if not audio:
            continue
        rel_dir = os.path.normpath(os.path.relpath(dirpath, LOCAL_AUDIO_ROOT))
        folder_key = "" if rel_dir == "." else rel_dir
        folder = ("Fichiers importés (racine)" if rel_dir == "."
                  else os.path.basename(dirpath))
        files = []
        for fn in sorted(audio, key=str.casefold):
            full = os.path.join(dirpath, fn)
            rel = os.path.normpath(os.path.relpath(full, LOCAL_AUDIO_ROOT))
            try:
                mtime = os.path.getmtime(full)
                pub = datetime.fromtimestamp(
                    mtime, tz=timezone.utc).strftime("%Y-%m-%d %H:%M")
            except (OSError, ValueError):  # noqa: BLE001 - meilleur effort
                mtime = 0.0
                pub = ""
            files.append({
                "name": os.path.splitext(fn)[0],
                "rel": rel,
                "size": os.path.getsize(full),
                "mtime": mtime,
                "pub": pub,
                "date": (pub or "")[:10],
                "duration": read_duration(full),
                "in_db": False,
            })
        groups.append({"folder_key": folder_key, "folder": folder,
                       "files": files})
    known = {r["lp"] for r in db().execute(
        "SELECT LOWER(local_path) AS lp FROM episodes"
        " WHERE local_path IS NOT NULL AND local_path != ''")}
    for g in groups:
        for f in g["files"]:
            f["in_db"] = f["rel"].lower() in known
        g["new_count"] = sum(1 for f in g["files"] if not f["in_db"])
        g["dup_count"] = len(g["files"]) - g["new_count"]
    groups.sort(key=lambda g: g["folder"].casefold())
    return groups


def import_scan_group(group, title):
    """Importe ou met à jour les fichiers d'un dossier scanné dans le podcast
    'title' (feed_url local://<dossier>, réutilisé au re-scan).
    - rapprochement insensible à la casse : renommer un fichier met à jour
      l'épisode existant au lieu de le dupliquer ;
    - re-liage par nom de fichier : un fichier déplacé retrouve son épisode
      (durée, position et notes conservées) ;
    - les épisodes dont le fichier a disparu reçoivent missing=1 (badge
      « Introuvable »), jamais supprimés automatiquement.
    Retourne (podcast_id, ajoutes, mis_a_jour, introuvables)."""
    conn = db()
    feed_url = "local://" + (group["folder_key"] or "_root")
    pod = conn.execute("SELECT id FROM podcasts WHERE feed_url=?",
                       (feed_url,)).fetchone()
    pod_exists = pod is not None
    if pod is None:
        # ne pas creer de podcast vide : si tout est deja lie ailleurs
        # (ex. dossier downloads d'un flux RSS), on s'arrete la
        if all(f["in_db"] for f in group["files"]):
            return None, 0, 0, 0, len(group["files"])
        cur = conn.execute(
            "INSERT INTO podcasts (title, feed_url, description)"
            " VALUES (?,?,?)",
            (title, feed_url,
             "Dossier local importé via le scanner (sans flux RSS)."))
        pod_id = cur.lastrowid
    else:
        pod_id = pod["id"]
        conn.execute("UPDATE podcasts SET title=?, last_import=? WHERE id=?",
                     (title, now_iso(), pod_id))
    eps = conn.execute(
        "SELECT id, guid, title, local_path, duration FROM episodes"
        " WHERE podcast_id=?", (pod_id,)).fetchall()
    by_lp = {(e["local_path"] or "").lower(): e for e in eps}
    orphelins = {}
    for e in eps:
        if e["local_path"] and not os.path.isfile(
                os.path.join(LOCAL_AUDIO_ROOT, e["local_path"])):
            orphelins.setdefault(
                os.path.basename(e["local_path"]).lower(), []).append(e)
    added = updated = elsewhere = 0
    seen = set()
    for f in group["files"]:
        guid = "file:" + f["rel"]
        ep = by_lp.get(f["rel"].lower())
        if ep is None and f["in_db"]:
            # fichier deja lie a un AUTRE podcast (ex. dossier downloads d'un
            # flux RSS) : jamais de doublon inter-podcasts, on ignore
            elsewhere += 1
            continue
        if ep is None:  # re-liage : orphelin du même nom de fichier
            ep = next((c for c in orphelins.get(
                os.path.basename(f["rel"]).lower(), [])
                if c["id"] not in seen), None)
        if ep is not None:
            conn.execute(
                "UPDATE episodes SET guid=?, local_path=?, missing=0,"
                " duration=COALESCE(NULLIF(?,0), duration) WHERE id=?",
                (guid, f["rel"], f["duration"], ep["id"]))
            seen.add(ep["id"])
            updated += 1
            continue
        conn.execute(
            "INSERT INTO episodes (podcast_id, guid, title, audio_url,"
            " local_path, pub_date, duration, missing)"
            " VALUES (?,?,?,?,?,?,?,0)",
            (pod_id, guid, f["name"], "", f["rel"], f["pub"], f["duration"]))
        added += 1
    gone = 0
    for e in eps:
        if e["id"] in seen:
            continue
        if e["local_path"] and not os.path.isfile(
                os.path.join(LOCAL_AUDIO_ROOT, e["local_path"])):
            conn.execute("UPDATE episodes SET missing=1 WHERE id=?", (e["id"],))
            gone += 1
    conn.execute("UPDATE podcasts SET last_import=? WHERE id=?",
                 (now_iso(), pod_id))
    conn.commit()
    return pod_id, added, updated, gone, elsewhere


def download_episode(ep_id):
    """Recupere le MP3 depuis l'URL du flux et le stocke hors ligne.
    Retourne (ok, message)."""
    if not LOCAL_AUDIO_ROOT:
        return False, "PODCAST_AUDIO_ROOT n'est pas configure."
    conn = db()
    ep = conn.execute(
        "SELECT e.*, p.title AS podcast_title FROM episodes e"
        " JOIN podcasts p ON p.id = e.podcast_id WHERE e.id=?", (ep_id,)).fetchone()
    if ep is None:
        return False, "Episode inconnu."
    if not ep["audio_url"]:
        return False, "Cet episode n'a pas d'URL audio."
    folder = os.path.join(LOCAL_AUDIO_ROOT, "downloads", safe_name(ep["podcast_title"]))
    os.makedirs(folder, exist_ok=True)
    fname = safe_name(ep["title"]) + ".mp3"
    full = os.path.join(folder, fname)
    data = fetch_feed(ep["audio_url"])
    with open(full, "wb") as f:
        f.write(data)
    rel = os.path.relpath(full, LOCAL_AUDIO_ROOT)
    conn.execute("UPDATE episodes SET local_path=? WHERE id=?", (rel, ep_id))
    conn.commit()
    return True, f"Fichier telecharge ({len(data) // 1024} Ko)."


def delete_local_file(ep_id):
    conn = db()
    ep = conn.execute("SELECT local_path FROM episodes WHERE id=?", (ep_id,)).fetchone()
    if ep is None or not ep["local_path"] or not LOCAL_AUDIO_ROOT:
        return
    full = os.path.join(LOCAL_AUDIO_ROOT, ep["local_path"])
    if os.path.isfile(full):
        os.remove(full)
    conn.execute("UPDATE episodes SET local_path='' WHERE id=?", (ep_id,))
    conn.commit()


def require_admin(fn):
    from functools import wraps
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("admin"):
            flash("Connexion administrateur requise.")
            return redirect(url_for("admin_login"))
        return fn(*args, **kwargs)
    return wrapper


def base_query_stats():
    return db().execute(
        "SELECT COUNT(*) AS n FROM episodes WHERE status='finished'"
    ).fetchone()["n"]


@app.context_processor
def inject_version():
    return {"podshelf_version": PODSHELF_VERSION}


@app.context_processor
def inject_queue_count():
    try:
        n = db().execute("SELECT COUNT(*) AS n FROM queue").fetchone()["n"]
    except Exception:  # noqa: BLE001 - base pas encore migree
        n = 0
    return {"queue_count": n}


# ---------------------------------------------------------------- pages
@app.route("/")
def home():
    conn = db()
    resume = conn.execute(
        "SELECT e.*, p.title AS podcast_title, p.image AS podcast_image"
        " FROM episodes e JOIN podcasts p ON p.id = e.podcast_id"
        " WHERE e.status='in_progress' ORDER BY e.last_played DESC LIMIT 6"
    ).fetchall()
    latest = conn.execute(
        "SELECT e.*, p.title AS podcast_title, p.image AS podcast_image"
        " FROM episodes e JOIN podcasts p ON p.id = e.podcast_id"
        " WHERE p.status='active' AND e.status != 'finished'"
        " ORDER BY e.pub_date DESC, e.id DESC LIMIT 30"
    ).fetchall()
    return render_template("home.html", resume=resume, latest=latest,
                           title="À la une")


@app.route("/en-cours")
def in_progress():
    eps = db().execute(
        "SELECT e.*, p.title AS podcast_title, p.image AS podcast_image"
        " FROM episodes e JOIN podcasts p ON p.id = e.podcast_id"
        " WHERE e.status='in_progress' ORDER BY e.last_played DESC LIMIT 200"
    ).fetchall()
    return render_template("list.html", episodes=eps, title="En cours")


@app.route("/non-lus")
def unlistened():
    eps = db().execute(
        "SELECT e.*, p.title AS podcast_title, p.image AS podcast_image"
        " FROM episodes e JOIN podcasts p ON p.id = e.podcast_id"
        " WHERE p.status='active' AND e.status='unread'"
        " ORDER BY e.pub_date DESC, e.id DESC LIMIT 200"
    ).fetchall()
    return render_template("list.html", episodes=eps, title="Non lus")


@app.route("/podcasts")
def podcasts():
    pods = db().execute(
        "SELECT p.*,"
        " COUNT(e.id) AS total,"
        " SUM(CASE WHEN e.status='finished' THEN 1 ELSE 0 END) AS finished,"
        " SUM(CASE WHEN e.status='in_progress' THEN 1 ELSE 0 END) AS current"
        " FROM podcasts p LEFT JOIN episodes e ON e.podcast_id = p.id"
        " GROUP BY p.id ORDER BY p.title COLLATE NOCASE"
    ).fetchall()
    return render_template("podcasts.html", podcasts=pods, title="Podcasts")


@app.route("/podcast/<int:pod_id>")
def podcast(pod_id):
    conn = db()
    pod = conn.execute("SELECT * FROM podcasts WHERE id=?", (pod_id,)).fetchone()
    if pod is None:
        abort(404)
    eps = conn.execute(
        "SELECT * FROM episodes WHERE podcast_id=? ORDER BY pub_date DESC, id DESC",
        (pod_id,)).fetchall()
    return render_template("podcast.html", podcast=pod, episodes=eps)


@app.route("/episode/<int:ep_id>")
def episode(ep_id):
    ep = db().execute(
        "SELECT e.*, p.title AS podcast_title, p.id AS podcast_id"
        " FROM episodes e JOIN podcasts p ON p.id = e.podcast_id WHERE e.id=?",
        (ep_id,)).fetchone()
    if ep is None:
        abort(404)
    return render_template("episode.html", ep=ep)


@app.route("/recherche")
def search():
    q = request.args.get("q", "").strip()
    eps = []
    if q:
        eps = db().execute(
            "SELECT e.*, p.title AS podcast_title, p.image AS podcast_image"
            " FROM episodes e JOIN podcasts p ON p.id = e.podcast_id"
            " WHERE (e.title LIKE ? OR p.title LIKE ? OR e.notes LIKE ?)"
            " ORDER BY e.pub_date DESC LIMIT 300",
            (f"%{q}%", f"%{q}%", f"%{q}%")).fetchall()
    return render_template("list.html", episodes=eps, title="Recherche", q=q)


# ---------------------------------------------------------------- file d'ecoute
def _queue_items():
    return db().execute(
        "SELECT q.id AS qid, q.sort_key, e.id AS ep_id, e.title, e.duration,"
        " e.pub_date, p.title AS podcast_title, p.image AS podcast_image"
        " FROM queue q JOIN episodes e ON e.id = q.episode_id"
        " JOIN podcasts p ON p.id = e.podcast_id"
        " ORDER BY q.sort_key, q.id").fetchall()


@app.route("/file")
def queue_page():
    return render_template("queue.html", items=_queue_items(), title="File")


@app.route("/api/queue/add", methods=["POST"])
def api_queue_add():
    ep_id = int((request.get_json(silent=True) or {}).get("id", 0))
    conn = db()
    if not conn.execute("SELECT 1 FROM episodes WHERE id=?", (ep_id,)).fetchone():
        return jsonify(ok=False, error="Episode inconnu."), 404
    if conn.execute("SELECT 1 FROM queue WHERE episode_id=?", (ep_id,)).fetchone():
        return jsonify(ok=True, already=True)
    mx = conn.execute("SELECT COALESCE(MAX(sort_key),0) AS m FROM queue").fetchone()["m"]
    conn.execute("INSERT INTO queue (episode_id, sort_key) VALUES (?, ?)", (ep_id, mx + 1))
    conn.commit()
    return jsonify(ok=True)


@app.route("/api/queue/remove", methods=["POST"])
def api_queue_remove():
    ep_id = int((request.get_json(silent=True) or {}).get("id", 0))
    conn = db()
    conn.execute("DELETE FROM queue WHERE episode_id=?", (ep_id,))
    conn.commit()
    return jsonify(ok=True)


@app.route("/api/queue/move", methods=["POST"])
def api_queue_move():
    data = request.get_json(silent=True) or {}
    ep_id = int(data.get("id", 0))
    up = data.get("dir") == "up"
    conn = db()
    items = conn.execute(
        "SELECT episode_id, sort_key FROM queue ORDER BY sort_key, id").fetchall()
    idx = next((i for i, r in enumerate(items) if r["episode_id"] == ep_id), None)
    if idx is None:
        return jsonify(ok=False), 404
    j = idx - 1 if up else idx + 1
    if 0 <= j < len(items):
        a, b = items[idx]["sort_key"], items[j]["sort_key"]
        conn.execute("UPDATE queue SET sort_key=? WHERE episode_id=?",
                     (b, items[idx]["episode_id"]))
        conn.execute("UPDATE queue SET sort_key=? WHERE episode_id=?",
                     (a, items[j]["episode_id"]))
        conn.commit()
    return jsonify(ok=True)


@app.route("/api/queue/consume", methods=["POST"])
def api_queue_consume():
    """Retire l'episode courant de la file (s'il y est) et renvoie le suivant."""
    ep_id = int((request.get_json(silent=True) or {}).get("id", 0))
    conn = db()
    conn.execute("DELETE FROM queue WHERE episode_id=?", (ep_id,))
    conn.commit()
    nxt = conn.execute(
        "SELECT e.id FROM queue q JOIN episodes e ON e.id = q.episode_id"
        " ORDER BY q.sort_key, q.id LIMIT 1").fetchone()
    return jsonify(ok=True, next_id=nxt["id"] if nxt else None)


@app.route("/api/neighbor/<int:ep_id>/<dir>")
def api_neighbor(ep_id, dir):
    """Episode precedent ('prev') ou suivant ('next') du meme podcast,
    par date de publication (les plus anciens d'abord dans l'ordre d'ecoute)."""
    if dir not in ("prev", "next"):
        abort(400)
    conn = db()
    ep = conn.execute(
        "SELECT podcast_id, pub_date FROM episodes WHERE id=?", (ep_id,)).fetchone()
    if ep is None:
        return jsonify(ok=False), 404
    if not ep["pub_date"]:
        return jsonify(ok=True, id=None)  # episode sans date : pas de voisin
    if dir == "next":
        op, order = ">", "ASC"
    else:
        op, order = "<", "DESC"
    row = conn.execute(
        f"SELECT id FROM episodes WHERE podcast_id=? AND pub_date {op} ?"
        f" AND pub_date != ''"
        f" ORDER BY pub_date {order}, id {order} LIMIT 1",
        (ep["podcast_id"], ep["pub_date"])).fetchone()
    return jsonify(ok=True, id=row["id"] if row else None)


# ---------------------------------------------------------------- stats
@app.route("/statistiques")
def stats():
    conn = db()
    total_s = conn.execute(
        "SELECT COALESCE(SUM(position),0) AS s FROM episodes").fetchone()["s"]
    month_prefix = now_iso()[:7]
    month_s = conn.execute(
        "SELECT COALESCE(SUM(position),0) AS s FROM episodes"
        " WHERE last_played LIKE ?", (month_prefix + "%",)).fetchone()["s"]
    counts = {r["status"]: r["n"] for r in
               conn.execute("SELECT status, COUNT(*) AS n FROM episodes GROUP BY status")}
    pods = conn.execute(
        "SELECT COUNT(*) AS n FROM podcasts WHERE status='active'").fetchone()["n"]
    archived = conn.execute(
        "SELECT COUNT(*) AS n FROM podcasts WHERE status='archived'").fetchone()["n"]
    top = conn.execute(
        "SELECT p.title, p.image, COALESCE(SUM(e.position),0) AS s,"
        " SUM(e.status='finished') AS fin, COUNT(e.id) AS tot"
        " FROM podcasts p LEFT JOIN episodes e ON e.podcast_id = p.id"
        " GROUP BY p.id ORDER BY s DESC LIMIT 5").fetchall()
    offline = conn.execute(
        "SELECT COUNT(*) AS n FROM episodes"
        " WHERE local_path IS NOT NULL AND local_path != ''").fetchone()["n"]
    total_mb = 0.0
    if LOCAL_AUDIO_ROOT:
        for r in conn.execute(
                "SELECT local_path FROM episodes"
                " WHERE local_path IS NOT NULL AND local_path != ''"):
            try:
                total_mb += os.path.getsize(os.path.join(LOCAL_AUDIO_ROOT, r["local_path"]))
            except OSError:
                pass
        total_mb /= 1e6
    top_max = max((r["s"] for r in top), default=0) or 1
    return render_template(
        "stats.html", total_s=total_s, month_s=month_s, counts=counts,
        pods=pods, archived=archived, top=top, top_max=top_max,
        offline=offline, total_mb=total_mb, title="Statistiques")


# ---------------------------------------------------------------- admin
@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        if request.form.get("password") == ADMIN_PASSWORD:
            session["admin"] = True
            return redirect(url_for("admin"))
        flash("Mot de passe incorrect.")
    return render_template("login.html")


@app.route("/admin/logout")
def admin_logout():
    session.pop("admin", None)
    return redirect(url_for("home"))


@app.route("/admin")
@require_admin
def admin():
    pods = db().execute(
        "SELECT p.*, COUNT(e.id) AS total FROM podcasts p"
        " LEFT JOIN episodes e ON e.podcast_id = p.id"
        " GROUP BY p.id ORDER BY p.title COLLATE NOCASE").fetchall()
    return render_template("admin.html", podcasts=pods)


def is_local_feed(url):
    """Flux non rafraichissable : podcasts du scanner ou serveur local ephemere."""
    if not url:
        return True
    if url.startswith("local://"):
        return True
    low = url.lower()
    return low.startswith("http://localhost") or low.startswith("http://127.0.0.1")


@app.route("/admin/import", methods=["POST"])
@require_admin
def admin_import():
    feed_url = request.form.get("feed_url", "").strip()
    refresh_all = request.form.get("refresh_all") == "1"
    if refresh_all:
        feeds = [r["feed_url"] for r in db().execute("SELECT feed_url FROM podcasts")]
        total = 0
        local = 0
        failed = 0
        for f in feeds:
            if is_local_feed(f):
                local += 1
                continue
            try:
                _, n = import_feed(f)
                total += n
            except Exception:  # noqa: BLE001 - un flux en panne ne bloque pas les autres
                failed += 1
        msg = f"Rafraîchissement terminé : {total} nouveaux épisodes."
        if local:
            msg += f" {local} flux local/aux ignoré(s)."
        if failed:
            msg += f" {failed} flux en échec (URL injoignable ou invalide)."
        flash(msg)
        return redirect(url_for("admin"))
    try:
        if feed_url:
            _, n = import_feed(feed_url, add_podcast=True)
            flash(f"Import réussi : {n} nouveaux épisodes.")
        else:
            flash("Fournissez une URL de flux ou rafraîchissez tout.")
    except Exception as exc:  # noqa: BLE001
        flash(f"Erreur d'import : {exc}")
    return redirect(url_for("admin"))


@app.route("/admin/scan")
@require_admin
def admin_scan():
    """Apercu du scan : 1 sous-dossier = 1 podcast, doublons signales."""
    if not LOCAL_AUDIO_ROOT:
        flash("PODCAST_AUDIO_ROOT n'est pas configuré : le scan est impossible."
              " Lancez l'application avec cette variable d'environnement.")
        return redirect(url_for("admin"))
    groups = scan_audio_root() or []
    total_new = sum(g["new_count"] for g in groups)
    try:
        import mutagen  # noqa: F401 - présent seulement pour l'information
        has_mutagen = True
    except ImportError:
        has_mutagen = False
    return render_template("scan.html", groups=groups,
                           root=LOCAL_AUDIO_ROOT, total_new=total_new,
                           has_mutagen=has_mutagen,
                           title="Scanner un dossier")


@app.route("/admin/scan/import", methods=["POST"])
@require_admin
def admin_scan_import():
    if not LOCAL_AUDIO_ROOT:
        flash("PODCAST_AUDIO_ROOT n'est pas configuré.")
        return redirect(url_for("admin"))
    groups = {g["folder_key"]: g for g in (scan_audio_root() or [])}
    added = updated = gone = elsewhere = 0
    pods_done = []
    last_pod_id = None
    for key in request.form.getlist("folders"):
        group = groups.get(key)
        if group is None:
            continue
        title = (request.form.get("title_" + key) or "").strip() or group["folder"]
        pod_id, a, u, g, o = import_scan_group(group, title)
        if pod_id is None:  # rien a importer (fichiers lies ailleurs)
            elsewhere += o
            continue
        added += a
        updated += u
        gone += g
        elsewhere += o
        pods_done.append(title)
        last_pod_id = pod_id
    if pods_done:
        msg = (f"Scan importé : {added} épisode(s) ajouté(s),"
               f" {updated} mis à jour(s), {len(pods_done)} podcast(s) concerné(s).")
        if elsewhere:
            msg += f" {elsewhere} fichier(s) déjà lié(s) à un autre podcast, ignoré(s)."
        if gone:
            msg += f" ⚠️ {gone} fichier(s) introuvable(s) (badge sur l'épisode)."
        flash(msg)
        return redirect(url_for("podcast", pod_id=last_pod_id))
    flash("Aucun dossier sélectionné.")
    return redirect(url_for("admin"))


@app.route("/admin/podcast/<int:pod_id>", methods=["POST"])
@require_admin
def admin_podcast_action(pod_id):
    action = request.form.get("action")
    conn = db()
    if action == "archive":
        conn.execute("UPDATE podcasts SET status='archived' WHERE id=?", (pod_id,))
    elif action == "activate":
        conn.execute("UPDATE podcasts SET status='active' WHERE id=?", (pod_id,))
    elif action == "delete":
        conn.execute("DELETE FROM podcasts WHERE id=?", (pod_id,))
    conn.commit()
    return redirect(url_for("admin"))


@app.route("/admin/download/<int:ep_id>", methods=["POST"])
@require_admin
def admin_download(ep_id):
    try:
        ok, msg = download_episode(ep_id)
        flash(msg if ok else "Echec : " + msg)
    except Exception as exc:  # noqa: BLE001
        flash(f"Echec du telechargement : {exc}")
    return redirect(request.form.get("back") or url_for("admin"))


@app.route("/admin/delete-file/<int:ep_id>", methods=["POST"])
@require_admin
def admin_delete_file(ep_id):
    delete_local_file(ep_id)
    flash("Fichier local supprime.")
    return redirect(request.form.get("back") or url_for("admin"))


@app.route("/admin/auto-download/<int:pod_id>", methods=["POST"])
@require_admin
def admin_auto_download(pod_id):
    conn = db()
    conn.execute(
        "UPDATE podcasts SET auto_download = 1 - auto_download WHERE id=?",
        (pod_id,))
    conn.commit()
    flash("Telechargement automatique mis a jour.")
    return redirect(url_for("admin"))


# ------------------------------------------------ telechargement en masse
BULK_LOCK = threading.Lock()
BULK_STATUS = {
    "running": False, "done_eps": 0, "total_eps": 0,
    "current": "", "errors": 0,
}


def _bulk_worker(ep_ids):
    """Telecharge une liste d'episodes en tache de fond.
    Progression consultee via /api/bulk-status."""
    with app.app_context():
        conn = db()
        titles = {r["id"]: r["title"] for r in conn.execute(
            "SELECT id, title FROM episodes WHERE id IN (%s)"
            % ",".join("?" * len(ep_ids)), ep_ids)}
        with BULK_LOCK:
            BULK_STATUS.update(running=True, done_eps=0,
                               total_eps=len(ep_ids), current="", errors=0)
        for eid in ep_ids:
            with BULK_LOCK:
                BULK_STATUS["current"] = titles.get(eid, "")
            try:
                ok, _msg = download_episode(eid)
                if not ok:
                    with BULK_LOCK:
                        BULK_STATUS["errors"] += 1
            except Exception:  # noqa: BLE001 - meilleur effort
                with BULK_LOCK:
                    BULK_STATUS["errors"] += 1
            with BULK_LOCK:
                BULK_STATUS["done_eps"] += 1
        with BULK_LOCK:
            BULK_STATUS["running"] = False
            BULK_STATUS["current"] = ""


@app.route("/api/bulk-download", methods=["POST"])
@require_admin
def api_bulk_download():
    if not LOCAL_AUDIO_ROOT:
        return jsonify(ok=False,
                       error="PODCAST_AUDIO_ROOT n'est pas configure."), 400
    ids = [int(i) for i in (request.get_json(silent=True) or {})
           .get("episode_ids", [])]
    if not ids:
        return jsonify(ok=False, error="Aucun episode selectionne."), 400
    with BULK_LOCK:
        if BULK_STATUS["running"]:
            return jsonify(ok=False,
                           error="Un telechargement en masse est deja en cours."), 409
    threading.Thread(target=_bulk_worker, args=(ids,), daemon=True).start()
    return jsonify(ok=True, count=len(ids))


@app.route("/api/bulk-status")
@require_admin
def api_bulk_status():
    with BULK_LOCK:
        return jsonify(BULK_STATUS)


# ---------------------------------------------------------------- API
@app.route("/episode-data/<int:ep_id>")
def episode_data(ep_id):
    ep = db().execute(
        "SELECT e.id, e.title, e.position, e.duration, e.notes,"
        " p.title AS podcast_title, p.image AS image"
        " FROM episodes e JOIN podcasts p ON p.id = e.podcast_id WHERE e.id=?",
        (ep_id,)).fetchone()
    if ep is None:
        abort(404)
    return jsonify(dict(ep))


@app.route("/api/progress", methods=["POST"])
def api_progress():
    data = request.get_json(force=True)
    ep_id = int(data.get("id", 0))
    position = float(data.get("position", 0))
    duration = float(data.get("duration", 0) or 0)
    conn = db()
    ep = conn.execute("SELECT * FROM episodes WHERE id=?", (ep_id,)).fetchone()
    if ep is None:
        return jsonify({"error": "not found"}), 404
    status = ep["status"]
    if duration and position >= duration * 0.95:
        status = "finished"
    elif position > 30:
        status = "in_progress"
    conn.execute(
        "UPDATE episodes SET position=?, status=?, last_played=?, duration=? WHERE id=?",
        (position, status, now_iso(), duration or ep["duration"], ep_id))
    conn.commit()
    return jsonify({"status": status})


@app.route("/api/mark", methods=["POST"])
def api_mark():
    data = request.get_json(force=True)
    ep_id = int(data.get("id", 0))
    status = data.get("status")
    if status not in ("unread", "in_progress", "finished"):
        return jsonify({"error": "bad status"}), 400
    conn = db()
    conn.execute("UPDATE episodes SET status=? WHERE id=?", (status, ep_id))
    conn.commit()
    return jsonify({"status": status})


@app.route("/api/notes/<int:ep_id>", methods=["POST"])
def api_notes(ep_id):
    notes = request.get_json(force=True).get("notes", "")
    conn = db()
    conn.execute("UPDATE episodes SET notes=? WHERE id=?", (notes, ep_id))
    conn.commit()
    return jsonify({"ok": True})


# ---------------------------------------------------------------- audio
@app.route("/audio/<int:ep_id>")
def audio(ep_id):
    ep = db().execute("SELECT * FROM episodes WHERE id=?", (ep_id,)).fetchone()
    if ep is None:
        abort(404)
    if ep["local_path"] and LOCAL_AUDIO_ROOT:
        full = os.path.join(LOCAL_AUDIO_ROOT, ep["local_path"])
        if os.path.isfile(full):
            return send_file(full, conditional=True)  # support Range (seek)
    if ep["audio_url"]:
        return redirect(ep["audio_url"])
    abort(404)


if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5000, debug=False)
