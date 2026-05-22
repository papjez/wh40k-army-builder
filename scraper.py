"""
Warhammer 40k Army Builder — Wahapedia scraper (Aeldari 10th ed).

Fetches unit datasheets via Playwright from the faction page and collated datasheets.
"""

from __future__ import annotations

import json
import logging
import re
import time
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag
from playwright.sync_api import sync_playwright

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

DATA_DIR = Path(__file__).resolve().parent / "data"
UNITS_FILE = DATA_DIR / "units.json"

FACTION_URL = "https://wahapedia.ru/wh40k10ed/factions/aeldari/"
DATASHEETS_URL = "https://wahapedia.ru/wh40k10ed/factions/aeldari/datasheets.html"
BASE_URL = "https://wahapedia.ru"

STAT_KEYS = ("M", "T", "SV", "W", "LD", "OC")
STAT_NAME_MAP = {"Sv": "SV", "sv": "SV", "Ld": "LD", "ld": "LD"}
NA = "N/A"

# Mock generator disabled — kept for reference only.
_USE_MOCK = False


def slugify(name: str) -> str:
    slug = name.lower().strip()
    slug = re.sub(r"[^\w\s-]", "", slug)
    slug = re.sub(r"[\s_]+", "-", slug)
    return slug.strip("-")


def _safe_text(element: Tag | None, default: str = NA) -> str:
    if element is None:
        return default
    try:
        text = element.get_text(" ", strip=True)
        return text if text else default
    except Exception:
        return default


def _parse_int_points(raw: str) -> int | str:
    digits = re.sub(r"[^\d]", "", raw)
    if digits:
        return int(digits)
    return NA


def _normalize_stat_key(name: str) -> str | None:
    key = STAT_NAME_MAP.get(name, name.upper())
    if key in STAT_KEYS:
        return key
    if name in ("M", "T", "W", "OC"):
        return name
    return None


def parse_stats(ds: Tag) -> dict[str, Any]:
    stats: dict[str, Any] = {k: NA for k in STAT_KEYS}
    try:
        for wrap in ds.select(".dsCharWrap"):
            name_el = wrap.select_one(".dsCharName")
            val_el = wrap.select_one(".dsCharValue")
            if not name_el or not val_el:
                continue
            key = _normalize_stat_key(name_el.get_text(strip=True))
            if key:
                raw = val_el.get_text(strip=True)
                stats[key] = int(raw) if key in ("T", "W", "OC") and raw.isdigit() else raw
    except Exception as exc:
        logger.debug("parse_stats failed: %s", exc)
    return stats


def parse_invul(ds: Tag) -> str | None:
    try:
        el = ds.select_one(".dsCharInvulValue")
        if el:
            text = el.get_text(strip=True)
            return text if text else None
    except Exception:
        pass
    return None


def _weapon_abilities(name_cell: Tag) -> list[str]:
    """Each .kwb2 wrapper is one complete ability phrase (e.g. 'Anti-infantry 2+').
    Within it, individual words live in .tt.kwbu spans.
    We join the whole .kwb2 text to preserve multi-word phrases."""
    abilities: list[str] = []
    try:
        for kwb in name_cell.select(".kwb2"):
            phrase = kwb.get_text(" ", strip=True)
            if phrase and phrase not in abilities:
                abilities.append(phrase)
    except Exception:
        pass
    return abilities


def _clean_weapon_name(name_cell: Tag) -> str:
    try:
        clone = BeautifulSoup(str(name_cell), "html.parser")
        for span in clone.select(".kwb2, .tooltip, .kwbu, .tt"):
            span.decompose()
        name = clone.get_text(" ", strip=True)
        name = re.sub(r"([a-z])([A-Z])", r"\1 \2", name)
        return name.strip() or NA
    except Exception:
        return _safe_text(name_cell)


