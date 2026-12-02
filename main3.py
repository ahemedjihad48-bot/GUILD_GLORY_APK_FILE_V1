# -*- coding: utf-8 -*-
# ==============================================================================
#  JIHAD GLORY ENGINE — Ultra-Sleek Zero-Wrap Terminal Studio (BD + IND)
#  Brand: JIHAD | Account Style: Unique ZX | Layout: Exact 46-Col Non-Breaking
# ==============================================================================

import asyncio
import json
import os
import random
import re
import shutil
import sys
import threading
import time
import unicodedata
import warnings
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict, List, Optional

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

import requests
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad

import main as fast_creator

# ==================== CONFIGURATION (BD + IND) ====================
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
RELEASE_VERSION = "OB55"
DEFAULT_REGION = "BD"

ACCOUNTS_FILE = os.path.join(CURRENT_DIR, "accounts.json")
TOKEN_CACHE_FILE = os.path.join(CURRENT_DIR, "token_cache.json")
DEVICES_FILE = os.path.join(CURRENT_DIR, "devices.json")
GLORY_FILE = os.path.join(CURRENT_DIR, "glory.json")
TEAMS_DIR = os.path.join(CURRENT_DIR, "teams")

os.makedirs(TEAMS_DIR, exist_ok=True)

TOKEN_CACHE_TTL = 3600
BR_MODE_ID = 1
BR_MAP_ID = 1

TEAM_MODE = True
TEAM_SIZE = 4
TEAM_BOTS = 4

AES_KEY = bytes([89, 103, 38, 116, 99, 37, 68, 69, 117, 104, 54, 37, 90, 99, 94, 56])
AES_IV = bytes([54, 111, 121, 90, 68, 114, 50, 50, 69, 51, 121, 99, 104, 106, 77, 37])


# ==================== ZERO-WRAP EXACT-WIDTH UI ENGINE ====================
class Colors:
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    BLUE = "\033[94m"
    MAGENTA = "\033[95m"
    CYAN = "\033[96m"
    WHITE = "\033[97m"
    RESET = "\033[0m"


class _JihadTheme:
    R       = "\033[0m"
    B       = "\033[1m"
    DIM     = "\033[2m"
    CYAN    = "\033[38;5;51m"
    SKY     = "\033[38;5;117m"
    VIOLET  = "\033[38;5;141m"
    PINK    = "\033[38;5;213m"
    EMERALD = "\033[38;5;48m"
    MINT    = "\033[38;5;121m"
    GOLD    = "\033[38;5;220m"
    AMBER   = "\033[38;5;214m"
    CRIMSON = "\033[38;5;197m"
    ICE     = "\033[38;5;255m"
    SLATE   = "\033[38;5;244m"
    TEAL    = "\033[38;5;44m"


_ANSI_RE = re.compile(r"\033\[[0-9;]*m")


def _term_box_width() -> int:
    """Auto-detect terminal width and lock to safe non-wrapping width (44..54)."""
    try:
        cols = shutil.get_terminal_size((48, 24)).columns
    except Exception:
        cols = 48
    if cols < 40:
        return max(36, cols - 2)
    return min(52, cols - 2)


def format_uid(uid: Any) -> str:
    s = "".join(ch for ch in str(uid or "") if ch.isdigit())
    if not s:
        return str(uid or "N/A")
    if len(s) == 10:
        return f"{s[:4]}•{s[4:7]}•{s[7:]}"
    if len(s) >= 8:
        return f"{s[:4]}•{s[4:]}"
    return s


def _vis_len(text: str) -> int:
    clean = _ANSI_RE.sub("", str(text))
    w = 0
    for ch in clean:
        if unicodedata.combining(ch):
            continue
        if ord(ch) >= 0x1F000 or unicodedata.east_asian_width(ch) in ("W", "F"):
            w += 2
        else:
            w += 1
    return w


def _fit_ansi(text: str, max_w: int) -> str:
    """Truncate ANSI-colored string to exact visible width so a line NEVER wraps."""
    if max_w <= 0:
        return ""
    if _vis_len(text) <= max_w:
        return text
    out = []
    cur = 0
    i = 0
    n = len(text)
    limit = max(1, max_w - 1)
    while i < n:
        if text[i] == "\033" and i + 1 < n and text[i + 1] == "[":
            m = _ANSI_RE.match(text, i)
            if m:
                out.append(m.group(0))
                i = m.end()
                continue
        ch = text[i]
        cw = 0 if unicodedata.combining(ch) else (2 if (ord(ch) >= 0x1F000 or unicodedata.east_asian_width(ch) in ("W", "F")) else 1)
        if cur + cw > limit:
            break
        out.append(ch)
        cur += cw
        i += 1
    out.append("…" + _JihadTheme.R)
    return "".join(out)


