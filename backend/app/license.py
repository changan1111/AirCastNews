"""Licence check, the same scheme as ClipStage: an Ed25519-signed key tied to this computer's Client ID.

The key is  base64url(JSON {"c": client id, "e": "YYYY-MM-DD" or "", "f": [...]}) + "." + base64url(signature).
It is pasted once, in the installer or on the activation screen. Without a valid key only signing in and activation work."""
import base64
import hashlib
import json
import re
import sys
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from fastapi import HTTPException

from . import audit, db

PUBLIC_KEY = "OFfnrjTzsUe5KFcpenyrhFfG7tDEJV5ihAxSxgkvJ3c="   # written by the AirCast vendor tool: keygen.py init
WARN_DAYS = 30


class LicenseError(Exception):
    pass


def _real_today() -> date:
    return date.today()


@lru_cache(maxsize=1)
def _machine() -> str:
    """This computer's own id, or '' inside a container (there the installation's id in the database is used)."""
    if sys.platform == "win32":
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography", 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
            return str(winreg.QueryValueEx(k, "MachineGuid")[0])
    if sys.platform == "darwin":
        import subprocess
        out = subprocess.run(["/usr/sbin/ioreg", "-rd1", "-c", "IOPlatformExpertDevice"], capture_output=True, text=True, timeout=10).stdout
        return re.search(r'"IOPlatformUUID" = "([^"]+)"', out).group(1)
    if Path("/.dockerenv").exists():
        return ""
    p = Path("/etc/machine-id")
    return p.read_text().strip() if p.exists() else ""


def _client_id(row) -> str:
    h = hashlib.sha256(("aircast:" + (_machine() or row["install_id"])).encode()).hexdigest()[:16].upper()
    return "AC-" + "-".join(h[i:i + 4] for i in range(0, 16, 4))


def verify(key: str, client_id: str) -> dict:
    try:
        body, sig = ["".join(x.split()) for x in (key or "").split(".")]
        raw = base64.urlsafe_b64decode(body)
        Ed25519PublicKey.from_public_bytes(base64.b64decode(PUBLIC_KEY)).verify(base64.urlsafe_b64decode(sig), raw)
        lic = json.loads(raw)
        expires = date.fromisoformat(lic["e"]) if lic["e"] else None
        owner = lic["c"]
    except Exception:
        raise LicenseError("The licence key is not valid")
    if owner != client_id:
        raise LicenseError("This key belongs to another machine")
    return {"expires": expires}


# ------------------------------------------------------------------ this installation's state
def _row(c):
    return c.execute("SELECT * FROM license_state WHERE id=1").fetchone()


def effective_today(c, row=None):
    """Today, but never earlier than the latest date this installation has seen: setting the clock back gains nothing."""
    row = row or _row(c)
    real = _real_today()
    if real > row["last_seen"]:
        c.execute("UPDATE license_state SET last_seen=%s WHERE id=1", (real,))
        return real, False
    return row["last_seen"], real < row["last_seen"] - timedelta(days=1)


def current(c=None):
    """The licence state of this installation, plain data for the API and the checks."""
    if c is None:
        with db.conn() as cc:
            return current(cc)
    row = _row(c)
    today, rolled_back = effective_today(c, row)
    out = {"enforced": bool(PUBLIC_KEY), "state": "not_configured", "blocking": False, "message": "", "expires": None, "days_left": None,
           "client_id": _client_id(row), "installed_at": row["installed_at"],
           "clock_warning": ("The computer's clock is earlier than a date AirCast has already seen. Dates are counted from the later one." if rolled_back else None)}
    if not PUBLIC_KEY:
        return out
    if not row["licence"]:
        out.update(state="unlicensed", blocking=True, message="AirCast is not activated.")
        return out
    try:
        expires = verify(row["licence"], out["client_id"])["expires"]
    except LicenseError as e:
        out.update(state="invalid", blocking=True, message="%s." % e)
        return out
    out.update(state="valid", message="Activated.")
    if expires:
        left = (expires - today).days
        out.update(expires=expires.isoformat(), days_left=left)
        if left < 0:
            out.update(state="expired", blocking=True, message="The licence expired on %s." % expires.isoformat())
        elif left <= WARN_DAYS:
            out.update(state="expiring", message="The licence expires on %s (%d days left). Ask your supplier for a renewal." % (expires.isoformat(), left))
    return out


def public(st):
    """What every signed-in user may see (banner)."""
    return {k: st[k] for k in ("enforced", "state", "blocking", "message", "expires", "days_left", "clock_warning")}


def install(c, key, user=None, ip=None):
    """Store a key, only if it is genuine, for THIS machine and not expired."""
    row = _row(c)
    try:
        expires = verify(key, _client_id(row))["expires"]
        if expires and expires < effective_today(c, row)[0]:
            raise LicenseError("The licence expired on %s" % expires.isoformat())
    except LicenseError as e:
        raise HTTPException(422, "%s." % e)
    c.execute("UPDATE license_state SET licence=%s, installed_at=now(), installed_by=%s WHERE id=1", (key.strip(), user["id"] if user else None))
    audit.log(c, "license.installed", user=user, ip=ip, detail={"expires": expires.isoformat() if expires else None})
    return current(c)


# ------------------------------------------------------------------ enforcement
def require_licensed():
    """FastAPI dependency for the actions a lapsed licence switches off (new exports, instant clips, publishing)."""
    with db.conn() as c:
        st = current(c)
    if st["blocking"]:
        raise HTTPException(403, {"code": "license_required", "message": st["message"]})