def parse_weapons_table(ds: Tag) -> tuple[list[dict], list[dict]]:
    ranged: list[dict] = []
    melee: list[dict] = []
    mode: str | None = None

    try:
        table = ds.select_one(".dsLeftСol table.wTable, .dsLeftCol table.wTable")
        if not table:
            return ranged, melee

        for tr in table.select("tr"):
            header_cell = tr.select_one("td.wTable_WEAPON .dsHeader, td .dsHeader")
            if header_cell:
                header = header_cell.get_text(strip=True).upper()
                if "RANGED" in header:
                    mode = "ranged"
                elif "MELEE" in header:
                    mode = "melee"
                continue

            if mode is None:
                continue

            cells = tr.select("td")
            if len(cells) < 7:
                continue

            name_cell = cells[1]
            if "wTable2_short" not in " ".join(name_cell.get("class", [])):
                continue

            stat_cells = cells[2:8]
            if len(stat_cells) < 6:
                continue

            values = [_safe_text(c.find("div") or c) for c in stat_cells]
            weapon = {
                "name": _clean_weapon_name(name_cell),
                "range": values[0],
                "A": values[1],
                "abilities": _weapon_abilities(name_cell),
            }
            if mode == "ranged":
                weapon["BS"] = values[2]
                weapon.update({"S": values[3], "AP": values[4], "D": values[5]})
                ranged.append(weapon)
            else:
                weapon["WS"] = values[2]
                weapon.update({"S": values[3], "AP": values[4], "D": values[5]})
                melee.append(weapon)
    except Exception as exc:
        logger.debug("parse_weapons_table failed: %s", exc)

    return ranged, melee


def _split_ability_block(ab_div: Tag) -> list[str]:
    """Split a dsAbility element on inline dsLineHor dividers.

    Wahapedia sometimes packs two abilities (e.g. 'Molten Form' and
    'The Bloody-Handed') inside one dsAbility div separated by a
    dsLineHor rule. We split them into individual text strings.
    """
    segments: list[str] = []
    current: list[str] = []

    for child in ab_div.children:
        if isinstance(child, Tag):
            if "dsLineHor" in child.get("class", []):
                text = re.sub(r"\s+", " ", " ".join(current)).strip()
                if text:
                    segments.append(text)
                current = []
            else:
                t = child.get_text(" ", strip=True)
                if t:
                    current.append(t)
        else:
            t = str(child).strip()
            if t:
                current.append(t)

    text = re.sub(r"\s+", " ", " ".join(current)).strip()
    if text:
        segments.append(text)

    return [s for s in segments if s]


def parse_abilities(ds: Tag) -> list[dict]:
    abilities: list[dict] = []
    try:
        # select_one() handles Unicode class names correctly (unlike find(class_=lambda)).
        # Wahapedia uses Cyrillic С (U+0421) inside class names, e.g. dsRightСol.
        right = (
            ds.select_one(".dsRightСol")  # dsRight + Cyrillic С + ol
            or ds.select_one(".dsRightCol")     # ASCII fallback
        )
        if not right:
            return abilities

        # Section headers that mark non-ability content; skip their dsAbility children.
        SKIP_SECTIONS = frozenset(
            {"UNIT COMPOSITION", "STRATAGEMS", "WARGEAR OPTIONS",
             "ENHANCEMENTS", "DETACHMENT ABILITY"}
        )

        in_abilities = False
        skip_section = False
        damaged_header: str | None = None

        for child in right.children:
            if not isinstance(child, Tag):
                continue

            child_classes = set(child.get("class", []))

            # ── Section header ──────────────────────────────────────────
            if "dsHeader" in child_classes:
                raw = child.get_text(" ", strip=True)
                upper = raw.upper().strip()

                if upper == "ABILITIES":
                    in_abilities = True
                    skip_section = False
                    damaged_header = None
                elif any(sec in upper for sec in SKIP_SECTIONS):
                    skip_section = True
                    damaged_header = None
                elif upper.startswith("DAMAGED") or "WOUNDS REMAINING" in upper:
                    # e.g. "DAMAGED: 1-5 WOUNDS REMAINING" → ability name prefix
                    skip_section = False
                    damaged_header = raw
                # Any other sub-header: keep current state
                continue

            if not in_abilities or skip_section:
                continue
            if "dsAbility" not in child_classes and "dsAbility_noLine" not in child_classes:
                continue

            # Skip unit-composition and stratagem/enhancement blocks
            if child.select_one(".PriceTag, .s10Wrap, .s10EnhWrap"):
                continue

            # ── Parse segments (split on inline dsLineHor dividers) ─────
            for idx, text in enumerate(_split_ability_block(child)):
                if not text:
                    continue
                if damaged_header and idx == 0:
                    abilities.append(
                        {"name": damaged_header, "type": "Unit", "description": text}
                    )
                else:
                    ability = _parse_ability_text(text)
                    if ability:
                        abilities.append(ability)

            if damaged_header:
                damaged_header = None  # consumed; reset for next section

    except Exception as exc:
        logger.debug("parse_abilities failed: %s", exc)

    return abilities


