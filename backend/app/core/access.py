"""가족 사이의 접근 권한(PR-12~15). "보호자가 구성원의 무엇을 볼 수 있는가"를 한 곳에서 정한다.

- 연결이 active 가 아니면(초대만 함, 본인 동의 전, 해제됨) 보호자는 구성원의 정보를 볼 수 없다.
- 볼 수 있는 범위(scope)는 구성원 본인이 정한다: orders / health / memory / spending. 기본은 전부 꺼짐.
- 아동은 보호자가 관리하므로 범위가 항상 켜져 있다(아동이 끌 수 없다).
- 다른 가족의 사용자는 "없는 것"처럼 404 로 답한다(있는지조차 알려 주지 않는다).
- 다른 사람의 정보를 보면 access_log 에 한 줄 남는다(구성원이 볼 수 있다 — PR-35).
"""
from __future__ import annotations

from . import audit, clock, errors

SCOPES = ("orders", "health", "memory", "spending")


def family_of_guardian(conn, guardian_user_id: int):
    return conn.execute("SELECT * FROM families WHERE owner_user_id = ?", (guardian_user_id,)).fetchone()


def member_link(conn, guardian_user_id: int, member_user_id: int):
    """보호자와 구성원이 같은 가족이면 구성원의 family_members 줄(해제된 것 제외), 아니면 None."""
    return conn.execute(
        """SELECT m.* FROM family_members m
           JOIN family_members g ON g.family_id = m.family_id AND g.user_id = ? AND g.member_role = 'guardian' AND g.status = 'active'
           WHERE m.user_id = ? AND m.status <> 'unlinked' AND m.member_role <> 'guardian'""",
        (guardian_user_id, member_user_id)).fetchone()


def scopes_of(conn, member_id: int) -> dict:
    m = conn.execute("SELECT member_role FROM family_members WHERE id = ?", (member_id,)).fetchone()
    if m and m["member_role"] == "child":
        return {s: True for s in SCOPES}
    on = {r["scope"] for r in conn.execute("SELECT scope FROM sharing_scopes WHERE member_id = ? AND enabled = 1", (member_id,))}
    return {s: s in on for s in SCOPES}


def set_scopes(conn, member_id: int, scopes: dict, by_user_id: int) -> dict:
    """공유 범위를 바꾼다(구성원 본인만 부르게 라우터가 막는다). 모르는 이름은 400."""
    for k in scopes:
        if k not in SCOPES:
            raise errors.bad_request("invalid_scope", "공유 범위 이름이 맞지 않아요", fields={k: "없는 범위예요"})
    now = clock.now_iso()
    for k, v in scopes.items():
        conn.execute(
            """INSERT INTO sharing_scopes(member_id, scope, enabled, updated_at, updated_by_user_id) VALUES (?,?,?,?,?)
               ON CONFLICT(member_id, scope) DO UPDATE SET enabled = excluded.enabled, updated_at = excluded.updated_at,
                 updated_by_user_id = excluded.updated_by_user_id""",
            (member_id, k, 1 if v else 0, now, by_user_id))
    return scopes_of(conn, member_id)


def can_view(conn, actor, subject_user_id: int, scope: str) -> bool:
    if actor.user_id == subject_user_id:
        return True
    if actor.role != "guardian":
        return False
    m = member_link(conn, actor.user_id, subject_user_id)
    return bool(m and m["status"] == "active" and scopes_of(conn, m["id"]).get(scope))


def require_guardian_of(conn, actor, member_user_id: int, *, allow_not_active: bool = False):
    """보호자가 자기 가족 구성원을 '관리'할 때(프로필 수정, 초대 번호, 한도 설정 등). 공유 범위와는 상관없다.
    구성원 줄을 돌려준다. 다른 가족이면 404, 연결이 active 가 아니면 409(allow_not_active 면 통과)."""
    if actor.role != "guardian":
        raise errors.forbidden("forbidden_role", "보호자만 할 수 있는 일이에요")
    m = member_link(conn, actor.user_id, member_user_id)
    if not m:
        raise errors.not_found("가족 구성원을 찾을 수 없어요")
    if m["status"] != "active" and not allow_not_active:
        raise errors.conflict("link_not_active", "아직 가족 연결이 끝나지 않았어요")
    return m


def require_view(conn, actor, subject_user_id: int, scope: str, *, action: str = "view", resource: str = "",
                 via: str = "app", log: bool = True) -> None:
    """actor 가 subject 의 scope 정보를 볼(바꿀) 수 있는지 검사하고 접근 기록을 남긴다.
    본인이면 통과. 보호자는 연결 active + 범위 켜짐일 때만. 그 밖에는 404(다른 가족) 또는 403(범위 꺼짐)."""
    if actor.user_id == subject_user_id:
        return
    if actor.role == "admin":
        if log:
            audit.log_access(conn, actor_user_id=actor.user_id, actor_role="admin", subject_user_id=subject_user_id,
                             scope=scope, action=action, resource=resource, via=via)
        return
    if actor.role != "guardian":
        raise errors.not_found()
    m = member_link(conn, actor.user_id, subject_user_id)
    if not m:
        raise errors.not_found()
    if m["status"] != "active":
        raise errors.forbidden("link_not_active", "아직 가족 연결이 끝나지 않아서 볼 수 없어요")
    if not scopes_of(conn, m["id"]).get(scope):
        raise errors.forbidden("sharing_off", "가족이 이 정보를 보여 주지 않기로 했어요")
    if log:
        audit.log_access(conn, actor_user_id=actor.user_id, actor_role=actor.role, subject_user_id=subject_user_id,
                         scope=scope, action=action, resource=resource, via=via)


def resolve_subject(conn, actor, for_user_id: int | None, scope: str, *, action: str = "view", resource: str = "") -> int:
    """`?for_user_id=` 를 쓰는 API 용. 없으면 본인. 있으면 require_view 를 거친 뒤 그 사용자 id."""
    if for_user_id is None or for_user_id == actor.user_id:
        return actor.user_id
    require_view(conn, actor, for_user_id, scope, action=action, resource=resource)
    return for_user_id


def guardians_of(conn, member_user_id: int, *, scope: str | None = None) -> list[int]:
    """구성원의 (연결이 active 인) 보호자 user_id 목록. scope 를 주면 그 범위를 켠 경우만."""
    m = conn.execute("SELECT id, family_id, member_role FROM family_members WHERE user_id = ? AND status = 'active' AND member_role <> 'guardian'",
                     (member_user_id,)).fetchone()
    if not m:
        return []
    if scope and not scopes_of(conn, m["id"]).get(scope):
        return []
    return [r[0] for r in conn.execute(
        "SELECT user_id FROM family_members WHERE family_id = ? AND member_role = 'guardian' AND status = 'active'", (m["family_id"],))]