def _box_line(content: str, border_color: str, total_w: int) -> str:
    """Render one exact-width box row: ' │ <content padded> │'."""
    J = _JihadTheme
    inner = total_w - 4  # '│ ' + content + ' │'
    fitted = _fit_ansi(content, inner)
    pad = max(0, inner - _vis_len(fitted))
    return f" {border_color}│{J.R} {fitted}{' ' * pad} {border_color}│{J.R}"


def _box_top(title: str, border_color: str, total_w: int) -> str:
    J = _JihadTheme
    t_str = f" {title} "
    t_vis = _vis_len(t_str)
    dashes = max(1, total_w - 4 - t_vis)
    return f" {border_color}╭─[{J.B}{J.ICE}{t_str}{J.R}{border_color}]{'─' * dashes}╮{J.R}"


def _box_mid(border_color: str, total_w: int) -> str:
    J = _JihadTheme
    return f" {border_color}├{'─' * (total_w - 2)}┤{J.R}"


def _box_bot(border_color: str, total_w: int) -> str:
    J = _JihadTheme
    return f" {border_color}╰{'─' * (total_w - 2)}╯{J.R}"


def _print_mini_box(tag: str, msg: str, t: str, color: str):
    W = _term_box_width()
    lines = [
        _box_top(f"JIHAD · {tag} · {t}", color, W),
        _box_line(f"{_JihadTheme.ICE}{msg}{_JihadTheme.R}", color, W),
        _box_bot(color, W),
    ]
    print("\n".join(lines), flush=True)


def print_rule(title="", color=_JihadTheme.VIOLET):
    W = _term_box_width()
    J = _JihadTheme
    if title:
        t_clean = f" {title} "
        rem = max(2, W - _vis_len(t_clean) - 2)
        left = rem // 2
        right = rem - left
        print(f" {color}{'━' * left}❰{J.B}{J.ICE}{t_clean}{J.R}{color}❱{'━' * right}{J.R}", flush=True)
    else:
        print(f" {color}{'━' * W}{J.R}", flush=True)


def print_colored(text: str, color: str = Colors.WHITE):
    W = _term_box_width()
    fitted = _fit_ansi(f"{color}{text}{Colors.RESET}", W)
    print(f" {fitted}", flush=True)


def print_success(text: str):
    print_colored(f"[JIHAD ✓] {text}", Colors.GREEN)


def print_error(text: str):
    print_colored(f"[JIHAD ✗] {text}", Colors.RED)


def print_warning(text: str):
    print_colored(f"[JIHAD !] {text}", Colors.YELLOW)


def print_info(text: str):
    print_colored(f"[JIHAD i] {text}", Colors.CYAN)


# ==================== BOT STATE ====================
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
        self.refresh_callbacks: Dict[str, Any] = {}
        self.start_time = time.time()
        self.paused: set = set()
        self.on_match_complete_cb = None

    def log(self, msg: str, level: str = "info"):
        try:
            J = _JihadTheme
            W = _term_box_width()
            t = datetime.now().strftime("%H:%M:%S")
            s = str(msg)
            self.logs.append({"t": time.time(), "time": t, "message": s, "level": level})
            if len(self.logs) > 600:
                self.logs = self.logs[-600:]

            lvl = (level or "info").lower()
            up = s.upper()

            if "[MATCH FOUND]" in up:
                _print_mini_box("MATCH FOUND", s, t, J.GOLD)
            elif "[SEARCH]" in up:
                _print_mini_box("MATCHMAKING", s, t, J.CYAN)
            elif "COMPLETE" in up or "GLORY +" in up or "FINISHED NATURALLY" in up or "END CMD=" in up:
                _print_mini_box("MATCH DONE", s, t, J.EMERALD)
            elif "[SQUAD]" in up or "[TEAM]" in up or "FULL TEAM" in up:
                _print_mini_box("SQUAD", s, t, J.VIOLET)
            elif "[MATCH #" in up or "[ONLINE]" in up:
                _print_mini_box("LIVE", s, t, J.TEAL)
            else:
                if lvl in ("success", "ok"):
                    c, ic, tag = J.EMERALD, "◈", "OK  "
                elif lvl == "error":
                    c, ic, tag = J.CRIMSON, "◇", "FAIL"
                elif lvl in ("warning", "warn"):
                    c, ic, tag = J.AMBER, "◉", "WARN"
                else:
                    c, ic, tag = J.CYAN, "◎", "INFO"
                prefix = f" {J.SLATE}{t}{J.R} {c}{J.B}{ic} {tag}{J.R} {J.SLATE}▸{J.R} "
                avail = max(12, W - _vis_len(prefix))
                body = _fit_ansi(f"{J.ICE}{s}{J.R}", avail)
                print(f"{prefix}{body}", flush=True)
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

    def register_account(self, uid, nickname, region="BD", level=1, exp=0,
                         likes=0, token=None, auth_uid=None, group_id=None, clan_id=None):
        uid = str(uid)
        reg = str(region or "BD").upper()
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
            "region": reg,
            "level": level,
            "exp": exp,
            "likes": likes,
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

