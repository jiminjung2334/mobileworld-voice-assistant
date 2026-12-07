"""구성원별로 계속 쓰는 가족 번호(D41, T047): 조회·바꾸기·여러 번 사용·권한·시도 제한·평문 저장 금지·감사 기록."""
import json

import pytest
from conftest import err

from app import seed
from app.core.db import tx
from app.services import family_codes


def _code(g, member_id):
    return g.ok("GET", f"/api/family/members/{member_id}/code")


def _rotate(g, member_id, key="rot-1", expect=200):
    return g.ok("POST", f"/api/family/members/{member_id}/code/rotate", expect, headers={"Idempotency-Key": key})


def _redeem(api, code, *, ip=None, slot=None):
    return api.anon(ip=ip, slot=slot).post("/api/auth/invite/redeem", json={"code": code})


def _dump_db(db) -> str:
    out = []
    for (t,) in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall():
        for r in db.execute(f'SELECT * FROM "{t}"'):
            out.append(" ".join(str(v) for v in tuple(r)))
    return "\n".join(out)


def test_get_returns_same_code_until_rotated(api, settings):
    g = api.guardian()
    s = api.add_member(g, "senior", link=False)
    a = _code(g, s.member_id)
    assert len(a["code"]) == settings.invite_digits == 8 and a["code"].isdigit() and a["reusable"] is True and a["created_at"]
    assert a["code_display"] == a["code"][:4] + " " + a["code"][4:]
    b = _code(g, s.member_id)
    assert (b["code"], b["created_at"]) == (a["code"], a["created_at"])


def test_first_redeem_links_then_code_keeps_working(api, db):
    """번호로 처음 들어오면 어르신은 동의 대기, 그 뒤 같은 번호로 몇 번이든 기기 세션이 생긴다(D39 새로고침 로그아웃 뒤 다시 입장)."""
    g = api.guardian()
    s = api.add_member(g, "senior", link=False)
    code = _code(g, s.member_id)["code"]
    first = s.post("/api/auth/invite/redeem", json={"code": code}, headers={"X-BM-Slot": "senior"})
    assert first.status_code == 200, first.text
    assert first.json()["user"]["id"] == s.user_id and first.json()["family_link"]["status"] == "pending_consent"
    for i in range(4):
        r = _redeem(api, code, ip=f"10.40.0.{i + 1}", slot="senior")
        assert r.status_code == 200, r.text
        assert r.json()["user"]["id"] == s.user_id and r.json()["session"]["kind"] == "device"
        assert "bm_sid_senior=" in r.headers["set-cookie"]
    assert g.ok("GET", "/api/family")["members"][0]["device_count"] == 5
    row = db.execute("SELECT use_count, last_used_at FROM family_codes WHERE member_id = ? AND revoked_at IS NULL", (s.member_id,)).fetchone()
    assert row["use_count"] == 5 and row["last_used_at"]
    # 알림함 알림은 처음 연결 때만(이벤트는 매번)
    ev = api.events(g, types=("family.device_linked",))
    assert len(ev) == 5 and sum(1 for e in ev if e["notify"]) == 1
    # 번호는 계속 같다
    assert _code(g, s.member_id)["code"] == code


def test_child_code_links_at_once_and_works_again(api):
    g = api.guardian()
    k = api.add_member(g, "child", link=False)
    code = _code(g, k.member_id)["code"]
    r1 = _redeem(api, code, slot="child")
    assert r1.status_code == 200 and r1.json()["family_link"]["status"] == "active"
    r2 = _redeem(api, code, slot="child")
    assert r2.status_code == 200 and r2.json()["user"]["id"] == k.user_id


def test_rotate_invalidates_old_code_and_new_one_works(api, db):
    fam = api.family(seniors=1)
    g, s = fam.guardian, fam.seniors[0]
    old = _code(g, s.member_id)["code"]
    assert _redeem(api, old, ip="10.41.0.1").status_code == 200
    new = _rotate(g, s.member_id)
    assert new["code"] != old and new["reusable"] is True
    r = _redeem(api, old, ip="10.41.0.2")
    assert (r.status_code, err(r)) == (401, "invite_code_invalid")
    assert _redeem(api, new["code"], ip="10.41.0.3").status_code == 200
    assert _code(g, s.member_id)["code"] == new["code"]
    rows = db.execute("SELECT revoked_at, revoked_reason, code_enc FROM family_codes WHERE member_id = ? ORDER BY id", (s.member_id,)).fetchall()
    assert len(rows) == 2 and rows[0]["revoked_reason"] == "rotated" and rows[0]["code_enc"] == "" and rows[1]["revoked_at"] is None


