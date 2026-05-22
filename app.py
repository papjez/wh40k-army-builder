"""
Warhammer 40k Army Builder — Streamlit UI.
"""

from __future__ import annotations

import base64
import json
import re
import sqlite3
import uuid
from collections import Counter
from pathlib import Path
from urllib.parse import quote_plus

import streamlit as st


DB_PATH  = Path(__file__).resolve().parent / "data" / "warhammer_data.db"

_HTML_RE = re.compile(r"<[^>]+>", re.S)

def _sh(text: str) -> str:
    """Strip HTML tags and collapse whitespace."""
    return re.sub(r"\s+", " ", _HTML_RE.sub("", text or "")).strip()


def _html_to_md(html: str) -> str:
    """Convert Wahapedia HTML ability description to clean Markdown.

    Processes (in order):
      1. <span class="kwb">KEYWORD</span>  →  **KEYWORD**
      2. Other <span> wrappers             →  content only
      3. <strong>/<b>                      →  **bold**
      4. <li>content</li>                  →  \\n* content
      5. <ul>/<ol> containers              →  \\n separator
      6. <br>                              →  \\n
      7. <p> blocks                        →  \\n\\n
      8. All remaining tags stripped
      9. HTML entities decoded
     10. Whitespace normalised

    The returned string is safe for st.markdown() without unsafe_allow_html.
    """
    if not html or html in ("N/A", ""):
        return html or ""

    t = html

    # 1. Keyword spans → **KEYWORD**  (must run before generic span strip)
    t = re.sub(r'<span[^>]+class=["\']kwb["\'][^>]*>(.*?)</span>',
               r'**\1**', t, flags=re.I | re.S)

    # 2. Strip other span wrappers (keep content)
    t = re.sub(r'<span[^>]*>(.*?)</span>', r'\1', t, flags=re.I | re.S)

    # 3. Bold / strong → **...**
    t = re.sub(r'<strong[^>]*>(.*?)</strong>', r'**\1**', t, flags=re.I | re.S)
    t = re.sub(r'<b[^>]*>(.*?)</b>',          r'**\1**', t, flags=re.I | re.S)

    # 4. List items → bullet points  (strip any residual inner HTML from content)
    def _li_to_bullet(m: re.Match) -> str:
        content = re.sub(r"<[^>]+>", "", m.group(1)).strip()
        return f"\n* {content}"
    t = re.sub(r'<li[^>]*>(.*?)</li>', _li_to_bullet, t, flags=re.I | re.S)

    # 5. List containers
    t = re.sub(r'</?[uo]l[^>]*>', '\n', t, flags=re.I)

    # 6. Line breaks
    t = re.sub(r'<br\s*/?>', '\n', t, flags=re.I)

    # 7. Paragraphs
    t = re.sub(r'<p[^>]*>',  '',    t, flags=re.I)
    t = re.sub(r'</p>',      '\n\n', t, flags=re.I)

    # 8. Strip remaining tags
    t = re.sub(r'<[^>]+>', '', t)

    # 9. HTML entities
    for ent, ch in [('&nbsp;', '\u00a0'), ('&amp;', '&'), ('&lt;', '<'),
                    ('&gt;', '>'), ('&#39;', "'"), ('&quot;', '"')]:
        t = t.replace(ent, ch)

    # 10. Collapse empty bold pairs (e.g. **** from adjacent tags)
    t = re.sub(r'\*{4,}', '', t)

    # Normalize whitespace
    t = re.sub(r'[ \t]+',   ' ', t)
    t = re.sub(r' *\n *',  '\n', t)
    t = re.sub(r'\n{3,}', '\n\n', t)

    return t.strip()


STAT_KEYS = ("M", "T", "SV", "W", "LD", "OC")

# ── colour palette ────────────────────────────────────────────────────────────
_C_BG_DARK   = "#0e1117"
_C_BORDER    = "#2a2d35"
_C_HEADER_BG = "#161b22"
_C_CORE      = "#9966cc"
_C_FACTION   = "#3399cc"
_C_UNIT      = "#55aa77"
_C_KW_UNIT   = "#2a3f6a"
_C_KW_FACT   = "#4a2a6a"


# ═══════════════════════════════════════════════════════════════════════════════
#  Global styles (screen + print)
# ═══════════════════════════════════════════════════════════════════════════════

_GLOBAL_CSS = """
<style>
/* ══ Screen styles ═══════════════════════════════════════════════════════════ */

/* Wahapedia keyword spans (e.g. INFANTRY, AELDARI) */
.kwb {
  font-weight: 700;
  color: #b8d4ff;
  letter-spacing: .03em;
}

/* Rich-text container for Unit Ability descriptions */
.ab-richtext {
  font-size: 0.82em;
  color: #aab;
  line-height: 1.65;
  margin-top: 5px;
  white-space: normal;
  word-wrap: break-word;
}
.ab-richtext ul, .ab-richtext ol {
  margin: 4px 0 4px 18px;
  padding: 0;
}
.ab-richtext li { margin: 2px 0; }
.ab-richtext b, .ab-richtext strong { color: #ddeeff; font-weight: 700; }
.ab-richtext br { display: block; margin: 3px 0; }

/* ══ @media print ════════════════════════════════════════════════════════════ */
/* W trybie druku Python nie generuje sidebara ani UI — CSS zajmuje się tylko  */
/* layoutem kart jednostek.                                                    */
@media print {

  /* ── 1. Page setup ─────────────────────────────────────────────────────── */
  @page { size: A4 portrait; margin: 10mm 12mm; }

  /* ── 2. Base font ───────────────────────────────────────────────────────── */
  html, body {
    font-size:   10pt  !important;
    line-height: 1.35  !important;
    background:  white !important;
    color:       #111  !important;
  }

  /* ── 3. Ukryj przycisk "Wróć" i wszelkie pozostałości Streamlita ─────────── */
  button, .stButton, header, footer, #MainMenu,
  [data-testid="stHeader"], [data-testid="stToolbar"],
  [data-testid="stDecoration"], [data-testid="stStatusWidget"] {
    display: none !important;
  }

  /* ── 4. Pełna szerokość, zero marginesów ────────────────────────────────── */
  .block-container,
  .main .block-container {
    max-width:   100% !important;
    width:       100% !important;
    padding:     0    !important;
    margin:      0    !important;
  }

  /* ── 5. Page-break helpers ─────────────────────────────────────────────── */
  .pu-card {
    page-break-after: always !important;
    break-after:      page   !important;
    padding:          8px 0  !important;
    width:            100%   !important;
    box-sizing:       border-box !important;
  }
  .pu-card:last-child {
    page-break-after: auto !important;
    break-after:      auto !important;
  }
  .pu-inner {
    page-break-inside: avoid !important;
    break-inside:      avoid !important;
  }

  /* ── 8. White background / black text everywhere in card ───────────────── */
  .pu-card,
  .pu-card * {
    background: white !important;
    color:      #111  !important;
  }

  /* ── 9. Stats row: keep horizontal, wrap if needed ─────────────────────── */
  .pu-stats-row {
    display:   flex       !important;
    flex-wrap: wrap       !important;
    width:     100%       !important;
    gap:       0          !important;
  }
  .pu-stats-row td {
    flex:       1         !important;
    min-width:  40px      !important;
  }

  /* ── 10. Two-column body: weapons left, abilities right ─────────────────── */
  .pu-body {
    display:   flex             !important;
    gap:       12px             !important;
    width:     100%             !important;
    box-sizing: border-box      !important;
    align-items: flex-start     !important;
  }
  .pu-col-weapons   { flex: 3 !important; min-width: 0 !important; }
  .pu-col-abilities { flex: 2 !important; min-width: 0 !important; }

  /* ── 11. Tables: full width, no clipping, visible borders ──────────────── */
  .pu-card table,
  .pu-card .pu-weapons-table {
    width:           100%     !important;
    max-width:       100%     !important;
    border-collapse: collapse !important;
    table-layout:    fixed    !important;
    overflow:        visible  !important;
  }

  /* wrapper divs that add scrollbars on screen */
  .pu-card div[style*="overflow"] {
    overflow: visible !important;
  }

  /* ── 12. Cell text: always wrap, never truncate ─────────────────────────── */
  .pu-card td,
  .pu-card th {
    border:      1px solid #bbb    !important;
    padding:     3px 6px           !important;
    white-space: normal            !important;
    word-wrap:   break-word        !important;
    word-break:  break-word        !important;
    overflow:    visible           !important;
    vertical-align: top            !important;
    font-size:   9pt               !important;
  }
  .pu-card th {
    background:  #ebebeb !important;
    font-weight: bold    !important;
    font-size:   8pt     !important;
    text-transform: uppercase !important;
  }

  /* weapon name column: wider, wraps gracefully */
  .pu-card td.pu-td-name {
    min-width:  90px  !important;
    max-width:  160px !important;
    font-weight: 600  !important;
  }
  /* stat columns: narrow, no-wrap */
  .pu-card td.pu-td-stat {
    text-align:  center     !important;
    white-space: nowrap     !important;
    min-width:   28px       !important;
    max-width:   48px       !important;
  }
  /* special-rules column: wide, wraps */
  .pu-card td.pu-td-rules {
    max-width:   200px      !important;
    font-size:   8pt        !important;
    color:       #333       !important;
  }

  /* ── 13. Abilities ─────────────────────────────────────────────────────── */
  .pu-ability {
    border-left:       3px solid #555 !important;
    padding:           3px 7px        !important;
    margin-bottom:     3px            !important;
    page-break-inside: avoid          !important;
    break-inside:      avoid          !important;
    font-size:         8.5pt          !important;
  }
  .pu-ab-core    { border-left-color: #7700cc !important; }
  .pu-ab-faction { border-left-color: #0066aa !important; }
  .pu-ab-unit    { border-left-color: #226622 !important; }

  .pu-ability .pu-ab-desc {
    font-size:   8pt  !important;
    line-height: 1.4  !important;
    color:       #333 !important;
    white-space: normal    !important;
    word-wrap:   break-word !important;
  }
  /* Keyword spans and list formatting inside print ability descriptions */
  .kwb { font-weight: 700 !important; color: #111 !important; }
  .pu-ab-desc ul, .pu-ab-desc ol {
    margin: 3px 0 3px 14px !important;
    padding: 0 !important;
  }
  .pu-ab-desc li { margin: 1px 0 !important; line-height: 1.5 !important; }
  .pu-ab-desc b, .pu-ab-desc strong { font-weight: 700 !important; }

  /* ── 14. Section labels ────────────────────────────────────────────────── */
  .pu-section-label {
    font-size:      7.5pt  !important;
    font-weight:    700    !important;
    text-transform: uppercase !important;
    letter-spacing: .08em  !important;
    color:          #555   !important;
    border-bottom:  1px solid #ccc !important;
    padding-bottom: 2px    !important;
    margin:         8px 0 3px !important;
  }

  /* ── 15. Keywords / footer ─────────────────────────────────────────────── */
  .pu-keywords {
    font-size:  7.5pt !important;
    color:      #444  !important;
    margin-top: 6px   !important;
  }
}
</style>
"""