def _parse_ability_text(text: str) -> dict | None:
    try:
        core_match = re.match(r"^(CORE|FACTION)\s*:\s*(.+)$", text, re.I)
        if core_match:
            return {
                "name": core_match.group(2).strip(),
                "type": core_match.group(1).title(),
                "description": NA,
            }

        colon = text.find(":")
        if colon > 0:
            name = text[:colon].strip()
            desc = text[colon + 1 :].strip()
            if len(name) < 80:
                return {"name": name, "type": "Unit", "description": desc or NA}

        return {"name": text[:120], "type": "Unit", "description": NA}
    except Exception:
        return None


def _extract_kw_spans(block: Tag) -> list[str]:
    """Collect complete keyword phrases from span elements in a keyword block."""
    kws: list[str] = []
    try:
        for span in block.select("span[class*='tooltipk']"):
            phrase = span.get_text(" ", strip=True)
            if phrase and phrase not in kws and len(phrase) < 80:
                kws.append(phrase)
        if not kws:
            for span in block.select(".kwb"):
                phrase = span.get_text(" ", strip=True)
                if phrase and phrase not in kws and len(phrase) < 80:
                    kws.append(phrase)
    except Exception:
        pass
    return kws


def parse_keywords(ds: Tag) -> list[str]:
    """Unit-level keywords (excludes faction keywords)."""
    try:
        left = (
            ds.select_one(f".ds2colKW .dsLeftСolKW")
            or ds.select_one(".ds2colKW .dsLeftColKW")
        )
        if left:
            return _extract_kw_spans(left)
        kw_block = ds.select_one(".ds2colKW")
        if not kw_block:
            return []
        text = kw_block.get_text(" ", strip=True)
        if "KEYWORDS:" in text.upper():
            part = text.split("KEYWORDS:", 1)[-1]
            part = part.split("FACTION KEYWORDS")[0]
            raw = re.split(r",|\s{2,}", part)
            return [i.strip(": ") for i in raw if i.strip() and len(i.strip()) < 60]
    except Exception:
        pass
    return []


def parse_faction_keywords(ds: Tag) -> list[str]:
    """Faction-level keywords (from dsRightСolKW)."""
    try:
        right = (
            ds.select_one(f".ds2colKW .dsRightСolKW")
            or ds.select_one(".ds2colKW .dsRightColKW")
        )
        if right:
            return _extract_kw_spans(right)
        kw_block = ds.select_one(".ds2colKW")
        if not kw_block:
            return []
        text = kw_block.get_text(" ", strip=True)
        if "FACTION KEYWORDS" in text.upper():
            part = text.split("FACTION KEYWORDS", 1)[-1]
            part = re.sub(r"^[:\s]+", "", part)
            raw = re.split(r",|\s{2,}", part)
            return [i.strip(": ") for i in raw if i.strip() and len(i.strip()) < 60]
    except Exception:
        pass
    return []


