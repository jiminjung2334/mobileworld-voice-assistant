"""T030 보호자 화면(/guardian/) 브라우저 점검 — Playwright(headless Chromium), 390×844.
실행: scripts/run_dev.sh 8650 을 띄운 뒤  python3 tests/web/check_guardian.py [http://127.0.0.1:8650] [--shots]
하는 일(전부 실제 API): 데모 보호자로 들어가 가족 추가(아동·동의) → 가족 번호 발급·지우기 → 한도 저장 → 화면 설정 대신 바꾸기 →
아이 허용 음식 저장 → (아이 세션이 '먹고 싶어요' 요청) → 홈의 승인 카드 → 승인하고 테스트 결제 → (어르신 도움 요청) → 확인했어요 →
어르신 대신 주문 → 주문 내역·지출."""
import json, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = next((a for a in sys.argv[1:] if a.startswith("http")), "http://127.0.0.1:8650")
SHOTS = "--shots" in sys.argv
CAP = Path(__file__).resolve().parents[2] / "docs" / "06_design_captures"
res = {"pages": {}, "steps": [], "js_errors": [], "api_status": {}}

def step(name, ok, detail=""):
    res["steps"].append({"step": name, "ok": bool(ok), "detail": detail}); print(("OK  " if ok else "FAIL"), name, detail)

def measure(pg, name):
    pg.wait_for_timeout(400)
    sw = pg.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth]")
    bad = pg.evaluate("(document.body.innerText.match(/\\b(undefined|null|NaN|false|true)\\b|\\[object/g)||[]).join(',')")
    if bad: res.setdefault("bad_text", {})[name] = bad
    state = pg.evaluate("(document.querySelector('#view [data-state]')||{dataset:{}}).dataset.state || 'ok'")
    res["pages"][name] = {"scroll": sw, "h_scroll": sw[0] > sw[1], "state": state}
    if SHOTS:
        CAP.mkdir(parents=True, exist_ok=True); pg.screenshot(path=str(CAP / f"v6_guardian_{name}.png"))

def call(pg, method, path, body=None, slot="guardian", idem=False):
    return pg.evaluate("""async ([m,p,b,s,i])=>{const h={'X-BM-Slot':s}; if(b!==null) h['Content-Type']='application/json'; if(i) h['Idempotency-Key']=crypto.randomUUID();
      const r=await fetch(p,{method:m,headers:h,body:b===null?undefined:JSON.stringify(b)}); let d=null; try{d=await r.json()}catch(e){}; return {status:r.status,data:d}}""", [method, path, body, slot, idem])

