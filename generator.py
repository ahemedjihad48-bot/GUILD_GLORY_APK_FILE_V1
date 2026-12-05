import hmac
import hashlib
import requests
import string
import random
import json
import time
import os
import uuid
import base64
import re
import threading
from datetime import datetime, timezone, timedelta
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, Optional, List, Any, Tuple

from Crypto.Cipher import AES
from Crypto.Util.Padding import pad
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
ACCOUNTS_FILE = os.path.join(CURRENT_DIR, "accounts.json")
DEVICES_FILE = os.path.join(CURRENT_DIR, "devices.json")

class Config:
    ACCOUNTS_FILE = ACCOUNTS_FILE
    API_HEX_KEY = "2ee44819e9b4598845141067b281621874d0d5d7af9d8f7e00c1e54715b7d1e3"
    API_SECRET_KEY = "2ee44819e9b4598845141067b281621874d0d5d7af9d8f7e00c1e54715b7d1e3"
    AES_KEY = bytes([89, 103, 38, 116, 99, 37, 68, 69, 117, 104, 54, 37, 90, 99, 94, 56])
    AES_IV = bytes([54, 111, 121, 90, 68, 114, 50, 50, 69, 51, 121, 99, 104, 106, 77, 37])
    CLIENT_SECRET = "2ee44819e9b4598845141067b281621874d0d5d7af9d8f7e00c1e54715b7d1e3"
    APP_ID = 100067
    RELEASE_VER = "OB55"
    GAME_VERSION = "1.134.14"
    UNITY_VERSION = "2018.4.12f1"
    API_BASE = "https://100067.connect.garena.com"
    MAJOR_BASE = "https://loginbp.ppmainecoonghj.com"
    REGION_LANG = {"BD": "bn", "IND": "hi", "SG": "en", "ID": "id", "PK": "ur"}
    ALIASES = {"BD": ["BD"], "IND": ["IND", "IN"]}
    BRAND = "JIHAD ZX"
    PASSWORD_PREFIX = "ZX_"
    NICK_PREFIX = "ZX"

SKILL_HOMER = 5506
AUTO_BIO = "[b][c][ff0055]⚡ [ffffff]JIHAD ZX [ffd700]BR GLORY [00ffcc]⚡ [ffffff]powered by zx"
CLAIM_AVATAR = bytes.fromhex("27 D2 78 C5 57 91 4A 29 99 12 90 FC 2D C8 F6 D2")
CHOOSE_PIC = bytes.fromhex("9B B7 A3 17 CD 23 52 54 FE D7 1E C2 EB A1 E7 18")

COOKIE_POOL = [
    "datadome=y23Z3X17pgkMHEt5zY8dqxC6BIf7WJMgC0RXNbqifHT7t9zajKe_hegFb1Ie9_7JixXpz7FRGVodOn~mWPk_NrqIIhUOXDYqKOahzoRQcyEy77GWEMcdA9_MqPJeM5qv",
    "datadome=oYpIhVco_RFvLHe_T9KFd5wuY0gcQuNfrlt4rHJY5QOkwv4TGt8gPMK32MbHuBdzJyfXnXlfzNZT_2tHr2kys8AMYT2~T71QP1S78_7Pdx4JLOXdSrflPT6cOX2vsyJh",
]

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

KEYSTREAM = bytes([
    0x30, 0x30, 0x30, 0x32, 0x30, 0x31, 0x37, 0x30, 0x30, 0x30, 0x30, 0x30, 0x32, 0x30, 0x31, 0x37,
    0x30, 0x30, 0x30, 0x30, 0x30, 0x32, 0x30, 0x31, 0x37, 0x30, 0x30, 0x30, 0x30, 0x30, 0x32, 0x30
])

_SUP = {'0': '⁰', '1': '¹', '2': '²', '3': '³', '4': '⁴',
        '5': '⁵', '6': '⁶', '7': '⁷', '8': '⁸', '9': '⁹'}