def parse_points_costs(ds: Tag) -> tuple[int | str, list[dict]]:
    """Return (cheapest_points, full_costs_list).

    Each entry in full_costs_list: {"models": "5 models", "points": 90}
    """
    costs: list[dict] = []
    try:
        right = (
            ds.select_one(".dsRightСol")
            or ds.select_one(".dsRightCol")
        )
        if not right:
            raise ValueError("no right col")
        in_comp = False
        for child in right.children:
            if not isinstance(child, Tag):
                continue
            cc = child.get("class", [])
            if "dsHeader" in cc:
                hdr = child.get_text(" ", strip=True).upper()
                in_comp = "UNIT COMPOSITION" in hdr
                continue
            if not in_comp or "dsAbility" not in cc:
                continue
            tbl = child.find("table")
            if not tbl:
                continue
            for tr in tbl.select("tr"):
                tds = tr.select("td")
                if len(tds) < 2:
                    continue
                label = tds[0].get_text(" ", strip=True)
                price_el = tds[1].select_one(".PriceTag") or tds[1]
                pts = _parse_int_points(price_el.get_text(strip=True))
                if isinstance(pts, int) and label:
                    costs.append({"models": label, "points": pts})
    except Exception:
        pass
    cheapest: int | str = min((c["points"] for c in costs), default=NA)
    return cheapest, costs


def parse_points(ds: Tag) -> int | str:
    cheapest, _ = parse_points_costs(ds)
    return cheapest




def _clean_block_text(tag: Tag) -> str:
    """Collapse whitespace in block text."""
    raw = tag.get_text(" ", strip=True)
    return re.sub(r"\s+", " ", raw).strip()


def parse_transport(ds: Tag) -> str | None:
    """Return transport capacity rule text, or None if unit has no transport rule."""
    try:
        right = ds.select_one(".dsRightСol") or ds.select_one(".dsRightCol")
        if not right:
            return None
        cur: str | None = None
        for child in right.children:
            if not isinstance(child, Tag):
                continue
            cc = child.get("class", [])
            if "dsHeader" in cc:
                cur = child.get_text(" ", strip=True).upper().strip()
                continue
            if cur == "TRANSPORT" and ("dsAbility" in cc or "dsAbility_noLine" in cc):
                text = _clean_block_text(child)
                return text if text else None
    except Exception as exc:
        logger.debug("parse_transport: %s", exc)
    return None


def parse_leader(ds: Tag) -> list[str] | None:
    """Return list of unit names this model can be attached to, or None."""
    try:
        right = ds.select_one(".dsRightСol") or ds.select_one(".dsRightCol")
        if not right:
            return None
        cur: str | None = None
        for child in right.children:
            if not isinstance(child, Tag):
                continue
            cc = child.get("class", [])
            if "dsHeader" in cc:
                cur = child.get_text(" ", strip=True).upper().strip()
                continue
            if cur == "LEADER" and ("dsAbility" in cc or "dsAbility_noLine" in cc):
                names: list[str] = []
                for li in child.select("li"):
                    name = li.get_text(" ", strip=True)
                    if name:
                        names.append(name)
                return names if names else None
    except Exception as exc:
        logger.debug("parse_leader: %s", exc)
    return None


