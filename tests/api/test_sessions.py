"""세션 만료(쓰지 않으면·무조건)와 연장, 기기 세션."""
from conftest import err


def test_password_session_idle_and_absolute_expiry(api, clock, settings):
    a = api.signup("guardian", login_id="exp00001")
    clock.advance(hours=settings.session_idle_hours_password - 1)
    assert a.get("/api/me").status_code == 200              # 쓰면 늘어난다
    clock.advance(hours=settings.session_idle_hours_password - 1)
    assert a.get("/api/me").status_code == 200
    clock.advance(hours=settings.session_idle_hours_password + 1)
    r = a.get("/api/me")
    assert (r.status_code, err(r)) == (401, "session_expired")   # 오래 안 쓰면 끝난다

    b = api.signup("guardian", login_id="exp00002")
    for _ in range(settings.session_abs_hours_password // 24 + 1):  # 매일 써도 무조건 끝나는 시각이 있다
        clock.advance(hours=24)
        last = b.get("/api/me")
    assert last.status_code == 401


def test_me_reports_expiry_times_for_warning(api, clock):
    a = api.signup("guardian", login_id="exp00003")
    s1 = a.get("/api/me").json()["session"]
    assert s1["idle_expires_at"] < s1["expires_at"]
    clock.advance(hours=2)
    s2 = a.get("/api/me").json()["session"]
    assert s2["idle_expires_at"] > s1["idle_expires_at"] and s2["expires_at"] == s1["expires_at"]


def test_device_session_lasts_longer_but_still_expires(api, clock, settings):
    """기존(v5)은 어르신 세션이 끝나지 않았다. v6 는 길지만 끝난다(PR-33)."""
    fam = api.family(seniors=1)
    senior = fam.seniors[0]
    assert senior.get("/api/me").json()["session"]["kind"] == "device"
    clock.advance(hours=settings.session_idle_hours_password + 24)      # 비밀번호 세션이면 끝났을 시간
    assert fam.guardian.get("/api/me").status_code == 401
    assert senior.get("/api/me").status_code == 200
    clock.advance(hours=settings.session_idle_hours_device + 1)
    assert senior.get("/api/me").status_code == 401


def test_expired_session_row_not_reusable_after_logout(api, db):
    a = api.signup("guardian", login_id="exp00004")
    token = a.cookies.get("bm_sid")
    a.post("/api/auth/logout")
    again = api.anon()
    again.cookies.set("bm_sid", token)
    assert again.get("/api/me").status_code == 401           # 로그아웃한 토큰은 다시 쓸 수 없다
    assert db.execute("SELECT revoked_reason FROM sessions").fetchone()[0] == "logout"
