import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.error
import urllib.request
import webbrowser
import zipfile
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

APP_TITLE = "Night City Mod Manager"
APP_VERSION = "2.0"
BASE_DIR = Path(__file__).resolve().parent
LIBRARY_DIR = BASE_DIR / "library"
BACKUP_DIR = BASE_DIR / "backups"
STATE_FILE = BASE_DIR / "state.json"
LEGACY_MODS = BASE_DIR / "mods.json"
LEGACY_ENV = BASE_DIR / "env.json"
CRASH_LOG = BASE_DIR / "crash.log"
USER_AGENT = "NightCityModManager/2.0"

MOD_ROOTS = {"archive", "bin", "engine", "mods", "r6", "red4ext", "tools", "dex"}

ANCHOR_DIRS = {
    "archive/pc/mod",
    "bin/x64/plugins/cyber_engine_tweaks/mods",
    "engine/config/platform/pc",
    "mods",
    "r6/cache",
    "r6/config",
    "r6/scripts",
    "r6/tweaks",
    "red4ext/plugins",
    "tools",
}

CATALOG = {
    "1511": {"name": "redscript", "kind": "framework", "core": True, "order": 10, "requires": {}},
    "2380": {"name": "RED4ext", "kind": "framework", "core": True, "order": 20, "requires": {}},
    "107": {"name": "Cyber Engine Tweaks", "kind": "framework", "core": True, "order": 30, "requires": {}},
    "4198": {"name": "ArchiveXL", "kind": "framework", "core": True, "order": 40, "requires": {"2380": "1.25"}},
    "4197": {"name": "TweakXL", "kind": "framework", "core": True, "order": 50, "requires": {"2380": "1.25", "1511": "0.5.0"}},
    "7780": {"name": "Codeware", "kind": "framework", "core": True, "order": 60, "requires": {"2380": "1.25", "1511": "0.5.0"}},
    "4885": {"name": "Mod Settings", "kind": "framework", "core": True, "order": 70,
             "requires": {"2380": "1.31.0", "4198": "1.28.0", "1511": "0.5.32"}},
    "3518": {"name": "Native Settings UI", "kind": "framework", "core": True, "order": 80, "requires": {"107": "1.24"}},
    "4575": {"name": "Input Loader", "kind": "framework", "core": True, "order": 90, "requires": {"2380": "1.25"}},
    "10038": {"name": "BrowserExtensionFramework", "kind": "framework", "core": True, "order": 100,
              "requires": {"1511": "0.5.0", "4885": "0.2.0"}},
    "6945": {"name": "Equipment-EX", "kind": "mod", "core": True, "order": 110,
             "requires": {"4198": "1.28.10", "4197": "1.12.2", "7780": "1.21.4",
                          "2380": "1.31.0", "1511": "0.5.32"}},
    "2557": {"name": "Always First Equip", "kind": "mod", "core": False, "order": 120,
             "requires": {"4198": "1.19", "1511": "0.5.0"}},
    "2675": {"name": "", "kind": "mod", "core": False, "order": 130, "requires": {"107": "1.24"}},
    "3783": {"name": "UV Framework", "kind": "framework", "core": False, "order": 140, "requires": {"4198": "1.19"}},
    "14783": {"name": "RenderPlaneFix", "kind": "utility", "core": True, "order": 150, "requires": {"107": "1.24"}},
}

BASE_MIN = {
    "1511": "0.5.0", "2380": "1.25", "107": "1.24", "4198": "1.19", "4197": "1.10",
    "7780": "1.13", "4885": "0.2.0", "3518": "1.90", "4575": "0.2", "10038": "0.9",
}

BG = "#0e1014"
SIDEBAR_BG = "#12151b"
PANEL = "#161a21"
CARD = "#1a1f27"
ROW_HOVER = "#1e242d"
ROW_SELECTED = "#242b36"
BORDER = "#272d38"
TEXT = "#e9ecf1"
MUTED = "#8d95a5"
DIM = "#5c6474"
ACCENT = "#f5c451"
ACCENT_HOVER = "#ffd670"
ACCENT_TEXT = "#191203"
SUCCESS = "#59c98d"
SUCCESS_BG = "#17301f"
ERROR = "#f06a63"
ERROR_BG = "#311a1c"
INFO = "#7aa2f7"
INFO_BG = "#1a2438"
WARNING = "#e8b64c"
WARNING_BG = "#332a16"
MUTED_BG = "#20242c"

FONT = "Segoe UI" if os.name == "nt" else "DejaVu Sans"
MONO = "Consolas" if os.name == "nt" else "DejaVu Sans Mono"

LOGO_PNG = (
    "iVBORw0KGgoAAAANSUhEUgAAACYAAAAmCAYAAACoPemuAAAGgUlEQVR4nLWYX4xbRxXGf2fu9d+119lNSJuEJrSoUpvyACoKSLRq"
    "VKAPCPHmUAqKSoCGUrUIqSiiEb01fSAlDxShAJEqAYpAav1IJfoC2vSFlpYiEYgqpJSIQP7tbrb2rtf2vXfm8OC9ju31er2b8F1d"
    "aTwz/s43Z+acmbkwAuVy2SuXX/FG9dkMOrzlkbwyvFpFFUREAR47eTLVPntxohBnvPomxUwCvp+ze/fmG4cPH4669juGdF1hQRCY"
    "SqXiAB795tEH2+3Gw+12e18YtXeA+qsYxkTHkFg/lbmSzWbeymSzr/z6Z8deG7Q5VFjS4eFDT+wU0j+u194/sLRYZ7mxhLXxJiX1"
    "w/N8cvkJipMlCpOTvyPNUy+f/Mn5QXFdYaoqIqKHvnV0z+JS7fdzV6/ePT972SE4YzwjImtM+8agquqcdapqprdtNx+4dce5XKHw"
    "uVMnjv2zV1xiTIIgkHPnlnJtCf945fJ/9l2bm43SmXQKBWWzEzgcgoBAGEVRqTSV2rlr9z/y01vv+9WLz9UEQEQNQLlcNpVKxbkM"
    "T9VqC/vmZ2ejdDqTck5RVVSBDbyj+quCquKckvZTqfcXrkULC/P3RI2lIyKi5QMHTOIxAfTLTz452ZgLz/z7/Hu32ThSETGb8oas"
    "CBsfThC57UN3zG+95fa9v/zp0VlATBAEAuDFk59sLi/vjtpNjDFmQy5amWrPKFEsWAcy5n9ExERxqO1Wa1scL+4HeOCBwDMzYADi"
    "sHFPHIWqqO34eyzebtn3HPVlj53TIVOFmNhKZwGP5OjMraAuDNvabi5/JHGjYaZTiK3bYp0TdNyxXp8y31Pmaj4f/3CDl544TzFj"
    "ia306l7zdQqoYJ0VdW4qEeYnBRmSfUeh21lgtu7z+XtrvHDoAhmFVmQQGT+Wk37CdQ3+8G69flkbRjoiDn16ju9/8SJYYanpYcz4"
    "HP3SrmO1sDE5RSC0wnQh4rtfuAKxYJ3gGe3yyEo/51iJ/RG6BtoM+0cLGIkV48tt0xWb1HtGCWNhqWk69RvM0QO5SnHomM+KAhQz"
    "sFkJykLDp5SPqTxykVu2hLRjQEax9SvfVBIF8IzDKdgBTwgQOeGhj9V4+ch7fOn+a9gkdWwA/WtsWE4YKgrqDY9C1lHIaCfkE1FW"
    "KOVijh/8L9NTMfUFfzX34EiG1A+JyvWxsOTxmY/WeeaRS7x9pkC9adg6CWo77UYgbAsaCp63uQNAn7BhqyhBMhVW4ZkDl/jGZ+ch"
    "7fjbuxOrSJVOICTBsDZrf3vv8XB8j0lnmrYWYg7ev4ANDZKcJP4P6F/84xxpnLDYNCBg1gqdQbHj7nE9GPDYOKu/k7ycA3Edjznt"
    "/HaObiD01vVzrzWS/jZ/dfOwrNLT7nvk80JqQiAtpLOGXN5gCoKxQs4TxJduXd4ziDd6uMPqN5QuRBU3V+edv7TIZxUv5fjXuw28"
    "epur0xHOCc220LxU46/vtJgqxbSaQlhrIaZI9zg1hrKxF79ah5fNslh+lK+nsxA7sILc1TGmkXQZvYPK4xZoKeSy+PeewX/9T2gu"
    "B+pG2lklTFVlTZeJdAhTHjz4KVKlIsRxz+a42gEpAGehOImGy/CH1yGfY22XdbfefmHGeFGycazyrCrieWhjGb767fVPHoMVRtDC"
    "BGLtmokfQES7l9eusFTav+ilfFR7UkgPiyYM4nXKm8CqnJckYKfip1L4vnehO5bTFRxAzsu8lU5nYmOMSc7ifepuNJP28fVwqiKC"
    "yaSzmk5PvAmwfftZNVBxQRCYkyee/3txsnS6UCwRR5HtP0QNkm7m7eVJyoK1sZ0oFilMlt7es93/s6pKtVq1BuDs2bMiiGYnis9v"
    "37FLEUG1M5R1Dhobd1yXTwBVa53eumu3ZAr5H1QqlfjAyoXXAFSrVRsEgTn18x+entoy9eztd97t2Sh2cdS5hAmC3qQ3eayNbRhG"
    "7o477/JLU1tf+O0vjr8aBIGpVqs2kd1FuVz2qtWq/cpjTwcL8/PPXb54gaXFGs6pNRu8Ra3pMVVBxCsUiuz44B62TG370W9eOn5k"
    "za89CZIOBx9/+qFWK/5efWH+vlaz6UdRyA1PqoKfSpPN5ezk1PQb2Yn8sVMnjr268qWJXgNDA79X/de+E+xrNRqfCMNoj3Ga1hsJ"
    "T5E4lUlfmMgV3zz54rNviIgO+2g3Eut9I70ZGGVj3VQZBIGZmVm55s3cHEH79+PW89L/ALmUxeUZRA8iAAAAAElFTkSuQmCC"
)



def version_key(value):
    """Sortable representation of a version string, e.g. 1.28.12 -> [(1,1),(1,28),(1,12)]."""
    parts = []
    for token in re.findall(r"\d+|[a-z]+", str(value or "").lower()):
        if token.isdigit():
            parts.append((1, int(token), ""))
        else:
            parts.append((0, 0, token))
    return parts


def version_gt(left, right):
    if not left or not right:
        return False
    return version_key(left) > version_key(right)


def version_lt(left, right):
    if not left or not right:
        return False
    return version_key(left) < version_key(right)


def normalize_version(value):
    if value is None:
        return None
    text = str(value).strip().lower().lstrip("v")
    if not text:
        return None
    text = text.replace("_", ".").replace("-", ".")
    text = re.sub(r"\.{2,}", ".", text).strip(".")
    return text or None


def normalize_game_version(value):
    text = str(value or "").strip().lower().lstrip("v")
    try:
        number = float(text)
    except ValueError:
        return text
    return ("%.2f" % number).rstrip("0").rstrip(".")


def strip_archive_ext(name):
    return re.sub(r"\.(zip|7z|rar|tar|gz)$", "", str(name or ""), flags=re.IGNORECASE)


def download_stem(name):
    """Normalised archive name, ignoring browser copy suffixes like ' (1)'."""
    stem = strip_archive_ext(Path(str(name)).name).lower()
    stem = re.sub(r"\s*\(\d+\)\s*$", "", stem)
    return re.sub(r"\s+", " ", stem).strip()


def slugify(text):
    slug = re.sub(r"[^a-z0-9]+", "-", str(text or "").lower()).strip("-")
    return slug[:60] or "mod"


def normalize_rel(relative):
    return str(relative).replace("\\", "/").lstrip("./").lower()


def parse_upload_date(year, month, day):
    try:
        return int(datetime(int(year), int(month), int(day)).timestamp())
    except (TypeError, ValueError):
        return None


def parse_download_name(filename):
    """Extract Nexus id, version, upload time and game version tags from a download name."""
    stem = strip_archive_ext(Path(str(filename)).name)
    game_versions = []
    for match in re.finditer(r"(?:game version|for)\s+(\d+(?:\.\d+)+)", stem, re.IGNORECASE):
        version = normalize_game_version(match.group(1))
        if version and version not in game_versions:
            game_versions.append(version)

    meta = {"nexus_id": None, "version": None, "updated": None, "game_versions": game_versions}

    match = re.search(
        r"(?:^|[\s_])(\d{3,7})\s+([vV]?[0-9][0-9A-Za-z.\-]*)\s+(\d{4})-(\d{2})-(\d{2})T",
        stem,
    )
    if match:
        meta["nexus_id"] = match.group(1)
        meta["version"] = normalize_version(match.group(2))
        meta["updated"] = parse_upload_date(match.group(3), match.group(4), match.group(5))
        return meta

    match = re.search(r"\((\d{3,7})\)(?:-([0-9][0-9A-Za-z.\-]*?))?-(\d{9,11})(?!\d)", stem)
    if not match:
        match = re.search(r"-(\d{3,7})-([0-9][0-9A-Za-z.\-]*?)-(\d{9,11})(?!\d)", stem)
    if match:
        meta["nexus_id"] = match.group(1)
        meta["version"] = normalize_version(match.group(2))
        try:
            meta["updated"] = int(match.group(3))
        except (TypeError, ValueError):
            meta["updated"] = None
        return meta

    match = re.search(r"\((\d{3,7})\)", stem)
    if match:
        meta["nexus_id"] = match.group(1)

    match = re.search(r"(?<![\w.])v?(\d+(?:\.\d+){1,3}[a-z]?)\s*$", stem, re.IGNORECASE)
    if match:
        meta["version"] = normalize_version(match.group(1))

    return meta


def clean_mod_name(filename, meta):
    """Readable mod name from a download file name (without id, version or date)."""
    name = strip_archive_ext(Path(str(filename)).name)
    nexus_id = meta.get("nexus_id")
    if nexus_id:
        for pattern in (f" {nexus_id} ", f"-{nexus_id}-", f"_{nexus_id}_", f"-{nexus_id}", f" ({nexus_id})"):
            index = name.find(pattern)
            if index > 0:
                name = name[:index]
                break
    name = re.sub(r"^\s*\d+\.\s+", "", name)
    name = re.sub(r"\s*[-\u2013\u2014]?\s*(?:game version|for)\s+\d+(?:\.\d+)+.*$", "", name, flags=re.IGNORECASE)
    name = re.sub(r"\s+v?\d+(?:\.\d+)+(?:[a-z])?\s*$", "", name, flags=re.IGNORECASE)
    name = re.sub(r"[_]+", " ", name)
    name = re.sub(r"\s{2,}", " ", name).strip(" -\u2013\u2014_.:")
    return name or f"Mod {nexus_id or ''}".strip()


def display_name_for(filename, meta):
    catalog_name = CATALOG.get(str(meta.get("nexus_id") or ""), {}).get("name")
    return catalog_name or clean_mod_name(filename, meta)


def archive_relpath(name):
    """Game-relative path of a zip entry, ignoring wrapper folders before a known game folder."""
    raw = str(name).replace("\\", "/")
    parts = [part for part in raw.split("/") if part not in ("", ".")]
    if not parts or any(part == ".." for part in parts):
        return None
    lowered = [part.lower() for part in parts]
    for index, part in enumerate(lowered):
        if part in MOD_ROOTS:
            return "/".join(parts[index:])
    return None


def is_junk_path(relative):
    lowered = relative.lower()
    return (
        "__macosx" in lowered
        or lowered.endswith(".ds_store")
        or lowered.endswith("thumbs.db")
        or lowered.endswith(".ncm_tmp")
    )


def is_game_dir(path):
    try:
        folder = Path(path)
        return folder.is_dir() and (
            (folder / "bin" / "x64").is_dir()
            or (folder / "archive" / "pc" / "content").is_dir()
            or (folder / "archive" / "pc").is_dir()
        )
    except OSError:
        return False


def safe_game_path(game, relative):
    """Absolute path inside the game folder, or None when the path is unsafe."""
    if not game or not relative:
        return None
    text = str(relative).replace("\\", "/").lstrip("/")
    if re.match(r"^[A-Za-z]:", text):
        return None
    parts = [part for part in text.split("/") if part not in ("", ".")]
    if not parts or ".." in parts:
        return None
    try:
        root = Path(game).resolve()
        target = (root / Path(*parts)).resolve()
        if os.path.commonpath([str(root), str(target)]) != str(root):
            return None
        return target
    except (OSError, ValueError):
        return None


