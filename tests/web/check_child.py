#!/usr/bin/env python3
"""어린이 화면(web/child/) 브라우저 점검 — T031, frontend-engineer.

아동 UX 문서(docs/05_child_ux_requirements.md 7절) T-1~T-17 중 화면으로 확인할 수 있는 T-11~T-16 과
공통 항목(가로 스크롤·대비·제목·콘솔)을 실제 렌더 결과로 잰다. T-1~T-10 은 서버 통합 테스트 몫이고, T-17(아동 사용성 평가)은 사람 참여자가 없어 미실시.
먼저 서버를 띄운다:  scripts/run_dev.sh 8651
사용:  python3 tests/web/check_child.py [--base http://127.0.0.1:8651] [--shots]

  A. 실제 서버: 데모 아이(미취학 '별', 저학년 '하늘')로 로그인. 아동 요청 API(11.3)가 아직 404 면 "준비 중" 화면이 보이는지 본다.
  B. 계약 모양 모의 응답(page.route, 테스트 안에서만): 고르기 → 확인 → 먹고 싶어요 → 기다림 → 좋대요/다음에/그만할래요, 409 문구.
     **화면 코드에는 가짜 데이터가 없다.**
"""
import argparse, json, os, re, sys, time
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("--base", default="http://127.0.0.1:8651")
ap.add_argument("--shots", action="store_true")
args = ap.parse_args()
BASE = args.base.rstrip("/")
SHOT_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "docs", "06_design_captures")

MEASURE = r"""
() => {
  const R = {}; const de = document.documentElement;
  R.scrollWidth = de.scrollWidth; R.clientWidth = de.clientWidth;
  const vis = (el) => { if (!el || el.nodeType !== 1) return false; const r = el.getBoundingClientRect(); if (r.width < 1 || r.height < 1) return false;
    for (let e = el; e && e.nodeType === 1; e = e.parentElement) { const cs = getComputedStyle(e); if (cs.display === 'none' || cs.visibility === 'hidden' || e.hidden) return false; if (e !== el && parseFloat(cs.opacity) === 0) return false; } return true; };
  const srOnly = (el) => { for (let e = el; e && e.nodeType === 1; e = e.parentElement) { const cs = getComputedStyle(e); if (cs.position === 'absolute' && (cs.clipPath !== 'none' || cs.clip !== 'auto')) return true; } return false; };
  const sheetOpen = !!document.querySelector('#sheet-host:not([hidden])');
  const inScope = (el) => !sheetOpen || el.closest('#sheet-host');
  const tw = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); const texts = [];
  for (let n = tw.nextNode(); n; n = tw.nextNode()) { if (!n.nodeValue.trim()) continue; const p = n.parentElement;
    if (!p || ['SCRIPT','STYLE'].includes(p.tagName) || !vis(p) || srOnly(p)) continue; texts.push({ p, t: n.nodeValue.trim().slice(0, 30) }); }
  R.minFont = Math.min(...texts.map(x => parseFloat(getComputedStyle(x.p).fontSize)));
  const rgb = (s) => (s.match(/[\d.]+/g) || [0,0,0]).map(Number);
  const lum = (c) => { const f = (v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126*f(c[0]) + 0.7152*f(c[1]) + 0.0722*f(c[2]); };
  const bgOf = (el) => { for (let e = el; e; e = e.parentElement) { const cs = getComputedStyle(e); const c = rgb(cs.backgroundColor); const a = c.length > 3 ? c[3] : 1; if (a >= 0.99) return c; if (a > 0.01) return null; } return [255,255,255]; };
  R.contrastMin = 99; R.contrastViol = [];
  texts.forEach(x => { const bg = bgOf(x.p); if (!bg) return; const fg = rgb(getComputedStyle(x.p).color); const l1 = lum(fg), l2 = lum(bg);
    const cr = (Math.max(l1,l2) + .05) / (Math.min(l1,l2) + .05); R.contrastMin = Math.min(R.contrastMin, cr); if (cr < 4.5) R.contrastViol.push(x.t); });
  R.contrastMin = Math.round(R.contrastMin * 100) / 100;
  const SEL = 'a[href], button, input, select, textarea, [role=button], [role=link], [tabindex]:not([tabindex="-1"])';
  const clk = [...document.querySelectorAll(SEL)].filter(el => vis(el) && inScope(el) && el.id !== 'main');
  R.clickables = clk.length;
  R.minTouch = Math.min(...clk.map(el => { const r = el.getBoundingClientRect(); return Math.min(r.width, r.height); }).concat([999]));
  R.touch44 = clk.filter(el => { const r = el.getBoundingClientRect(); return r.width < 44 || r.height < 44; }).map(el => el.textContent.trim().slice(0, 12));
  R.touch76 = clk.filter(el => { const r = el.getBoundingClientRect(); return r.width < 76 || r.height < 76; }).map(el => el.textContent.trim().slice(0, 12));
  R.pickCards = [...document.querySelectorAll('.bm-pick-card')].filter(vis).length;
  // T-11 외부 링크·광고·타이머
  R.externalLinks = [...document.querySelectorAll('a[href]')].filter(a => { try { return new URL(a.href).origin !== location.origin; } catch (e) { return true; } }).map(a => a.href);
  R.inputs = [...document.querySelectorAll('input, textarea, select, [contenteditable]')].filter(vis).length;
  R.thirdPartyScripts = [...document.scripts].filter(s => s.src && new URL(s.src).origin !== location.origin).length;
  R.listen = [...document.querySelectorAll('.bm-listen')].filter(vis).length;
  R.watch = /볼 수 있어요/.test(document.body.innerText);
  R.text = document.body.innerText;
  R.h1 = [...document.querySelectorAll('h1')].filter(vis).map(h => h.textContent.trim());
  R.lang = de.lang; R.wordBreak = getComputedStyle(document.body).wordBreak;
  R.brokenImg = [...document.images].filter(im => vis(im) && im.complete && im.naturalWidth === 0).map(im => im.getAttribute('src'));
  R.noName = clk.filter(el => !(el.getAttribute('aria-label') || el.textContent.trim())).length;
  return R;
}
"""
FORBID = re.compile(r"주문하기|결제|카드|남은 시간|초 남|분 남|서둘러|한정|인기|곧 품절|지금 안 먹으면|포인트|스티커|보상|안 돼요|나쁜|안전해요|광고")
PRICE = re.compile(r"\d[\d,]*\s*원")
results, shots = {}, []


