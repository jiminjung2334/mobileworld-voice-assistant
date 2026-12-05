"""T044 (D38) 보호자·주문한 사람 양쪽 배달 현황. Playwright(headless Chromium), 390×844, 전부 실제 API.
실행: scripts/run_dev.sh 8671 을 (새 DB로) 띄운 뒤  python3 tests/web/check_d38.py [http://127.0.0.1:8671] [--shots]
하는 일: 데모 식당 사장님으로 '데모 자동 진행' 켜기(PUT /api/merchant/restaurants/{id}/demo-auto-progress)
→ 어르신 김순자 화면에서 추천 첫 줄 → 확인 → 주문하기 → (허락이 필요하면 보호자가 승인) → 진행 화면
→ 1초마다 보호자 홈 카드·어르신 진행 화면의 '지금 단계'를 읽어 단계별로 바뀐 시각(주문 뒤 초)을 기록
→ 중간에 어르신 홈(진행 중 한 줄 + 메뉴 3줄 첫 화면), 보호자 주문 상세 막대 확인
→ 도착 뒤 보호자 카드 '도착했어요' → 30초 뒤 '최근 주문'으로
→ 아이 하늘도 같은 확인(보호자 구성원 화면 '지금 주문'과 아이 진행 화면, 고르기 화면 위 한 줄)."""
import json, re, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = next((a for a in sys.argv[1:] if a.startswith("http")), "http://127.0.0.1:8671")
SHOTS = "--shots" in sys.argv
CAP = Path(__file__).resolve().parents[2] / "docs" / "06_design_captures"
STEP_WORD = {"s0": "받았어요", "s1": "만드는 중", "s2": "오는 중", "s3": "도착", "approval": "허락 기다림", "payment": "결제 기다림"}
res = {"steps": [], "js_errors": [], "api_status": {}, "pages": {}, "timeline": {}}

def step(name, ok, detail=""):
    res["steps"].append({"step": name, "ok": bool(ok), "detail": detail}); print(("OK  " if ok else "FAIL"), name, detail)

def call(pg, method, path, body=None, slot="guardian", idem=False):
    return pg.evaluate("""async ([m,p,b,s,i])=>{const h={'X-BM-Slot':s}; if(b!==null) h['Content-Type']='application/json'; if(i) h['Idempotency-Key']=crypto.randomUUID();
      const r=await fetch(p,{method:m,headers:h,body:b===null?undefined:JSON.stringify(b)}); let d=null; try{d=await r.json()}catch(e){}; return {status:r.status,data:d}}""", [method, path, body, slot, idem])

def measure(pg, name):
    pg.wait_for_timeout(200)
    sw = pg.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth]")
    bad = pg.evaluate("(document.body.innerText.match(/\\b(undefined|null|NaN|false|true)\\b|\\[object/g)||[]).join(',')")
    if bad: res.setdefault("bad_text", {})[name] = bad
    res["pages"][name] = {"scroll": sw, "h_scroll": sw[0] > sw[1]}

def shot(pg, fname):
    if SHOTS:
        CAP.mkdir(parents=True, exist_ok=True); pg.screenshot(path=str(CAP / fname)); print("캡처", CAP / fname)

# 화면의 '지금 단계' 읽기: 보호자 = 홈 카드(.g-track), 어르신 = 진행 화면(.bm-steps), 아이 = 진행 화면(.bm-steps)
CUR_G = """(()=>{const t=document.querySelector('.g-track'); if(!t) return null; const c=t.querySelector('[aria-current=step]'); return c? c.dataset.step : 'none'})()"""
CUR_S = """(()=>{const t=document.querySelector('#main .bm-steps'); if(!t) return (document.querySelector('#main h1')||{}).textContent||null;
  const lis=[...t.querySelectorAll('li')]; const i=lis.findIndex(l=>l.getAttribute('aria-current')==='step'); return i<0?'none':'s'+i})()"""

def watch(pages, until_s=45, stop=None):
    """pages: {이름: (page, js)}. 1초마다 읽고, 값이 바뀐 시각(초)을 남긴다."""
    t0 = time.time(); seen = {k: [] for k in pages}
    while time.time() - t0 < until_s:
        for k, (pg, js) in pages.items():
            try: v = pg.evaluate(js)
            except Exception as e: v = "err"
            if not seen[k] or seen[k][-1][1] != v: seen[k].append((round(time.time() - t0, 1), v))
        if stop and stop(seen): break
        time.sleep(1)
    return seen

