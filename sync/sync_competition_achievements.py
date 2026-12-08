#!/usr/bin/env python3
"""Persist Transfermarkt competition champions from its official season-table API."""

from __future__ import annotations

import json
import logging
import os
import random
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from sync_transfermarkt import (  # noqa: E402
    FELIPE_API_BASE,
    HTTP_TIMEOUT,
    SUPABASE_URL,
    SUPABASE_SERVICE_ROLE_KEY,
    db_get,
    db_headers,
    json_request,
    safe_error_for_log,
    supabase_http_request,
)

LOG = logging.getLogger("skorhane.competition-achievements")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

# Transfermarkt competition IDs used by the profile/statistics tables.
DEFAULT_COMPETITIONS = {
    "eng.1": ("GB1", "Premier League"),
    "eng.2": ("GB2", "Championship"),
    "esp.1": ("ES1", "LaLiga"),
    "esp.2": ("ES2", "LaLiga 2"),
    "ger.1": ("L1", "Bundesliga"),
    "ger.2": ("L2", "2. Bundesliga"),
    "ita.1": ("IT1", "Serie A"),
    "ita.2": ("IT2", "Serie B"),
    "fra.1": ("FR1", "Ligue 1"),
    "fra.2": ("FR2", "Ligue 2"),
    "tur.1": ("TR1", "Süper Lig"),
    "tur.2": ("TR2", "TFF 1. Lig"),
    "ned.1": ("NL1", "Eredivisie"),
    "por.1": ("PO1", "Liga Portugal"),
    "bel.1": ("BE1", "Belgian Pro League"),
    "aut.1": ("A1", "Austrian Bundesliga"),
    "arg.1": ("ARG1", "Liga Profesional"),
    "bra.1": ("BRA1", "Brasileirão Série A"),
    "sui.1": ("C1", "Swiss Super League"),
    "ksa.1": ("SA1", "Saudi Pro League"),
    "sco.1": ("SC1", "Scottish Premiership"),
    "den.1": ("DK1", "Danish Superliga"),
    "cro.1": ("KR1", "HNL"),
    "pol.1": ("PL1", "Ekstraklasa"),
    "rou.1": ("RO1", "Liga I"),
    "gre.1": ("GR1", "Super League Greece"),
    "ser.1": ("SER1", "Serbian SuperLiga"),
    "cze.1": ("TS1", "Czech First League"),
    "aus.1": ("AUS1", "A-League"),
    "isr.1": ("ISR1", "Israeli Premier League"),
    "mex.1": ("MEXA", "Liga MX"),
}