def inject_global_styles() -> None:
    st.markdown(_GLOBAL_CSS, unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════════
#  Data helpers
# ═══════════════════════════════════════════════════════════════════════════════

@st.cache_data(show_spinner=False)
def load_factions_from_db(cache_buster: str = "") -> list[dict]:
    """Return all factions as list[{id, name}] sorted by name."""
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    rows = con.execute("SELECT id, name FROM factions ORDER BY name").fetchall()
    con.close()
    return [{"id": r["id"], "name": r["name"]} for r in rows]


@st.cache_data(show_spinner=False)
def load_units_from_db(faction_id: str, cache_buster: str = "") -> list[dict]:
    """Load all non-virtual datasheets for *faction_id* from SQLite."""
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row

    f_row = con.execute("SELECT name FROM factions WHERE id=?", (faction_id,)).fetchone()
    faction_name: str = f_row["name"] if f_row else faction_id

    sheets = con.execute(
        "SELECT * FROM datasheets "
        "WHERE faction_id=? AND COALESCE(virtual,'false')!='true' "
        "ORDER BY name",
        (faction_id,),
    ).fetchall()

    if not sheets:
        con.close()
        return []

    all_ids = [s["id"] for s in sheets]
    ph = ",".join("?" * len(all_ids))

    def _group(rows: list, key: str = "datasheet_id") -> dict:
        d: dict = {}
        for r in rows:
            d.setdefault(r[key], []).append(dict(r))
        return d

    models_by   = _group(con.execute(f"SELECT * FROM datasheets_models WHERE datasheet_id IN ({ph}) ORDER BY datasheet_id, CAST(line AS INTEGER)", all_ids).fetchall())
    wargear_by  = _group(con.execute(f"SELECT * FROM datasheets_wargear WHERE datasheet_id IN ({ph}) ORDER BY datasheet_id, CAST(line AS INTEGER), CAST(line_in_wargear AS INTEGER)", all_ids).fetchall())
    costs_by    = _group(con.execute(f"SELECT * FROM datasheets_models_cost WHERE datasheet_id IN ({ph}) ORDER BY datasheet_id, CAST(line AS INTEGER)", all_ids).fetchall())
    comp_by     = _group(con.execute(f"SELECT * FROM datasheets_unit_composition WHERE datasheet_id IN ({ph}) ORDER BY datasheet_id, CAST(line AS INTEGER)", all_ids).fetchall())
    opts_by     = _group(con.execute(f"SELECT * FROM datasheets_options WHERE datasheet_id IN ({ph}) ORDER BY datasheet_id, CAST(line AS INTEGER)", all_ids).fetchall())
    abilities_by = _group(con.execute(f"SELECT * FROM datasheets_abilities WHERE datasheet_id IN ({ph}) ORDER BY datasheet_id, CAST(line AS INTEGER)", all_ids).fetchall())
    keywords_by = _group(con.execute(f"SELECT * FROM datasheets_keywords WHERE datasheet_id IN ({ph})", all_ids).fetchall())

    ab_lookup = {
        r["id"]: dict(r)
        for r in con.execute("SELECT id, name, faction_id, description FROM abilities").fetchall()
    }
    all_ds_names = {r["id"]: r["name"] for r in con.execute("SELECT id, name FROM datasheets").fetchall()}

    # leader_id → list of attached unit names
    leaders_for: dict[str, list[str]] = {}
    for r in con.execute(
        f"SELECT leader_id, attached_id FROM datasheets_leader WHERE leader_id IN ({ph})", all_ids
    ).fetchall():
        leaders_for.setdefault(r["leader_id"], []).append(
            all_ds_names.get(r["attached_id"], r["attached_id"])
        )

    con.close()

    return [
        _build_unit(
            dict(sheet), faction_name,
            models_by.get(sheet["id"], []),
            wargear_by.get(sheet["id"], []),
            costs_by.get(sheet["id"], []),
            comp_by.get(sheet["id"], []),
            opts_by.get(sheet["id"], []),
            abilities_by.get(sheet["id"], []),
            keywords_by.get(sheet["id"], []),
            leaders_for.get(sheet["id"]),
            ab_lookup,
        )
        for sheet in sheets
    ]


def _build_unit(
    sheet: dict,
    faction_name: str,
    models: list[dict],
    wargear: list[dict],
    costs: list[dict],
    comp: list[dict],
    opts: list[dict],
    raw_abilities: list[dict],
    keywords: list[dict],
    leader_targets: list[str] | None,
    ab_lookup: dict[str, dict],
) -> dict:
    uid = sheet["id"]

    # ── Stats from first model ─────────────────────────────────────────────
    stats = {k: "—" for k in ("M", "T", "SV", "W", "LD", "OC")}
    inv_save: str | None = None
    base_size: str | None = None
    if models:
        m = models[0]
        stats.update({
            "M":  m.get("M")  or "—",
            "T":  m.get("T")  or "—",
            "SV": m.get("Sv") or "—",
            "W":  m.get("W")  or "—",
            "LD": m.get("Ld") or "—",
            "OC": m.get("OC") or "—",
        })
        inv_save  = m.get("inv_sv")  or None
        base_size = m.get("base_size") or None

    # ── Weapons ───────────────────────────────────────────────────────────
    # Deduplication is kept per-category so that a weapon with the same name
    # can legally appear in both Ranged and Melee tables (e.g. "Hand of Dominion"
    # on Roboute Guilliman).
    ranged_weapons: list[dict] = []
    melee_weapons:  list[dict] = []
    seen_ranged: set[str] = set()
    seen_melee:  set[str] = set()
    for wg in wargear:
        name = (wg.get("name") or "").strip()
        if not name:
            continue
        ab_list = [a.strip() for a in (wg.get("description") or "").split(",") if a.strip()]
        entry: dict = {
            "name":  name,
            "range": wg.get("range") or "—",
            "A":     wg.get("A")     or "—",
            "S":     wg.get("S")     or "—",
            "AP":    wg.get("AP")    or "—",
            "D":     wg.get("D")     or "—",
            "abilities": ab_list,
        }
        if (wg.get("type") or "").strip().lower() == "ranged":
            if name not in seen_ranged:
                seen_ranged.add(name)
                entry["BS"] = wg.get("BS_WS") or "—"
                ranged_weapons.append(entry)
        else:
            if name not in seen_melee:
                seen_melee.add(name)
                entry["WS"] = wg.get("BS_WS") or "—"
                melee_weapons.append(entry)

    # ── Points costs ──────────────────────────────────────────────────────
    points_costs: list[dict] = []
    for c in costs:
        try:
            pts = int(c.get("cost") or 0)
        except (ValueError, TypeError):
            pts = 0
        points_costs.append({"models": c.get("description", ""), "points": pts})
    cheapest: int | None = min((c["points"] for c in points_costs), default=None)

    # ── Composition text ──────────────────────────────────────────────────
    comp_desc = " ".join(c.get("description", "") for c in comp).strip() or None
    composition = {"description": comp_desc, "costs": points_costs} if (comp_desc or points_costs) else None

    # ── Wargear options (rules text, HTML stripped) ───────────────────────
    opt_parts = [_sh(o.get("description", "")) for o in opts if o.get("description")]
    wargear_rules: str | None = " | ".join(p for p in opt_parts if p) or None

    # ── Available weapons list ────────────────────────────────────────────
    available_weapons = sorted({(wg.get("name") or "").strip() for wg in wargear if wg.get("name")})

    # ── Abilities ─────────────────────────────────────────────────────────
    # Classification (in order of precedence):
    #   Core    — type == "Core" in datasheets_abilities  (reliable DB tag)
    #   Faction — type == "Faction"  OR  shared Ability has faction_id set
    #             (faction_id in Abilities.csv → faction-wide rule)
    #   Unit    — everything else (Datasheet, Wargear, Wargear profile, …)
    #
    # Parameters (e.g. "D3" / "2") from the parameter column are appended to
    # the name so "Deadly Demise D3" and "Firing Deck 2" display correctly.
    abilities_list: list[dict] = []
    for ab in raw_abilities:
        ab_id = (ab.get("ability_id") or "").strip()
        name  = (ab.get("name")        or "").strip()
        desc  = (ab.get("description") or "").strip()
        param = (ab.get("parameter")   or "").strip()
        atype = (ab.get("type")        or "Datasheet").strip()

        if ab_id and ab_id in ab_lookup:
            shared = ab_lookup[ab_id]
            if not name:
                name = (shared.get("name") or "").strip()
            if not desc:
                desc = (shared.get("description") or "").strip()
            # Shared ability tagged with a faction_id → faction-wide rule
            if atype != "Core" and (shared.get("faction_id") or "").strip():
                atype = "Faction"

        if not name:
            continue

        # Append numeric/string parameter to name (e.g. "Firing Deck 2", "Deadly Demise D3")
        if param:
            name = f"{name} {param}"

        # Map to one of three display categories; anything unrecognised → Unit
        if atype == "Core":
            mapped = "Core"
        elif atype == "Faction":
            mapped = "Faction"
        else:
            mapped = "Unit"

        # Core / Faction: only the name is shown → description not needed.
        # Unit: preserve raw HTML from Wahapedia so <ul>/<li>/<b>/<span> render.
        stored_desc = desc if mapped == "Unit" else ""

        abilities_list.append({
            "name":        _sh(name),
            "type":        mapped,    # display bucket: Core / Faction / Unit
            "subtype":     atype,     # original DB type: Datasheet, Primarch, …
            "description": stored_desc,
        })

    # ── Keywords ──────────────────────────────────────────────────────────
    unit_kws    = [k["keyword"] for k in keywords if k.get("is_faction_keyword", "false").lower() != "true" and k.get("keyword")]
    faction_kws = [k["keyword"] for k in keywords if k.get("is_faction_keyword", "false").lower() == "true"  and k.get("keyword")]

    return {
        "id":                uid,
        "name":              sheet["name"],
        "faction":           faction_name,
        "keywords":          unit_kws,
        "faction_keywords":  faction_kws,
        "points":            cheapest,
        "points_costs":      points_costs,
        "stats":             stats,
        "invulnerable_save": inv_save,
        "ranged_weapons":    ranged_weapons,
        "melee_weapons":     melee_weapons,
        "abilities":         abilities_list,
        "leader":            leader_targets,
        "transport_capacity": sheet.get("transport") or None,
        "composition":       composition,
        "wargear_rules":     wargear_rules,
        "available_weapons": available_weapons,
        "base_size":         base_size,
        "notes":             None,
    }


def init_session_state() -> None:
    if "roster" not in st.session_state:
        st.session_state.roster = []
    if "selected_unit" not in st.session_state:
        st.session_state.selected_unit = None
    if "selected_instance" not in st.session_state:
        st.session_state.selected_instance = None   # instance_id of the selected roster entry
    if "_roster_normalized" not in st.session_state:
        st.session_state._roster_normalized = False
    if "_roster_seq" not in st.session_state:
        # Initialise above any existing instance_ids so imports never cause collisions
        existing_ids = [
            e["instance_id"] for e in st.session_state.get("roster", [])
            if isinstance(e.get("instance_id"), int)
        ]
        st.session_state._roster_seq = max(existing_ids, default=0)
    if "warlord_id" not in st.session_state:
        st.session_state.warlord_id = None
    if "print_mode" not in st.session_state:
        st.session_state.print_mode = False
    if "ally_units" not in st.session_state:
        st.session_state.ally_units = {}         # uid → unit dict for non-primary-faction units
    if "selected_faction" not in st.session_state:
        st.session_state.selected_faction = None


def _normalize_roster_seq() -> None:
    """Assign fresh UUID instance_ids to any roster entry that is missing one."""
    for entry in st.session_state.roster:
        if not entry.get("instance_id"):
            entry["instance_id"] = uuid.uuid4().hex
        # Strip HTML that may be present in models from older exports
        if entry.get("models"):
            entry["models"] = re.sub(r"<[^>]+>", "", entry["models"])


def units_by_id(units: list[dict]) -> dict[str, dict]:
    return {u["id"]: u for u in units}


def units_name_lookup(units: list[dict]) -> dict[str, str]:
    """Lowercase unit name → unit_id, for fuzzy navigation matching."""
    return {u["name"].lower(): u["id"] for u in units}


def find_unit_id(name: str, name_to_id: dict[str, str]) -> str | None:
    """Return unit_id for *name*, with fallback to partial/substring match."""
    key = name.strip().lower()
    if key in name_to_id:
        return name_to_id[key]
    for unit_name, uid in name_to_id.items():
        if key == unit_name:
            return uid
        if key in unit_name or unit_name in key:
            return uid
    return None


def extract_transport_units(text: str, name_to_id: dict[str, str]) -> list[tuple[str, str]]:
    """Scan transport-capacity prose for known unit names; return (display_name, uid) pairs."""
    text_lower = text.lower()
    found: list[tuple[str, str]] = []
    seen: set[str] = set()
    for name, uid in name_to_id.items():
        if len(name) > 3 and name in text_lower and uid not in seen:
            found.append((name.title(), uid))
            seen.add(uid)
    found.sort(key=lambda t: t[0])
    return found


def roster_total_points(roster: list[dict], _lookup: dict | None = None) -> int:
    """Sum points from roster entries.  Each entry: {"uid": str, "points": int, "models": str}."""
    return sum(e.get("points", 0) for e in roster if isinstance(e, dict))


def _filter_weapons(
    weapons: list[dict],
    selected_weapons: dict[str, int] | None,
) -> list[dict]:
    """Return weapons whose names are in selected_weapons (keyed by name).

    Falls back to all weapons when selected_weapons is None or empty so that
    a card is never accidentally left blank.
    """
    if not selected_weapons:
        return weapons
    filtered = [w for w in weapons if w.get("name") in selected_weapons]
    return filtered if filtered else weapons


def _get_instance_weapons(
    roster: list[dict],
    instance_id: int | None,
) -> dict[str, int] | None:
    """Return selected_weapons dict for one specific roster instance.

    Returns None (= show all) when instance not found or has no selection.
    """
    if instance_id is None:
        return None
    for e in roster:
        if e.get("instance_id") == instance_id:
            sw = e.get("selected_weapons") or {}
            return sw if sw else None
    return None


def _union_selected_weapons(roster: list[dict], uid: str) -> dict[str, int] | None:
    """Merge selected_weapons from ALL entries for uid — used by the print view.

    Returns None (= show all) when no entry has a non-empty selection.
    """
    merged: dict[str, int] = {}
    for e in roster:
        if e["uid"] == uid:
            for wname, qty in (e.get("selected_weapons") or {}).items():
                merged[wname] = merged.get(wname, 0) + qty
    return merged if merged else None


# ═══════════════════════════════════════════════════════════════════════════════
#  HTML building blocks
# ═══════════════════════════════════════════════════════════════════════════════

def _section_label(title: str) -> str:
    """Styled section divider label."""
    return (
        f'<div style="margin:20px 0 8px; padding-bottom:4px; '
        f'border-bottom:1px solid {_C_BORDER}; font-size:0.72em; font-weight:700; '
        f'letter-spacing:.12em; text-transform:uppercase; color:#778;">'
        f'{title}</div>'
    )


def _kw_pill(text: str, bg: str) -> str:
    return (
        f'<span style="display:inline-block; margin:2px 4px 2px 0; padding:2px 10px; '
        f'border-radius:12px; background:{bg}; font-size:0.76em; font-weight:600; '
        f'letter-spacing:.04em; color:#cce;">{text}</span>'
    )


def _ability_badge(label: str, color: str) -> str:
    return (
        f'<span style="font-size:0.68em; font-weight:700; padding:1px 7px; '
        f'border-radius:8px; background:{color}22; border:1px solid {color}; '
        f'color:{color}; margin-right:6px; vertical-align:middle; '
        f'letter-spacing:.06em;">{label.upper()}</span>'
    )


# ── Weapons table ─────────────────────────────────────────────────────────────

_TH = (
    f'padding:5px 10px; border-bottom:2px solid #444; text-align:left; '
    f'white-space:nowrap; font-size:0.78em; font-weight:700; letter-spacing:.08em; '
    f'background:{_C_HEADER_BG}; text-transform:uppercase; color:#99aacc;'
)
_TD_BASE   = 'padding:5px 10px; border-bottom:1px solid #242831; vertical-align:top; font-size:0.86em;'
_TD_NAME   = _TD_BASE + ' font-weight:600; min-width:140px; white-space:normal; word-wrap:break-word;'
_TD_STAT   = _TD_BASE + ' text-align:center; white-space:nowrap;'
_TD_RULES  = _TD_BASE + ' white-space:normal; word-wrap:break-word; color:#aac; max-width:260px;'


def render_weapons_html(
    weapons: list[dict],
    melee: bool = False,
    quantities: dict[str, int] | None = None,
) -> str:
    if not weapons:
        return ""
    skill = "WS" if melee else "BS"
    headers = ["Weapon", "Range", "A", skill, "S", "AP", "D", "Special Rules"]

    ths = "".join(f'<th style="{_TH}">{h}</th>' for h in headers)
    rows = ""
    for w in weapons:
        raw_abilities = w.get("abilities", [])
        rules = ", ".join(raw_abilities) if raw_abilities else "—"
        wname = w.get("name", "—")
        if quantities is not None and isinstance(quantities, dict):
            qty = quantities.get(wname, 0)
            if qty <= 0:
                continue
            display_name = f"{qty}× {wname}"
        else:
            display_name = wname
        cells = [
            (display_name, _TD_NAME),
            (w.get("range", "—"), _TD_STAT),
            (w.get("A",     "—"), _TD_STAT),
            (w.get(skill,   "—"), _TD_STAT),
            (w.get("S",     "—"), _TD_STAT),
            (w.get("AP",    "—"), _TD_STAT),
            (w.get("D",     "—"), _TD_STAT),
            (rules,               _TD_RULES),
        ]
        tds = "".join(f'<td style="{s}">{v}</td>' for v, s in cells)
        rows += f"<tr>{tds}</tr>"

    return (
        f'<div style="overflow-x:auto;">'
        f'<table style="width:100%; border-collapse:collapse; border-radius:6px; overflow:hidden;">'
        f'<thead><tr>{ths}</tr></thead>'
        f'<tbody>{rows}</tbody>'
        f'</table></div>'
    )


# ── Abilities list ────────────────────────────────────────────────────────────

_AB_TYPE_CFG = {
    "Core":    (_C_CORE,    "#1e1528"),
    "Faction": (_C_FACTION, "#111d28"),
    "Unit":    (_C_UNIT,    "#111e18"),
}


def render_abilities_html(abilities: list[dict]) -> str:
    """Return compact HTML rows for Core and Faction abilities only.

    Unit abilities are rendered separately via _render_unit_abilities_st()
    so that block-level Wahapedia HTML (<ul>, <li>, <b>) renders correctly
    in Streamlit — block elements break when embedded in a single large
    st.markdown string.
    """
    if not abilities:
        return ""

    core_abs    = [ab for ab in abilities if ab.get("type") == "Core"]
    faction_abs = [ab for ab in abilities if ab.get("type") == "Faction"]

    def _label_row(label: str, color: str, bg: str, names: list[str]) -> str:
        return (
            f'<div style="padding:4px 12px; margin-bottom:3px; border-radius:5px; '
            f'background:{bg}; border-left:3px solid {color}99; font-size:0.84em; '
            f'line-height:1.7;">'
            f'<span style="font-weight:700; color:{color}; letter-spacing:.06em; '
            f'margin-right:8px;">{label}</span>'
            f'<span style="color:#ccd;">{", ".join(names)}</span>'
            f'</div>'
        )

    blocks: list[str] = []
    if core_abs:
        blocks.append(_label_row("CORE", _AB_TYPE_CFG["Core"][0], "#1e1528",
                                 [ab["name"] for ab in core_abs]))
    if faction_abs:
        blocks.append(_label_row("FACTION", _AB_TYPE_CFG["Faction"][0], "#111d28",
                                 [ab["name"] for ab in faction_abs]))
    return "\n".join(blocks)


# Regex that detects a "parent" ability introducing selectable sub-options.
# Matches phrases like "select one of the following", "choose up to two", etc.
# Matches "select one/two/up to two/choose up to 3/the following abilities/…"
# The original bug: "up to \d+" only matched digits; "up to two" uses a word.
_CHOOSE_RE = re.compile(
    r'\b(select|choose)\s+(up\s+to\s+)?(one|two|three|four|five|\d+)\b'
    r'|the\s+following\s+(effects?|abilities|benefits?|relics?|boons?|prayers?)',
    re.I,
)


def _clean_html_to_md(text: str) -> str:
    """Convert Wahapedia HTML to plain Markdown (used in both screen and print)."""
    cleaned = (
        str(text)
        .replace("<br>",   "\n\n").replace("<br/>",  "\n\n").replace("<br />", "\n\n")
        .replace("<b>",    "**").replace("</b>",      "**")
        .replace("<strong>", "**").replace("</strong>", "**")
        .replace("<ul>",   "\n").replace("</ul>",    "\n")
        .replace("<li>",   "* ").replace("</li>",    "\n")
    )
    # Remove any remaining HTML tags (e.g. <span class="kwb">, </span>)
    return re.sub(r'<[^>]+>', '', cleaned)


def _render_unit_abilities_st(abilities: list[dict]) -> None:
    """Render standard Unit abilities (non-Primarch) in the Abilities column.

    Primarch selectable-option abilities are handled separately by
    _render_primarch_box_st(), which places them below the weapons tables.
    """
    unit_abs = [ab for ab in abilities if ab.get("type") not in ("Core", "Faction")]
    standard = [ab for ab in unit_abs if ab.get("subtype") != "Primarch"]
    if not standard:
        return

    for ab in standard:
        name        = ab.get("name", "—")
        description = ab.get("description", "")

        cleaned_desc = _clean_html_to_md(description)

        badge_html = f'''
<div style="background-color: rgba(25, 135, 84, 0.15); padding: 6px 10px; border-radius: 6px; display: flex; align-items: center; margin-bottom: 8px;">
    <span style="background-color: #198754; color: white; padding: 2px 8px; border-radius: 12px; font-size: 0.85em; font-weight: bold; margin-right: 10px;">UNIT</span>
    <span style="color: white; font-weight: bold; font-size: 1.1em;">{name}:</span>
</div>
'''
        st.markdown(badge_html, unsafe_allow_html=True)
        st.markdown(cleaned_desc)
        st.divider()


def _render_primarch_box_st(abilities: list[dict]) -> None:
    """Render Primarch selectable-option abilities below the weapons tables.

    This box is intentionally placed outside the Abilities column so that
    the relics / aura choices (Triumph of Saint Katherine, Roboute Guilliman)
    appear after all weapon tables — mirroring the original Wahapedia card layout.
    """
    unit_abs = [ab for ab in abilities if ab.get("type") not in ("Core", "Faction")]
    primarch = [ab for ab in unit_abs if ab.get("subtype") == "Primarch"]
    if not primarch:
        return

    standard = [ab for ab in unit_abs if ab.get("subtype") != "Primarch"]
    parent: dict | None = None
    for ab in standard:
        if _CHOOSE_RE.search(ab.get("description", "")):
            parent = ab
            break

    parent_label = (parent.get("name") if parent else "Options").upper()
    st.markdown(
        f'<div style="background:#5a1a1a; color:#f5c6c6; '
        f'padding:5px 14px; font-weight:700; letter-spacing:.12em; '
        f'font-size:0.78em; text-transform:uppercase; '
        f'border-left:4px solid #c0392b; margin-top:10px;">'
        f'⚔ {parent_label}</div>',
        unsafe_allow_html=True,
    )
    with st.container(border=True):
        for child in primarch:
            name = child.get("name", "—")
            desc = child.get("description", "")
            cleaned_desc = _clean_html_to_md(desc)
            st.markdown(f"**{name}:** {cleaned_desc}")
            st.write("")


# ── Points costs table ────────────────────────────────────────────────────────

def render_costs_html(costs: list[dict]) -> str:
    if not costs:
        return ""
    rows = ""
    for c in costs:
        rows += (
            f'<tr>'
            f'<td style="padding:4px 10px; border-bottom:1px solid #2a2d35; '
            f'font-size:0.85em;">{c["models"]}</td>'
            f'<td style="padding:4px 10px; border-bottom:1px solid #2a2d35; '
            f'text-align:right; font-weight:700; font-size:0.9em;">{c["points"]} pts</td>'
            f'</tr>'
        )
    return (
        f'<table style="width:100%; border-collapse:collapse;">'
        f'<thead><tr>'
        f'<th style="padding:4px 10px; border-bottom:2px solid #444; text-align:left; '
        f'font-size:0.72em; letter-spacing:.1em; color:#778; text-transform:uppercase;">Models</th>'
        f'<th style="padding:4px 10px; border-bottom:2px solid #444; text-align:right; '
        f'font-size:0.72em; letter-spacing:.1em; color:#778; text-transform:uppercase;">Cost</th>'
        f'</tr></thead><tbody>{rows}</tbody></table>'
    )


# ── Keywords pills ────────────────────────────────────────────────────────────

def render_keywords_html(unit_kws: list[str], faction_kws: list[str]) -> str:
    if not unit_kws and not faction_kws:
        return ""
    parts = []
    if unit_kws:
        pills = "".join(_kw_pill(k, _C_KW_UNIT) for k in unit_kws)
        parts.append(
            f'<div style="margin-bottom:6px;">'
            f'<span style="font-size:0.7em; color:#667; margin-right:6px; '
            f'letter-spacing:.1em;">UNIT</span>'
            f'{pills}</div>'
        )
    if faction_kws:
        pills = "".join(_kw_pill(k, _C_KW_FACT) for k in faction_kws)
        parts.append(
            f'<div>'
            f'<span style="font-size:0.7em; color:#667; margin-right:6px; '
            f'letter-spacing:.1em;">FACTION</span>'
            f'{pills}</div>'
        )
    return "\n".join(parts)


# ═══════════════════════════════════════════════════════════════════════════════
#  Datasheet renderer
# ═══════════════════════════════════════════════════════════════════════════════

def render_datasheet(
    unit: dict,
    name_to_id: dict[str, str],
    count: int = 1,
    selected_weapons: dict[str, int] | None = None,
    instance_id: str | int | None = None,
) -> None:
    # Stable per-call key suffix — callers pass their own instance_id so
    # Streamlit widget state is preserved across reruns without collisions.
    _rk = str(instance_id) if instance_id is not None else "preview"

    # ── Unit name + meta ──────────────────────────────────────────────────────
    display_name = f"{unit['name']} (x{count})" if count > 1 else unit["name"]
    name_col, pts_col = st.columns([4, 1])
    with name_col:
        st.subheader(display_name)
        base = unit.get("base_size")
        caption_parts = [f"**Faction:** {re.sub(r'<[^>]+>', '', unit.get('faction', '—') or '—')}"]
        if base:
            caption_parts.append(f"**Base:** {base}")
        st.caption("  ·  ".join(caption_parts))
        if not st.session_state.get("print_mode", False):
            query = quote_plus(f"warhammer 40k {unit['name']}")
            url = f"https://www.google.com/search?tbm=isch&q={query}"
            st.markdown(
                f'<a href="{url}" target="_blank" rel="noopener noreferrer" '
                f'style="font-size:0.82em; color:#7aacff; text-decoration:none; '
                f'background:#1a2540; border:1px solid #2a3d66; border-radius:6px; '
                f'padding:3px 10px; display:inline-block; margin-top:4px;">'
                f'📷 Zobacz model</a>',
                unsafe_allow_html=True,
            )
    with pts_col:
        pts = unit.get("points", "—")
        st.metric("Points", pts if isinstance(pts, int) else "—")

    # ── Stat line ─────────────────────────────────────────────────────────────
    stats = unit.get("stats", {})
    invul = unit.get("invulnerable_save")
    stat_items = [(k, stats.get(k, "—")) for k in STAT_KEYS]
    if invul:
        stat_items.append(("INVULN", invul))

    stat_cols = st.columns(len(stat_items))
    for col, (key, val) in zip(stat_cols, stat_items):
        with col:
            st.metric(key, val)

    st.markdown("---")

    # ── Weapons + Abilities (two-column layout) ───────────────────────────────
    ranged    = _filter_weapons(unit.get("ranged_weapons", []), selected_weapons)
    melee     = _filter_weapons(unit.get("melee_weapons",  []), selected_weapons)
    abilities = unit.get("abilities", [])

    if ranged or melee:
        wep_col, ab_col = st.columns([3, 2], gap="large")
        with wep_col:
            if ranged:
                st.markdown(
                    _section_label("Ranged Weapons") + render_weapons_html(ranged, quantities=selected_weapons),
                    unsafe_allow_html=True,
                )
            if melee:
                st.markdown(
                    _section_label("Melee Weapons") + render_weapons_html(melee, melee=True, quantities=selected_weapons),
                    unsafe_allow_html=True,
                )
        with ab_col:
            if abilities:
                st.markdown(
                    _section_label("Abilities") + render_abilities_html(abilities),
                    unsafe_allow_html=True,
                )
                _render_unit_abilities_st(abilities)
        # Primarch selectable-options box — placed below both columns
        if abilities:
            _render_primarch_box_st(abilities)
    else:
        # Units with no weapons (psykers, some characters) — abilities full-width
        if abilities:
            st.markdown(
                _section_label("Abilities") + render_abilities_html(abilities),
                unsafe_allow_html=True,
            )
            _render_unit_abilities_st(abilities)
            _render_primarch_box_st(abilities)

    # ── Leader & Transport ────────────────────────────────────────────────────
    leader    = unit.get("leader")
    transport = unit.get("transport_capacity")

    if leader or transport:
        if leader and transport:
            l_col, t_col = st.columns(2, gap="large")
        else:
            # Only one of them — full-width (use single col trick)
            l_col = t_col = None

        if leader:
            container = l_col if l_col else st.container()
            with container:
                st.markdown(_section_label("Leader — Attached Units"), unsafe_allow_html=True)
                for _li, attached in enumerate(leader):
                    # Use EXACT name lookup only — generic keywords such as
                    # "IMPERIUM BATTLELINE INFANTRY" must NOT produce a button
                    # via the fuzzy substring fallback in find_unit_id.
                    uid = name_to_id.get(attached.strip().lower())
                    if uid:
                        if st.button(
                            f"▶ {attached}",
                            key=f"leader__{unit['id']}__{uid}__{_rk}__{_li}",
                            use_container_width=True,
                        ):
                            st.session_state.selected_unit = uid
                            st.rerun()
                    else:
                        st.markdown(
                            f'<div style="padding:4px 0; font-size:0.9em;">'
                            f'&#9656; <strong>{attached}</strong></div>',
                            unsafe_allow_html=True,
                        )

        if transport:
            container = t_col if t_col else st.container()
            with container:
                st.markdown(_section_label("Transport"), unsafe_allow_html=True)
                st.markdown(
                    f'<div style="padding:10px 14px; border-radius:6px; '
                    f'background:#1a2030; border-left:3px solid #3366aa; '
                    f'font-size:0.86em; line-height:1.6; color:#bcd; '
                    f'white-space:normal; word-wrap:break-word;">'
                    f'{transport}</div>',
                    unsafe_allow_html=True,
                )
                linked = extract_transport_units(transport, name_to_id)
                if linked:
                    st.markdown(
                        '<div style="margin-top:6px; font-size:0.72em; '
                        'letter-spacing:.08em; color:#667;">PRZEJDŹ DO JEDNOSTKI</div>',
                        unsafe_allow_html=True,
                    )
                    btn_cols = st.columns(len(linked))
                    for col, (display, uid) in zip(btn_cols, linked):
                        with col:
                            if st.button(
                                display,
                                key=f"transport__{unit['id']}__{uid}__{_rk}",
                                use_container_width=True,
                            ):
                                st.session_state.selected_unit = uid
                                st.rerun()

    # ── Unit Composition ──────────────────────────────────────────────────────
    comp = unit.get("composition")
    if comp:
        st.markdown(_section_label("Unit Composition"), unsafe_allow_html=True)
        desc  = comp.get("description") or ""
        costs = comp.get("costs", [])

        if costs and len(costs) > 1:
            # Multiple point tiers → show side by side
            desc_col, cost_col = st.columns([3, 1], gap="large")
        else:
            desc_col = st.container()
            cost_col = None

        with desc_col:
            if desc:
                st.markdown(
                    f'<div style="font-size:0.86em; color:#aab; line-height:1.6; '
                    f'white-space:normal; word-wrap:break-word;">{desc}</div>',
                    unsafe_allow_html=True,
                )
            if costs and len(costs) == 1:
                # Single tier — show inline
                c = costs[0]
                st.markdown(
                    f'<div style="margin-top:6px; font-size:0.85em; color:#889;">'
                    f'{c["models"]} — <strong style="color:#dde;">{c["points"]} pts</strong></div>',
                    unsafe_allow_html=True,
                )

        if cost_col and costs:
            with cost_col:
                st.markdown(render_costs_html(costs), unsafe_allow_html=True)

    # ── Keywords ──────────────────────────────────────────────────────────────
    unit_kws   = unit.get("keywords", [])
    faction_kws = unit.get("faction_keywords", [])
    kw_html = render_keywords_html(unit_kws, faction_kws)
    if kw_html:
        st.markdown(_section_label("Keywords"), unsafe_allow_html=True)
        st.markdown(kw_html, unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════════
#  Print renderer  (pure-HTML — no Streamlit widgets)
# ═══════════════════════════════════════════════════════════════════════════════

_AB_PRINT_CLASS = {"Core": "pu-ab-core", "Faction": "pu-ab-faction", "Unit": "pu-ab-unit"}
_AB_PRINT_COLOR = {"Core": "#7700cc",    "Faction": "#0066aa",        "Unit": "#226622"}


def _weapons_table_print(
    weapons: list[dict],
    melee: bool = False,
    quantities: dict[str, int] | None = None,
) -> str:
    if not weapons:
        return ""
    skill = "WS" if melee else "BS"
    headers = ["Weapon", "Range", "A", skill, "S", "AP", "D", "Special Rules"]
    ths = "".join(
        f'<th style="background:#ebebeb; border:1px solid #bbb; padding:3px 6px; '
        f'font-size:8pt; text-align:left; text-transform:uppercase; '
        f'white-space:nowrap;">{h}</th>'
        for h in headers
    )
    rows = ""
    for w in weapons:
        raw_abs = w.get("abilities", [])
        rules = ", ".join(raw_abs) if raw_abs else "—"
        wname = w.get("name", "—")
        if quantities is not None and isinstance(quantities, dict):
            qty = quantities.get(wname, 0)
            if qty <= 0:
                continue
            display_name = f"{qty}× {wname}"
        else:
            display_name = wname
        cells = [
            (display_name, "pu-td-name"),
            (w.get("range", "—"), "pu-td-stat"),
            (w.get("A",     "—"), "pu-td-stat"),
            (w.get(skill,   "—"), "pu-td-stat"),
            (w.get("S",     "—"), "pu-td-stat"),
            (w.get("AP",    "—"), "pu-td-stat"),
            (w.get("D",     "—"), "pu-td-stat"),
            (rules,               "pu-td-rules"),
        ]
        tds = "".join(f'<td class="{cls}">{v}</td>' for v, cls in cells)
        rows += f"<tr>{tds}</tr>"
    return (
        f'<table class="pu-weapons-table" '
        f'style="width:100%; border-collapse:collapse; margin-bottom:6px; table-layout:fixed;">'
        f'<colgroup>'
        f'<col style="width:18%;"><col style="width:7%;">'
        f'<col style="width:6%;"><col style="width:6%;"><col style="width:6%;">'
        f'<col style="width:6%;"><col style="width:6%;"><col style="width:45%;">'
        f'</colgroup>'
        f'<thead><tr>{ths}</tr></thead><tbody>{rows}</tbody></table>'
    )


def _section_label_print(title: str) -> str:
    return f'<div class="pu-section-label">{title}</div>'


def _render_unit_print_html(
    unit: dict,
    warlord_id: str | None = None,
    count: int = 1,
    selected_weapons: dict[str, int] | None = None,
) -> str:
    """Return a self-contained, print-ready HTML block for one unit card."""

    uid      = unit.get("id", "")
    name     = unit["name"]
    display_name = f"{name} (x{count})" if count > 1 else name
    pts      = unit.get("points", "—")
    pts_disp = f"{pts} pts" if isinstance(pts, int) else "—"
    faction  = unit.get("faction", "—")
    base     = unit.get("base_size", "")
    is_wl    = uid == warlord_id

    wl_badge = (
        ' <span style="font-size:7.5pt; color:#b00; font-weight:800; '
        'border:1px solid #b00; padding:1px 5px; border-radius:3px; '
        'vertical-align:middle;">★ WARLORD</span>'
        if is_wl else ""
    )
    meta = f"Faction: {faction}"
    if base:
        meta += f" · Base: {base}"

    # ── Header ────────────────────────────────────────────────────────────────
    header = (
        f'<div style="display:flex; justify-content:space-between; align-items:flex-start; '
        f'border-bottom:3px solid #333; padding-bottom:5px; margin-bottom:7px;">'
        f'<div style="min-width:0; flex:1;">'
        f'<div style="font-size:14pt; font-weight:800; color:#111; '
        f'word-wrap:break-word;">{display_name}{wl_badge}</div>'
        f'<div style="font-size:8pt; color:#555; margin-top:1px;">{meta}</div>'
        f'</div>'
        f'<div style="font-size:14pt; font-weight:800; color:#b00; '
        f'white-space:nowrap; padding-left:10px; flex-shrink:0;">{pts_disp}</div>'
        f'</div>'
    )

    # ── Stat line ─────────────────────────────────────────────────────────────
    stats = unit.get("stats", {})
    invul = unit.get("invulnerable_save")
    stat_items = [(k, stats.get(k, "—")) for k in STAT_KEYS]
    if invul:
        stat_items.append(("INVULN", invul))

    w_pct = 100 // len(stat_items)
    stat_cells = "".join(
        f'<td style="text-align:center; border:1px solid #999; padding:4px 4px; '
        f'width:{w_pct}%;">'
        f'<div style="font-size:7pt; color:#555; text-transform:uppercase; '
        f'letter-spacing:.07em; font-weight:700;">{k}</div>'
        f'<div style="font-weight:800; font-size:11pt; color:#111;">{v}</div>'
        f'</td>'
        for k, v in stat_items
    )
    stats_html = (
        f'<table class="pu-stats-row" '
        f'style="width:100%; border-collapse:collapse; margin-bottom:9px; '
        f'table-layout:fixed;">'
        f'<tr>{stat_cells}</tr></table>'
    )

    # ── Weapons ───────────────────────────────────────────────────────────────
    ranged = _filter_weapons(unit.get("ranged_weapons", []), selected_weapons)
    melee  = _filter_weapons(unit.get("melee_weapons",  []), selected_weapons)
    weapons_html = ""
    if ranged:
        weapons_html += _section_label_print("Ranged Weapons") + _weapons_table_print(ranged, quantities=selected_weapons)
    if melee:
        weapons_html += _section_label_print("Melee Weapons") + _weapons_table_print(melee, melee=True, quantities=selected_weapons)

    # ── Abilities ─────────────────────────────────────────────────────────────
    abilities      = unit.get("abilities", [])
    abilities_html = ""
    primarch_html  = ""   # built inside the abilities block, placed after pu-body
    if abilities:
        abilities_html = _section_label_print("Abilities")

        core_abs    = [ab for ab in abilities if ab.get("type") == "Core"]
        faction_abs = [ab for ab in abilities if ab.get("type") == "Faction"]
        unit_abs    = [ab for ab in abilities if ab.get("type") not in ("Core", "Faction")]

        def _print_label_row(label: str, color: str, names: list[str]) -> str:
            """Compact labeled row for print: LABEL  name1, name2"""
            return (
                f'<div class="pu-inner" style="padding:3px 8px; margin-bottom:3px; '
                f'border-left:2px solid {color}; background:{color}10;">'
                f'<span style="font-size:6.5pt; font-weight:700; color:{color}; '
                f'letter-spacing:.07em; margin-right:7px;">{label}</span>'
                f'<span style="font-size:8pt; color:#222;">{", ".join(names)}</span>'
                f'</div>'
            )

        if core_abs:
            abilities_html += _print_label_row(
                "CORE", _AB_PRINT_COLOR["Core"], [ab["name"] for ab in core_abs]
            )

        if faction_abs:
            abilities_html += _print_label_row(
                "FACTION", _AB_PRINT_COLOR["Faction"], [ab["name"] for ab in faction_abs]
            )

        # Unit / Wargear abilities — parent-child grouping mirrors the screen view.
        # type="Primarch" abilities are selectable sub-options; they are rendered
        # in a visually distinct block immediately below their parent ability.
        primarch_abs = [ab for ab in unit_abs if ab.get("subtype") == "Primarch"]
        standard_abs = [ab for ab in unit_abs if ab.get("subtype") != "Primarch"]

        # Find parent: first standard ability whose description mentions "select/choose"
        parent_ab: dict | None = None
        if primarch_abs:
            for ab in standard_abs:
                if _CHOOSE_RE.search(ab.get("description", "")):
                    parent_ab = ab
                    break

        def _print_ability_block(ab: dict) -> str:
            """Return HTML block for one Unit ability (name + description)."""
            ab_type = ab.get("type", "Unit")
            ab_name = ab.get("name", "—")
            ab_desc = ab.get("description", "")
            color   = _AB_PRINT_COLOR.get(ab_type, "#555")
            cls     = _AB_PRINT_CLASS.get(ab_type, "pu-ab-unit")
            badge   = (
                f'<span style="font-size:6.5pt; border:1px solid {color}; color:{color}; '
                f'padding:1px 4px; border-radius:3px; margin-right:4px; '
                f'vertical-align:middle; font-weight:700;">{ab_type.upper()}</span>'
            )
            desc_part = (
                f'<div class="pu-ab-desc">{ab_desc}</div>'
                if ab_desc and ab_desc not in ("N/A", "") else ""
            )
            return (
                f'<div class="pu-inner pu-ability {cls}">'
                f'<div style="font-weight:700; font-size:8.5pt; color:#111; '
                f'word-wrap:break-word;">{badge}{ab_name}</div>'
                f'{desc_part}</div>'
            )

        for ab in standard_abs:
            abilities_html += _print_ability_block(ab)

        # Primarch children — built separately, placed after pu-body (below weapons)
        primarch_html = ""
        if primarch_abs:
            p_label = (parent_ab.get("name") if parent_ab else "Options").upper()
            ch_html = ""
            for child in primarch_abs:
                c_name = child.get("name", "—")
                c_desc = _clean_html_to_md(child.get("description", ""))
                c_desc_part = (
                    f'<div style="font-size:8pt; color:#333; margin:2px 0 2px 10px; '
                    f'line-height:1.5; white-space:pre-wrap;">{c_desc}</div>'
                    if c_desc and c_desc not in ("N/A", "") else ""
                )
                ch_html += (
                    f'<div style="font-weight:700; font-size:8.5pt; color:#111; '
                    f'margin-top:5px; padding-top:4px; border-top:1px solid #e8c8c8;">'
                    f'<span style="color:#8b0000;">▸</span> {c_name}</div>'
                    f'{c_desc_part}'
                )
            primarch_html = (
                f'<div style="border-left:3px solid #8b0000; background:#fff5f5; '
                f'padding:5px 10px 7px 12px; margin:6px 0 4px 0; '
                f'page-break-inside:avoid;">'
                f'<div style="font-size:7pt; font-weight:700; color:#8b0000; '
                f'letter-spacing:.09em; margin-bottom:3px; text-transform:uppercase;">'
                f'⚔ {p_label}</div>'
                f'{ch_html}'
                f'</div>'
            )

    # ── Leader / Transport ────────────────────────────────────────────────────
    leader    = unit.get("leader")
    transport = unit.get("transport_capacity")
    extra_html = ""
    if leader:
        items = "".join(
            f'<li style="font-size:8.5pt; color:#111; word-wrap:break-word;">{it}</li>'
            for it in leader
        )
        extra_html += (
            _section_label_print("Leader — Attached Units")
            + f'<ul style="margin:0 0 4px; padding-left:16px;">{items}</ul>'
        )
    if transport:
        extra_html += (
            _section_label_print("Transport")
            + f'<div class="pu-inner" style="font-size:8.5pt; color:#333; '
            f'border-left:2px solid #336; padding:3px 8px; '
            f'white-space:normal; word-wrap:break-word;">{transport}</div>'
        )

    # ── Composition ───────────────────────────────────────────────────────────
    comp      = unit.get("composition") or {}
    desc_comp = comp.get("description", "")
    costs     = comp.get("costs", [])
    comp_html = ""
    if desc_comp or costs:
        comp_html = _section_label_print("Unit Composition")
        if desc_comp:
            comp_html += (
                f'<div style="font-size:8.5pt; color:#333; line-height:1.4; '
                f'margin-bottom:3px; white-space:normal; word-wrap:break-word;">'
                f'{desc_comp}</div>'
            )
        for c in costs:
            comp_html += (
                f'<div style="font-size:8pt; color:#555;">'
                f'{c["models"]} — <strong style="color:#111;">{c["points"]} pts</strong></div>'
            )

    # ── Keywords ──────────────────────────────────────────────────────────────
    unit_kws    = unit.get("keywords", [])
    faction_kws = unit.get("faction_keywords", [])
    kw_html = ""
    if unit_kws or faction_kws:
        kw_html = '<div class="pu-keywords">'
        if unit_kws:
            kw_html += f'<strong>UNIT:</strong> {" · ".join(unit_kws)}'
        if faction_kws:
            if unit_kws:
                kw_html += "  &nbsp;·&nbsp;  "
            kw_html += f'<strong>FACTION:</strong> {" · ".join(faction_kws)}'
        kw_html += "</div>"

    return (
        f'<div class="pu-card">'
        f'{header}'
        f'{stats_html}'
        f'<div class="pu-body">'
        f'<div class="pu-col-weapons">{weapons_html}</div>'
        f'<div class="pu-col-abilities">{abilities_html}</div>'
        f'</div>'
        f'{primarch_html}'
        f'{extra_html}{comp_html}{kw_html}'
        f'</div>'
    )


def render_print_section(
    roster:     list[dict],
    lookup:     dict[str, dict],
    warlord_id: str | None = None,
) -> None:
    """Inject a hidden #print-roster div containing all unit cards + army summary."""
    if not roster:
        return

    total   = roster_total_points(roster)
    valid   = [e for e in roster if e["uid"] in lookup]
    faction = lookup[valid[0]["uid"]].get("faction", "Aeldari") if valid else "Aeldari"

    # Total instances per uid (for xN badge on cards)
    uid_counts: Counter[str] = Counter(e["uid"] for e in valid)

    # ── Army-summary page: group by (uid, models) for per-variant rows ────────
    variant_groups: dict[tuple[str, str], dict] = {}
    seen_variant_order: list[tuple[str, str]] = []
    for entry in valid:
        uid    = entry["uid"]
        models = entry.get("models", "")
        key    = (uid, models)
        if key not in variant_groups:
            variant_groups[key] = {"uid": uid, "models": models, "count": 0, "total_pts": 0}
            seen_variant_order.append(key)
        variant_groups[key]["count"]     += 1
        variant_groups[key]["total_pts"] += entry.get("points", 0)

    summary_rows = ""
    for key in seen_variant_order:
        vg        = variant_groups[key]
        uid       = vg["uid"]
        unit      = lookup[uid]
        cnt       = vg["count"]
        total_pts = vg["total_pts"]
        models    = vg["models"]
        wl_star   = " ★" if uid == warlord_id else ""
        cnt_tag   = f" (x{cnt})" if cnt > 1 else ""
        name_label = unit["name"] + (f" ({models})" if models else "") + cnt_tag + wl_star
        pts_str    = f"{total_pts} pts"
        summary_rows += (
            f'<tr>'
            f'<td style="padding:4px 8px; border:1px solid #ccc;">{name_label}</td>'
            f'<td style="padding:4px 8px; border:1px solid #ccc; color:#555;">{models}</td>'
            f'<td style="padding:4px 8px; border:1px solid #ccc; text-align:right; '
            f'font-weight:700;">{pts_str}</td>'
            f'</tr>'
        )

    army_header = (
        f'<div class="pu-card" style="text-align:center; padding:40px 20px;">'
        f'<div style="font-size:0.85em; color:#888; text-transform:uppercase; '
        f'letter-spacing:.2em; margin-bottom:6px;">Warhammer 40,000</div>'
        f'<div style="font-size:2em; font-weight:800; margin-bottom:4px;">Army Roster</div>'
        f'<div style="font-size:1.1em; color:#666; margin-bottom:4px;">{faction}</div>'
        f'<div style="font-size:1.6em; font-weight:800; color:#b00; '
        f'margin-bottom:24px;">{total} pts</div>'
        f'<table style="width:55%; margin:0 auto; border-collapse:collapse; font-size:0.9em;">'
        f'<thead><tr>'
        f'<th style="padding:5px 8px; border:1px solid #ccc; background:#ebebeb; '
        f'text-align:left;">Jednostka</th>'
        f'<th style="padding:5px 8px; border:1px solid #ccc; background:#ebebeb; '
        f'text-align:left;">Skład</th>'
        f'<th style="padding:5px 8px; border:1px solid #ccc; background:#ebebeb; '
        f'text-align:right;">Koszt</th>'
        f'</tr></thead>'
        f'<tbody>{summary_rows}</tbody>'
        f'<tfoot><tr>'
        f'<td colspan="2" style="padding:5px 8px; font-weight:700; border:1px solid #ccc; '
        f'border-top:2px solid #888;">TOTAL</td>'
        f'<td style="padding:5px 8px; font-weight:800; text-align:right; '
        f'border:1px solid #ccc; border-top:2px solid #888;">{total} pts</td>'
        f'</tr></tfoot>'
        f'</table>'
        f'</div>'
    )

    # One card per roster instance — preserves per-instance weapon configuration
    unit_cards_parts: list[str] = []
    for entry in valid:
        uid = entry["uid"]
        sw = entry.get("selected_weapons")
        instance_weapons = sw if isinstance(sw, dict) and sw else None
        unit_cards_parts.append(
            _render_unit_print_html(
                lookup[uid],
                warlord_id,
                count=1,
                selected_weapons=instance_weapons,
            )
        )
    unit_cards = "".join(unit_cards_parts)

    st.markdown(
        f'<div id="print-roster">{army_header}{unit_cards}</div>',
        unsafe_allow_html=True,
    )


# ═══════════════════════════════════════════════════════════════════════════════
#  Sidebar (roster panel)
# ═══════════════════════════════════════════════════════════════════════════════

def render_sidebar(roster: list[dict], lookup: dict[str, dict]) -> None:
    st.sidebar.header("Roster")
    if not roster:
        st.sidebar.caption("Koszyk jest pusty. Dodaj jednostkę z głównego ekranu.")
    else:
        for index, entry in enumerate(roster):
            unit_id = entry["uid"]
            unit = lookup.get(unit_id)
            if not unit:
                continue
            pts    = entry.get("points", "?")
            models = re.sub(r"<[^>]+>", "", entry.get("models", "") or "")
            name   = unit["name"]
            if models:
                label = f"{name} ({models})  —  {pts} pts"
            elif isinstance(pts, int):
                label = f"{name}  —  {pts} pts"
            else:
                label = name

            # Use instance_id (UUID hex str or legacy int) when present;
            # fall back to positional key that can't collide with real IDs.
            raw_iid = entry.get("instance_id")
            inst_id = raw_iid if raw_iid is not None else f"_idx_{index}"
            col_name, col_remove = st.sidebar.columns([3, 1])
            with col_name:
                if st.button(label, key=f"select_{inst_id}", use_container_width=True):
                    st.session_state.selected_unit     = unit_id
                    st.session_state.selected_instance = inst_id
                    st.rerun()
            with col_remove:
                if st.button("✕", key=f"remove_{inst_id}"):
                    roster.pop(index)
                    if st.session_state.selected_instance == inst_id:
                        if roster:
                            last     = roster[-1]
                            last_iid = last.get("instance_id")
                            last_iid = last_iid if last_iid is not None else f"_idx_{len(roster)-1}"
                            st.session_state.selected_unit     = last["uid"]
                            st.session_state.selected_instance = last_iid
                        else:
                            st.session_state.selected_unit     = None
                            st.session_state.selected_instance = None
                    st.rerun()

    total = roster_total_points(roster)
    st.sidebar.divider()
    st.sidebar.metric("Całkowity koszt punktowy", f"{total} pts")

    # ── Warlord + druk ────────────────────────────────────────────────────────
    if roster:
        st.sidebar.divider()

        # Warlord picker — deduplicated by unit id (needed for print badge)
        seen_wl_uids: set[str] = set()
        roster_names: list[str] = []
        for entry in roster:
            uid = entry["uid"]
            if uid in lookup and uid not in seen_wl_uids:
                roster_names.append(lookup[uid]["name"])
                seen_wl_uids.add(uid)

        warlord_options = ["— (Brak) —"] + roster_names
        current_warlord_name = (
            lookup[st.session_state.warlord_id]["name"]
            if st.session_state.warlord_id and st.session_state.warlord_id in lookup
            and any(e["uid"] == st.session_state.warlord_id for e in roster)
            else "— (Brak) —"
        )
        warlord_index = (
            warlord_options.index(current_warlord_name)
            if current_warlord_name in warlord_options
            else 0
        )
        chosen_warlord = st.sidebar.selectbox(
            "Warlord",
            options=warlord_options,
            index=warlord_index,
            key="warlord_select",
        )
        name_to_uid = {lookup[e["uid"]]["name"]: e["uid"] for e in roster if e["uid"] in lookup}
        st.session_state.warlord_id = name_to_uid.get(chosen_warlord)

        if st.sidebar.button(
            "🖨️ Przejdź do widoku wydruku",
            use_container_width=True,
            type="secondary",
            help="Otwiera czysty widok kart gotowy do druku / zapisu jako PDF.",
        ):
            st.session_state.print_mode = True
            st.rerun()

        st.sidebar.divider()
        st.sidebar.markdown("**💾 Zapis i udostępnianie armii**")

        # ── Eksport do JSON ────────────────────────────────────────────────────
        roster_json = json.dumps(roster, indent=2, ensure_ascii=False)
        st.sidebar.download_button(
            label="⬇️ Pobierz armię (.json)",
            data=roster_json,
            file_name="my_warhammer_army.json",
            mime="application/json",
            type="secondary",
            use_container_width=True,
        )

        # ── Import z JSON ──────────────────────────────────────────────────────
        uploaded = st.sidebar.file_uploader(
            "⬆️ Wczytaj armię (.json)",
            type=["json"],
            key="army_upload",
            label_visibility="collapsed",
        )
        if uploaded is not None:
            try:
                imported = json.load(uploaded)
                if isinstance(imported, list):
                    st.session_state.roster            = imported
                    st.session_state.selected_unit     = None
                    st.session_state.selected_instance = None
                    _normalize_roster_seq()
                    st.rerun()
                else:
                    st.sidebar.error("Nieprawidłowy format pliku.")
            except Exception as exc:
                st.sidebar.error(f"Błąd wczytywania: {exc}")

        # ── Link do udostępnienia (base64 URL) ────────────────────────────────
        try:
            encoded   = base64.urlsafe_b64encode(
                roster_json.encode("utf-8")
            ).decode("utf-8").rstrip("=")
            share_url = f"/?army={encoded}"
        except Exception:
            encoded   = ""
            share_url = "/"
        st.sidebar.markdown("🔗 **Udostępnij armię**")
        st.sidebar.link_button(
            "Otwórz link do rozpiski",
            share_url,
            use_container_width=True,
            help="Otwiera rozpiskę w bieżącej karcie; skopiuj adres z paska przeglądarki.",
        )
        st.sidebar.text_input(
            "Lub skopiuj link ręcznie",
            value=share_url,
            help="Zaznacz tekst i skopiuj (Ctrl+C), następnie wyślij znajomemu.",
            label_visibility="collapsed",
        )


# ═══════════════════════════════════════════════════════════════════════════════
#  Main
# ═══════════════════════════════════════════════════════════════════════════════

def _render_no_db_screen() -> None:
    """Shown when warhammer_data.db does not exist yet."""
    st.set_page_config(page_title="WH40k Army Builder", page_icon="⚔️", layout="wide")
    st.title("⚔️ Warhammer 40k — Army Builder")
    st.error(
        "Baza danych nie została znaleziona. "
        "Uruchom `python db_builder.py` w katalogu aplikacji, aby wygenerować plik `data/warhammer_data.db`, "
        "a następnie odśwież tę stronę."
    )


def main() -> None:
    st.set_page_config(
        page_title="WH40k Army Builder",
        page_icon="⚔️",
        layout="wide",
    )
    init_session_state()
    # Ensure all existing roster entries have a UUID instance_id (once per session).
    if not st.session_state._roster_normalized:
        _normalize_roster_seq()
        st.session_state._roster_normalized = True
    inject_global_styles()

    # ── Wczytaj armię z parametru URL (?army=<base64>) ────────────────────────
    army_param = st.query_params.get("army")
    if army_param:
        try:
            decoded = base64.urlsafe_b64decode(army_param + "==").decode("utf-8")
            imported = json.loads(decoded)
            if isinstance(imported, list):
                st.session_state.roster = imported
                st.session_state.selected_unit     = None
                st.session_state.selected_instance = None
                _normalize_roster_seq()
                st.query_params.clear()
                st.rerun()
        except Exception:
            st.query_params.clear()

    # ── Sprawdź czy baza istnieje ─────────────────────────────────────────────
    if not DB_PATH.exists():
        _render_no_db_screen()
        return

    db_mtime = str(int(DB_PATH.stat().st_mtime))

    # ── Wczytaj frakcje i ustal bieżącą ───────────────────────────────────────
    factions = load_factions_from_db(db_mtime)
    faction_ids  = [f["id"]   for f in factions]
    faction_names = [f["name"] for f in factions]

    if st.session_state.selected_faction not in faction_ids:
        # Domyślna frakcja: Aeldari (AE), z fallbackiem na pierwszą dostępną
        default_id = "AE" if "AE" in faction_ids else (faction_ids[0] if faction_ids else None)
        st.session_state.selected_faction = default_id

    faction_id = st.session_state.selected_faction or (faction_ids[0] if faction_ids else "")

    # ── Wczytaj jednostki dla bieżącej frakcji ────────────────────────────────
    units      = load_units_from_db(faction_id, db_mtime)
    lookup     = units_by_id(units)
    name_to_id = units_name_lookup(units)

    # Merge ally units so sidebar / datasheet / print see them too
    for ally_uid, ally_unit in st.session_state.ally_units.items():
        if ally_uid not in lookup:
            lookup[ally_uid]     = ally_unit
            name_to_id[ally_unit["name"]] = ally_uid

    # ══ Tryb druku — tylko karty jednostek, żadnych elementów UI ══════════════
    if st.session_state.print_mode:
        if st.button("← Wróć do aplikacji", type="secondary"):
            st.session_state.print_mode = False
            st.rerun()

        if not st.session_state.roster:
            st.warning("Roster jest pusty — dodaj jednostki przed drukiem.")
        else:
            render_print_section(
                st.session_state.roster,
                lookup,
                st.session_state.warlord_id,
            )
            import streamlit.components.v1 as components
            components.html(
                "<script>window.parent.print();</script>",
                height=0,
                width=0,
            )
        return

    # ══ Tryb standardowy ══════════════════════════════════════════════════════
    render_sidebar(st.session_state.roster, lookup)

    st.title("Warhammer 40k — Army Builder")
    st.caption("Dane: Wahapedia · Powered by official CSV export")

    # ── Selektor frakcji ──────────────────────────────────────────────────────
    current_name = next((f["name"] for f in factions if f["id"] == faction_id), faction_names[0] if faction_names else "")
    faction_col, _spacer = st.columns([3, 3])
    with faction_col:
        chosen_faction_name = st.selectbox(
            "🪖 Frakcja",
            faction_names,
            index=faction_names.index(current_name) if current_name in faction_names else 0,
            key="faction_selectbox",
        )
    new_faction_id = next((f["id"] for f in factions if f["name"] == chosen_faction_name), faction_id)
    if new_faction_id != faction_id:
        st.session_state.selected_faction = new_faction_id
        st.session_state.roster           = []
        st.session_state.selected_unit    = None
        st.session_state.warlord_id       = None
        st.rerun()

    # ── Selektor jednostki ────────────────────────────────────────────────────
    options_map = {u["name"]: u["id"] for u in units}
    if not options_map:
        st.info(f"Brak jednostek dla frakcji **{chosen_faction_name}** w bazie danych.")
        return

    unit_col, var_col, btn_col = st.columns([3, 2, 1])
    with unit_col:
        choice = st.selectbox(
            "Wybierz jednostkę",
            options=list(options_map.keys()),
            label_visibility="collapsed",
            key="unit_select",
        )

    chosen_uid  = options_map[choice]
    chosen_unit = lookup[chosen_uid]

    # Resolve cost tiers: prefer points_costs, fallback to composition.costs, then raw points
    cost_tiers: list[dict] = chosen_unit.get("points_costs") or []
    if not cost_tiers:
        cost_tiers = (chosen_unit.get("composition") or {}).get("costs", [])
    if not cost_tiers:
        raw_pts = chosen_unit.get("points")
        cost_tiers = [{"models": "", "points": raw_pts if isinstance(raw_pts, int) else 0}]

    with var_col:
        if len(cost_tiers) > 1:
            variant_labels = [
                re.sub(r"<[^>]+>", "", f"{c['models']} — {c['points']} pts" if c.get("models") else f"{c['points']} pts")
                for c in cost_tiers
            ]
            chosen_variant = st.selectbox(
                "Rozmiar oddziału", variant_labels, key="variant_select"
            )
            chosen_tier = cost_tiers[variant_labels.index(chosen_variant)]
        else:
            chosen_tier = cost_tiers[0]
            models_info = chosen_tier.get("models", "")
            pts_info    = chosen_tier.get("points", "?")
            info_text   = f"{models_info} — {pts_info} pts" if models_info else f"{pts_info} pts"
            st.caption("Skład")
            st.markdown(f"**{info_text}**")

    # ── Wargear Options ───────────────────────────────────────────────────────
    avail_weapons: list[str] = chosen_unit.get("available_weapons") or []
    wargear_rules: str | None = chosen_unit.get("wargear_rules")

    if avail_weapons:
        with st.expander("⚙️ Wybierz uzbrojenie (Wargear)", expanded=False):
            if wargear_rules:
                st.markdown(
                    f'<div style="font-size:0.84em; color:#aab; background:#1a2030; '
                    f'border-left:3px solid #3366aa; border-radius:4px; '
                    f'padding:8px 12px; margin-bottom:10px; line-height:1.5;">'
                    f'{wargear_rules}</div>',
                    unsafe_allow_html=True,
                )
            ncols = min(3, len(avail_weapons))
            wg_cols = st.columns(ncols)
            for i, wname in enumerate(avail_weapons):
                with wg_cols[i % ncols]:
                    st.number_input(
                        wname,
                        min_value=0,
                        value=0,
                        step=1,
                        key=f"wg_{chosen_uid}_{wname}",
                    )

    with btn_col:
        st.write("")  # vertical spacer to align with selectbox control
        if st.button("➕ Dodaj do Rosteru", type="secondary", use_container_width=True):
            selected_weapons = {
                wname: st.session_state[f"wg_{chosen_uid}_{wname}"]
                for wname in avail_weapons
                if st.session_state.get(f"wg_{chosen_uid}_{wname}", 0) > 0
            }
            new_instance_id = uuid.uuid4().hex
            st.session_state.roster.append({
                "instance_id":      new_instance_id,
                "uid":              chosen_uid,
                "points":           chosen_tier.get("points", 0),
                "models":           re.sub(r"<[^>]+>", "", chosen_tier.get("models", "") or ""),
                "selected_weapons": selected_weapons,
            })
            st.session_state.selected_unit     = chosen_uid
            st.session_state.selected_instance = new_instance_id
            st.rerun()

    # ── Sojusznicy (Allies) ───────────────────────────────────────────────────
    with st.expander("🤝 Dodaj Sojuszników (Allies)"):
        ally_faction_options = [f for f in factions if f["id"] != faction_id]
        if not ally_faction_options:
            st.info("Brak innych frakcji w bazie danych.")
        else:
            ally_faction_names = [f["name"] for f in ally_faction_options]
            ally_faction_ids   = [f["id"]   for f in ally_faction_options]

            ally_f_col, ally_u_col, ally_btn_col = st.columns([2, 3, 1])
            with ally_f_col:
                chosen_ally_faction_name = st.selectbox(
                    "Frakcja sojusznicza",
                    ally_faction_names,
                    key="allied_faction_select",
                )
            chosen_ally_faction_id = ally_faction_ids[ally_faction_names.index(chosen_ally_faction_name)]

            ally_units_list = load_units_from_db(chosen_ally_faction_id, db_mtime)
            ally_options_map = {u["name"]: u["id"] for u in ally_units_list}

            if not ally_options_map:
                st.info(f"Brak jednostek dla frakcji **{chosen_ally_faction_name}**.")
            else:
                with ally_u_col:
                    chosen_ally_name = st.selectbox(
                        "Jednostka sojusznika",
                        list(ally_options_map.keys()),
                        label_visibility="collapsed",
                        key="allied_unit_select",
                    )
                chosen_ally_uid  = ally_options_map[chosen_ally_name]
                chosen_ally_unit = next((u for u in ally_units_list if u["id"] == chosen_ally_uid), None)

                ally_cost_tiers: list[dict] = []
                if chosen_ally_unit:
                    ally_cost_tiers = chosen_ally_unit.get("points_costs") or []
                    if not ally_cost_tiers:
                        ally_cost_tiers = (chosen_ally_unit.get("composition") or {}).get("costs", [])
                    if not ally_cost_tiers:
                        raw_pts = chosen_ally_unit.get("points")
                        ally_cost_tiers = [{"models": "", "points": raw_pts if isinstance(raw_pts, int) else 0}]

                if len(ally_cost_tiers) > 1:
                    ally_variant_labels = [
                        re.sub(r"<[^>]+>", "", f"{c['models']} — {c['points']} pts" if c.get("models") else f"{c['points']} pts")
                        for c in ally_cost_tiers
                    ]
                    chosen_ally_variant = st.selectbox(
                        "Rozmiar oddziału sojusznika",
                        ally_variant_labels,
                        key="ally_variant_select",
                    )
                    chosen_ally_tier = ally_cost_tiers[ally_variant_labels.index(chosen_ally_variant)]
                else:
                    chosen_ally_tier = ally_cost_tiers[0] if ally_cost_tiers else {"models": "", "points": 0}

                # Ally wargear
                ally_avail_weapons: list[str] = (chosen_ally_unit or {}).get("available_weapons") or []
                if ally_avail_weapons:
                    ally_wg_cols = st.columns(min(3, len(ally_avail_weapons)))
                    for i, wname in enumerate(ally_avail_weapons):
                        with ally_wg_cols[i % len(ally_wg_cols)]:
                            st.number_input(
                                wname,
                                min_value=0,
                                value=0,
                                step=1,
                                key=f"ally_wg_{chosen_ally_uid}_{wname}",
                            )

                with ally_btn_col:
                    st.write("")
                    if st.button("➕ Dodaj sojusznika", type="secondary",
                                 use_container_width=True, key="add_ally_btn"):
                        ally_selected_weapons = {
                            wname: st.session_state[f"ally_wg_{chosen_ally_uid}_{wname}"]
                            for wname in ally_avail_weapons
                            if st.session_state.get(f"ally_wg_{chosen_ally_uid}_{wname}", 0) > 0
                        }
                        # Cache the ally unit dict so lookup can find it later
                        if chosen_ally_unit:
                            st.session_state.ally_units[chosen_ally_uid] = chosen_ally_unit
                        new_ally_instance_id = uuid.uuid4().hex
                        st.session_state.roster.append({
                            "instance_id":      new_ally_instance_id,
                            "uid":              chosen_ally_uid,
                            "points":           chosen_ally_tier.get("points", 0),
                            "models":           re.sub(r"<[^>]+>", "", chosen_ally_tier.get("models", "") or ""),
                            "selected_weapons": ally_selected_weapons,
                        })
                        st.session_state.selected_unit     = chosen_ally_uid
                        st.session_state.selected_instance = new_ally_instance_id
                        st.rerun()

    selected_id       = st.session_state.selected_unit
    selected_instance = st.session_state.get("selected_instance")
    if selected_id and selected_id in lookup:
        st.divider()
        unit_count       = sum(1 for e in st.session_state.roster if e["uid"] == selected_id)
        sel_weapons_view = _get_instance_weapons(st.session_state.roster, selected_instance)
        render_datasheet(
            lookup[selected_id],
            name_to_id,
            count=max(unit_count, 1),
            selected_weapons=sel_weapons_view,
            instance_id=selected_instance if selected_instance is not None else "preview",
        )
    elif st.session_state.roster:
        st.info("Wybierz jednostkę z panelu Roster (kliknij nazwę), aby zobaczyć kartę.")
    else:
        st.info("Dodaj jednostkę do Rosteru, aby rozpocząć budowę armii.")

    # ── Disclaimer (ukryty w trybie druku) ────────────────────────────────────
    if not st.session_state.get("print_mode", False):
        st.divider()
        st.markdown(
            '<p style="text-align:center; font-size:0.8em; color:#555; line-height:1.6;">'
            "Wszystkie statystyki i zasady pobierane są z serwisu "
            '<a href="https://wahapedia.ru" target="_blank" rel="noopener noreferrer" '
            'style="color:#7aacff; text-decoration:none;">Wahapedia</a>. '
            "Wszelkie prawa do nazw, postaci, grafik oraz uniwersum Warhammer&nbsp;40,000 "
            "należą do <strong>Games Workshop Ltd.</strong> oraz ich prawowitych twórców. "
            "Ten projekt jest w 100% darmowy, niekomercyjny i nie przynosi żadnych korzyści finansowych. "
            "<em>Stworzone przez gracza, dla graczy.</em>"
            "</p>",
            unsafe_allow_html=True,
        )


if __name__ == "__main__":
    main()
