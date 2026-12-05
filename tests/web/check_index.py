"""T030 첫 화면(/)·로그인·가입·가족 번호·데모·나란히 보기(/split.html)·PWA 점검 — Playwright(headless Chromium), 390×844(나란히 보기는 1440×900).
실행: scripts/run_dev.sh 8650 을 띄운 뒤  python3 tests/web/check_index.py [http://127.0.0.1:8650] [--shots]"""
import json, random, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = next((a for a in sys.argv[1:] if a.startswith("http")), "http://127.0.0.1:8650")
SHOTS = "--shots" in sys.argv
CAP = Path(__file__).resolve().parents[2] / "docs" / "06_design_captures"
res = {"pages": {}, "steps": [], "js_errors": [], "api_status": {}}

def step(name, ok, detail=""):
    res["steps"].append({"step": name, "ok": bool(ok), "detail": detail}); print(("OK  " if ok else "FAIL"), name, detail)
def measure(pg, name):
    pg.wait_for_timeout(300)
    sw = pg.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth]")
    bad = pg.evaluate("(document.body.innerText.match(/\\b(undefined|null|NaN|false|true)\\b|\\[object/g)||[]).join(',')")
    if bad: res.setdefault("bad_text", {})[name] = bad
    res["pages"][name] = {"scroll": sw, "h_scroll": sw[0] > sw[1]}
    if SHOTS: CAP.mkdir(parents=True, exist_ok=True); pg.screenshot(path=str(CAP / f"v6_index_{name}.png"))
def call(pg, method, path, body=None, slot="app"):
    return pg.evaluate("""async ([m,p,b,s])=>{const h={'X-BM-Slot':s}; if(b!==null) h['Content-Type']='application/json';
      const r=await fetch(p,{method:m,headers:h,body:b===null?undefined:JSON.stringify(b)}); let d=null; try{d=await r.json()}catch(e){}; return {status:r.status,data:d}}""", [method, path, body, slot])