# Competitions whose title is decided by playoffs/finals rather than the
# regular-season table. These verified winners must take precedence over
# Transfermarkt's group/regular table leader.
MANUAL_CHAMPIONS = {
    "AUS1": {
        "2005": ("8054", "Sydney FC"), "2006": ("7006", "Melbourne Victory"),
        "2007": ("5551", "Newcastle United Jets"), "2008": ("7006", "Melbourne Victory"),
        "2009": ("8054", "Sydney FC"), "2010": ("7831", "Brisbane Roar"),
        "2011": ("7831", "Brisbane Roar"), "2012": ("6954", "Central Coast Mariners"),
        "2013": ("7831", "Brisbane Roar"), "2014": ("7006", "Melbourne Victory"),
        "2015": ("875", "Adelaide United"), "2016": ("8054", "Sydney FC"),
        "2017": ("7006", "Melbourne Victory"), "2018": ("8054", "Sydney FC"),
        "2019": ("8054", "Sydney FC"), "2020": ("25580", "Melbourne City FC"),
        "2021": ("71084", "Western United FC"), "2022": ("6954", "Central Coast Mariners"),
        "2023": ("6954", "Central Coast Mariners"), "2024": ("25580", "Melbourne City FC"),
        "2025": ("118373", "Auckland FC"),
    },
    "BE1": {
        "2009": ("58", "RSC Anderlecht"), "2010": ("1184", "KRC Genk"),
        "2011": ("58", "RSC Anderlecht"), "2012": ("58", "RSC Anderlecht"),
        "2013": ("58", "RSC Anderlecht"), "2014": ("157", "KAA Gent"),
        "2015": ("2282", "Club Brugge KV"), "2016": ("58", "RSC Anderlecht"),
        "2017": ("2282", "Club Brugge KV"), "2018": ("1184", "KRC Genk"),
        "2019": ("2282", "Club Brugge KV"), "2020": ("2282", "Club Brugge KV"),
        "2021": ("2282", "Club Brugge KV"), "2022": ("1096", "Royal Antwerp FC"),
        "2023": ("2282", "Club Brugge KV"), "2024": ("3948", "Union Saint-Gilloise"),
        "2025": ("2282", "Club Brugge KV"),
    },
    "MEXA": {
        "2009": ("2407", "CF Monterrey"), "2010": ("2407", "CF Monterrey"),
        "2011": ("7055", "Tigres UANL"), "2012": ("13353", "Club Tijuana"), "2013": ("4941", "Club León FC"),
        "2014": ("3631", "CF América"), "2015": ("7055", "Tigres UANL"),
        "2016": ("7055", "Tigres UANL"), "2017": ("7055", "Tigres UANL"),
        "2018": ("3631", "CF América"), "2019": ("2407", "CF Monterrey"),
        "2020": ("4941", "Club León FC"), "2021": ("8590", "Atlas Guadalajara"),
        "2022": ("4035", "CF Pachuca"), "2023": ("3631", "CF América"),
        "2024": ("3631", "CF América"), "2025": ("1804", "Deportivo Toluca"),
    },
    "ARG1": {
        "2015": ("189", "CA Boca Juniors"), "2016": ("333", "CA Lanús"),
        "2017": ("189", "CA Boca Juniors"), "2018": ("189", "CA Boca Juniors"),
        "2019": ("1444", "Racing Club"), "2020": ("189", "CA Boca Juniors"),
        "2021": ("209", "CA River Plate"), "2022": ("189", "CA Boca Juniors"),
        "2023": ("209", "CA River Plate"), "2024": ("1029", "CA Vélez Sarsfield"),
        "2025": ("928", "Club Atlético Platense"),
    },
    "PL1": {
        "2013": ("255", "Legia Warszawa"), "2014": ("238", "Lech Poznań"),
        "2015": ("255", "Legia Warszawa"), "2016": ("255", "Legia Warszawa"),
        "2017": ("255", "Legia Warszawa"), "2018": ("6112", "Piast Gliwice"),
        "2019": ("255", "Legia Warszawa"),
    },
    "SER1": {
        "2015": ("159", "Red Star Belgrade"), "2016": ("669", "FK Partizan Belgrade"),
        "2017": ("159", "Red Star Belgrade"), "2018": ("159", "Red Star Belgrade"),
    },
    "A1": {
        "2018": ("409", "Red Bull Salzburg"),
    },
    "KR1": {
        "2004": ("447", "HNK Hajduk Split"), "2005": ("419", "GNK Dinamo Zagreb"),
    },
    "SA1": {
        "1974": ("18544", "Al-Nassr FC"), "1981": ("8023", "Al-Ittihad Club"),
    },
    "FR1": {
        "1932": ("60836", "Olympique lillois (- 1944)"),
    },
    "IT2": {
        "1933": ("42865", "SG Sampierdarenese"),
        "1934": ("252", "Genova 1893 CdC"),
        "1935": [("1253", "AS Lucchese Libertas"), ("6692", "Novara FC")],
        "1937": [("6692", "Novara FC"), ("1385", "Modena Calcio")],
        "1945": ("2721", "Alessandria US"),
        "1946": [("380", "US Salernitana 1919"), ("1253", "AS Lucchese Libertas"), ("4146", "Aurora Pro Patria")],
        "1947": [("458", "US Palermo"), ("3037", "Calcio Padova"), ("6692", "Novara FC")],
        "1986": [("4172", "AC Pisa 1909"), ("2921", "Delfino Pescara 1936")],
    },
    "FR2": {
        "1970": ("583", "Paris Saint-Germain"), "1971": ("1423", "US Valenciennes-Anzin"),
        "1972": ("826", "RC Lens"), "1973": ("1082", "LOSC Lille"),
        "1974": ("1159", "AS Nancy-Lorraine"), "1975": ("1420", "Angers SCO"),
        "1976": ("667", "RC Strasbourg Alsace"), "1977": ("1082", "LOSC Lille"),
        "1978": ("1397", "FC Gueugnon"), "1979": ("290", "AJ Auxerre"),
        "1980": ("3911", "Stade brestois"), "1981": ("415", "FC Toulouse"),
        "1982": ("273", "Stade Rennais FC"), "1983": ("3161", "FC Tours"),
        "1984": ("738", "Le Havre AC"), "1985": ("3318", "Racing Club Paris"),
        "1986": ("969", "Montpellier HSC"), "1987": ("667", "RC Strasbourg Alsace"),
        "1988": ("1041", "Olympique Lyon"), "1989": ("1159", "AS Nancy-Lorraine"),
        "1990": ("738", "Le Havre AC"), "1991": ("40", "FC Girondins Bordeaux"),
        "1992": ("1165", "FC Martigues"),
        "1933": ("1154", "Red Star Olympique"), "1934": ("347", "FC Metz"),
        "1935": ("1564", "FC Rouen"), "1936": ("826", "RC Lens"),
        "1937": ("738", "Le Havre AC"), "1938": ("1154", "Red Star Olympique"),
        "1946": ("750", "FC Sochaux-Montbéliard"), "1947": ("417", "OGC Nice"),
        "1948": ("826", "RC Lens"), "1949": ("1160", "Nîmes Olympique"),
        "1950": ("1041", "Olympique Lyon"), "1951": ("21816", "Stade Français"),
        "1952": ("415", "Toulouse FC"), "1953": ("1041", "Olympique Lyon"),
        "1954": ("1081", "CS Sedan-Ardennes"), "1955": ("273", "Stade Rennais FC"),
        "1956": ("2618", "Olympique d’Alès en Cévennes"), "1957": ("30944", "FC Nancy"),
        "1958": ("738", "Le Havre AC"), "1959": ("1290", "Football Club de Grenoble 1892"),
        "1960": ("969", "Montpellier HSC"), "1961": ("1290", "Football Club de Grenoble 1892"),
        "1962": ("618", "AS Saint-Étienne"), "1963": ("1082", "LOSC Lille"),
        "1964": ("417", "OGC Nice"), "1965": ("1421", "Stade Reims"),
        "1966": ("1147", "AC Ajaccio"), "1967": ("595", "SC Bastia"),
    },
    "TR1": {
        "1958": ("36", "Fenerbahçe"), "1962": ("141", "Galatasaray"),
    },
    "ISR1": {
        "2024": ("119", "Maccabi Tel Aviv"),
        "2000": ("1064", "Maccabi Haifa"), "1991": ("119", "Maccabi Tel Aviv"),
        "1990": ("1064", "Maccabi Haifa"), "1989": ("9095", "Bnei Yehuda Tel Aviv"),
        "1988": ("1064", "Maccabi Haifa"), "1987": ("1017", "Hapoel Tel Aviv"),
        "1941": ("119", "Maccabi Tel Aviv"),
    },
    "SC1": {
        "2025": ("371", "Celtic FC"),
    },
    "TR2": {
        "1963": ("5743", "Sekerspor"), "1964": ("39974", "Vefaspor"),
        "1965": [("825", "Eskisehirspor"), ("12374", "Altinordu FK")],
        "1966": [("20", "Bursaspor"), ("3216", "Mersin Idmanyurdu")],
        "1967": [("924", "Istanbulspor"), ("3842", "Izmirspor")],
        "1968": [("152", "Samsunspor"), ("868", "MKE Ankaragücü")],
        "1969": [("2330", "Karsiyaka"), ("3207", "Boluspor")],
        "1970": [("6", "Adanaspor"), ("11688", "Giresunspor")],
        "1971": [("5743", "Sekerspor"), ("1518", "Türk Telekomspor (1954-2011)")],
        "1972": [("3840", "Adana Demirspor"), ("3205", "Kayseri Emniyetspor")],
        "1973": [("449", "Trabzonspor"), ("45132", "Zonguldakspor")],
        "1974": [("2323", "Orduspor"), ("20698", "Balikesirspor")],
        "1975": [("152", "Samsunspor"), ("3216", "Mersin Idmanyurdu")],
        "1976": [("868", "MKE Ankaragücü"), ("845", "Diyarbakirspor")],
        "1977": [("12390", "MKE Kirikkalespor"), ("1467", "Göztepe")],
        "1978": [("126", "Caykur Rizespor"), ("524", "Gaziantepspor (1969-2020)")],
        "1979": [("3216", "Mersin Idmanyurdu"), ("120", "Kocaelispor")],
        "1980": [("1467", "Göztepe"), ("2463", "Sakaryaspor"), ("845", "Diyarbakirspor")],
        "1981": [("152", "Samsunspor"), ("518", "Sariyer"), ("589", "Antalyaspor"), ("3216", "Mersin Idmanyurdu")],
        "1982": [("820", "Genclerbirligi Ankara"), ("6646", "Fatih Karagümrük"), ("833", "Denizlispor"), ("2323", "Orduspor")],
        "1983": [("825", "Eskisehirspor"), ("2375", "Altay SK"), ("1264", "Malatyaspor")],
        "1984": [("152", "Samsunspor"), ("126", "Caykur Rizespor"), ("3205", "Kayseri Emniyetspor")],
        "1985": [("3207", "Boluspor"), ("589", "Antalyaspor"), ("845", "Diyarbakirspor")],
        "1986": [("2330", "Karsiyaka"), ("3840", "Adana Demirspor"), ("2463", "Sakaryaspor")],
        "1987": [("2293", "Konyaspor"), ("6", "Adanaspor"), ("12452", "Kahramanmarasspor")],
        "1988": [("820", "Genclerbirligi Ankara"), ("5745", "Zeytinburnuspor"), ("72518", "Bursaspor II (- 1989)")],
        "1989": [("45468", "Aydinspor"), ("524", "Gaziantepspor (1969-2020)"), ("3202", "Bakirköyspor")],
        "1990": [("152", "Samsunspor"), ("3840", "Adana Demirspor"), ("2375", "Altay SK")],
        "1991": [("2330", "Karsiyaka"), ("120", "Kocaelispor"), ("6894", "Kayseri Erciyesspor (1966-2018)")],
        "1992": ("152", "Samsunspor"), "1993": ("23766", "Petrolofisi (1954-2010)"),
        "1994": ("2330", "Karsiyaka"), "1995": ("1507", "Canakkale Dardanel SK"),
        "1996": ("1506", "Kardemir DC Karabükspor"), "1997": ("1766", "Erzurumspor (1968-2015)"),
        "1998": ("40181", "Vanspor (1974-2003)"), "1999": ("50350", "Sefaatli Belediye"),
        "2000": ("1467", "Göztepe"), "2001": ("2375", "Altay SK"),
    },
    "ES2": {
        "1928": ("368", "Sevilla FC"), "1934": ("7971", "Hércules CF"),
        "1935": ("940", "Celta de Vigo"),
        "1939": [("171", "Real Murcia CF"), ("681", "Donostia FC"), ("2687", "Cádiz FC")],
        "1940": [("16795", "Granada CF"), ("681", "Real Sociedad")],
        "1941": ("150", "Real Betis Balompié"),
        "1942": [("11422", "CE Sabadell FC"), ("681", "Real Sociedad")],
        "1949": [("630", "Real Santander"), ("11259", "CD Alcoyano")],
        "1950": [("42848", "Club Atlético de Tetuán"), ("2448", "Real Gijón")],
        "1951": ("118067", "CD Málaga"),
        "1952": [("331", "CA Osasuna"), ("666", "Real Jaén CF")],
        "1953": [("1108", "Deportivo Alavés"), ("472", "UD Las Palmas")],
        "1954": [("4542", "Cultural Leonesa"), ("171", "Real Murcia CF")],
        "1955": [("331", "CA Osasuna"), ("666", "Real Jaén CF")],
        "1956": [("2448", "Real Gijón"), ("16795", "Granada CF")],
        "1957": [("2497", "Real Oviedo"), ("150", "Real Betis Balompié")],
        "1958": [("366", "Real Valladolid Deportivo"), ("1531", "Elche CF")],
        "1959": [("630", "Real Santander"), ("237", "RCD Mallorca")],
        "1960": [("331", "CA Osasuna"), ("648", "CD Tenerife")],
        "1961": [("897", "Deportivo A Coruña"), ("993", "Córdoba CF")],
        "1962": [("171", "Real Murcia CF"), ("5650", "Pontevedra CF")],
        "1963": [("472", "UD Las Palmas"), ("897", "Deportivo A Coruña")],
        "1964": [("237", "RCD Mallorca"), ("5650", "Pontevedra CF")],
        "1965": [("7971", "Hércules CF"), ("897", "Deportivo A Coruña")],
        "1966": [("681", "Real Sociedad"), ("118067", "CD Málaga")],
        "1967": [("16795", "Granada CF"), ("897", "Deportivo A Coruña")],
    },
}
MANUAL_CHAMPION_SOURCES = {
    "AUS1": "https://footballaustralia.com.au/aleague-men-honours-board",
    "BE1": "https://fbref.com/en/comps/37/history/",
    "MEXA": "https://www.record.com.mx/historia/los-reyes-del-futbol-mexicano-todos-los-campeones-de-la-liga-mx-2026052502320569451",
    "ARG1": "https://www.afa.com.ar/6402/pages/campeones-de-primera-division",
    "PL1": "https://www.transfermarkt.us/pko-bp-ekstraklasa/erfolge/pokalwettbewerb/PL1",
    "SER1": "https://www.transfermarkt.com/super-liga-srbije/erfolge/wettbewerb/SER1",
    "A1": "https://www.bundesliga.at/de/titel-uebersicht",
    "KR1": "https://www.footylogos.com/competition/croatian-football-league/winners",
    "SA1": "https://www.transfermarkt.com/saudi-professional-league/erfolge/wettbewerb/SA1",
    "FR1": "https://www.transfermarkt.com/olympique-lillois/startseite/verein/60836/saison_id/1932",
    "IT2": "https://www.transfermarkt.com/serie-b/erfolge/wettbewerb/IT2",
    "FR2": "https://www.transfermarkt.co.uk/ligue-2/erfolge/wettbewerb/FR2",
    "ES2": "https://www.transfermarkt.us/laliga2/erfolge/pokalwettbewerb/ES2",
    "TR1": "https://www.tff.org/default.aspx?pageID=545",
    "TR2": "https://www.transfermarkt.com/1-lig/erfolge/wettbewerb/TR2",
    "ISR1": "https://www.transfermarkt.com/ligat-haal/erfolge/wettbewerb/ISR1",
    "SC1": "https://www.transfermarkt.com/scottish-premiership/erfolge/wettbewerb/SC1",
}
MANUAL_SEASON_NAMES = {
    "ARG1": {"2025": "2025 Apertura"},
}

