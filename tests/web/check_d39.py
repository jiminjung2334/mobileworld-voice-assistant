"""T045 (D39) 시연 서버에서 새로고침하면 로그아웃. Playwright(headless Chromium), 전부 실제 API.
실행(시연 서버):  BM_DEMO_LOGIN=1 scripts/run_dev.sh 8672 (새 DB)  →  python3 tests/web/check_d39.py http://127.0.0.1:8672
실행(정식 서버):  BM_DEMO_LOGIN=0 scripts/run_dev.sh 8672        →  python3 tests/web/check_d39.py http://127.0.0.1:8672 --demo-off
하는 일(시연): 화면마다(보호자·어르신·아이·일반·사장님·운영자·시작 화면) 데모 로그인 → 홈 열기 → 새로고침
  → 모든 칸 /api/me 401·처음 화면 주소·새로고침 뒤 로그인 확인(/api/me 200)이 한 번도 안 나왔는지(깜빡임 없음)
  나란히 보기: 이미 로그인된 상태로 첫 방문 → 두 칸 로그아웃 → 버튼 → 두 칸 로그인 → 토글 어린이 → 새로고침 → 두 칸 로그아웃.
하는 일(정식): 보호자·일반 가입 → 새로고침해도 로그인 유지, 나란히 보기 새로고침해도 보호자 칸 로그인 유지."""
import json, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = next((a for a in sys.argv[1:] if a.startswith("http")), "http://127.0.0.1:8672")
DEMO_OFF = "--demo-off" in sys.argv
SHOTS = "--shots" in sys.argv
CAP = Path(__file__).resolve().parents[2] / "docs" / "06_design_captures"
SLOTS = ["app", "guardian", "senior", "child", "merchant", "admin"]
res = {"mode": "demo-off" if DEMO_OFF else "demo-on", "steps": [], "js_errors": [], "api_status": {}, "pages": {}}


def step(name, ok, detail=""):
    res["steps"].append({"step": name, "ok": bool(ok), "detail": detail}); print(("OK  " if ok else "FAIL"), name, detail)


def hook(pg):
    pg.on("pageerror", lambda e: res["js_errors"].append("pageerror: " + str(e)))
    pg.on("console", lambda m: res["js_errors"].append("console: " + m.text) if m.type == "error" and "Failed to load resource" not in m.text else None)
    def on_resp(r):
        if "/api/" in r.url and r.status >= 400:
            k = f"{r.status} {r.request.method} {re.sub(r'[0-9]+', '#', r.url.split(BASE)[-1].split('?')[0])}"
            res["api_status"][k] = res["api_status"].get(k, 0) + 1
    pg.on("response", on_resp)


def call(pg, method, path, body=None, slot="guardian"):
    return pg.evaluate("""async ([m,p,b,s])=>{const h={'X-BM-Slot':s}; if(b!==null) h['Content-Type']='application/json';
      const r=await fetch(p,{method:m,headers:h,body:b===null?undefined:JSON.stringify(b)}); let d=null; try{d=await r.json()}catch(e){}; return {status:r.status,data:d}}""", [method, path, body, slot])


def me_status(pg):
    return {s: call(pg, "GET", "/api/me", None, s)["status"] for s in SLOTS}


def hscroll(pg, name):
    sw = pg.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth]")
    res["pages"][name] = {"scroll": sw, "h_scroll": sw[0] > sw[1]}


def watch_me(pg):
    """새로고침 뒤 로그인 확인 응답을 모은다: (칸, 상태). 200 이 하나라도 있으면 로그인 화면이 잠깐 보였을 수 있다."""
    seen = []
    def on(r):
        if r.url.split("?")[0].endswith("/api/me") and r.request.method == "GET":
            seen.append((r.request.headers.get("x-bm-slot"), r.status))
    pg.on("response", on)
    return seen


def short(url):
    return url.split(BASE)[-1]