def g(pg, hsh, wait=1300):
    pg.goto(BASE + "/guardian/" + hsh); pg.wait_for_timeout(wait)

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR").new_page()
    pg.on("pageerror", lambda e: res["js_errors"].append("pageerror: " + str(e)))
    pg.on("console", lambda m: res["js_errors"].append("console: " + m.text) if m.type == "error" and "Failed to load resource" not in m.text and "bad HTTP response" not in m.text else None)
    def on_resp(r):
        if "/api/" in r.url and r.status >= 400:
            k = f"{r.status} {r.request.method} {re.sub(r'[0-9]+|(ord|apr|pay)_[A-Za-z0-9]+', '#', r.url.split(BASE)[-1].split('?')[0])}"
            res["api_status"][k] = res["api_status"].get(k, 0) + 1
    pg.on("response", on_resp)
    pg.goto(BASE + "/?stay=1")
    accts = {a["role"] + (a.get("child_age_band") or ""): a for a in call(pg, "GET", "/api/auth/demo-accounts", slot="app")["data"]["accounts"]}
    for role, slot in [("guardian", "guardian"), ("senior", "senior"), ("childlower_elementary", "child")]:
        r = call(pg, "POST", "/api/auth/demo-login", {"user_id": accts[role]["user_id"]}, slot=slot)
        step(f"데모 로그인 {role}", r["status"] == 200)
    call(pg, "DELETE", "/api/cart", slot="guardian")

    g(pg, "#/"); measure(pg, "home")
    step("홈: 가족별 카드", pg.locator("article.bm-card").count() >= 1, str(pg.locator("article.bm-card").count()))

    # 가족 추가(아동) → 가족 번호
    g(pg, "#/family/new"); measure(pg, "family_new")
    pg.locator("input[name=member_role][value=child]").check(force=True); pg.wait_for_timeout(200)
    pg.fill("#fm-name", "시험아이")
    pg.locator("form[data-form=add] [type=submit]").click(); pg.wait_for_timeout(500)
    errs = pg.locator(".bm-error-text[data-for]").count()
    step("가족 추가: 연령대·보호자 동의 빠지면 입력 오류", errs >= 2, f"오류 줄 {errs}")
    pg.locator("input[name=child_age_band][value=preschool]").check(force=True)
    pg.evaluate("document.querySelector('input[name=guardian_consent]').checked=true")
    pg.locator("form[data-form=add] [type=submit]").click(); pg.wait_for_timeout(1500)
    h = pg.evaluate("location.hash"); step("가족 추가 → 가족 상세(연결 탭)", h.startswith("#/member/"), h)
    new_mid = h.split("/")[2].split("?")[0]
    pg.locator("[data-act=invite]").click(); pg.wait_for_timeout(1200)
    slots = pg.locator(".bm-invite .bm-code__slot").count()
    step("가족 번호 발급(8자리 표시)", slots == 8, f"칸 {slots}")
    measure(pg, "invite")
    pg.locator("[data-act=revokeInvite]").click(); pg.wait_for_timeout(1000)
    step("가족 번호 지우기", pg.locator(".bm-invite").count() == 0)
    pg.locator("[data-act=unlink]").click(); pg.wait_for_timeout(300); pg.locator("[data-sheet-ok]").click(); pg.wait_for_timeout(1200)
    step("가족에서 빼기(연결 해제)", pg.evaluate("location.hash") == "#/family")

    fam = call(pg, "GET", "/api/family")["data"]["members"]
    senior = next(m for m in fam if m["member_role"] == "senior")
    child = next(m for m in fam if m.get("child_age_band") == "lower_elementary")
    # 한도
    g(pg, f"#/member/{senior['id']}?tab=limits"); measure(pg, "limits")
    pg.fill("#lm-per_order_max", "50000"); pg.fill("#lm-daily_max", "30000")
    pg.locator("form[data-form=limits] [type=submit]").click(); pg.wait_for_timeout(500)
    step("한도: 한 번 > 하루 입력 오류", pg.locator(".bm-error-text[data-for=per_order_max]").count() == 1)
    pg.fill("#lm-per_order_max", "20000"); pg.fill("#lm-daily_max", "40000"); pg.fill("#lm-weekly_max", "150000")
    pg.locator("form[data-form=limits] [type=submit]").click(); pg.wait_for_timeout(1500)
    lim = call(pg, "GET", f"/api/family/members/{senior['id']}/limits")["data"]["limits"]
    step("한도 저장(PUT limits)", lim.get("daily_max") == 40000 and lim.get("per_order_max") == 20000, f"daily {lim.get('daily_max')} per_order {lim.get('per_order_max')}")
    # 화면 설정
    g(pg, f"#/member/{senior['id']}?tab=screen"); measure(pg, "screen")
    pg.locator("[data-act=seg][data-k=font_scale][data-v='1.25']").click(); pg.wait_for_timeout(1000)
    ui = call(pg, "GET", f"/api/family/members/{senior['id']}/ui-settings")["data"]["ui_settings"]
    step("어르신 글자 크기 대신 바꾸기", float(ui["font_scale"]) == 1.25, str(ui["font_scale"]))
    call(pg, "PUT", f"/api/family/members/{senior['id']}/ui-settings", {"font_scale": 1.0})
    for t in ["link", "food", "memory"]:
        g(pg, f"#/member/{senior['id']}?tab={t}"); measure(pg, f"senior_{t}")
    # 아이 허용 음식
    g(pg, f"#/member/{child['id']}?tab=food", 2500); measure(pg, "child_food")
    boxes = pg.locator("input[name=allow_m]:not([disabled])")
    n_allow = boxes.count()
    for i in range(min(3, n_allow)):
        boxes.nth(i).evaluate("e=>e.checked=true")
    if n_allow:
        pg.locator("[data-act=saveMenus]").click(); pg.wait_for_timeout(1500)
    lim_c = call(pg, "GET", f"/api/family/members/{child['id']}/limits")["data"]["limits"]
    step("아이 허용 음식 저장", n_allow > 0 and len(lim_c.get("allowed_menu_ids") or []) >= 1, f"고를 수 있는 메뉴 {n_allow}, 저장된 {len(lim_c.get('allowed_menu_ids') or [])}")
    # 알레르기 추가(아이) — 동의 먼저
    if pg.locator("[data-act=consent]").count():
        pg.locator("[data-act=consent]").click(); pg.wait_for_timeout(300); pg.locator("[data-sheet-ok]").click(); pg.wait_for_timeout(1500)
    pg.fill("#pf-key", "땅콩"); pg.locator("form[data-form=addItem] [type=submit]").click(); pg.wait_for_timeout(400)
    if pg.locator("[data-sheet-ok]").count(): pg.locator("[data-sheet-ok]").click()
    pg.wait_for_timeout(1500)
    prof = call(pg, "GET", f"/api/profile?for_user_id={child['user_id']}")
    has = prof["status"] == 200 and any(i["kind"] == "allergy" and i["key"] == "땅콩" for i in prof["data"].get("items", []))
    step("아이 알레르기 저장(확인 시트 거침)", has, f"HTTP {prof['status']}")

    # 아이 요청 → 승인 카드 → 승인하고 결제 (앞선 실행이 남긴 진행 중 주문은 보호자가 먼저 취소해 둔다)
    for o in (call(pg, "GET", f"/api/orders/active?for_user_id={child['user_id']}")["data"] or {}).get("orders", []):
        call(pg, "POST", f"/api/orders/{o['id']}/cancel", {"reason_code": "etc"}, idem=True)
    menus = call(pg, "GET", "/api/child/menus", slot="child")["data"]
    mid = (menus.get("menus") or [{}])[0].get("id")
    cr = call(pg, "POST", "/api/child/requests", {"menu_id": mid}, slot="child", idem=True) if mid else {"status": 0, "data": menus}
    step("아이 '먹고 싶어요' 요청(아이 세션)", cr["status"] == 201, f"HTTP {cr['status']} {json.dumps(cr['data'], ensure_ascii=False)[:120] if cr['status'] != 201 else ''}")
    g(pg, "#/", 2000); measure(pg, "home_approval")
    n_ap = pg.locator("[data-act=approve]").count()
    step("홈: 승인 기다리는 요청 카드", n_ap >= 1, f"{n_ap}건")
    if n_ap:
        pg.locator("[data-act=approve]").first.click(); pg.wait_for_timeout(400)
        step("승인 재확인 시트(테스트 결제 표시)", pg.locator(".bm-sheet .bm-notice--demo").count() == 1)
        pg.locator("[data-sheet-ok]").click(); pg.wait_for_timeout(2500)
        h = pg.evaluate("location.hash"); step("승인 → 결제 또는 주문 화면", h.startswith("#/pay/") or h.startswith("#/order/"), h)
        if pg.locator("[data-act=open-checkout]").count():
            pg.locator("[data-act=open-checkout]").click(); pg.wait_for_timeout(2000)
            btn = pg.locator("button:has-text('승인'), input[type=submit]")
            if btn.count(): btn.first.click(); pg.wait_for_timeout(3000)
            step("보호자 테스트 결제 뒤 돌아옴", "/guardian/" in pg.url and "/mockpg/" not in pg.url, pg.url)
    g(pg, "#/approvals?status=all"); measure(pg, "approvals")

    # 도움 요청
    hr = call(pg, "POST", "/api/help-requests", {"screen": "home"}, slot="senior")
    g(pg, "#/", 2000)
    n_help = pg.locator("[data-act=seen]").count()
    step("어르신 도움 요청 → 보호자 홈에 보임", hr["status"] == 201 and n_help >= 1, f"HTTP {hr['status']}, 카드 {n_help}")
    if n_help:
        pg.locator("[data-act=seen]").first.click(); pg.wait_for_timeout(1500)
        step("도움 요청 '확인했어요'", pg.locator("[data-act=seen]").count() == n_help - 1)

    # 대신 주문(어르신) — 앞선 실행이 남긴 어르신 진행 중 주문은 먼저 취소(어르신은 진행 중 주문 1건 규칙)
    for o in (call(pg, "GET", f"/api/orders/active?for_user_id={senior['user_id']}")["data"] or {}).get("orders", []):
        call(pg, "POST", f"/api/orders/{o['id']}/cancel", {"reason_code": "etc"}, idem=True)
    g(pg, "#/")
    pg.locator("[data-act=proxy]").click(); pg.wait_for_timeout(400)
    pg.locator(f".bm-sheet input[name=u][value='{senior['user_id']}']").check(force=True)
    pg.locator("[data-sheet-ok]").click(); pg.wait_for_timeout(1500)
    step("대신 주문 시작 → 대신 주문 띠", pg.locator(".bm-proxybar").count() == 1)
    measure(pg, "proxy_shop")
    g(pg, "#/store/1"); pg.locator(".bm-menu-card").first.click(); pg.wait_for_timeout(1200)
    radios = pg.locator("input[type=radio][data-change=opt]")
    if radios.count(): radios.first.evaluate("e=>e.click()"); pg.wait_for_timeout(300)
    pg.locator("[data-act=add]").click(); pg.wait_for_timeout(1200)
    if pg.locator("[data-sheet-ok]").count(): pg.locator("[data-sheet-ok]").click(); pg.wait_for_timeout(1200)
    cart = call(pg, "GET", f"/api/cart?for_user_id={senior['user_id']}")
    step("대신 담기(for_user_id 장바구니)", cart["status"] == 200 and len(cart["data"]["cart"]["items"]) >= 1)
    g(pg, "#/checkout", 1800); measure(pg, "proxy_checkout")
    if pg.locator("input[name=addr]").count() and not pg.locator("input[name=addr]:checked").count():
        pg.locator("input[name=addr]").first.check(force=True); pg.wait_for_timeout(1000)
    pg.locator("[data-act=order]").click(); pg.wait_for_timeout(400)
    if pg.locator("[data-sheet-ok]").count(): pg.locator("[data-sheet-ok]").click()
    pg.wait_for_timeout(2500)
    h = pg.evaluate("location.hash")
    msg = pg.locator(".bm-sheet__desc").inner_text() if pg.locator(".bm-sheet__desc").count() else ""
    step("어르신 대신 주문 넣기", h.startswith("#/pay/") or h.startswith("#/order/"), h + " " + msg)
    pg.evaluate("sessionStorage.removeItem('bm_proxy')")
    g(pg, f"#/orders?tab=orders&for={senior['user_id']}"); measure(pg, "orders_member")
    g(pg, "#/orders?tab=spend", 1800); measure(pg, "spending")
    step("지출 탭: 숫자 타일", pg.locator(".bm-stat").count() >= 3, str(pg.locator(".bm-stat").count()))
    for name, hsh in [("family", "#/family"), ("notifications", "#/notifications"), ("my", "#/my"), ("shop", "#/shop")]:
        g(pg, hsh); measure(pg, name)
    b.close()

hs = [k for k, v in res["pages"].items() if v.get("h_scroll")]
print("\n화면", len(res["pages"]), "개 · 가로 스크롤", len(hs), hs)
print("자바스크립트 오류", len(res["js_errors"]), res["js_errors"][:5])
print("화면에 나온 내부 값(undefined·null·true 등)", res.get("bad_text", {}))
print("API 4xx/5xx", json.dumps(res["api_status"], ensure_ascii=False))
print("준비 중·오류 상태 화면", {k: v["state"] for k, v in res["pages"].items() if v.get("state") not in (None, "ok")})
fails = [s for s in res["steps"] if not s["ok"]]
print("단계", len(res["steps"]), "· 실패", len(fails))
Path(__file__).with_name("check_guardian_result.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
sys.exit(1 if fails or hs or res["js_errors"] or res.get("bad_text") else 0)