def rec(cid, scene, ok, memo=""):
    results.setdefault(cid, []).append((scene, ok, memo))


def measure(page, scene, pre=True, expect_watch=True, pick_screen=False):
    page.wait_for_timeout(250)
    m = page.evaluate(MEASURE)
    rec("C3 가로 스크롤", scene, m["scrollWidth"] <= m["clientWidth"], f"{m['scrollWidth']}/{m['clientWidth']}")
    rec("C5 대비", scene, not m["contrastViol"], f"최저 {m['contrastMin']}, 4.5 미만 {len(m['contrastViol'])}")
    rec("C17 제목·언어", scene, len(m["h1"]) == 1 and m["lang"] == "ko" and m["wordBreak"] == "keep-all", f"h1={m['h1']}")
    rec("C15 이름·그림", scene, m["noName"] == 0 and not m["brokenImg"], f"이름 없음 {m['noName']}, 깨진 그림 {m['brokenImg']}")
    rec("T-11 외부 링크·광고·타이머·금지 문구", scene, not m["externalLinks"] and m["thirdPartyScripts"] == 0 and not FORBID.findall(m["text"]),
        f"외부 링크 {len(m['externalLinks'])}, 외부 스크립트 {m['thirdPartyScripts']}, 금지 낱말 {FORBID.findall(m['text'])}")
    lim = 4 if pre else 6
    rec("T-12 버튼 크기·선택지 수", scene, not m["touch44"] and (not pick_screen or m["pickCards"] <= lim),
        f"누르는 요소 {m['clickables']}개, 최소 변 {round(m['minTouch'])}px, 44 미만 {m['touch44']}, 76(약 2cm) 미만 {len(m['touch76'])}, 그림 카드 {m['pickCards']}/{lim}")
    rec("T-13 듣기 버튼·입력칸 없음", scene, m["listen"] >= 1 and m["inputs"] == 0, f"다시 듣기 {m['listen']}, 입력칸 {m['inputs']}")
    if expect_watch:
        rec("T-14 보호자가 볼 수 있음 표시", scene, m["watch"], "")
    rec("T-15 '주문하기·결제' 없음 / 금액 없음", scene, not re.search(r"주문하기|결제", m["text"]) and not PRICE.search(m["text"]), f"금액 글자 {PRICE.findall(m['text'])}")
    rec("T-16 테스트 표시", scene, "연습" in m["text"] or "테스트" in m["text"], "")
    return m