_save_lock = threading.Lock()
_vc_cache: Dict[str, Tuple[str, str, str, str]] = {}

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

def decode_varint(data: bytes, offset: int) -> Tuple[Optional[int], int]:
    result = 0
    shift = 0
    while offset < len(data):
        b = data[offset]
        offset += 1
        result |= (b & 0x7F) << shift
        if not (b & 0x80):
            return result, offset
        shift += 7
        if shift > 64:
            return None, offset
    return None, offset

def create_proto(fields: Dict[Any, Any]) -> bytes:
    buf = bytearray()
    for fn in sorted(int(k) for k in fields.keys()):
        v = fields[fn] if fn in fields else fields.get(str(fn))
        if v is None:
            continue
        if isinstance(v, bool):
            buf.extend(encode_varint((fn << 3) | 0))
            buf.extend(encode_varint(int(v)))
        elif isinstance(v, int):
            buf.extend(encode_varint((fn << 3) | 0))
            buf.extend(encode_varint(v))
        elif isinstance(v, str):
            enc = v.encode("utf-8")
            buf.extend(encode_varint((fn << 3) | 2))
            buf.extend(encode_varint(len(enc)))
            buf.extend(enc)
        elif isinstance(v, (bytes, bytearray)):
            buf.extend(encode_varint((fn << 3) | 2))
            buf.extend(encode_varint(len(v)))
            buf.extend(v)
        elif isinstance(v, dict):
            sub = create_proto(v)
            buf.extend(encode_varint((fn << 3) | 2))
            buf.extend(encode_varint(len(sub)))
            buf.extend(sub)
    return bytes(buf)

def encrypt_aes(raw: bytes) -> bytes:
    return AES.new(Config.AES_KEY, AES.MODE_CBC, Config.AES_IV).encrypt(pad(raw, AES.block_size))

def _extract_raw_fields(data: bytes) -> dict:
    result = {}
    offset = 0
    data_len = len(data)
    while offset < data_len:
        header, offset = decode_varint(data, offset)
        if header is None:
            break
        fn = header >> 3
        wt = header & 0x7
        if wt == 0:
            v, offset = decode_varint(data, offset)
            if v is not None:
                result[fn] = v
        elif wt == 2:
            length, offset = decode_varint(data, offset)
            if length is None or offset + length > data_len:
                break
            result[fn] = bytes(data[offset:offset + length])
            offset += length
        elif wt == 1:
            offset += 8
        elif wt == 5:
            offset += 4
        else:
            break
    return result

def _decode_pb(data: bytes) -> dict:
    result = {}
    offset = 0
    data_len = len(data)
    while offset < data_len:
        header, offset = decode_varint(data, offset)
        if header is None:
            break
        fn = header >> 3
        wt = header & 0x7
        if wt == 0:
            v, offset = decode_varint(data, offset)
            if v is not None:
                result[fn] = v
        elif wt == 2:
            length, offset = decode_varint(data, offset)
            if length is None or offset + length > data_len:
                break
            value = data[offset:offset + length]
            offset += length
            try:
                s = value.decode("utf-8")
                result[fn] = s if s else value.hex()
            except UnicodeDecodeError:
                nested = _decode_pb(value)
                result[fn] = nested if nested else value.hex()
        elif wt == 1:
            offset += 8
        elif wt == 5:
            offset += 4
        else:
            break
    return result

def _make_session() -> requests.Session:
    s = requests.Session()
    s.verify = False
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry
    r = Retry(total=0, connect=0, read=0, redirect=0, status=0, backoff_factor=0.0)
    ad = HTTPAdapter(max_retries=r, pool_connections=20, pool_maxsize=40)
    s.mount("https://", ad)
    s.mount("http://", ad)
    return s