with sync_playwright() as p:
    b = p.chromium.launch()
    if not DEMO_OFF:
        accts = None
        # 1) 화면별: 데모 로그인 → 홈 → 새로고침
        START = {"guardian": "/?role=guardian#/login/guardian", "app": "/?role=general#/login/general", "senior": "/?role=senior#/code/senior",
                 "child": "/?role=child#/code/child", "merchant": "/merchant/", "admin": "/admin/"}
        PICK = {"guardian": ("guardian", "이정민"), "senior": ("senior", "김순자"), "child": ("child", "하늘"), "app": ("general", "박일반"),
                "merchant": ("merchant", None), "admin": ("admin", None)}
        for slot, (role, name) in PICK.items():
            ctx = b.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR"); pg = ctx.new_page(); hook(pg)
            pg.goto(BASE + "/shared/legal/terms.html")
            if accts is None:
                accts = call(pg, "GET", "/api/auth/demo-accounts", None, "app")
                step("시연 서버: demo-accounts 200", accts["status"] == 200, str(accts["status"]))
                accts = (accts["data"] or {}).get("accounts", [])
            a = next((x for x in accts if x["role"] == role and (name is None or x["display_name"] == name)), None)
            if not a:
                step(f"[{slot}] 데모 계정 있음", False, role); ctx.close(); continue
            r = call(pg, "POST", "/api/auth/demo-login", {"user_id": a["user_id"]}, slot)
            home = (r["data"] or {}).get("user", {}).get("home_path", "/")
            pg.goto(BASE + home + ("#/orders" if slot == "guardian" else "")); pg.wait_for_timeout(2500)
            before = me_status(pg)
            step(f"[{slot}] 로그인 뒤 홈 {home} 열림(/api/me 200, 로그인 화면 아님)", before[slot] == 200 and "/?role" not in pg.url and pg.locator("h1, h2").count() > 0, short(pg.url))
            seen = watch_me(pg)
            pg.reload(); pg.wait_for_timeout(3500)
            after = me_status(pg)
            flash = [s for s in seen if s[1] == 200]
            step(f"[{slot}] 새로고침 → 모든 칸 로그아웃(401 {sum(v == 401 for v in after.values())}/6)", all(v == 401 for v in after.values()), json.dumps(after))
            step(f"[{slot}] 새로고침 → 처음 화면 {START[slot]}", short(pg.url) == START[slot], short(pg.url))
            step(f"[{slot}] 새로고침 뒤 로그인 확인 200 없음(깜빡임 없음)", not flash, str(seen))
            vis = pg.evaluate("getComputedStyle(document.body).visibility")
            step(f"[{slot}] 처음 화면 보임(가림 풀림)", vis == "visible" and pg.locator("h1").count() > 0, vis)
            hscroll(pg, f"{slot}_after_reload")
            if SHOTS and slot in ("guardian", "senior"): pg.screenshot(path=str(CAP / f"v6_d39_{slot}_after_reload.png"))
            # 처음 화면에서 보통 이동(새로고침 아님)은 로그아웃하지 않는다
            r = call(pg, "POST", "/api/auth/demo-login", {"user_id": a["user_id"]}, slot)
            pg.goto(BASE + home); pg.wait_for_timeout(2000)
            step(f"[{slot}] 새로고침이 아닌 이동은 로그인 유지", me_status(pg)[slot] == 200 and "/?role" not in pg.url, short(pg.url))
            ctx.close()
        # 2) 시작 화면
        ctx = b.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR"); pg = ctx.new_page(); hook(pg)
        pg.goto(BASE + "/shared/legal/terms.html")
        g = next(x for x in accts if x["role"] == "guardian"); s = next(x for x in accts if x["role"] == "senior")
        call(pg, "POST", "/api/auth/demo-login", {"user_id": g["user_id"]}, "guardian"); call(pg, "POST", "/api/auth/demo-login", {"user_id": s["user_id"]}, "senior")
        pg.goto(BASE + "/?stay=1"); pg.wait_for_timeout(2000)
        step("[시작] 들어와 있는 계정 2개 보임", pg.locator("text=들어와 있는 계정").count() == 1 and pg.locator("text=이어서 하기").count() == 2)
        pg.reload(); pg.wait_for_timeout(3000)
        after = me_status(pg)
        step("[시작] 새로고침 → 모든 칸 로그아웃, 주소 /, 들어와 있는 계정 없음",
             all(v == 401 for v in after.values()) and short(pg.url) == "/" and pg.locator("text=들어와 있는 계정").count() == 0 and pg.locator("text=누가 쓰시나요?").count() == 1,
             short(pg.url) + " " + json.dumps(after))
        hscroll(pg, "index_after_reload")
        ctx.close()
        # 3) 나란히 보기
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, locale="ko-KR"); sp = ctx.new_page(); hook(sp)
        sp.goto(BASE + "/shared/legal/terms.html")
        call(sp, "POST", "/api/auth/demo-login", {"user_id": g["user_id"]}, "guardian"); call(sp, "POST", "/api/auth/demo-login", {"user_id": s["user_id"]}, "senior")
        seen = watch_me(sp)
        sp.goto(BASE + "/split.html"); sp.wait_for_timeout(5000)
        fr = lambda: [short(f.url) for f in sp.frames[1:]]
        frp = lambda: [u.split("#")[0] for u in fr()]   # 로그인된 칸은 별점 알림 등으로 #rate/... 로 갈 수 있어 경로만 본다
        st = me_status(sp)
        step("[나란히] 첫 방문 → 두 칸 로그아웃(자동 데모 로그인 없음)", st["guardian"] == 401 and st["senior"] == 401 and not [x for x in seen if x[1] == 200], json.dumps(st))
        step("[나란히] 첫 방문 → 왼쪽 보호자 로그인, 오른쪽 어르신 가족 번호", fr() == ["/?role=guardian#/login/guardian", "/?role=senior#/code/senior"], " | ".join(fr()))
        if SHOTS: sp.screenshot(path=str(CAP / "v6_d39_split_first.png"))
        sp.click("#demo-all"); sp.wait_for_timeout(5000)
        who = lambda slot: ((call(sp, "GET", "/api/me", None, slot).get("data") or {}).get("user") or {}).get("display_name")
        step("[나란히] 버튼 → 두 칸 로그인(이정민·김순자), 칸 화면 /guardian/·/senior/", who("guardian") == "이정민" and who("senior") == "김순자" and frp() == ["/guardian/", "/senior/"], f"{who('guardian')}, {who('senior')} | {' | '.join(fr())}")
        sp.click("#pick [data-who=child]"); sp.wait_for_timeout(4000)
        step("[나란히] 버튼 뒤 토글 어린이 → 하늘로 들어감", who("child") == "하늘" and frp()[1:] == ["/child/"], f"{who('child')} {' | '.join(fr())}")
        seen.clear()
        sp.reload(); sp.wait_for_timeout(5000)
        st = me_status(sp)
        step("[나란히] 새로고침 → 모든 칸 로그아웃", all(v == 401 for v in st.values()) and not [x for x in seen if x[1] == 200], json.dumps(st))
        step("[나란히] 새로고침 → 왼쪽 보호자 로그인, 오른쪽 어린이 시작(가족 번호)", fr() == ["/?role=guardian#/login/guardian", "/?role=child#/code/child"], " | ".join(fr()))
        hscroll(sp, "split_after_reload")
        sp.click("#demo-all"); sp.wait_for_timeout(5000)
        step("[나란히] 다시 버튼 → 이정민·하늘", who("guardian") == "이정민" and who("child") == "하늘" and frp() == ["/guardian/", "/child/"], " | ".join(fr()))
        ctx.close()
    else:
        ctx = b.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR"); pg = ctx.new_page(); hook(pg)
        pg.goto(BASE + "/shared/legal/terms.html")
        st = call(pg, "GET", "/api/auth/demo-accounts", None, "app")["status"]
        step("정식 서버: demo-accounts 404", st == 404, str(st))
        import random
        n = random.randint(10000, 99999)
        for slot, role in (("guardian", "guardian"), ("app", "general")):
            r = call(pg, "POST", "/api/auth/signup", {"role": role, "login_id": f"d39{role}{n}", "password": "test-pass-1234", "display_name": f"점검{role}", "agree_terms": True, "agree_privacy": True}, slot)
            step(f"[{slot}] 가입 201", r["status"] == 201, str(r["status"]))
            home = (r["data"] or {}).get("user", {}).get("home_path", "/")
            pg.goto(BASE + home); pg.wait_for_timeout(2500)
            u0 = pg.url
            pg.reload(); pg.wait_for_timeout(3000)
            step(f"[{slot}] 새로고침해도 로그인 유지, 같은 주소", me_status(pg)[slot] == 200 and short(pg.url) == short(u0) and "/?role" not in pg.url, short(pg.url))
            hscroll(pg, f"off_{slot}_after_reload")
        pg.goto(BASE + "/?stay=1"); pg.wait_for_timeout(2000); pg.reload(); pg.wait_for_timeout(2500)
        step("[시작] 새로고침해도 들어와 있는 계정 2개", pg.locator("text=이어서 하기").count() == 2, str(pg.locator("text=이어서 하기").count()))
        sp = ctx.new_page(); hook(sp); sp.set_viewport_size({"width": 1440, "height": 900})
        sp.goto(BASE + "/split.html"); sp.wait_for_timeout(4000)
        fr = lambda: [short(f.url) for f in sp.frames[1:]]
        step("[나란히] 정식 서버 첫 방문: 보호자 칸 로그인 유지", me_status(sp)["guardian"] == 200 and fr()[0] == "/guardian/", " | ".join(fr()))
        sp.reload(); sp.wait_for_timeout(4000)
        step("[나란히] 정식 서버 새로고침: 보호자 칸 로그인 유지", me_status(sp)["guardian"] == 200 and fr()[0] == "/guardian/", " | ".join(fr()))
        sp.click("#demo-all"); sp.wait_for_timeout(2000)
        step("[나란히] 정식 서버 버튼 → '데모 로그인이 꺼져 있어요' 안내", sp.locator("#msg >> text=데모 로그인이 꺼져 있어요").count() == 1)
        ctx.close()
    b.close()

hs = [k for k, v in res["pages"].items() if v.get("h_scroll")]
print("\n화면", len(res["pages"]), "개 · 가로 스크롤", len(hs), hs)
print("자바스크립트 오류", len(res["js_errors"]), res["js_errors"][:5])
print("API 4xx/5xx", json.dumps(res["api_status"], ensure_ascii=False))
fails = [s for s in res["steps"] if not s["ok"]]
print("단계", len(res["steps"]), "· 실패", len(fails))
Path(__file__).with_name(f"check_d39_result{'_off' if DEMO_OFF else ''}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
sys.exit(1 if fails or hs or res["js_errors"] else 0)