def _unwrap(payload):
    if isinstance(payload, dict):
        for key in ("data", "result"):
            nested = payload.get(key)
            if isinstance(nested, dict):
                return nested
    return payload if isinstance(payload, dict) else {}

def _season_rows(payload):
    data = _unwrap(payload)
    rows = data.get("seasons") or []
    return [row for row in rows if isinstance(row, dict) and row.get("id")]

def _is_active_season_name(season_name, now=None):
    """Return True for a season spanning the current date's year and not yet ended.

    Transfermarkt labels football seasons as YY/YY (or YYYY/YY). A season
    starting in the current year is active; one ending in the current year is
    treated as active through July. Single-year competitions are left alone
    because their completion dates vary by country.
    """
    now = now or datetime.now(timezone.utc)
    match = re.fullmatch(r"\s*(\d{2}|\d{4})\s*/\s*(\d{2}|\d{4})\s*", str(season_name or ""))
    if not match:
        return False

    start_token, end_token = match.groups()
    current_year = str(now.year)
    current_short_year = f"{now.year % 100:02d}"
    starts_this_year = start_token in {current_year, current_short_year}
    ends_this_year = end_token in {current_year, current_short_year}
    return starts_this_year or (ends_this_year and now.month <= 7)

def _table_rows(payload, competition_id=None):
    data = _unwrap(payload)
    tables = data.get("tables") or []
    if not isinstance(tables, list) or not tables:
        return []
    if len(tables) == 1:
        table = tables[0] if isinstance(tables[0], dict) else {}
    else:
        # Select only competition-specific, explicitly named championship
        # groups. Never guess between generic Group 1 / Group 2 tables.
        preferred_groups = {
            "A1": {"meistergruppe"},
            "C1": {"championship group"},
        }.get(str(competition_id or ""), set())
        matches = [
            table for table in tables
            if isinstance(table, dict)
            and str(table.get("name") or "").strip().casefold() in preferred_groups
        ]
        if len(matches) != 1:
            details = [
                {
                    "name": (table.get("name") if isinstance(table, dict) else None),
                    "rows": len((table.get("rows") or [])) if isinstance(table, dict) else 0,
                }
                for table in tables
            ]
            LOG.warning(
                "Çok gruplu puan tablosunda güvenli şampiyon grubu seçilemedi (%s): %s",
                competition_id, details,
            )
            return []
        table = matches[0]
    rows = table.get("rows") or []
    return [row for row in rows if isinstance(row, dict)]

