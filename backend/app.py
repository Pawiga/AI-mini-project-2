"""
Thailand Construction Material Price Tracker
============================================

Local app that:
  1. Seeds a SQLite database with ~1,200 materials extracted from the
     official Thai SPB/MOC 2568 reference price book.
  2. Can refresh prices from live Thai sources (TPSO Bureau of Trade &
     Economic Indices) when run from a machine with internet access.
  3. Serves a searchable dashboard at http://localhost:8787/ that shows
     material name, price, unit, and last-updated time.

Usage:
    python app.py               # start dashboard (auto-seeds on first run)
    python app.py --refresh     # scrape live prices then start
    python app.py --scrape-only # scrape live prices and exit

Requires: Python 3.9+. Install deps: pip install requests beautifulsoup4
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from datetime import datetime, timezone, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse, parse_qs

APP_DIR = Path(__file__).resolve().parent
DB_PATH = APP_DIR / "materials.db"
SEED_PATH = APP_DIR / "materials_seed.json"
DASHBOARD_PATH = APP_DIR / "dashboard.html"

TZ_BKK = timezone(timedelta(hours=7))

# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------

SCHEMA = """
CREATE TABLE IF NOT EXISTS materials (
    code          TEXT PRIMARY KEY,
    name          TEXT NOT NULL,
    category      TEXT,
    unit          TEXT,
    material_cost REAL,
    labor_cost    REAL,
    remark        TEXT,
    source        TEXT,
    source_url    TEXT,
    last_updated  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS price_history (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    code          TEXT NOT NULL,
    material_cost REAL,
    labor_cost    REAL,
    source        TEXT,
    observed_at   TEXT NOT NULL,
    FOREIGN KEY (code) REFERENCES materials(code)
);

CREATE INDEX IF NOT EXISTS idx_hist_code ON price_history(code);
CREATE INDEX IF NOT EXISTS idx_cat ON materials(category);
"""


def db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def seed_from_json() -> int:
    """Load materials_seed.json into the DB (on first run only)."""
    if not SEED_PATH.exists():
        print(f"[seed] Missing {SEED_PATH}, skipping.")
        return 0
    with open(SEED_PATH, encoding="utf-8") as f:
        items: list[dict[str, Any]] = json.load(f)
    conn = db()
    # Only seed if empty
    cur = conn.execute("SELECT COUNT(*) AS c FROM materials")
    existing = cur.fetchone()["c"]
    if existing:
        print(f"[seed] Already have {existing} rows, skipping seed.")
        return existing
    now = datetime.now(TZ_BKK).isoformat()
    for m in items:
        conn.execute(
            """INSERT OR IGNORE INTO materials
               (code, name, category, unit, material_cost, labor_cost,
                remark, source, source_url, last_updated)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (
                m["code"], m["name"], m.get("category"), m.get("unit"),
                m.get("material_cost") or 0, m.get("labor_cost") or 0,
                m.get("remark"), m.get("source"),
                m.get("source_url"), m.get("last_updated") or now,
            ),
        )
        conn.execute(
            """INSERT INTO price_history
               (code, material_cost, labor_cost, source, observed_at)
               VALUES (?,?,?,?,?)""",
            (
                m["code"], m.get("material_cost") or 0,
                m.get("labor_cost") or 0,
                m.get("source"), m.get("last_updated") or now,
            ),
        )
    conn.commit()
    n = conn.execute("SELECT COUNT(*) AS c FROM materials").fetchone()["c"]
    print(f"[seed] Loaded {n} materials.")
    return n


def upsert_price(code: str, name: str, unit: str, material_cost: float,
                 source: str, source_url: str | None = None,
                 category: str | None = None,
                 labor_cost: float = 0.0) -> None:
    """Insert or update a single material + record price history."""
    conn = db()
    now = datetime.now(TZ_BKK).isoformat()
    row = conn.execute("SELECT material_cost FROM materials WHERE code=?",
                       (code,)).fetchone()
    if row is None:
        conn.execute(
            """INSERT INTO materials(code,name,category,unit,material_cost,
                                     labor_cost,source,source_url,last_updated)
               VALUES(?,?,?,?,?,?,?,?,?)""",
            (code, name, category, unit, material_cost, labor_cost,
             source, source_url, now),
        )
    else:
        conn.execute(
            """UPDATE materials
               SET name=COALESCE(?,name), unit=COALESCE(?,unit),
                   material_cost=?, labor_cost=?,
                   source=?, source_url=?, last_updated=?
               WHERE code=?""",
            (name, unit, material_cost, labor_cost,
             source, source_url, now, code),
        )
    conn.execute(
        """INSERT INTO price_history(code,material_cost,labor_cost,source,observed_at)
           VALUES(?,?,?,?,?)""",
        (code, material_cost, labor_cost, source, now),
    )
    conn.commit()


# ---------------------------------------------------------------------------
# Live scrapers
# ---------------------------------------------------------------------------

TPSO_REGION_URL = (
    "https://index.tpso.go.th/construction-material-prices/"
    "prices-building-materials/10"
)
MOC_URL = "http://www.indexpr.moc.go.th/PRICE_PRESENT/SelectCsi_month_REGION.asp?region=0"


