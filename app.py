"""
Warhammer 40k Army Builder — Streamlit UI.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from urllib.parse import quote_plus

import streamlit as st

from translator import translate_text, translate_weapon_ability

DATA_FILE = Path(__file__).resolve().parent / "data" / "units.json"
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

def load_units() -> list[dict]:
    if not DATA_FILE.exists():
        from scraper import scrape_and_save
        scrape_and_save()
    with DATA_FILE.open(encoding="utf-8") as f:
        return json.load(f)["units"]


def init_session_state() -> None:
    if "roster" not in st.session_state:
        st.session_state.roster = []
    if "selected_unit" not in st.session_state:
        st.session_state.selected_unit = None
    if "warlord_id" not in st.session_state:
        st.session_state.warlord_id = None
    if "print_mode" not in st.session_state:
        st.session_state.print_mode = False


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


def render_weapons_html(weapons: list[dict], melee: bool = False) -> str:
    if not weapons:
        return ""
    skill = "WS" if melee else "BS"
    headers = ["Weapon", "Range", "A", skill, "S", "AP", "D", "Special Rules"]

    ths = "".join(f'<th style="{_TH}">{h}</th>' for h in headers)
    rows = ""
    for w in weapons:
        raw_abilities = w.get("abilities", [])
        rules = ", ".join(translate_weapon_ability(a) for a in raw_abilities) if raw_abilities else "—"
        cells = [
            (w.get("name",  "—"), _TD_NAME),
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
    if not abilities:
        return ""
    blocks = []
    for ab in abilities:
        ab_type = ab.get("type", "Unit")
        name    = ab.get("name", "—")
        desc    = ab.get("description", "")
        color, bg = _AB_TYPE_CFG.get(ab_type, ("#888", "#1a1a1a"))

        badge = _ability_badge(ab_type, color)
        desc_html = ""
        if desc and desc not in ("N/A", ""):
            translated = translate_text(desc)
            desc_html = (
                f'<div style="font-size:0.82em; color:#aab; margin-top:4px; '
                f'white-space:normal; word-wrap:break-word; line-height:1.6;">{translated}</div>'
            )
        blocks.append(
            f'<div style="padding:8px 12px; margin-bottom:4px; border-radius:6px; '
            f'background:{bg}; border-left:3px solid {color}66;">'
            f'<div style="font-weight:600; font-size:0.88em; color:#dde;">{badge}{name}</div>'
            f'{desc_html}</div>'
        )
    return "\n".join(blocks)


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

def render_datasheet(unit: dict, name_to_id: dict[str, str], count: int = 1) -> None:
    # ── Unit name + meta ──────────────────────────────────────────────────────
    display_name = f"{unit['name']} (x{count})" if count > 1 else unit["name"]
    name_col, pts_col = st.columns([4, 1])
    with name_col:
        st.subheader(display_name)
        base = unit.get("base_size")
        caption_parts = [f"**Faction:** {unit.get('faction', '—')}"]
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
    ranged = unit.get("ranged_weapons", [])
    melee  = unit.get("melee_weapons",  [])
    abilities = unit.get("abilities", [])

    if ranged or melee:
        wep_col, ab_col = st.columns([3, 2], gap="large")
        with wep_col:
            if ranged:
                st.markdown(
                    _section_label("Ranged Weapons") + render_weapons_html(ranged),
                    unsafe_allow_html=True,
                )
            if melee:
                st.markdown(
                    _section_label("Melee Weapons") + render_weapons_html(melee, melee=True),
                    unsafe_allow_html=True,
                )
        with ab_col:
            if abilities:
                st.markdown(
                    _section_label("Abilities") + render_abilities_html(abilities),
                    unsafe_allow_html=True,
                )
    else:
        # Units with no weapons (psykers, some characters) — abilities full-width
        if abilities:
            st.markdown(
                _section_label("Abilities") + render_abilities_html(abilities),
                unsafe_allow_html=True,
            )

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
                for attached in leader:
                    uid = find_unit_id(attached, name_to_id)
                    if uid:
                        if st.button(
                            f"▶ {attached}",
                            key=f"leader__{unit['id']}__{uid}",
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
                                key=f"transport__{unit['id']}__{uid}",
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
#  Roster export formatter
# ═══════════════════════════════════════════════════════════════════════════════

def _unit_composition_label(unit: dict) -> str:
    """Return a short composition string like '5 models' for the export."""
    comp = unit.get("composition") or {}
    costs = comp.get("costs", [])
    if not costs:
        return ""
    pts = unit.get("points")
    if len(costs) == 1:
        return costs[0].get("models", "")
    if isinstance(pts, int):
        for c in costs:
            if c.get("points") == pts:
                return c.get("models", "")
    return costs[0].get("models", "")


def format_roster_export(
    roster: list[dict],
    lookup: dict[str, dict],
    warlord_id: str | None = None,
) -> str:
    if not roster:
        return "(Roster jest pusty — dodaj jednostki, aby wygenerować rozpiskę.)"

    total = roster_total_points(roster)

    factions = [lookup[e["uid"]].get("faction", "Aeldari") for e in roster if e["uid"] in lookup]
    faction = factions[0] if factions else "Aeldari"

    lines: list[str] = [
        f"++ Army Roster ({faction}) [{total} pts] ++",
        "",
    ]

    for entry in roster:
        uid  = entry["uid"]
        unit = lookup.get(uid)
        if not unit:
            continue
        name   = unit["name"]
        pts    = entry.get("points")
        models = entry.get("models", "")
        pts_str   = f"{pts} pts" if isinstance(pts, int) else "? pts"
        comp_part = f" [{models}]" if models else ""
        warlord_tag = "  ★ WARLORD" if uid == warlord_id else ""
        lines.append(f"{name}{comp_part} - {pts_str}{warlord_tag}")

    lines += [
        "",
        f"++ Total: {total} pts ++",
    ]
    return "\n".join(lines)


# ═══════════════════════════════════════════════════════════════════════════════
#  Print renderer  (pure-HTML — no Streamlit widgets)
# ═══════════════════════════════════════════════════════════════════════════════

_AB_PRINT_CLASS = {"Core": "pu-ab-core", "Faction": "pu-ab-faction", "Unit": "pu-ab-unit"}
_AB_PRINT_COLOR = {"Core": "#7700cc",    "Faction": "#0066aa",        "Unit": "#226622"}


def _weapons_table_print(weapons: list[dict], melee: bool = False) -> str:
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
        rules = ", ".join(translate_weapon_ability(a) for a in raw_abs) if raw_abs else "—"
        cells = [
            (w.get("name",  "—"), "pu-td-name"),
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


def _render_unit_print_html(unit: dict, warlord_id: str | None = None, count: int = 1) -> str:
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
    ranged = unit.get("ranged_weapons", [])
    melee  = unit.get("melee_weapons",  [])
    weapons_html = ""
    if ranged:
        weapons_html += _section_label_print("Ranged Weapons") + _weapons_table_print(ranged)
    if melee:
        weapons_html += _section_label_print("Melee Weapons") + _weapons_table_print(melee, melee=True)

    # ── Abilities ─────────────────────────────────────────────────────────────
    abilities      = unit.get("abilities", [])
    abilities_html = ""
    if abilities:
        abilities_html = _section_label_print("Abilities")
        for ab in abilities:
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
            desc_part = ""
            if ab_desc and ab_desc not in ("N/A", ""):
                desc_part = (
                    f'<div class="pu-ab-desc">{translate_text(ab_desc)}</div>'
                )
            abilities_html += (
                f'<div class="pu-inner pu-ability {cls}">'
                f'<div style="font-weight:700; font-size:8.5pt; color:#111; '
                f'word-wrap:break-word;">{badge}{ab_name}</div>'
                f'{desc_part}</div>'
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

    seen_cards: set[str] = set()
    unit_cards_parts: list[str] = []
    for entry in valid:
        uid = entry["uid"]
        if uid in seen_cards:
            continue
        seen_cards.add(uid)
        unit_cards_parts.append(
            _render_unit_print_html(lookup[uid], warlord_id, count=uid_counts[uid])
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
            models = entry.get("models", "")
            name   = unit["name"]
            if models:
                label = f"{name} ({models})  —  {pts} pts"
            elif isinstance(pts, int):
                label = f"{name}  —  {pts} pts"
            else:
                label = name

            col_name, col_remove = st.sidebar.columns([3, 1])
            with col_name:
                if st.button(label, key=f"select_{unit_id}_{index}", use_container_width=True):
                    st.session_state.selected_unit = unit_id
                    st.rerun()
            with col_remove:
                if st.button("✕", key=f"remove_{unit_id}_{index}"):
                    roster.pop(index)
                    if st.session_state.selected_unit == unit_id:
                        st.session_state.selected_unit = roster[-1]["uid"] if roster else None
                    st.rerun()

    total = roster_total_points(roster)
    st.sidebar.divider()
    st.sidebar.metric("Całkowity koszt punktowy", f"{total} pts")

    # ── Export section ────────────────────────────────────────────────────────
    if roster:
        st.sidebar.divider()
        st.sidebar.markdown("**Eksport Rozpiski**")

        # Warlord picker — deduplicated by unit id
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

        # Generate and display export text
        export_text = format_roster_export(roster, lookup, st.session_state.warlord_id)
        st.sidebar.code(export_text, language="markdown")
        st.sidebar.download_button(
            label="⬇ Pobierz roster.txt",
            data=export_text,
            file_name="roster.txt",
            mime="text/plain",
            use_container_width=True,
        )

        # ── Print / PDF button ────────────────────────────────────────────────
        st.sidebar.divider()
        if st.sidebar.button(
            "🖨️ Przejdź do widoku wydruku",
            use_container_width=True,
            type="primary",
            help="Otwiera czysty widok kart gotowy do druku / zapisu jako PDF.",
        ):
            st.session_state.print_mode = True
            st.rerun()


# ═══════════════════════════════════════════════════════════════════════════════
#  Main
# ═══════════════════════════════════════════════════════════════════════════════

def main() -> None:
    st.set_page_config(
        page_title="WH40k Army Builder",
        page_icon="⚔️",
        layout="wide",
    )
    init_session_state()
    inject_global_styles()

    units      = load_units()
    lookup     = units_by_id(units)
    name_to_id = units_name_lookup(units)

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
    st.caption("Aeldari / Asuryani · lokalny builder list armii")

    options_map = {u["name"]: u["id"] for u in units}

    unit_col, var_col, btn_col = st.columns([3, 2, 1])
    with unit_col:
        choice = st.selectbox(
            "Wybierz jednostkę",
            options=list(options_map.keys()),
            label_visibility="collapsed",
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
                f"{c['models']} — {c['points']} pts" if c.get("models") else f"{c['points']} pts"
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

    with btn_col:
        st.write("")  # vertical spacer to align with selectbox control
        if st.button("➕ Dodaj do Rosteru", type="primary", use_container_width=True):
            st.session_state.roster.append({
                "uid":    chosen_uid,
                "points": chosen_tier.get("points", 0),
                "models": chosen_tier.get("models", ""),
            })
            st.session_state.selected_unit = chosen_uid
            st.rerun()

    selected_id = st.session_state.selected_unit
    if selected_id and selected_id in lookup:
        st.divider()
        unit_count = sum(1 for e in st.session_state.roster if e["uid"] == selected_id)
        render_datasheet(lookup[selected_id], name_to_id, count=max(unit_count, 1))
    elif st.session_state.roster:
        st.info("Wybierz jednostkę z panelu Roster (kliknij nazwę), aby zobaczyć kartę.")
    else:
        st.info("Dodaj jednostkę do Rosteru, aby rozpocząć budowę armii.")


if __name__ == "__main__":
    main()