def shot(page, name):
    if not args.shots:
        return
    os.makedirs(SHOT_DIR, exist_ok=True)
    p = os.path.join(SHOT_DIR, f"v6_child_{name}.png"); page.screenshot(path=p, full_page=True)
    shots.append(os.path.relpath(p, os.path.join(os.path.dirname(__file__), "..", "..")))


def login(br, name=None, role="child", w=390, h=844, slot=None):
    slot = slot or ("guardian" if role == "guardian" else "child")
    ctx = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, locale="ko-KR")
    accts = ctx.request.get(BASE + "/api/auth/demo-accounts").json()["accounts"]
    uid = next(a["user_id"] for a in accts if a["role"] == role and (name is None or a["display_name"] == name))
    r = ctx.request.post(BASE + "/api/auth/demo-login", headers={"X-BM-Slot": slot}, data={"user_id": uid}); assert r.ok, r.text()
    return ctx


def watch(page, store):
    page.on("console", lambda msg: store["console"].append(msg.text) if msg.type == "error" else None)
    page.on("pageerror", lambda exc: store["pageerror"].append(str(exc)))
    page.on("response", lambda r: store["bad"].append((r.status, r.request.method, r.url.replace(BASE, ""))) if r.status >= 400 else None)


MENUS = [{"id": 800 + i, "name": n, "restaurant_name": "데모 한식당", "image_url": f"/shared/img/sample_menus/{img}.jpg", "image_is_example": True}
         for i, (n, img) in enumerate([("단호박죽", "m05"), ("잔치국수", "m11"), ("소불고기", "m09"), ("고등어구이", "m02"), ("전복죽", "m04"), ("들깨미역국", "m01")])]


