import asyncio
import base64
import hashlib
import hmac
import json
import os
import random
import re
import secrets
import shutil
import socket
import ssl
import string
import sys
import time
import uuid
import warnings
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

if sys.platform == "win32":
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

warnings.filterwarnings("ignore")
try:
    import urllib3
    urllib3.disable_warnings()
except Exception:
    pass

import aiohttp
import aiohttp.web
import requests
import threading
import unicodedata
from concurrent.futures import ThreadPoolExecutor, as_completed
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad
import httpx

import zx_ff_pb2
import zx_team_pb2
import thunder_pb2
import clan_info_pb2
from messages import MESSAGE_ID_TO_NAME
from generator import AccountGenerator, build_login_and_data_payloads

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
WEB_HOST = "0.0.0.0"
WEB_PORT = 20000
RELEASE_VERSION = "OB55"

ACCOUNTS_FILE = os.path.join(CURRENT_DIR, "accounts.json")
TOKEN_CACHE_FILE = os.path.join(CURRENT_DIR, "token_cache.json")
DEVICES_FILE = os.path.join(CURRENT_DIR, "devices.json")
GLORY_FILE = os.path.join(CURRENT_DIR, "glory.json")
CLAN_HISTORY_FILE = os.path.join(CURRENT_DIR, "clan_history.json")
USERS_FILE = os.path.join(CURRENT_DIR, "users.json")
COUPONS_FILE = os.path.join(CURRENT_DIR, "coupons.json")
NOTICES_FILE = os.path.join(CURRENT_DIR, "notices.json")
TEAMS_DIR = os.path.join(CURRENT_DIR, "teams")
TEMPLATES_DIR = os.path.join(CURRENT_DIR, "templates")
ASSETS_DIR = os.path.join(CURRENT_DIR, "assets")

os.makedirs(TEAMS_DIR, exist_ok=True)
os.makedirs(TEMPLATES_DIR, exist_ok=True)
os.makedirs(ASSETS_DIR, exist_ok=True)

TOKEN_CACHE_TTL = 3600
ADMIN_PASSWORD = "ZX"

BR_MODE_ID = 1
BR_MAP_ID = 1

TEAM_MODE = True
TEAM_SIZE = 4
TEAM_BOTS = 4

AES_KEY = bytes([89, 103, 38, 116, 99, 37, 68, 69, 117, 104, 54, 37, 90, 99, 94, 56])
AES_IV = bytes([54, 111, 121, 90, 68, 114, 50, 50, 69, 51, 121, 99, 104, 106, 77, 37])

HEX_KEY = "2ee44819e9b4598845141067b281621874d0d5d7af9d8f7e00c1e54715b7d1e3"
API_KEY = HEX_KEY.encode()

_sessions: Dict[str, dict] = {}
_team_states: Dict[str, dict] = {}

class Colors:
    GREEN   = "\033[1;92m"
    YELLOW  = "\033[1;93m"
    RED     = "\033[1;91m"
    BLUE    = "\033[1;94m"
    MAGENTA = "\033[1;95m"
    CYAN    = "\033[1;96m"
    WHITE   = "\033[1;97m"
    RESET   = "\033[0m"

class _NEO:
    R       = "\033[0m"
    B       = "\033[1m"
    DIM     = "\033[2m"
    CYAN    = "\033[1;38;5;51m"
    VIOLET  = "\033[1;38;5;171m"
    EMERALD = "\033[1;38;5;48m"
    GOLD    = "\033[1;38;5;220m"
    AMBER   = "\033[1;38;5;214m"
    CRIMSON = "\033[1;38;5;197m"
    ICE     = "\033[1;38;5;255m"
    SLATE   = "\033[38;5;245m"
    TEAL    = "\033[1;38;5;45m"
    SKY     = "\033[1;38;5;117m"

_ANSI_RE = re.compile(r"\033\[[0-9;]*m")

def _zx_term_width() -> int:
    try:
        cols = shutil.get_terminal_size((48, 24)).columns
        return max(32, min(cols - 2, 62))
    except Exception:
        return 44

def _vis_len(text: str) -> int:
    clean = _ANSI_RE.sub("", str(text))
    w = 0
    for ch in clean:
        if ord(ch) >= 0x1F000 or unicodedata.east_asian_width(ch) in ("W", "F"):
            w += 2
        elif unicodedata.combining(ch):
            continue
        else:
            w += 1
    return w

def _fit_ansi(text: str, max_w: int) -> str:
    if max_w <= 3:
        return "..."[:max_w]
    if _vis_len(text) <= max_w:
        return text
    out = []
    cur_w = 0
    i = 0
    s = str(text)
    target = max_w - 3
    while i < len(s):
        m = _ANSI_RE.match(s, i)
        if m:
            out.append(m.group(0))
            i = m.end()
            continue
        ch = s[i]
        cw = 2 if (ord(ch) >= 0x1F000 or unicodedata.east_asian_width(ch) in ("W", "F")) else (0 if unicodedata.combining(ch) else 1)
        if cur_w + cw > target:
            break
        out.append(ch)
        cur_w += cw
        i += 1
    out.append(f"{_NEO.R}...")
    return "".join(out)

def _print_mini_box(tag: str, msg: str, t: str, color: str):
    N = _NEO
    tw = _zx_term_width()
    inner_w = max(28, tw - 2)
    header = f" {tag} • {t} "
    if _vis_len(header) > inner_w - 6:
        header = f" {tag[:10]} • {t} "
    body_txt = _fit_ansi(str(msg), inner_w - 2)
    top_dashes = max(1, inner_w - _vis_len(header) - 4)
    pad_right = max(0, inner_w - 2 - _vis_len(body_txt))
    print(
        f" {color}╭─[ {N.GOLD}{header}{color} ]{'─' * top_dashes}╮{N.R}\n"
        f" {color}│{N.R} {N.ICE}{body_txt}{N.R}{' ' * pad_right} {color}│{N.R}\n"
        f" {color}╰{'─' * inner_w}╯{N.R}",
        flush=True,
    )

def print_rule(title="", width=None, color=_NEO.CYAN):
    tw = width if width is not None else _zx_term_width()
    if title:
        t_fit = _fit_ansi(title, max(16, tw - 10))
        pad_len = max(0, tw - _vis_len(t_fit) - 8)
        left = pad_len // 2
        right = pad_len - left
        print(f" {color}{'═' * left}◆ {_NEO.GOLD}{t_fit}{color} ◆{'═' * right}{_NEO.R}", flush=True)
    else:
        print(f" {color}{'═' * tw}{_NEO.R}", flush=True)

def print_success(text: str):
    N = _NEO
    print(f" {N.EMERALD}✔ {N.ICE}{_fit_ansi(text, _zx_term_width()-4)}{N.R}", flush=True)

def print_error(text: str):
    N = _NEO
    print(f" {N.CRIMSON}✘ {N.ICE}{_fit_ansi(text, _zx_term_width()-4)}{N.R}", flush=True)

def print_warning(text: str):
    N = _NEO
    print(f" {N.AMBER}⚠ {N.ICE}{_fit_ansi(text, _zx_term_width()-4)}{N.R}", flush=True)

def print_info(text: str):
    N = _NEO
    print(f" {N.SKY}◈ {N.ICE}{_fit_ansi(text, _zx_term_width()-4)}{N.R}", flush=True)

