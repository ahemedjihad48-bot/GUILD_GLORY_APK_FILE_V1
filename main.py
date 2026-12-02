# -*- coding: utf-8 -*-
import os
import re
import json
import hmac
import time
import uuid
import base64
import random
import string
import hashlib
import inspect
import threading
import traceback
import unicodedata
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor

import requests
import urllib3
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad, unpad

try:
    from google_play_scraper import app as play_scraper
except Exception:
    play_scraper = None

urllib3.disable_warnings()
if os.name == "nt":
    os.system("")

GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
RESET = "\033[0m"

# ═══════════════════════════════════════════════════════════════
#  JIHAD CONFIG & FALLBACKS (BD + IND)
# ═══════════════════════════════════════════════════════════════
TARGET_COUNT = 4
THREADS_COUNT = 4
REGISTER_INTERVAL = 0.15
DEFAULT_REGION = "BD"
NAME_PREFIX = "ZX"
PASSWORD_PREFIX = "JIHAD_PASS_"
VERBOSE = False

FALLBACK_API_BASE = "https://100067.connect.garena.com"
FALLBACK_MAJOR_BASE = "https://loginbp.ppmainecoonghj.com"
FALLBACK_RELEASE_VERSION = "OB55"
FALLBACK_APP_VER = {
    "BD": "1.132.21",
    "IND": "1.134.21",
}
API_HEX_KEY = "2ee44819e9b4598845141067b281621874d0d5d7af9d8f7e00c1e54715b7d1e3"

CLIENT_BASE_FALLBACK = {
    "IND": "https://client.ind.freefiremobile.com",
    "BD":  "https://clientbp.ppmainecoonghj.com",
}

AES_KEY = bytes([89, 103, 38, 116, 99, 37, 68, 69, 117, 104, 54, 37, 90, 99, 94, 56])
AES_IV = bytes([54, 111, 121, 90, 68, 114, 50, 50, 69, 51, 121, 99, 104, 106, 77, 37])

REGION_LANG = {
    "BD": "bn", "IND": "hi", "PK": "ur", "SG": "en", "ID": "id",
    "ME": "ar", "CIS": "ru", "TH": "th", "EU": "en", "US": "en",
    "SAC": "es", "VN": "vi", "TW": "zh", "BR": "pt",
}
REGION_ALIASES = {"BD": ["BD"], "IND": ["IND", "IN"]}

DEVICES = [
    ("SM-S918B", "Jio", "Adreno 740"),
    ("SM-S908B", "Airtel", "Adreno 730"),
    ("OnePlus 11", "Airtel", "Adreno 740"),
    ("Xiaomi 13 Pro", "Grameenphone", "Adreno 660"),
    ("Pixel 7 Pro", "Robi", "Mali-G78"),
    ("Nothing Phone 2", "Airtel", "Adreno 730"),
]

DEVICE_NAMES = [
    "samsung SM-S918B",
    "samsung SM-S908B",
    "OnePlus CPH2449",
    "Xiaomi 2210132G",
    "Google Pixel 7 Pro",
    "Nothing A065",
]

ANDROID_OS_VERSIONS = [
    "Android OS 11 / API-30 (RP1A.200720.012)",
    "Android OS 12 / API-31 (SP1A.210812.016)",
    "Android OS 13 / API-33 (TP1A.220624.014)",
    "Android OS 14 / API-34 (UP1A.231005.007)",
    "Android OS 15 / API-35 (AP3A.240905.015.A2)",
]

COOKIES = [
    "datadome=y23Z3X17pgkMHEt5zY8dqxC6BIf7WJMgC0RXNbqifHT7t9zajKe_hegFb1Ie9_7JixXpz7FRGVodOn~mWPk_NrqIIhUOXDYqKOahzoRQcyEy77GWEMcdA9_MqPJeM5qv",
    "datadome=oYpIhVco_RFvLHe_T9KFd5wuY0gcQuNfrlt4rHJY5QOkwv4TGt8gPMK32MbHuBdzJyfXnXlfzNZT_2tHr2kys8AMYT2~T71QP1S78_7Pdx4JLOXdSrflPT6cOX2vsyJh",
]

_XOR_KEYSTREAM = bytes([
    0x30, 0x30, 0x30, 0x32, 0x30, 0x31, 0x37, 0x30,
    0x30, 0x30, 0x30, 0x30, 0x32, 0x30, 0x31, 0x37,
    0x30, 0x30, 0x30, 0x30, 0x30, 0x32, 0x30, 0x31,
    0x37, 0x30, 0x30, 0x30, 0x30, 0x30, 0x32, 0x30,
])

