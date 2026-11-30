#!/usr/bin/env python3
"""
Genshin Impact HoYoLAB Battle Chronicle Roster & Build Scraper
==============================================================
Extracts your complete Genshin Impact character roster, equipment,
artifacts, stats, and talents using HoYoLAB cookies JSON.

Requirements: Python 3.7+ (Standard library only - no external dependencies)

### Usage
  
  #### 1. Default (uses cookies.json in the current folder)
  
    python3 scrape_genshin_roster.py
  
  #### 2. Provide a specific cookies file
  
    python3 scrape_genshin_roster.py path/to/any_cookies.json
  
  #### 3. Custom output file path
  
    python3 scrape_genshin_roster.py cookies.json -o my_roster.json
  
  #### 4. Pipe via Standard Input
  
    cat cookies.json | python3 scrape_genshin_roster.py -
  
  #### 5. Select a specific UID (if multiple accounts are bound) 
  
    python3 scrape_genshin_roster.py cookies.json --uid 713743871
"""

import sys
import os
import json
import uuid
import argparse
import urllib.request
import urllib.error

# Map position IDs to readable artifact slot names
POS_MAP = {
    1: "Flower",
    2: "Plume",
    3: "Sands",
    4: "Goblet",
    5: "Circlet"
}

# Essential cookies needed for HoYoLAB API calls
ESSENTIAL_COOKIE_KEYS = {
    "ltoken_v2", "ltoken",
    "ltuid_v2", "ltuid",
    "cookie_token_v2", "cookie_token",
    "account_id_v2", "account_id",
    "account_mid_v2", "account_mid",
    "ltmid_v2", "ltmid",
    "_MHYUUID", "_HYVUUID",
    "DEVICEFP", "mi18nLang"
}

def parse_cookies(input_data):
    """
    Parses cookies from JSON data. Supports:
    1. List of cookie objects: [{'name': '...', 'value': '...'}, ...] (Cookie-Editor format)
    2. Dict of key-values: {'ltoken_v2': '...', ...}
    Filters down to the necessary HoYoLAB authentication cookies.
    """
    cookie_dict = {}
    if isinstance(input_data, list):
        for item in input_data:
            if isinstance(item, dict) and "name" in item and "value" in item:
                cookie_dict[item["name"]] = str(item["value"])
    elif isinstance(input_data, dict):
        cookie_dict = {k: str(v) for k, v in input_data.items()}
    else:
        raise ValueError("Invalid cookie format. Expected a JSON array or object.")

    # Filter essential cookies or retain all provided if keys match
    filtered = {}
    for k, v in cookie_dict.items():
        if k in ESSENTIAL_COOKIE_KEYS:
            filtered[k] = v

    # Fallbacks for optional headers / tracking
    if "_MHYUUID" not in filtered:
        filtered["_MHYUUID"] = str(uuid.uuid4())
    if "DEVICEFP" not in filtered:
        filtered["DEVICEFP"] = "00000000000"
    if "mi18nLang" not in filtered:
        filtered["mi18nLang"] = "en-us"

    # Ensure required authentication tokens exist
    has_token = any(k in filtered for k in ("ltoken_v2", "ltoken", "cookie_token_v2", "cookie_token"))
    has_uid = any(k in filtered for k in ("ltuid_v2", "ltuid", "account_id_v2", "account_id"))
    if not has_token or not has_uid:
        print("[!] Warning: Missing primary login cookies (ltoken_v2 / cookie_token_v2 / ltuid_v2). API calls may fail.")

    return filtered

def build_headers(cookies):
    cookie_str = "; ".join([f"{k}={v}" for k, v in cookies.items()])
    device_id = cookies.get("_MHYUUID", str(uuid.uuid4()))
    device_fp = cookies.get("DEVICEFP", "00000000000")
    
    return {
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Cookie": cookie_str,
        "Referer": "https://act.hoyolab.com/",
        "Origin": "https://act.hoyolab.com",
        "Content-Type": "application/json",
        "x-rpc-app_version": "1.5.0",
        "x-rpc-client_type": "5",
        "x-rpc-page": "v7.2.0-gr-sea_#/ys",
        "x-rpc-platform": "4",
        "x-rpc-language": "en-us",
        "x-rpc-lang": "en-us",
        "x-rpc-device_fp": device_fp,
        "x-rpc-device_id": device_id
    }