import br_engine
br_engine.set_bot_state(bot_state)
br_engine.TEAM_SIZE = TEAM_SIZE
br_engine.TEAM_BOTS = TEAM_BOTS


def load_all_team_files() -> list:
    teams = []
    if not os.path.exists(TEAMS_DIR):
        return teams
    for f in os.listdir(TEAMS_DIR):
        if f.startswith("group_") and f.endswith(".json"):
            try:
                with open(os.path.join(TEAMS_DIR, f), "r", encoding="utf-8") as fp:
                    d = json.load(fp)
                    if d.get("accounts"):
                        teams.append(d)
            except Exception:
                pass
    return teams


def encode_varint(n: int) -> bytes:
    if n < 0:
        return b""
    res = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            res.append(b | 0x80)
        else:
            res.append(b)
            break
    return bytes(res)


def create_proto(fields: Dict[Any, Any]) -> bytes:
    buf = bytearray()
    for field_num, value in fields.items():
        fn = int(field_num)
        if isinstance(value, int):
            buf.extend(encode_varint((fn << 3) | 0))
            buf.extend(encode_varint(value))
        elif isinstance(value, str):
            enc = value.encode("utf-8")
            buf.extend(encode_varint((fn << 3) | 2))
            buf.extend(encode_varint(len(enc)))
            buf.extend(enc)
        elif isinstance(value, (bytes, bytearray)):
            buf.extend(encode_varint((fn << 3) | 2))
            buf.extend(encode_varint(len(value)))
            buf.extend(value)
        elif isinstance(value, dict):
            sub = create_proto(value)
            buf.extend(encode_varint((fn << 3) | 2))
            buf.extend(encode_varint(len(sub)))
            buf.extend(sub)
    return bytes(buf)


def encrypt_aes(hex_data: str) -> str:
    cipher = AES.new(AES_KEY, AES.MODE_CBC, AES_IV)
    return cipher.encrypt(pad(bytes.fromhex(hex_data), AES.block_size)).hex()


async def _load_and_start_existing_bots() -> int:
    started = 0
    existing_teams = load_all_team_files()
    if existing_teams:
        print_info(f"Auto-loading {len(existing_teams)} squad team(s)...")
        for team in existing_teams:
            base_gid = team.get("group_id", "default")
            reg = str(team.get("region") or "BD").upper()
            clan = team.get("clan_id", "")
            team_accs = team.get("accounts", [])
            for t_idx, a in enumerate(team_accs):
                gid = base_gid if len(team_accs) <= TEAM_SIZE else f"{base_gid}_t{(t_idx // TEAM_SIZE) + 1}"
                uid = str(a.get("uid", "")).strip()
                pwd = str(a.get("password", "")).strip()
                acc_reg = str(a.get("region") or reg).upper()
                if uid and pwd and uid not in bot_state.account_workers:
                    task = asyncio.create_task(br_engine.account_loop_guest(
                        uid, pwd, region_override=acc_reg, clan_override=clan or None, group_id=gid
                    ))
                    bot_state.account_workers[uid] = task
                    started += 1
                    print_success(f"Loaded UID: {format_uid(uid)} ({acc_reg}) | Squad: {gid}")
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
                print_info(f"Auto-loading {len(valid_accs)} account(s)...")
                for idx, a in enumerate(valid_accs):
                    uid = str(a.get("uid", "")).strip()
                    pwd = str(a.get("password", "")).strip()
                    if uid in bot_state.account_workers:
                        continue
                    acc_reg = str(a.get("region") or "BD").upper()
                    clan = str(a.get("clan_id") or "").strip()
                    gid = f"squad_{(idx // TEAM_SIZE) + 1}_{acc_reg}"
                    task = asyncio.create_task(br_engine.account_loop_guest(
                        uid, pwd, region_override=acc_reg, clan_override=clan or None, group_id=gid
                    ))
                    bot_state.account_workers[uid] = task
                    started += 1
                    print_success(f"Loaded UID: {format_uid(uid)} ({acc_reg}) | Squad: {gid}")
                    await asyncio.sleep(0.2)
        except Exception as e:
            print_error(f"Failed loading accounts: {e}")

    return started


# ==================== ULTRA-SLEEK JIHAD STUDIO WIZARD ====================
def _jihad_clear():
    os.system("clear" if os.name == "posix" else "cls")