def remove_empty_parents(game, relative):
    """Remove empty folders left behind by a removed mod file."""
    target = safe_game_path(game, relative)
    if target is None:
        return
    try:
        root = Path(game).resolve()
    except OSError:
        return
    current = target.parent
    while True:
        try:
            current = current.resolve()
        except OSError:
            return
        if current == root or root not in current.parents:
            break
        try:
            relative_dir = current.relative_to(root).as_posix().lower()
        except ValueError:
            break
        if relative_dir in ANCHOR_DIRS:
            break
        try:
            if not current.is_dir() or any(current.iterdir()):
                break
            os.rmdir(current)
        except OSError:
            break
        current = current.parent


def human_date(timestamp):
    if not timestamp:
        return "Unknown"
    try:
        return datetime.fromtimestamp(int(timestamp)).strftime("%b %d, %Y")
    except (ValueError, OSError, OverflowError):
        return "Unknown"


def human_age(timestamp):
    if not timestamp:
        return ""
    try:
        days = max(0, (time.time() - int(timestamp)) // 86400)
    except (TypeError, ValueError):
        return ""
    if days <= 0:
        return "today"
    if days == 1:
        return "yesterday"
    if days < 30:
        return f"{int(days)} days ago"
    if days < 365:
        return f"{int(days // 30)} mo ago"
    return f"{int(days // 365)} yr ago"


def open_path(path):
    try:
        if os.name == "nt":
            os.startfile(str(path))
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)])
    except Exception:
        pass


def detect_requirements(files, own_id=None):
    """Guess required frameworks from the files a mod installs."""
    found = set()
    for raw in files:
        path = normalize_rel(raw)
        name = path.rsplit("/", 1)[-1]
        if name.endswith(".reds"):
            found.add("1511")
        if name.endswith(".xl") or name.endswith(".archive.xl"):
            found.add("4198")
        if path.startswith("r6/tweaks/") or name.endswith(".tweak"):
            found.add("4197")
        if path.startswith("bin/x64/plugins/cyber_engine_tweaks/"):
            found.add("107")
        if path.startswith("red4ext/plugins/") or name.endswith(".red4ext"):
            found.add("2380")
    own = str(own_id or "")
    if own:
        found.discard(own)
    return found



class ManagerError(Exception):
    pass