def _champion_row(payload, competition_id=None):
    rows = _table_rows(payload, competition_id)
    if not rows:
        return None
    ranked = []
    for row in rows:
        try:
            position = int(row.get("position"))
        except (TypeError, ValueError):
            continue
        if position > 0:
            ranked.append((position, row))
    if not ranked:
        return None
    position, row = min(ranked, key=lambda item: item[0])
    if position != 1:
        return None
    # felipeall API v5 returns camelCase keys (clubId/clubName); older shapes use snake_case.
    club_id = str(row.get("clubId") or row.get("club_id") or "").strip()
    club_name = str(row.get("clubName") or row.get("club_name") or "").strip()
    if not club_id or not club_name:
        return None
    return {
        "club_id": club_id,
        "club_name": club_name,
        "position": position,
        "matches": row.get("matches"),
        "points": row.get("points"),
    }

def _upsert_rows(rows):
    if not rows:
        return
    url = SUPABASE_URL.rstrip("/") + "/rest/v1/tm_competition_achievements?on_conflict=competition_id,season_id,club_id"
    body = json.dumps(rows, ensure_ascii=False).encode("utf-8")
    headers = {
        **db_headers(),
        "Prefer": "resolution=merge-duplicates,return=minimal",
    }
    req_factory = lambda: Request(url, data=body, headers=headers, method="POST")
    supabase_http_request(req_factory, operation="UPSERT tm_competition_achievements")