def _jihad_banner():
    J = _JihadTheme
    W = _term_box_width()
    glory_val = 702
    try:
        if os.path.exists(GLORY_FILE):
            with open(GLORY_FILE, "r", encoding="utf-8") as gf:
                glory_val = int(json.load(gf).get("glory", 702))
    except Exception:
        pass
    acc_cnt = len(_jihad_load_existing_accounts())
    lines = [
        _box_top("⚡ JIHAD GLORY STUDIO · OB55 ⚡", J.CYAN, W),
        _box_line(f"{J.GOLD}{J.B}★ JIHAD BR RANK AUTOMATION ★{J.R}", J.CYAN, W),
        _box_line(f"{J.VIOLET}▸{J.R} {J.ICE}Servers:{J.R} {J.EMERALD}BD{J.R} {J.SLATE}/{J.R} {J.SKY}IND{J.R}  {J.SLATE}│{J.R}  {J.ICE}Name:{J.R} {J.PINK}ZX Style{J.R}", J.CYAN, W),
        _box_mid(J.CYAN, W),
        _box_line(f"{J.GOLD}🎖 Glory:{J.R} {J.ICE}{J.B}{glory_val}{J.R}  {J.SLATE}│{J.R}  {J.MINT}Saved IDs:{J.R} {J.ICE}{J.B}{acc_cnt}{J.R}  {J.SLATE}│{J.R}  {J.EMERALD}● READY{J.R}", J.CYAN, W),
        _box_bot(J.CYAN, W),
    ]
    print("\n".join(lines), flush=True)


def _jihad_box(title, rows, color=_JihadTheme.CYAN):
    W = _term_box_width()
    out = [_box_top(title, color, W)]
    for ln in rows:
        out.append(_box_line(ln, color, W))
    out.append(_box_bot(color, W))
    print("\n".join(out), flush=True)


def _jihad_ok(m):
    W = _term_box_width()
    print(f" {_fit_ansi(f'{_JihadTheme.EMERALD}[JIHAD ✓]{_JihadTheme.R} {_JihadTheme.ICE}{m}{_JihadTheme.R}', W)}", flush=True)


def _jihad_err(m):
    W = _term_box_width()
    print(f" {_fit_ansi(f'{_JihadTheme.CRIMSON}[JIHAD ✘]{_JihadTheme.R} {_JihadTheme.CRIMSON}{m}{_JihadTheme.R}', W)}", flush=True)


def _jihad_warn(m):
    W = _term_box_width()
    print(f" {_fit_ansi(f'{_JihadTheme.AMBER}[JIHAD !]{_JihadTheme.R} {_JihadTheme.AMBER}{m}{_JihadTheme.R}', W)}", flush=True)


def _jihad_ask(p, d=""):
    try:
        v = input(f" {_JihadTheme.CYAN}╰─▶{_JihadTheme.R} {p}").strip()
        return v if v else d
    except EOFError:
        return d


def _jihad_typing(msg, delay=0.008, color=_JihadTheme.EMERALD):
    W = _term_box_width()
    clean_msg = _fit_ansi(msg, W - 2)
    for ch in clean_msg:
        print(f"{color}{ch}{_JihadTheme.R}", end="", flush=True)
        time.sleep(delay)
    print()


_JIHAD_AUTO_BIO     = "[b][c][ff00ae] join discussion channel"
_JIHAD_SKILL_HOMOR  = 5506
_JIHAD_CLAIM_AVATAR = bytes.fromhex("27 D2 78 C5 57 91 4A 29 99 12 90 FC 2D C8 F6 D2")
_JIHAD_CHOOSE_PIC   = bytes.fromhex("9B B7 A3 17 CD 23 52 54 FE D7 1E C2 EB A1 E7 18")


def _jihad_make_session():
    s = requests.Session()
    s.verify = False
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry
    r = Retry(total=0, connect=0, read=0, redirect=0, status=0)
    ad = HTTPAdapter(max_retries=r, pool_connections=20, pool_maxsize=40)
    s.mount("https://", ad)
    s.mount("http://", ad)
    return s


def _jihad_client_headers(jwt, surl, rel_ver):
    host = surl.replace("https://", "").replace("http://", "").split("/")[0]
    return {
        "authorization": f"Bearer {jwt}", "x-ga": "v1 1",
        "content-type": "application/x-www-form-urlencoded",
        "accept-encoding": "deflate, gzip", "releaseversion": str(rel_ver),
        "user-agent": "UnityPlayer/2022.3.47f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
        "accept": "*/*", "x-unity-version": "2022.3.47f1", "host": host,
    }