FIELD_22 = bytes.fromhex(
    "4747524501010100620200001052aa0d669c6a368f08338060d2ee0690053af84a41edcd3558556ec10f24f4"
    "6c93ac64ca41a16732c46a2cb071246a79b8929032f9e1b6f4ef331bd53cabf29b09b97349a46e9863c0314e"
    "1a0d80819fef8aabf03876b3d037db354a7ccb5c1bce96411fb3753f6f50e44c69c4ed617fa30efb8ffc0517"
    "ff2f636739be1f304d999cfd6fd48bf69454199794c3dc88f55a4bdbd66534d5a061359cdfd1fb680cd37918"
    "df9fdb3cf7d80067b0a3506c90063cf62b2ccec11e23913a2fd7c4ef091331967bb518a5ad1e551146b90821"
    "be800883abadde39d6c80a5d798611466c748f075481806c5842ce45e6bd4e3368ec08fe2ec41ceb880cd862"
    "49eb71693f79f0bccf9e590c3fae12519fe08c7a1905d0927690109e0df28574bb14847225db1a59230e6662"
    "ed7730e15ff9a6c815cb41b420edeada735a4b03e181037c37c2c850257311df2f07b0a56e759372cbd0268e"
    "3f13a292ee4373e38ab5096e0342a5e0d7fec6da2bbc265d74baadd2b24ee4f74862f82c21d6694bac53f8ce"
    "80312a30068a6276a641c19b11d0305c6fe2f531ac7de578b29f543697f5c73663e6f23aa15277b6122dcd4d"
    "4171e38f9ac0b173f39c58416a16c5c1f4a35acd065ce78f449cf538a249339e763272d458e4ed86c976591a"
    "9c066b3a37111e44091eb6b5a795249f3e5145db022a6055f2cc675936391312f688f89627845df222a91156"
    "555225be36f9714a0ba50246d0f003bda3c9c1292ab73b4f79635ddd023218eda93a302d79e023404c143965"
    "44a930b98ed54771aca7fec10d095587685b473e81a9619764fad9256529dcd6e911f4f4629612287d4ee3ec"
    "5389f6ec4ec020b0e2aac017232a9197be9e46239ce690fe5d4872b2e98e651510c971667f3aca8b59f3e9d5"
    "0e43"
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
JSON_PATH = os.path.join(BASE_DIR, "accounts.json")
TXT_PATH = os.path.join(BASE_DIR, "accounts.txt")
PROXIES_FILE = os.path.join(BASE_DIR, "proxies.txt")

_tl = threading.local()
_print_lock = threading.Lock()
_reg_gate_lock = threading.Lock()
_last_reg_ts = 0.0


def format_uid(uid) -> str:
    s = "".join(ch for ch in str(uid or "") if ch.isdigit())
    if len(s) == 10:
        return f"{s[:4]}•{s[4:7]}•{s[7:]}"
    if len(s) >= 8:
        return f"{s[:4]}•{s[4:]}"
    return s or str(uid)


def _ln() -> int:
    return inspect.currentframe().f_back.f_lineno


def _status(tag: str, msg: str, color: str = GREEN):
    if not VERBOSE:
        return
    with _print_lock:
        print(f"{color}[JIHAD | {tag}] {msg}{RESET}", flush=True)


def _host_of(url: str) -> str:
    return url.replace("https://", "").replace("http://", "").split("/")[0]


def _wait_reg_slot():
    global _last_reg_ts
    while True:
        with _reg_gate_lock:
            now = time.time()
            wait = REGISTER_INTERVAL - (now - _last_reg_ts)
            if wait <= 0:
                _last_reg_ts = now
                return
        time.sleep(min(wait, 0.1))


def _format_resp(raw: bytes) -> str:
    if not raw:
        return "<empty>"
    if len(raw) % 16 == 0:
        try:
            dec = unpad(AES.new(AES_KEY, AES.MODE_CBC, AES_IV).decrypt(raw), 16)
            txt = dec.decode("utf-8", errors="ignore").strip()
            if txt and txt.isprintable():
                return txt
        except Exception:
            pass
    txt = raw.decode("utf-8", errors="ignore").strip()
    if txt and sum(c.isprintable() for c in txt) >= len(txt) * 0.7:
        return txt
    return f"hex={raw.hex()[:80]}"


def _get_playstore_version(region="BD") -> str:
    pkg = "com.garena.game.ffi" if str(region).upper() in ("IND", "IN") else "com.dts.freefireth"
    if play_scraper:
        for p in (pkg, "com.dts.freefireth"):
            try:
                av = play_scraper(p).get("version")
                if av:
                    return str(av).strip()
            except Exception:
                pass
    try:
        r = requests.get(
            f"https://play.google.com/store/apps/details?id={pkg}&hl=en&gl=US",
            headers={"User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36"},
            timeout=5,
            verify=False,
        )
        if r.status_code == 200:
            vers = re.findall(r"\b(1\.\d{1,3}\.\d{1,3})\b", r.text)
            real = [v for v in vers if v != "1.000.000"]
            if real:
                return real[-1]
    except Exception:
        pass
    return FALLBACK_APP_VER.get(str(region).upper(), "1.132.21")


def check_version(region="BD"):
    reg_up = str(region or "BD").upper()
    appv = _get_playstore_version(reg_up)
    aliases = REGION_ALIASES.get(reg_up, [reg_up])

    for reg_code in aliases:
        lang = REGION_LANG.get(reg_code, "en")
        ver_try = appv
        for _ in range(2):
            urls = [
                f"https://version.ggwhitehawk.com/live/ver.php?version={ver_try}&lang={lang}"
                f"&device=android&channel=android&appstore=googleplay&region={reg_code}"
                f"&whitelist_version=1.3.0&whitelist_sp_version=1.0.0",
                f"https://version.ggwhitehawk.com/live/ver.php?version={ver_try}&lang=en"
                f"&device=android&channel=android&appstore=googleplay&region=ID"
                f"&whitelist_version=1.3.0&whitelist_sp_version=1.0.0",
            ]
            next_ver = None
            for url in urls:
                try:
                    r = requests.get(url, timeout=6, verify=False)
                    if r.status_code != 200:
                        continue
                    j = r.json()
                    if j.get("remote_version"):
                        next_ver = str(j["remote_version"]).strip()
                    su = (j.get("server_url") or "").strip().rstrip("/")
                    if not su:
                        continue
                    if not su.startswith(("http://", "https://")):
                        su = "https://" + su
                    rel = str(j.get("latest_release_version") or FALLBACK_RELEASE_VERSION).strip()
                    rv = str(j.get("remote_version") or ver_try).strip()
                    gops = [u.strip().rstrip("/") for u in j.get("gop_url", "").split(";") if u.strip()]
                    gop1 = gops[0] if gops else FALLBACK_API_BASE
                    if not gop1.startswith(("http://", "https://")):
                        gop1 = "https://" + gop1
                    return {
                        "release_version": rel,
                        "client_version": rv,
                        "app_version": appv,
                        "major_base": su,
                        "api_base": gop1,
                        "live": True,
                    }
                except Exception:
                    pass
            if next_ver and next_ver != ver_try:
                ver_try = next_ver
            else:
                break

    return {
        "release_version": FALLBACK_RELEASE_VERSION,
        "client_version": appv,
        "app_version": appv,
        "major_base": FALLBACK_MAJOR_BASE,
        "api_base": FALLBACK_API_BASE,
        "live": False,
    }


def _load_proxies():
    if not os.path.exists(PROXIES_FILE):
        return []
    plist = []
    try:
        with open(PROXIES_FILE, "r", encoding="utf-8") as f:
            for line in f:
                p = line.strip()
                if not p or p.startswith("#"):
                    continue
                if "://" not in p:
                    parts = p.split(":")
                    if len(parts) == 4:
                        ip_h, port_h, usr_h, pwd_h = parts
                        p = f"http://{usr_h}:{pwd_h}@{ip_h}:{port_h}"
                    else:
                        p = f"http://{p}"
                plist.append(p)
    except Exception:
        pass
    return plist


def _apply_random_proxy(s):
    plist = _load_proxies()
    if plist:
        px = random.choice(plist)
        s.proxies.clear()
        s.proxies.update({"http": px, "https": px})
    else:
        s.proxies.clear()


def _get_session(rotate_proxy: bool = False):
    s = getattr(_tl, "s", None)
    if s is None:
        s = requests.Session()
        s.verify = False
        ad = HTTPAdapter(
            max_retries=Retry(total=0, connect=0, read=0, status=0),
            pool_connections=20,
            pool_maxsize=40,
        )
        s.mount("https://", ad)
        s.mount("http://", ad)
        s.headers.update({"Connection": "Keep-Alive", "Accept-Encoding": "gzip, deflate"})
        _tl.s = s
        _apply_random_proxy(s)
    elif rotate_proxy:
        _apply_random_proxy(s)
    return s


def _sign(payload: str) -> str:
    return hmac.new(API_HEX_KEY.encode(), payload.encode(), hashlib.sha256).hexdigest()


def _encrypt(raw: bytes) -> bytes:
    return AES.new(AES_KEY, AES.MODE_CBC, AES_IV).encrypt(pad(raw, AES.block_size))


def _varint(n: int) -> bytes:
    if n < 0:
        return b""
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            b |= 0x80
        out.append(b)
        if not n:
            break
    return bytes(out)


def _proto(fields: dict) -> bytes:
    out = bytearray()
    for fn, v in fields.items():
        if isinstance(v, dict):
            if not v:
                continue
            nested = _proto(v)
            out.extend(_varint((fn << 3) | 2) + _varint(len(nested)) + nested)
        elif isinstance(v, int):
            out.extend(_varint((fn << 3) | 0) + _varint(v))
        elif isinstance(v, (str, bytes)):
            ev = v.encode() if isinstance(v, str) else v
            out.extend(_varint((fn << 3) | 2) + _varint(len(ev)) + ev)
    return bytes(out)


def _dec_varint(data, off):
    r = 0
    s = 0
    while off < len(data):
        b = data[off]
        r |= (b & 0x7F) << s
        off += 1
        if not (b & 0x80):
            return r, off
        s += 7
    return None, off


def _extract_raw_fields(data):
    r = {}
    off = 0
    n = len(data)
    while off < n:
        h, off = _dec_varint(data, off)
        if h is None:
            break
        fn, wt = h >> 3, h & 7
        if wt == 0:
            v, off = _dec_varint(data, off)
            if v is not None:
                r[fn] = v
        elif wt == 2:
            ln, off = _dec_varint(data, off)
            if ln is None or off + ln > n:
                break
            r[fn] = bytes(data[off:off + ln])
            off += ln
        elif wt == 1:
            off += 8
        elif wt == 5:
            off += 4
        else:
            break
    return r


def _dec_proto(data):
    out = {}
    off = 0
    while off < len(data):
        h, off = _dec_varint(data, off)
        if h is None:
            break
        fn, wt = h >> 3, h & 7
        if wt == 0:
            v, off = _dec_varint(data, off)
            if v is not None:
                out[fn] = v
        elif wt == 2:
            ln, off = _dec_varint(data, off)
            if ln is None or off + ln > len(data):
                break
            val = data[off:off + ln]
            off += ln
            try:
                s = val.decode("utf-8")
                out[fn] = s if s else val.hex()
            except UnicodeDecodeError:
                n = _dec_proto(val)
                out[fn] = n if n else val.hex()
        elif wt == 1:
            off += 8
        elif wt == 5:
            off += 4
        else:
            break
    return out


def _extract_major_login(ml_resp):
    if not ml_resp or len(ml_resp) <= 32:
        return None
    cands = [ml_resp[64:], ml_resp] if (len(ml_resp) > 64 and ml_resp[0] != 0x0A) else [ml_resp, ml_resp[64:]]
    for cand in cands:
        if not cand:
            continue
        rf = _extract_raw_fields(cand)
        jb = rf.get(8)
        if isinstance(jb, bytes) and len(jb) > 50:
            ub = rf.get(10)
            return {
                "account_id": rf.get(1) if isinstance(rf.get(1), int) else None,
                "jwt": jb.decode("utf-8", "ignore"),
                "url": ub.decode("utf-8", "ignore") if isinstance(ub, bytes) else None,
            }
    return None


def _major_register_result(raw: bytes):
    if not raw:
        return None
    if len(raw) % 16 == 0:
        try:
            dec = unpad(AES.new(AES_KEY, AES.MODE_CBC, AES_IV).decrypt(raw), 16)
            rf = _extract_raw_fields(dec)
            if 1 in rf and isinstance(rf[1], int):
                return rf[1]
        except Exception:
            pass
    rf = _extract_raw_fields(raw)
    return rf.get(1) if isinstance(rf.get(1), int) else None


_ZX_SUPERSCRIPT = {
    "0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴",
    "5": "⁵", "6": "⁶", "7": "⁷", "8": "⁸", "9": "⁹",
}

_ZX_UNIQUE_STYLES = [
    "ƵӾ・",
    "乙乂乡",
    "ᏃᎲ么",
    "乙ﾒシ",
    "Ƶﾒ々",
    "Ꮓ乂ツ",
    "乙Ӿ气",
    "Ƶ乂尺",
    "Ꮓﾒ٭",
    "乙Ꮂ么",
]


def _make_name(prefix=NAME_PREFIX, ascii_fallback: bool = False) -> str:
    if ascii_fallback:
        combo = "".join(random.choices(string.ascii_uppercase + string.digits, k=5))
        return f"ZX_{combo}"
    style = random.choice(_ZX_UNIQUE_STYLES)
    digits = "".join(random.choices(string.digits, k=6))
    sup_digits = "".join(_ZX_SUPERSCRIPT[d] for d in digits)
    return f"{style}{sup_digits}"


def _make_password() -> str:
    s = "".join(random.choice(string.ascii_letters + string.digits) for _ in range(10))
    return f"{PASSWORD_PREFIX}{s}"


def _field14(open_id: str) -> bytes:
    ob = open_id.encode("utf-8")
    return bytes(ob[i] ^ _XOR_KEYSTREAM[i % 32] for i in range(len(ob)))


def _decode_jwt_claims(jwt_token: str) -> dict:
    pb = jwt_token.split(".")[1]
    pb += "=" * ((4 - len(pb) % 4) % 4)
    return json.loads(base64.urlsafe_b64decode(pb))


def _random_public_ip(region: str = "BD") -> str:
    if str(region).upper() in ("IND", "IN"):
        a, b = random.choice([(27, 56), (27, 61), (49, 36), (106, 200), (157, 48), (223, 178)])
    else:
        a, b = random.choice([(42, 0), (59, 152), (103, 108), (103, 230), (118, 179), (27, 147)])
    return f"{a}.{b}.{random.randint(1, 254)}.{random.randint(2, 253)}"


def _login_proto(open_id, access_token, lang, region, client_ver, device_name=None) -> bytes:
    reg = str(region or DEFAULT_REGION).upper()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    device_uuid = f"Google|{uuid.uuid4()}"
    ip = _random_public_ip(reg)
    chosen_device = device_name or random.choice(DEVICE_NAMES)
    chosen_os = random.choice(ANDROID_OS_VERSIONS)

    JIHAD_PAYLOAD = {}

    if reg in ("IND", "IN"):
        JIHAD_PAYLOAD.update({
            3: now_str, 4: "free fire", 5: 1, 7: client_ver,
            8: chosen_os, 9: "Handheld", 10: "WIFI", 11: "WIFI",
            12: 1610, 13: 720, 14: "272", 15: "ARM64 FP ASIMD AES | 5606 | 8",
            16: 7659, 17: "Adreno (TM) 610",
            18: "OpenGL ES 3.2 V@0615.98 (GIT@0c393b63cf, I94e2bd5684, 1746191168) (Date:05/02/25)",
            19: device_uuid, 20: ip, 21: "en", 22: str(open_id), 23: "4",
            24: "Handheld", 25: chosen_device, 26: "IND", 29: str(access_token),
            30: 1, 41: "WIFI", 42: "WIFI", 57: "7428b253defc164018c604a1ebbfebdf",
            60: 105308, 61: 71063, 62: 2425, 64: 71191, 65: 105308, 66: 71191, 67: 105308,
            73: 3,
            74: "/data/app/~~TLO6Vcw_gTgruDm7-RlXBw==/com.garena.game.ffi-xLdrCd1_-yHt8gZWu5hoYw==/lib/arm64",
            76: 3,
            77: "dd9d4c174e0472d34b7fd34bd5924bc9|/data/app/~~TLO6Vcw_gTgruDm7-RlXBw==/com.garena.game.ffi-xLdrCd1_-yHt8gZWu5hoYw==/base.apk",
            78: 3, 79: 2, 81: "64", 83: "2019121269", 86: "OpenGLES2",
            87: 4095, 88: 4, 92: 23280, 93: "android",
            94: "KqsHT0cG8J6T3KEYS5LdBYzcF7/3nDqu2jkhBqo5qOU5dHm1PoLlrhou3p5Rei7YKosANKYYDfUDguXUGUyDaZPlgPtHI8h/8YUY6YVDwfkg1fQf",
            95: 111207, 96: '{"cur_rate":[60,90,120],"support_etc2":false}', 97: 1, 99: "4", 100: "4",
            102: {}, 104: 35985, 105: 1,
            106: "https://dl-tata.freefireind.in/live/ABHotUpdates/|https://core-tata.freefireind.in/live/ABHotUpdates/|ac2c27398b1d5d95a4b6b6e04fa94066",
            107: "1.1686d744a88f55b9",
        })
    else:
        JIHAD_PAYLOAD.update({
            3: now_str, 4: "free fire", 5: 1, 7: client_ver,
            8: chosen_os, 9: "Handheld", 10: "WIFI", 11: "WIFI",
            12: 1610, 13: 720, 14: "272", 15: "ARM64 FP ASIMD AES | 5606 | 8",
            16: 7659, 17: "Adreno (TM) 610",
            18: "OpenGL ES 3.2 V@0615.98 (GIT@0c393b63cf, I94e2bd5684, 1746191168) (Date:05/02/25)",
            19: device_uuid, 20: ip, 21: "en", 22: str(open_id), 23: "4",
            24: "Handheld", 25: chosen_device, 26: "BD", 29: str(access_token),
            30: 1, 41: "WIFI", 42: "WIFI", 57: "7428b253defc164018c604a1ebbfebdf",
            60: 105308, 61: 71075, 62: 2425, 64: 71203, 65: 105308, 66: 71203, 67: 105308,
            73: 2,
            74: "/data/app/~~vedwAbbHwtiShSYZg7WYSg==/com.dts.freefireth-wUl0d9zHDdl9ByuesHW2xQ==/lib/arm64",
            76: 1,
            77: "b8e0cd5e295eee42f5860d3c86e483dd|/data/app/~~vedwAbbHwtiShSYZg7WYSg==/com.dts.freefireth-wUl0d9zHDdl9ByuesHW2xQ==/base.apk",
            78: 3, 79: 2, 81: "64", 83: "2019121229", 85: 3, 86: "OpenGLES2",
            87: 4095, 88: 4, 92: 10123, 93: "android",
            94: "KqsHT/JBfwCTDMrgzKaDGNvGCbzfv1uZ2UygUeRU+Tgdrz78N42mIyaTLaKXIJ2Wx1WsVrUvLhxBcq2OO0dMoVwxYeruFFxb/8ByahXQZzVgE5Vq",
            95: 111207, 96: '{"cur_rate":[60,90,120],"support_etc2":false}', 97: 1, 99: "4", 100: "4",
            102: bytes.fromhex("43014246555d055663"), 103: 1, 104: 49863, 105: 1,
            106: "https://dl-bs.ggpolarbear.com/live/ABHotUpdates/|https://core-bs.ggpolarbear.com/live/ABHotUpdates/|ac2c27398b1d5d95a4b6b6e04fa94066",
            107: "1.7808b26c4b1c200c",
        })

    return _encrypt(_proto(JIHAD_PAYLOAD))


def register_guest_only(region="BD", vc=None, tag="P1"):
    reg = str(region or DEFAULT_REGION).upper()
    lang = REGION_LANG.get(reg, "en")
    session = _get_session(rotate_proxy=True)
    api_base = vc["api_base"]
    appv = vc["app_version"]

    try:
        dev_model, _, _ = random.choice(DEVICES)
        ua = f"GarenaMSDK/4.0.44({dev_model} ;Android 13;{lang};{reg};app {appv} 2019118047;)"
        password = _make_password()
        reg_body = json.dumps(
            {"app_id": 100067, "client_type": 2, "password": password, "source": 2},
            separators=(",", ":"),
        )
        rh = {
            "Host": _host_of(api_base),
            "User-Agent": ua,
            "Cookie": random.choice(COOKIES),
            "Accept": "application/json",
            "Content-Type": "application/json; charset=utf-8",
            "Authorization": f"Signature {_sign(reg_body)}",
        }
        _wait_reg_slot()
        r = session.post(f"{api_base}/api/v2/oauth/guest:register", headers=rh, data=reg_body, timeout=10)
        if r.status_code in (429, 503):
            _status(tag, f"Line {_ln()} | Rate Limit HTTP {r.status_code}", YELLOW)
            time.sleep(1.8)
            return None
        if r.status_code != 200:
            _status(tag, f"Line {_ln()} | HTTP {r.status_code} | {_format_resp(r.content)}", RED)
            return None
        j = r.json()
        if j.get("code") != 0:
            return None
        uid = str(j["data"]["uid"])
        return {"uid": uid, "password": password, "ua": ua, "cookie": rh["Cookie"]}
    except Exception as exc:
        _status(tag, f"Phase 1 EXCEPTION: {type(exc).__name__}: {exc}", RED)
        return None


def verify_in_game(guest, region="BD", vc=None, tag="V1"):
    reg = str(region or DEFAULT_REGION).upper()
    lang = REGION_LANG.get(reg, "en")
    session = _get_session()
    uid = guest["uid"]
    password = guest["password"]
    chosen_device = random.choice(DEVICE_NAMES)

    api_base = vc["api_base"]
    major_base = vc["major_base"]
    rel_ver = vc["release_version"]
    client_ver = vc["client_version"]

    try:
        dev_id = f"02-{uuid.uuid4()}"
        tok_body = json.dumps(
            {
                "client_id": 100067,
                "client_secret": API_HEX_KEY,
                "client_type": 2,
                "device_id": dev_id,
                "password": password,
                "response_type": "token",
                "uid": int(uid) if uid.isdigit() else uid,
            },
            separators=(",", ":"),
        )
        th = {
            "Host": _host_of(api_base),
            "User-Agent": guest["ua"],
            "Cookie": guest["cookie"],
            "Accept": "application/json",
            "Content-Type": "application/json; charset=utf-8",
            "Authorization": f"Signature {_sign(tok_body)}",
        }
        r = session.post(f"{api_base}/api/v2/oauth/guest/token:grant", headers=th, data=tok_body, timeout=10)
        if r.status_code != 200:
            return None
        j = r.json()
        if j.get("code") != 0:
            return None
        access_token = j["data"]["access_token"]
        open_id = j["data"]["open_id"]

        major_host = _host_of(major_base)
        mh = {
            "Host": major_host,
            "User-Agent": "UnityPlayer/2018.4.12f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
            "Accept-Encoding": "deflate, gzip",
            "X-GA-SV": str(int(time.time())),
            "Authorization": f"Bearer {access_token}",
            "X-GA": "v1 1",
            "ReleaseVersion": rel_ver,
            "Content-Type": "application/octet-stream",
            "X-Unity-Version": "2018.4.12f1",
        }
        ml_hdr = {
            "Host": major_host,
            "User-Agent": "UnityPlayer/2018.4.12f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
            "Accept": "*/*",
            "Accept-Encoding": "deflate, gzip",
            "X-GA-SV": str(int(time.time())),
            "Authorization": "Bearer ",
            "X-GA": "v1 1",
            "ReleaseVersion": rel_ver,
            "Content-Type": "application/x-www-form-urlencoded",
            "X-Unity-Version": "2018.4.12f1",
        }

        def _do_major_register():
            for cand_name in (_make_name("ZX"), _make_name("ZX"), _make_name("ZX", ascii_fallback=True)):
                enc_reg = _encrypt(_proto({
                    1: cand_name,
                    2: access_token,
                    3: open_id,
                    5: 102000007,
                    6: 4,
                    7: 1,
                    13: 1,
                    14: _field14(open_id),
                    15: lang,
                    16: 1,
                    22: FIELD_22,
                }))
                rr = session.post(f"{major_base}/MajorRegister", headers=mh, data=enc_reg, timeout=10)
                if rr.status_code == 200:
                    res_code = _major_register_result(rr.content)
                    if res_code in (None, 1):
                        return cand_name, None
                elif "dirty" not in (rr.text or "").lower():
                    return None, f"HTTP {rr.status_code}"
            return None, "MajorRegister rejected"

        name, _ = _do_major_register()
        if not name:
            return None

        enc_login = _login_proto(open_id, access_token, lang, reg, client_ver=client_ver, device_name=chosen_device)

        login_resp = None
        for attempt in range(1, 5):
            if attempt > 1:
                time.sleep(0.35 if attempt == 2 else 0.7)
            r = session.post(f"{major_base}/MajorLogin", headers=ml_hdr, data=enc_login, timeout=10)
            if r.status_code == 200 and len(r.content) >= 20:
                login_resp = r
                break
            body_txt = _format_resp(r.content)
            if r.status_code == 404 and "account_not_found" in body_txt and attempt < 4:
                new_name, _ = _do_major_register()
                if new_name:
                    name = new_name
                continue
            return None

        if login_resp is None:
            return None

        parsed = _extract_major_login(login_resp.content)
        if parsed and parsed.get("jwt"):
            jwt_token = parsed["jwt"]
            surl = parsed.get("url")
            acc_id = parsed.get("account_id")
        else:
            m = re.search(rb"eyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+", login_resp.content)
            if not m:
                return None
            jwt_token = m.group(0).decode("utf-8", errors="ignore")
            surl = None
            acc_id = None

        claims = _decode_jwt_claims(jwt_token)
        lock_reg = str(claims.get("lock_region") or claims.get("noti_region") or "").upper()
        target_aliases = REGION_ALIASES.get(reg, [reg])

        if (not surl) or (lock_reg not in target_aliases):
            ch_hdr = dict(ml_hdr)
            ch_hdr["Authorization"] = f"Bearer {jwt_token}"
            for reg_try in target_aliases:
                cr = session.post(
                    f"{major_base}/ChooseRegion",
                    headers=ch_hdr,
                    data=_encrypt(_proto({1: reg_try})),
                    timeout=10,
                )
                if cr.status_code == 200:
                    time.sleep(0.25)
                    r2 = session.post(f"{major_base}/MajorLogin", headers=ml_hdr, data=enc_login, timeout=10)
                    if r2.status_code == 200:
                        p2 = _extract_major_login(r2.content)
                        if p2 and p2.get("jwt"):
                            jwt_token = p2["jwt"]
                            surl = p2.get("url") or surl
                            acc_id = p2.get("account_id") or acc_id
                            claims = _decode_jwt_claims(jwt_token)
                        else:
                            m2 = re.search(rb"eyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+", r2.content)
                            if m2:
                                jwt_token = m2.group(0).decode("utf-8", errors="ignore")
                                claims = _decode_jwt_claims(jwt_token)
                    break

        if not surl:
            surl = CLIENT_BASE_FALLBACK.get(reg, "https://clientbp.ppmainecoonghj.com")
        if not surl.startswith(("http://", "https://")):
            surl = "https://" + surl
        surl = surl.rstrip("/")

        gld_hdr = {
            "Host": _host_of(surl),
            "User-Agent": "UnityPlayer/2018.4.12f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
            "Accept": "*/*",
            "Accept-Encoding": "deflate, gzip",
            "X-GA-SV": str(int(time.time())),
            "Authorization": f"Bearer {jwt_token}",
            "X-GA": "v1 1",
            "ReleaseVersion": rel_ver,
            "Content-Type": "application/x-www-form-urlencoded",
            "X-Unity-Version": "2018.4.12f1",
        }
        gr = session.post(f"{surl}/GetLoginData", headers=gld_hdr, data=enc_login, timeout=12)
        if gr.status_code != 200 or not gr.content:
            return None

        ld = None
        for off in (0, 64, 48, 32, 80, 16, 128, 8, 96):
            if off >= len(gr.content):
                continue
            c = _dec_proto(gr.content[off:])
            if c and len(c) >= 3:
                ld = c
                break
        if not ld:
            return None

        try:
            level = int(ld.get(6, 1) or 1)
        except Exception:
            level = 1

        acc_id = acc_id or ld.get(1) or ld.get(5) or claims.get("account_id") or claims.get("external_id") or claims.get("uid")
        if not acc_id:
            return None

        return {
            "uid": uid,
            "password": password,
            "account_id": str(acc_id),
            "name": name,
            "region": reg,
            "level": level,
            "release_version": rel_ver,
            "client_version": client_ver,
            "device": chosen_device,
            "server_url": surl,
            "jwt_token": jwt_token,
            "date_created": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }

    except Exception:
        return None


_vc_cache = {}
_vc_lock = threading.Lock()


def _get_cached_vc(region="BD"):
    reg = str(region or DEFAULT_REGION).upper()
    with _vc_lock:
        if reg not in _vc_cache:
            _vc_cache[reg] = check_version(reg)
        return _vc_cache[reg]


def create_one(region="BD", stop_evt=None):
    if stop_evt and stop_evt.is_set():
        return None
    reg = str(region or DEFAULT_REGION).upper()
    vc = _get_cached_vc(reg)
    tag = threading.current_thread().name[-4:]
    guest = register_guest_only(reg, vc=vc, tag=f"P1-{tag}")
    if not guest or (stop_evt and stop_evt.is_set()):
        return None
    return verify_in_game(guest, region=reg, vc=vc, tag=f"V-{tag}")


def save_accounts(accounts):
    have_txt = set()
    if os.path.exists(TXT_PATH):
        try:
            with open(TXT_PATH, "r", encoding="utf-8") as f:
                for ln in f:
                    if ":" in ln:
                        have_txt.add(ln.strip().split(":", 1)[0])
        except Exception:
            pass
    with open(TXT_PATH, "a", encoding="utf-8") as f:
        for a in accounts:
            if str(a["uid"]) not in have_txt:
                f.write(f"{a['uid']}:{a['password']}\n")
                have_txt.add(str(a["uid"]))

    existing = []
    if os.path.exists(JSON_PATH):
        try:
            with open(JSON_PATH, "r", encoding="utf-8") as f:
                existing = json.load(f) or []
        except Exception:
            existing = []
    have_json = {str(a.get("uid")) for a in existing if isinstance(a, dict)}
    for a in accounts:
        if str(a["uid"]) not in have_json:
            existing.append(a)
            have_json.add(str(a["uid"]))
    tmp = JSON_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(existing, f, indent=2, ensure_ascii=False)
    os.replace(tmp, JSON_PATH)


def _select_server():
    print("\n ╭───────────────────────────────────────╮")
    print(" │  ⚡ JIHAD SERVER SELECTION (4 IDs) ⚡ │")
    print(" ├───────────────────────────────────────┤")
    print(" │  [1] Bangladesh (BD)                  │")
    print(" │  [2] India (IND)                      │")
    print(" ╰───────────────────────────────────────╯")
    while True:
        s_ch = input("Select Server (1/2): ").strip().upper()
        if s_ch in ("1", "BD"):
            return "BD"
        if s_ch in ("2", "IND", "IN"):
            return "IND"
        print("Invalid choice! Enter 1 (BD) or 2 (IND).")


def main():
    region = _select_server()
    print(f"\n{CYAN}[JIHAD Version Check] Checking live game version for {region}...{RESET}", flush=True)
    vc = check_version(region)
    src_tag = "LIVE" if vc["live"] else "FALLBACK"
    print(
        f" {GREEN}[JIHAD ✓] {region} ({src_tag}) │ {vc['release_version']} │ v{vc['client_version']}{RESET}",
        flush=True,
    )

    t0 = time.time()
    verified = []
    v_lock = threading.Lock()

    while len(verified) < TARGET_COUNT:
        needed = TARGET_COUNT - len(verified)
        guests = []
        g_lock = threading.Lock()
        g_stop = threading.Event()
        p1_workers = min(THREADS_COUNT, needed)

        def p1_worker(idx):
            tag = f"P1-{idx}"
            while not g_stop.is_set():
                g = register_guest_only(region, vc=vc, tag=tag)
                if g:
                    with g_lock:
                        if len(guests) >= needed:
                            g_stop.set()
                            return
                        guests.append(g)
                        if len(guests) >= needed:
                            g_stop.set()
                            return

        with ThreadPoolExecutor(max_workers=p1_workers) as ex:
            futs = [ex.submit(p1_worker, i + 1) for i in range(p1_workers)]
            for f in futs:
                f.result()

        guests = guests[:needed]

        def p2_worker(idx, guest):
            res = verify_in_game(guest, region=region, vc=vc, tag=f"V{idx}")
            if res:
                with v_lock:
                    if len(verified) >= TARGET_COUNT:
                        return
                    verified.append(res)
                    n = len(verified)
                    with _print_lock:
                        print(
                            f" {GREEN}[JIHAD ✓ {n}/{TARGET_COUNT}] {res['name']} │ "
                            f"UID {format_uid(res['uid'])} │ ID {format_uid(res['account_id'])}{RESET}",
                            flush=True,
                        )

        with ThreadPoolExecutor(max_workers=min(THREADS_COUNT, len(guests))) as ex:
            futs = [ex.submit(p2_worker, i + 1, g) for i, g in enumerate(guests)]
            for f in futs:
                f.result()

    verified = verified[:TARGET_COUNT]
    save_accounts(verified)
    print(f"\n{GREEN}JIHAD Done: {len(verified)}/{TARGET_COUNT} {region} accounts verified & saved in {time.time() - t0:.2f}s{RESET}", flush=True)


if __name__ == "__main__":
    main()