def make_request(url, headers, post_data=None):
    data_bytes = None
    if post_data is not None:
        data_bytes = json.dumps(post_data).encode("utf-8")
    
    req = urllib.request.Request(url, data=data_bytes, headers=headers)
    try:
        with urllib.request.urlopen(req) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace") if hasattr(e, "read") else ""
        raise RuntimeError(f"HTTP Error {e.code}: {e.reason} - {body}")
    except Exception as e:
        raise RuntimeError(f"Request failed: {e}")

def get_game_roles(headers):
    """Fetches all Genshin Impact roles associated with the HoYoLAB account."""
    url = "https://api-os-takumi.hoyoverse.com/binding/api/getUserGameRolesByCookie?game_biz=hk4e_global"
    res = make_request(url, headers)
    if res.get("retcode") != 0:
        raise RuntimeError(f"Failed to fetch game roles: {res.get('message')} (code: {res.get('retcode')})")
    roles = res.get("data", {}).get("list", [])
    if not roles:
        raise RuntimeError("No Genshin Impact accounts found associated with these cookies.")
    return roles

def clean_stat_name(prop_type, prop_map):
    p = prop_map.get(str(prop_type), {})
    name = p.get("name", str(prop_type))
    return name.replace('\u00a0', ' ')

def parse_character(c, prop_map):
    base = c.get("base", {})
    weapon = c.get("weapon", {})
    relics = c.get("relics", [])
    skills = c.get("skills", [])
    
    # Base/Total stats
    stats_dict = {}
    for p in c.get("base_properties", []):
        ptype = p.get("property_type")
        if ptype == 2000:
            stats_dict["hp"] = {
                "base": int(float(p["base"])) if p.get("base") else 0,
                "total": int(float(p["final"])) if p.get("final") else 0
            }
        elif ptype == 2001:
            stats_dict["atk"] = {
                "base": int(float(p["base"])) if p.get("base") else 0,
                "total": int(float(p["final"])) if p.get("final") else 0
            }
        elif ptype == 2002:
            stats_dict["def"] = {
                "base": int(float(p["base"])) if p.get("base") else 0,
                "total": int(float(p["final"])) if p.get("final") else 0
            }
        elif ptype == 28:
            stats_dict["elemental_mastery"] = {
                "base": int(float(p["base"])) if p.get("base") else 0,
                "total": int(float(p["final"])) if p.get("final") else 0
            }

    # Extra stats
    for p in c.get("extra_properties", []):
        ptype = p.get("property_type")
        if ptype == 20:
            stats_dict["crit_rate"] = p.get("final", "0.0%")
        elif ptype == 22:
            stats_dict["crit_dmg"] = p.get("final", "0.0%")
        elif ptype == 23:
            stats_dict["energy_recharge"] = p.get("final", "100.0%")

    # Elemental DMG Bonus
    char_element = base.get("element", "")
    element_dmg_bonus_val = "0.0%"
    all_dmg_bonuses = {}
    for p in c.get("element_properties", []):
        ptype = str(p.get("property_type"))
        pname = clean_stat_name(ptype, prop_map)
        pval = p.get("final", "0.0%")
        if "DMG Bonus" in pname:
            all_dmg_bonuses[pname] = pval
            if pname.startswith(char_element):
                element_dmg_bonus_val = pval

    stats_dict["elemental_dmg_bonus"] = element_dmg_bonus_val
    stats_dict["all_elemental_dmg_bonuses"] = all_dmg_bonuses

    # Weapon details
    weapon_sub = weapon.get("sub_property")
    weapon_sub_data = None
    if weapon_sub:
        weapon_sub_data = {
            "stat": clean_stat_name(weapon_sub.get("property_type"), prop_map),
            "value": weapon_sub.get("final")
        }

    weapon_info = {
        "name": weapon.get("name"),
        "level": weapon.get("level"),
        "refinement_rank": weapon.get("affix_level"),
        "base_atk": int(float(weapon.get("main_property", {}).get("final", 0))) if weapon.get("main_property", {}).get("final") else 0,
        "secondary_stat": weapon_sub_data
    }

    # Artifacts
    artifact_list = []
    for r in relics:
        slot_name = POS_MAP.get(r.get("pos"), r.get("pos_name", f"Slot {r.get('pos')}"))
        set_name = r.get("set", {}).get("name", "Unknown Set")
        level = r.get("level", 0)
        main_prop = r.get("main_property", {})
        main_stat_name = clean_stat_name(main_prop.get("property_type"), prop_map)
        main_stat_val = main_prop.get("value")

        subs = []
        for s in r.get("sub_property_list", []):
            subs.append({
                "stat": clean_stat_name(s.get("property_type"), prop_map),
                "value": s.get("value")
            })

        artifact_list.append({
            "slot": slot_name,
            "set_name": set_name,
            "level": level,
            "main_stat": {
                "stat": main_stat_name,
                "value": main_stat_val
            },
            "substats": subs
        })

    # Talents: Normal Attack, Elemental Skill, Elemental Burst
    combat_skills = [s for s in skills if s.get("skill_type") == 1]
    if len(combat_skills) == 3:
        na_skill = combat_skills[0]
        es_skill = combat_skills[1]
        eb_skill = combat_skills[2]
    elif len(combat_skills) >= 4:
        na_skill = combat_skills[0]
        es_skill = combat_skills[1]
        eb_skill = combat_skills[3]  # Index 2 is Alternate Sprint (e.g. Ayaka / Mona)
    else:
        na_skill = combat_skills[0] if len(combat_skills) > 0 else {}
        es_skill = combat_skills[1] if len(combat_skills) > 1 else {}
        eb_skill = combat_skills[2] if len(combat_skills) > 2 else {}

    talents = {
        "normal_attack": {
            "name": na_skill.get("name"),
            "level": na_skill.get("level")
        },
        "elemental_skill": {
            "name": es_skill.get("name"),
            "level": es_skill.get("level")
        },
        "elemental_burst": {
            "name": eb_skill.get("name"),
            "level": eb_skill.get("level")
        }
    }

    return {
        "name": base.get("name"),
        "element": base.get("element"),
        "weapon_type": weapon.get("type_name"),
        "level": base.get("level"),
        "constellation": base.get("actived_constellation_num"),
        "friendship_level": base.get("fetter"),
        "stats": stats_dict,
        "weapon": weapon_info,
        "artifacts": artifact_list,
        "talents": talents
    }