def _jihad_auto_homer(session, jwt, surl, rel_ver):
    try:
        hdrs = _jihad_client_headers(jwt, surl, rel_ver)
        p1 = bytes.fromhex(encrypt_aes(create_proto({1: 1}).hex()))
        r1 = session.post(f"{surl}/GiveAccountNewbieRoles", headers=hdrs, data=p1, timeout=12, verify=False)
        time.sleep(0.3)
        homer_fields = {
            1: {1: 102000037},
            2: {1: 102000037, 2: 50462976, 3: 414929892933512066, 4: 0},
            6: {1: {1: 1, 2: 102000037, 3: {1: 3, 2: _JIHAD_SKILL_HOMOR}, 6: "PRESET 1", 7: 1}},
            11: 1,
        }
        p2 = bytes.fromhex(encrypt_aes(create_proto(homer_fields).hex()))
        r2 = session.post(f"{surl}/SelectPresetLoadout", headers=hdrs, data=p2, timeout=12, verify=False)
        return r1.status_code == 200 and r2.status_code == 200
    except Exception:
        return False


def _jihad_auto_banner(session, jwt, surl, rel_ver):
    try:
        hdrs = _jihad_client_headers(jwt, surl, rel_ver)
        r1 = session.post(f"{surl}/ClaimAvatarProficiencyAward", headers=hdrs, data=_JIHAD_CLAIM_AVATAR, timeout=12, verify=False)
        r2 = session.post(f"{surl}/ChooseHeadPic", headers=hdrs, data=_JIHAD_CHOOSE_PIC, timeout=12, verify=False)
        return r1.status_code == 200 and r2.status_code == 200
    except Exception:
        return False


def _jihad_auto_bio(session, jwt, surl, rel_ver, bio_text=_JIHAD_AUTO_BIO):
    try:
        hdrs = _jihad_client_headers(jwt, surl, rel_ver)
        hdrs["user-agent"] = "UnityPlayer/2018.4.12f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)"
        hdrs["x-unity-version"] = "2018.4.12f1"
        hdrs["x-ga-sv"] = str(int(time.time()))
        p = bytes.fromhex(encrypt_aes(create_proto({2: 17, 8: bio_text, 9: 1}).hex()))
        r = session.post(f"{surl}/UpdateSocialBasicInfo", headers=hdrs, data=p, timeout=12, verify=False)
        return r.status_code == 200
    except Exception:
        return False


def _jihad_load_existing_accounts():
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


