from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from .. import db, license as L, security

router = APIRouter(prefix="/api", tags=["licence"])


class LicenceIn(BaseModel):
    licence: str = Field(min_length=20, max_length=4000)


@router.get("/license/status")
def activation_status():
    """Public: the activation screen needs the Client ID before anyone signs in."""
    with db.conn() as c:
        st = L.current(c)
    return {k: st[k] for k in ("client_id", "blocking", "message")}


@router.post("/license/activate")
def activate(body: LicenceIn, request: Request):
    """Public, but only while AirCast is not activated. Renewals go through Admin > Licence."""
    with db.conn() as c:
        if not L.current(c)["blocking"]:
            raise HTTPException(409, "Already activated. An administrator can renew in Admin > Licence.")
        L.install(c, body.licence, None, security.client_ip(request))
    return {"ok": True}


@router.get("/license")
def licence_summary(user=Depends(security.require_user)):
    """For the banner every signed-in user sees."""
    with db.conn() as c:
        return L.public(L.current(c))


@router.get("/admin/license")
def licence_detail(user=Depends(security.require_admin)):
    with db.conn() as c:
        return L.current(c)


@router.put("/admin/license")
def install_licence(body: LicenceIn, request: Request, user=Depends(security.require_admin)):
    with db.conn() as c:
        return L.install(c, body.licence, user, security.client_ip(request))