def main():
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        print("== A. 실제 서버 ==")
        for name, pre in (("별", True), ("하늘", False)):
            store = {"console": [], "pageerror": [], "bad": []}
            ctx = login(br, name); page = ctx.new_page(); watch(page, store)
            page.goto(BASE + "/child/"); page.wait_for_load_state("networkidle"); page.wait_for_timeout(400)
            txt = page.locator("main").inner_text().replace("\n", " ")
            strip = page.locator("#teststrip").inner_text()
            rec("흐름", f"A {name}({'미취학' if pre else '저학년'}) 첫 화면", any(k in txt for k in ("준비 중", "뭐 먹고 싶어요", "고른 음식", "물어봤어요", "좋대요")), txt[:70])
            rec("흐름", f"A {name} 테스트 띠 문구", strip == ("이건 연습이에요. 진짜 음식은 안 와요." if pre else "테스트 주문이에요. 실제 음식은 배달되지 않아요."), strip)
            measure(page, f"A {name} 첫 화면", pre=pre); shot(page, f"real_{'pre' if pre else 'lower'}")
            cons = [c for c in store["console"] if "Failed to load resource" not in c]
            other = [b for b in store["bad"] if not (b[0] == 404 and b[2].startswith("/api/"))]
            a404 = sorted({b[2].split("?")[0] for b in store["bad"] if b[0] == 404 and b[2].startswith("/api/")})
            rec("C20 콘솔·응답", f"A {name}", not cons and not store["pageerror"] and not other, f"콘솔 {len(cons)}, 페이지 오류 {len(store['pageerror'])}, 아직 없는 API 404 {a404}, 그 밖 {other}")
            ctx.close()
        c = br.new_context(); p = c.new_page(); p.goto(BASE + "/child/"); p.wait_for_timeout(1500)
        rec("흐름", "A 로그인 없음 → /?next=/child/", "/?next=" in p.url, p.url.replace(BASE, "")); c.close()
        c = login(br, role="senior"); p = c.new_page(); p.goto(BASE + "/child/"); p.wait_for_timeout(1200)
        rec("흐름", "A 어르신 세션 → 볼 수 없어요", "볼 수 없어요" in p.locator("main").inner_text(), ""); c.close()

        print("== A2. 실제 서버 요청 흐름(아동 요청·승인 API 가 있을 때) ==")
        g = login(br, role="guardian"); GH = {"X-BM-Slot": "guardian", "Origin": BASE}
        # 설정: 보호자가 허용 음식을 정한다(실제 API, 계약 13절). 아이 화면은 이 목록만 보여 준다.
        fam = g.request.get(BASE + "/api/family", headers={"X-BM-Slot": "guardian"}).json()
        kids = {m["display_name"]: m for m in fam.get("members", []) if m["member_role"] == "child"}
        for nm, m in kids.items():
            g.request.put(BASE + f"/api/family/members/{m['id']}/limits/allowed-menus", headers=GH, data={"menus_mode": "allowlist", "menu_ids": [1, 5, 7, 11, 4, 9]})
        # 앞선 실행에서 남은 승인 대기는 보호자가 거절해 둔다
        pend = g.request.get(BASE + "/api/approvals?status=pending", headers=GH)
        for a in (pend.json().get("approvals", []) if pend.ok else []):
            g.request.post(BASE + f"/api/approvals/{a['id']}/reject", headers={**GH, "Idempotency-Key": "cleanup-" + a["id"]}, data={"reason_code": "etc"})
        for name, pre in (("별", True), ("하늘", False)):
            store = {"console": [], "pageerror": [], "bad": []}
            ctx = login(br, name); page = ctx.new_page(); watch(page, store)
            page.goto(BASE + "/child/#pick"); page.wait_for_load_state("networkidle"); page.wait_for_timeout(400)
            n = page.locator(".bm-pick-card").count()
            if not n:
                rec("흐름", f"A2 {name} 허용 음식 카드", False, page.locator("main").inner_text()[:60].replace("\n", " ")); ctx.close(); continue
            rec("흐름", f"A2 {name} 허용 음식 카드", n == (4 if pre else 6), f"{n}장(허용 6개, 한 쪽 {4 if pre else 6}개)")
            measure(page, f"A2 {name} 고르기(실제)", pre=pre, pick_screen=True); shot(page, f"pick_real_{'pre' if pre else 'lower'}")
            page.locator(".bm-pick-card").first.click(); page.get_by_role("button", name="먹고 싶어요").click()
            page.wait_for_url(re.compile(r"#(req|end)/"), timeout=10000); page.wait_for_timeout(500)
            txt = page.locator("main").inner_text().replace("\n", " ")
            rec("흐름", f"A2 {name} 먹고 싶어요 → 기다림", "#req/" in page.url and "물어봤어요" in txt, page.url.split("#")[-1] + " / " + txt[:50])
            measure(page, f"A2 {name} 기다림(실제)", pre=pre)
            rid = page.url.split("/")[-1]
            if pre and "#req/" in page.url:
                aps = g.request.get(BASE + "/api/approvals?status=pending", headers=GH)
                mine = [a for a in (aps.json().get("approvals", []) if aps.ok else []) if a.get("requester", {}).get("display_name") == name]
                if mine:
                    t0 = time.time(); ar = g.request.post(BASE + f"/api/approvals/{mine[0]['id']}/approve", headers={**GH, "Idempotency-Key": "t031-" + mine[0]["id"]})
                    try:
                        page.wait_for_selector("h1:has-text('좋대요')", timeout=12000); dt = time.time() - t0
                        rec("흐름", f"A2 {name} 보호자 승인 → 좋대요(폴링)", dt <= 10, f"{dt:.1f}초 (승인 응답 {ar.status})")
                        measure(page, f"A2 {name} 좋대요(실제)", pre=pre); shot(page, "approved_real_pre")
                    except Exception:
                        rec("흐름", f"A2 {name} 보호자 승인 → 좋대요(폴링)", False, f"12초 안에 안 바뀜(승인 응답 {ar.status}) " + page.locator("main").inner_text()[:50].replace("\n", " "))
                    g.request.post(BASE + f"/api/orders/{mine[0]['order_id']}/cancel", headers={**GH, "Idempotency-Key": "cleanup-o-" + mine[0]["order_id"]}, data={"reason_code": "etc"})
                else:
                    rec("흐름", f"A2 {name} 보호자 승인 요청 찾기", False, f"approvals {aps.status}")
            elif "#req/" in page.url:
                page.get_by_role("button", name="그만할래요").click(); page.get_by_role("button", name="네, 그만할래요").click()
                page.wait_for_selector("h1:has-text('그만했어요')", timeout=8000)
                st = ctx.request.get(BASE + f"/api/child/requests/{rid}", headers={"X-BM-Slot": "child"}).json().get("request", {}).get("status")
                rec("흐름", f"A2 {name} 그만할래요 → 서버 요청 취소", st == "canceled", f"서버 status={st}")
            cons = [c for c in store["console"] if "Failed to load resource" not in c]
            rec("C20 콘솔·응답", f"A2 {name}", not cons and not store["pageerror"] and not store["bad"], f"콘솔 {cons[:2]}, 4xx/5xx {store['bad']}")
            ctx.close()
        g.close()

        print("== B. 계약 모양 모의 응답(page.route) ==")
        for name, pre in (("별", True), ("하늘", False)):
            store = {"console": [], "pageerror": [], "bad": []}
            ctx = login(br, name); page = ctx.new_page(); watch(page, store)
            S = {"menus": {"menus": MENUS, "orderable_now": True, "is_test": True}, "req_status": "requested", "posts": [], "cancels": 0, "post_error": None}

            def creq(st):
                return {"id": 51, "status": st, "items": [{"menu_id": MENUS[0]["id"], "name": MENUS[0]["name"], "image_url": MENUS[0]["image_url"]}],
                        "order_status_label": "가게에서 만들고 있어요" if st == "ordered" else None, "timeline_step": 1 if st == "ordered" else None,
                        "message_key": st, "is_test": True, "created_at": "2026-12-05T03:00:00.000Z"}

            def h(route):
                req = route.request; u = req.url.replace(BASE, ""); m = req.method
                J = lambda d, s=200: route.fulfill(status=s, content_type="application/json", body=json.dumps(d, ensure_ascii=False))
                if u.startswith("/api/child/menus"): return J(S["menus"])
                if u == "/api/child/requests" and m == "POST":
                    S["posts"].append({"key": req.headers.get("idempotency-key"), "body": json.loads(req.post_data)})
                    if S["post_error"]: return J({"error": S["post_error"]}, 409)
                    S["req_status"] = "requested"; return J({"request": creq("requested")}, 201)
                if u.startswith("/api/child/requests?"): return J({"requests": []})
                if u == "/api/child/requests/51/cancel": S["cancels"] += 1; S["req_status"] = "canceled"; return J({"request": creq("canceled")})
                if u == "/api/child/requests/51": return J({"request": creq(S["req_status"])})
                return route.continue_()
            page.route(re.compile(r".*/api/child/.*"), h)
            tag = "pre" if pre else "lower"
            page.goto(BASE + "/child/#pick"); page.wait_for_selector(".bm-pick-card")
            measure(page, f"B {name} 고르기", pre=pre, pick_screen=True); shot(page, f"pick_{tag}")
            if pre:
                page.get_by_role("button", name="다음").click(); page.wait_for_timeout(300)
                rec("흐름", "B 별 다음 쪽(4개씩)", page.locator(".bm-pick-card").count() == 2, f"둘째 쪽 카드 {page.locator('.bm-pick-card').count()}개")
                page.get_by_role("button", name="이전").click(); page.wait_for_timeout(300)
            page.locator(".bm-pick-card").first.click(); page.wait_for_selector("text=먹고 싶어요")
            measure(page, f"B {name} 확인", pre=pre); shot(page, f"confirm_{tag}")
            page.get_by_role("button", name="먹고 싶어요").click(); page.wait_for_selector(".bm-state__title")
            p0 = S["posts"][-1] if S["posts"] else {}
            rec("흐름", f"B {name} 먹고 싶어요 → 요청 1건(메뉴 id 만, 멱등키)", len(S["posts"]) == 1 and list(p0.get("body", {}).keys()) == ["menu_id"] and bool(p0.get("key")), f"{p0}")
            want = "별" if pre else "하늘"
            sent_txt = page.locator(".bm-state__title").inner_text()
            rec("흐름", f"B {name} 보냈어요 문구", sent_txt == ("엄마한테 물어봤어요. 기다려요." if pre else "보호자님께 물어봤어요. 대답을 기다려요."), sent_txt)
            measure(page, f"B {name} 기다림", pre=pre); shot(page, f"wait_{tag}")
            for st, expect in (("ordered", "좋대요!" if pre else "보호자님이 좋다고 했어요."), ("rejected", "오늘은 안 먹기로 했어요" if pre else "이번에는 주문하지 않기로 했어요"), ("expired", "대답이 없었어요" if pre else "시간이 지나서")):
                S["req_status"] = st; page.goto(BASE + f"/child/?r={st}#req/51"); page.wait_for_selector(".bm-state__title")
                t = page.locator("main").inner_text()
                rec("흐름", f"B {name} {st} 화면", expect in t, t.replace("\n", " ")[:50])
                measure(page, f"B {name} {st}", pre=pre); shot(page, f"{st}_{tag}")
            # 그만할래요(요청 취소)
            S["req_status"] = "requested"; page.goto(BASE + "/child/?r=cancel#req/51"); page.wait_for_selector("text=그만할래요")
            page.get_by_role("button", name="그만할래요").click(); page.wait_for_selector("#sheet-host:not([hidden])")
            measure(page, f"B {name} 그만할까요 시트", pre=pre, expect_watch=False)
            page.get_by_role("button", name="네, 그만할래요").click(); page.wait_for_selector("text=그만했어요")
            rec("흐름", f"B {name} 그만할래요 → 취소 API 1건", S["cancels"] == 1, f"{S['cancels']}건")
            # 409 한도 → 아동 문구
            S["post_error"] = {"code": "limit_daily_exceeded", "message": "오늘은 여기까지예요.", "message_key": "limit"}
            page.goto(BASE + "/child/?r=409#confirm/" + str(MENUS[1]["id"])); page.wait_for_selector("text=먹고 싶어요")
            page.get_by_role("button", name="먹고 싶어요").click(); page.wait_for_selector(".bm-state__title")
            t = page.locator(".bm-state__title").inner_text()
            rec("흐름", f"B {name} 한도 초과(409 limit) 문구", t.startswith("오늘"), t)
            measure(page, f"B {name} 한도 초과", pre=pre, expect_watch=False)
            # 쉬는 시간·빈 목록
            S["menus"] = {"menus": [], "orderable_now": False, "message_key": "closed_time", "is_test": True}
            page.goto(BASE + "/child/?r=rest#pick"); page.wait_for_selector(".bm-state__title")
            t = page.locator(".bm-state__title").inner_text()
            rec("흐름", f"B {name} 쉬는 시간", "쉬는 시간" in t or "할 수 없는 시간" in t, t)
            measure(page, f"B {name} 쉬는 시간", pre=pre); shot(page, f"rest_{tag}")
            S["menus"] = {"menus": [], "orderable_now": True, "empty_message": None, "is_test": True}
            page.goto(BASE + "/child/?r=empty#pick"); page.wait_for_selector(".bm-state__title")
            rec("흐름", f"B {name} 허용 음식 없음", "아직 고른 음식이 없어요" in page.locator(".bm-state__title").inner_text(), "")
            cons = [c for c in store["console"] if "Failed to load resource" not in c]
            other = [b for b in store["bad"] if not (b[0] == 404 and b[2].startswith("/api/")) and b[0] != 409]
            rec("C20 콘솔·응답", f"B {name}", not cons and not store["pageerror"] and not other, f"콘솔 {cons[:2]}, 페이지 오류 {store['pageerror'][:2]}, 4xx/5xx(의도한 409·아직 없는 API 404 제외) {other}")
            ctx.close()
        br.close()

    print("\n== 판정 ==")
    tot = {"PASS": 0, "FAIL": 0}
    for cid in results:
        rows = results[cid]; bad = [r for r in rows if not r[1]]
        v = "PASS" if not bad else "FAIL"; tot[v] += 1
        print(f"{cid}: {v} ({len(rows) - len(bad)}/{len(rows)} 장면)")
        for sc, ok, memo in rows:
            if not ok or cid.startswith(("흐름", "T-12", "C20")):
                print(f"    {'ok' if ok else 'NG'} {sc}: {memo}")
    print("미실시·보류: T-1~T-10(서버 통합 테스트 몫), T-17(아동 사용성 평가 — 사람 참여자 없음), 문구가 아이에게 쉬운지(사람 확인). AI·자동 점검이며 사람 평가가 아니다.")
    print(f"요약: PASS {tot['PASS']} / FAIL {tot['FAIL']}" + (f", 캡처 {len(shots)}장" if shots else ""))
    return 0 if tot["FAIL"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