def _jihad_terminal_wizard():
    J = _JihadTheme
    _jihad_clear()
    _jihad_banner()
    print()
    _jihad_box("STEP 1 · LAUNCH MODE", [
        f"{J.EMERALD}[1]{J.R} {J.B}{J.ICE}Create 4 Accounts{J.R} {J.SLATE}(Full 4-Bot Squad){J.R}",
        f"{J.AMBER}[2]{J.R} {J.B}{J.ICE}Load Saved Accounts{J.R} {J.SLATE}(accounts.json){J.R}",
    ], color=J.CYAN)
    print()

    while True:
        ch = _jihad_ask(f"{J.ICE}Select Mode{J.R} {J.VIOLET}(1 / 2){J.R} : ")
        if ch == "1":
            total = 4
            break
        if ch == "2":
            existing_accs = _jihad_load_existing_accounts()
            if existing_accs:
                team_cnt = max(1, (len(existing_accs) + TEAM_SIZE - 1) // TEAM_SIZE)
                print()
                _jihad_ok(f"Loaded {J.EMERALD}{len(existing_accs)}{J.ICE} IDs -> {J.GOLD}{team_cnt} Squad(s){J.ICE}")
                time.sleep(0.4)
                return "SKIP", existing_accs, None
            print()
            _jihad_warn("accounts.json-এ কোনো অ্যাকাউন্ট পাওয়া যায়নি!")
            continue
        _jihad_warn("ভুল অপশন! 1 অথবা 2 দিন।")

    print()
    _jihad_box("STEP 2 · SERVER REGION", [
        f"{J.EMERALD}[1]{J.R} {J.B}{J.ICE}Bangladesh (BD){J.R}  {J.SLATE}▸ Dhaka Node{J.R}",
        f"{J.SKY}[2]{J.R} {J.B}{J.ICE}India (IND){J.R}      {J.SLATE}▸ Mumbai Node{J.R}",
    ], color=J.VIOLET)
    print()
    while True:
        rc = _jihad_ask(f"{J.ICE}Choose Server{J.R} {J.VIOLET}(1 / 2){J.R} : ", "1")
        if rc in ("1", "BD"):
            region = "BD"
            break
        if rc in ("2", "IND", "IN"):
            region = "IND"
            break
        _jihad_warn("1 (BD) অথবা 2 (IND) দিন।")

    print()
    _jihad_box(f"STEP 3 · GUILD AUTO-JOIN ({region})", [
        f"{J.ICE}Guild ID দিন অথবা স্কিপ করতে {J.GOLD}0{J.ICE} চাপুন{J.R}",
    ], color=J.TEAL)
    print()
    while True:
        clan_id = _jihad_ask(f"{J.ICE}Guild ID{J.R} {J.VIOLET}(0 = skip){J.R} : ", "0")
        if clan_id in ("0", ""):
            clan_id = None
            break
        if clan_id.isdigit():
            break
        _jihad_warn("Guild ID অবশ্যই শুধু সংখ্যা হতে হবে!")

    _jihad_clear()
    _jihad_banner()
    print()
    _jihad_box(f"JIHAD · {region} SQUAD GENERATOR", [
        f"{J.CYAN}Server{J.R} : {J.EMERALD}{J.B}{region}{J.R}   {J.SLATE}│{J.R}   {J.CYAN}Target{J.R} : {J.GOLD}{total} IDs{J.R}",
        f"{J.CYAN}Guild{J.R}  : {J.ICE}{clan_id if clan_id else 'Skipped'}{J.R}   {J.SLATE}│{J.R}   {J.CYAN}Style{J.R}  : {J.PINK}ZX Unique{J.R}",
    ], color=J.VIOLET)
    print()

    fast_creator.VERBOSE = False
    t0 = time.time()
    accounts = []
    lock = threading.Lock()
    stop = threading.Event()
    anim_done = threading.Event()
    anim_lines = 4
    anim_drawn = [False]
    W = _term_box_width()

    def _clear_anim():
        if anim_drawn[0]:
            sys.stdout.write(f"\033[{anim_lines}A")
            for _ in range(anim_lines):
                sys.stdout.write("\r\033[K\n")
            sys.stdout.write(f"\033[{anim_lines}A")
            sys.stdout.flush()
            anim_drawn[0] = False

    def _spinner_loop():
        neon_ring = [J.CYAN, J.VIOLET, J.GOLD, J.EMERALD]
        step = 0
        while not anim_done.is_set():
            with lock:
                if anim_done.is_set():
                    break
                cur = len(accounts)
                elapsed = time.time() - t0
                c_main = neon_ring[step % len(neon_ring)]
                bar_w = max(8, min(14, W - 34))
                filled = int(bar_w * cur / total) if total else 0
                bar = f"{c_main}{'▓' * filled}{J.SLATE}{'░' * (bar_w - filled)}{J.R}"
                if anim_drawn[0]:
                    sys.stdout.write(f"\033[{anim_lines}A")
                frame_lines = [
                    _box_top(f"⚡ {region} LIVE PROGRESS ⚡", c_main, W),
                    _box_line(f"{J.B}{c_main}Progress{J.R} [{bar}] {J.EMERALD}{J.B}{cur}/{total}{J.R}", c_main, W),
                    _box_line(f"{J.SLATE}Time:{J.R} {J.AMBER}{elapsed:.1f}s{J.R}  {J.SLATE}│{J.R}  {J.ICE}Creating ZX IDs...{J.R}", c_main, W),
                    _box_bot(c_main, W),
                ]
                sys.stdout.write("".join(ln + "\033[K\n" for ln in frame_lines))
                sys.stdout.flush()
                anim_drawn[0] = True
            step += 1
            time.sleep(0.10)
        with lock:
            _clear_anim()

    def worker():
        fails = 0
        while not stop.is_set():
            try:
                res = fast_creator.create_one(region, stop_evt=stop)
            except Exception:
                res = None
            if res:
                fails = 0
                with lock:
                    if len(accounts) >= total:
                        stop.set()
                        return
                    accounts.append(res)
                    n = len(accounts)
                    _clear_anim()
                    card_lines = [
                        _box_top(f"✓ ACCOUNT #{n}/{total} · {region}", J.EMERALD, W),
                        _box_line(f"{J.GOLD}★{J.R} {J.B}{J.ICE}{res['name']}{J.R}  {J.SLATE}│{J.R}  {J.CYAN}UID:{J.R} {J.ICE}{format_uid(res['uid'])}{J.R}", J.EMERALD, W),
                        _box_bot(J.EMERALD, W),
                    ]
                    print("\n".join(card_lines), flush=True)
                    if n >= total:
                        stop.set()
                        return
            else:
                fails += 1
                time.sleep(min(1.5, 0.1 * fails))

    spin_thread = threading.Thread(target=_spinner_loop, daemon=True)
    spin_thread.start()
    try:
        while len(accounts) < total:
            stop.clear()
            with ThreadPoolExecutor(max_workers=fast_creator.THREADS_COUNT) as ex:
                futs = [ex.submit(worker) for _ in range(fast_creator.THREADS_COUNT)]
                for f in futs:
                    f.result()
    finally:
        anim_done.set()
        spin_thread.join(timeout=1.0)

    accounts = accounts[:total]
    if not accounts:
        _jihad_err("Account creation failed!")
        return [], region, clan_id

    if clan_id:
        for a in accounts:
            a["clan_id"] = str(clan_id)
    fast_creator.save_accounts(accounts)
    print()
    _jihad_ok(f"Created {J.EMERALD}{len(accounts)}{J.ICE} {region} IDs in {J.AMBER}{time.time() - t0:.2f}s{J.ICE}!")
    return accounts, region, clan_id


async def _post_create_setup(accounts: list, region: str, clan_id: Optional[str]):
    J = _JihadTheme
    W = _term_box_width()
    reg = str(region or "BD").upper()
    failed_join_uids = set()
    sem = asyncio.Semaphore(4)

    async def _setup_one(idx: int, acc: dict):
        uid = str(acc["uid"])
        pwd = str(acc["password"])
        async with sem:
            ad = await br_engine.process_account_uid_pass(uid, pwd, region_hint=reg)
            if not ad or ad == "BANNED":
                _jihad_err(f"[{idx+1}/{len(accounts)}] Login failed: {format_uid(uid)}")
                failed_join_uids.add(uid)
                return

            jwt = ad["token"]
            default_srv = "https://client.ind.freefiremobile.com" if reg == "IND" else "https://clientbp.ppmainecoonghj.com"
            surl = str(ad.get("server_url") or default_srv).rstrip("/")
            if not surl.startswith(("http://", "https://")):
                surl = "https://" + surl
            rel_ver = str(ad.get("release_version") or RELEASE_VERSION)

            def _profile_setup():
                sess = _jihad_make_session()
                try:
                    h_ok = _jihad_auto_homer(sess, jwt, surl, rel_ver)
                    bn_ok = _jihad_auto_banner(sess, jwt, surl, rel_ver)
                    b_ok = _jihad_auto_bio(sess, jwt, surl, rel_ver, _JIHAD_AUTO_BIO)
                    return h_ok, bn_ok, b_ok
                finally:
                    try:
                        sess.close()
                    except Exception:
                        pass

            h_ok, bn_ok, b_ok = await asyncio.to_thread(_profile_setup)

            clan_ok = False
            if clan_id:
                clan_ok, _ = await br_engine.join_clan(jwt, str(clan_id))
                if not clan_ok:
                    failed_join_uids.add(uid)

            acc["account_id"] = str(ad.get("account_id") or acc.get("account_id") or uid)
            acc["name"] = str(ad.get("nickname") or acc.get("name") or uid)

            b_tag  = f"{J.EMERALD}Bio✓{J.R}" if b_ok  else f"{J.CRIMSON}Bio✘{J.R}"
            bn_tag = f"{J.EMERALD}Bnr✓{J.R}" if bn_ok else f"{J.CRIMSON}Bnr✘{J.R}"
            hm_tag = f"{J.EMERALD}Hmr✓{J.R}" if h_ok  else f"{J.CRIMSON}Hmr✘{J.R}"
            cl_tag = (f"{J.EMERALD}Gld✓{J.R}" if clan_ok else f"{J.AMBER}Retry{J.R}") if clan_id else f"{J.SLATE}Skip{J.R}"
            row = f"{J.EMERALD}[{idx+1}/{len(accounts)}]{J.R} {J.ICE}{acc['name']}{J.R} │ {b_tag} {bn_tag} {hm_tag} {cl_tag}"
            print(f" {_fit_ansi(row, W)}", flush=True)

    await asyncio.gather(*[_setup_one(i, a) for i, a in enumerate(accounts)])
    return failed_join_uids


async def main():
    if "--autoload" in sys.argv:
        _jihad_banner()
        cnt = await _load_and_start_existing_bots()
        if cnt == 0:
            print_warning("No existing accounts found to autoload.")
    else:
        wizard_res, wiz_arg2, wiz_arg3 = await asyncio.to_thread(_jihad_terminal_wizard)
        if wizard_res == "SKIP":
            _jihad_banner()
            launch_list = [
                (str(a["uid"]).strip(), str(a["password"]).strip(),
                 str(a.get("region") or "BD").strip().upper(),
                 str(a.get("clan_id", "")).strip() or None,
                 str(a.get("account_id") or a["uid"]),
                 str(a.get("name") or f"ƵӾ・{str(a['uid'])[-4:]}"))
                for a in wiz_arg2
            ]
        elif not wizard_res:
            _jihad_err("No accounts were created. Exiting...")
            return
        else:
            created_accounts = wizard_res
            region = str(wiz_arg2 or "BD").upper()
            clan_id = wiz_arg3
            print()
            _jihad_typing(" ⚡ Setting Bio, Banner, Homer & Guild Join...", 0.008, _JihadTheme.CYAN)
            failed_join_uids = await _post_create_setup(created_accounts, region, clan_id)
            print()
            _jihad_typing(f" ⚡ Setup Done! Launching {region} BR Squad Bots...", 0.008, _JihadTheme.EMERALD)
            launch_list = [
                (a["uid"], a["password"], region,
                 clan_id if (clan_id and str(a["uid"]) in failed_join_uids) else None,
                 str(a.get("account_id") or a["uid"]),
                 str(a.get("name") or f"ƵӾ・{str(a['uid'])[-4:]}"))
                for a in created_accounts
            ]

        total_squads = max(1, (len(launch_list) + TEAM_SIZE - 1) // TEAM_SIZE)
        _print_mini_box(
            "SQUAD BOOT",
            f"{len(launch_list)} Bot(s) -> {total_squads} Team(s) ({TEAM_SIZE}/team)",
            datetime.now().strftime("%H:%M:%S"),
            _JihadTheme.CYAN,
        )
        for idx, (uid, password, region, fallback_clan, acc_id, nick) in enumerate(launch_list):
            reg = str(region or "BD").upper()
            gid = f"squad_{(idx // TEAM_SIZE) + 1}_{reg}"
            bot_state.account_credentials[uid] = {
                "uid": uid,
                "password": password,
                "region": reg,
                "clan": fallback_clan,
                "group_id": gid,
            }
            bot_state.register_account(
                uid=acc_id, nickname=nick, region=reg,
                level=2, exp=48, likes=0, auth_uid=uid,
                group_id=gid, clan_id=fallback_clan or "",
            )
            bot_state.update_status(acc_id, "CONNECTING", 0)
            task = asyncio.create_task(br_engine.account_loop_guest(
                uid, password, region_override=reg,
                clan_override=fallback_clan, group_id=gid
            ))
            bot_state.account_workers[uid] = task
            await asyncio.sleep(0.35)

    print_rule("⚡ JIHAD STUDIO · ONLINE ⚡", color=_JihadTheme.VIOLET)
    last_active_ts = time.time()
    last_match_cnt = bot_state.matches_started + bot_state.total_matches
    try:
        while True:
            await asyncio.sleep(3)

            for uid, task in list(bot_state.account_workers.items()):
                if task.done() and not task.cancelled() and not bot_state.is_paused(uid):
                    exc = None
                    try:
                        exc = task.exception()
                    except Exception:
                        pass
                    if exc:
                        bot_state.log(f"[WATCHDOG] Worker {format_uid(uid)} stopped — restarting...", "warning")
                    cred = bot_state.account_credentials.get(uid)
                    if cred:
                        bot_state.account_workers[uid] = asyncio.create_task(
                            br_engine.account_loop_guest(
                                cred["uid"],
                                cred["password"],
                                region_override=cred["region"],
                                clan_override=cred["clan"],
                                group_id=cred["group_id"],
                            )
                        )

            cur_match_cnt = bot_state.matches_started + bot_state.total_matches
            any_progress = cur_match_cnt > last_match_cnt or any(
                acc.get("status") in ("IN_TEAM", "SEARCHING", "IN_MATCH")
                for acc in bot_state.accounts.values()
            )
            if any_progress:
                last_active_ts = time.time()
                last_match_cnt = cur_match_cnt
            elif bot_state.account_workers and (time.time() - last_active_ts > 45.0):
                if any(not bot_state.is_paused(u) for u in bot_state.account_workers):
                    bot_state.log("[WATCHDOG] Squad stalled >45s — reconnecting...", "warning")
                    for uid, t in list(bot_state.account_workers.items()):
                        if not bot_state.is_paused(uid) and not t.done():
                            t.cancel()
                    await asyncio.sleep(1.0)
                    for uid, cred in list(bot_state.account_credentials.items()):
                        if not bot_state.is_paused(uid):
                            bot_state.account_workers[uid] = asyncio.create_task(
                                br_engine.account_loop_guest(
                                    cred["uid"],
                                    cred["password"],
                                    region_override=cred["region"],
                                    clan_override=cred["clan"],
                                    group_id=cred["group_id"],
                                )
                            )
                    last_active_ts = time.time()
    except (KeyboardInterrupt, asyncio.CancelledError):
        print_warning("Shutting down JIHAD bots...")
        for t in list(bot_state.account_workers.values()):
            t.cancel()
        await asyncio.gather(*bot_state.account_workers.values(), return_exceptions=True)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print_warning("JIHAD BR System stopped.")