def parse_composition(ds: Tag) -> dict | None:
    """Return unit composition dict.

    {
        "description": "1 Farseer equipped with ...",
        "costs": [{"models": "1 model", "points": 70}]
    }
    """
    try:
        right = ds.select_one(".dsRightСol") or ds.select_one(".dsRightCol")
        if not right:
            return None
        in_comp = False
        desc_parts: list[str] = []
        costs: list[dict] = []
        for child in right.children:
            if not isinstance(child, Tag):
                continue
            cc = child.get("class", [])
            if "dsHeader" in cc:
                hdr = child.get_text(" ", strip=True).upper().strip()
                in_comp = "UNIT COMPOSITION" in hdr
                continue
            if not in_comp or ("dsAbility" not in cc and "dsAbility_noLine" not in cc):
                continue
            tbl = child.find("table")
            if tbl:
                for tr in tbl.select("tr"):
                    tds = tr.select("td")
                    if len(tds) < 2:
                        continue
                    label = tds[0].get_text(" ", strip=True)
                    price_el = tds[1].select_one(".PriceTag") or tds[1]
                    pts = _parse_int_points(price_el.get_text(strip=True))
                    if isinstance(pts, int) and label:
                        costs.append({"models": label, "points": pts})
            else:
                text = _clean_block_text(child)
                if text:
                    desc_parts.append(text)
        desc = " ".join(desc_parts).strip() or None
        if not desc and not costs:
            return None
        return {"description": desc, "costs": costs}
    except Exception as exc:
        logger.debug("parse_composition: %s", exc)
    return None


def parse_wargear_options(ds: Tag) -> str | None:
    """Return the full WARGEAR OPTIONS section text, or None if absent."""
    try:
        right = ds.select_one(".dsRightСol") or ds.select_one(".dsRightCol")
        if not right:
            return None
        in_wargear = False
        parts: list[str] = []
        for child in right.children:
            if not isinstance(child, Tag):
                continue
            cc = child.get("class", [])
            if "dsHeader" in cc:
                hdr = child.get_text(" ", strip=True).upper().strip()
                if in_wargear and parts:
                    break  # moved past wargear section
                in_wargear = "WARGEAR OPTIONS" in hdr
                continue
            if not in_wargear:
                continue
            if "dsAbility" in cc or "dsAbility_noLine" in cc:
                text = _clean_block_text(child)
                if text:
                    parts.append(text)
        result = " ".join(parts).strip()
        return result if result else None
    except Exception as exc:
        logger.debug("parse_wargear_options: %s", exc)
    return None


def _extract_weapon_names(ranged: list[dict], melee: list[dict]) -> list[str]:
    """Return sorted unique weapon names from ranged + melee weapon lists."""
    seen: set[str] = set()
    names: list[str] = []
    for w in ranged + melee:
        name = w.get("name", "")
        if name and name != NA and name not in seen:
            names.append(name)
            seen.add(name)
    return sorted(names)


def parse_datasheet(ds: Tag, fallback_name: str = "") -> dict | None:
    try:
        header = ds.select_one(".dsH2Header div")
        name = _safe_text(header, fallback_name) if header else fallback_name
        if not name or name == NA:
            return None

        stats = parse_stats(ds)
        ranged, melee = parse_weapons_table(ds)
        abilities = parse_abilities(ds)
        keywords = parse_keywords(ds)
        faction_keywords = parse_faction_keywords(ds)
        cheapest, costs = parse_points_costs(ds)
        invul = parse_invul(ds)
        leader = parse_leader(ds)
        transport = parse_transport(ds)
        composition = parse_composition(ds)
        wargear_rules = parse_wargear_options(ds)
        available_weapons = _extract_weapon_names(ranged, melee)

        base_size_el = ds.select_one(".dsModelBase2")
        base_size = _safe_text(base_size_el, "") if base_size_el else None

        return {
            "id": slugify(name),
            "name": name,
            "faction": "Asuryani",
            "keywords": keywords,
            "faction_keywords": faction_keywords,
            "points": cheapest,
            "points_costs": costs,
            "stats": stats,
            "invulnerable_save": invul,
            "ranged_weapons": ranged,
            "melee_weapons": melee,
            "abilities": abilities,
            "leader": leader,
            "transport_capacity": transport,
            "composition": composition,
            "wargear_rules": wargear_rules,
            "available_weapons": available_weapons,
            "base_size": base_size if base_size and base_size != NA else None,
            "notes": None,
        }
    except Exception as exc:
        logger.warning("Failed to parse datasheet %r: %s", fallback_name, exc)
        return None