class BotState:
    def __init__(self):
        self.accounts: Dict[str, dict] = {}
        self.account_credentials: Dict[str, dict] = {}
        self.account_workers: Dict[str, asyncio.Task] = {}
        self.auth_to_game_id: Dict[str, str] = {}
        self.game_to_auth_id: Dict[str, str] = {}
        self.writers: Dict[str, list] = {}
        self.logs: List[dict] = []
        self.total_matches = 0
        self.matches_started = 0
        self.total_exp_gained = 0
        self.create_progress: List[str] = []
        self.creating = False
        self.create_meta: Dict[str, Any] = {
            "active": False,
            "step": 0,
            "done": 0,
            "total": TEAM_SIZE,
            "region": "BD",
            "clan_id": "",
            "started_at": 0.0,
            "stage_text": "Idle",
        }
        self.start_time = time.time()
        self.paused: set = set()
        self.on_match_complete_cb = None

    def log(self, msg: str, level: str = "info"):
        try:
            N = _NEO
            t = datetime.now().strftime("%H:%M:%S")
            s = str(msg)
            self.logs.append({"t": time.time(), "time": t, "message": s, "level": level})
            if len(self.logs) > 600:
                self.logs = self.logs[-600:]

            lvl = (level or "info").lower()
            up = s.upper()

            if "[MATCH FOUND]" in up:
                _print_mini_box("MATCH FOUND", s, t, N.GOLD)
            elif "[SEARCH]" in up:
                _print_mini_box("MATCHMAKING", s, t, N.CYAN)
            elif "COMPLETE" in up or "GLORY +" in up or "FINISHED NATURALLY" in up or "END CMD=" in up:
                _print_mini_box("MATCH DONE", s, t, N.EMERALD)
            elif "[SQUAD]" in up or "[TEAM]" in up or "FULL TEAM" in up:
                _print_mini_box("SQUAD", s, t, N.VIOLET)
            elif "[MATCH #" in up or "[ONLINE]" in up:
                _print_mini_box("LIVE", s, t, N.TEAL)
            else:
                if lvl in ("success", "ok"):
                    c, tag = N.EMERALD, "OK  "
                elif lvl == "error":
                    c, tag = N.CRIMSON, "FAIL"
                elif lvl in ("warning", "warn"):
                    c, tag = N.AMBER, "WARN"
                else:
                    c, tag = N.CYAN, "INFO"
                prefix_str = f" {N.SLATE}{t}{N.R} {N.CYAN}│{N.R} {c}{tag}{N.R} {N.SLATE}▸{N.R} "
                avail = max(14, _zx_term_width() - _vis_len(prefix_str))
                print(f"{prefix_str}{N.ICE}{_fit_ansi(s, avail)}{N.R}", flush=True)
        except Exception:
            pass

    def _resolve_uid(self, uid: Any) -> str:
        s = str(uid)
        if s in self.accounts:
            return s
        mapped = self.auth_to_game_id.get(s)
        if mapped and mapped in self.accounts:
            return mapped
        mapped2 = self.game_to_auth_id.get(s)
        if mapped2 and mapped2 in self.accounts:
            return mapped2
        return mapped or s

    def get_account(self, uid: Any) -> dict:
        if not uid:
            return {}
        return self.accounts.get(self._resolve_uid(uid), {})

    def register_account(self, uid, nickname, region="BD", level=1, exp=0,
                         likes=0, token=None, auth_uid=None, group_id=None, clan_id=None):
        uid = str(uid)
        auth_s = str(auth_uid) if auth_uid else None
        existing = dict(self.accounts.get(uid, {}))
        if auth_s and auth_s != uid and auth_s in self.accounts:
            old_rec = self.accounts.pop(auth_s)
            for k, v in old_rec.items():
                existing.setdefault(k, v)
        if auth_s:
            self.auth_to_game_id[auth_s] = uid
            self.game_to_auth_id[uid] = auth_s
            if auth_s in self.paused:
                self.paused.add(uid)
        prev_status = existing.get("status")
        cur_status = prev_status if prev_status in ("PAUSED", "IN_MATCH", "SEARCHING", "IN_TEAM") else "ONLINE"
        self.accounts[uid] = {
            "uid": uid,
            "account_id": uid,
            "nickname": nickname,
            "region": region,
            "level": level,
            "exp": exp,
            "likes": likes,
            "rank": existing.get("rank", 0),
            "rank_name": existing.get("rank_name", "Bronze"),
            "rank_points": existing.get("rank_points", 0),
            "initial_rank_points": existing.get("initial_rank_points", 0),
            "gained_rank_points": existing.get("gained_rank_points", 0),
            "token": token or existing.get("token"),
            "auth_uid": auth_s or existing.get("auth_uid"),
            "group_id": group_id or existing.get("group_id"),
            "clan_id": clan_id or existing.get("clan_id"),
            "status": cur_status,
            "current_exp": exp,
            "initial_exp": existing.get("initial_exp", exp),
            "gained_exp": existing.get("gained_exp", 0),
            "matches": existing.get("matches", 0),
            "matches_played": existing.get("matches", 0),
            "active_matches": existing.get("active_matches", 0),
            "last_match_time": existing.get("last_match_time", "Ready"),
            "is_paused": (cur_status == "PAUSED"),
            "updated_at": time.time(),
        }

    def update_status(self, uid, status, matches=0):
        key = self._resolve_uid(uid)
        if key in self.accounts:
            self.accounts[key]["status"] = status
            self.accounts[key]["active_matches"] = matches
            self.accounts[key]["is_paused"] = (status == "PAUSED")
            self.accounts[key]["updated_at"] = time.time()

    def update_exp(self, uid, exp, level=None):
        key = self._resolve_uid(uid)
        if key in self.accounts:
            a = self.accounts[key]
            old = a.get("current_exp", 0)
            if exp > old:
                diff = exp - old
                a["gained_exp"] = a.get("gained_exp", 0) + diff
                self.total_exp_gained += diff
            a["current_exp"] = exp
            a["exp"] = exp
            if level:
                a["level"] = level
            a["updated_at"] = time.time()

    def update_rank(self, uid, rank: int = 0, rank_points: int = 0, rank_name: str = ""):
        key = self._resolve_uid(uid)
        if key in self.accounts:
            a = self.accounts[key]
            rk = int(rank or 0)
            rp = int(rank_points or 0)
            if rk > 0:
                a["rank"] = rk
            if rank_name:
                a["rank_name"] = rank_name
            if rp > 0:
                if not a.get("initial_rank_points"):
                    a["initial_rank_points"] = rp
                old_rp = int(a.get("rank_points", 0) or 0)
                if rp > old_rp and old_rp > 0:
                    a["gained_rank_points"] = a.get("gained_rank_points", 0) + (rp - old_rp)
                a["rank_points"] = rp
            a["updated_at"] = time.time()

    def increment_match(self, uid):
        self.total_matches += 1
        key = self._resolve_uid(uid)
        if key in self.accounts:
            m = self.accounts[key].get("matches", 0) + 1
            self.accounts[key]["matches"] = m
            self.accounts[key]["matches_played"] = m
            self.accounts[key]["last_match_time"] = datetime.now().strftime("%H:%M:%S")
            self.accounts[key]["updated_at"] = time.time()

    def increment_match_started(self):
        self.matches_started += 1

    def is_paused(self, uid: str) -> bool:
        s = str(uid)
        key = self._resolve_uid(s)
        alt = self.game_to_auth_id.get(key)
        return (s in self.paused) or (key in self.paused) or (bool(alt) and alt in self.paused)

    def toggle_pause(self, uid: str, state: Optional[bool] = None) -> bool:
        s = str(uid)
        key = self._resolve_uid(s)
        alt = self.game_to_auth_id.get(key)
        if state is None:
            state = not self.is_paused(s)
        targets = {x for x in (s, key, alt) if x}
        if state:
            self.paused.update(targets)
            self.update_status(key, "PAUSED")
        else:
            self.paused.difference_update(targets)
            self.update_status(key, "ONLINE")
        return state

    def register_writer(self, uid, w):
        self.writers.setdefault(str(uid), []).append(w)

    def unregister_writer(self, uid, w):
        try:
            self.writers.get(str(uid), []).remove(w)
        except Exception:
            pass

    def close_writers_for_account(self, uid):
        for w in list(self.writers.get(str(uid), [])):
            try:
                w.close()
            except Exception:
                pass
        self.writers[str(uid)] = []

bot_state = BotState()

import engine
engine.set_bot_state(bot_state)