def _check_version(region: str = "BD") -> Tuple[str, str, str, str]:
    reg = str(region or "BD").upper()
    if reg in _vc_cache:
        return _vc_cache[reg]
    lang = Config.REGION_LANG.get(reg, "bn")
    url = (
        f"https://version.ggwhitehawk.com/live/ver.php?version={Config.GAME_VERSION}&lang={lang}"
        f"&device=android&channel=android&appstore=googleplay&region={reg}"
        f"&whitelist_version=1.3.0&whitelist_sp_version=1.0.0"
    )
    try:
        r = requests.get(url, timeout=6, verify=False)
        if r.status_code == 200:
            j = r.json()
            su = (j.get("server_url") or "").strip().rstrip("/")
            if su:
                rel = j.get("latest_release_version") or Config.RELEASE_VER
                rv = j.get("remote_version") or Config.GAME_VERSION
                gops = [u.strip().rstrip("/") for u in j.get("gop_url", "").split(";") if u.strip()]
                gop1 = gops[0] if gops else Config.API_BASE
                _vc_cache[reg] = (rel, rv, su, gop1)
                return _vc_cache[reg]
    except Exception:
        pass
    _vc_cache[reg] = (Config.RELEASE_VER, Config.GAME_VERSION, Config.MAJOR_BASE, Config.API_BASE)
    return _vc_cache[reg]

def _random_ip(region: str = "BD") -> str:
    if str(region).upper() in ("IND", "IN"):
        a, b = random.choice([(27, 56), (27, 61), (49, 36), (106, 200), (157, 48), (223, 178)])
    else:
        a, b = random.choice([(42, 0), (59, 152), (103, 108), (103, 230), (118, 179), (27, 147)])
    return f"{a}.{b}.{random.randint(1, 254)}.{random.randint(2, 253)}"

def _random_ua(region: str = "BD", appv: str = Config.GAME_VERSION) -> str:
    if str(region).upper() in ("IND", "IN"):
        dev = random.choice(["SM-A155F", "SM-S918B", "OnePlus 11", "Xiaomi 13 Pro"])
        return f"GarenaMSDK/4.0.44({dev} ;Android 14;hi;IND;app {appv} 2019118525;)"
    return f"GarenaMSDK/4.0.44(HONOR LGN-LX2 ;Android 15;bn;BD;app {appv} 2019118525;)"