def test_rotate_is_idempotent_and_needs_key(api):
    g = api.guardian()
    s = api.add_member(g, "senior", link=False)
    a = _rotate(g, s.member_id, key="k-1")
    b = _rotate(g, s.member_id, key="k-1")                  # 같은 키 다시 보내기 → 또 바꾸지 않는다
    assert b["code"] == a["code"]
    c = _rotate(g, s.member_id, key="k-2")
    assert c["code"] != a["code"]
    r = g.post(f"/api/family/members/{s.member_id}/code/rotate")
    assert (r.status_code, err(r)) == (400, "idempotency_key_required")


def test_other_guardian_and_non_guardian_get_404_or_403(api):
    a, b = api.family(seniors=1), api.family(seniors=1)
    mid = a.seniors[0].member_id
    assert b.guardian.get(f"/api/family/members/{mid}/code").status_code == 404
    assert b.guardian.post(f"/api/family/members/{mid}/code/rotate", headers={"Idempotency-Key": "x"}).status_code == 404
    assert b.guardian.get("/api/family/members/999999/code").status_code == 404
    # 구성원 본인(어르신)·로그인 안 한 사람은 번호를 볼 수 없다
    assert a.seniors[0].get(f"/api/family/members/{mid}/code").status_code == 403
    assert api.anon().get(f"/api/family/members/{mid}/code").status_code == 401


def test_unlink_and_remove_invalidate_code(api):
    fam = api.family(seniors=1, children=["preschool"])
    g, s, k = fam.guardian, fam.seniors[0], fam.children[0]
    sc, kc = _code(g, s.member_id)["code"], _code(g, k.member_id)["code"]
    assert s.post(f"/api/me/family-links/{s.member_id}/unlink").status_code == 200
    assert _redeem(api, sc, ip="10.42.0.1").status_code == 401
    assert g.get(f"/api/family/members/{s.member_id}/code").status_code == 404
    assert g.delete(f"/api/family/members/{k.member_id}").status_code == 200
    assert _redeem(api, kc, ip="10.42.0.2").status_code == 401


def test_wrong_code_attempts_are_limited_per_address(api, settings):
    """틀린 번호 시도 제한은 기존 한도(S-02: 접속 주소당 5회/10분) 그대로. 막힌 주소에서는 맞는 번호도 안 된다."""
    g = api.guardian()
    s = api.add_member(g, "senior", link=False)
    code = _code(g, s.member_id)["code"]
    wrong = "%08d" % ((int(code) + 1) % 10 ** 8)
    attacker = api.anon(ip="10.43.0.1")
    for _ in range(settings.invite_max_fail_per_ip):
        assert attacker.post("/api/auth/invite/redeem", json={"code": wrong}).status_code == 401
    r = attacker.post("/api/auth/invite/redeem", json={"code": code})
    assert (r.status_code, err(r)) == (429, "rate_limited")
    assert _redeem(api, code, ip="10.43.0.2").status_code == 200


def test_wrong_slot_keeps_code_usable(api):
    g = api.guardian()
    s = api.add_member(g, "senior", link=False)
    code = _code(g, s.member_id)["code"]
    r = _redeem(api, code, slot="child")
    assert (r.status_code, err(r)) == (409, "invite_wrong_slot")
    assert _redeem(api, code, slot="senior").status_code == 200


def test_no_plaintext_code_in_db(api, db):
    g = api.guardian()
    s = api.add_member(g, "senior", link=False)
    k = api.add_member(g, "child", link=False)
    codes = [_code(g, s.member_id)["code"], _code(g, k.member_id)["code"]]
    codes.append(_rotate(g, s.member_id, key="r1")["code"])
    _rotate(g, s.member_id, key="r1")                         # 멱등 재전송(저장 응답에도 번호 없음)
    assert _redeem(api, codes[2], slot="senior").status_code == 200
    _redeem(api, codes[1], slot="senior")                     # 잘못된 칸(실패 감사 기록)
    _redeem(api, "%08d" % ((int(codes[1]) + 3) % 10 ** 8))    # 틀린 번호
    dump = _dump_db(db)
    for c in codes:
        assert c not in dump and (c[:4] + " " + c[4:]) not in dump
    row = db.execute("SELECT code_enc, code_hmac FROM family_codes WHERE member_id = ? AND revoked_at IS NULL", (k.member_id,)).fetchone()
    assert row["code_enc"].startswith("v1$") and len(row["code_hmac"]) == 64