class ModManager:
    def __init__(self, base_dir=None):
        self.base = Path(base_dir) if base_dir else BASE_DIR
        self.library = self.base / "library"
        self.backups = self.base / "backups"
        self.state_file = self.base / "state.json"
        self.lock = threading.RLock()
        self.notes = []
        self.library.mkdir(parents=True, exist_ok=True)
        self.backups.mkdir(parents=True, exist_ok=True)
        self.state = self._load()

    @staticmethod
    def _fresh_state():
        now = int(time.time())
        return {
            "version": 2,
            "game_path": "",
            "archives_path": "",
            "game_version": "2.5",
            "api_key": "",
            "active_profile": "Default",
            "profiles": {"Default": {"mods": [], "enabled": [], "created": now}},
            "mods": {},
            "library_order": [],
            "deployed": {"profile": "", "files": {}, "game": ""},
            "backups": {},
        }

    def _load(self):
        if self.state_file.exists():
            try:
                raw = json.loads(self.state_file.read_text(encoding="utf-8"))
                return self._normalize(raw)
            except (OSError, json.JSONDecodeError):
                self.notes.append("state.json could not be read; a fresh library was created.")
        if (self.base / "mods.json").exists():
            try:
                return self._migrate_legacy()
            except Exception as error:
                self.notes.append(f"Legacy mods.json could not be imported: {error}")
        return self._fresh_state()

    def _normalize(self, raw):
        state = self._fresh_state()
        if not isinstance(raw, dict):
            return state
        for key in ("game_path", "archives_path", "game_version", "api_key"):
            value = raw.get(key)
            if isinstance(value, str):
                state[key] = value.strip()
        if not state["game_version"]:
            state["game_version"] = "2.5"

        mods = {}
        for uid, entry in (raw.get("mods") or {}).items():
            if not isinstance(uid, str) or not isinstance(entry, dict):
                continue
            files = [f for f in entry.get("files") or [] if isinstance(f, str) and f.strip()]
            if not files:
                continue
            name = str(entry.get("name") or "Unnamed mod").strip()
            mods[uid] = {
                "name": name,
                "family": str(entry.get("family") or slugify(name)),
                "nexus_id": str(entry.get("nexus_id") or ""),
                "version": normalize_version(entry.get("version")) or "unknown",
                "updated": entry.get("updated") if isinstance(entry.get("updated"), (int, float)) else None,
                "installed": entry.get("installed") if isinstance(entry.get("installed"), (int, float)) else None,
                "files": files,
                "source": str(entry.get("source") or ""),
                "game_versions": [str(v) for v in entry.get("game_versions") or []],
                "legacy": bool(entry.get("legacy")),
                "latest_version": normalize_version(entry.get("latest_version")),
                "latest_file_id": str(entry.get("latest_file_id") or ""),
                "latest_file_name": str(entry.get("latest_file_name") or ""),
                "update_checked": entry.get("update_checked") if isinstance(entry.get("update_checked"), (int, float)) else None,
            }
        state["mods"] = mods

        order = [uid for uid in raw.get("library_order") or [] if uid in mods]
        order += [uid for uid in mods if uid not in order]
        state["library_order"] = order

        profiles = {}
        for name, profile in (raw.get("profiles") or {}).items():
            if not isinstance(name, str) or not name.strip() or not isinstance(profile, dict):
                continue
            members = []
            for uid in profile.get("mods") or []:
                if uid in mods and uid not in members:
                    members.append(uid)
            enabled = []
            for uid in profile.get("enabled") or []:
                if uid in members and uid not in enabled:
                    enabled.append(uid)
            profiles[name] = {
                "mods": members,
                "enabled": enabled,
                "created": profile.get("created") if isinstance(profile.get("created"), (int, float)) else int(time.time()),
            }
        if not profiles:
            profiles = state["profiles"]
        state["profiles"] = profiles
        active = raw.get("active_profile")
        state["active_profile"] = active if active in profiles else next(iter(profiles))

        deployed = raw.get("deployed") if isinstance(raw.get("deployed"), dict) else {}
        files = {}
        for norm, info in (deployed.get("files") or {}).items():
            rel = None
            uid = None
            if isinstance(info, dict):
                rel, uid = info.get("rel"), info.get("uid")
            elif isinstance(info, str):
                uid = info
            if not isinstance(norm, str) or not isinstance(rel, str) or safe_game_path("C:/", rel) is None:
                continue
            files[normalize_rel(norm)] = {"rel": rel, "uid": uid if isinstance(uid, str) else ""}
        state["deployed"] = {
            "profile": deployed.get("profile") if isinstance(deployed.get("profile"), str) else "",
            "files": files,
            "game": deployed.get("game") if isinstance(deployed.get("game"), str) else "",
        }
        state["backups"] = {
            normalize_rel(norm): rel
            for norm, rel in (raw.get("backups") or {}).items()
            if isinstance(norm, str) and isinstance(rel, str)
        }
        return state

    def _migrate_legacy(self):
        data = json.loads((self.base / "mods.json").read_text(encoding="utf-8"))
        state = self._fresh_state()
        game = str(data.get("game") or "").strip()
        state["game_path"] = game
        state["archives_path"] = str(data.get("mods") or "").strip()
        try:
            env = json.loads((self.base / "env.json").read_text(encoding="utf-8"))
            state["api_key"] = str(env.get("NEXUS_API_KEY") or "").strip()
        except (OSError, json.JSONDecodeError):
            pass

        profile = state["profiles"]["Default"]
        imported = 0
        for key, files in data.items():
            if key in ("game", "mods") or not isinstance(files, list):
                continue
            meta = parse_download_name(key)
            name = display_name_for(key, meta)
            family = slugify(name)
            uid = self._unique_uid(state, meta.get("nexus_id"), family)
            copied = []
            for relative in files:
                if not isinstance(relative, str):
                    continue
                source = safe_game_path(game, relative)
                if source is None or not source.is_file():
                    continue
                target = self.library / uid / relative
                try:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(source, target)
                    copied.append(relative)
                except OSError:
                    continue
            if not copied:
                self.notes.append(f"{name}: installed files were not found, so it was not imported.")
                continue
            state["mods"][uid] = {
                "name": name,
                "family": family,
                "nexus_id": str(meta.get("nexus_id") or ""),
                "version": meta.get("version") or "unknown",
                "updated": meta.get("updated"),
                "installed": int(time.time()),
                "files": copied,
                "source": f"legacy install ({key})",
                "game_versions": meta.get("game_versions") or [],
                "legacy": True,
                "latest_version": None,
                "update_checked": None,
            }
            state["library_order"].append(uid)
            profile["mods"].append(uid)
            profile["enabled"].append(uid)
            for relative in copied:
                state["deployed"]["files"][normalize_rel(relative)] = {"rel": relative, "uid": uid}
            imported += 1

        state["deployed"]["profile"] = "Default" if imported else ""
        state["deployed"]["game"] = game
        self.state = state
        self.save()
        if imported:
            self.notes.append(
                f"Imported {imported} existing mod(s) from the old manager. "
                "Files those mods replaced before migration have no vanilla backup."
            )
        return state

    def save(self):
        with self.lock:
            self.base.mkdir(parents=True, exist_ok=True)
            temporary = self.state_file.with_name("state.json.tmp")
            temporary.write_text(json.dumps(self.state, indent=2), encoding="utf-8")
            os.replace(temporary, self.state_file)

    @property
    def game_path(self):
        value = self.state.get("game_path") or ""
        return Path(value) if value else None

    @property
    def active_profile(self):
        return self.state["active_profile"]

    def profile(self, name=None):
        return self.state["profiles"].get(name or self.active_profile)

    def mod(self, uid):
        return self.state["mods"].get(uid)

    def is_core(self, entry):
        return bool(CATALOG.get(str(entry.get("nexus_id") or ""), {}).get("core"))

    def kind_of(self, entry):
        return CATALOG.get(str(entry.get("nexus_id") or ""), {}).get("kind", "mod")

    def find_by_nexus(self, nexus_id):
        target = str(nexus_id)
        for uid, entry in self.state["mods"].items():
            if str(entry.get("nexus_id") or "") == target:
                return uid
        return None

    def is_enabled(self, uid, profile=None):
        prof = self.profile(profile)
        return bool(prof and uid in prof["mods"] and uid in prof["enabled"])

    def in_profile(self, uid, profile=None):
        prof = self.profile(profile)
        return bool(prof and uid in prof["mods"])

    def deployed_count(self):
        return len(self.state["deployed"].get("files") or {})

    def update_available(self, entry):
        latest = normalize_version(entry.get("latest_version"))
        installed = normalize_version(entry.get("version"))
        return bool(latest and installed and installed != "unknown" and version_gt(latest, installed))

    def _unique_uid(self, state, nexus_id, family):
        base = f"nexus-{nexus_id}-{family}" if nexus_id else f"local-{family}"
        uid = base
        counter = 2
        while uid in state["mods"]:
            uid = f"{base}-{counter}"
            counter += 1
        return uid

    def _find_existing(self, nexus_id, family):
        for uid, entry in self.state["mods"].items():
            if nexus_id and str(entry.get("nexus_id") or "") == str(nexus_id) and entry.get("family") == family:
                return uid
            if not nexus_id and slugify(entry.get("name", "")) == family:
                return uid
        return None

    def import_archive(self, path, profile=None):
        """Extract a mod zip into the staging library and add it to a profile."""
        archive = Path(path)
        if not archive.is_file():
            raise ManagerError(f"File not found: {archive}")
        meta = parse_download_name(archive.name)
        name = display_name_for(archive.name, meta)
        family = slugify(name)
        nexus_id = str(meta.get("nexus_id") or "")
        existing = self._find_existing(nexus_id or None, family)
        uid = existing or self._unique_uid(self.state, nexus_id or None, family)
        final_dir = self.library / uid

        staging = Path(tempfile.mkdtemp(prefix=".import-", dir=str(self.library)))
        files = []
        try:
            try:
                with zipfile.ZipFile(archive) as package:
                    for info in package.infolist():
                        if info.is_dir():
                            continue
                        relative = archive_relpath(info.filename)
                        if not relative or is_junk_path(relative):
                            continue
                        target = staging / relative
                        try:
                            target.parent.mkdir(parents=True, exist_ok=True)
                            with package.open(info) as source, open(target, "wb") as destination:
                                shutil.copyfileobj(source, destination, 1024 * 256)
                        except OSError as error:
                            raise ManagerError(f"Could not extract {info.filename}: {error}")
                        files.append(relative)
            except zipfile.BadZipFile as error:
                raise ManagerError(f"{archive.name} is not a valid zip file: {error}")

            if not files:
                raise ManagerError(
                    f"No installable files found in {archive.name}. A mod zip must contain one of: "
                    + ", ".join(sorted(MOD_ROOTS))
                )

            moved_old = False
            old_dir = self.library / (uid + ".__old")
            try:
                if old_dir.exists():
                    shutil.rmtree(old_dir, ignore_errors=True)
                if final_dir.exists():
                    os.replace(final_dir, old_dir)
                    moved_old = True
                os.replace(staging, final_dir)
                staging = None
            except OSError as error:
                if moved_old and not final_dir.exists():
                    try:
                        os.replace(old_dir, final_dir)
                    except OSError:
                        pass
                raise ManagerError(f"Could not stage {name}: {error}")
            if moved_old:
                shutil.rmtree(old_dir, ignore_errors=True)
        finally:
            if staging is not None and staging.exists():
                shutil.rmtree(staging, ignore_errors=True)

        previous = self.state["mods"].get(uid, {})
        entry = {
            "name": name,
            "family": family,
            "nexus_id": nexus_id,
            "version": meta.get("version") or previous.get("version") or "unknown",
            "updated": meta.get("updated") or int(archive.stat().st_mtime),
            "installed": int(time.time()),
            "files": sorted(files, key=str.lower),
            "source": str(archive.resolve()),
            "game_versions": meta.get("game_versions") or previous.get("game_versions") or [],
            "legacy": False,
            "latest_version": previous.get("latest_version"),
            "latest_file_id": previous.get("latest_file_id") or "",
            "latest_file_name": previous.get("latest_file_name") or "",
            "update_checked": previous.get("update_checked"),
        }
        installed = normalize_version(entry["version"])
        latest = normalize_version(entry["latest_version"])
        if latest and installed and not version_gt(latest, installed):
            entry["latest_version"] = None
            entry["latest_file_id"] = ""
            entry["latest_file_name"] = ""

        self.state["mods"][uid] = entry
        if uid not in self.state["library_order"]:
            self.state["library_order"].append(uid)

        prof = self.profile(profile)
        if prof is not None and uid not in prof["mods"]:
            prof["mods"].append(uid)
            prof["enabled"].append(uid)
        self.save()
        return uid, existing is not None

    def remove_mod(self, uid):
        entry = self.state["mods"].get(uid)
        if not entry:
            return {}
        for prof in self.state["profiles"].values():
            prof["mods"] = [item for item in prof["mods"] if item != uid]
            prof["enabled"] = [item for item in prof["enabled"] if item != uid]
        self.state["mods"].pop(uid, None)
        self.state["library_order"] = [item for item in self.state["library_order"] if item != uid]
        self.save()
        report = self.deploy()
        shutil.rmtree(self.library / uid, ignore_errors=True)
        self.save()
        return report

    def requirements(self, uid):
        entry = self.state["mods"].get(uid)
        if not entry:
            return []
        own_id = str(entry.get("nexus_id") or "")
        declared = CATALOG.get(own_id, {}).get("requires", {}) or {}
        ids = set(declared)
        ids.update(detect_requirements(entry.get("files") or [], own_id))
        if own_id:
            ids.discard(own_id)

        results = []
        for rid in sorted(ids, key=lambda item: CATALOG.get(item, {}).get("order", 900)):
            dep_uid = self.find_by_nexus(rid)
            minimum = declared.get(rid) or BASE_MIN.get(rid)
            installed = self.state["mods"][dep_uid]["version"] if dep_uid else None
            if not dep_uid:
                status = "missing"
            elif normalize_version(installed) in (None, "unknown"):
                status = "unknown"
            elif minimum and version_lt(installed, minimum):
                status = "outdated"
            else:
                status = "ok"
            results.append({
                "id": rid,
                "name": CATALOG.get(rid, {}).get("name") or f"Mod {rid}",
                "uid": dep_uid,
                "version": installed,
                "min": minimum,
                "status": status,
            })
        return results

    def review(self, uid, profile=None):
        entry = self.state["mods"].get(uid)
        if not entry:
            return {"blocked": [], "requirements": [], "warnings": [], "in_profile": False,
                    "enabled": False, "update": False, "status": "missing"}
        prof_name = profile or self.active_profile
        prof = self.state["profiles"].get(prof_name) or {"mods": [], "enabled": []}
        requirements = self.requirements(uid)
        blocked = [req for req in requirements if req["status"] in ("missing", "outdated")]
        warnings = []

        if entry.get("updated"):
            age = (time.time() - float(entry["updated"])) / 86400
            if age > 400:
                warnings.append(f"Last updated {human_age(entry['updated'])}; it may predate the current game patch.")

        tags = entry.get("game_versions") or []
        current_game = normalize_game_version(self.state.get("game_version") or "")
        if tags and current_game and current_game not in [normalize_game_version(tag) for tag in tags]:
            warnings.append(f"Tagged for game {', '.join(tags)} but your game version is set to {current_game}.")

        for req in requirements:
            if req["status"] == "unknown":
                warnings.append(f"Installed version of {req['name']} is unknown; expected {req['min']} or newer.")
            elif (req["status"] == "ok" and req["uid"] and req["uid"] not in prof["enabled"]
                  and uid in prof["enabled"]):
                warnings.append(f"{req['name']} is installed but disabled in this profile.")

        in_profile = uid in prof["mods"]
        enabled = uid in prof["enabled"] and in_profile
        if not in_profile:
            status = "not-in-profile"
        elif blocked:
            status = "blocked"
        elif enabled:
            status = "enabled"
        else:
            status = "disabled"

        return {
            "blocked": blocked,
            "requirements": requirements,
            "warnings": warnings,
            "in_profile": in_profile,
            "enabled": enabled,
            "update": self.update_available(entry),
            "status": status,
        }

    def has_issues(self, uid):
        review = self.review(uid)
        return bool(review["blocked"] or review["warnings"] or review["update"])

    def enabled_dependents(self, uid):
        entry = self.state["mods"].get(uid)
        if not entry or not entry.get("nexus_id"):
            return []
        prof = self.profile()
        names = []
        for other_uid in prof["enabled"]:
            if other_uid == uid:
                continue
            if any(req["id"] == str(entry["nexus_id"]) for req in self.requirements(other_uid)):
                names.append(self.state["mods"][other_uid]["name"])
        return names

    def missing_core_mods(self):
        present = {str(entry.get("nexus_id") or "") for entry in self.state["mods"].values()}
        return [
            (rid, info["name"])
            for rid, info in sorted(CATALOG.items(), key=lambda item: item[1].get("order", 999))
            if info.get("core") and rid not in present
        ]

    def blocked_enabled(self):
        prof = self.profile()
        return [
            uid for uid in prof["enabled"]
            if uid in prof["mods"] and self.review(uid)["blocked"]
        ]

    def _resolve_dependencies(self, uid):
        problems = []
        order = []
        visiting = set()
        visited = set()

        def visit(current):
            if current in visited or current in visiting:
                return
            visiting.add(current)
            entry = self.state["mods"].get(current)
            if not entry:
                problems.append({"owner": current, "name": "Unknown mod", "missing": True})
                visiting.discard(current)
                return
            for req in self.requirements(current):
                if req["status"] in ("missing", "outdated"):
                    problems.append({**req, "owner": entry["name"]})
                    continue
                if req["uid"]:
                    visit(req["uid"])
            visiting.discard(current)
            visited.add(current)
            order.append(current)

        visit(uid)
        return order, problems

    def set_enabled(self, uid, enabled, profile=None):
        """Enable/disable one mod, auto-enabling required framework mods."""
        prof_name = profile or self.active_profile
        prof = self.state["profiles"].get(prof_name)
        result = {"ok": True, "problems": [], "auto": [], "report": {}, "profile": prof_name}
        if prof is None or uid not in self.state["mods"]:
            return result

        if enabled:
            order, problems = self._resolve_dependencies(uid)
            if problems:
                result["ok"] = False
                result["problems"] = problems
                return result
            auto = []
            for dependency in order:
                if dependency not in prof["mods"]:
                    prof["mods"].append(dependency)
                if dependency not in prof["enabled"]:
                    prof["enabled"].append(dependency)
                    if dependency != uid:
                        auto.append(self.state["mods"][dependency]["name"])
            result["auto"] = auto
        else:
            if uid not in prof["enabled"]:
                return result
            prof["enabled"] = [item for item in prof["enabled"] if item != uid]

        self.save()
        if prof_name == self.active_profile:
            result["report"] = self.deploy(prof_name)
        return result

    def remove_from_profile(self, uid, profile=None):
        prof = self.profile(profile)
        if not prof:
            return {}
        prof["mods"] = [item for item in prof["mods"] if item != uid]
        prof["enabled"] = [item for item in prof["enabled"] if item != uid]
        self.save()
        target = profile or self.active_profile
        return self.deploy(target) if target == self.active_profile else {}

    def _backup_file(self, target, norm, relative):
        destination = self.backups / norm
        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, destination)
        except OSError:
            return False
        self.state["backups"][norm] = relative
        return True

    def _remove_deployed_file(self, game, relative, norm):
        target = safe_game_path(game, relative)
        if target is None:
            return False
        backup = self.backups / norm
        try:
            if backup.is_file():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(backup, target)
                os.remove(backup)
                remove_empty_parents(self.backups, norm)
                self.state["backups"].pop(norm, None)
                return True
            if target.exists():
                os.remove(target)
            remove_empty_parents(game, relative)
            return True
        except OSError:
            return False

    def deploy(self, profile_name=None, force_uids=()):
        """Make the game folder match the enabled mods of a profile."""
        report = {"copied": 0, "removed": 0, "blocked": [], "errors": [], "profile": ""}
        game = self.game_path
        if not game or not is_game_dir(game):
            report["errors"].append("Game folder is not configured or is not a Cyberpunk 2077 install.")
            return report

        prof_name = profile_name or self.active_profile
        prof = self.state["profiles"].get(prof_name)
        if prof is None:
            report["errors"].append(f"Profile '{prof_name}' does not exist.")
            return report
        report["profile"] = prof_name

        desired = {}
        for uid in self.state["library_order"]:
            if uid not in prof["mods"] or uid not in prof["enabled"]:
                continue
            entry = self.state["mods"].get(uid)
            if not entry:
                continue
            problems = [req for req in self.requirements(uid) if req["status"] in ("missing", "outdated")]
            if problems:
                report["blocked"].append({"uid": uid, "name": entry["name"], "problems": problems})
                continue
            for relative in entry["files"]:
                target = safe_game_path(game, relative)
                if target is None:
                    report["errors"].append(f"Skipped unsafe path: {relative}")
                    continue
                desired[normalize_rel(relative)] = (uid, relative)

        current = self.state["deployed"].get("files") or {}
        kept = set()
        manifest = {}

        for norm, info in list(current.items()):
            relative = info.get("rel") or ""
            owner = info.get("uid") or ""
            if norm in desired and desired[norm][0] == owner:
                kept.add(norm)
                continue
            if self._remove_deployed_file(game, relative, norm):
                report["removed"] += 1
            else:
                manifest[norm] = info
                report["errors"].append(f"Could not remove {relative}. Close the game and try again.")

        for norm, (uid, relative) in desired.items():
            forced = uid in force_uids
            if norm in kept and not forced:
                manifest[norm] = {"uid": uid, "rel": relative}
                continue
            source = self.library / uid / relative
            target = safe_game_path(game, relative)
            if target is None:
                report["errors"].append(f"Skipped unsafe path: {relative}")
                continue
            if not source.is_file():
                report["errors"].append(f"Staged file is missing: {relative}")
                if norm in current:
                    manifest[norm] = current[norm]
                continue
            try:
                target.parent.mkdir(parents=True, exist_ok=True)
                if (target.exists() and norm not in kept
                        and not (self.backups / norm).is_file()):
                    if not self._backup_file(target, norm, relative):
                        report["errors"].append(
                            f"Could not back up the existing {relative}; it was left untouched.")
                        continue
                temporary = target.with_name(target.name + ".ncm_tmp")
                shutil.copy2(source, temporary)
                os.replace(temporary, target)
                report["copied"] += 1
                manifest[norm] = {"uid": uid, "rel": relative}
            except OSError as error:
                report["errors"].append(f"Could not write {relative}: {error}")
                if norm in current:
                    manifest[norm] = current[norm]

        self.state["deployed"] = {"profile": prof_name, "files": manifest, "game": str(game)}
        self.save()
        return report

    def switch_profile(self, name):
        if name not in self.state["profiles"]:
            raise ManagerError(f"Profile '{name}' does not exist.")
        self.state["active_profile"] = name
        self.save()
        return self.deploy(name)

    def create_profile(self, name, clone_from=None, activate=True):
        name = str(name or "").strip()
        if not name:
            raise ManagerError("A profile needs a name.")
        if len(name) > 40:
            raise ManagerError("Profile names can be at most 40 characters.")
        if name in self.state["profiles"]:
            raise ManagerError(f"A profile named '{name}' already exists.")
        profile = {"mods": [], "enabled": [], "created": int(time.time())}
        if clone_from and clone_from in self.state["profiles"]:
            source = self.state["profiles"][clone_from]
            profile["mods"] = list(source["mods"])
            profile["enabled"] = list(source["enabled"])
        self.state["profiles"][name] = profile
        if activate:
            self.state["active_profile"] = name
        self.save()
        return self.deploy(name) if activate else {}

    def rename_profile(self, old, new):
        new = str(new or "").strip()
        if old not in self.state["profiles"]:
            raise ManagerError(f"Profile '{old}' does not exist.")
        if not new:
            raise ManagerError("A profile needs a name.")
        if new != old and new in self.state["profiles"]:
            raise ManagerError(f"A profile named '{new}' already exists.")
        self.state["profiles"] = {
            (new if key == old else key): value for key, value in self.state["profiles"].items()
        }
        if self.state["active_profile"] == old:
            self.state["active_profile"] = new
        self.save()

    def delete_profile(self, name):
        if len(self.state["profiles"]) <= 1:
            raise ManagerError("At least one profile must remain.")
        if name not in self.state["profiles"]:
            raise ManagerError(f"Profile '{name}' does not exist.")
        report = {}
        if name == self.active_profile:
            replacement = next(key for key in self.state["profiles"] if key != name)
            report = self.switch_profile(replacement)
        del self.state["profiles"][name]
        self.save()
        return report

    def set_game_path(self, path):
        folder = Path(str(path or "").strip())
        if not is_game_dir(folder):
            raise ManagerError(
                "That folder does not look like a Cyberpunk 2077 install. "
                "Select the folder that contains bin/x64."
            )
        resolved = str(folder.resolve())
        if resolved != self.state.get("game_path"):
            self.state["game_path"] = resolved
            self.state["deployed"] = {"profile": self.active_profile, "files": {}, "game": resolved}
            self.save()
        return resolved

    def check_updates_once(self, api_key):
        """Query Nexus for installed mods. Returns (results, errors)."""
        results = {}
        errors = []
        targets = [
            (uid, str(entry.get("nexus_id") or ""))
            for uid, entry in self.state["mods"].items()
            if entry.get("nexus_id")
        ]
        for uid, nexus_id in targets:
            entry = self.state["mods"].get(uid) or {}
            url = f"https://api.nexusmods.com/v1/games/cyberpunk2077/mods/{nexus_id}.json"
            request = urllib.request.Request(
                url,
                headers={"apikey": api_key, "Accept": "application/json", "User-Agent": USER_AGENT},
            )
            try:
                with urllib.request.urlopen(request, timeout=20) as response:
                    data = json.loads(response.read().decode("utf-8"))
                latest = normalize_version(data.get("version"))
                info = {"version": latest}
                installed = normalize_version(entry.get("version"))
                if latest and installed and version_gt(latest, installed):
                    info.update(self._latest_file_for(nexus_id, api_key, latest))
                results[uid] = info
            except urllib.error.HTTPError as error:
                if error.code in (401, 403):
                    errors.append("Nexus rejected the API key. Check it in Settings.")
                    break
                if error.code == 429:
                    errors.append("Nexus rate limit reached; try again later.")
                    break
                if error.code != 404:
                    errors.append(f"Mod {nexus_id}: HTTP {error.code}")
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
                errors.append(f"Mod {nexus_id}: {error}")
            time.sleep(0.15)
        return results, errors

    @staticmethod
    def _select_latest_file(files, version):
        """Pick the main file matching the mod's latest version from a files.json list."""
        usable = [item for item in files if isinstance(item, dict) and item.get("file_id")]
        if not usable:
            return {}

        def category(item):
            return str(item.get("category_name") or item.get("category") or "").lower()

        def number(value):
            try:
                return int(value or 0)
            except (TypeError, ValueError):
                return 0

        available = [item for item in usable
                     if category(item) not in ("old_version", "old version", "deleted", "archived")]
        mains = [item for item in available
                 if category(item) == "main" or item.get("category_id") == 1 or item.get("is_primary")]
        target = normalize_version(version)
        matching_mains = [item for item in mains if normalize_version(item.get("version")) == target]
        matching_any = [item for item in available if normalize_version(item.get("version")) == target]
        pool = matching_mains or mains or matching_any or available
        chosen = max(pool, key=lambda item: (number(item.get("uploaded_timestamp")),
                                            number(item.get("file_id"))))
        return {
            "file_id": str(chosen.get("file_id") or ""),
            "file_name": str(chosen.get("file_name") or chosen.get("name") or ""),
        }

    def _latest_file_for(self, nexus_id, api_key, version):
        """Look up the specific Nexus file id for an available update."""
        url = f"https://api.nexusmods.com/v1/games/cyberpunk2077/mods/{nexus_id}/files.json"
        request = urllib.request.Request(
            url,
            headers={"apikey": api_key, "Accept": "application/json", "User-Agent": USER_AGENT},
        )
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError,
                json.JSONDecodeError, OSError):
            return {}
        return self._select_latest_file(payload.get("files") or [], version)

    def download_folders(self):
        """Places a browser download for this library is likely to land."""
        candidates = []
        archives = str(self.state.get("archives_path") or "").strip()
        if archives:
            candidates.append(Path(archives))
        home = Path.home()
        candidates.extend([home / "Downloads", home / "Desktop"])
        for entry in self.state["mods"].values():
            source = str(entry.get("source") or "").strip()
            if not source:
                continue
            parent = Path(source).parent
            candidates.append(parent)
            ancestor = parent.parent
            for _ in range(2):
                if len(ancestor.parts) <= 2:
                    break
                try:
                    if any(ancestor.glob("*.zip")):
                        candidates.append(ancestor)
                        break
                except OSError:
                    pass
                ancestor = ancestor.parent
        candidates.append(self.base)
        folders = []
        seen = set()
        for folder in candidates:
            try:
                resolved = folder.resolve()
            except OSError:
                continue
            key = str(resolved).lower()
            if key in seen or not resolved.is_dir():
                continue
            seen.add(key)
            folders.append(resolved)
        return folders

    @staticmethod
    def _iter_zip_files(folder, max_depth=4, limit=8000):
        """Walk a folder tree for zips, skipping hidden and junk directories."""
        root = Path(folder)
        remaining = limit
        try:
            for current, dirs, names in os.walk(root, onerror=lambda error: None):
                try:
                    depth = len(Path(current).relative_to(root).parts)
                except ValueError:
                    depth = 0
                if depth >= max_depth:
                    dirs[:] = []
                else:
                    dirs[:] = [
                        name for name in dirs
                        if not name.startswith(".")
                        and name.lower() not in ("__macosx", "node_modules", "$recycle.bin",
                                                 "system volume information")
                    ]
                for name in names:
                    if name.lower().endswith(".zip"):
                        yield Path(current) / name
                        remaining -= 1
                        if remaining <= 0:
                            return
        except (OSError, TypeError):
            return

    @staticmethod
    def _better_update_candidate(current, candidate):
        if current is None:
            return candidate
        if version_gt(candidate[0], current[0]) or (
                normalize_version(candidate[0]) == normalize_version(current[0])
                and candidate[1] > current[1]):
            return candidate
        return current

    def find_update_download(self, uid, folders=None):
        """Newest zip anywhere in the download folders that upgrades this mod."""
        entry = self.state["mods"].get(uid)
        if not entry or not entry.get("nexus_id"):
            return None
        installed = normalize_version(entry.get("version"))
        if not installed or installed == "unknown":
            return None
        latest_name = download_stem(entry.get("latest_file_name") or "")
        named = None
        best = None
        seen_paths = set()
        search = folders if folders is not None else self.download_folders()
        for folder in search:
            for archive in self._iter_zip_files(folder):
                try:
                    key = str(archive.resolve()).lower()
                except OSError:
                    continue
                if key in seen_paths:
                    continue
                seen_paths.add(key)
                meta = parse_download_name(archive.name)
                meta_id = str(meta.get("nexus_id") or "")
                if meta_id != str(entry["nexus_id"]):
                    continue
                if slugify(display_name_for(archive.name, meta)) != entry.get("family"):
                    continue
                name_match = bool(latest_name) and download_stem(archive.name) == latest_name
                version = normalize_version(meta.get("version"))
                if name_match and not version:
                    version = normalize_version(entry.get("latest_version"))
                if not version or not version_gt(version, installed):
                    continue
                try:
                    modified = archive.stat().st_mtime
                except OSError:
                    continue
                candidate = (version, modified, archive)
                if name_match:
                    named = self._better_update_candidate(named, candidate)
                else:
                    best = self._better_update_candidate(best, candidate)
        chosen = named or best
        return chosen[2] if chosen else None

    def install_update(self, uid, path, deploy=True):
        """Replace an installed mod from a zip, keeping its profile membership."""
        entry = self.state["mods"].get(uid)
        if not entry:
            raise ManagerError("That mod is no longer in the library.")
        archive = Path(path)
        if not archive.is_file():
            raise ManagerError(f"File not found: {archive}")
        meta = parse_download_name(archive.name)
        if not meta.get("nexus_id"):
            raise ManagerError("That zip has no Nexus id in its name, so it cannot be matched.")
        if str(meta["nexus_id"]) != str(entry.get("nexus_id") or ""):
            raise ManagerError("That zip belongs to a different Nexus mod.")
        if slugify(display_name_for(archive.name, meta)) != entry.get("family"):
            raise ManagerError("That zip is a different variant of the mod. Add it normally instead.")
        prof = self.profile()
        was_member = bool(prof and uid in prof["mods"])
        was_enabled = bool(prof and uid in prof["enabled"])
        new_uid, _ = self.import_archive(archive)
        if new_uid != uid:
            raise ManagerError("That zip did not match the installed mod.")
        prof = self.profile()
        if prof is not None and not was_member:
            prof["mods"] = [item for item in prof["mods"] if item != uid]
            prof["enabled"] = [item for item in prof["enabled"] if item != uid]
            self.save()
        updated = self.state["mods"].get(uid) or {}
        latest = normalize_version(updated.get("latest_version"))
        current = normalize_version(updated.get("version"))
        if latest and current and not version_gt(latest, current):
            updated["latest_version"] = None
            updated["latest_file_id"] = ""
            updated["latest_file_name"] = ""
            self.save()
        if deploy and was_enabled:
            return self.deploy(force_uids=[uid])
        return {}