def build_login_and_data_payloads(
    access_token: str, open_id: str, platform: Any = 4, game_version: str = Config.GAME_VERSION,
    lang_code: str = "en", region: str = "BD", client_ip: Optional[str] = None,
    device_id: Optional[str] = None, device_profile: Optional[Dict[str, Any]] = None
) -> Tuple[bytes, bytes]:
    reg = str(region or "BD").upper()
    ts = datetime.now(timezone(timedelta(hours=6))).strftime("%Y-%m-%d %H:%M:%S")
    rand_ip = client_ip or _random_ip(reg)
    rand_ad_id = device_id or f"Google|{uuid.uuid4()}"
    core: Dict[int, Any] = {}
    if reg in ("IND", "IN"):
        core.update({
            3: ts, 4: "free fire", 5: 1, 7: game_version or "1.134.14",
            8: "Android OS 14 / API-34 (UP1A.231005.007/E156BXXS6AYD4)",
            9: "Handheld", 10: "airtel", 11: "CarrierDataNetwork",
            12: 2340, 13: 1080, 14: "295", 15: "ARM64 FP ASIMD AES | 2200 | 8",
            16: 5586, 17: "Mali-G57 MC2", 18: "OpenGL ES 3.2 v1.r38p1",
            19: rand_ad_id, 20: rand_ip, 21: "en", 22: str(open_id), 23: "4",
            24: "Handheld", 25: "samsung SM-A155F", 26: "IND", 29: str(access_token),
            30: 1, 41: "airtel", 42: "4G", 57: "7428b253defc164018c604a1ebbfebdf",
            60: 108009, 61: 3859, 62: 5023, 64: 3987, 65: 108009, 66: 3987, 67: 108009,
            70: 4, 73: 3,
            74: "/data/app/~~OlJmIW-Yzl-44x2WnJP4Nw==/com.garena.game.ffi-_eDk_pQQMiFk1YUeqwJBvQ==/lib/arm64",
            76: 3,
            77: "dd9d4c174e0472d34b7fd34bd5924bc9|/data/app/~~OlJmIW-Yzl-44x2WnJP4Nw==/com.garena.game.ffi-_eDk_pQQMiFk1YUeqwJBvQ==/base.apk",
            78: 3, 79: 2, 81: "64", 83: "2019121269", 85: 3, 86: "OpenGLES2",
            87: 8191, 88: 4, 90: "Coimbatore", 91: "TN", 92: 9570, 93: "android",
            94: "KqsHT54jON6bxITmlrRyOrXWBqKqZ4BoqPzT/mhtriAfRt2dt7gC8pnAJfj11alcEUA5sD8BshSYQhxXT9RFmU6YzcI1FKK4MwxJcF4+kvelPD1H",
            95: 111207, 96: '{"cur_rate":null,"support_etc2":false}', 97: 1, 99: "4", 100: "4",
            104: 11921, 105: 1,
            106: "https://dl-tata.freefireind.in/live/ABHotUpdates/|https://core-tata.freefireind.in/live/ABHotUpdates/|dff941d41e6e3a9e76f05ed71fdc8d87",
            107: "1.6168622e0868ddbd",
        })
    else:
        core.update({
            3: ts, 4: "free fire", 5: 1, 7: game_version or "1.132.21",
            8: "Android OS 15 / API-35 (HONORLGN-L42/9.0.0.226C636E10R2P2)",
            9: "Handheld", 10: "airtel", 11: "CarrierDataNetwork",
            12: 1610, 13: 720, 14: "272", 15: "ARM64 FP ASIMD AES | 5606 | 8",
            16: 7659, 17: "Adreno (TM) 610",
            18: "OpenGL ES 3.2 V@0615.98 (GIT@0c393b63cf, I94e2bd5684, 1746191168) (Date:05/02/25)",
            19: rand_ad_id, 20: rand_ip, 21: "en", 22: str(open_id), 23: "8",
            24: "Handheld", 25: "HONOR LGN-LX2", 26: "BD", 29: str(access_token),
            30: 1, 41: "airtel", 42: "2G", 57: "7428b253defc164018c604a1ebbfebdf",
            60: 105308, 61: 77339, 62: 2425, 64: 77467, 65: 105308, 66: 77467, 67: 105308,
            73: 2,
            74: "/data/app/~~vedwAbbHwtiShSYZg7WYSg==/com.dts.freefireth-wUl0d9zHDdl9ByuesHW2xQ==/lib/arm64",
            76: 1,
            77: "b8e0cd5e295eee42f5860d3c86e483dd|/data/app/~~vedwAbbHwtiShSYZg7WYSg==/com.dts.freefireth-wUl0d9zHDdl9ByuesHW2xQ==/base.apk",
            78: 3, 79: 2, 81: "64", 83: "2019121229", 85: 3, 86: "OpenGLES2",
            87: 4095, 88: 8, 90: "Dhaka", 91: "C", 92: 8275, 93: "android",
            94: "KqsHTykz1XBsfccARJSxYfdKw6dK6AInm/WiC1b9HlKGY07MKTY1Ox4IlqPSh0HL7zhh8rOXQaA5iQO8RQnaFYqWqVMogItwQCHAtpYtwIyhWJzQ",
            95: 111207, 96: '{"cur_rate":[60,90,120],"support_etc2":false}', 97: 1, 99: "4", 100: "4",
            102: bytes.fromhex("4a00124f025c0f0231"), 103: 1, 104: 44246, 105: 1,
            106: "https://dl-bs.ggpolarbear.com/live/ABHotUpdates/|https://core-bs.ggpolarbear.com/live/ABHotUpdates/|ac2c27398b1d5d95a4b6b6e04fa94066",
            107: "1.7808b26c4b1c200c",
        })
    enc = encrypt_aes(create_proto(core))
    return enc, enc