def hook(pg):
    pg.on("pageerror", lambda e: res["js_errors"].append("pageerror: " + str(e)))
    pg.on("console", lambda m: res["js_errors"].append("console: " + m.text) if m.type == "error" and "Failed to load resource" not in m.text else None)
    def on_resp(r):
        if "/api/" in r.url and r.status >= 400:
            k = f"{r.status} {r.request.method} {re.sub(r'[0-9]+', '#', r.url.split(BASE)[-1].split('?')[0])}"
            res["api_status"][k] = res["api_status"].get(k, 0) + 1
    pg.on("response", on_resp)

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR")
    pg = ctx.new_page(); hook(pg)
    pg.goto(BASE + "/"); pg.wait_for_timeout(1500)
    roles = pg.locator(".bm-role-btn").count()
    step("시작 화면: 역할 버튼 4개 + 가게·운영자 링크", roles == 4 and pg.locator("a[href='/merchant/']").count() == 1 and pg.locator("a[href='/admin/']").count() == 1, f"역할 {roles}")
    step("시작 화면: 테스트 띠", "테스트" in pg.locator(".bm-teststrip").inner_text())
    measure(pg, "start")
    # 로그인 실패 → 성공(보호자)
    pg.click("a[href='#/login/guardian']"); pg.wait_for_timeout(500); measure(pg, "login")
    pg.fill("#lg-id", "demo"); pg.fill("#lg-pw", "wrong-password"); pg.click("#login-form [type=submit]"); pg.wait_for_timeout(1200)
    err = pg.locator("#lg-err").inner_text()
    step("로그인 틀림 → 쉬운 오류 문구", "맞지 않아요" in err, err)
    pg.fill("#lg-pw", "demo1234"); pg.click("#login-form [type=submit]"); pg.wait_for_url("**/guardian/**", timeout=8000); pg.wait_for_timeout(1500)
    step("보호자 로그인 → /guardian/", "/guardian/" in pg.url, pg.url)
    # 일반 사용자 계정으로 '보호자' 칸에서 로그인해도 맞는 화면으로
    pg.goto(BASE + "/?stay=1#/login/guardian"); pg.wait_for_timeout(800)
    pg.fill("#lg-id", "demouser"); pg.fill("#lg-pw", "demo1234"); pg.click("#login-form [type=submit]"); pg.wait_for_timeout(2500)
    step("다른 역할 계정 → 그 역할 화면(/app/)", "/app/" in pg.url, pg.url)
    # 가입: 검증 오류 → 성공
    pg.goto(BASE + "/?stay=1#/signup/general"); pg.wait_for_timeout(800); measure(pg, "signup")
    pg.click("#signup-form [type=submit]"); pg.wait_for_timeout(400)
    n = pg.locator(".bm-error-text[data-for]").count()
    step("가입: 빈 칸 입력 오류", n >= 3, f"오류 줄 {n}")
    uid = "t030u" + str(random.randint(10000, 99999))
    pg.fill("#su-name", "시험사용자"); pg.fill("#su-id", uid); pg.fill("#su-pw", "pass1234!"); pg.fill("#su-pw2", "pass1234!")
    pg.evaluate("document.querySelectorAll('#signup-form input[type=checkbox]').forEach(e=>e.checked=true)")
    pg.click("#signup-form [type=submit]"); pg.wait_for_timeout(2500)
    step("가입 → /app/", "/app/" in pg.url, pg.url)
    # 가족 번호: 보호자가 아이 프로필·번호를 만들고, 아이 칸에서 키패드로 넣는다
    call(pg, "POST", "/api/auth/login", {"login_id": "demo", "password": "demo1234"}, slot="guardian")
    mem = call(pg, "POST", "/api/family/members", {"member_role": "child", "display_name": "번호시험", "child_age_band": "lower_elementary", "guardian_consent": True}, slot="guardian")
    inv = call(pg, "POST", f"/api/family/members/{mem['data']['member']['id']}/invite", None, slot="guardian")
    code = inv["data"]["invite"]["code"]
    pg.goto(BASE + "/?stay=1#/code/child"); pg.wait_for_timeout(800); measure(pg, "code")
    for d in "12345678": pg.click(f".bm-keypad [data-k='{d}']")
    pg.click("[data-k=ok]"); pg.wait_for_timeout(1500)
    msg = pg.locator("#code-msg").inner_text()
    step("틀린 가족 번호 → 안내 문구", "맞지 않아요" in msg, msg)
    for d in code: pg.click(f".bm-keypad [data-k='{d}']")
    step("키패드 8칸 채움", pg.locator(".bm-code__slot.is-filled").count() == 8)
    pg.click("[data-k=ok]"); pg.wait_for_timeout(2500)
    step("맞는 가족 번호 → /child/", "/child/" in pg.url, pg.url)
    call(pg, "DELETE", f"/api/family/members/{mem['data']['member']['id']}", None, slot="guardian")
    # 데모로 둘러보기
    pg.goto(BASE + "/?stay=1#/demo"); pg.wait_for_timeout(1500); measure(pg, "demo")
    nd = pg.locator("[data-demo]").count()
    step("데모 계정 목록", nd >= 5, f"{nd}개")
    pg.locator("[data-demo][data-home='/senior/']").first.click(); pg.wait_for_timeout(2000)
    step("데모 어르신으로 들어감 → /senior/", "/senior/" in pg.url, pg.url)
    # 이미 들어와 있으면: 여러 역할이면 '이어서 하기' 목록
    pg.goto(BASE + "/"); pg.wait_for_timeout(1500)
    step("여러 역할 로그인 상태 → 이어서 하기 목록", pg.locator("text=이어서 하기").count() >= 2, str(pg.locator("text=이어서 하기").count()))
    # PWA
    man = call(pg, "GET", "/manifest.webmanifest")
    sw = pg.evaluate("navigator.serviceWorker.getRegistration('/').then(r=>!!r)")
    step("PWA: 매니페스트·서비스 워커 등록", man["status"] == 200 and sw, f"manifest {man['status']}, sw {sw}")
    ctx.set_offline(True)
    pg.goto(BASE + "/offline-test-page"); pg.wait_for_timeout(800)
    step("오프라인 안내 화면", "연결이 끊겼어요" in pg.content())
    ctx.set_offline(False)
    # 나란히 보기
    sp = b.new_page(viewport={"width": 1440, "height": 900}); hook(sp)
    sp.goto(BASE + "/split.html"); sp.wait_for_timeout(800)
    sp.click("#demo-all"); sp.wait_for_timeout(4000)
    frames = {f.name or f.url: f.url for f in sp.frames}
    urls = [f.url for f in sp.frames]
    ok = any("/guardian/" in u for u in urls) and any("/senior/" in u for u in urls) and any("/merchant/" in u for u in urls)
    step("나란히 보기: 데모 세 화면(보호자·어르신·음식점)", ok, " | ".join(u.split(BASE)[-1] for u in urls[1:]))
    g = next((f for f in sp.frames if "/guardian/" in f.url), None)
    step("나란히 보기: 보호자 칸 로그인 유지", g is not None and g.locator("h1").count() > 0 and "/?role" not in g.url)
    sw2 = sp.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth]")
    res["pages"]["split_1440"] = {"scroll": sw2, "h_scroll": sw2[0] > sw2[1]}
    if SHOTS: sp.screenshot(path=str(CAP / "v6_index_split_1440.png"))
    b.close()

hs = [k for k, v in res["pages"].items() if v.get("h_scroll")]
print("\n화면", len(res["pages"]), "개 · 가로 스크롤", len(hs), hs)
print("자바스크립트 오류", len(res["js_errors"]), res["js_errors"][:5])
print("화면에 나온 내부 값(undefined·null·true 등)", res.get("bad_text", {}))
print("API 4xx/5xx", json.dumps(res["api_status"], ensure_ascii=False))
fails = [s for s in res["steps"] if not s["ok"]]
print("단계", len(res["steps"]), "· 실패", len(fails))
Path(__file__).with_name("check_index_result.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
sys.exit(1 if fails or hs or res["js_errors"] or res.get("bad_text") else 0)
