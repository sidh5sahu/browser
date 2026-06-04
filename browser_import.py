"""
browser_import.py - Import history and saved passwords from Chrome, Edge, Firefox.

History: read from SQLite databases on disk.
Passwords: read from Chrome/Edge (Windows DPAPI-encrypted), Firefox (profiles.ini + logins.json).

NOTE: Passwords are stored ONLY in memory and never written to disk, to
maintain the privacy-first philosophy of this browser.
"""

import os
import json
import sqlite3
import shutil
import tempfile
import base64
from datetime import datetime, timedelta

# ──────────────────────────────────────────────────
# Paths for browser profiles (Windows)
# ──────────────────────────────────────────────────
APPDATA_LOCAL = os.environ.get("LOCALAPPDATA", "")
APPDATA_ROAMING = os.environ.get("APPDATA", "")

BROWSER_PROFILES = {
    "Chrome": {
        "history": os.path.join(APPDATA_LOCAL, r"Google\Chrome\User Data\Default\History"),
        "login":   os.path.join(APPDATA_LOCAL, r"Google\Chrome\User Data\Default\Login Data"),
        "key":     os.path.join(APPDATA_LOCAL, r"Google\Chrome\User Data\Local State"),
    },
    "Edge": {
        "history": os.path.join(APPDATA_LOCAL, r"Microsoft\Edge\User Data\Default\History"),
        "login":   os.path.join(APPDATA_LOCAL, r"Microsoft\Edge\User Data\Default\Login Data"),
        "key":     os.path.join(APPDATA_LOCAL, r"Microsoft\Edge\User Data\Local State"),
    },
    "Firefox": {
        "profiles_dir": os.path.join(APPDATA_ROAMING, r"Mozilla\Firefox\Profiles"),
    },
}


def _chrome_time_to_datetime(chrome_ts):
    """Convert Chrome/Edge timestamp (microseconds since 1601-01-01) to datetime."""
    if chrome_ts and chrome_ts > 0:
        epoch_start = datetime(1601, 1, 1)
        return epoch_start + timedelta(microseconds=chrome_ts)
    return None


def _copy_locked_db(db_path):
    """Copy a locked SQLite file to a temp file so we can read it."""
    if not os.path.exists(db_path):
        return None
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".db")
    tmp.close()
    shutil.copy2(db_path, tmp.name)
    return tmp.name


# ══════════════════════════════════════════════════
#  HISTORY IMPORT
# ══════════════════════════════════════════════════
def import_chrome_history(browser_name="Chrome", limit=500):
    """Return a list of dicts: [{url, title, visit_time, browser}, ...]"""
    profile = BROWSER_PROFILES.get(browser_name, {})
    db_path = profile.get("history")
    if not db_path or not os.path.exists(db_path):
        return []

    tmp_path = _copy_locked_db(db_path)
    if not tmp_path:
        return []

    results = []
    try:
        conn = sqlite3.connect(tmp_path)
        cursor = conn.cursor()
        cursor.execute("""
            SELECT url, title, last_visit_time
            FROM urls
            ORDER BY last_visit_time DESC
            LIMIT ?
        """, (limit,))
        for url, title, ts in cursor.fetchall():
            dt = _chrome_time_to_datetime(ts)
            results.append({
                "url": url,
                "title": title or url,
                "visit_time": dt.strftime("%Y-%m-%d %H:%M") if dt else "",
                "browser": browser_name,
            })
        conn.close()
    except Exception as e:
        print(f"[Import] Error reading {browser_name} history: {e}")
    finally:
        os.unlink(tmp_path)

    return results


def import_firefox_history(limit=500):
    """Read Firefox places.sqlite for history."""
    profiles_dir = BROWSER_PROFILES["Firefox"].get("profiles_dir", "")
    if not os.path.isdir(profiles_dir):
        return []

    # Find the default profile directory
    profile_dir = None
    for name in os.listdir(profiles_dir):
        full = os.path.join(profiles_dir, name)
        if os.path.isdir(full) and name.endswith(".default-release"):
            profile_dir = full
            break
    if not profile_dir:
        # Fallback to any profile
        for name in os.listdir(profiles_dir):
            full = os.path.join(profiles_dir, name)
            if os.path.isdir(full):
                profile_dir = full
                break
    if not profile_dir:
        return []

    db_path = os.path.join(profile_dir, "places.sqlite")
    tmp_path = _copy_locked_db(db_path)
    if not tmp_path:
        return []

    results = []
    try:
        conn = sqlite3.connect(tmp_path)
        cursor = conn.cursor()
        cursor.execute("""
            SELECT p.url, p.title, h.visit_date
            FROM moz_places p
            JOIN moz_historyvisits h ON p.id = h.place_id
            ORDER BY h.visit_date DESC
            LIMIT ?
        """, (limit,))
        for url, title, ts in cursor.fetchall():
            if ts:
                dt = datetime(1970, 1, 1) + timedelta(microseconds=ts)
                dt_str = dt.strftime("%Y-%m-%d %H:%M")
            else:
                dt_str = ""
            results.append({
                "url": url,
                "title": title or url,
                "visit_time": dt_str,
                "browser": "Firefox",
            })
        conn.close()
    except Exception as e:
        print(f"[Import] Error reading Firefox history: {e}")
    finally:
        os.unlink(tmp_path)

    return results