def _extract_major_login(ml_resp: bytes) -> Optional[dict]:
    if not ml_resp or len(ml_resp) <= 32:
        return None
    cands = [ml_resp[64:], ml_resp] if (len(ml_resp) > 64 and ml_resp[0] != 0x0a) else [ml_resp, ml_resp[64:]]
    for cand in cands:
        if not cand:
            continue
        rf = _extract_raw_fields(cand)
        jb = rf.get(8)
        if isinstance(jb, bytes) and len(jb) > 50:
            ub = rf.get(10)
            ak = rf.get(22)
            iv = rf.get(23)
            st = rf.get(21)
            return {
                "account_id": rf.get(1) if isinstance(rf.get(1), int) else None,
                "jwt": jb.decode("utf-8", "ignore"),
                "url": ub.decode("utf-8", "ignore") if isinstance(ub, bytes) else None,
                "aes_ak": bytes(ak).hex() if isinstance(ak, (bytes, bytearray)) and len(ak) == 16 else "",
                "iv_i": bytes(iv).hex() if isinstance(iv, (bytes, bytearray)) and len(iv) == 16 else "",
                "server_time": int(st) if isinstance(st, int) else int(time.time()),
            }
    return None

def _client_headers(jwt: str, surl: str, rel_ver: str) -> dict:
    host = surl.replace("https://", "").replace("http://", "").split("/")[0]
    return {
        "authorization": f"Bearer {jwt}",
        "x-ga": "v1 1",
        "content-type": "application/x-www-form-urlencoded",
        "accept-encoding": "deflate, gzip",
        "releaseversion": str(rel_ver),
        "user-agent": "UnityPlayer/2022.3.47f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
        "accept": "*/*",
        "x-unity-version": "2022.3.47f1",
        "host": host,
    }

def _activate_profile(session: requests.Session, jwt: str, surl: str, rel_ver: str) -> Tuple[bool, bool, bool]:
    hdrs = _client_headers(jwt, surl, rel_ver)
    h_ok = bn_ok = b_ok = False
    try:
        r1 = session.post(f"{surl}/GiveAccountNewbieRoles", headers=hdrs, data=encrypt_aes(create_proto({1: 1})), timeout=8, verify=False)
        homer_fields = {
            1: {1: 102000037},
            2: {1: 102000037, 2: 50462976, 3: 414929892933512066, 4: 0},
            6: {1: {1: 1, 2: 102000037, 3: {1: 3, 2: SKILL_HOMER}, 6: "PRESET 1", 7: 1}},
            11: 1,
        }
        r2 = session.post(f"{surl}/SelectPresetLoadout", headers=hdrs, data=encrypt_aes(create_proto(homer_fields)), timeout=8, verify=False)
        h_ok = (r1.status_code == 200 and r2.status_code == 200)

        rb1 = session.post(f"{surl}/ClaimAvatarProficiencyAward", headers=hdrs, data=CLAIM_AVATAR, timeout=8, verify=False)
        rb2 = session.post(f"{surl}/ChooseHeadPic", headers=hdrs, data=CHOOSE_PIC, timeout=8, verify=False)
        bn_ok = (rb1.status_code == 200 and rb2.status_code == 200)

        bh = dict(hdrs)
        bh["user-agent"] = "UnityPlayer/2018.4.12f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)"
        bh["x-unity-version"] = "2018.4.12f1"
        bh["x-ga-sv"] = str(int(time.time()))
        rbio = session.post(f"{surl}/UpdateSocialBasicInfo", headers=bh, data=encrypt_aes(create_proto({2: 17, 8: AUTO_BIO, 9: 1})), timeout=8, verify=False)
        b_ok = (rbio.status_code == 200)
    except Exception:
        pass
    return h_ok, bn_ok, b_ok