def scrape_tpso() -> int:
    """Pull construction prices from the TPSO public site.

    Returns the number of items updated. The HTML structure can change;
    the selectors below are the defaults that work at time of writing.
    """
    try:
        import requests
        from bs4 import BeautifulSoup
    except ImportError:
        print("[scrape] Install deps first:  pip install requests beautifulsoup4")
        return 0

    updated = 0
    headers = {"User-Agent": "Mozilla/5.0 (ThaiConstructionTracker/1.0)"}

    for url in (TPSO_REGION_URL, MOC_URL):
        try:
            print(f"[scrape] GET {url}")
            r = requests.get(url, headers=headers, timeout=30)
            r.raise_for_status()
        except Exception as e:
            print(f"[scrape] failed: {e}")
            continue

        soup = BeautifulSoup(r.text, "html.parser")
        for table in soup.find_all("table"):
            rows = table.find_all("tr")
            for tr in rows:
                cells = [c.get_text(strip=True) for c in tr.find_all(["td", "th"])]
                if len(cells) < 3:
                    continue
                # Heuristic: find a numeric cell + a unit cell + a name cell
                price = None
                unit = None
                name_parts = []
                for c in cells:
                    c_clean = c.replace(",", "").replace("฿", "").strip()
                    try:
                        price = float(c_clean) if price is None else price
                        continue
                    except ValueError:
                        pass
                    if any(u in c for u in ["กก.", "ตัน", "ถุง", "ลบ.ม.",
                                            "ตร.ม.", "แผ่น", "ท่อน",
                                            "เมตร", "ม.", "ชิ้น", "อัน"]):
                        unit = c
                    else:
                        name_parts.append(c)
                if price and unit and name_parts:
                    name = " ".join(name_parts)[:120]
                    code = "TPSO-" + str(abs(hash(name)) % 10**7)
                    upsert_price(
                        code=code, name=name, unit=unit,
                        material_cost=price, source="TPSO", source_url=url,
                    )
                    updated += 1
    print(f"[scrape] updated {updated} live rows")
    return updated


# ---------------------------------------------------------------------------
# HTTP server / JSON API
# ---------------------------------------------------------------------------

class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):  # quieter logs
        sys.stderr.write("  %s\n" % (fmt % args))

    def _send_json(self, payload: Any, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, path: Path, ctype: str) -> None:
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/" or parsed.path == "/index.html":
            return self._send_file(DASHBOARD_PATH, "text/html; charset=utf-8")

        if parsed.path == "/api/materials":
            q = parse_qs(parsed.query)
            search = (q.get("q", [""])[0] or "").strip()
            category = (q.get("category", [""])[0] or "").strip()
            limit = int(q.get("limit", ["5000"])[0])
            conn = db()
            sql = ("SELECT code,name,category,unit,material_cost,labor_cost,"
                   "remark,source,source_url,last_updated FROM materials "
                   "WHERE 1=1 ")
            args: list[Any] = []
            if search:
                sql += "AND (name LIKE ? OR code LIKE ?) "
                args += [f"%{search}%", f"%{search}%"]
            if category:
                sql += "AND category = ? "
                args.append(category)
            sql += "ORDER BY last_updated DESC, code ASC LIMIT ?"
            args.append(limit)
            rows = [dict(r) for r in conn.execute(sql, args).fetchall()]
            return self._send_json({"count": len(rows), "items": rows})

        if parsed.path == "/api/categories":
            conn = db()
            cats = [r["category"] for r in conn.execute(
                "SELECT DISTINCT category FROM materials "
                "WHERE category IS NOT NULL ORDER BY category").fetchall()]
            return self._send_json(cats)

        if parsed.path == "/api/history":
            q = parse_qs(parsed.query)
            code = q.get("code", [""])[0]
            if not code:
                return self._send_json({"error": "code required"}, 400)
            conn = db()
            rows = [dict(r) for r in conn.execute(
                "SELECT material_cost,labor_cost,source,observed_at "
                "FROM price_history WHERE code=? "
                "ORDER BY observed_at DESC LIMIT 100", (code,)).fetchall()]
            return self._send_json(rows)

        if parsed.path == "/api/refresh":
            n = scrape_tpso()
            return self._send_json({"updated": n})

        if parsed.path == "/api/stats":
            conn = db()
            total = conn.execute(
                "SELECT COUNT(*) AS c FROM materials").fetchone()["c"]
            latest = conn.execute(
                "SELECT MAX(last_updated) AS m FROM materials").fetchone()["m"]
            return self._send_json({"total": total, "latest": latest})

        return self._send_json({"error": "not found"}, 404)


def serve(host="127.0.0.1", port=8787):
    print(f"Dashboard: http://{host}:{port}/")
    ThreadingHTTPServer((host, port), Handler).serve_forever()


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true",
                    help="scrape live sources before starting the server")
    ap.add_argument("--scrape-only", action="store_true",
                    help="scrape and exit (for scheduled cron / Task Scheduler)")
    ap.add_argument("--port", type=int, default=8787)
    args = ap.parse_args()

    seed_from_json()

    if args.refresh or args.scrape_only:
        scrape_tpso()

    if args.scrape_only:
        return

    serve(port=args.port)


if __name__ == "__main__":
    main()