def _load_glory() -> int:
    if os.path.exists(GLORY_FILE):
        try:
            with open(GLORY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return int(data.get("glory", 0))
        except Exception:
            pass
    return 0

def load_users() -> dict:
    if not os.path.exists(USERS_FILE):
        default_users = {
            "admin": {
                "password": hashlib.sha256(ADMIN_PASSWORD.encode()).hexdigest(),
                "is_admin": True,
                "credits": 999999,
                "guilds": [],
                "created": time.time(),
            }
        }
        save_users(default_users)
        return default_users
    try:
        with open(USERS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            admin_pwd_hash = hashlib.sha256(ADMIN_PASSWORD.encode()).hexdigest()
            if "admin" not in data or data.get("admin", {}).get("password") != admin_pwd_hash:
                data["admin"] = {
                    "password": admin_pwd_hash,
                    "is_admin": True,
                    "credits": 999999,
                    "guilds": data.get("admin", {}).get("guilds", []),
                    "created": data.get("admin", {}).get("created", time.time()),
                }
                save_users(data)
            return data
    except Exception:
        return {}

def save_users(users: dict):
    with open(USERS_FILE, "w", encoding="utf-8") as f:
        json.dump(users, f, indent=2)

def load_coupons() -> dict:
    if not os.path.exists(COUPONS_FILE):
        default_coupons = {
            "ZX-PRO-GLORY": {"credits": 500, "created": time.time(), "used_by": None},
            "ZX-WELCOME": {"credits": 50, "created": time.time(), "used_by": None},
        }
        save_coupons(default_coupons)
        return default_coupons
    try:
        with open(COUPONS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def save_coupons(coupons: dict):
    with open(COUPONS_FILE, "w", encoding="utf-8") as f:
        json.dump(coupons, f, indent=2)

def load_notices() -> list:
    if not os.path.exists(NOTICES_FILE):
        return []
    try:
        with open(NOTICES_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []

def save_notices(notices: list):
    with open(NOTICES_FILE, "w", encoding="utf-8") as f:
        json.dump(notices, f, indent=2)

def _hash_password(pw: str) -> str:
    return hashlib.sha256(pw.encode()).hexdigest()

def _make_session_token() -> str:
    return secrets.token_urlsafe(32)

def _current_user(request):
    token = request.cookies.get("session")
    if not token or token not in _sessions:
        return None
    return _sessions[token]

def save_team_file(clan_id: str, region: str, accounts: list, group_id: Optional[str] = None) -> str:
    gid = group_id or str(clan_id)
    path = os.path.join(TEAMS_DIR, f"group_{gid}.json")
    data = {
        "clan_id": str(clan_id),
        "region": str(region).upper(),
        "group_id": str(gid),
        "created_at": time.time(),
        "accounts": accounts,
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    return str(gid)

def load_all_team_files() -> list:
    teams = []
    if not os.path.exists(TEAMS_DIR):
        return teams
    for f in os.listdir(TEAMS_DIR):
        if f.startswith("group_") and f.endswith(".json"):
            try:
                with open(os.path.join(TEAMS_DIR, f), "r", encoding="utf-8") as fp:
                    d = json.load(fp)
                    accs = d.get("accounts", [])
                    if accs:
                        d["uids"] = [str(a.get("uid")) for a in accs if a.get("uid")]
                        d["account_ids"] = [str(a.get("account_id")) for a in accs if a.get("account_id")]
                        d["count"] = len(accs)
                        teams.append(d)
            except Exception:
                pass
    return teams

def _json_serializer(obj):
    if isinstance(obj, (bytes, bytearray)):
        return {"__bytes_hex__": bytes(obj).hex()}
    raise TypeError(f"Type {type(obj)} not serializable")

def _json_deserializer(obj):
    if isinstance(obj, dict):
        if "__bytes_hex__" in obj and len(obj) == 1:
            try:
                return bytes.fromhex(obj["__bytes_hex__"])
            except Exception:
                return b""
        return {k: _json_deserializer(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_json_deserializer(x) for x in obj]
    return obj

def _load_token_cache() -> dict:
    if os.path.exists(TOKEN_CACHE_FILE):
        try:
            with open(TOKEN_CACHE_FILE, "r", encoding="utf-8") as f:
                content = f.read().strip()
            if content:
                parsed = _json_deserializer(json.loads(content))
                if isinstance(parsed, dict):
                    return parsed
        except Exception:
            pass
    return {}

def _save_token_cache(cache: dict) -> None:
    try:
        tmp = TOKEN_CACHE_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cache, f, indent=2, default=_json_serializer)
        os.replace(tmp, TOKEN_CACHE_FILE)
    except Exception:
        pass

def cache_set(uid: str, data: dict) -> None:
    cache = _load_token_cache()
    entry = dict(data)
    now_t = time.time()
    entry["timestamp"] = now_t
    entry["cached_at"] = now_t
    cache[str(uid)] = entry
    _save_token_cache(cache)

def cache_invalidate(uid: str) -> None:
    cache = _load_token_cache()
    if str(uid) in cache:
        del cache[str(uid)]
        _save_token_cache(cache)

async def create_four_accounts(region: str, clan_id: str, count: int = 4, password_prefix: str = "ZX", owner_username: Optional[str] = None, group_id: Optional[str] = None):
    bot_state.creating = True
    bot_state.create_progress = []
    bot_state.create_meta = {
        "active": True,
        "step": 1,
        "done": 0,
        "total": count,
        "region": region,
        "clan_id": str(clan_id),
        "started_at": time.time(),
        "stage_text": f"Connecting to {region} guest service...",
    }

    def _prog(s: str):
        bot_state.create_progress.append(s)
        bot_state.create_meta["stage_text"] = str(s)
        m = re.search(r"(\d+)\s*/\s*(\d+)", str(s))
        if m:
            try:
                bot_state.create_meta["done"] = min(count, int(m.group(1)))
                bot_state.create_meta["step"] = 2
            except Exception:
                pass
        bot_state.log(s, "info")

    try:
        _prog(f"[JIHAD ZX GENERATOR] Initializing Active Guest Generation ({count} bots, Region: {region})...")
        bot_state.create_meta["step"] = 2
        loop = asyncio.get_running_loop()

        accounts = await loop.run_in_executor(
            None,
            lambda: AccountGenerator.generate_batch(
                count=count,
                region=region,
                prefix="ZX",
                active_mode=True,
                callback=_prog
            )
        )

        if not accounts:
            _prog("Account generation failed. Please try again.")
            bot_state.create_meta["active"] = False
            return []

        bot_state.create_meta["done"] = len(accounts)
        bot_state.create_meta["step"] = 3
        bot_state.create_meta["stage_text"] = f"Preparing group for clan {clan_id}..."

        team_accounts = [
            {
                "uid": str(a["uid"]),
                "password": str(a["password"]),
                "account_id": str(a.get("account_id", "")),
                "nickname": str(a.get("name", "")),
                "jwt_token": str(a.get("jwt_token") or a.get("token") or ""),
                "server_url": str(a.get("server_url") or ""),
                "functional_addrs": str(a.get("functional_addrs") or ""),
                "informational_addrs": str(a.get("informational_addrs") or ""),
                "server_time": int(a.get("server_time") or time.time()),
                "aes_ak": a.get("aes_ak", ""),
                "iv_i": a.get("iv_i", "")
            }
            for a in accounts
        ]
        base_gid = str(group_id or clan_id)
        uid_to_gid: Dict[str, str] = {}
        chunks = [team_accounts[i:i + TEAM_SIZE] for i in range(0, len(team_accounts), TEAM_SIZE)]
        for c_idx, chunk in enumerate(chunks):
            chunk_gid = base_gid if len(chunks) == 1 else f"{base_gid}_t{c_idx + 1}"
            saved_gid = save_team_file(clan_id, region, chunk, group_id=chunk_gid)
            for ta in chunk:
                uid_to_gid[str(ta["uid"])] = saved_gid
            _prog(f"[TEAM SAVED] Created Group {saved_gid} ({len(chunk)} bots)")

        for a in accounts:
            uid_s = str(a["uid"])
            tok_val = a.get("jwt_token") or a.get("token")
            if not tok_val:
                continue
            ak_val = a.get("aes_ak")
            if isinstance(ak_val, str) and ak_val:
                try: ak_val = bytes.fromhex(ak_val)
                except Exception: ak_val = AES_KEY
            elif not isinstance(ak_val, (bytes, bytearray)):
                ak_val = AES_KEY

            iv_val = a.get("iv_i")
            if isinstance(iv_val, str) and iv_val:
                try: iv_val = bytes.fromhex(iv_val)
                except Exception: iv_val = AES_IV
            elif not isinstance(iv_val, (bytes, bytearray)):
                iv_val = AES_IV

            st_val = int(a.get("server_time") or time.time())
            entry = {
                "uid": uid_s,
                "password": str(a["password"]),
                "account_id": str(a.get("account_id") or uid_s),
                "nickname": str(a.get("name") or f"ZX_{uid_s[-4:]}"),
                "region": region,
                "level": int(a.get("level", 2) or 2),
                "exp": int(a.get("exp", 48) or 48),
                "likes": 0,
                "token": tok_val,
                "server_url": a.get("server_url") or "https://clientbp.ppmainecoonghj.com",
                "functional_addrs": a.get("functional_addrs") or "202.81.106.94:39699",
                "informational_addrs": a.get("informational_addrs") or "202.81.106.13:39801",
                "access_token": a.get("access_token"),
                "auth_type": "guest",
                "auth_uid": uid_s,
                "auth_password": str(a["password"]),
                "release_version": "OB55",
                "client_version": "1.132.21",
                "aes_ak": ak_val,
                "iv_i": iv_val,
                "server_time": st_val,
            }
            if entry.get("access_token"):
                cache_set(uid_s, entry)
                engine.cache_set(uid_s, entry)

        _prog(f"Launching {len(accounts)} JIHAD ZX BR Glory bot workers into lobby...")
        for i, a in enumerate(accounts):
            uid_s = str(a["uid"])
            acc_id_s = str(a.get("account_id") or uid_s)
            bot_gid = uid_to_gid.get(uid_s, base_gid)
            bot_state.register_account(
                uid=acc_id_s,
                nickname=str(a.get("name") or f"ZX_{uid_s[-4:]}"),
                region=region,
                level=int(a.get("level", 2) or 2),
                exp=int(a.get("exp", 48) or 48),
                likes=0,
                token=a.get("jwt_token") or a.get("token"),
                auth_uid=uid_s,
                group_id=bot_gid,
                clan_id=str(clan_id),
            )
            bot_state.update_status(acc_id_s, "CONNECTING", 0)
            task = asyncio.create_task(engine.account_loop_guest(
                uid_s, a["password"],
                region_override=region, clan_override=clan_id,
                group_id=bot_gid
            ))
            bot_state.account_workers[uid_s] = task
            _prog(f"Bot worker {i+1}/{len(accounts)} active (UID: {a['uid']})")
            await asyncio.sleep(0.2)

        bot_state.create_meta["stage_text"] = f"Group ready · {len(accounts)}/{count} bots live!"
        _prog(f"All {len(accounts)} bots active & matchmaking")
        return accounts

    except Exception as e:
        _prog(f"Error during squad creation: {e}")
        return []
    finally:
        bot_state.creating = False
        bot_state.create_meta["active"] = False

async def serve_index(request):
    path = os.path.join(TEMPLATES_DIR, "index.html")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return aiohttp.web.Response(text=f.read(), content_type="text/html")
    return aiohttp.web.Response(text="<h1>JIHAD ZX PRO PANEL</h1><p>index.html not found</p>", content_type="text/html")

async def serve_dashboard(request):
    path = os.path.join(TEMPLATES_DIR, "dashboard.html")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return aiohttp.web.Response(text=f.read(), content_type="text/html")
    return aiohttp.web.Response(text="<h1>JIHAD ZX PRO DASHBOARD</h1><p>dashboard.html not found</p>", content_type="text/html")

async def serve_login(request):
    path = os.path.join(TEMPLATES_DIR, "login.html")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return aiohttp.web.Response(text=f.read(), content_type="text/html")
    return aiohttp.web.Response(text="<h1>JIHAD ZX PRO LOGIN</h1><p>login.html not found</p>", content_type="text/html")

async def serve_admin(request):
    path = os.path.join(TEMPLATES_DIR, "admin.html")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return aiohttp.web.Response(text=f.read(), content_type="text/html")
    return aiohttp.web.Response(text="<h1>JIHAD ZX PRO ADMIN</h1><p>admin.html not found</p>", content_type="text/html")

async def api_ping(request):
    return aiohttp.web.json_response({"pong": True, "app": "JIHAD ZX GLORY PRO", "version": "4.0"})

async def api_stats(request):
    accs = list(bot_state.accounts.values())
    online = sum(
        1 for a in accs
        if not a.get("is_paused")
        and any(k in str(a.get("status", "")).upper() for k in ("ONLINE", "IN_MATCH", "SEARCHING", "IN_TEAM", "JOINING", "CONNECTING"))
    )
    active_matches = sum(int(a.get("active_matches", 0) or 0) for a in accs)
    uptime = max(1, int(time.time() - bot_state.start_time))
    uptime_h = max(0.016, uptime / 3600.0)
    clan_hist = _load_clan_history()
    teams_raw = load_all_team_files()
    clan_summaries = {}
    for cid in {str(t.get("clan_id") or "") for t in teams_raw if t.get("clan_id")}:
        ch = clan_hist.get(cid, {})
        latest = dict(_clan_info_cache.get(cid, {}).get("data") or ch.get("last_info") or {})
        if not latest:
            latest = {
                "clan_id": cid,
                "clan_name": f"Guild {cid}",
                "level": 1,
                "member_count": 0,
                "capacity": 55,
                "captain_uid": 0,
                "slogan": "",
                "total_glory": 0,
                "weekly_glory": 0,
                "initial_total_glory": 0,
                "initial_weekly_glory": 0,
                "total_gained": 0,
                "weekly_gained": 0,
                "history": [],
            }
        else:
            init_t = int(ch.get("initial_total_glory", latest.get("total_glory", 0)) or 0)
            init_w = int(ch.get("initial_weekly_glory", latest.get("weekly_glory", 0)) or 0)
            cur_t = int(latest.get("total_glory", 0) or 0)
            cur_w = int(latest.get("weekly_glory", 0) or 0)
            latest["initial_total_glory"] = init_t
            latest["initial_weekly_glory"] = init_w
            latest["total_gained"] = max(0, cur_t - init_t)
            latest["weekly_gained"] = max(0, cur_w - init_w)
            latest["history"] = ch.get("history", [])[-40:]
        clan_summaries[cid] = latest

    data = {
        "accounts": accs,
        "logs": bot_state.logs[-150:],
        "total_accounts": len(accs),
        "total_online": online,
        "total_matches": bot_state.total_matches,
        "total_matches_started": bot_state.matches_started,
        "total_active_matches": active_matches,
        "total_gained_exp": bot_state.total_exp_gained,
        "total_glory": _load_glory(),
        "uptime": uptime,
        "exp_per_hour": int(bot_state.total_exp_gained / uptime_h),
        "matches_per_hour": int(bot_state.matches_started / uptime_h),
        "creating": bot_state.creating,
        "create_meta": bot_state.create_meta,
        "create_progress": bot_state.create_progress[-30:],
        "team_size": sum(len(ts["peers"]) for ts in _team_states.values()),
        "max_concurrent_matches": engine.MAX_CONCURRENT_MATCHES,
        "clans": clan_summaries,
    }
    return aiohttp.web.Response(
        text=json.dumps(data, default=str, ensure_ascii=False),
        content_type="application/json",
        charset="utf-8"
    )

async def api_state(request):
    return aiohttp.web.json_response({
        "creating": bot_state.creating,
        "create_meta": bot_state.create_meta,
        "create_progress": bot_state.create_progress[-40:],
        "accounts": list(bot_state.accounts.values()),
        "team_groups": list(_team_states.keys()),
    })

async def api_progress(request):
    return aiohttp.web.json_response({
        "creating": bot_state.creating,
        "create_meta": bot_state.create_meta,
        "create_progress": bot_state.create_progress[-50:],
    })

async def api_logs_clear(request):
    bot_state.logs = []
    return aiohttp.web.json_response({"ok": True})

async def api_create_team(request):
    try:
        body = await request.json()
        region = str(body.get("region", "BD")).upper()
        clan_id = str(body.get("clan_id", "")).strip() or "3101807266"
        count = int(body.get("count", TEAM_SIZE))
        if bot_state.creating:
            return aiohttp.web.json_response({"ok": False, "error": "Creation already in progress"})
        count = max(1, min(12, count))
        asyncio.create_task(create_four_accounts(region, clan_id, count, "ZX"))
        return aiohttp.web.json_response({"ok": True, "msg": f"Creating {count} JIHAD ZX bots for {region}..."})
    except Exception as e:
        return aiohttp.web.json_response({"ok": False, "error": str(e)})

async def api_account_add(request):
    try:
        body = await request.json()
        uid = str(body.get("uid", "")).strip()
        pwd = str(body.get("password", "")).strip()
        if not uid or not pwd:
            return aiohttp.web.json_response({"status": "error", "error": "UID and password required"})
        task = asyncio.create_task(engine.account_loop_guest(uid, pwd))
        bot_state.account_workers[uid] = task
        return aiohttp.web.json_response({"status": "ok"})
    except Exception as e:
        return aiohttp.web.json_response({"status": "error", "error": str(e)})

async def api_account_delete(request):
    try:
        body = await request.json()
        uid = str(body.get("uid", "")).strip()
        auth_uid = str(body.get("auth_uid", "")).strip()
        for k in (uid, auth_uid, bot_state.game_to_auth_id.get(uid), bot_state.auth_to_game_id.get(uid)):
            if not k:
                continue
            if k in bot_state.account_workers:
                bot_state.account_workers[k].cancel()
                bot_state.account_workers.pop(k, None)
            bot_state.accounts.pop(k, None)
            cache_invalidate(k)
            try:
                engine.cache_invalidate(k)
            except Exception:
                pass
        return aiohttp.web.json_response({"status": "ok"})
    except Exception as e:
        return aiohttp.web.json_response({"status": "error", "error": str(e)})

async def api_account_refresh(request):
    try:
        body = await request.json()
        uid = str(body.get("uid", "")).strip()
        asyncio.create_task(engine.refresh_account_profile(bot_state._resolve_uid(uid)))
        return aiohttp.web.json_response({"status": "ok"})
    except Exception as e:
        return aiohttp.web.json_response({"status": "error", "error": str(e)})

async def api_account_pause(request):
    try:
        body = await request.json()
        uid = str(body.get("uid", "")).strip()
        new_state = bot_state.toggle_pause(uid)
        return aiohttp.web.json_response({"status": "ok", "is_paused": new_state})
    except Exception as e:
        return aiohttp.web.json_response({"status": "error", "error": str(e)})

async def api_account_pause_all(request):
    try:
        accs = list(bot_state.accounts.keys())
        all_paused = all(bot_state.is_paused(u) for u in accs) if accs else False
        new_state = not all_paused
        for u in accs:
            bot_state.toggle_pause(u, new_state)
        return aiohttp.web.json_response({"status": "ok", "all_paused": new_state})
    except Exception as e:
        return aiohttp.web.json_response({"status": "error", "error": str(e)})

async def api_account_restart(request):
    try:
        body = await request.json()
        uid = str(body.get("uid", "")).strip()
        if not uid:
            return aiohttp.web.json_response({"ok": False, "error": "UID required"})
        resolved_key = bot_state._resolve_uid(uid)
        alt_auth = bot_state.game_to_auth_id.get(resolved_key) or uid
        for k in {uid, resolved_key, alt_auth}:
            if k in bot_state.account_workers:
                try:
                    bot_state.account_workers[k].cancel()
                except Exception:
                    pass
                bot_state.account_workers.pop(k, None)

        pwd = ""
        reg = None
        clan = None
        gid = "default"
        launch_uid = alt_auth
        for a in engine.load_accounts():
            if str(a.get("uid")) in (uid, alt_auth) or str(a.get("account_id")) in (uid, resolved_key):
                pwd = a.get("password", "")
                launch_uid = str(a.get("uid") or launch_uid)
                break
        if not pwd:
            for t in load_all_team_files():
                for a in t.get("accounts", []):
                    if str(a.get("uid")) in (uid, alt_auth) or str(a.get("account_id")) in (uid, resolved_key):
                        pwd = str(a.get("password", ""))
                        reg = t.get("region")
                        clan = t.get("clan_id")
                        gid = str(t.get("group_id") or t.get("clan_id") or "default")
                        launch_uid = str(a.get("uid") or launch_uid)
                        break
                if pwd:
                    break
        if not pwd:
            cred = bot_state.account_credentials.get(uid) or bot_state.account_credentials.get(resolved_key) or {}
            pwd = str(cred.get("auth_password") or cred.get("password") or "")
            launch_uid = str(cred.get("auth_uid") or cred.get("uid") or launch_uid)
            reg = reg or cred.get("region")
        if pwd:
            task = asyncio.create_task(engine.account_loop_guest(
                launch_uid, pwd, region_override=reg, clan_override=clan, group_id=gid
            ))
            bot_state.account_workers[launch_uid] = task
            bot_state.update_status(resolved_key, "CONNECTING", 0)
            bot_state.log(f"Restarted bot worker for UID {launch_uid}", "info")
            return aiohttp.web.json_response({"ok": True, "message": f"Worker restarted for {launch_uid}"})
        return aiohttp.web.json_response({"ok": False, "error": "Account not found"})
    except Exception as e:
        return aiohttp.web.json_response({"ok": False, "error": str(e)})

async def api_register(request):
    body = await request.json()
    u = str(body.get("username", "")).strip().lower()
    p = str(body.get("password", "")).strip()
    if not u or len(p) < 4:
        return aiohttp.web.json_response({"ok": False, "error": "Invalid username or password"})
    users = load_users()
    if u in users:
        return aiohttp.web.json_response({"ok": False, "error": "Username already exists"})
    users[u] = {
        "password": _hash_password(p),
        "is_admin": False,
        "credits": 20,
        "guilds": [],
        "created": time.time(),
    }
    save_users(users)
    return aiohttp.web.json_response({"ok": True})

async def api_login(request):
    body = await request.json()
    u = str(body.get("username", "")).strip().lower()
    p = str(body.get("password", "")).strip()
    users = load_users()
    user_rec = users.get(u)
    if not user_rec or user_rec.get("password") != _hash_password(p):
        return aiohttp.web.json_response({"ok": False, "error": "Invalid credentials"})
    tok = _make_session_token()
    _sessions[tok] = {"username": u, "is_admin": user_rec.get("is_admin", False)}
    resp = aiohttp.web.json_response({"ok": True, "is_admin": user_rec.get("is_admin", False)})
    resp.set_cookie("session", tok, max_age=86400 * 7, httponly=True)
    return resp

async def api_logout(request):
    tok = request.cookies.get("session")
    if tok and tok in _sessions:
        del _sessions[tok]
    resp = aiohttp.web.json_response({"ok": True})
    resp.del_cookie("session")
    return resp

async def api_me(request):
    s = _current_user(request)
    if not s:
        return aiohttp.web.json_response({"ok": False, "error": "Not authenticated"})
    users = load_users()
    user_rec = users.get(s["username"], {})
    return aiohttp.web.json_response({
        "ok": True,
        "username": s["username"],
        "is_admin": s.get("is_admin", False),
        "credits": user_rec.get("credits", 0),
        "guilds": user_rec.get("guilds", []),
    })

async def api_redeem(request):
    s = _current_user(request)
    if not s:
        return aiohttp.web.json_response({"ok": False, "error": "Not logged in"})
    body = await request.json()
    code = str(body.get("code", "")).strip().upper()
    coupons = load_coupons()
    if code not in coupons or coupons[code].get("used_by"):
        return aiohttp.web.json_response({"ok": False, "error": "Invalid or expired coupon"})
    credits = coupons[code].get("credits", 0)
    coupons[code]["used_by"] = s["username"]
    coupons[code]["used_at"] = time.time()
    save_coupons(coupons)
    users = load_users()
    users[s["username"]]["credits"] = users[s["username"]].get("credits", 0) + credits
    save_users(users)
    return aiohttp.web.json_response({"ok": True, "credits_added": credits, "new_balance": users[s["username"]]["credits"]})

async def api_start_guild(request):
    s = _current_user(request)
    if not s:
        return aiohttp.web.json_response({"ok": False, "error": "Not logged in"})
    body = await request.json()
    guild_id = str(body.get("clan_id") or body.get("guild_id", "")).strip()
    count = int(body.get("count", TEAM_SIZE))
    region = str(body.get("region", "BD")).upper()
    if not guild_id:
        return aiohttp.web.json_response({"ok": False, "error": "Guild / Clan ID is required"})
    users = load_users()
    u = users.get(s["username"])
    if not u or u.get("credits", 0) < count:
        return aiohttp.web.json_response({"ok": False, "error": f"Insufficient credits (Need {count}, Have {u.get('credits', 0)})"})
    u["credits"] -= count
    u.setdefault("guilds", []).append({
        "guild_id": guild_id,
        "clan_id": guild_id,
        "count": count,
        "region": region,
        "at": time.time()
    })
    save_users(users)
    asyncio.create_task(create_four_accounts(region, guild_id, count, "ZX", owner_username=s["username"]))
    return aiohttp.web.json_response({"ok": True, "credits_left": u["credits"]})

async def api_teams(request):
    teams = load_all_team_files()
    hist = _load_clan_history()
    now = time.time()
    enriched = []
    stale_clans = set()
    for t in teams:
        t_copy = dict(t)
        cid = str(t.get("clan_id") or "")
        reg = str(t.get("region") or "BD").upper()
        cached_c = _clan_info_cache.get(cid)
        if cid and (not cached_c or (now - cached_c.get("ts", 0)) >= _CLAN_CACHE_TTL):
            stale_clans.add((cid, reg))
        c_data = dict((cached_c or {}).get("data") or hist.get(cid, {}).get("last_info") or {})
        ch_rec = hist.get(cid, {})
        member_glory_map = ch_rec.get("member_glory", {})
        init_member_glory_map = ch_rec.get("initial_member_glory", {})

        bots_live = []
        active_list = []
        played_list = []
        total_exp_gained = 0
        group_member_glory = 0
        group_member_gained = 0
        alive = 0
        for a in t.get("accounts", []):
            auid = str(a.get("uid", ""))
            gid = str(a.get("account_id", "") or auid)
            live = bot_state.get_account(auid) or bot_state.get_account(gid)
            st = str(live.get("status") or "CONNECTING").upper()
            paused = bool(live.get("is_paused") or st == "PAUSED")
            am = int(live.get("active_matches", 0) or 0)
            mp = int(live.get("matches_played", live.get("matches", 0)) or 0)
            gx = int(live.get("gained_exp", 0) or 0)
            mg = int(member_glory_map.get(gid) or member_glory_map.get(auid) or 0)
            img = int(init_member_glory_map.get(gid) or init_member_glory_map.get(auid) or 0)
            mg_gain = max(0, mg - img) if img > 0 else mg
            group_member_glory += mg
            group_member_gained += mg_gain
            if not paused and any(k in st for k in ("ONLINE", "IN_MATCH", "SEARCHING", "IN_TEAM", "JOINING", "CONNECTING")):
                alive += 1
            active_list.append(am)
            played_list.append(mp)
            total_exp_gained += gx
            bots_live.append({
                "uid": str(live.get("uid") or gid),
                "auth_uid": auid,
                "nickname": live.get("nickname") or a.get("nickname") or f"ZX_{auid[-4:]}",
                "status": st,
                "is_paused": paused,
                "active_matches": am,
                "matches_played": mp,
                "level": int(live.get("level") or a.get("level") or 2),
                "exp": int(live.get("exp") or a.get("exp") or 48),
                "gained_exp": gx,
                "rank": int(live.get("rank") or a.get("rank") or 0),
                "rank_name": str(live.get("rank_name") or "Bronze"),
                "rank_points": int(live.get("rank_points") or a.get("rank_points") or 0),
                "gained_rank_points": int(live.get("gained_rank_points") or 0),
                "clan_glory": mg,
                "gained_glory": mg_gain,
                "last_match_time": live.get("last_match_time") or "Ready",
            })

        active_matches = max(active_list) if active_list else 0
        matches_played = max(played_list) if played_list else 0

        cur_t = int(c_data.get("total_glory", 0) or 0)
        cur_w = int(c_data.get("weekly_glory", 0) or 0)
        init_t = int(ch_rec.get("initial_total_glory", cur_t) or 0)
        init_w = int(ch_rec.get("initial_weekly_glory", cur_w) or 0)
        c_summary = {
            "clan_id": cid,
            "clan_name": c_data.get("clan_name") or f"Guild {cid}",
            "level": int(c_data.get("level", 1) or 1),
            "slogan": str(c_data.get("slogan") or ""),
            "captain_uid": int(c_data.get("captain_uid", 0) or 0),
            "member_count": int(c_data.get("member_count", 0) or 0),
            "capacity": int(c_data.get("capacity", 55) or 55),
            "region": str(c_data.get("region") or reg),
            "total_glory": cur_t,
            "weekly_glory": cur_w,
            "initial_total_glory": init_t,
            "initial_weekly_glory": init_w,
            "total_gained": max(0, cur_t - init_t),
            "weekly_gained": max(0, cur_w - init_w),
            "history": ch_rec.get("history", [])[-40:],
        }

        t_copy["clan_name"] = c_summary["clan_name"]
        t_copy["clan_info"] = c_summary
        t_copy["group_glory"] = group_member_glory if group_member_glory > 0 else (total_exp_gained + matches_played * 40)
        t_copy["group_glory_gained"] = group_member_gained
        t_copy["bots_live"] = bots_live
        t_copy["alive_bots"] = alive
        t_copy["active_matches"] = active_matches
        t_copy["matches_played"] = matches_played
        t_copy["total_gained_exp"] = total_exp_gained
        t_copy["uptime_seconds"] = max(1, int(now - max(float(t.get("created_at") or bot_state.start_time), bot_state.start_time)))
        enriched.append(t_copy)

    for cid, reg in stale_clans:
        try:
            asyncio.create_task(fetch_clan_info_live(cid, region=reg))
        except Exception:
            pass
    return aiohttp.web.json_response({"ok": True, "teams": enriched, "max_concurrent_matches": engine.MAX_CONCURRENT_MATCHES})

async def api_team_delete(request):
    body = await request.json()
    gid = str(body.get("group_id") or body.get("clan_id") or "").strip()
    if not gid:
        return aiohttp.web.json_response({"ok": False, "error": "group_id or clan_id required"})
    paths = [os.path.join(TEAMS_DIR, f"group_{gid}.json")]
    if os.path.exists(TEAMS_DIR):
        for fname in os.listdir(TEAMS_DIR):
            if fname.startswith("group_") and fname.endswith(".json"):
                fp = os.path.join(TEAMS_DIR, fname)
                if fp in paths:
                    continue
                try:
                    with open(fp, "r", encoding="utf-8") as f:
                        d = json.load(f)
                    if str(d.get("clan_id", "")) == gid or str(d.get("group_id", "")) == gid:
                        paths.append(fp)
                except Exception:
                    pass
    for path in paths:
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    d = json.load(f)
                    for a in d.get("accounts", []):
                        u = str(a.get("uid", ""))
                        aid = str(a.get("account_id", ""))
                        for k in {u, aid, bot_state.auth_to_game_id.get(u)}:
                            if not k:
                                continue
                            if k in bot_state.account_workers:
                                bot_state.account_workers[k].cancel()
                                bot_state.account_workers.pop(k, None)
                            bot_state.accounts.pop(k, None)
                os.remove(path)
            except Exception:
                pass
    return aiohttp.web.json_response({"ok": True})

async def api_change_password(request):
    s = _current_user(request)
    if not s:
        return aiohttp.web.json_response({"ok": False, "error": "Not logged in"})
    body = await request.json()
    old_pw = str(body.get("old_password", "")).strip()
    new_pw = str(body.get("new_password", "")).strip()
    if not old_pw or not new_pw:
        return aiohttp.web.json_response({"ok": False, "error": "Password required"})
    if len(new_pw) < 4:
        return aiohttp.web.json_response({"ok": False, "error": "New password too short (min 4)"})
    users = load_users()
    u = users.get(s["username"])
    if not u or u.get("password") != _hash_password(old_pw):
        return aiohttp.web.json_response({"ok": False, "error": "Incorrect current password"})
    u["password"] = _hash_password(new_pw)
    users[s["username"]] = u
    save_users(users)
    return aiohttp.web.json_response({"ok": True})

async def api_squad_info(request):
    s = _current_user(request)
    if not s:
        return aiohttp.web.json_response({"ok": False, "error": "Not logged in"})
    clan_id = str(request.rel_url.query.get("clan_id", "")).strip()
    if not clan_id:
        return aiohttp.web.json_response({"ok": False, "error": "clan_id is required"})
    bots = []
    token_cache = _load_token_cache()
    for t in load_all_team_files():
        if str(t.get("clan_id", "")) != clan_id:
            continue
        for a in t.get("accounts", []):
            auth_uid = str(a.get("uid", "")).strip()
            account_id = str(a.get("account_id", "")).strip()
            acc_info = bot_state.get_account(auth_uid) or bot_state.get_account(account_id)
            token = acc_info.get("token") or (token_cache.get(auth_uid) or {}).get("token") or ""
            nickname = acc_info.get("nickname") or a.get("nickname") or f"ZX_{auth_uid[-4:]}"
            bots.append({
                "nickname": nickname,
                "account_id": account_id or auth_uid,
                "auth_uid": auth_uid,
                "password": str(a.get("password", "")),
                "token": token,
                "level": int(acc_info.get("level") or a.get("level") or 2),
                "region": str(acc_info.get("region") or t.get("region") or "BD"),
            })
    return aiohttp.web.json_response({"ok": True, "clan_id": clan_id, "bots": bots})

async def api_history(request):
    s = _current_user(request)
    if not s:
        return aiohttp.web.json_response({"ok": False, "error": "Not logged in"})
    users = load_users()
    u = users.get(s["username"], {})
    guilds = list(u.get("guilds", []))
    guilds.sort(key=lambda g: g.get("at", 0), reverse=True)
    all_teams = load_all_team_files()
    for g in guilds:
        gid = str(g.get("clan_id") or g.get("guild_id", ""))
        g["current_bots"] = sum(len(t["accounts"]) for t in all_teams if str(t["clan_id"]) == gid)
    return aiohttp.web.json_response({"ok": True, "history": guilds})

async def api_notices(request):
    return aiohttp.web.json_response({
        "ok": True,
        "notices": [n for n in load_notices() if n.get("active", True)],
    })

_clan_info_cache: Dict[str, dict] = {}
_CLAN_CACHE_TTL = 10.0

async def _fast_refresh_clan_for_uid(uid: str):
    try:
        acc = bot_state.get_account(uid)
        cid = str(acc.get("clan_id") or "")
        reg = str(acc.get("region") or "BD").upper()
        if cid and cid.isdigit():
            await fetch_clan_info_live(cid, region=reg, force=True)
    except Exception:
        pass

bot_state.on_match_complete_cb = _fast_refresh_clan_for_uid

def _load_clan_history() -> dict:
    if os.path.exists(CLAN_HISTORY_FILE):
        try:
            with open(CLAN_HISTORY_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
                return d if isinstance(d, dict) else {}
        except Exception:
            pass
    return {}

def _save_clan_history(data: dict) -> None:
    try:
        tmp = CLAN_HISTORY_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp, CLAN_HISTORY_FILE)
    except Exception:
        pass

def _pick_clan_auth(region: str = "BD") -> Tuple[str, str]:
    reg = str(region or "BD").upper()
    default_url = "https://client.ind.freefiremobile.com" if reg == "IND" else (
        "https://client.us.freefiremobile.com" if reg in ("BR", "US", "NA") else "https://clientbp.ppmainecoonghj.com"
    )
    for src in (list(bot_state.account_credentials.values()), list(_load_token_cache().values())):
        for item in src:
            if not isinstance(item, dict):
                continue
            tok = item.get("token") or item.get("jwt_token")
            if tok:
                srv = item.get("server_url") or default_url
                return str(tok), str(srv).rstrip("/")
    for acc in bot_state.accounts.values():
        tok = acc.get("token")
        if tok:
            return str(tok), default_url
    return "", default_url

async def fetch_clan_info_live(clan_id: str, region: str = "BD", force: bool = False) -> dict:
    cid = str(clan_id or "").strip()
    if not cid or not cid.isdigit():
        return {"ok": False, "clan_id": cid, "clan_name": f"Guild {cid}"}

    now = time.time()
    cached = _clan_info_cache.get(cid)
    if not force and cached and (now - cached.get("ts", 0)) < _CLAN_CACHE_TTL:
        return cached["data"]

    hist = _load_clan_history()
    ch = hist.setdefault(cid, {
        "initial_total_glory": None,
        "initial_weekly_glory": None,
        "started_at": now,
        "history": [],
        "last_info": {},
    })

    info_res: Dict[str, Any] = {}
    member_glory_map: Dict[str, int] = {}
    tok, base_url = _pick_clan_auth(region)
    if tok:
        try:
            req_msg = clan_info_pb2.GuildReq()
            req_msg.guildId = int(cid)
            req_msg.garena = 1
            payload = AES.new(AES_KEY, AES.MODE_CBC, AES_IV).encrypt(pad(req_msg.SerializeToString(), AES.block_size))
            hdrs = {
                "User-Agent": "UnityPlayer/2018.4.12f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
                "Accept": "*/*",
                "Accept-Encoding": "deflate, gzip",
                "Authorization": f"Bearer {tok}",
                "Content-Type": "application/x-www-form-urlencoded",
                "X-GA": "v1 1",
                "X-GA-SV": str(int(now)),
                "ReleaseVersion": "OB55",
                "X-Unity-Version": "2018.4.12f1",
                "Host": base_url.replace("https://", "").replace("http://", "").split("/")[0],
            }
            async with httpx.AsyncClient(timeout=8.0, verify=False) as hc:
                r = await hc.post(f"{base_url}/GetClanMainPageInfo", headers=hdrs, content=payload)
                if r.status_code == 200 and r.content and len(r.content) >= 10:
                    resp_pb = clan_info_pb2.GuildInfoResponse()
                    resp_pb.ParseFromString(r.content)
                    gi = resp_pb.guildInfo
                    if gi and (gi.clanName or gi.clanId):
                        info_res = {
                            "clan_id": str(gi.clanId or cid),
                            "clan_name": str(gi.clanName or f"Guild {cid}"),
                            "captain_uid": int(gi.captainUid or 0),
                            "level": int(gi.clanLevel or 1),
                            "capacity": int(gi.capacity or 55),
                            "member_count": int(gi.memberNum or 0),
                            "slogan": str(gi.slogan or gi.description or ""),
                            "region": str(gi.region or region or "BD"),
                            "honor_points": int(gi.honorPoints or 0),
                            "total_glory": int(gi.totalActivity or 0),
                            "weekly_glory": int(gi.weeklyActivity or 0),
                            "next_reward_at": int(resp_pb.nextRewardAt or 0),
                        }
                try:
                    rm = await hc.post(f"{base_url}/GetClanMembers", headers=hdrs, content=payload)
                    if rm.status_code == 200 and rm.content and len(rm.content) >= 10:
                        m_pb = clan_info_pb2.GuildInfoResponse()
                        m_pb.ParseFromString(rm.content)
                        for m in m_pb.members:
                            muid = str(getattr(m.basicInfo, "uid", 0) or 0)
                            if muid and muid != "0":
                                member_glory_map[muid] = int(getattr(m, "weeklyActivity", 0) or getattr(m, "contribution", 0) or 0)
                                mrk = int(getattr(m.basicInfo, "rank", 0) or 0)
                                mrp = int(getattr(m.basicInfo, "rankPoints", 0) or 0)
                                mlv = int(getattr(m.basicInfo, "level", 0) or 0)
                                mex = int(getattr(m.basicInfo, "exp", 0) or 0)
                                if mlv > 0 or mex > 0:
                                    bot_state.update_exp(muid, mex, mlv if mlv > 0 else None)
                                if mrk > 0 or mrp > 0:
                                    bot_state.update_rank(muid, mrk, mrp, engine._br_rank_name(mrk, mrp))
                except Exception:
                    pass
        except Exception:
            pass

    if not info_res:
        info_res = dict(ch.get("last_info") or {})
        info_res.setdefault("clan_id", cid)
        info_res.setdefault("clan_name", f"Guild {cid}")
        info_res.setdefault("captain_uid", 0)
        info_res.setdefault("level", 1)
        info_res.setdefault("capacity", 55)
        info_res.setdefault("member_count", 0)
        info_res.setdefault("slogan", "")
        info_res.setdefault("region", str(region or "BD").upper())
        info_res.setdefault("honor_points", 0)
        info_res.setdefault("total_glory", 0)
        info_res.setdefault("weekly_glory", 0)
        info_res.setdefault("next_reward_at", 0)

    cur_t = int(info_res.get("total_glory", 0) or 0)
    cur_w = int(info_res.get("weekly_glory", 0) or 0)

    if ch.get("initial_total_glory") is None and cur_t > 0:
        ch["initial_total_glory"] = cur_t
    if ch.get("initial_weekly_glory") is None or (cur_w > 0 and cur_w < int(ch.get("initial_weekly_glory") or 0)):
        ch["initial_weekly_glory"] = cur_w

    init_t = int(ch.get("initial_total_glory") or 0)
    init_w = int(ch.get("initial_weekly_glory") or 0)
    total_gained = max(0, cur_t - init_t)
    weekly_gained = max(0, cur_w - init_w)

    pts = list(ch.get("history") or [])
    last_pt = pts[-1] if pts else None
    should_append = (
        last_pt is None
        or (now - float(last_pt.get("t", 0))) >= 45
        or last_pt.get("weekly_glory") != cur_w
        or last_pt.get("total_glory") != cur_t
    )
    if should_append:
        pts.append({
            "t": int(now),
            "time": datetime.now().strftime("%H:%M"),
            "total_glory": cur_t,
            "weekly_glory": cur_w,
            "weekly_gained": weekly_gained,
            "total_gained": total_gained,
        })
        if len(pts) > 40:
            pts = pts[-40:]
    ch["history"] = pts
    ch["last_info"] = info_res
    if member_glory_map:
        ch["member_glory"] = member_glory_map
        init_mg = ch.setdefault("initial_member_glory", {})
        for muid, mval in member_glory_map.items():
            if muid not in init_mg or (mval > 0 and init_mg.get(muid, 0) == 0):
                init_mg[muid] = int(mval)
    hist[cid] = ch
    _save_clan_history(hist)

    out = {
        "ok": True,
        **info_res,
        "initial_total_glory": init_t,
        "initial_weekly_glory": init_w,
        "total_gained": total_gained,
        "weekly_gained": weekly_gained,
        "history": pts,
        "member_glory": ch.get("member_glory", {}),
        "updated_at": int(now),
    }
    _clan_info_cache[cid] = {"ts": now, "data": out}
    return out

async def api_clan_info(request):
    clan_id = str(request.rel_url.query.get("clan_id", "")).strip()
    region = str(request.rel_url.query.get("region", "BD")).strip() or "BD"
    force = request.rel_url.query.get("refresh") in ("1", "true", "yes")
    data = await fetch_clan_info_live(clan_id, region=region, force=force)
    return aiohttp.web.json_response(data)

async def api_admin_login(request):
    try:
        body = await request.json()
        if str(body.get("password", "")) != ADMIN_PASSWORD:
            return aiohttp.web.json_response({"ok": False, "error": "Incorrect admin password"})
        token = _make_session_token()
        _sessions[token] = {"username": "__admin__", "is_admin": True, "created": time.time()}
        resp = aiohttp.web.json_response({"ok": True})
        resp.set_cookie("session", token, max_age=86400, httponly=True, samesite="Lax")
        return resp
    except Exception as e:
        return aiohttp.web.json_response({"ok": False, "error": str(e)})

async def api_admin_create_coupon(request):
    s = _current_user(request)
    if not s or not s.get("is_admin"):
        return aiohttp.web.json_response({"ok": False, "error": "Unauthorized"})
    body = await request.json()
    credits = int(body.get("credits", 1))
    code = "ZX-" + secrets.token_hex(4).upper()
    coupons = load_coupons()
    coupons[code] = {"credits": credits, "created": time.time(), "used_by": None}
    save_coupons(coupons)
    return aiohttp.web.json_response({"ok": True, "code": code, "credits": credits})

async def api_admin_coupons(request):
    s = _current_user(request)
    if not s or not s.get("is_admin"):
        return aiohttp.web.json_response({"ok": False, "error": "Unauthorized"})
    out = [{"code": k, **v} for k, v in load_coupons().items()]
    out.sort(key=lambda x: x.get("created", 0), reverse=True)
    return aiohttp.web.json_response({"ok": True, "coupons": out})

async def api_admin_users(request):
    s = _current_user(request)
    if not s or not s.get("is_admin"):
        return aiohttp.web.json_response({"ok": False, "error": "Unauthorized"})
    out = [
        {"username": k, "credits": v.get("credits", 0), "guilds": v.get("guilds", []), "created": v.get("created", 0)}
        for k, v in load_users().items()
    ]
    out.sort(key=lambda x: x.get("created", 0), reverse=True)
    return aiohttp.web.json_response({"ok": True, "users": out})

async def api_admin_add_credits(request):
    s = _current_user(request)
    if not s or not s.get("is_admin"):
        return aiohttp.web.json_response({"ok": False, "error": "Unauthorized"})
    body = await request.json()
    username = str(body.get("username", "")).strip().lower()
    amount = int(body.get("amount", 0))
    users = load_users()
    if username not in users:
        return aiohttp.web.json_response({"ok": False, "error": "User not found"})
    users[username]["credits"] = users[username].get("credits", 0) + amount
    save_users(users)
    return aiohttp.web.json_response({"ok": True, "new_balance": users[username]["credits"]})

async def api_admin_notices(request):
    s = _current_user(request)
    if not s or not s.get("is_admin"):
        return aiohttp.web.json_response({"ok": False, "error": "Unauthorized"})
    return aiohttp.web.json_response({"ok": True, "notices": load_notices()})

async def api_admin_notice_create(request):
    s = _current_user(request)
    if not s or not s.get("is_admin"):
        return aiohttp.web.json_response({"ok": False, "error": "Unauthorized"})
    body = await request.json()
    title = str(body.get("title", "")).strip()
    msg = str(body.get("message", "")).strip()
    if not title or not msg:
        return aiohttp.web.json_response({"ok": False, "error": "Title and message required"})
    notices = load_notices()
    notices.append({"id": secrets.token_hex(6), "title": title, "message": msg, "active": True, "created": time.time()})
    save_notices(notices)
    return aiohttp.web.json_response({"ok": True})

async def api_admin_notice_dismiss(request):
    s = _current_user(request)
    if not s or not s.get("is_admin"):
        return aiohttp.web.json_response({"ok": False, "error": "Unauthorized"})
    body = await request.json()
    nid = str(body.get("id", "")).strip()
    save_notices([n for n in load_notices() if n.get("id") != nid])
    return aiohttp.web.json_response({"ok": True})

async def api_admin_stats(request):
    s = _current_user(request)
    if not s or not s.get("is_admin"):
        return aiohttp.web.json_response({"ok": False, "error": "Unauthorized"})
    users = load_users()
    coupons = load_coupons()
    return aiohttp.web.json_response({
        "ok": True,
        "total_users": len(users),
        "total_credits": sum(int(u.get("credits", 0)) for u in users.values()),
        "total_coupons": len(coupons),
        "total_coupon_credits": sum(int(c.get("credits", 0)) for c in coupons.values()),
        "total_glory": _load_glory(),
        "total_matches": bot_state.total_matches,
    })

async def api_admin_history(request):
    s = _current_user(request)
    if not s or not s.get("is_admin"):
        return aiohttp.web.json_response({"ok": False, "error": "Unauthorized"})
    users = load_users()
    rows = []
    for uname, u in users.items():
        for g in u.get("guilds", []):
            rows.append({
                "username": uname,
                "guild_id": g.get("clan_id") or g.get("guild_id"),
                "count": g.get("count"),
                "region": g.get("region", "BD"),
                "at": g.get("at", 0),
            })
    rows.sort(key=lambda x: x.get("at", 0), reverse=True)
    return aiohttp.web.json_response({"ok": True, "history": rows[:500]})

def create_web_app() -> aiohttp.web.Application:
    app = aiohttp.web.Application()
    app.router.add_get("/", serve_login)
    app.router.add_get("/login", serve_login)
    app.router.add_get("/dashboard", serve_dashboard)
    app.router.add_get("/index", serve_index)
    app.router.add_get("/admin-panel", serve_admin)
    app.router.add_get("/admin-panel/", serve_admin)

    if os.path.exists(ASSETS_DIR):
        app.router.add_static("/assets/", ASSETS_DIR, name="assets")

    app.router.add_get("/api/ping", api_ping)
    app.router.add_get("/api/stats", api_stats)
    app.router.add_get("/api/state", api_state)
    app.router.add_get("/api/progress", api_progress)
    app.router.add_post("/api/logs/clear", api_logs_clear)

    app.router.add_post("/api/create_team", api_create_team)
    app.router.add_post("/api/account/add", api_account_add)
    app.router.add_post("/api/account/delete", api_account_delete)
    app.router.add_post("/api/account/refresh", api_account_refresh)
    app.router.add_post("/api/account/pause", api_account_pause)
    app.router.add_post("/api/account/pause_all", api_account_pause_all)
    app.router.add_post("/api/account/restart", api_account_restart)
    app.router.add_get("/api/teams", api_teams)
    app.router.add_post("/api/team/delete", api_team_delete)
    app.router.add_get("/api/clan/info", api_clan_info)

    app.router.add_post("/api/auth/register", api_register)
    app.router.add_post("/api/auth/login", api_login)
    app.router.add_post("/api/auth/logout", api_logout)
    app.router.add_get("/api/auth/me", api_me)
    app.router.add_post("/api/user/redeem", api_redeem)
    app.router.add_post("/api/user/start_guild", api_start_guild)
    app.router.add_post("/api/user/change_password", api_change_password)
    app.router.add_get("/api/user/squad_info", api_squad_info)
    app.router.add_get("/api/user/history", api_history)
    app.router.add_get("/api/notices", api_notices)

    app.router.add_post("/api/admin/login", api_admin_login)
    app.router.add_post("/api/admin/coupon/create", api_admin_create_coupon)
    app.router.add_get("/api/admin/coupons", api_admin_coupons)
    app.router.add_get("/api/admin/users", api_admin_users)
    app.router.add_post("/api/admin/credits/add", api_admin_add_credits)
    app.router.add_get("/api/admin/notices", api_admin_notices)
    app.router.add_post("/api/admin/notice/create", api_admin_notice_create)
    app.router.add_post("/api/admin/notice/dismiss", api_admin_notice_dismiss)
    app.router.add_get("/api/admin/stats", api_admin_stats)
    app.router.add_get("/api/admin/history", api_admin_history)

    return app

async def _load_and_start_existing_bots() -> int:
    started = 0
    existing_teams = load_all_team_files()
    if existing_teams:
        for team in existing_teams:
            base_gid = team.get("group_id", "default")
            reg = team.get("region", "BD")
            clan = team.get("clan_id", "")
            team_accs = team.get("accounts", [])
            for t_idx, a in enumerate(team_accs):
                gid = base_gid if len(team_accs) <= TEAM_SIZE else f"{base_gid}_t{(t_idx // TEAM_SIZE) + 1}"
                uid = str(a.get("uid", "")).strip()
                pwd = str(a.get("password", "")).strip()
                if uid and pwd and uid not in bot_state.account_workers:
                    ak_val = a.get("aes_ak")
                    if isinstance(ak_val, str) and ak_val:
                        try: ak_val = bytes.fromhex(ak_val)
                        except Exception: ak_val = AES_KEY
                    elif not isinstance(ak_val, (bytes, bytearray)):
                        ak_val = AES_KEY

                    iv_val = a.get("iv_i")
                    if isinstance(iv_val, str) and iv_val:
                        try: iv_val = bytes.fromhex(iv_val)
                        except Exception: iv_val = AES_IV
                    elif not isinstance(iv_val, (bytes, bytearray)):
                        iv_val = AES_IV

                    st_val = int(a.get("server_time") or time.time())
                    tok_val = a.get("jwt_token") or a.get("token")

                    cached_entry = {
                        "uid": uid,
                        "password": pwd,
                        "account_id": str(a.get("account_id") or uid),
                        "nickname": str(a.get("nickname") or f"ZX_{uid[-4:]}"),
                        "region": reg,
                        "level": int(a.get("level", 2) or 2),
                        "exp": int(a.get("exp", 48) or 48),
                        "likes": 0,
                        "token": tok_val,
                        "server_url": a.get("server_url") or "https://clientbp.ppmainecoonghj.com",
                        "functional_addrs": a.get("functional_addrs") or "202.81.106.94:39699",
                        "informational_addrs": a.get("informational_addrs") or "202.81.106.13:39801",
                        "access_token": a.get("access_token"),
                        "auth_type": "guest",
                        "auth_uid": uid,
                        "auth_password": pwd,
                        "release_version": "OB55",
                        "client_version": "1.132.21",
                        "aes_ak": ak_val,
                        "iv_i": iv_val,
                        "server_time": st_val,
                    }
                    if tok_val and cached_entry.get("access_token"):
                        cache_set(uid, cached_entry)
                        engine.cache_set(uid, cached_entry)
                    bot_state.register_account(
                        uid=str(cached_entry["account_id"]),
                        nickname=cached_entry["nickname"],
                        region=reg,
                        level=cached_entry["level"],
                        exp=cached_entry["exp"],
                        likes=0,
                        token=tok_val,
                        auth_uid=uid,
                        group_id=gid,
                        clan_id=str(clan),
                    )
                    bot_state.update_status(str(cached_entry["account_id"]), "CONNECTING", 0)

                    task = asyncio.create_task(engine.account_loop_guest(
                        uid, pwd, region_override=reg, clan_override=clan, group_id=gid
                    ))
                    bot_state.account_workers[uid] = task
                    started += 1
                    print_success(f"Loaded squad bot UID: {uid} | Group: {gid} | Clan: {clan}")
                    await asyncio.sleep(0.2)

    if started == 0 and os.path.exists(ACCOUNTS_FILE):
        try:
            with open(ACCOUNTS_FILE, "r", encoding="utf-8") as f:
                raw_accs = json.load(f) or []
            if isinstance(raw_accs, list) and raw_accs:
                valid_accs = [
                    a for a in raw_accs
                    if isinstance(a, dict) and str(a.get("uid", "")).strip() and str(a.get("password", "")).strip()
                ]
                for idx, a in enumerate(valid_accs):
                    uid = str(a.get("uid", "")).strip()
                    pwd = str(a.get("password", "")).strip()
                    if uid in bot_state.account_workers:
                        continue
                    reg = str(a.get("region") or "BD").upper()
                    clan = str(a.get("clan_id") or "").strip()
                    gid = f"squad_{(idx // TEAM_SIZE) + 1}"
                    task = asyncio.create_task(engine.account_loop_guest(
                        uid, pwd, region_override=reg, clan_override=clan or None, group_id=gid
                    ))
                    bot_state.account_workers[uid] = task
                    started += 1
                    print_success(f"Loaded bot UID: {uid} | Group: {gid}")
                    await asyncio.sleep(0.2)
        except Exception as e:
            print_error(f"Failed loading {ACCOUNTS_FILE}: {e}")

    return started

def _mini_clear():
    os.system("clear" if os.name == "posix" else "cls")

def _mini_banner():
    N = _NEO
    tw = _zx_term_width()
    inner = max(30, tw - 2)

    def _row(txt, left_c=N.CYAN):
        fit = _fit_ansi(txt, inner - 2)
        pad_r = max(0, inner - 2 - _vis_len(fit))
        return f" {left_c}║{N.R} {fit}{' ' * pad_r} {left_c}║{N.R}"

    top = f" {N.CYAN}╔{'═' * inner}╗{N.R}"
    mid = f" {N.CYAN}╠{'═' * inner}╣{N.R}"
    bot = f" {N.CYAN}╚{'═' * inner}╝{N.R}"

    title = f"{N.GOLD}*  J I H A D   Z X   B R   G L O R Y  *{N.R}"
    sub   = f"{N.SKY}powered by zx • BR Rank Glory{N.R}"
    meta  = f"{N.GOLD}Server{N.SLATE} › {N.ICE}BD/IND {N.CYAN}│ {N.GOLD}Mode{N.SLATE} › {N.ICE}Fast BR{N.R}"
    ver   = f"{N.DIM}{N.SLATE}v4.0 • JIHAD ZX PRO • powered by zx{N.R}"

    print(
        f"\n{top}\n"
        + _row(title) + "\n"
        + _row(sub) + "\n"
        + mid + "\n"
        + _row(meta) + "\n"
        + _row(ver) + "\n"
        + bot + "\n",
        flush=True,
    )

def _mini_box(title, lines, color=_NEO.CYAN, width=None):
    N = _NEO
    w = width if width is not None else _zx_term_width()
    inner = max(28, w - 2)
    t_fit = _fit_ansi(title, max(10, inner - 6))
    top_d = max(1, inner - _vis_len(t_fit) - 6)
    print(f" {color}╭─[ {N.GOLD}{t_fit}{color} ]{'─' * top_d}╮{N.R}")
    for ln in lines:
        fit = _fit_ansi(ln, inner - 2)
        pd = max(0, inner - 2 - _vis_len(fit))
        print(f" {color}│{N.R} {fit}{' ' * pd} {color}│{N.R}")
    print(f" {color}╰{'─' * inner}╯{N.R}", flush=True)

def _mini_ok(m):
    N = _NEO
    print(f" {N.EMERALD}+ {N.ICE}{_fit_ansi(m, _zx_term_width() - 4)}{N.R}", flush=True)

def _mini_err(m):
    N = _NEO
    print(f" {N.CRIMSON}x {N.ICE}{_fit_ansi(m, _zx_term_width() - 4)}{N.R}", flush=True)

def _mini_warn(m):
    N = _NEO
    print(f" {N.AMBER}! {N.ICE}{_fit_ansi(m, _zx_term_width() - 4)}{N.R}", flush=True)

def _mini_ask(p, d=""):
    N = _NEO
    try:
        prompt_line = _fit_ansi(f" {N.CYAN}╰─▶{N.R} {N.ICE}{p}{N.R}", _zx_term_width())
        v = input(prompt_line).strip()
        return v if v else d
    except EOFError:
        return d

def _mini_load_existing_accounts():
    if not os.path.exists(ACCOUNTS_FILE):
        return []
    try:
        with open(ACCOUNTS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f) or []
        if not isinstance(data, list):
            return []
        return [
            a for a in data
            if isinstance(a, dict) and str(a.get("uid", "")).strip() and str(a.get("password", "")).strip()
        ]
    except Exception:
        return []

def _mini_terminal_wizard():
    N = _NEO
    _mini_clear()
    _mini_banner()
    _mini_box("JIHAD ZX PRO MENU", [
        f"{N.GOLD}[1]{N.R} ▸ {N.ICE}1 ID Turbo{N.R} {N.SLATE}(Multi-Match Fast){N.R}",
        f"{N.EMERALD}[2]{N.R} ▸ {N.ICE}4 Accounts{N.R} {N.SLATE}(1 BR Squad){N.R}",
        f"{N.CYAN}[3]{N.R} ▸ {N.ICE}8 Accounts{N.R} {N.SLATE}(2 BR Squads){N.R}",
        f"{N.AMBER}[4]{N.R} ▸ {N.ICE}Load{N.R} {N.VIOLET}accounts.json{N.R}",
    ], color=N.CYAN)
    print()

    while True:
        ch = _mini_ask(f"{N.ICE}Select{N.R} {N.VIOLET}(1/2/3/4){N.R}: ")
        if ch == "1":
            total = 1; break
        if ch == "2":
            total = 4; break
        if ch == "3":
            total = 8; break
        if ch == "4":
            existing_accs = _mini_load_existing_accounts()
            if existing_accs:
                team_cnt = max(1, (len(existing_accs) + TEAM_SIZE - 1) // TEAM_SIZE)
                print()
                _mini_ok(f"Loaded {N.EMERALD}{len(existing_accs)}{N.ICE} acc(s) -> {N.GOLD}{team_cnt} Team(s){N.ICE}")
                time.sleep(0.4)
                return "SKIP", existing_accs
            print()
            _mini_warn("No accounts in accounts.json! Choose 1, 2 or 3.")
            print()
            continue
        _mini_warn("Invalid choice! Enter 1, 2, 3, or 4.")

    print()
    _mini_box("SERVER SELECTION", [
        f"{N.EMERALD}[1]{N.R}  ▸  {N.ICE}Bangladesh (BD){N.R}",
        f"{N.CYAN}[2]{N.R}  ▸  {N.ICE}India (IND){N.R}",
    ], color=N.VIOLET)
    print()
    while True:
        rc = _mini_ask(f"{N.ICE}Choose Server{N.R} {N.VIOLET}(1 / 2){N.R} : ", "1")
        if rc == "1":
            region = "BD"; break
        if rc == "2":
            region = "IND"; break
        _mini_warn("Please enter 1 (BD) or 2 (IND).")

    print()
    _mini_box("GUILD / CLAN AUTO JOIN", [
        f"{N.SLATE}Enter a numeric Guild ID or press 0/Enter to skip.{N.R}"
    ], color=N.TEAL)
    print()
    while True:
        clan_id = _mini_ask(f"{N.ICE}Guild ID{N.R} {N.VIOLET}(0 to skip){N.R} : ", "0")
        if clan_id in ("0", ""):
            clan_id = None; break
        if clan_id.isdigit():
            break
        _mini_warn("Guild ID must contain numbers only!")

    _mini_clear()
    _mini_banner()
    _mini_box(f"CREATING {total} VERIFIED {region} ACCOUNTS", [
        f"{N.CYAN}Brand{N.R}    : {N.EMERALD}JIHAD ZX PRO • powered by zx{N.R}",
        f"{N.CYAN}Verify{N.R}   : {N.ICE}ChooseRegion + GetLoginData + Homer/Bio{N.R}",
        f"{N.CYAN}Guild ID{N.R} : {N.GOLD}{clan_id if clan_id else 'Skipped'}{N.R}",
    ], color=N.VIOLET)
    print()

    def _cb(msg):
        _mini_ok(msg)

    accounts = AccountGenerator.generate_batch(count=total, region=region, prefix="ZX", active_mode=True, callback=_cb)
    if accounts:
        print()
        acc_summary = []
        for idx_a, a in enumerate(accounts, 1):
            acc_summary.append(
                f"{N.EMERALD}[{idx_a}]{N.R} {N.ICE}{a.get('name')} {N.SLATE}│ {N.CYAN}UID:{a.get('uid')} {N.SLATE}│ {N.GOLD}Lv.{a.get('level', 2)} ({a.get('exp', 48)} EXP){N.R}"
            )
        _mini_box("VERIFIED ACTIVE ACCOUNTS", acc_summary, color=N.EMERALD)
        print()
    if not accounts:
        _mini_err("Account creation failed. No verified accounts were created.")
        return [], set()

    if clan_id:
        for a in accounts:
            a["clan_id"] = str(clan_id)

    failed_join_uids = {str(a["uid"]) for a in accounts} if clan_id else set()
    return accounts, failed_join_uids

async def main():
    if "--web" in sys.argv:
        web_app = create_web_app()
        runner = aiohttp.web.AppRunner(web_app)
        await runner.setup()
        site = aiohttp.web.TCPSite(runner, WEB_HOST, WEB_PORT)
        await site.start()
        print_success(f"JIHAD ZX Web Panel running on http://127.0.0.1:{WEB_PORT}")

    if "--autoload" in sys.argv:
        _mini_banner()
        cnt = await _load_and_start_existing_bots()
        if cnt == 0:
            print_warning("No existing accounts found to autoload.")
    else:
        wizard_res, wizard_extra = await asyncio.to_thread(_mini_terminal_wizard)
        if wizard_res == "SKIP":
            _mini_banner()
            launch_list = [
                (str(a["uid"]).strip(), str(a["password"]).strip(),
                 str(a.get("region", "")).strip() or "BD",
                 str(a.get("clan_id", "")).strip() or None,
                 str(a.get("account_id") or a["uid"]),
                 str(a.get("name") or f"ZX_{str(a['uid'])[-4:]}"))
                for a in wizard_extra
            ]
        elif not wizard_res:
            _mini_err("No accounts were created. Exiting...")
            return
        else:
            created_accounts = wizard_res
            failed_join_uids = wizard_extra
            _mini_banner()
            launch_list = [
                (a["uid"], a["password"], a.get("region", "BD"),
                 a.get("clan_id") if str(a["uid"]) in failed_join_uids else None,
                 str(a.get("account_id") or a["uid"]),
                 str(a.get("name") or f"ZX_{str(a['uid'])[-4:]}"))
                for a in created_accounts
            ]

        if len(launch_list) == 1:
            engine.TEAM_BOTS = 1
            engine.TEAM_SIZE = 1
        else:
            engine.TEAM_BOTS = TEAM_BOTS
            engine.TEAM_SIZE = TEAM_SIZE
        total_squads = max(1, (len(launch_list) + max(1, engine.TEAM_SIZE) - 1) // max(1, engine.TEAM_SIZE))
        mode_desc = "1-ID Turbo Multi-Match" if len(launch_list) == 1 else f"{total_squads} BR Squad(s) ({engine.TEAM_SIZE}/team)"
        _print_mini_box("JIHAD ZX LAUNCHER", f"Launching {len(launch_list)} bot(s) • {mode_desc}", datetime.now().strftime("%H:%M:%S"), _NEO.CYAN)
        for idx, (uid, password, region, fallback_clan, acc_id, nick) in enumerate(launch_list):
            gid = f"squad_{(idx // TEAM_SIZE) + 1}"
            bot_state.register_account(
                uid=acc_id, nickname=nick, region=region,
                level=2, exp=48, likes=0, auth_uid=uid,
                group_id=gid, clan_id=fallback_clan or "",
            )
            bot_state.update_status(acc_id, "CONNECTING", 0)
            task = asyncio.create_task(engine.account_loop_guest(
                uid, password, region_override=region,
                clan_override=fallback_clan, group_id=gid
            ))
            bot_state.account_workers[uid] = task
            await asyncio.sleep(0.35)


def _format_uptime(sec: int) -> str:
    h = sec // 3600
    m = (sec % 3600) // 60
    s = sec % 60
    if h > 0:
        return f"{h}h {m:02d}m {s:02d}s"
    return f"{m}m {s:02d}s"

def _status_badge(st: str) -> str:
    N = _NEO
    u = str(st or "OFFLINE").upper()
    if "IN_MATCH" in u:
        return f"{N.GOLD}IN-MATCH{N.R}"
    if "SEARCH" in u:
        return f"{N.CYAN}SEARCHING{N.R}"
    if "IN_TEAM" in u or "JOIN" in u:
        return f"{N.VIOLET}IN-SQUAD{N.R}"
    if "ONLINE" in u:
        return f"{N.EMERALD}ONLINE{N.R}"
    if "CONNECT" in u:
        return f"{N.SKY}CONNECTING{N.R}"
    if "PAUSE" in u:
        return f"{N.AMBER}PAUSED{N.R}"
    return f"{N.CRIMSON}{u[:10]}{N.R}"

async def _live_terminal_monitor():
    N = _NEO
    await asyncio.sleep(4.0)
    while True:
        try:
            accs = list(bot_state.accounts.values())
            if accs:
                tw = _zx_term_width()
                inner = max(30, tw - 2)
                uptime_s = max(1, int(time.time() - bot_state.start_time))
                up_str = _format_uptime(uptime_s)
                glory_val = _load_glory()
                online_cnt = sum(
                    1 for a in accs
                    if not a.get("is_paused")
                    and any(k in str(a.get("status", "")).upper() for k in ("ONLINE", "IN_MATCH", "SEARCHING", "IN_TEAM", "JOINING", "CONNECTING"))
                )
                in_match_cnt = sum(1 for a in accs if "IN_MATCH" in str(a.get("status", "")).upper())
                searching_cnt = sum(1 for a in accs if "SEARCH" in str(a.get("status", "")).upper())
                live_udp = sum(int(a.get("active_matches", 0) or 0) for a in accs)

                header_lines = [
                    f"{N.GOLD}Uptime{N.SLATE}: {N.ICE}{up_str} {N.CYAN}│ {N.GOLD}Bots{N.SLATE}: {N.EMERALD}{online_cnt}/{len(accs)} {N.SLATE}({N.GOLD}M:{in_match_cnt} {N.CYAN}S:{searching_cnt}{N.SLATE}){N.R}",
                    f"{N.GOLD}Glory{N.SLATE} : {N.EMERALD}{glory_val} {N.CYAN}│ {N.GOLD}Matches{N.SLATE}: {N.ICE}{bot_state.total_matches} Done {N.SLATE}({N.GOLD}{live_udp} Live{N.SLATE}){N.R}",
                    f"{N.GOLD}EXP + {N.SLATE}: {N.SKY}+{bot_state.total_exp_gained} EXP {N.CYAN}│ {N.GOLD}Rate{N.SLATE}: {N.ICE}{int(bot_state.total_matches / max(0.016, uptime_s / 3600.0))}/hr{N.R}",
                ]

                clan_ids = {str(a.get("clan_id") or "").strip() for a in accs if str(a.get("clan_id") or "").strip().isdigit()}
                for cid in sorted(clan_ids):
                    reg_c = next((str(a.get("region") or "BD") for a in accs if str(a.get("clan_id") or "") == cid), "BD")
                    cinfo = await fetch_clan_info_live(cid, region=reg_c, force=False)
                    if cinfo and cinfo.get("ok"):
                        cname = cinfo.get("clan_name") or f"Guild {cid}"
                        clv = cinfo.get("level", 1)
                        cmem = cinfo.get("member_count", 0)
                        ccap = cinfo.get("capacity", 55)
                        wg = cinfo.get("weekly_glory", 0)
                        wg_gain = cinfo.get("weekly_gained", 0)
                        tg = cinfo.get("total_glory", 0)
                        header_lines.append(
                            f"{N.VIOLET}Guild{N.SLATE} : {N.ICE}{cname} {N.SLATE}[Lv.{clv} · {cmem}/{ccap}]{N.R}"
                        )
                        header_lines.append(
                            f"{N.VIOLET}G-Glry{N.SLATE}: {N.EMERALD}{wg} Wk {N.GOLD}(+{wg_gain}) {N.CYAN}│ {N.ICE}{tg} Total{N.R}"
                        )

                print()
                _mini_box("JIHAD ZX LIVE RADAR", header_lines, color=N.CYAN, width=tw)

                bot_lines = []
                for a in accs:
                    nick = str(a.get("nickname") or a.get("uid") or "ZX")
                    lv = int(a.get("level", 1) or 1)
                    exp_v = int(a.get("exp", 0) or 0)
                    g_exp = int(a.get("gained_exp", 0) or 0)
                    rk_name = str(a.get("rank_name") or "Bronze")
                    rp_v = int(a.get("rank_points", 0) or 0)
                    mp_v = int(a.get("matches", 0) or 0)
                    st_b = _status_badge(a.get("status"))
                    exp_tag = f"+{g_exp}" if g_exp > 0 else f"{exp_v}"
                    rp_tag = f" {rp_v}RP" if rp_v > 0 else ""
                    bot_lines.append(
                        f"{N.ICE}{nick} {N.SLATE}Lv.{lv}({N.SKY}{exp_tag}{N.SLATE}) {N.GOLD}{rk_name}{rp_tag} {N.CYAN}M:{mp_v} {st_b}"
                    )
                _mini_box("ACTIVE SQUAD ROSTER", bot_lines, color=N.EMERALD, width=tw)
                print()
        except asyncio.CancelledError:
            break
        except Exception:
            pass
        await asyncio.sleep(12.0)


    print_rule(" ✦  JIHAD ZX PRO ONLINE  ·  READY  ✦ ", color=_NEO.CYAN)
    monitor_task = asyncio.create_task(_live_terminal_monitor())
    try:
        while True:
            await asyncio.sleep(1)
    except (KeyboardInterrupt, asyncio.CancelledError):
        monitor_task.cancel()
        print_warning("Shutting down all bots...")
        for t in list(bot_state.account_workers.values()):
            t.cancel()
        await asyncio.gather(*bot_state.account_workers.values(), return_exceptions=True)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print_warning("System stopped.")