def _save_account_record(record: dict, dev_entry: dict, uid: str, open_id: str, output_filename: Optional[str] = None) -> None:
    target_file = output_filename or Config.ACCOUNTS_FILE
    with _save_lock:
        existing = []
        if os.path.exists(target_file):
            try:
                with open(target_file, "r", encoding="utf-8") as f:
                    d = json.load(f)
                    if isinstance(d, list):
                        existing = d
            except Exception:
                existing = []
        if not any(str(a.get("uid")) == str(uid) for a in existing):
            existing.append(record)
            tmp = target_file + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(existing, f, indent=2, ensure_ascii=False)
            os.replace(tmp, target_file)

        devs = {}
        if os.path.exists(DEVICES_FILE):
            try:
                with open(DEVICES_FILE, "r", encoding="utf-8") as f:
                    d = json.load(f)
                    if isinstance(d, dict):
                        devs = d
            except Exception:
                devs = {}
        devs[str(uid)] = dev_entry
        devs[str(open_id)] = dev_entry
        tmp_d = DEVICES_FILE + ".tmp"
        with open(tmp_d, "w", encoding="utf-8") as f:
            json.dump(devs, f, indent=2)
        os.replace(tmp_d, DEVICES_FILE)

class AccountGenerator:
    @classmethod
    def create_one(
        cls,
        region: str = "BD",
        prefix: str = "ZX",
        session: Optional[requests.Session] = None,
        custom_password: Optional[str] = None,
        output_filename: Optional[str] = None,
        active_mode: bool = True,
    ) -> Optional[Dict[str, Any]]:
        reg = str(region or "BD").upper()
        lang_reg = Config.REGION_LANG.get(reg, "bn")
        aliases = Config.ALIASES.get(reg, [reg])
        rel_ver, remote_v, major_base, api_base = _check_version(reg)
        client_ver = remote_v or Config.GAME_VERSION
        sess = session or _make_session()
        own_session = session is None

        try:
            digits = "".join(random.choice(string.digits) for _ in range(6))
            clean_pfx = (prefix or "ZX").strip().rstrip("_")
            name = f"{clean_pfx}{''.join(_SUP[c] for c in digits)}"
            password = custom_password or f"ZX_ENGINE_{''.join(random.choice(string.ascii_letters + string.digits) for _ in range(8))}"
            ua = _random_ua(reg, client_ver)
            dev_id = f"02-{uuid.uuid4()}"

            reg_payload = '{"app_id":100067,"client_type":2,"password":"%s","source":2}' % password
            api_host = api_base.replace("https://", "").replace("http://", "").split("/")[0]
            rh = {
                "Connection": "Keep-Alive",
                "Accept": "application/json",
                "Accept-Encoding": "gzip",
                "Content-Type": "application/json; charset=utf-8",
                "Host": api_host,
                "User-Agent": ua,
                "Cookie": random.choice(COOKIE_POOL),
                "Authorization": f"Signature {hmac.new(Config.API_SECRET_KEY.encode(), reg_payload.encode(), hashlib.sha256).hexdigest()}",
            }
            r = sess.post(f"{api_base}/api/v2/oauth/guest:register", headers=rh, data=reg_payload, timeout=10, verify=False)
            if r.status_code != 200:
                return None
            j = r.json()
            if j.get("code") != 0:
                return None
            uid = j["data"]["uid"]

            tok_payload = (
                '{"client_id":100067,"client_secret":"%s","client_type":2,'
                '"device_id":"%s","password":"%s","response_type":"token","uid":%s}'
            ) % (Config.CLIENT_SECRET, dev_id, password, uid)
            th = dict(rh)
            th["Authorization"] = f"Signature {hmac.new(Config.API_SECRET_KEY.encode(), tok_payload.encode(), hashlib.sha256).hexdigest()}"
            r = sess.post(f"{api_base}/api/v2/oauth/guest/token:grant", headers=th, data=tok_payload, timeout=10, verify=False)
            if r.status_code != 200:
                return None
            j = r.json()
            if j.get("code") != 0:
                return None
            access_token = j["data"]["access_token"]
            open_id = j["data"]["open_id"]

            f14 = bytes(ord(c) ^ KEYSTREAM[i % 32] for i, c in enumerate(open_id))
            mreg_proto = create_proto({
                1: name, 2: access_token, 3: open_id, 5: 102000007, 6: 4, 7: 1,
                13: 1, 14: f14, 15: lang_reg, 16: 1, 22: FIELD_22,
            })
            mh = {
                "User-Agent": f"UnityPlayer/{Config.UNITY_VERSION} (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
                "Accept-Encoding": "deflate, gzip",
                "X-GA-SV": str(int(time.time())),
                "Authorization": f"Bearer {access_token}",
                "X-GA": "v1 1",
                "ReleaseVersion": str(rel_ver),
                "Content-Type": "application/octet-stream",
                "X-Unity-Version": Config.UNITY_VERSION,
            }
            r = sess.post(f"{major_base}/MajorRegister", headers=mh, data=encrypt_aes(mreg_proto), timeout=10, verify=False)
            if r.status_code != 200:
                return None

            used_ip = _random_ip(reg)
            enc_login, _ = build_login_and_data_payloads(
                access_token, open_id, 4, client_ver, lang_reg, reg, client_ip=used_ip
            )
            r = sess.post(f"{major_base}/MajorLogin", headers=mh, data=enc_login, timeout=10, verify=False)
            if r.status_code != 200:
                return None

            parsed = _extract_major_login(r.content)
            if parsed and parsed.get("jwt"):
                token = parsed["jwt"]
                surl = parsed.get("url")
                acc_id = parsed.get("account_id")
                aes_ak_hex = parsed.get("aes_ak", "")
                iv_i_hex = parsed.get("iv_i", "")
                server_ts = parsed.get("server_time") or int(time.time())
            else:
                m = re.search(rb"eyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+", r.content)
                if not m:
                    return None
                token = m.group(0).decode("utf-8", errors="ignore")
                surl = None
                acc_id = None
                aes_ak_hex = ""
                iv_i_hex = ""
                server_ts = int(time.time())

            if not surl:
                chosen = None
                ch_hdr = dict(mh)
                ch_hdr["Authorization"] = f"Bearer {token}"
                for reg_try in aliases:
                    cr_enc = encrypt_aes(create_proto({1: reg_try}))
                    cr = sess.post(f"{major_base}/ChooseRegion", headers=ch_hdr, data=cr_enc, timeout=10, verify=False)
                    if cr.status_code == 200:
                        chosen = reg_try
                        break
                if not chosen:
                    return None
                time.sleep(0.15)
                r2 = sess.post(f"{major_base}/MajorLogin", headers=mh, data=enc_login, timeout=10, verify=False)
                p2 = _extract_major_login(r2.content) if r2.status_code == 200 else None
                if p2 and p2.get("url"):
                    token = p2.get("jwt") or token
                    surl = p2["url"]
                    acc_id = p2.get("account_id") or acc_id
                    aes_ak_hex = p2.get("aes_ak") or aes_ak_hex
                    iv_i_hex = p2.get("iv_i") or iv_i_hex
                    server_ts = p2.get("server_time") or server_ts
                else:
                    return None

            if not surl or "login" in surl.lower():
                surl = "https://client.ind.freefiremobile.com" if reg == "IND" else "https://clientbp.ppmainecoonghj.com"
            if not surl.startswith(("http://", "https://")):
                surl = "https://" + surl
            surl = surl.rstrip("/")

            gld_hdr = dict(mh)
            gld_hdr["Authorization"] = f"Bearer {token}"
            gr = sess.post(f"{surl}/GetLoginData", headers=gld_hdr, data=enc_login, timeout=10, verify=False)
            if gr.status_code != 200 or not gr.content:
                return None

            ld = None
            for off in [0, 64, 48, 32, 80, 16, 128, 8, 96]:
                if off >= len(gr.content):
                    continue
                c = _decode_pb(gr.content[off:])
                if c and len(c) >= 3:
                    ld = c
                    break
            if not ld:
                return None

            level = int(ld.get(6, 1) or 1)
            exp = int(ld.get(7, 0) or 0)
            acc_id = acc_id or ld.get(1) or ld.get(5)
            if not acc_id:
                try:
                    pb_part = token.split(".")[1]
                    dj = json.loads(base64.urlsafe_b64decode(pb_part + "=" * (-len(pb_part) % 4)))
                    acc_id = dj.get("account_id") or dj.get("external_id") or dj.get("uid")
                except Exception:
                    acc_id = None
            if not acc_id:
                return None

            func_addrs = ld.get(14) if isinstance(ld.get(14), str) and ":" in str(ld.get(14)) else "202.81.106.94:39699"
            info_addrs = ld.get(32) if isinstance(ld.get(32), str) and ":" in str(ld.get(32)) else "202.81.106.13:39801"

            if active_mode:
                homer_ok, banner_ok, bio_ok = _activate_profile(sess, token, surl, rel_ver)
                if not (homer_ok or banner_ok or bio_ok):
                    return None

            record = {
                "uid": str(uid),
                "password": password,
                "account_id": str(acc_id),
                "name": name,
                "region": reg,
                "level": level,
                "exp": exp,
                "ip": used_ip,
                "device_id": dev_id,
                "jwt_token": token,
                "open_id": open_id,
                "access_token": access_token,
                "server_url": surl,
                "server_time": server_ts,
                "aes_ak": aes_ak_hex,
                "iv_i": iv_i_hex,
                "functional_addrs": func_addrs,
                "informational_addrs": info_addrs,
                "activation": bool(active_mode),
                "activated": bool(active_mode),
                "status": "ACTIVE" if active_mode else "NON-ACTIVE",
                "date_created": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }
            dev_entry = {
                "unique_device_id": f"Google|{uuid.uuid4()}",
                "client_ip": used_ip,
                "brand": "HONOR" if reg != "IND" else "samsung",
                "model": "HONOR LGN-LX2" if reg != "IND" else "samsung SM-A155F",
                "gpu_renderer": "Adreno (TM) 610" if reg != "IND" else "Mali-G57 MC2",
                "system_software": "Android OS 15 / API-35" if reg != "IND" else "Android OS 14 / API-34",
            }
            _save_account_record(record, dev_entry, str(uid), open_id, output_filename=output_filename)
            return record
        except Exception:
            return None
        finally:
            if own_session:
                sess.close()

    @classmethod
    def generate_batch(
        cls,
        count: int = 4,
        region: str = "BD",
        prefix: str = "ZX",
        active_mode: bool = True,
        callback=None,
    ) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        stop_evt = threading.Event()
        lock = threading.Lock()
        if callback:
            callback(f"Initializing JIHAD ZX Guest Generation ({count} accounts, Region: {region})...")

        def _worker():
            while not stop_evt.is_set():
                with lock:
                    if len(results) >= count:
                        stop_evt.set()
                        return
                acc = cls.create_one(region=region, prefix=prefix, active_mode=active_mode)
                if acc:
                    with lock:
                        if len(results) >= count:
                            stop_evt.set()
                            return
                        results.append(acc)
                        n = len(results)
                        if callback:
                            callback(f"[{n}/{count}] Created: {acc.get('name')} | UID: {acc.get('uid')} | Lv.{acc.get('level')}")
                        if n >= count:
                            stop_evt.set()
                            return
                else:
                    time.sleep(0.05)

        workers = min(8, max(1, count * 2))
        with ThreadPoolExecutor(max_workers=workers) as ex:
            futs = [ex.submit(_worker) for _ in range(workers)]
            for f in futs:
                f.result()

        if callback:
            callback(f"Generated {len(results)}/{count} JIHAD ZX accounts successfully.")
        return results

if __name__ == "__main__":
    print("JIHAD ZX BR RANK GLORY — GUEST ACCOUNT GENERATOR")
    res = AccountGenerator.generate_batch(count=4, region="BD", prefix="ZX", callback=print)
    print(f"Completed: {len(res)} accounts.")