def test_audit_records_view_rotate_and_use_without_code(api, db):
    g = api.guardian()
    s = api.add_member(g, "senior", link=False)
    code = _code(g, s.member_id)["code"]
    new = _rotate(g, s.member_id)["code"]
    assert _redeem(api, new, slot="senior", ip="10.44.0.1").status_code == 200
    assert _redeem(api, code, ip="10.44.0.2").status_code == 401          # 옛 번호
    assert _redeem(api, "12", ip="10.44.0.3").status_code == 400          # 모양이 틀림
    rows = db.execute("SELECT action, target_id, detail_json FROM audit_log WHERE action LIKE 'family.code.%' ORDER BY id").fetchall()
    acts = [r["action"] for r in rows]
    for a in ("family.code.create", "family.code.view", "family.code.rotate", "family.code.redeem", "family.code.redeem_fail"):
        assert a in acts, a
    fails = [json.loads(r["detail_json"])["reason"] for r in rows if r["action"] == "family.code.redeem_fail"]
    assert fails == ["no_match", "format"]
    text = " ".join(str(tuple(r)) for r in rows)
    assert code not in text and new not in text


def test_codes_are_unique_across_members(api, db, monkeypatch, settings):
    """같은 시점에 다른 구성원과 같은 번호가 나오면 다시 뽑는다."""
    g = api.guardian()
    a = api.add_member(g, "senior", link=False)
    b = api.add_member(g, "senior", link=False)
    first = _code(g, a.member_id)["code"]
    seq = iter([first, first, "%08d" % ((int(first) + 1) % 10 ** 8)])
    monkeypatch.setattr(family_codes.security, "new_invite_code", lambda digits=8: next(seq))
    second = _code(g, b.member_id)["code"]
    assert second != first
    # 15분 초대 번호도 가족 번호와 겹치지 않는다
    seq2 = iter([first, second, "%08d" % ((int(first) + 2) % 10 ** 8)])
    monkeypatch.setattr(family_codes.security, "new_invite_code", lambda digits=8: next(seq2))
    inv = g.ok("POST", f"/api/family/members/{a.member_id}/invite", 201)["invite"]["code"]
    assert inv not in (first, second)


def test_changed_secret_makes_new_code(api, db, settings):
    """비밀값이 바뀌어 풀 수 없으면 보호자가 볼 때 새 번호를 만든다(옛 번호는 찾기용 HMAC 도 달라져 어차피 못 쓴다)."""
    g = api.guardian()
    s = api.add_member(g, "senior", link=False)
    old = _code(g, s.member_id)["code"]
    with tx(db):
        db.execute("UPDATE family_codes SET code_enc = ? WHERE member_id = ? AND revoked_at IS NULL",
                   (family_codes.encrypt("other-secret", old), s.member_id))
    new = _code(g, s.member_id)
    assert new["code"] != old
    assert db.execute("SELECT revoked_reason FROM family_codes WHERE member_id = ? ORDER BY id", (s.member_id,)).fetchone()[0] == "key_changed"


def test_encrypt_roundtrip_and_tamper():
    t = family_codes.encrypt("k1", "01234567")
    assert family_codes.decrypt("k1", t) == "01234567"
    assert family_codes.decrypt("k2", t) is None
    assert family_codes.encrypt("k1", "01234567") != t          # nonce 가 달라 같은 번호도 암호문이 다르다
    raw = t[:-2] + ("A" if t[-2] != "A" else "B") + t[-1]
    assert family_codes.decrypt("k1", raw) is None
    assert family_codes.decrypt("k1", "") is None and family_codes.decrypt("k1", "v1$!!") is None


def test_demo_seed_makes_codes_for_four_members(api, db, settings):
    with tx(db):
        ctx = seed.seed_demo_accounts(db, settings, None)
    n = db.execute("""SELECT count(*) FROM family_codes c JOIN family_members m ON m.id = c.member_id
                      WHERE m.family_id = ? AND c.revoked_at IS NULL""", (ctx["family"],)).fetchone()[0]
    assert n == 4
    before = [tuple(r) for r in db.execute("SELECT id, code_hmac FROM family_codes ORDER BY id")]
    with tx(db):
        seed.seed_demo_accounts(db, settings, None)                 # 다시 돌려도 번호는 그대로
    assert [tuple(r) for r in db.execute("SELECT id, code_hmac FROM family_codes ORDER BY id")] == before
    g = api.login("demo", password=seed.DEMO_PASSWORD)
    members = g.ok("GET", "/api/family")["members"]
    assert len(members) == 4
    for m in members:
        c = _code(g, m["id"])["code"]
        r = _redeem(api, c, slot=m["member_role"])
        assert r.status_code == 200 and r.json()["user"]["id"] == m["user_id"]
