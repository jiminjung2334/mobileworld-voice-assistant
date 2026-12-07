"""T048 (D41) 보호자 설정에서 가족 번호 계속 보기. Playwright(headless Chromium) 390×844, 전부 실제 API.
실행:  BM_DEMO_LOGIN=1 scripts/run_dev.sh 8675 (새 DB)  →  python3 tests/web/check_d41.py http://127.0.0.1:8675 [--shots]
하는 일: 보호자(이정민) → 김순자 '연결·기기' 탭 → 가족 번호 8칸 보임·옛 15분 문구 없음·위험 안내 → [번호 복사]
  → 그 번호로 어르신 칸 입장(첫 화면 키패드) → 새로고침(D39: 모두 로그아웃) → 같은 번호로 다시 입장
  → 보호자 [새 번호로 바꾸기](확인 창 문구) → 옛 번호로 입장 실패 → 새 번호로 입장 성공 → 아이 화면에 아이 번호 안 보임.
가족 번호 값은 출력·결과 파일에 남기지 않는다(같은지·다른지만 적는다).
--fallback: 서버에 GET …/code 가 아직 없을 때(옛 서버) 화면이 '준비 중' + 옛 번호 만들기로 깨지지 않는지만 본다."""
import json, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = next((a for a in sys.argv[1:] if a.startswith("http")), "http://127.0.0.1:8675")
SHOTS = "--shots" in sys.argv
FALLBACK = "--fallback" in sys.argv
CAP = Path(__file__).resolve().parents[2] / "docs" / "06_design_captures"
SLOTS = ["app", "guardian", "senior", "child", "merchant", "admin"]
OLD_WORDS = ["15분", "한 번만", "다시 볼 수 없어요"]
RISK = "이 번호를 아는 사람은 이 분 화면으로 들어올 수 있어요. 가족에게만 알려 주세요."
res = {"mode": "fallback" if FALLBACK else "d41", "steps": [], "js_errors": [], "api_status": {}, "pages": {}}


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


def call(pg, method, path, body=None, slot="guardian", idem=False):
    return pg.evaluate("""async ([m,p,b,s,i])=>{const h={'X-BM-Slot':s}; if(b!==null) h['Content-Type']='application/json'; if(i) h['Idempotency-Key']=crypto.randomUUID();
      const r=await fetch(p,{method:m,headers:h,body:b===null?undefined:JSON.stringify(b)}); let d=null; try{d=await r.json()}catch(e){}; return {status:r.status,data:d}}""", [method, path, body, slot, idem])


def me(pg, slot):
    r = call(pg, "GET", "/api/me", None, slot)
    return r["status"], ((r["data"] or {}).get("user") or {}).get("display_name")


def hscroll(pg, name):
    sw = pg.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth]")
    res["pages"][name] = {"scroll": sw, "h_scroll": sw[0] > sw[1]}


def shown_code(pg):
    return "".join(pg.locator("section[data-code=ok] .bm-invite .bm-code__slot").all_inner_texts())


def guardian_login(pg, accts):
    g = next(a for a in accts if a["role"] == "guardian" and a["display_name"] == "이정민")
    return call(pg, "POST", "/api/auth/demo-login", {"user_id": g["user_id"]}, "guardian")["status"]


def open_link_tab(pg, mid):
    pg.goto(BASE + f"/guardian/#/member/{mid}?tab=link"); pg.wait_for_timeout(2200)


def enter_code(pg, code, role="senior"):
    """첫 화면 '가족 번호 넣기' 키패드로 번호를 누른다. 돌려줌: (입장 성공?, 화면 메시지)"""
    if f"#/code/{role}" not in pg.url:
        pg.goto(BASE + f"/?role={role}#/code/{role}"); pg.wait_for_timeout(1500)
    pg.locator("#view [data-k=clear]").click()
    for d in code:
        pg.locator(f"#view .bm-keypad [data-k='{d}']").click()
    pg.locator("#view [data-k=ok]").click(); pg.wait_for_timeout(2500)
    msg = pg.locator("#code-msg").inner_text() if pg.locator("#code-msg").count() else ""
    return f"/{role}/" in pg.url and "#/code/" not in pg.url, msg


