"""db_builder.py — Download Wahapedia CSV exports and build warhammer_data.db.

Run once (or to refresh data):
    python db_builder.py
"""
from __future__ import annotations

import csv
import io
import logging
import sqlite3
import urllib.request
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
log = logging.getLogger(__name__)

CSV_BASE = "https://wahapedia.ru/wh40k10ed/"
DATA_DIR = Path(__file__).resolve().parent / "data"
DB_PATH  = DATA_DIR / "warhammer_data.db"

CSV_FILES = [
    "Factions.csv",
    "Datasheets.csv",
    "Datasheets_models.csv",
    "Datasheets_wargear.csv",
    "Datasheets_models_cost.csv",
    "Datasheets_unit_composition.csv",
    "Datasheets_options.csv",
    "Datasheets_abilities.csv",
    "Datasheets_keywords.csv",
    "Datasheets_leader.csv",
    "Abilities.csv",
]


# ─────────────────────────────────────────────────────────────────────────────
#  Helpers
# ─────────────────────────────────────────────────────────────────────────────

def fetch_csv(filename: str) -> list[dict]:
    """Download a pipe-delimited, UTF-8-BOM CSV from Wahapedia and return list[dict]."""
    url = CSV_BASE + filename
    log.info("  Downloading %s …", filename)
    req = urllib.request.Request(url, headers={"User-Agent": "WH40k-ArmyBuilder/2.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        raw = resp.read().decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(raw), delimiter="|")
    rows: list[dict] = []
    for row in reader:
        # Strip trailing None/empty keys produced by trailing pipe in the CSVs
        cleaned = {k: (v or "").strip() for k, v in row.items() if k and k.strip()}
        rows.append(cleaned)
    return rows


# ─────────────────────────────────────────────────────────────────────────────
#  Schema
# ─────────────────────────────────────────────────────────────────────────────

_SCHEMA = """
CREATE TABLE IF NOT EXISTS factions (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, link TEXT
);
CREATE TABLE IF NOT EXISTS datasheets (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, faction_id TEXT,
    source_id TEXT, legend TEXT, role TEXT, loadout TEXT,
    transport TEXT, virtual TEXT, leader_head TEXT, leader_footer TEXT,
    damaged_w TEXT, damaged_description TEXT, link TEXT
);
CREATE TABLE IF NOT EXISTS datasheets_models (
    datasheet_id TEXT NOT NULL, line INTEGER,
    name TEXT, M TEXT, T TEXT, Sv TEXT, inv_sv TEXT, inv_sv_descr TEXT,
    W TEXT, Ld TEXT, OC TEXT, base_size TEXT, base_size_descr TEXT
);
CREATE TABLE IF NOT EXISTS datasheets_wargear (
    datasheet_id TEXT NOT NULL, line INTEGER, line_in_wargear INTEGER,
    dice TEXT, name TEXT, description TEXT,
    range TEXT, type TEXT, A TEXT, BS_WS TEXT, S TEXT, AP TEXT, D TEXT
);
CREATE TABLE IF NOT EXISTS datasheets_models_cost (
    datasheet_id TEXT NOT NULL, line INTEGER, description TEXT, cost TEXT
);
CREATE TABLE IF NOT EXISTS datasheets_unit_composition (
    datasheet_id TEXT NOT NULL, line INTEGER, description TEXT
);
CREATE TABLE IF NOT EXISTS datasheets_options (
    datasheet_id TEXT NOT NULL, line INTEGER, button TEXT, description TEXT
);
CREATE TABLE IF NOT EXISTS datasheets_abilities (
    datasheet_id TEXT NOT NULL, line INTEGER, ability_id TEXT,
    model TEXT, name TEXT, description TEXT, type TEXT, parameter TEXT
);
CREATE TABLE IF NOT EXISTS datasheets_keywords (
    datasheet_id TEXT NOT NULL, keyword TEXT, model TEXT, is_faction_keyword TEXT
);
CREATE TABLE IF NOT EXISTS datasheets_leader (
    leader_id TEXT NOT NULL, attached_id TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS abilities (
    id TEXT PRIMARY KEY, name TEXT, legend TEXT, faction_id TEXT, description TEXT
);

CREATE INDEX IF NOT EXISTS idx_ds_faction    ON datasheets(faction_id);
CREATE INDEX IF NOT EXISTS idx_dsm_ds        ON datasheets_models(datasheet_id);
CREATE INDEX IF NOT EXISTS idx_dswg_ds       ON datasheets_wargear(datasheet_id);
CREATE INDEX IF NOT EXISTS idx_dscost_ds     ON datasheets_models_cost(datasheet_id);
CREATE INDEX IF NOT EXISTS idx_dscomp_ds     ON datasheets_unit_composition(datasheet_id);
CREATE INDEX IF NOT EXISTS idx_dsopt_ds      ON datasheets_options(datasheet_id);
CREATE INDEX IF NOT EXISTS idx_dsab_ds       ON datasheets_abilities(datasheet_id);
CREATE INDEX IF NOT EXISTS idx_dskw_ds       ON datasheets_keywords(datasheet_id);
CREATE INDEX IF NOT EXISTS idx_dsl_leader    ON datasheets_leader(leader_id);
CREATE INDEX IF NOT EXISTS idx_dsl_attached  ON datasheets_leader(attached_id);
"""


def _create_schema(con: sqlite3.Connection) -> None:
    con.executescript(_SCHEMA)


# ─────────────────────────────────────────────────────────────────────────────
#  Population
# ─────────────────────────────────────────────────────────────────────────────

def _populate(con: sqlite3.Connection) -> None:
    log.info("Downloading and inserting CSV data…")

    # Factions
    rows = fetch_csv("Factions.csv")
    con.execute("DELETE FROM factions")
    con.executemany(
        "INSERT OR REPLACE INTO factions (id, name, link) VALUES (?,?,?)",
        [(r["id"], r["name"], r.get("link", "")) for r in rows if r.get("id")],
    )
    log.info("  factions: %d", len(rows))

    # Datasheets
    rows = fetch_csv("Datasheets.csv")
    con.execute("DELETE FROM datasheets")
    con.executemany(
        "INSERT OR REPLACE INTO datasheets VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        [
            (
                r["id"], r["name"], r.get("faction_id", ""), r.get("source_id", ""),
                r.get("legend", ""), r.get("role", ""), r.get("loadout", ""),
                r.get("transport", ""), r.get("virtual", ""),
                r.get("leader_head", ""), r.get("leader_footer", ""),
                r.get("damaged_w", ""), r.get("damaged_description", ""), r.get("link", ""),
            )
            for r in rows if r.get("id")
        ],
    )
    log.info("  datasheets: %d", len(rows))

    # Models (stats)
    rows = fetch_csv("Datasheets_models.csv")
    con.execute("DELETE FROM datasheets_models")
    con.executemany(
        "INSERT INTO datasheets_models VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
        [
            (
                r["datasheet_id"], r.get("line", 0), r.get("name", ""),
                r.get("M", ""), r.get("T", ""), r.get("Sv", ""),
                r.get("inv_sv", ""), r.get("inv_sv_descr", ""),
                r.get("W", ""), r.get("Ld", ""), r.get("OC", ""),
                r.get("base_size", ""), r.get("base_size_descr", ""),
            )
            for r in rows if r.get("datasheet_id")
        ],
    )
    log.info("  models: %d", len(rows))

    # Wargear (weapons)
    rows = fetch_csv("Datasheets_wargear.csv")
    con.execute("DELETE FROM datasheets_wargear")
    con.executemany(
        "INSERT INTO datasheets_wargear VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
        [
            (
                r["datasheet_id"], r.get("line", 0), r.get("line_in_wargear", 0),
                r.get("dice", ""), r.get("name", ""), r.get("description", ""),
                r.get("range", ""), r.get("type", ""), r.get("A", ""),
                r.get("BS_WS", ""), r.get("S", ""), r.get("AP", ""), r.get("D", ""),
            )
            for r in rows if r.get("datasheet_id")
        ],
    )
    log.info("  wargear: %d", len(rows))

    # Models cost (points)
    rows = fetch_csv("Datasheets_models_cost.csv")
    con.execute("DELETE FROM datasheets_models_cost")
    con.executemany(
        "INSERT INTO datasheets_models_cost VALUES (?,?,?,?)",
        [
            (r["datasheet_id"], r.get("line", 0), r.get("description", ""), r.get("cost", ""))
            for r in rows if r.get("datasheet_id")
        ],
    )
    log.info("  models_cost: %d", len(rows))

    # Unit composition (text descriptions)
    rows = fetch_csv("Datasheets_unit_composition.csv")
    con.execute("DELETE FROM datasheets_unit_composition")
    con.executemany(
        "INSERT INTO datasheets_unit_composition VALUES (?,?,?)",
        [
            (r["datasheet_id"], r.get("line", 0), r.get("description", ""))
            for r in rows if r.get("datasheet_id")
        ],
    )
    log.info("  unit_composition: %d", len(rows))

    # Wargear options (rule text)
    rows = fetch_csv("Datasheets_options.csv")
    con.execute("DELETE FROM datasheets_options")
    con.executemany(
        "INSERT INTO datasheets_options VALUES (?,?,?,?)",
        [
            (r["datasheet_id"], r.get("line", 0), r.get("button", ""), r.get("description", ""))
            for r in rows if r.get("datasheet_id")
        ],
    )
    log.info("  wargear_options: %d", len(rows))

    # Abilities
    rows = fetch_csv("Datasheets_abilities.csv")
    con.execute("DELETE FROM datasheets_abilities")
    con.executemany(
        "INSERT INTO datasheets_abilities VALUES (?,?,?,?,?,?,?,?)",
        [
            (
                r["datasheet_id"], r.get("line", 0), r.get("ability_id", ""),
                r.get("model", ""), r.get("name", ""), r.get("description", ""),
                r.get("type", ""), r.get("parameter", ""),
            )
            for r in rows if r.get("datasheet_id")
        ],
    )
    log.info("  abilities_ds: %d", len(rows))

    # Keywords
    rows = fetch_csv("Datasheets_keywords.csv")
    con.execute("DELETE FROM datasheets_keywords")
    con.executemany(
        "INSERT INTO datasheets_keywords VALUES (?,?,?,?)",
        [
            (r["datasheet_id"], r.get("keyword", ""), r.get("model", ""), r.get("is_faction_keyword", "false"))
            for r in rows if r.get("datasheet_id")
        ],
    )
    log.info("  keywords: %d", len(rows))

    # Leaders
    rows = fetch_csv("Datasheets_leader.csv")
    con.execute("DELETE FROM datasheets_leader")
    con.executemany(
        "INSERT INTO datasheets_leader VALUES (?,?)",
        [
            (r["leader_id"], r["attached_id"])
            for r in rows if r.get("leader_id") and r.get("attached_id")
        ],
    )
    log.info("  leaders: %d", len(rows))

    # Shared abilities lookup
    rows = fetch_csv("Abilities.csv")
    con.execute("DELETE FROM abilities")
    con.executemany(
        "INSERT OR REPLACE INTO abilities (id, name, legend, faction_id, description) VALUES (?,?,?,?,?)",
        [
            (r["id"], r.get("name", ""), r.get("legend", ""), r.get("faction_id", ""), r.get("description", ""))
            for r in rows if r.get("id")
        ],
    )
    log.info("  shared_abilities: %d", len(rows))


# ─────────────────────────────────────────────────────────────────────────────
#  Public API
# ─────────────────────────────────────────────────────────────────────────────

def build_db() -> Path:
    """Download all Wahapedia CSVs and (re)build the SQLite database."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    log.info("Building %s …", DB_PATH)
    con = sqlite3.connect(DB_PATH)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    try:
        _create_schema(con)
        _populate(con)
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()
    log.info("Database ready: %s", DB_PATH)
    return DB_PATH


if __name__ == "__main__":
    build_db()