def scrape_roster(cookies_json_path=None, output_path="genshin_roster_full.json", selected_uid=None):
    # 1. Read input cookies JSON
    if cookies_json_path and cookies_json_path != "-":
        if not os.path.exists(cookies_json_path):
            raise FileNotFoundError(f"Cookies file not found: {cookies_json_path}")
        with open(cookies_json_path, "r", encoding="utf-8") as f:
            raw_input = json.load(f)
    else:
        print("[*] Reading cookies JSON from standard input...")
        raw_input = json.load(sys.stdin)

    # 2. Extract and filter cookies
    cookies = parse_cookies(raw_input)
    headers = build_headers(cookies)
    print(f"[*] Loaded {len(cookies)} cookies (Account ID: {cookies.get('account_id_v2', cookies.get('ltuid_v2', 'Unknown'))})")

    # 3. Detect Game Roles
    roles = get_game_roles(headers)
    print(f"[*] Found {len(roles)} Genshin Impact account(s):")
    for r in roles:
        print(f"    - UID: {r.get('game_uid')}, Nickname: {r.get('nickname')}, Lvl: {r.get('level')}, Region: {r.get('region_name')} ({r.get('region')})")

    # Select role
    active_role = None
    if selected_uid:
        for r in roles:
            if str(r.get("game_uid")) == str(selected_uid):
                active_role = r
                break
        if not active_role:
            raise ValueError(f"Specified UID {selected_uid} not found among bound accounts.")
    else:
        # Default to highest level account
        active_role = max(roles, key=lambda x: int(x.get("level", 0)))

    server = active_role["region"]
    role_id = active_role["game_uid"]
    nickname = active_role.get("nickname", "Traveler")
    print(f"[*] Selected active account: {nickname} (UID: {role_id}, Server: {server})")

    # 4. Fetch Character List
    print("[*] Fetching character list from HoYoLAB...")
    list_url = "https://sg-act-public-api.hoyolab.com/event/game_record/genshin/api/character/list"
    list_res = make_request(list_url, headers, post_data={"server": server, "role_id": role_id})
    if list_res.get("retcode") != 0:
        raise RuntimeError(f"Error fetching character list: {list_res.get('message')} (code {list_res.get('retcode')})")

    character_summaries = list_res.get("data", {}).get("list", [])
    if not character_summaries:
        raise RuntimeError("No characters found on this account.")

    char_ids = [c["id"] for c in character_summaries]
    print(f"[*] Successfully discovered {len(char_ids)} characters in your roster.")

    # 5. Fetch Character Details (batch)
    print(f"[*] Fetching full build and stat details for all {len(char_ids)} characters...")
    detail_url = "https://sg-act-public-api.hoyolab.com/event/game_record/genshin/api/character/detail"
    
    # Send in chunks of 50 (HoYoLAB supports full batch)
    detailed_chars = []
    prop_map = {}
    chunk_size = 50
    for i in range(0, len(char_ids), chunk_size):
        chunk = char_ids[i:i + chunk_size]
        detail_res = make_request(detail_url, headers, post_data={
            "server": server,
            "role_id": role_id,
            "character_ids": chunk
        })
        if detail_res.get("retcode") != 0:
            raise RuntimeError(f"Error fetching character details: {detail_res.get('message')} (code {detail_res.get('retcode')})")

        d_data = detail_res.get("data", {})
        prop_map.update(d_data.get("property_map", {}))
        detailed_chars.extend(d_data.get("list", []))

    # 6. Parse structured characters
    print("[*] Parsing stats, weapons, artifacts, and talents...")
    parsed_roster = []
    seen = set()
    for c in detailed_chars:
        cid = c.get("base", {}).get("id")
        if cid in seen:
            continue
        seen.add(cid)
        parsed_roster.append(parse_character(c, prop_map))

    # 7. Write to output JSON
    output_abs = os.path.abspath(output_path)
    with open(output_abs, "w", encoding="utf-8") as f:
        json.dump(parsed_roster, f, indent=2, ensure_ascii=False)

    print(f"[+] Successfully extracted {len(parsed_roster)} characters!")
    print(f"[+] Saved structured data to: {output_abs}")
    return parsed_roster