def fmt(seq): return " → ".join(f"{STEP_WORD.get(v, v)}@{t}s" for t, v in seq)

with sync_playwright() as p:
    b = p.chromium.launch()
    def ctx_page(tag):
        c = b.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR", timezone_id="Asia/Seoul")
        pg = c.new_page()
        pg.on("pageerror", lambda e: res["js_errors"].append(f"{tag} pageerror: " + str(e)))
        pg.on("console", lambda m: res["js_errors"].append(f"{tag} console: " + m.text) if m.type == "error" and "Failed to load resource" not in m.text and "bad HTTP response" not in m.text else None)
        def on_resp(r):
            if "/api/" in r.url and r.status >= 400:
                k = f"{tag} {r.status} {r.request.method} {re.sub(r'[0-9]+|(ord|apr|pay)_[A-Za-z0-9]+', '#', r.url.split(BASE)[-1].split('?')[0])}"
                res["api_status"][k] = res["api_status"].get(k, 0) + 1
        pg.on("response", on_resp)
        pg.goto(BASE + "/?stay=1")
        return c, pg

    gc, gp = ctx_page("보호자")
    al = call(gp, "GET", "/api/auth/demo-accounts", slot="app")["data"]["accounts"]
    acc = {a["display_name"]: a for a in al}
    g = next(a for a in al if a["role"] == "guardian")
    step("데모 로그인 보호자", call(gp, "POST", "/api/auth/demo-login", {"user_id": g["user_id"]})["status"] == 200, g["display_name"])

    # 0) 데모 식당 '데모 자동 진행' 켜기(사장님 화면이 쓰는 API)
    mc, mp = ctx_page("사장님")
    mer = next(a for a in al if a["role"] == "merchant")
    call(mp, "POST", "/api/auth/demo-login", {"user_id": mer["user_id"]}, slot="merchant")
    rs = (call(mp, "GET", "/api/merchant/restaurants", slot="merchant")["data"] or {}).get("restaurants", [])
    demo = next((r for r in rs if r.get("is_demo") or r.get("status") == "demo"), None)
    r = call(mp, "PUT", f"/api/merchant/restaurants/{demo['id']}/demo-auto-progress", {"enabled": True}, slot="merchant") if demo else {"status": 0, "data": None}
    step("데모 식당 '데모 자동 진행' 켜기", r["status"] == 200 and ((r["data"] or {}).get("restaurant") or {}).get("demo_auto_progress") is True, f"HTTP {r['status']} {demo and demo['name']}")
    mc.close()

    fam = call(gp, "GET", "/api/family")["data"]["members"]
    mem = {m["display_name"]: m for m in fam}
    soonja, sky = mem.get("김순자"), mem.get("하늘")
    for m in (soonja, sky):
        for o in (call(gp, "GET", f"/api/orders/active?for_user_id={m['user_id']}")["data"] or {}).get("orders", []):
            call(gp, "POST", f"/api/orders/{o['id']}/cancel", {"reason_code": "etc"}, idem=True)

    def approve_if_needed(oid, who):
        """허락·결제 대기면 보호자가 승인(필요하면 테스트 결제)까지 API 로 진행. 진행 단계 표시는 화면이 하는 일이라 여기서는 대기만 푼다."""
        for _ in range(6):
            o = call(gp, "GET", f"/api/orders/{oid}")["data"]["order"]
            if o["status"] == "awaiting_approval" and o.get("approval"):
                rr = call(gp, "POST", f"/api/approvals/{o['approval']['id']}/approve", {}, idem=True)
                step(f"{who}: 보호자 승인(API)", rr["status"] in (200, 201), f"HTTP {rr['status']} {(rr['data'] or {}).get('code') or ''}")
            elif o["status"] == "awaiting_payment":
                rr = call(gp, "POST", f"/api/orders/{oid}/payments", None, idem=True)
                pay = (rr["data"] or {}).get("payment") or {}
                step(f"{who}: 테스트 결제 요청(API)", rr["status"] in (200, 201), f"HTTP {rr['status']} next {pay.get('next_action')}")
                if pay.get("next_action") == "open_checkout": return o
            else:
                return o
            time.sleep(1)
        return o

    # ───── 1) 어르신 김순자 ─────
    sc, sp = ctx_page("어르신")
    step("데모 로그인 김순자", call(sp, "POST", "/api/auth/demo-login", {"user_id": soonja["user_id"]}, slot="senior")["status"] == 200)
    gp.goto(BASE + "/guardian/#/"); gp.wait_for_selector("h1", timeout=8000); gp.wait_for_timeout(1500)
    step("보호자 홈: 주문 전 '진행 중인 주문이 없어요'", gp.locator(".g-track").count() == 0, f"막대 {gp.locator('.g-track').count()}")
    sp.goto(BASE + "/senior/#home"); sp.wait_for_selector("#main h1", timeout=10000); sp.wait_for_timeout(1200)
    if sp.locator("[data-act=rate-later]").count(): sp.locator("[data-act=rate-later]").click()   # 지난 주문 별점 요청(D32)이 먼저 뜨면 '나중에 하기'
    sp.wait_for_selector(".sr-row", timeout=10000); sp.wait_for_timeout(800)
    sp.locator(".sr-row").first.click(); sp.wait_for_selector("[data-act=order]", timeout=8000); sp.wait_for_timeout(500)
    btn = sp.locator("[data-act=order]")
    step("어르신 확인 화면 주문 버튼", btn.is_enabled(), btn.inner_text())
    t_order = time.time()
    btn.click()
    sp.wait_for_function("location.hash.startsWith('#status/') || location.hash.startsWith('#wait/')", timeout=8000)
    oid = sp.evaluate("location.hash.split('/')[1]")
    first_route = sp.evaluate("location.hash.split('/')[0]")
    step("주문 후 바로 진행 화면으로", first_route in ("#status", "#wait"), f"{first_route} 주문 {oid} ({round(time.time() - t_order, 1)}s)")
    o0 = approve_if_needed(oid, "김순자")
    # 같은 어르신 기기의 두 번째 탭: 홈(진행 중 한 줄 + 메뉴 3줄)
    sp2 = sc.new_page()
    sp2.on("pageerror", lambda e: res["js_errors"].append("어르신 홈 pageerror: " + str(e)))
    seen_home = {}
    def senior_home_check():
        sp2.goto(BASE + "/senior/#home"); sp2.wait_for_selector("#main h1", timeout=8000); sp2.wait_for_timeout(1200)
        if sp2.locator("[data-act=rate-later]").count(): sp2.locator("[data-act=rate-later]").click()
        sp2.wait_for_selector(".sr-row", timeout=8000); sp2.wait_for_timeout(600)
        dock = sp2.evaluate("document.querySelector('.sr-dock').getBoundingClientRect().top")
        rows = sp2.evaluate("[...document.querySelectorAll('.sr-row')].slice(0,3).map(e=>Math.round(e.getBoundingClientRect().bottom))")
        act = sp2.locator(".sr-active")
        seen_home.update({"active": act.count(), "text": act.inner_text() if act.count() else "", "rows": rows, "dock": round(dock),
                          "h": sp2.evaluate("document.querySelector('.sr-active') ? Math.round(document.querySelector('.sr-active').getBoundingClientRect().height) : 0")})
        measure(sp2, "senior_home_active"); shot(sp2, "v6_d38_senior_home_active.png")
    pages = {"보호자 홈": (gp, CUR_G), "어르신 진행": (sp, CUR_S)}
    did = {"home": False, "shot_g": False, "shot_s": False}
    t_watch = time.time()
    def stop(seen):
        gv = seen["보호자 홈"][-1][1]; sv = seen["어르신 진행"][-1][1]
        if not did["shot_g"] and gv in ("s1", "s2"): shot(gp, "v6_d38_guardian_tracking.png"); measure(gp, "guardian_home_tracking"); did["shot_g"] = True
        if not did["shot_s"] and sv in ("s1", "s2"):
            sp.evaluate("window.scrollTo(0, 0)")
            shot(sp, "v6_d38_senior_tracking.png"); measure(sp, "senior_status_tracking"); did["shot_s"] = True
        if not did["home"] and sv == "s1": senior_home_check(); did["home"] = True
        return gv == "s3" and sv == "s3"
    seen = watch(pages, 50, stop)
    off = round(t_watch - t_order, 1)
    for k in seen: seen[k] = [(round(t + off, 1), v) for t, v in seen[k]]
    res["timeline"]["김순자"] = {k: seen[k] for k in seen}
    of = call(gp, "GET", f"/api/orders/{oid}")["data"]["order"]
    res["timeline"]["김순자_server"] = [(h["status"], h["at"], h.get("demo_auto")) for h in of.get("history") or []]
    print("  서버 기록:", " ".join(f"{h['status']}({h['at'][11:19]})" for h in of.get("history") or []))
    print("  보호자 홈:", fmt(seen["보호자 홈"])); print("  어르신 진행:", fmt(seen["어르신 진행"]))
    for name in ("보호자 홈", "어르신 진행"):
        vs = [v for _, v in seen[name]]
        order_ok = [v for v in vs if v in ("s0", "s1", "s2", "s3")]
        step(f"김순자 주문 → {name}: 4단계가 새로고침 없이 차례로 바뀜(받았어요→만드는 중→오는 중→도착)",
             order_ok == sorted(order_ok) and "s1" in order_ok and "s2" in order_ok and order_ok[-1] == "s3", fmt(seen[name]))
    arrive = [t for t, v in seen["보호자 홈"] if v == "s3"]
    step("약 30초 안팎에 도착까지(주문 뒤 50초 안)", bool(arrive) and arrive[0] <= 50, f"보호자 화면 도착 {arrive[:1]}s")
    step("어르신 홈: 진행 중 주문 한 줄(메뉴 3줄 위)", seen_home.get("active") == 1, f"{seen_home.get('text')!r} 높이 {seen_home.get('h')}px")
    step("어르신 홈(D36): 진행 중 한 줄이 있어도 메뉴 3줄이 첫 화면(도움 요청 위) 안", bool(seen_home.get("rows")) and len(seen_home["rows"]) == 3 and max(seen_home["rows"]) <= seen_home.get("dock", 0),
         f"3번째 줄 아래 {seen_home.get('rows')} / 도움 요청 위 {seen_home.get('dock')}")
    # 보호자: 도착했어요 → 30초 뒤 최근 주문
    gtxt = gp.locator("#view").inner_text()
    step("보호자 홈: 도착하면 '도착했어요'", "도착했어요" in gtxt, re.sub(r"\s+", " ", gtxt)[:0] + ("도착했어요 보임" if "도착했어요" in gtxt else "없음"))
    gp.wait_for_function("!document.querySelector('.g-track') && !!document.querySelector('.g-recent')", timeout=45000)
    t_recent = round(time.time() - t_order, 1)
    step("보호자 홈: 잠시 뒤 '최근 주문'으로 옮김(새로고침 없이)", gp.locator(".g-recent").count() >= 1, f"주문 뒤 {t_recent}s · {gp.locator('.g-recent').first.inner_text()[:40]}")
    # 보호자 주문 상세: D38 막대(시각 포함)
    gp.goto(BASE + f"/guardian/#/order/{oid}"); gp.wait_for_selector(".g-track", timeout=8000); gp.wait_for_timeout(500)
    nst = gp.locator(".bm-steps").count(); ntime = gp.locator(".g-track .g-step__time").count()
    step("보호자 주문 상세: 배달 현황 막대 1개(공용 막대 대신) + 단계 시각", nst == 1 and ntime >= 4, f"막대 {nst} · 시각 {ntime}개 · {gp.locator('.g-track').inner_text().replace(chr(10), ' ')[:80]}")
    measure(gp, "guardian_order_detail")
    sc.close()

    # ───── 2) 아이 하늘 ─────
    kc, kp = ctx_page("아이")
    step("데모 로그인 하늘", call(kp, "POST", "/api/auth/demo-login", {"user_id": sky["user_id"]}, slot="child")["status"] == 200)
    gp.goto(BASE + f"/guardian/#/member/{sky['id']}?tab=limits"); gp.wait_for_selector("#g-member-track", timeout=8000); gp.wait_for_timeout(1200)
    kp.goto(BASE + "/child/#pick"); kp.wait_for_selector("#main h1", timeout=10000); kp.wait_for_timeout(1500)
    if kp.locator("[data-act=rate-later]").count(): kp.locator("[data-act=rate-later]").click()
    kp.wait_for_selector(".bm-pick-card", timeout=10000); kp.wait_for_timeout(600)
    kp.locator(".bm-pick-card").first.click(); kp.wait_for_selector("[data-act=order]", timeout=8000); kp.wait_for_timeout(400)
    t_order = time.time()
    kp.locator("[data-act=order]").click()
    kp.wait_for_function("location.hash.startsWith('#order/')", timeout=8000)
    koid = kp.evaluate("location.hash.split('/')[1]")
    step("아이: 주문 후 바로 진행 화면으로", True, f"주문 {koid} ({round(time.time() - t_order, 1)}s)")
    kp.wait_for_timeout(500)
    k_first = kp.locator("#main h1").inner_text()
    try: gp.wait_for_function("!!document.querySelector('#g-member-track .g-track')", timeout=8000)
    except Exception: pass
    g_secs = round(time.time() - t_order, 1)
    g_first = gp.evaluate("(()=>{const t=document.querySelector('#g-member-track .g-track'); if(!t) return null; const c=t.querySelector('[aria-current=step]'); return c?c.dataset.step:'none'})()")
    step("보호자 구성원 화면: 아이 주문이 '지금 주문'에 새로고침 없이 나타남(8초 안, 대기 단계 포함)", g_first is not None, f"주문 뒤 {g_secs}s · 보호자 지금 단계 {STEP_WORD.get(g_first, g_first)} · 아이 제목 {k_first!r}")
    approve_if_needed(koid, "하늘")
    kp2 = kc.new_page()
    kpick = {}
    def child_pick_check():
        # 첫 화면을 새로 열면 진행 화면으로 바로 간다(기존 동작). 앱 안에서 '그만할래요 → 다시 볼래요'로 고르기 화면에 돌아온 경우를 본다
        kp2.goto(BASE + "/child/#bye"); kp2.wait_for_selector("[data-act=go-pick]", timeout=8000); kp2.locator("[data-act=go-pick]").click(); kp2.wait_for_timeout(2000)
        a = kp2.locator(".ch-active"); kpick.update({"n": a.count(), "text": a.inner_text() if a.count() else "", "url": kp2.url})
    CUR_GM = CUR_G.replace("'.g-track'", "'#g-member-track .g-track'")
    pages = {"보호자 구성원": (gp, CUR_GM), "아이 진행": (kp, CUR_S)}
    did = {"shot": False, "pick": False}; t_watch = time.time()
    def stop2(seen):
        kv = seen["아이 진행"][-1][1]; gv = seen["보호자 구성원"][-1][1]
        if not did["shot"] and kv in ("s1", "s2"):
            kp.evaluate("(()=>{const h=document.querySelector('#main .ch-head'); window.scrollTo(0, h ? h.getBoundingClientRect().top + scrollY - 8 : 0)})()")
            shot(kp, "v6_d38_child_tracking.png"); measure(kp, "child_order_tracking"); did["shot"] = True
        if not did["pick"] and kv == "s1": child_pick_check(); did["pick"] = True
        return kv == "s3" and gv == "s3"
    seen = watch(pages, 50, stop2)
    off = round(t_watch - t_order, 1)
    for k in seen: seen[k] = [(round(t + off, 1), v) for t, v in seen[k]]
    res["timeline"]["하늘"] = seen
    ko = call(gp, "GET", f"/api/orders/{koid}")["data"]["order"]
    res["timeline"]["하늘_server"] = [(h["status"], h["at"], h.get("demo_auto")) for h in ko.get("history") or []]
    print("  서버 기록:", " ".join(f"{h['status']}({h['at'][11:19]})" for h in ko.get("history") or []))
    print("  보호자 구성원:", fmt(seen["보호자 구성원"])); print("  아이 진행:", fmt(seen["아이 진행"]))
    for name in ("보호자 구성원", "아이 진행"):
        order_ok = [v for _, v in seen[name] if v in ("s0", "s1", "s2", "s3")]
        step(f"하늘 주문 → {name}: 4단계가 새로고침 없이 차례로 바뀜", order_ok == sorted(order_ok) and "s1" in order_ok and "s2" in order_ok and order_ok[-1:] == ["s3"], fmt(seen[name]))
    step("아이 고르기 화면 위: 지금 오는 음식 한 줄(그림+단계)", kpick.get("n") == 1, f"{kpick.get('text')!r} ({kpick.get('url', '').split('#')[-1]})")
    measure(gp, "guardian_member_tracking")
    kc.close()
    b.close()

hs = [k for k, v in res["pages"].items() if v.get("h_scroll")]
print("\n화면", len(res["pages"]), "개 · 가로 스크롤", len(hs), hs)
print("자바스크립트 오류", len(res["js_errors"]), res["js_errors"][:5])
print("화면에 나온 내부 값", res.get("bad_text", {}))
print("API 4xx/5xx", json.dumps(res["api_status"], ensure_ascii=False))
fails = [s for s in res["steps"] if not s["ok"]]
print("단계", len(res["steps"]), "· 실패", len(fails))
Path(__file__).with_name("check_d38_result.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
sys.exit(1 if fails or hs or res["js_errors"] or res.get("bad_text") else 0)