def collect_unit_links(html: str) -> list[tuple[str, str]]:
    """Unit names and paths from the faction index page."""
    soup = BeautifulSoup(html, "html.parser")
    seen: set[str] = set()
    links: list[tuple[str, str]] = []

    try:
        for a in soup.select('a[href*="/factions/aeldari/"]'):
            href = a.get("href", "")
            name = a.get_text(strip=True)
            if not name or not href or "datasheets.html" in href:
                continue
            if not re.search(r"/aeldari/[^/#]+$", href):
                continue
            if href in seen or len(name) > 80:
                continue
            seen.add(href)
            links.append((name, href))
    except Exception as exc:
        logger.warning("collect_unit_links failed: %s", exc)

    return links


def fetch_page_html(url: str, scroll: bool = False) -> str:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        try:
            page.goto(url, wait_until="networkidle", timeout=180_000)
            if scroll:
                for _ in range(35):
                    page.evaluate("window.scrollBy(0, 4000)")
                    page.wait_for_timeout(250)
                page.wait_for_timeout(1500)
            return page.content()
        finally:
            browser.close()


def scrape_aeldari(
    faction_url: str = FACTION_URL,
    datasheets_url: str = DATASHEETS_URL,
) -> list[dict]:
    logger.info("Loading faction index: %s", faction_url)
    try:
        faction_html = fetch_page_html(faction_url)
        unit_links = collect_unit_links(faction_html)
        logger.info("Found %d unit links on faction page", len(unit_links))
    except Exception as exc:
        logger.warning("Faction index failed (%s); continuing with datasheets only", exc)
        unit_links = []

    logger.info("Loading collated datasheets: %s", datasheets_url)
    ds_html = fetch_page_html(datasheets_url, scroll=True)
    soup = BeautifulSoup(ds_html, "html.parser")

    units: list[dict] = []
    sheets = soup.select(".dsOuterFrame.datasheet, .dsOuterFrame")

    for ds in sheets:
        header = ds.select_one(".dsH2Header div")
        name_hint = _safe_text(header, "")
        try:
            unit = parse_datasheet(ds, name_hint)
            if unit:
                units.append(unit)
        except Exception as exc:
            logger.warning("Skipping datasheet %r: %s", name_hint, exc)

    parsed_names = {u["name"] for u in units}
    for name, href in unit_links:
        if name in parsed_names:
            continue
        try:
            url = urljoin(BASE_URL, href)
            logger.info("Fetching missing unit page: %s", name)
            page_html = fetch_page_html(url)
            page_soup = BeautifulSoup(page_html, "html.parser")
            block = page_soup.select_one(".dsOuterFrame")
            if block:
                unit = parse_datasheet(block, name)
                if unit:
                    units.append(unit)
                    parsed_names.add(name)
            time.sleep(0.3)
        except Exception as exc:
            logger.warning("Failed to fetch %r: %s", name, exc)

    units.sort(key=lambda u: u.get("name", ""))
    return units


def save_units(units: list[dict], source: str = "wahapedia") -> Path:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "meta": {
            "source": source,
            "faction": "Aeldari / Asuryani",
            "edition": "10th",
            "version": 1,
            "unit_count": len(units),
            "scraped_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        },
        "units": units,
    }
    UNITS_FILE.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return UNITS_FILE


def scrape_and_save() -> Path:
    units = scrape_aeldari()
    if not units:
        raise RuntimeError("No units scraped — check network or Wahapedia structure.")
    path = save_units(units)
    logger.info("Saved %d units to %s", len(units), path)
    return path


def generate_mock_data() -> Path:
    """Disabled mock — redirects to live scrape."""
    if _USE_MOCK:
        raise NotImplementedError("Mock data disabled.")
    return scrape_and_save()


if __name__ == "__main__":
    scrape_and_save()
