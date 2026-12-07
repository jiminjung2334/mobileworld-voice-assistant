"""구성원별로 계속 쓰는 가족 번호(D41, T047). 소유: backend-engineer.

- 구성원마다 숫자 8자리 번호 하나. 여러 번 쓸 수 있다(새로고침 로그아웃 D39 뒤 다시 들어오기). 보호자는 언제든 다시 보고, 바꾸면 옛 번호는 바로 못 쓴다.
- 저장: 번호 원문은 DB 에 없다. code_hmac(찾기용, 서버 비밀값 HMAC) + code_enc(되돌릴 수 있는 암호문).
  암호화는 표준 라이브러리만 쓴다: BM_SECRET_KEY 에서 HMAC 으로 키 2개(암호용·검증용)를 파생 →
  무작위 16바이트 nonce 로 HMAC-SHA256 카운터 키스트림을 만들어 XOR(암호) → nonce+암호문에 HMAC 태그(변조 확인, encrypt-then-MAC).
  비밀값이 바뀌면 풀 수 없으므로 보호자가 다음에 볼 때 새 번호를 만든다(reason key_changed, 감사 기록).
- 감사 기록: 조회(family.code.view)·만들기(family.code.create)·바꾸기(family.code.rotate)·사용(family.code.redeem / family.code.redeem_fail).
  번호 값은 어디에도 남기지 않는다(멱등키 저장 응답에도 번호 대신 code_id 만).
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets

from ..core import audit, clock, errors, idempotency, security
from ..core.config import Settings
from ..core.db import tx
from ..core.deps import Actor

ENC_PREFIX = "v1$"
NONCE_LEN, TAG_LEN = 16, 16
ROTATE_ENDPOINT = "family.code.rotate"


# ------------------------------------------------------------------ 암호화(표준 라이브러리)
def _subkey(secret: str, purpose: str) -> bytes:
    return hmac.new(secret.encode("utf-8"), b"bapmajung:family_code:" + purpose.encode("ascii"), hashlib.sha256).digest()


def _keystream(key: bytes, nonce: bytes, n: int) -> bytes:
    out, i = b"", 0
    while len(out) < n:
        out += hmac.new(key, nonce + i.to_bytes(4, "big"), hashlib.sha256).digest()
        i += 1
    return out[:n]


def encrypt(secret: str, code: str) -> str:
    pt = code.encode("ascii")
    nonce = secrets.token_bytes(NONCE_LEN)
    ct = bytes(a ^ b for a, b in zip(pt, _keystream(_subkey(secret, "enc"), nonce, len(pt))))
    tag = hmac.new(_subkey(secret, "mac"), ENC_PREFIX.encode() + nonce + ct, hashlib.sha256).digest()[:TAG_LEN]
    return ENC_PREFIX + base64.urlsafe_b64encode(nonce + ct + tag).decode("ascii")


def decrypt(secret: str, token: str | None) -> str | None:
    """풀 수 없으면(비밀값이 바뀜·변조·빈 값) None."""
    if not token or not token.startswith(ENC_PREFIX):
        return None
    try:
        raw = base64.urlsafe_b64decode(token[len(ENC_PREFIX):].encode("ascii"))
    except (ValueError, TypeError):
        return None
    if len(raw) <= NONCE_LEN + TAG_LEN:
        return None
    nonce, ct, tag = raw[:NONCE_LEN], raw[NONCE_LEN:-TAG_LEN], raw[-TAG_LEN:]
    want = hmac.new(_subkey(secret, "mac"), ENC_PREFIX.encode() + nonce + ct, hashlib.sha256).digest()[:TAG_LEN]
    if not hmac.compare_digest(tag, want):
        return None
    pt = bytes(a ^ b for a, b in zip(ct, _keystream(_subkey(secret, "enc"), nonce, len(ct))))
    try:
        return pt.decode("ascii")
    except UnicodeDecodeError:
        return None


def code_hmac(secret: str, code: str) -> str:
    return security.keyed_hash(secret, "family_code", code)


# ------------------------------------------------------------------ 표 다루기
def active_row(conn, member_id: int):
    return conn.execute("SELECT * FROM family_codes WHERE member_id = ? AND revoked_at IS NULL", (member_id,)).fetchone()


def code_in_use(conn, st: Settings, code: str) -> bool:
    """같은 번호가 지금 다른 구성원의 가족 번호이거나, 열려 있는 15분 초대 번호인가."""
    if conn.execute("SELECT 1 FROM family_codes WHERE code_hmac = ? AND revoked_at IS NULL", (code_hmac(st.secret_key, code),)).fetchone():
        return True
    return conn.execute("SELECT 1 FROM invites WHERE code_hmac = ? AND used_at IS NULL AND revoked_at IS NULL AND expires_at > ?",
                        (security.invite_hmac(st.secret_key, code), clock.now_iso())).fetchone() is not None


def revoke_for_member(conn, member_id: int, reason: str) -> int:
    """구성원의 쓸 수 있는 번호를 무효로 하고 암호문을 지운다."""
    return conn.execute("UPDATE family_codes SET revoked_at = ?, revoked_reason = ?, code_enc = '' WHERE member_id = ? AND revoked_at IS NULL",
                        (clock.now_iso(), reason, member_id)).rowcount


def _create(conn, st: Settings, m, by_user_id: int | None, *, reason: str) -> tuple[int, str, str]:
    """새 번호(옛 번호는 무효). (code_id, code, created_at). 호출하는 쪽이 트랜잭션을 연다."""
    revoke_for_member(conn, m["id"], reason)
    for _ in range(30):
        code = security.new_invite_code(st.invite_digits)
        if not code_in_use(conn, st, code):
            break
    else:
        raise errors.ApiError(503, "family_code_unavailable", "번호를 만들지 못했어요. 잠시 뒤 다시 해 주세요")
    now = clock.now_iso()
    cid = conn.execute(
        "INSERT INTO family_codes(family_id, member_id, code_hmac, code_enc, created_by_user_id, created_at) VALUES (?,?,?,?,?,?)",
        (m["family_id"], m["id"], code_hmac(st.secret_key, code), encrypt(st.secret_key, code), by_user_id, now)).lastrowid
    audit.audit(conn, "family.code.create", actor_user_id=by_user_id, actor_type="user" if by_user_id else "system",
                target_type="family_member", target_id=m["id"], detail={"reason": reason, "code_id": cid})
    return cid, code, now


def _view(code: str, created_at: str) -> dict:
    return {"code": code, "code_display": code[:4] + " " + code[4:], "created_at": created_at, "reusable": True}


def _current(conn, st: Settings, m, by_user_id: int | None) -> tuple[int, str, str, bool]:
    """지금 번호를 풀어 돌려준다. 없거나 풀 수 없으면 새로 만든다. (code_id, code, created_at, 새로 만들었나)."""
    row = active_row(conn, m["id"])
    if row:
        code = decrypt(st.secret_key, row["code_enc"])
        if code and hmac.compare_digest(code_hmac(st.secret_key, code), row["code_hmac"]):
            return row["id"], code, row["created_at"], False
        cid, code, created = _create(conn, st, m, by_user_id, reason="key_changed")
        return cid, code, created, True
    cid, code, created = _create(conn, st, m, by_user_id, reason="first")
    return cid, code, created, True


def ensure_code(conn, st: Settings, member_id: int, by_user_id: int | None) -> None:
    """시드용: 구성원에게 쓸 수 있는 번호가 없으면 만든다(번호는 돌려주지 않는다). 호출하는 쪽이 트랜잭션을 연다."""
    m = conn.execute("SELECT * FROM family_members WHERE id = ? AND status <> 'unlinked'", (member_id,)).fetchone()
    if m:
        _current(conn, st, m, by_user_id)


# ------------------------------------------------------------------ API
def get_code(conn, st: Settings, actor: Actor, member_id: int) -> dict:
    from .family import get_member          # family 가 이 모듈을 import 하므로 여기서
    with tx(conn):
        m = get_member(conn, actor, member_id)
        cid, code, created, new = _current(conn, st, m, actor.user_id)
        audit.audit(conn, "family.code.view", actor_user_id=actor.user_id, target_type="family_member", target_id=member_id,
                    detail={"code_id": cid, "created": new})
    return _view(code, created)


def rotate_code(conn, st: Settings, actor: Actor, member_id: int, idem_key: str | None) -> dict:
    """새 번호로 바꾼다(옛 번호는 바로 무효). 같은 멱등키로 다시 오면 새로 바꾸지 않고 지금 번호를 돌려준다."""
    from .family import get_member
    with tx(conn):
        m = get_member(conn, actor, member_id)              # 다른 가족이면 키 검사보다 먼저 404
        key = idempotency.check_key(idem_key)
        saved = idempotency.begin(conn, actor.user_id, ROTATE_ENDPOINT, key, {"member_id": member_id})
        if saved:
            cid, code, created, _ = _current(conn, st, m, actor.user_id)
            audit.audit(conn, "family.code.view", actor_user_id=actor.user_id, target_type="family_member", target_id=member_id,
                        detail={"code_id": cid, "replay": True})
            return _view(code, created)
        old = active_row(conn, member_id)
        cid, code, created = _create(conn, st, m, actor.user_id, reason="rotated")
        audit.audit(conn, "family.code.rotate", actor_user_id=actor.user_id, target_type="family_member", target_id=member_id,
                    detail={"code_id": cid, "old_code_id": old["id"] if old else None})
        idempotency.finish(conn, actor.user_id, ROTATE_ENDPOINT, key, 200, {"code_id": cid})      # 번호 원문은 저장하지 않는다
    return _view(code, created)


def find_for_redeem(conn, st: Settings, code: str):
    """번호 입력: 쓸 수 있는 가족 번호와 그 구성원(연결이 끝난 구성원은 제외). 없으면 None. 호출하는 쪽이 트랜잭션을 연다."""
    return conn.execute(
        """SELECT c.id AS code_id, c.family_id, m.id AS member_id, m.user_id AS member_user_id, m.status AS member_status, m.member_role
           FROM family_codes c JOIN family_members m ON m.id = c.member_id
           WHERE c.code_hmac = ? AND c.revoked_at IS NULL AND m.status <> 'unlinked'""",
        (code_hmac(st.secret_key, code),)).fetchone()


def mark_used(conn, code_id: int) -> None:
    conn.execute("UPDATE family_codes SET last_used_at = ?, use_count = use_count + 1 WHERE id = ?", (clock.now_iso(), code_id))
