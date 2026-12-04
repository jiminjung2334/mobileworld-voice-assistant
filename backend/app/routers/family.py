"""가족 API: 구성원 관리(보호자), 초대 번호, 연결 동의·해제·공유 범위(구성원 본인). 소유: backend-engineer."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict

from ..core import deps
from ..core.deps import Actor
from ..services import family

router = APIRouter(prefix="/api", tags=["family"])
guardian = deps.require_roles("guardian")
member = deps.require_roles("senior", "child", "general")


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class MemberIn(_Body):
    member_role: str = ""
    display_name: str = ""
    relation_label: str | None = None
    guardian_title: str | None = None
    child_age_band: str | None = None
    guardian_consent: bool = False


class MemberPatch(_Body):
    display_name: str | None = None
    relation_label: str | None = None
    guardian_title: str | None = None
    child_age_band: str | None = None


class ShareIn(_Body):
    orders: bool | None = None
    health: bool | None = None
    memory: bool | None = None
    spending: bool | None = None


class AcceptIn(_Body):
    share: ShareIn | None = None


@router.get("/family")
def get_family(conn=Depends(deps.get_db), actor: Actor = Depends(deps.current_actor)):
    return family.family_view(conn, actor)


@router.post("/family/members", status_code=201)
def add_member(body: MemberIn, request: Request, conn=Depends(deps.get_db), actor: Actor = Depends(guardian)):
    return {"member": family.add_member(conn, request.app.state.settings, actor, body.model_dump())}


@router.get("/family/members/{member_id}")
def get_member(member_id: int, conn=Depends(deps.get_db), actor: Actor = Depends(guardian)):
    return {"member": family.member_view(conn, family.get_member(conn, actor, member_id))}


@router.patch("/family/members/{member_id}")
def patch_member(member_id: int, body: MemberPatch, conn=Depends(deps.get_db), actor: Actor = Depends(guardian)):
    return {"member": family.update_member(conn, actor, member_id, body.model_dump(exclude_unset=True))}


@router.delete("/family/members/{member_id}")
def delete_member(member_id: int, conn=Depends(deps.get_db), actor: Actor = Depends(guardian)):
    family.remove_member(conn, actor, member_id)
    return {"ok": True}


@router.post("/family/members/{member_id}/invite", status_code=201)
def issue_invite(member_id: int, request: Request, conn=Depends(deps.get_db), actor: Actor = Depends(guardian)):
    return {"invite": family.issue_invite(conn, request.app.state.settings, actor, member_id)}


@router.delete("/family/members/{member_id}/invite")
def revoke_invite(member_id: int, conn=Depends(deps.get_db), actor: Actor = Depends(guardian)):
    return {"ok": True, "revoked": family.revoke_invite(conn, actor, member_id)}


@router.get("/family/members/{member_id}/sessions")
def member_sessions(member_id: int, conn=Depends(deps.get_db), actor: Actor = Depends(guardian)):
    return {"sessions": family.member_sessions(conn, actor, member_id)}


@router.delete("/family/members/{member_id}/sessions")
def revoke_member_sessions(member_id: int, conn=Depends(deps.get_db), actor: Actor = Depends(guardian)):
    return {"ok": True, "revoked": family.revoke_member_sessions(conn, actor, member_id)}


# ---- 구성원 본인
@router.get("/me/family-links")
def my_links(conn=Depends(deps.get_db), actor: Actor = Depends(member)):
    return {"links": family.my_links(conn, actor)}


@router.post("/me/family-links/{link_id}/accept")
def accept(link_id: int, body: AcceptIn, request: Request, conn=Depends(deps.get_db), actor: Actor = Depends(member)):
    share = body.share.model_dump() if body.share else None
    return {"link": family.accept_link(conn, request.app.state.settings, actor, link_id, share)}


@router.post("/me/family-links/{link_id}/decline")
def decline(link_id: int, conn=Depends(deps.get_db), actor: Actor = Depends(member)):
    family.end_link_by_member(conn, actor, link_id, declined=True)
    return {"ok": True}


@router.post("/me/family-links/{link_id}/unlink")
def unlink(link_id: int, conn=Depends(deps.get_db), actor: Actor = Depends(member)):
    family.end_link_by_member(conn, actor, link_id, declined=False)
    return {"ok": True}


@router.get("/me/family-links/{link_id}/sharing")
def get_sharing(link_id: int, conn=Depends(deps.get_db), actor: Actor = Depends(member)):
    m = family.my_link_or_404(conn, actor, link_id)
    return {"sharing": family.access.scopes_of(conn, m["id"]), "editable": m["member_role"] != "child"}


@router.put("/me/family-links/{link_id}/sharing")
def put_sharing(link_id: int, body: ShareIn, conn=Depends(deps.get_db), actor: Actor = Depends(member)):
    return {"sharing": family.set_sharing(conn, actor, link_id, body.model_dump(exclude_unset=True))}