def main():
    parser = argparse.ArgumentParser(
        description="Scrape Genshin Impact roster and builds from HoYoLAB Battle Chronicle using exported cookies JSON."
    )
    parser.add_argument(
        "cookies_json",
        nargs="?",
        default="cookies.json",
        help="Path to cookies JSON file (defaults to 'cookies.json' or '-' for stdin)."
    )
    parser.add_argument(
        "-o", "--output",
        default="genshin_roster_full.json",
        help="Output file path (default: 'genshin_roster_full.json')."
    )
    parser.add_argument(
        "--uid",
        default=None,
        help="Specify Genshin UID if account has multiple game servers/roles."
    )

    args = parser.parse_args()

    # If default cookies.json does not exist and no argument was given, check for sample or prompt
    if not os.path.exists(args.cookies_json) and args.cookies_json == "cookies.json" and not sys.stdin.isatty():
        args.cookies_json = "-"
    elif not os.path.exists(args.cookies_json) and args.cookies_json != "-":
        print(f"[!] Error: File '{args.cookies_json}' does not exist.")
        print("Usage: python3 scrape_genshin_roster.py <path_to_cookies.json>")
        sys.exit(1)

    try:
        scrape_roster(args.cookies_json, args.output, args.uid)
    except Exception as e:
        print(f"[!] Execution failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