with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR", permissions=["clipboard-read", "clipboard-write"])
    pg = ctx.new_page(); hook(pg)
    pg.goto(BASE + "/shared/legal/terms.html")
    accts = call(pg, "GET", "/api/auth/demo-accounts", None, "app")
    step("데모 계정 목록 200", accts["status"] == 200, str(accts["status"]))
    accts = (accts["data"] or {}).get("accounts", [])
    step("보호자 이정민 데모 로그인", guardian_login(pg, accts) == 200)
    fam = call(pg, "GET", "/api/family")["data"]["members"]
    sj = next(m for m in fam if m["display_name"] == "김순자")
    ch = next((m for m in fam if m["member_role"] == "child"), None)

    open_link_tab(pg, sj["id"])
    view = pg.locator("#view").inner_text()
    if FALLBACK:
        st = pg.locator("[data-code=none] [data-state]").first.get_attribute("data-state") if pg.locator("[data-code=none] [data-state]").count() else None
        step("옛 서버: 가족 번호 자리 '준비 중' 표시", st == "preparing", str(st))
        step("옛 서버: 연결된 어르신에게 옛 번호 만들기 버튼 없음(연결 전 구성원만)", pg.locator("[data-act=invite]").count() == 0)
        step("옛 서버: 나머지 탭 내용(연결된 기기·정보 고치기) 그대로", "연결된 기기" in view and "정보 고치기" in view)
        hscroll(pg, "fallback_link_senior")
        # 연결 전 구성원: 옛 15분 번호로 연결할 수 있어야 한다
        r = call(pg, "POST", "/api/family/members", {"member_role": "senior", "display_name": "점검어르신"})
        nid = r["data"]["member"]["id"]
        open_link_tab(pg, nid)
        step("옛 서버: 연결 전 구성원은 '가족 번호 만들기'(옛 방식) 보임", pg.locator("[data-act=invite]").count() == 1)
        pg.locator("[data-act=invite]").click(); pg.wait_for_timeout(1500)
        step("옛 서버: 옛 번호 8칸 표시", pg.locator("[data-legacy-invite] .bm-code__slot").count() == 8, str(pg.locator("[data-legacy-invite] .bm-code__slot").count()))
        hscroll(pg, "fallback_link_new")
        if SHOTS: pg.screenshot(path=str(CAP / "v6_d41_guardian_code_fallback.png"))
        call(pg, "DELETE", f"/api/family/members/{nid}")
    else:
        code1 = shown_code(pg)
        api1 = call(pg, "GET", f"/api/family/members/{sj['id']}/code")
        a1 = (api1["data"] or {}).get("code", "")
        step("연결·기기 탭: 김순자 가족 번호 8칸 보임", len(code1) == 8 and code1.isdigit(), f"칸 {pg.locator('section[data-code=ok] .bm-code__slot').count()}")
        step("화면 번호 = 서버 번호(GET …/code), reusable", code1 == re.sub(r"\D", "", a1) and (api1["data"] or {}).get("reusable") is True, "같음" if code1 == re.sub(r"\D", "", a1) else "다름")
        step("옛 문구(15분·한 번만·다시 볼 수 없어요) 없음", not any(w in view for w in OLD_WORDS), str([w for w in OLD_WORDS if w in view]))
        step("위험 안내 문구 보임", RISK in view)
        step("[번호 복사]·[새 번호로 바꾸기] 버튼", pg.locator("[data-act=copyCode]").count() == 1 and pg.locator("[data-act=rotateCode]").count() == 1)
        hscroll(pg, "link_senior")
        if SHOTS:
            CAP.mkdir(parents=True, exist_ok=True)
            pg.locator("section[data-code=ok]").scroll_into_view_if_needed(); pg.wait_for_timeout(300)
            pg.screenshot(path=str(CAP / "v6_d41_guardian_code.png"))
        pg.locator("[data-act=copyCode]").click(); pg.wait_for_timeout(600)
        toast = pg.locator(".bm-toast").last.inner_text() if pg.locator(".bm-toast").count() else ""
        clip = pg.evaluate("navigator.clipboard.readText().catch(()=>'')")
        step("[번호 복사] → 클립보드에 같은 번호, 알림", clip == code1 and "복사했어요" in toast, f"알림 '{toast}' · 클립보드 {'같음' if clip == code1 else '다름'}")
        # 다시 들어와도 같은 번호(계속 보기)
        open_link_tab(pg, sj["id"])
        step("탭 다시 열어도 같은 번호", shown_code(pg) == code1)

        # 어르신 칸 입장 → 새로고침(D39) → 같은 번호로 다시
        ok, msg = enter_code(pg, code1)
        st, who = me(pg, "senior")
        step("그 번호로 어르신 칸 입장(김순자)", ok and st == 200 and who == "김순자", f"{pg.url.split(BASE)[-1]} · {st} {who} {msg}")
        hscroll(pg, "senior_home_1")
        pg.reload(); pg.wait_for_timeout(3500)
        after = {s: me(pg, s)[0] for s in SLOTS}
        step("새로고침 → 모든 칸 로그아웃(D39)", all(v == 401 for v in after.values()), json.dumps(after))
        ok, msg = enter_code(pg, code1)
        st, who = me(pg, "senior")
        step("같은 번호로 다시 입장(여러 번 쓰기)", ok and st == 200 and who == "김순자", f"{pg.url.split(BASE)[-1]} · {st} {who} {msg}")

        # 보호자: 새 번호로 바꾸기
        step("보호자 다시 데모 로그인", guardian_login(pg, accts) == 200)
        open_link_tab(pg, sj["id"])
        pg.locator("[data-act=rotateCode]").click(); pg.wait_for_timeout(500)
        sheet_txt = pg.locator("form.bm-sheet").inner_text() if pg.locator("form.bm-sheet").count() else ""
        step("확인 창: '옛 번호로는 더 이상 들어올 수 없어요'", "옛 번호로는 더 이상 들어올 수 없어요" in sheet_txt, sheet_txt.replace("\n", " ")[:60])
        pg.locator("[data-sheet-ok]").click(); pg.wait_for_timeout(1800)
        code2 = shown_code(pg)
        a2 = re.sub(r"\D", "", (call(pg, "GET", f"/api/family/members/{sj['id']}/code")["data"] or {}).get("code", ""))
        step("바꾸기 → 화면에 새 번호(옛 번호와 다름, 서버와 같음)", len(code2) == 8 and code2 != code1 and code2 == a2, "다름·같음" if code2 != code1 and code2 == a2 else "확인 실패")
        hscroll(pg, "link_after_rotate")
        # 옛 번호 실패 → 새 번호 성공
        call(pg, "POST", "/api/auth/logout", None, "senior")
        pg.goto(BASE + "/?role=senior#/code/senior"); pg.wait_for_timeout(1500)
        ok, msg = enter_code(pg, code1)
        st, _ = me(pg, "senior")
        step("옛 번호로 입장 실패(오류 문구)", not ok and st == 401 and "맞지 않아요" in msg, f"{st} '{msg}'")
        ok, msg = enter_code(pg, code2)
        st, who = me(pg, "senior")
        step("새 번호로 입장 성공", ok and st == 200 and who == "김순자", f"{st} {who}")
        # 아이 화면에는 번호를 보여 주지 않는다(기존 규칙)
        if ch:
            step("보호자 다시 데모 로그인(아이 확인용)", guardian_login(pg, accts) == 200)
            cc = re.sub(r"\D", "", (call(pg, "GET", f"/api/family/members/{ch['id']}/code")["data"] or {}).get("code", ""))
            open_link_tab(pg, ch["id"])
            step("아이 연결·기기 탭: 번호 8칸 + '아이 화면에는 보여 주지 않아요'", shown_code(pg) == cc and "아이 화면에는 이 번호를 보여 주지 않아요" in pg.locator("#view").inner_text())
            ca = next(a for a in accts if a["role"] == "child" and a["display_name"] == ch["display_name"])
            call(pg, "POST", "/api/auth/demo-login", {"user_id": ca["user_id"]}, "child")
            pg.goto(BASE + "/child/"); pg.wait_for_timeout(2500)
            txt = re.sub(r"\D", "", pg.locator("body").inner_text())
            step("아이 화면(/child/)에 아이 가족 번호 없음", len(cc) == 8 and cc not in txt)
            hscroll(pg, "child_home")
    b.close()

hs = [k for k, v in res["pages"].items() if v.get("h_scroll")]
print("\n화면", len(res["pages"]), "개 · 가로 스크롤", len(hs), hs)
print("자바스크립트 오류", len(res["js_errors"]), res["js_errors"][:5])
print("API 4xx/5xx", json.dumps(res["api_status"], ensure_ascii=False))
fails = [s for s in res["steps"] if not s["ok"]]
print("단계", len(res["steps"]), "· 실패", len(fails))
Path(__file__).with_name(f"check_d41_result{'_fallback' if FALLBACK else ''}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
sys.exit(1 if fails or hs or res["js_errors"] else 0)