def _club_logos(club_ids):
    ids = sorted({str(value).strip() for value in club_ids if str(value).strip()})
    if not ids:
        return {}
    # Keep PostgREST URLs bounded.
    found = {}
    for offset in range(0, len(ids), 150):
        batch = ids[offset:offset + 150]
        quoted = ",".join(batch)
        path = (
            "tm_club_directory?select=club_id,name,logo_url"
            + "&club_id=in.(" + quote(quoted, safe=",") + ")"
        )
        try:
            rows = db_get(path)
            for row in rows if isinstance(rows, list) else []:
                if isinstance(row, dict) and row.get("club_id"):
                    found[str(row["club_id"])] = row.get("logo_url") or ""
        except Exception as exc:
            LOG.warning("Kulüp logoları okunamadı: %s", safe_error_for_log(exc))
    return found

def sync_competition_achievements():
    if not SUPABASE_URL or not SUPABASE_SERVICE_ROLE_KEY:
        raise RuntimeError("SUPABASE_URL ve SUPABASE_SERVICE_ROLE_KEY gerekli.")
    # GitHub Actions passes an EMPTY string for scheduled runs (no workflow
    # inputs), and os.getenv(default) only applies when the variable is unset.
    # An empty value therefore produced zero competitions and a silent
    # "0 kayıt" success. Treat empty/blank as "use every default competition".
    raw_codes = (os.getenv("TM_ACHIEVEMENTS_COMPETITIONS") or "").strip()
    if not raw_codes:
        raw_codes = ",".join(DEFAULT_COMPETITIONS.keys())
    codes = [code.strip() for code in raw_codes.split(",") if code.strip()]
    if not codes:
        raise RuntimeError("Senkronize edilecek yarışma bulunamadı.")
    max_seasons = max(5, min(100, int(os.getenv("TM_ACHIEVEMENTS_MAX_SEASONS", "80"))))
    refresh_recent = max(0, min(8, int(os.getenv("TM_ACHIEVEMENTS_REFRESH_RECENT", "3"))))
    force = os.getenv("TM_ACHIEVEMENTS_FORCE", "").lower() in {"1", "true", "yes"}
    total_written = 0
    completed = 0
    now = datetime.now(timezone.utc).isoformat()

    for code in codes:
        if code not in DEFAULT_COMPETITIONS:
            LOG.warning("Bilinmeyen yarışma kodu atlandı: %s", code)
            continue
        competition_id, fallback_name = DEFAULT_COMPETITIONS[code]
        LOG.info("Transfermarkt sezon şampiyonları: %s (%s)", fallback_name, competition_id)

        season_url = f"{FELIPE_API_BASE}/competitions/{quote(competition_id, safe='')}/seasons"
        season_payload = json_request(
            season_url, source=f"Transfermarkt {competition_id} sezonları",
            retries=2, delay_range=(0.35, 0.75),
        )
        seasons = _season_rows(season_payload)
        seasons = seasons[:max_seasons]
        if not seasons:
            LOG.warning("%s için Transfermarkt sezon listesi boş.", code)
            continue

        existing = set()
        if not force:
            try:
                old_rows = db_get(
                    "tm_competition_achievements?select=season_id"
                    + "&competition_code=eq." + quote(code, safe="")
                )
                existing = {
                    str(row.get("season_id")) for row in old_rows
                    if isinstance(row, dict) and row.get("season_id") is not None
                }
            except Exception as exc:
                LOG.warning("%s mevcut sezon kayıtları okunamadı; tüm sezonlar kontrol edilecek: %s", code, safe_error_for_log(exc))

        season_items = []
        for index, season in enumerate(seasons):
            season_id = str(season.get("id") or "").strip()
            if not season_id:
                continue
            season_name = str(season.get("name") or season_id)
            # A live table's current leader is not a champion. Never persist
            # season rows for a season that is still in progress.
            if _is_active_season_name(season_name):
                LOG.info("%s/%s is an active season; skipping champion write.", code, season_name)
                continue
            # Refresh the most recent seasons each run so late table corrections
            # are picked up; older completed seasons are fetched once.
            if not force and season_id in existing and index >= refresh_recent:
                continue
            manual_champion = MANUAL_CHAMPIONS.get(competition_id, {}).get(season_id)
            if manual_champion:
                manual_champions = (
                    [manual_champion]
                    if isinstance(manual_champion[0], str)
                    else manual_champion
                )
                manual_season_name = MANUAL_SEASON_NAMES.get(competition_id, {}).get(season_id, season_name)
                for manual_club_id, manual_club_name in manual_champions:
                    season_items.append({
                        "competition_id": competition_id,
                        "competition_code": code,
                        "competition_name": fallback_name,
                        "season_id": season_id,
                        "season_name": manual_season_name,
                        "club_id": manual_club_id,
                        "club_name": manual_club_name,
                        "position": 1,
                        "matches": None,
                        "points": None,
                        "source": "Verified competition champion override",
                        "source_url": MANUAL_CHAMPION_SOURCES[competition_id],
                        "fetched_at": now,
                        "updated_at": now,
                    })
                completed += len(manual_champions)
                continue

            # For these playoff competitions, an unmapped historical season
            # must not fall back to the regular-season table leader.
            if competition_id in {"AUS1", "BE1", "MEXA", "ARG1", "PL1", "SER1", "A1", "KR1", "SA1", "FR1", "IT2", "FR2", "ES2", "TR1", "TR2", "ISR1", "SC1"}:
                LOG.warning("%s/%s için doğrulanmış şampiyon eşlemesi yok; tablo lideri şampiyon yazılmadı.", competition_id, season_id)
                continue

            table_url = (
                f"{FELIPE_API_BASE}/competitions/{quote(competition_id, safe='')}/table"
                f"?season_id={quote(season_id, safe='')}"
            )
            try:
                table_payload = json_request(
                    table_url, source=f"Transfermarkt {competition_id}/{season_id} puan tablosu",
                    retries=2, delay_range=(0.35, 0.75),
                )
                champion = _champion_row(table_payload, competition_id)
                if champion:
                    season_items.append({
                        "competition_id": competition_id,
                        "competition_code": code,
                        "competition_name": str(_unwrap(table_payload).get("name") or fallback_name),
                        "season_id": season_id,
                        "season_name": season_name,
                        "club_id": champion["club_id"],
                        "club_name": champion["club_name"],
                        "position": 1,
                        "matches": champion.get("matches"),
                        "points": champion.get("points"),
                        "source": "Transfermarkt",
                        "source_url": table_url,
                        "fetched_at": now,
                        "updated_at": now,
                    })
                completed += 1
            except Exception as exc:
                LOG.warning("%s/%s sezon tablosu alınamadı: %s", code, season_id, safe_error_for_log(exc))

        logos = _club_logos([row["club_id"] for row in season_items])
        for row in season_items:
            logo_url = logos.get(row["club_id"])
            if logo_url:
                row["logo_url"] = logo_url
        for offset in range(0, len(season_items), 100):
            _upsert_rows(season_items[offset:offset + 100])
        total_written += len(season_items)
        LOG.info("%s: %s sezon tablosu kontrol edildi, %s şampiyon kaydı yazıldı.", code, completed, len(season_items))

    LOG.info("Transfermarkt sezon şampiyon senkronizasyonu tamamlandı: %s kayıt.", total_written)
    return total_written

if __name__ == "__main__":
    sync_competition_achievements()