def get_all_history(limit=500):
    """Aggregate history from Chrome, Edge, Firefox."""
    history = []
    history.extend(import_chrome_history("Chrome", limit))
    history.extend(import_chrome_history("Edge", limit))
    history.extend(import_firefox_history(limit))
    # Sort by visit_time descending
    history.sort(key=lambda x: x.get("visit_time", ""), reverse=True)
    return history


# ══════════════════════════════════════════════════
#  PASSWORD IMPORT  (Windows DPAPI for Chrome/Edge)
# ══════════════════════════════════════════════════
def _get_chrome_master_key(browser_name="Chrome"):
    """Extract the AES master key from Chrome/Edge Local State using DPAPI."""
    try:
        import win32crypt
        from Crypto.Cipher import AES
    except ImportError:
        print("[Import] win32crypt or pycryptodome not installed. Cannot decrypt passwords.")
        return None

    local_state_path = BROWSER_PROFILES.get(browser_name, {}).get("key")
    if not local_state_path or not os.path.exists(local_state_path):
        return None

    try:
        with open(local_state_path, "r", encoding="utf-8") as f:
            local_state = json.load(f)
        encrypted_key = base64.b64decode(local_state["os_crypt"]["encrypted_key"])
        # Remove 'DPAPI' prefix (first 5 bytes)
        encrypted_key = encrypted_key[5:]
        master_key = win32crypt.CryptUnprotectData(encrypted_key, None, None, None, 0)[1]
        return master_key
    except Exception as e:
        print(f"[Import] Could not get {browser_name} master key: {e}")
        return None


def _decrypt_password(encrypted_value, master_key):
    """Decrypt a Chrome/Edge password blob."""
    try:
        import win32crypt
        from Crypto.Cipher import AES
    except ImportError:
        return ""

    try:
        if encrypted_value[:3] == b"v10" or encrypted_value[:3] == b"v11":
            # AES-GCM decryption
            nonce = encrypted_value[3:15]
            ciphertext = encrypted_value[15:-16]
            tag = encrypted_value[-16:]
            cipher = AES.new(master_key, AES.MODE_GCM, nonce=nonce)
            return cipher.decrypt_and_verify(ciphertext, tag).decode("utf-8", errors="replace")
        else:
            # Older DPAPI
            return win32crypt.CryptUnprotectData(encrypted_value, None, None, None, 0)[1].decode("utf-8", errors="replace")
    except Exception:
        return ""


def import_chrome_passwords(browser_name="Chrome"):
    """Return list of dicts: [{url, username, password, browser}, ...]"""
    master_key = _get_chrome_master_key(browser_name)

    profile = BROWSER_PROFILES.get(browser_name, {})
    db_path = profile.get("login")
    if not db_path or not os.path.exists(db_path):
        return []

    tmp_path = _copy_locked_db(db_path)
    if not tmp_path:
        return []

    results = []
    try:
        conn = sqlite3.connect(tmp_path)
        cursor = conn.cursor()
        cursor.execute("SELECT origin_url, username_value, password_value FROM logins")
        for url, username, encrypted_pw in cursor.fetchall():
            password = ""
            if master_key and encrypted_pw:
                password = _decrypt_password(encrypted_pw, master_key)
            results.append({
                "url": url,
                "username": username,
                "password": password,
                "browser": browser_name,
            })
        conn.close()
    except Exception as e:
        print(f"[Import] Error reading {browser_name} passwords: {e}")
    finally:
        os.unlink(tmp_path)

    return results


def import_firefox_passwords():
    """Read Firefox logins.json (passwords are NSS-encrypted, shown as masked)."""
    profiles_dir = BROWSER_PROFILES["Firefox"].get("profiles_dir", "")
    if not os.path.isdir(profiles_dir):
        return []

    profile_dir = None
    for name in os.listdir(profiles_dir):
        full = os.path.join(profiles_dir, name)
        if os.path.isdir(full) and name.endswith(".default-release"):
            profile_dir = full
            break
    if not profile_dir:
        for name in os.listdir(profiles_dir):
            full = os.path.join(profiles_dir, name)
            if os.path.isdir(full):
                profile_dir = full
                break
    if not profile_dir:
        return []

    logins_path = os.path.join(profile_dir, "logins.json")
    if not os.path.exists(logins_path):
        return []

    results = []
    try:
        with open(logins_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        for login in data.get("logins", []):
            results.append({
                "url": login.get("hostname", ""),
                "username": login.get("encryptedUsername", "(encrypted)"),
                "password": "(encrypted — Firefox NSS)",
                "browser": "Firefox",
            })
    except Exception as e:
        print(f"[Import] Error reading Firefox passwords: {e}")

    return results


def get_all_passwords():
    """Aggregate passwords from Chrome, Edge, Firefox."""
    passwords = []
    passwords.extend(import_chrome_passwords("Chrome"))
    passwords.extend(import_chrome_passwords("Edge"))
    passwords.extend(import_firefox_passwords())
    return passwords