def rounded_rect(canvas, x1, y1, x2, y2, radius, **kwargs):
    radius = min(radius, (x2 - x1) / 2, (y2 - y1) / 2)
    points = [
        x1 + radius, y1, x2 - radius, y1, x2, y1, x2, y1 + radius,
        x2, y2 - radius, x2, y2, x2 - radius, y2, x1 + radius, y2,
        x1, y2, x1, y2 - radius, x1, y1 + radius, x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, **kwargs)


class Switch(tk.Canvas):
    def __init__(self, master, value=False, command=None, bg=PANEL):
        super().__init__(master, width=38, height=20, bg=bg, highlightthickness=0,
                         bd=0, cursor="hand2", takefocus=0)
        self._value = bool(value)
        self._command = command
        self.bind("<Button-1>", self._click)
        self.bind("<space>", self._click)
        self._draw()

    def _click(self, event=None):
        self._value = not self._value
        self._draw()
        if self._command:
            self._command(self._value)
        return "break"

    def set(self, value):
        self._value = bool(value)
        self._draw()

    def set_bg(self, color):
        self.configure(bg=color)
        self._draw()

    def _draw(self):
        self.delete("all")
        width, height = 38, 20
        radius = height / 2
        rounded_rect(self, 0, 0, width, height, radius,
                     fill=ACCENT if self._value else "#3a414e", outline="")
        knob = (height - 6) / 2
        center_x = width - 3 - knob if self._value else 3 + knob
        self.create_oval(center_x - knob, height / 2 - knob, center_x + knob, height / 2 + knob,
                         fill="#131720" if self._value else "#aab2c0", outline="")


class ScrollFrame(tk.Frame):
    def __init__(self, master, bg=BG, **kwargs):
        super().__init__(master, bg=bg, **kwargs)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self.vsb = tk.Scrollbar(self, orient="vertical", command=self.canvas.yview,
                                width=10, bd=0, relief="flat", highlightthickness=0,
                                bg=CARD, troughcolor=bg, activebackground=BORDER)
        self.inner = tk.Frame(self.canvas, bg=bg)
        self._window = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=self.vsb.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.vsb.pack(side="right", fill="y")
        self.inner.bind("<Configure>", self._on_inner)
        self.canvas.bind("<Configure>", self._on_canvas)
        self.canvas.bind("<Enter>", self._bind_wheel)
        self.canvas.bind("<Leave>", self._unbind_wheel)

    def _on_inner(self, event=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas(self, event):
        self.canvas.itemconfigure(self._window, width=event.width)

    def _bind_wheel(self, event=None):
        self.canvas.bind_all("<MouseWheel>", self._wheel)
        self.canvas.bind_all("<Button-4>", self._wheel)
        self.canvas.bind_all("<Button-5>", self._wheel)

    def _unbind_wheel(self, event=None):
        self.canvas.unbind_all("<MouseWheel>")
        self.canvas.unbind_all("<Button-4>")
        self.canvas.unbind_all("<Button-5>")

    def _wheel(self, event):
        if not self.canvas.winfo_exists():
            return
        if getattr(event, "num", None) == 4:
            self.canvas.yview_scroll(-1, "units")
            return
        if getattr(event, "num", None) == 5:
            self.canvas.yview_scroll(1, "units")
            return
        delta = getattr(event, "delta", 0)
        if delta:
            self.canvas.yview_scroll(-1 if delta > 0 else 1, "units")

    def clear(self):
        for child in self.inner.winfo_children():
            child.destroy()
        self.canvas.yview_moveto(0)


def make_button(parent, text, command, kind="secondary", compact=False, width=None):
    styles = {
        "primary": (ACCENT, ACCENT_TEXT, ACCENT_HOVER, ACCENT_TEXT),
        "secondary": (CARD, TEXT, ROW_HOVER, TEXT),
        "ghost": (parent.cget("bg"), MUTED, ROW_HOVER, TEXT),
        "danger": (CARD, ERROR, ERROR_BG, ERROR),
    }
    bg, fg, hover_bg, hover_fg = styles.get(kind, styles["secondary"])
    options = dict(
        text=text, command=command, bg=bg, fg=fg,
        activebackground=hover_bg, activeforeground=hover_fg,
        relief="flat", bd=0, highlightthickness=0, cursor="hand2",
        font=(FONT, 9, "bold" if kind == "primary" else "normal"),
        padx=10 if compact else 15, pady=5 if compact else 8,
        takefocus=0,
    )
    if width is not None:
        options["width"] = width
    button = tk.Button(parent, **options)
    if kind == "danger":
        button.configure(font=(FONT, 9, "normal"))

    def enter(event=None):
        button.configure(bg=hover_bg, fg=hover_fg)

    def leave(event=None):
        button.configure(bg=bg, fg=fg)

    button.bind("<Enter>", enter)
    button.bind("<Leave>", leave)
    return button


def make_pill(parent, text, fg, bg, bold=True):
    return tk.Label(parent, text=text, bg=bg, fg=fg,
                    font=(FONT, 8, "bold" if bold else "normal"), padx=7, pady=2)


def centered(win, parent=None, width=None, height=None):
    win.update_idletasks()
    w = width or win.winfo_reqwidth()
    h = height or win.winfo_reqheight()
    if parent is not None and parent.winfo_exists():
        x = parent.winfo_rootx() + max(0, (parent.winfo_width() - w) // 2)
        y = parent.winfo_rooty() + max(0, (parent.winfo_height() - h) // 3)
    else:
        x = max(0, (win.winfo_screenwidth() - w) // 2)
        y = max(0, (win.winfo_screenheight() - h) // 2)
    win.geometry(f"{w}x{h}+{x}+{y}")


class PromptDialog(tk.Toplevel):
    def __init__(self, parent, title, prompt, initial="", hint="", ok_text="Save"):
        super().__init__(parent)
        self.result = None
        self.withdraw()
        self.title(title)
        self.configure(bg=BG)
        self.resizable(False, False)
        self.transient(parent)
        self.protocol("WM_DELETE_WINDOW", self._cancel)

        outer = tk.Frame(self, bg=BG, padx=24, pady=20)
        outer.pack(fill="both", expand=True)
        tk.Label(outer, text=title, bg=BG, fg=TEXT, font=(FONT, 13, "bold"), anchor="w").pack(fill="x")
        tk.Label(outer, text=prompt, bg=BG, fg=MUTED, font=(FONT, 9), anchor="w",
                 justify="left", wraplength=380).pack(fill="x", pady=(6, 12))

        box = tk.Frame(outer, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
        box.pack(fill="x")
        self.var = tk.StringVar(value=initial)
        entry = tk.Entry(box, textvariable=self.var, bg=PANEL, fg=TEXT, insertbackground=ACCENT,
                         relief="flat", bd=0, highlightthickness=0, font=(FONT, 10))
        entry.pack(fill="x", padx=12, pady=9)
        if hint:
            tk.Label(outer, text=hint, bg=BG, fg=DIM, font=(FONT, 8), anchor="w",
                     justify="left", wraplength=380).pack(fill="x", pady=(6, 0))

        buttons = tk.Frame(outer, bg=BG)
        buttons.pack(fill="x", pady=(16, 0))
        make_button(buttons, "Cancel", self._cancel, "ghost", compact=True).pack(side="right")
        make_button(buttons, ok_text, self._ok, "primary", compact=True).pack(side="right", padx=(0, 8))

        entry.bind("<Return>", lambda event: self._ok())
        entry.bind("<Escape>", lambda event: self._cancel())
        centered(self, parent)
        self.deiconify()
        self.grab_set()
        entry.focus_set()
        entry.select_range(0, "end")
        self.wait_window(self)

    def _ok(self):
        self.result = self.var.get().strip()
        self.grab_release()
        self.destroy()

    def _cancel(self):
        self.result = None
        self.grab_release()
        self.destroy()


class ProgressDialog(tk.Toplevel):
    def __init__(self, parent, title, message, maximum=1):
        super().__init__(parent)
        self.withdraw()
        self.title(title)
        self.configure(bg=BG)
        self.resizable(False, False)
        self.transient(parent)
        self.protocol("WM_DELETE_WINDOW", lambda: None)
        outer = tk.Frame(self, bg=BG, padx=24, pady=22)
        outer.pack(fill="both", expand=True)
        self.title_label = tk.Label(outer, text=title, bg=BG, fg=TEXT, font=(FONT, 13, "bold"), anchor="w")
        self.title_label.pack(fill="x")
        self.message = tk.Label(outer, text=message, bg=BG, fg=MUTED, font=(FONT, 9),
                                anchor="w", justify="left", wraplength=400)
        self.message.pack(fill="x", pady=(8, 12))
        self.count = tk.Label(outer, text="", bg=BG, fg=DIM, font=(FONT, 8), anchor="w")
        self.count.pack(fill="x")
        self.bar = ttk.Progressbar(outer, mode="determinate", maximum=max(1, maximum),
                                    style="NCM.Horizontal.TProgressbar")
        self.bar.pack(fill="x", pady=(6, 0))
        centered(self, parent, width=460)
        self.deiconify()
        self.grab_set()

    def update_progress(self, message, done, total):
        self.message.config(text=message)
        self.count.config(text=f"{done} of {total}")
        self.bar.configure(maximum=max(1, total), value=done)

    def finish(self):
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.destroy()



class App:
    def __init__(self, root):
        self.root = root
        self.manager = ModManager()
        self.selected_uid = None
        self.filter_mode = "all"
        self.page = "library"
        self._search_placeholder = True
        self._log_visible = False
        self._review_cache = {}
        self._row_painters = {}
        self._row_refreshers = {}
        self._notice_key = None
        self._detail_key = None
        self._checking_updates = False

        self.root.title(APP_TITLE)
        self.root.configure(bg=BG)
        self.root.minsize(1060, 640)
        self.root.geometry("1240x780")
        self.root.option_add("*tearOff", False)

        self._configure_styles()
        self._build_shell()
        self._build_library_page()
        self._build_profiles_page()
        self._build_settings_page()
        self._apply_geometry()
        self.show_page("library")
        self.refresh()

        for note in self.manager.notes:
            self.log(note, "warn")
        self.log(
            f"Library ready: {len(self.manager.state['mods'])} mod(s), profile "
            f"'{self.manager.active_profile}'.",
            "ok",
        )

        if not self.manager.game_path or not is_game_dir(self.manager.game_path):
            self.root.after(150, self._first_run)

    def _configure_styles(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("NCM.Horizontal.TProgressbar", troughcolor=CARD, background=ACCENT,
                        bordercolor=CARD, lightcolor=ACCENT, darkcolor=ACCENT)
        style.configure("NCM.TCombobox", fieldbackground=PANEL, background=PANEL,
                        foreground=TEXT, arrowcolor=MUTED, bordercolor=BORDER,
                        lightcolor=PANEL, darkcolor=PANEL, padding=5,
                        selectbackground=PANEL, selectforeground=TEXT)
        style.map("NCM.TCombobox", fieldbackground=[("readonly", PANEL)],
                  foreground=[("readonly", TEXT)], selectbackground=[("readonly", PANEL)],
                  selectforeground=[("readonly", TEXT)])
        self.root.option_add("*TCombobox*Listbox.background", PANEL)
        self.root.option_add("*TCombobox*Listbox.foreground", TEXT)
        self.root.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
        self.root.option_add("*TCombobox*Listbox.selectForeground", ACCENT_TEXT)

    def _apply_geometry(self):
        width, height = 1240, 780
        x = max(0, (self.root.winfo_screenwidth() - width) // 2)
        y = max(0, (self.root.winfo_screenheight() - height) // 2)
        self.root.geometry(f"{width}x{height}+{x}+{y}")

    def _build_shell(self):
        self.root.grid_rowconfigure(0, weight=1)
        self.root.grid_columnconfigure(1, weight=1)

        self.sidebar = tk.Frame(self.root, bg=SIDEBAR_BG, width=218)
        self.sidebar.grid(row=0, column=0, rowspan=2, sticky="ns")
        self.sidebar.grid_propagate(False)

        brand = tk.Frame(self.sidebar, bg=SIDEBAR_BG)
        brand.pack(fill="x", padx=18, pady=(22, 24))
        self.logo_image = tk.PhotoImage(data="".join(LOGO_PNG.split()))
        badge = tk.Label(brand, image=self.logo_image, bg=SIDEBAR_BG, bd=0,
                         highlightthickness=0)
        badge.pack(side="left", padx=(0, 10))
        titles = tk.Frame(brand, bg=SIDEBAR_BG)
        titles.pack(side="left")
        tk.Label(titles, text="Night City", bg=SIDEBAR_BG, fg=TEXT,
                 font=(FONT, 12, "bold"), anchor="w").pack(fill="x")
        tk.Label(titles, text="MOD MANAGER", bg=SIDEBAR_BG, fg=DIM,
                 font=(FONT, 7, "bold"), anchor="w").pack(fill="x")

        tk.Label(self.sidebar, text="WORKSPACE", bg=SIDEBAR_BG, fg=DIM,
                 font=(FONT, 7, "bold"), anchor="w").pack(fill="x", padx=24, pady=(0, 6))

        self.nav_items = {}
        for key, label in (("library", "Mod Library"), ("profiles", "Profiles"), ("settings", "Settings")):
            holder = tk.Frame(self.sidebar, bg=SIDEBAR_BG)
            holder.pack(fill="x", padx=10, pady=1)
            bar = tk.Frame(holder, bg=SIDEBAR_BG, width=3)
            bar.pack(side="left", fill="y")
            button = tk.Button(holder, text=label, anchor="w", bg=SIDEBAR_BG, fg=MUTED,
                               activebackground=PANEL, activeforeground=TEXT, relief="flat",
                               bd=0, highlightthickness=0, padx=13, pady=9,
                               font=(FONT, 10), cursor="hand2", takefocus=0,
                               command=lambda page=key: self.show_page(page))
            button.pack(side="left", fill="x", expand=True)
            button.bind("<Enter>", lambda event, b=button, k=key: self._nav_hover(b, k, True))
            button.bind("<Leave>", lambda event, b=button, k=key: self._nav_hover(b, k, False))
            self.nav_items[key] = (bar, button)

        spacer = tk.Frame(self.sidebar, bg=SIDEBAR_BG)
        spacer.pack(fill="both", expand=True)

        self.profile_card = tk.Frame(self.sidebar, bg=PANEL, highlightbackground=BORDER,
                                     highlightthickness=1, padx=12, pady=10)
        self.profile_card.pack(fill="x", padx=14, pady=(0, 8))
        tk.Label(self.profile_card, text="ACTIVE PROFILE", bg=PANEL, fg=DIM,
                 font=(FONT, 7, "bold"), anchor="w").pack(fill="x")
        self.side_profile_name = tk.Label(self.profile_card, text="Default", bg=PANEL, fg=ACCENT,
                                          font=(FONT, 11, "bold"), anchor="w")
        self.side_profile_name.pack(fill="x", pady=(2, 1))
        for widget in (self.profile_card, self.side_profile_name):
            widget.bind("<Button-1>", lambda event: self.show_page("profiles"))
            widget.configure(cursor="hand2")

        self.game_card = tk.Frame(self.sidebar, bg=PANEL, highlightbackground=BORDER,
                                  highlightthickness=1, padx=12, pady=10)
        self.game_card.pack(fill="x", padx=14, pady=(0, 16))
        tk.Label(self.game_card, text="IN GAME", bg=PANEL, fg=DIM,
                 font=(FONT, 7, "bold"), anchor="w").pack(fill="x")
        self.side_game_state = tk.Label(self.game_card, text="", bg=PANEL, fg=TEXT,
                                        font=(FONT, 9, "bold"), anchor="w")
        self.side_game_state.pack(fill="x", pady=(2, 1))
        self.side_game_detail = tk.Label(self.game_card, text="", bg=PANEL, fg=MUTED,
                                         font=(FONT, 8), anchor="w", justify="left")
        self.side_game_detail.pack(fill="x")

        tk.Label(self.sidebar, text=f"v{APP_VERSION}  ·  local library", bg=SIDEBAR_BG, fg=DIM,
                 font=(FONT, 7), anchor="w").pack(fill="x", padx=24, pady=(0, 14))

        self.content = tk.Frame(self.root, bg=BG)
        self.content.grid(row=0, column=1, sticky="nsew")

        self.pages = {}

        status = tk.Frame(self.root, bg=SIDEBAR_BG, height=30)
        status.grid(row=1, column=1, sticky="ew")
        status.grid_propagate(False)
        tk.Frame(status, bg=BORDER, height=1).pack(fill="x", side="top")
        inner = tk.Frame(status, bg=SIDEBAR_BG)
        inner.pack(fill="both", expand=True, padx=18)
        self.status_dot = tk.Canvas(inner, width=8, height=8, bg=SIDEBAR_BG,
                                    highlightthickness=0, bd=0)
        self.status_dot.pack(side="left", pady=10)
        self.status_dot_id = self.status_dot.create_oval(1, 1, 7, 7, fill=DIM, outline="")
        self.status_game = tk.Label(inner, text="", bg=SIDEBAR_BG, fg=MUTED, font=(FONT, 8))
        self.status_game.pack(side="left", padx=(8, 0))

    def _nav_hover(self, button, key, entering):
        active = key == self.page
        if active:
            return
        button.configure(bg=ROW_HOVER if entering else SIDEBAR_BG,
                         fg=TEXT if entering else MUTED)

    def show_page(self, page):
        if page not in self.pages:
            return
        self.page = page
        for name, frame in self.pages.items():
            if name == page:
                frame.pack(fill="both", expand=True, padx=26, pady=(20, 16))
            else:
                frame.pack_forget()
        for key, (bar, button) in self.nav_items.items():
            if key == page:
                bar.configure(bg=ACCENT)
                button.configure(bg=PANEL, fg=TEXT)
            else:
                bar.configure(bg=SIDEBAR_BG)
                button.configure(bg=SIDEBAR_BG, fg=MUTED)
        if page == "profiles":
            self._render_profiles()
        if page == "settings":
            self._load_settings_fields()

    def _section_title(self, parent, text):
        return tk.Label(parent, text=text, bg=BG, fg=TEXT, font=(FONT, 17, "bold"), anchor="w")

    def _muted(self, parent, text, size=9, color=MUTED, bg=BG):
        return tk.Label(parent, text=text, bg=bg, fg=color, font=(FONT, size),
                        anchor="w", justify="left")

    def _bordered_entry(self, parent, variable, width=None, show=None):
        box = tk.Frame(parent, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
        options = dict(textvariable=variable, bg=PANEL, fg=TEXT, insertbackground=ACCENT,
                       relief="flat", bd=0, highlightthickness=0, font=(FONT, 9))
        if width is not None:
            options["width"] = width
        if show:
            options["show"] = show
        entry = tk.Entry(box, **options)
        entry.pack(fill="x", padx=10, pady=8)
        box.entry = entry
        return box

    def _build_library_page(self):
        page = tk.Frame(self.content, bg=BG)
        self.pages["library"] = page

        top = tk.Frame(page, bg=BG)
        top.pack(fill="x")
        titles = tk.Frame(top, bg=BG)
        titles.pack(side="left", anchor="w")
        self.lib_title = self._section_title(titles, "Mod Library")
        self.lib_title.pack(anchor="w")
        self.lib_subtitle = self._muted(titles, "Install once, then switch mods on or off per profile.")
        self.lib_subtitle.pack(anchor="w", pady=(2, 0))
        actions = tk.Frame(top, bg=BG)
        actions.pack(side="right", anchor="e")
        tk.Label(actions, text="PROFILE", bg=BG, fg=DIM, font=(FONT, 7, "bold")).pack(
            side="left", padx=(0, 6))
        self.profile_combo = ttk.Combobox(actions, state="readonly", style="NCM.TCombobox",
                                          width=15, values=[self.manager.active_profile])
        self.profile_combo.set(self.manager.active_profile)
        self.profile_combo.pack(side="left", padx=(0, 14))
        self.profile_combo.bind("<<ComboboxSelected>>",
                                lambda event: self._switch_profile(self.profile_combo.get()))
        self.updates_btn = make_button(actions, "Check updates", self.check_updates, "ghost")
        self.updates_btn.pack(side="left", padx=(0, 8))
        make_button(actions, "Add mods", self.add_mods, "primary").pack(side="left")

        self.notice_host = tk.Frame(page, bg=BG)
        self.notice_host.pack(fill="x")

        toolbar = tk.Frame(page, bg=BG)
        toolbar.pack(fill="x", pady=(14, 12))
        self.search_var = tk.StringVar(value="Search mods...")
        search_box = tk.Frame(toolbar, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
        search_box.pack(side="left", fill="x", expand=True)
        self.search_entry = tk.Entry(search_box, textvariable=self.search_var, bg=PANEL, fg=DIM,
                                     insertbackground=ACCENT, relief="flat", bd=0,
                                     highlightthickness=0, font=(FONT, 10))
        self.search_entry.pack(fill="x", padx=12, pady=8)
        self.search_entry.bind("<FocusIn>", self._search_focus_in)
        self.search_entry.bind("<FocusOut>", self._search_focus_out)
        self.search_var.trace_add("write", lambda *args: self._refresh_list())

        filters = tk.Frame(toolbar, bg=BG)
        filters.pack(side="right", padx=(12, 0))
        self.filter_labels = {}
        for key, label in (("all", "All"), ("enabled", "Enabled"), ("disabled", "Disabled"),
                           ("issues", "Issues")):
            item = tk.Label(filters, text=label, bg=PANEL, fg=MUTED, font=(FONT, 9),
                            padx=11, pady=5, cursor="hand2")
            item.pack(side="left", padx=(0, 4))
            item.bind("<Button-1>", lambda event, value=key: self._set_filter(value))
            self.filter_labels[key] = item

        body = tk.Frame(page, bg=BG)
        body.pack(fill="both", expand=True)

        list_panel = tk.Frame(body, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
        list_panel.pack(side="left", fill="both", expand=True)
        list_head = tk.Frame(list_panel, bg=PANEL)
        list_head.pack(fill="x", padx=14, pady=(10, 6))
        list_head.grid_columnconfigure(1, weight=1)
        self.list_count = tk.Label(list_head, text="", bg=PANEL, fg=DIM, font=(FONT, 8, "bold"),
                                   anchor="w")
        self.list_count.grid(row=0, column=0, columnspan=2, sticky="w")
        tk.Label(list_head, text="STATUS", bg=PANEL, fg=DIM, font=(FONT, 7, "bold"),
                 anchor="e", width=12).grid(row=0, column=2, sticky="e", padx=(8, 0))
        tk.Label(list_head, text="UPDATED", bg=PANEL, fg=DIM, font=(FONT, 7, "bold"),
                 anchor="e", width=12).grid(row=0, column=3, sticky="e", padx=(8, 0))

        self.list_scroll = ScrollFrame(list_panel, bg=PANEL)
        self.list_scroll.pack(fill="both", expand=True)

        detail_panel = tk.Frame(body, bg=PANEL, width=336, highlightbackground=BORDER,
                                highlightthickness=1)
        detail_panel.pack(side="right", fill="y", padx=(14, 0))
        detail_panel.pack_propagate(False)
        self.detail_header = tk.Label(detail_panel, text="DETAILS", bg=PANEL, fg=DIM,
                                      font=(FONT, 7, "bold"), anchor="w")
        self.detail_header.pack(fill="x", padx=16, pady=(12, 6))
        self.detail_scroll = ScrollFrame(detail_panel, bg=PANEL)
        self.detail_scroll.pack(fill="both", expand=True)

        self.log_host = tk.Frame(page, bg=BG)
        self.log_host.pack(fill="x", pady=(12, 0))
        log_head = tk.Frame(self.log_host, bg=BG)
        log_head.pack(fill="x")
        tk.Label(log_head, text="ACTIVITY", bg=BG, fg=DIM, font=(FONT, 7, "bold")).pack(side="left")
        self.log_preview = tk.Label(log_head, text="", bg=BG, fg=MUTED, font=(FONT, 8),
                                    anchor="w")
        self.log_preview.pack(side="left", fill="x", expand=True, padx=(12, 8))
        make_button(log_head, "Clear", self._clear_log, "ghost", compact=True).pack(side="right")
        self.log_toggle = make_button(log_head, "Show", self._toggle_log, "ghost", compact=True)
        self.log_toggle.pack(side="right", padx=(0, 6))

        self.log_body = tk.Frame(self.log_host, bg=PANEL, highlightbackground=BORDER,
                                 highlightthickness=1)
        self.log_text = tk.Text(self.log_body, height=6, bg=PANEL, fg=TEXT, insertbackground=TEXT,
                                relief="flat", bd=0, highlightthickness=0, font=(MONO, 9),
                                padx=10, pady=8, wrap="word", state="disabled")
        log_scroll = tk.Scrollbar(self.log_body, command=self.log_text.yview, width=10, bd=0,
                                  relief="flat", highlightthickness=0, bg=CARD, troughcolor=PANEL)
        self.log_text.configure(yscrollcommand=log_scroll.set)
        self.log_text.pack(side="left", fill="both", expand=True)
        log_scroll.pack(side="right", fill="y")
        self.log_text.tag_configure("info", foreground=MUTED)
        self.log_text.tag_configure("ok", foreground=SUCCESS)
        self.log_text.tag_configure("warn", foreground=WARNING)
        self.log_text.tag_configure("error", foreground=ERROR)
        self.log_text.tag_configure("time", foreground=DIM)

        self.root.bind("<Control-f>", lambda event: self._focus_search())

    def _search_focus_in(self, event=None):
        if self._search_placeholder:
            self._search_placeholder = False
            self.search_var.set("")
            self.search_entry.configure(fg=TEXT)

    def _search_focus_out(self, event=None):
        if not self.search_var.get().strip():
            self._search_placeholder = True
            self.search_entry.configure(fg=DIM)
            self.search_var.set("Search mods...")

    def _focus_search(self):
        if self.page != "library":
            self.show_page("library")
        self.search_entry.focus_set()
        if self._search_placeholder:
            self._search_focus_in()
        self.search_entry.select_range(0, "end")

    def _search_query(self):
        if self._search_placeholder:
            return ""
        return self.search_var.get().strip().lower()

    def _set_filter(self, value):
        self.filter_mode = value
        self._refresh_list()
        self._refresh_filter_styles()

    def _refresh_filter_styles(self):
        for key, label in self.filter_labels.items():
            if key == self.filter_mode:
                label.configure(bg=ACCENT, fg=ACCENT_TEXT, font=(FONT, 9, "bold"))
            else:
                label.configure(bg=PANEL, fg=MUTED, font=(FONT, 9))

    def _log_visible_toggle(self):
        if self._log_visible:
            self.log_body.pack_forget()
            self.log_toggle.configure(text="Show")
            self._log_visible = False
        else:
            self.log_body.pack(fill="x", pady=(8, 0))
            self.log_toggle.configure(text="Hide")
            self._log_visible = True
            self.log_text.see("end")

    _toggle_log = _log_visible_toggle

    def _clear_log(self):
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")
        self.log_preview.configure(text="")

    def log(self, message, level="info"):
        try:
            self.log_text.configure(state="normal")
            self.log_text.insert("end", datetime.now().strftime("%H:%M  "), "time")
            self.log_text.insert("end", f"{message}\n", level)
            line_count = int(self.log_text.index("end-1c").split(".")[0])
            if line_count > 400:
                self.log_text.delete("1.0", "60.0")
            self.log_text.see("end")
            self.log_text.configure(state="disabled")
        except tk.TclError:
            return
        self.log_preview.configure(text=str(message).split("\n")[0][:140])

    def _review(self, uid):
        if uid not in self._review_cache:
            self._review_cache[uid] = self.manager.review(uid)
        return self._review_cache[uid]

    def _invalidate(self):
        self._review_cache = {}

    def _filtered_mods(self):
        query = self._search_query()
        prof = self.manager.profile() or {"mods": [], "enabled": []}
        rows = []
        for uid in sorted(self.manager.state["mods"], key=lambda item: self.manager.state["mods"][item]["name"].lower()):
            entry = self.manager.state["mods"][uid]
            review = self._review(uid)
            haystack = f"{entry['name']} {entry.get('version') or ''} {entry.get('nexus_id') or ''}".lower()
            if query and query not in haystack:
                continue
            if self.filter_mode == "enabled" and not (uid in prof["mods"] and uid in prof["enabled"]):
                continue
            if self.filter_mode == "disabled" and not (uid in prof["mods"] and uid not in prof["enabled"]):
                continue
            if self.filter_mode == "issues" and not (review["blocked"] or review["warnings"] or review["update"]):
                continue
            rows.append(uid)
        return rows

    def _refresh_list(self, keep_scroll=False):
        if not hasattr(self, "list_scroll"):
            return
        position = self.list_scroll.canvas.yview()[0] if keep_scroll else 0.0
        rows = self._filtered_mods()
        total = len(self.manager.state["mods"])
        prof = self.manager.profile() or {"mods": [], "enabled": []}
        self._refresh_count_label()
        self.list_scroll.clear()
        self._row_painters = {}
        self._row_refreshers = {}

        if not rows:
            empty = tk.Frame(self.list_scroll.inner, bg=PANEL, pady=50)
            empty.pack(fill="both", expand=True)
            if total == 0:
                title = "No mods in your library yet"
                text = "Add mod zips with the button above. They are stored once and copied into the game only while enabled."
            else:
                title = "Nothing matches this filter"
                text = "Try another filter or clear the search."
            tk.Label(empty, text=title, bg=PANEL, fg=TEXT, font=(FONT, 12, "bold")).pack()
            tk.Label(empty, text=text, bg=PANEL, fg=MUTED, font=(FONT, 9),
                     wraplength=440, justify="center").pack(pady=(6, 12))
            if total == 0:
                make_button(empty, "Add mods", self.add_mods, "primary").pack()
            return

        for uid in rows:
            self._build_mod_row(uid, prof)
        self._refresh_filter_styles()
        if position:
            self.root.after_idle(lambda value=position: self.list_scroll.canvas.yview_moveto(value))

    def _refresh_count_label(self):
        total = len(self.manager.state["mods"])
        prof = self.manager.profile() or {"mods": [], "enabled": []}
        if self.filter_mode == "all" and not self._search_query():
            label = f"{total} MODS  ·  {len(prof['enabled'])} ENABLED"
        else:
            label = f"{len(self._filtered_mods())} OF {total} MODS"
        self.list_count.configure(text=label)

    def _build_mod_row(self, uid, prof):
        entry = self.manager.state["mods"][uid]
        selected = uid == self.selected_uid
        row_bg = ROW_SELECTED if selected else PANEL

        row = tk.Frame(self.list_scroll.inner, bg=row_bg, padx=14, pady=9)
        row.pack(fill="x")
        row.grid_columnconfigure(1, weight=1)

        switch = Switch(row, value=False, bg=row_bg,
                        command=lambda value, item=uid: self._toggle_mod(item, value))
        switch.grid(row=0, column=0, rowspan=2, sticky="w", padx=(0, 12))

        name_row = tk.Frame(row, bg=row_bg)
        name_row.grid(row=0, column=1, sticky="w")
        name_label = tk.Label(name_row, text=entry["name"], bg=row_bg, fg=TEXT,
                              font=(FONT, 10, "bold"), anchor="w")
        name_label.pack(side="left")
        badges = []
        if self.manager.is_core(entry):
            badge = make_pill(name_row, "CORE", ACCENT_TEXT, ACCENT)
            badge.pack(side="left", padx=(8, 0))
            badges.append(badge)
        if self.manager.kind_of(entry) == "framework":
            badge = make_pill(name_row, "FRAMEWORK", INFO, INFO_BG)
            badge.pack(side="left", padx=(4, 0))
            badges.append(badge)

        meta = tk.Label(row, text="", bg=row_bg, fg=MUTED,
                        font=(FONT, 8), anchor="w")
        meta.grid(row=1, column=1, sticky="w", pady=(3, 0))

        right = tk.Frame(row, bg=row_bg)
        right.grid(row=0, column=2, sticky="e", padx=(10, 0))

        updated = tk.Label(row, text=human_date(entry.get("updated")), bg=row_bg, fg=DIM,
                           font=(FONT, 8), anchor="e")
        updated.grid(row=1, column=2, sticky="e", padx=(10, 0))

        widgets = [row, name_row, name_label, meta, right, updated]
        click_widgets = widgets + badges

        def paint(color):
            for widget in widgets:
                widget.configure(bg=color)
            switch.set_bg(color)

        def enter(event=None):
            if self.selected_uid != uid:
                paint(ROW_HOVER)

        def leave(event=None):
            if self.selected_uid != uid:
                paint(PANEL)

        def select(event=None):
            self._select_row(uid)

        def menu(event):
            self._select_row(uid)
            popup = tk.Menu(self.root, tearoff=0, bg=PANEL, fg=TEXT,
                            activebackground=ACCENT, activeforeground=ACCENT_TEXT,
                            bd=1, relief="solid", font=(FONT, 9))
            current = self.manager.profile() or {"mods": [], "enabled": []}
            is_on = uid in current["mods"] and uid in current["enabled"]
            label = "Disable" if is_on else "Enable"
            popup.add_command(label=label, command=lambda: self._toggle_mod(uid, not is_on))
            if uid in current["mods"]:
                popup.add_command(label=f"Remove from {self.manager.active_profile}",
                                  command=lambda: self._remove_from_profile(uid))
            popup.add_separator()
            popup.add_command(label="Open Nexus page", command=lambda: self._open_nexus(uid))
            popup.add_command(label="Delete mod from library", command=lambda: self._delete_mod(uid))
            popup.tk_popup(event.x_root, event.y_root)

        for widget in click_widgets:
            widget.bind("<Button-1>", select)
            widget.bind("<Enter>", enter)
            widget.bind("<Leave>", leave)
            widget.bind("<Button-3>", menu)

        def refresh_row(event=None):
            current = self.manager.profile() or {"mods": [], "enabled": []}
            in_profile = uid in current["mods"]
            is_on = in_profile and uid in current["enabled"]
            review = self._review(uid)
            switch.set(is_on)

            parts = []
            if entry.get("version") and entry["version"] != "unknown":
                parts.append(f"v{entry['version']}")
            if entry.get("nexus_id"):
                parts.append(f"Nexus {entry['nexus_id']}")
            if not in_profile:
                parts.append(f"not in {self.manager.active_profile}")
            elif review["blocked"]:
                parts.append("requirements missing")
            meta.configure(text="  ·  ".join(parts))

            for child in right.winfo_children():
                child.destroy()
            if review["update"]:
                make_pill(right, "UPDATE", WARNING, WARNING_BG).pack(side="right", padx=(4, 0))
            if not in_profile:
                make_pill(right, "NOT IN PROFILE", MUTED, MUTED_BG).pack(side="right")
            elif review["blocked"]:
                make_pill(right, "BLOCKED", ERROR, ERROR_BG).pack(side="right")
            elif is_on:
                make_pill(right, "ENABLED", SUCCESS, SUCCESS_BG).pack(side="right")
            else:
                make_pill(right, "DISABLED", MUTED, MUTED_BG).pack(side="right")

            paint(ROW_SELECTED if self.selected_uid == uid else PANEL)

        self._row_painters[uid] = paint
        self._row_refreshers[uid] = refresh_row
        refresh_row()

        tk.Frame(self.list_scroll.inner, bg=BORDER, height=1).pack(fill="x")

    def _select_row(self, uid):
        if self.selected_uid == uid:
            return
        previous = self.selected_uid
        self.selected_uid = uid
        for item in (previous, uid):
            painter = self._row_painters.get(item)
            if painter:
                painter(ROW_SELECTED if item == uid else PANEL)
        self._render_detail()

    def _refresh_row(self, uid):
        refresher = self._row_refreshers.get(uid)
        if refresher:
            refresher()

    def _render_detail(self):
        uid = self.selected_uid
        entry = self.manager.state["mods"].get(uid) if uid else None
        review = self._review(uid) if entry else None
        key = (uid, repr(review), entry.get("version") if entry else None,
               entry.get("updated") if entry else None,
               len(entry.get("files") or []) if entry else None)
        if key == self._detail_key:
            return
        self._detail_key = key
        self.detail_scroll.clear()
        host = tk.Frame(self.detail_scroll.inner, bg=PANEL, padx=16, pady=14)
        host.pack(fill="both", expand=True)

        if not entry:
            tk.Label(host, text="Select a mod", bg=PANEL, fg=TEXT,
                     font=(FONT, 12, "bold")).pack(anchor="w", pady=(6, 4))
            tk.Label(host, text="Click a mod on the left to see its version, required mods, "
                               "compatibility notes and files.",
                     bg=PANEL, fg=MUTED, font=(FONT, 9), justify="left",
                     wraplength=280).pack(anchor="w")
            return

        tk.Label(host, text=entry["name"], bg=PANEL, fg=TEXT, font=(FONT, 14, "bold"),
                 anchor="w", justify="left", wraplength=290).pack(fill="x")
        sub = []
        if entry.get("nexus_id"):
            sub.append(f"Nexus {entry['nexus_id']}")
        if entry.get("version"):
            sub.append(f"v{entry['version']}")
        if self.manager.is_core(entry):
            sub.append("core")
        tk.Label(host, text="  ·  ".join(sub) or "Local mod", bg=PANEL, fg=MUTED,
                 font=(FONT, 8), anchor="w").pack(fill="x", pady=(2, 10))

        buttons = tk.Frame(host, bg=PANEL)
        buttons.pack(fill="x")
        if review["in_profile"]:
            action_text = "Disable" if review["enabled"] else "Enable"
        else:
            action_text = "Add to profile"
        make_button(buttons, action_text,
                    lambda: self._toggle_mod(uid, not review["enabled"]),
                    "primary", compact=True).pack(side="left")
        if entry.get("nexus_id"):
            make_button(buttons, "Nexus", lambda: self._open_nexus(uid), "ghost",
                        compact=True).pack(side="left", padx=(6, 0))
        if review["in_profile"]:
            make_button(buttons, "Remove", lambda: self._remove_from_profile(uid), "ghost",
                        compact=True).pack(side="left", padx=(6, 0))

        tk.Frame(host, bg=BORDER, height=1).pack(fill="x", pady=12)

        def info(label, value, color=TEXT):
            line = tk.Frame(host, bg=PANEL)
            line.pack(fill="x", pady=2)
            tk.Label(line, text=label, bg=PANEL, fg=DIM, font=(FONT, 8), width=11,
                     anchor="w").pack(side="left")
            tk.Label(line, text=value, bg=PANEL, fg=color, font=(FONT, 8), anchor="w",
                     justify="left", wraplength=190).pack(side="left", fill="x", expand=True)

        info("Status", review["status"].replace("-", " ").capitalize(),
             SUCCESS if review["status"] == "enabled" else TEXT)
        info("Version", entry.get("version") or "unknown")
        info("Last updated", f"{human_date(entry.get('updated'))} ({human_age(entry.get('updated'))})"
             if entry.get("updated") else "Unknown")
        info("Files", str(len(entry.get("files") or [])))
        info("Profile", "In profile" if review["in_profile"] else "Not in profile")
        if entry.get("game_versions"):
            info("Game tag", ", ".join(entry["game_versions"]))
        if review["update"]:
            info("Update", f"v{entry['latest_version']} available", WARNING)
        if entry.get("source"):
            info("Source", Path(entry["source"]).name)

        if review["update"]:
            update_card = tk.Frame(host, bg=WARNING_BG, padx=10, pady=9)
            update_card.pack(fill="x", pady=(12, 0))
            tk.Label(update_card, text="UPDATE AVAILABLE", bg=WARNING_BG, fg=WARNING,
                     font=(FONT, 7, "bold"), anchor="w").pack(fill="x")
            tk.Label(update_card,
                     text=f"v{entry['latest_version']} on Nexus  \u00b7  installed v{entry.get('version') or '?'}",
                     bg=WARNING_BG, fg=TEXT, font=(FONT, 8), anchor="w",
                     justify="left", wraplength=270).pack(fill="x", pady=(3, 7))
            update_actions = tk.Frame(update_card, bg=WARNING_BG)
            update_actions.pack(fill="x")
            make_button(update_actions, f"Update to v{entry['latest_version']}",
                        lambda: self._update_mod(uid), "primary",
                        compact=True).pack(side="left")
            make_button(update_actions, "Choose zip", lambda: self._choose_update_zip(uid),
                        "secondary", compact=True).pack(side="left", padx=(6, 0))
            files_link = tk.Label(update_card, text="Open specific download", bg=WARNING_BG,
                                  fg=INFO, font=(FONT, 8, "underline"), anchor="w",
                                  cursor="hand2")
            files_link.pack(fill="x", pady=(7, 0))
            files_link.bind("<Button-1>", lambda event: webbrowser.open_new(
                self._nexus_files_url(entry)))

        tk.Label(host, text="REQUIREMENTS", bg=PANEL, fg=DIM, font=(FONT, 8, "bold"),
                 anchor="w").pack(fill="x", pady=(14, 5))
        if not review["requirements"]:
            tk.Label(host, text="None detected. This mod can be enabled on its own.",
                     bg=PANEL, fg=MUTED, font=(FONT, 8), anchor="w",
                     justify="left", wraplength=280).pack(fill="x")
        for req in review["requirements"]:
            row = tk.Frame(host, bg=PANEL)
            row.pack(fill="x", pady=2)
            color = {"ok": SUCCESS, "missing": ERROR, "outdated": ERROR,
                     "unknown": WARNING}.get(req["status"], MUTED)
            dot = tk.Canvas(row, width=8, height=8, bg=PANEL, highlightthickness=0, bd=0)
            dot.pack(side="left", pady=3)
            dot.create_oval(1, 1, 7, 7, fill=color, outline="")
            text = req["name"]
            if req["min"]:
                text += f" {req['min']}+"
            detail = {
                "ok": f" ({req['version']})" if req["version"] else "",
                "missing": " — not installed",
                "outdated": f" — {req['version']} installed",
                "unknown": " — version unknown",
            }.get(req["status"], "")
            tk.Label(row, text=text + detail, bg=PANEL, fg=TEXT if req["status"] == "ok" else color,
                     font=(FONT, 8), anchor="w", justify="left", wraplength=270).pack(side="left", padx=(6, 0))

        issues = []
        for req in review["blocked"]:
            if req["status"] == "missing":
                issues.append(f"Requires {req['name']}, which is not in your library.")
            elif req["status"] == "outdated":
                issues.append(f"{req['name']} {req['version']} is older than the required {req['min']}.")
        issues += review["warnings"]
        if issues:
            tk.Label(host, text="COMPATIBILITY", bg=PANEL, fg=DIM, font=(FONT, 8, "bold"),
                     anchor="w").pack(fill="x", pady=(14, 5))
            for issue in issues:
                tint = ERROR_BG if review["blocked"] else WARNING_BG
                frame = tk.Frame(host, bg=tint, padx=8, pady=6)
                frame.pack(fill="x", pady=2)
                tk.Label(frame, text=issue, bg=tint, fg=TEXT, font=(FONT, 8), anchor="w",
                         justify="left", wraplength=270).pack(fill="x")

        shared = self._shared_files(uid)
        if shared:
            tk.Label(host, text="SHARED FILES", bg=PANEL, fg=DIM, font=(FONT, 8, "bold"),
                     anchor="w").pack(fill="x", pady=(14, 5))
            tk.Label(host, text=f"Overlaps with {', '.join(shared[:3])}"
                               + (" and others." if len(shared) > 3 else "."),
                     bg=PANEL, fg=MUTED, font=(FONT, 8), anchor="w", justify="left",
                     wraplength=280).pack(fill="x")

        tk.Frame(host, bg=BORDER, height=1).pack(fill="x", pady=14)
        make_button(host, "Delete mod from library", lambda: self._delete_mod(uid),
                    "danger", compact=True).pack(anchor="w")

    def _shared_files(self, uid):
        entry = self.manager.state["mods"].get(uid)
        if not entry:
            return []
        mine = {normalize_rel(item) for item in entry.get("files") or []}
        names = []
        for other_uid, other in self.manager.state["mods"].items():
            if other_uid == uid:
                continue
            if mine & {normalize_rel(item) for item in other.get("files") or []}:
                names.append(other["name"])
        return sorted(names)

    def _refresh_notices(self):
        notices = []
        if not self.manager.game_path or not is_game_dir(self.manager.game_path):
            notices.append(("error", "Game folder is not configured. Set it in Settings before deploying.",
                            ("Open settings", lambda: self.show_page("settings"))))
        blocked = self.manager.blocked_enabled()
        if blocked:
            names = [self.manager.state["mods"][uid]["name"] for uid in blocked]
            text = f"{len(names)} enabled mod(s) cannot be deployed: " + ", ".join(names[:3])
            if len(names) > 3:
                text += " and more"
            notices.append(("warn", text, ("Show issues", lambda: self._set_filter("issues"))))
        if self.manager.state["mods"]:
            missing = self.manager.missing_core_mods()
            if missing:
                names = ", ".join(name for _, name in missing[:5])
                if len(missing) > 5:
                    names += " and more"
                notices.append(("info", f"Core mods not in your library: {names}.", None))
        key = tuple((level, text, action[0] if action else "") for level, text, action in notices)
        if key == self._notice_key:
            return
        self._notice_key = key
        for child in self.notice_host.winfo_children():
            child.destroy()
        for level, text, action in notices:
            colors = {
                "error": (ERROR_BG, ERROR),
                "warn": (WARNING_BG, WARNING),
                "info": (INFO_BG, INFO),
            }
            bg, fg = colors[level]
            frame = tk.Frame(self.notice_host, bg=bg, highlightbackground=BORDER, highlightthickness=0)
            frame.pack(fill="x", pady=(10, 0))
            tk.Frame(frame, bg=fg, width=3).pack(side="left", fill="y")
            tk.Label(frame, text=text, bg=bg, fg=TEXT, font=(FONT, 8), anchor="w",
                     justify="left", wraplength=760).pack(side="left", fill="x", expand=True,
                                                        padx=12, pady=8)
            if action:
                make_button(frame, action[0], action[1], "ghost", compact=True).pack(
                    side="right", padx=8)

    def add_mods(self):
        initial = self.manager.state.get("archives_path") or str(BASE_DIR)
        paths = filedialog.askopenfilenames(
            parent=self.root,
            title="Add mod archives",
            filetypes=[("Mod archives", "*.zip"), ("All files", "*.*")],
            initialdir=initial if os.path.isdir(initial) else str(BASE_DIR),
        )
        if not paths:
            return
        dialog = ProgressDialog(self.root, "Adding mods", "Preparing...", maximum=len(paths))
        imported = []
        errors = []

        def work():
            for index, path in enumerate(paths, 1):
                name = Path(path).name
                self.root.after(0, lambda n=name, i=index: dialog.update_progress(
                    f"Extracting {n}", i - 1, len(paths)))
                try:
                    uid, replaced = self.manager.import_archive(path)
                    imported.append((uid, replaced))
                except ManagerError as error:
                    errors.append(str(error))
                except Exception as error:
                    errors.append(f"{name}: {error}")
            self.root.after(0, lambda: self._import_finished(dialog, imported, errors))

        threading.Thread(target=work, daemon=True).start()

    def _import_finished(self, dialog, imported, errors):
        try:
            dialog.finish()
        except tk.TclError:
            pass
        self._invalidate()
        force = [uid for uid, _ in imported]
        report = self.manager.deploy(force_uids=force) if imported else {}
        for uid, replaced in imported:
            entry = self.manager.state["mods"].get(uid)
            if entry:
                self.log(f"{'Reinstalled' if replaced else 'Added'} {entry['name']} "
                         f"v{entry.get('version') or 'unknown'}.", "ok")
        if report:
            self._log_report(report)
        if imported:
            self.selected_uid = imported[-1][0]
        for error in errors:
            self.log(error, "error")
        if errors:
            shown = "\n".join(errors[:6])
            if len(errors) > 6:
                shown += f"\n... and {len(errors) - 6} more."
            messagebox.showwarning("Some mods were not added", shown, parent=self.root)
        self.refresh()

    def _toggle_mod(self, uid, enabled):
        entry = self.manager.state["mods"].get(uid)
        if not entry:
            return
        dependents = self.manager.enabled_dependents(uid) if not enabled else []
        if dependents:
            names = "\n".join(f"  • {name}" for name in dependents[:8])
            if not messagebox.askyesno(
                "Disable a required mod?",
                f"These enabled mods require {entry['name']}:\n\n{names}\n\n"
                "They may stop working if you disable it. Disable anyway?",
                parent=self.root,
            ):
                self._refresh_row(uid)
                return

        self.root.config(cursor="watch")
        self.root.update_idletasks()
        try:
            result = self.manager.set_enabled(uid, enabled)
        finally:
            self.root.config(cursor="")
        self.selected_uid = uid
        self._invalidate()

        if not result["ok"]:
            self._dependency_dialog(entry, result["problems"])
        else:
            if result["auto"]:
                self.log("Also enabled required mod(s): " + ", ".join(result["auto"]) + ".", "ok")
            if result["report"]:
                self._log_report(result["report"])
            self.log(f"{entry['name']} {'enabled' if enabled else 'disabled'}.", "ok")
        if self.filter_mode == "all":
            for refresher in list(self._row_refreshers.values()):
                refresher()
            self._refresh_count_label()
        else:
            self._refresh_list(keep_scroll=True)
        self._refresh_sidebar()
        self._refresh_notices()
        self._render_detail()

    def _dependency_dialog(self, entry, problems):
        lines = []
        for problem in problems[:8]:
            if problem.get("status") == "outdated":
                lines.append(f"• {problem['name']} {problem.get('version') or '?'} is installed, "
                             f"but {problem.get('min')}+ is required.")
            else:
                lines.append(f"• {problem['name']} is not in your library.")
        detail = "\n".join(lines)
        messagebox.showerror(
            "Required mods are missing",
            f"{entry['name']} was not enabled because its requirements are not met.\n\n{detail}\n\n"
            "Add the missing core mods, then enable it again.",
            parent=self.root,
        )
        self.log(f"{entry['name']} needs: " + ", ".join(p["name"] for p in problems), "warn")

    def _remove_from_profile(self, uid):
        entry = self.manager.state["mods"].get(uid)
        if not entry:
            return
        dependents = self.manager.enabled_dependents(uid)
        warning = ""
        if dependents:
            warning = ("\n\nThese enabled mods require it:\n"
                       + "\n".join(f"  • {name}" for name in dependents[:6]) + "\n")
        if not messagebox.askyesno(
            "Remove from profile?",
            f"Remove {entry['name']} from '{self.manager.active_profile}'?\n\n"
            "The mod stays in your library and its files are removed from the game." + warning,
            parent=self.root,
        ):
            return
        self.root.config(cursor="watch")
        try:
            report = self.manager.remove_from_profile(uid)
        finally:
            self.root.config(cursor="")
        self._invalidate()
        if report:
            self._log_report(report)
        self.log(f"{entry['name']} removed from {self.manager.active_profile}.", "ok")
        self.refresh()

    def _delete_mod(self, uid):
        entry = self.manager.state["mods"].get(uid)
        if not entry:
            return
        dependents = self.manager.enabled_dependents(uid)
        warning = ""
        if dependents:
            warning = ("\n\nThese enabled mods require it:\n"
                       + "\n".join(f"  • {name}" for name in dependents[:6]) + "\n")
        if not messagebox.askyesno(
            "Delete mod?",
            f"Delete {entry['name']} from the library and every profile?\n\n"
            "Its staged files are deleted and its deployed files are removed from the game." + warning,
            parent=self.root,
        ):
            return
        self.root.config(cursor="watch")
        try:
            report = self.manager.remove_mod(uid)
        finally:
            self.root.config(cursor="")
        self._invalidate()
        if report:
            self._log_report(report)
        if self.selected_uid == uid:
            self.selected_uid = None
        self.log(f"{entry['name']} deleted from the library.", "ok")
        self.refresh()

    def _open_nexus(self, uid):
        entry = self.manager.state["mods"].get(uid)
        if entry and entry.get("nexus_id"):
            webbrowser.open_new(f"https://www.nexusmods.com/cyberpunk2077/mods/{entry['nexus_id']}")

    @staticmethod
    def _nexus_files_url(entry):
        base = f"https://www.nexusmods.com/cyberpunk2077/mods/{entry['nexus_id']}?tab=files"
        file_id = str(entry.get("latest_file_id") or "")
        return f"{base}&file_id={file_id}" if file_id else base

    def _update_mod(self, uid, path=None):
        entry = self.manager.state["mods"].get(uid)
        if not entry:
            return
        if path is None:
            path = self.manager.find_update_download(uid)
        if not path:
            latest = entry.get("latest_version") or "?"
            open_page = messagebox.askyesno(
                "Update not downloaded yet",
                f"No zip for {entry['name']} v{latest} was found in your mod archives folder "
                "or Downloads.\n\n"
                "Would you like to open the Nexus Mods page to download it?\n\n"
                f"After the download finishes, click \"Update to v{latest}\" again: the manager "
                "searches those folders, including subfolders, and installs the update "
                "automatically. A download that is still in progress (.crdownload) is not "
                "picked up until it finishes. If your browser saves somewhere else, use "
                "\"Choose zip\" instead.",
                parent=self.root,
            )
            if open_page and entry.get("nexus_id"):
                webbrowser.open_new(self._nexus_files_url(entry))
                self.log(f"Opened the Nexus page for {entry['name']}. Download v{latest}, "
                         "then click Update again.", "info")
            return
        path = Path(path)
        meta = parse_download_name(path.name)
        version = normalize_version(meta.get("version")) or entry.get("latest_version") or "?"
        if not messagebox.askyesno(
            "Install update?",
            f"Update {entry['name']} from v{entry.get('version') or '?'} to v{version}?\n\n"
            f"File: {path.name}\n\n"
            "The mod stays in every profile it belongs to. If it is enabled, its new files "
            "are deployed to the game now.",
            parent=self.root,
        ):
            return
        self.root.config(cursor="watch")
        self.root.update_idletasks()
        error = None
        report = {}
        try:
            report = self.manager.install_update(uid, path)
        except ManagerError as exc:
            error = exc
        finally:
            self.root.config(cursor="")
        if error:
            messagebox.showerror("Update failed", str(error), parent=self.root)
            return
        self._invalidate()
        self.selected_uid = uid
        self.log(f"Updated {entry['name']} to v{version} from {path.name}.", "ok")
        if report:
            self._log_report(report)
        self.refresh()

    def _choose_update_zip(self, uid):
        entry = self.manager.state["mods"].get(uid)
        if not entry:
            return
        folders = self.manager.download_folders()
        initial = str(folders[0]) if folders else str(BASE_DIR)
        selected = filedialog.askopenfilename(
            parent=self.root,
            title=f"Select the update for {entry['name']}",
            filetypes=[("Mod archives", "*.zip")],
            initialdir=initial,
        )
        if selected:
            self._update_mod(uid, selected)

    def _log_report(self, report):
        if not isinstance(report, dict):
            return
        pieces = []
        if report.get("copied"):
            pieces.append(f"{report['copied']} file(s) added")
        if report.get("removed"):
            pieces.append(f"{report['removed']} removed")
        if report.get("blocked"):
            pieces.append(f"{len(report['blocked'])} mod(s) blocked")
        if pieces:
            self.log("Deployment: " + ", ".join(pieces) + ".", "ok" if not report.get("errors") else "warn")
        elif not report.get("errors"):
            self.log("Deployment is already up to date.", "info")
        for error in report.get("errors") or []:
            self.log(error, "error")
            if "Could not" in error:
                messagebox.showwarning(
                    "Deployment incomplete",
                    error + "\n\nClose Cyberpunk 2077 and try again. Files that could not be "
                            "removed are retried on the next deployment.",
                    parent=self.root,
                )

    def check_updates(self):
        if self._checking_updates:
            return
        api_key = (self.manager.state.get("api_key") or "").strip()
        if not api_key:
            messagebox.showinfo(
                "Nexus API key required",
                "Add your Nexus Mods API key in Settings to check installed mods for updates.",
                parent=self.root,
            )
            self.show_page("settings")
            return
        if not any(entry.get("nexus_id") for entry in self.manager.state["mods"].values()):
            self.log("No mods with a Nexus id to check.", "info")
            return
        self._checking_updates = True
        self.updates_btn.configure(text="Checking...")
        self.log("Checking Nexus for updates...", "info")

        def work():
            try:
                results, errors = self.manager.check_updates_once(api_key)
            except Exception as error:
                results, errors = {}, [f"Update check failed: {error}"]
            self.root.after(0, lambda: self._updates_finished(results, errors))

        threading.Thread(target=work, daemon=True).start()

    def _updates_finished(self, results, errors):
        self._checking_updates = False
        self.updates_btn.configure(text="Check updates")
        updates = 0
        now = int(time.time())
        for uid, result in results.items():
            entry = self.manager.state["mods"].get(uid)
            if not entry:
                continue
            entry["update_checked"] = now
            info = result if isinstance(result, dict) else {"version": result}
            latest = normalize_version(info.get("version"))
            installed = normalize_version(entry.get("version"))
            if latest and installed and installed != "unknown" and version_gt(latest, installed):
                entry["latest_version"] = latest
                entry["latest_file_id"] = str(info.get("file_id") or "")
                entry["latest_file_name"] = str(info.get("file_name") or "")
                updates += 1
            else:
                entry["latest_version"] = None
                entry["latest_file_id"] = ""
                entry["latest_file_name"] = ""
        self.manager.save()
        self._invalidate()
        for error in errors:
            self.log(error, "error" if "key" in error.lower() else "warn")
        self.log(f"Update check finished: {updates} update(s) available "
                 f"across {len(results)} mod(s).", "ok" if not errors else "warn")
        self.refresh()

    def _refresh_profile_combo(self):
        names = list(self.manager.state["profiles"].keys())
        self.profile_combo.configure(values=names)
        self.profile_combo.set(self.manager.active_profile)

    def _refresh_sidebar(self):
        self.side_profile_name.configure(text=self.manager.active_profile)
        game = self.manager.game_path
        valid = bool(game and is_game_dir(game))
        count = self.manager.deployed_count()
        if not valid:
            self.side_game_state.configure(text="Not configured", fg=ERROR)
            self.side_game_detail.configure(text="Set the game folder")
        elif count:
            self.side_game_state.configure(text=f"{count} files deployed", fg=SUCCESS)
            self.side_game_detail.configure(text="in the game folder")
        else:
            self.side_game_state.configure(text="Nothing deployed", fg=MUTED)
            self.side_game_detail.configure(text="Enable mods to install")

        self.status_dot.itemconfigure(self.status_dot_id, fill=SUCCESS if valid else ERROR)
        self.status_game.configure(
            text="Game folder ready" if valid else "Game folder not set",
            fg=MUTED if valid else ERROR,
        )
        self._refresh_filter_styles()

    def refresh(self):
        self._invalidate()
        self._refresh_profile_combo()
        self._refresh_sidebar()
        self._refresh_notices()
        self._refresh_list()
        self._render_detail()
        if self.page == "profiles":
            self._render_profiles()

    def _build_profiles_page(self):
        page = tk.Frame(self.content, bg=BG)
        self.pages["profiles"] = page
        top = tk.Frame(page, bg=BG)
        top.pack(fill="x")
        titles = tk.Frame(top, bg=BG)
        titles.pack(side="left", anchor="w")
        self._section_title(titles, "Profiles").pack(anchor="w")
        self._muted(titles, "Independent mod sets. Switching profiles swaps the files in the game folder.").pack(
            anchor="w", pady=(2, 0))
        make_button(top, "New profile", self._new_profile, "primary").pack(side="right")

        intro = tk.Frame(page, bg=INFO_BG, highlightbackground=BORDER, highlightthickness=0)
        intro.pack(fill="x", pady=(16, 14))
        tk.Frame(intro, bg=INFO, width=3).pack(side="left", fill="y")
        tk.Label(intro, text="Switching removes every managed file of the current profile and deploys "
                             "the enabled mods of the new one. An empty profile is an easy way to "
                             "return the game to vanilla.",
                 bg=INFO_BG, fg=TEXT, font=(FONT, 8), anchor="w", justify="left",
                 wraplength=900).pack(fill="x", padx=12, pady=9)

        self.profiles_scroll = ScrollFrame(page, bg=BG)
        self.profiles_scroll.pack(fill="both", expand=True)

    def _render_profiles(self):
        if not hasattr(self, "profiles_scroll"):
            return
        self.profiles_scroll.clear()
        grid = tk.Frame(self.profiles_scroll.inner, bg=BG)
        grid.pack(fill="both", expand=True)
        grid.grid_columnconfigure(0, weight=1)
        grid.grid_columnconfigure(1, weight=1)

        profiles = self.manager.state["profiles"]
        for index, (name, profile) in enumerate(profiles.items()):
            active = name == self.manager.active_profile
            card = tk.Frame(grid, bg=PANEL, padx=16, pady=14,
                            highlightbackground=ACCENT if active else BORDER, highlightthickness=1)
            card.grid(row=index // 2, column=index % 2, sticky="nsew",
                      padx=(0 if index % 2 == 0 else 7, 7 if index % 2 == 0 else 0),
                      pady=(0, 12))
            head = tk.Frame(card, bg=PANEL)
            head.pack(fill="x")
            tk.Label(head, text=name, bg=PANEL, fg=TEXT, font=(FONT, 12, "bold"),
                     anchor="w").pack(side="left")
            if active:
                make_pill(head, "ACTIVE", ACCENT_TEXT, ACCENT).pack(side="right")
            tk.Label(card, text=f"{len(profile['mods'])} mods in profile  ·  "
                                f"{len(profile['enabled'])} enabled",
                     bg=PANEL, fg=MUTED, font=(FONT, 9), anchor="w").pack(fill="x", pady=(4, 0))
            if active:
                tk.Label(card, text=f"{self.manager.deployed_count()} files currently in the game",
                         bg=PANEL, fg=SUCCESS if self.manager.deployed_count() else MUTED,
                         font=(FONT, 8), anchor="w").pack(fill="x", pady=(2, 0))

            buttons = tk.Frame(card, bg=PANEL)
            buttons.pack(fill="x", pady=(12, 0))
            if active:
                tk.Label(buttons, text="Currently deployed", bg=PANEL, fg=ACCENT,
                         font=(FONT, 8, "bold")).pack(side="left")
            else:
                make_button(buttons, "Activate", lambda value=name: self._switch_profile(value),
                            "primary", compact=True).pack(side="left")
            make_button(buttons, "Duplicate", lambda value=name: self._duplicate_profile(value),
                        "ghost", compact=True).pack(side="right")
            make_button(buttons, "Rename", lambda value=name: self._rename_profile(value),
                        "ghost", compact=True).pack(side="right", padx=(0, 4))
            if len(profiles) > 1:
                make_button(buttons, "Delete", lambda value=name: self._delete_profile(value),
                            "ghost", compact=True).pack(side="right", padx=(0, 4))

    def _switch_profile(self, name):
        if name == self.manager.active_profile:
            return
        self.root.config(cursor="watch")
        self.root.update_idletasks()
        try:
            report = self.manager.switch_profile(name)
        except ManagerError as error:
            messagebox.showerror("Could not switch profile", str(error), parent=self.root)
            self.root.config(cursor="")
            return
        finally:
            self.root.config(cursor="")
        self._invalidate()
        self.log(f"Switched to profile '{name}'.", "ok")
        self._log_report(report)
        self.refresh()

    def _new_profile(self):
        dialog = PromptDialog(
            self.root, "New profile", "Name for the new profile.",
            hint="The new profile starts empty and becomes active, so current mod files are removed "
                 "from the game until you enable mods in it.",
            ok_text="Create",
        )
        if not dialog.result:
            return
        try:
            report = self.manager.create_profile(dialog.result, activate=True)
        except ManagerError as error:
            messagebox.showerror("Could not create profile", str(error), parent=self.root)
            return
        self._invalidate()
        self.log(f"Created profile '{dialog.result}'.", "ok")
        self._log_report(report)
        self.refresh()

    def _duplicate_profile(self, name):
        dialog = PromptDialog(self.root, "Duplicate profile", "Name for the copy.",
                              initial=f"{name} copy", ok_text="Duplicate")
        if not dialog.result:
            return
        try:
            self.manager.create_profile(dialog.result, clone_from=name, activate=False)
        except ManagerError as error:
            messagebox.showerror("Could not duplicate profile", str(error), parent=self.root)
            return
        self.log(f"Duplicated '{name}' as '{dialog.result}'.", "ok")
        self._render_profiles()
        self._refresh_profile_combo()

    def _rename_profile(self, name):
        dialog = PromptDialog(self.root, "Rename profile", "New name for this profile.",
                              initial=name, ok_text="Rename")
        if not dialog.result or dialog.result == name:
            return
        try:
            self.manager.rename_profile(name, dialog.result)
        except ManagerError as error:
            messagebox.showerror("Could not rename profile", str(error), parent=self.root)
            return
        self.log(f"Renamed '{name}' to '{dialog.result}'.", "ok")
        self.refresh()

    def _delete_profile(self, name):
        if not messagebox.askyesno(
            "Delete profile?",
            f"Delete profile '{name}'?\n\nIts mod list is discarded, but mods stay in your library.",
            parent=self.root,
        ):
            return
        try:
            report = self.manager.delete_profile(name)
        except ManagerError as error:
            messagebox.showerror("Could not delete profile", str(error), parent=self.root)
            return
        self._invalidate()
        self.log(f"Deleted profile '{name}'.", "ok")
        if report:
            self._log_report(report)
        self.refresh()

    def _build_settings_page(self):
        page = tk.Frame(self.content, bg=BG)
        self.pages["settings"] = page
        top = tk.Frame(page, bg=BG)
        top.pack(fill="x")
        titles = tk.Frame(top, bg=BG)
        titles.pack(side="left", anchor="w")
        self._section_title(titles, "Settings").pack(anchor="w")
        self._muted(titles, "Paths, game version and Nexus Mods access.").pack(anchor="w", pady=(2, 0))
        make_button(top, "Save changes", self._save_settings, "primary").pack(side="right")

        self.settings_scroll = ScrollFrame(page, bg=BG)
        self.settings_scroll.pack(fill="both", expand=True, pady=(16, 0))
        host = self.settings_scroll.inner

        card = self._settings_card(host, "Game folder",
                                   "The Cyberpunk 2077 install folder. Mod files are deployed here, "
                                   "and only files in the deploy manifest are ever touched.")
        row = tk.Frame(card, bg=PANEL)
        row.pack(fill="x")
        self.settings_game_var = tk.StringVar()
        self._bordered_entry(row, self.settings_game_var).pack(side="left", fill="x", expand=True)
        make_button(row, "Browse", self._browse_game, "secondary", compact=True).pack(side="left", padx=(8, 0))
        make_button(row, "Open", lambda: open_path(self.settings_game_var.get()), "ghost",
                    compact=True).pack(side="left", padx=(6, 0))
        self.settings_game_note = tk.Label(card, text="", bg=PANEL, fg=DIM, font=(FONT, 8), anchor="w")
        self.settings_game_note.pack(fill="x", pady=(6, 0))

        card = self._settings_card(host, "Mod archives folder",
                                   "Where your downloaded mod zips are kept. Add mods opens this folder, "
                                   "and Check updates searches it, including subfolders, for downloads "
                                   "that match an installed mod.")
        arch_row = tk.Frame(card, bg=PANEL)
        arch_row.pack(fill="x")
        self.settings_archives_var = tk.StringVar()
        self._bordered_entry(arch_row, self.settings_archives_var).pack(side="left", fill="x", expand=True)
        make_button(arch_row, "Browse", self._browse_archives, "secondary",
                    compact=True).pack(side="left", padx=(8, 0))
        make_button(arch_row, "Open", lambda: open_path(self.settings_archives_var.get().strip()),
                    "ghost", compact=True).pack(side="left", padx=(6, 0))
        self.settings_archives_note = tk.Label(card, text="", bg=PANEL, fg=DIM, font=(FONT, 8),
                                               anchor="w", justify="left", wraplength=880)
        self.settings_archives_note.pack(fill="x", pady=(6, 0))

        card = self._settings_card(host, "Staging library",
                                   "Archives are extracted once into this folder. Toggling a mod copies or "
                                   "removes its files without re-extracting the zip.")
        lib_row = tk.Frame(card, bg=PANEL)
        lib_row.pack(fill="x")
        tk.Label(lib_row, text=str(self.manager.library), bg=PANEL, fg=MUTED, font=(MONO, 8),
                 anchor="w").pack(side="left", fill="x", expand=True)
        make_button(lib_row, "Open", lambda: open_path(self.manager.library), "ghost",
                    compact=True).pack(side="right")

        card = self._settings_card(host, "Compatibility",
                                   "Used to warn about mods tagged for other game versions. Required "
                                   "framework versions are checked automatically.")
        gamever_row = tk.Frame(card, bg=PANEL)
        gamever_row.pack(fill="x")
        tk.Label(gamever_row, text="Game version", bg=PANEL, fg=MUTED, font=(FONT, 9),
                 width=14, anchor="w").pack(side="left")
        self.settings_gamever_var = tk.StringVar(value="2.5")
        self.gamever_combo = ttk.Combobox(gamever_row, textvariable=self.settings_gamever_var,
                                          state="readonly", style="NCM.TCombobox", width=10,
                                          values=["2.5", "2.4", "2.3", "2.21", "2.2", "2.1", "2.0"])
        self.gamever_combo.pack(side="left")

        card = self._settings_card(host, "Nexus Mods API key",
                                   "Optional. Only used by Check updates; the manager works offline.")
        key_row = tk.Frame(card, bg=PANEL)
        key_row.pack(fill="x")
        self.settings_api_var = tk.StringVar()
        self.api_entry_box = self._bordered_entry(key_row, self.settings_api_var, show="\u2022")
        self.api_entry_box.pack(side="left", fill="x", expand=True)
        self.api_show_btn = make_button(key_row, "Show", self._toggle_api_visibility, "secondary",
                                        compact=True)
        self.api_show_btn.pack(side="left", padx=(8, 0))
        link = tk.Label(card, text="Get a personal API key from Nexus Mods", bg=PANEL, fg=INFO,
                        font=(FONT, 8, "underline"), anchor="w", cursor="hand2")
        link.pack(fill="x", pady=(6, 0))
        link.bind("<Button-1>", lambda event: webbrowser.open_new(
            "https://next.nexusmods.com/settings/api-keys"))

        card = self._settings_card(host, "Maintenance",
                                   "Redeploy rewrites every enabled file of the active profile and "
                                   "restores/removes anything no longer enabled.")
        actions = tk.Frame(card, bg=PANEL)
        actions.pack(fill="x")
        make_button(actions, "Redeploy active profile", self._redeploy, "secondary",
                    compact=True).pack(side="left")
        make_button(actions, "Open data folder", lambda: open_path(BASE_DIR), "ghost",
                    compact=True).pack(side="left", padx=(8, 0))
        self.settings_status = tk.Label(card, text="", bg=PANEL, fg=MUTED, font=(FONT, 8), anchor="w")
        self.settings_status.pack(fill="x", pady=(10, 0))

        tk.Frame(host, bg=BG, height=12).pack(fill="x")

    def _settings_card(self, parent, title, description):
        card = tk.Frame(parent, bg=PANEL, padx=18, pady=16, highlightbackground=BORDER,
                        highlightthickness=1)
        card.pack(fill="x", pady=(0, 12))
        tk.Label(card, text=title, bg=PANEL, fg=TEXT, font=(FONT, 11, "bold"), anchor="w").pack(fill="x")
        tk.Label(card, text=description, bg=PANEL, fg=MUTED, font=(FONT, 8), anchor="w",
                 justify="left", wraplength=880).pack(fill="x", pady=(2, 12))
        return card

    def _load_settings_fields(self):
        self.settings_game_var.set(self.manager.state.get("game_path") or "")
        self.settings_archives_var.set(self.manager.state.get("archives_path") or "")
        self.settings_api_var.set(self.manager.state.get("api_key") or "")
        self.settings_gamever_var.set(self.manager.state.get("game_version") or "2.5")
        self._update_game_note()
        self._update_archives_note()
        self.settings_status.configure(text="")

    def _update_game_note(self):
        path = self.settings_game_var.get().strip()
        if not path:
            self.settings_game_note.configure(text="No game folder selected.", fg=WARNING)
        elif is_game_dir(path):
            self.settings_game_note.configure(text="Cyberpunk 2077 folder looks valid.", fg=SUCCESS)
        else:
            self.settings_game_note.configure(
                text="Could not find bin/x64 here. Select the folder that contains the game executable.",
                fg=ERROR)

    def _update_archives_note(self):
        path = self.settings_archives_var.get().strip().strip('"')
        if not path:
            self.settings_archives_note.configure(
                text="No folder selected. Add mods will open the app folder instead.", fg=WARNING)
            return
        folder = Path(path)
        if not folder.is_dir():
            self.settings_archives_note.configure(text="This folder does not exist.", fg=ERROR)
            return
        try:
            count = sum(1 for _ in folder.glob("*.zip"))
        except OSError:
            count = 0
        if count:
            label = "1 archive" if count == 1 else f"{count} archives"
            self.settings_archives_note.configure(
                text=f"Folder found: {label} directly in it. Subfolders are searched too.",
                fg=SUCCESS)
        else:
            self.settings_archives_note.configure(
                text="Folder found. No zips directly in it; subfolders are searched too.", fg=MUTED)

    def _browse_game(self):
        initial = self.settings_game_var.get() or str(BASE_DIR)
        folder = filedialog.askdirectory(parent=self.root, title="Select Cyberpunk 2077 folder",
                                         initialdir=initial if os.path.isdir(initial) else str(BASE_DIR))
        if folder:
            self.settings_game_var.set(folder)
            self._update_game_note()

    def _browse_archives(self):
        initial = self.settings_archives_var.get() or str(BASE_DIR)
        folder = filedialog.askdirectory(parent=self.root, title="Select your mod archive folder",
                                         initialdir=initial if os.path.isdir(initial) else str(BASE_DIR))
        if folder:
            self.settings_archives_var.set(folder)
            self._update_archives_note()

    def _toggle_api_visibility(self):
        entry = self.api_entry_box.entry
        if entry.cget("show"):
            entry.configure(show="")
            self.api_show_btn.configure(text="Hide")
        else:
            entry.configure(show="\u2022")
            self.api_show_btn.configure(text="Show")

    def _save_settings(self):
        game = self.settings_game_var.get().strip().strip('"')
        previous_game = self.manager.state.get("game_path") or ""
        try:
            resolved = self.manager.set_game_path(game)
        except ManagerError as error:
            messagebox.showerror("Invalid game folder", str(error), parent=self.root)
            return
        changed = resolved != previous_game
        archives = self.settings_archives_var.get().strip().strip('"')
        self.settings_archives_var.set(archives)
        self.manager.state["archives_path"] = archives
        self.manager.state["game_version"] = self.settings_gamever_var.get() or "2.5"
        self.manager.state["api_key"] = self.settings_api_var.get().strip()
        self.manager.save()

        if changed:
            force = list(self.manager.profile().get("enabled") or [])
            self.root.config(cursor="watch")
            try:
                report = self.manager.deploy(force_uids=force)
            finally:
                self.root.config(cursor="")
            self._log_report(report)
        self._update_game_note()
        self._update_archives_note()
        if archives and not os.path.isdir(archives):
            self.settings_status.configure(
                text="Saved, but the mod archives folder could not be found.", fg=WARNING)
        else:
            self.settings_status.configure(text="Settings saved.", fg=SUCCESS)
        self.log("Settings saved.", "ok")
        self.refresh()

    def _redeploy(self):
        prof = self.manager.profile() or {"enabled": []}
        force = list(prof.get("enabled") or [])
        self.root.config(cursor="watch")
        self.root.update_idletasks()
        try:
            report = self.manager.deploy(force_uids=force)
        finally:
            self.root.config(cursor="")
        self._invalidate()
        self._log_report(report)
        self.settings_status.configure(
            text=f"Redeployed {report.get('copied', 0)} file(s); {report.get('removed', 0)} removed.",
            fg=SUCCESS if not report.get("errors") else WARNING,
        )
        self.refresh()

    def _first_run(self):
        if self.manager.game_path and is_game_dir(self.manager.game_path):
            return
        dialog = tk.Toplevel(self.root)
        dialog.withdraw()
        dialog.title("Welcome")
        dialog.configure(bg=BG)
        dialog.resizable(False, False)
        dialog.transient(self.root)
        result = {"path": "", "api": ""}

        outer = tk.Frame(dialog, bg=BG, padx=26, pady=24)
        outer.pack(fill="both", expand=True)
        tk.Label(outer, text="Set up your mod library", bg=BG, fg=TEXT,
                 font=(FONT, 15, "bold"), anchor="w").pack(fill="x")
        tk.Label(outer, text="Choose your Cyberpunk 2077 install folder. The manager only adds or "
                             "removes files it deployed, so an existing modded game is safe.",
                 bg=BG, fg=MUTED, font=(FONT, 9), anchor="w", justify="left",
                 wraplength=460).pack(fill="x", pady=(4, 16))

        tk.Label(outer, text="GAME FOLDER", bg=BG, fg=DIM, font=(FONT, 7, "bold"),
                 anchor="w").pack(fill="x")
        path_row = tk.Frame(outer, bg=BG)
        path_row.pack(fill="x", pady=(4, 4))
        path_var = tk.StringVar()
        self._bordered_entry(path_row, path_var).pack(side="left", fill="x", expand=True)
        note = tk.Label(outer, text="", bg=BG, fg=ERROR, font=(FONT, 8), anchor="w")
        note.pack(fill="x")

        def browse():
            folder = filedialog.askdirectory(parent=dialog, title="Select Cyberpunk 2077 folder")
            if folder:
                path_var.set(folder)

        make_button(path_row, "Browse", browse, "secondary", compact=True).pack(side="left", padx=(8, 0))

        tk.Label(outer, text="NEXUS API KEY (OPTIONAL)", bg=BG, fg=DIM, font=(FONT, 7, "bold"),
                 anchor="w").pack(fill="x", pady=(14, 0))
        api_var = tk.StringVar()
        self._bordered_entry(outer, api_var, show="\u2022").pack(fill="x", pady=(4, 0))
        tk.Label(outer, text="Only needed for update checks. You can add it later in Settings.",
                 bg=BG, fg=DIM, font=(FONT, 8), anchor="w").pack(fill="x", pady=(4, 0))

        buttons = tk.Frame(outer, bg=BG)
        buttons.pack(fill="x", pady=(20, 0))

        def cancel():
            dialog.destroy()

        def confirm():
            folder = path_var.get().strip().strip('"')
            if not is_game_dir(folder):
                note.configure(text="That folder does not contain bin/x64. Select the Cyberpunk 2077 folder.")
                return
            result["path"] = folder
            result["api"] = api_var.get().strip()
            dialog.destroy()

        make_button(buttons, "Continue", confirm, "primary").pack(side="right")
        make_button(buttons, "Quit", cancel, "ghost").pack(side="right", padx=(0, 8))
        path_var.set(str(self.manager.game_path or ""))
        dialog.protocol("WM_DELETE_WINDOW", cancel)
        centered(dialog, self.root, width=540)
        dialog.deiconify()
        dialog.grab_set()
        dialog.wait_window(dialog)

        if not result["path"]:
            self.root.destroy()
            return
        try:
            self.manager.set_game_path(result["path"])
        except ManagerError as error:
            messagebox.showerror("Invalid game folder", str(error), parent=self.root)
            self.root.destroy()
            return
        if result["api"]:
            self.manager.state["api_key"] = result["api"]
        self.manager.save()
        self.log("Game folder configured: " + result["path"], "ok")
        self.refresh()



def main():
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    root = tk.Tk()
    root.withdraw()
    try:
        app = App(root)
    except Exception:
        details = traceback.format_exc()
        try:
            CRASH_LOG.write_text(details, encoding="utf-8")
        except OSError:
            pass
        try:
            messagebox.showerror(
                APP_TITLE,
                "The manager could not start.\n\n" + details[-1200:] +
                f"\n\nDetails were written to {CRASH_LOG}.",
            )
        finally:
            root.destroy()
        return
    root.deiconify()
    root.mainloop()


if __name__ == "__main__":
    main()
