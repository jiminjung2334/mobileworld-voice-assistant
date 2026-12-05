/* 밥마중 어린이 화면 (C-01~C-05). 계약: docs/03_api_contract.md 11.3, 아동 UX: docs/05_child_ux_requirements.md.
 * 아이는 "먹고 싶어요" 요청만 한다(POST /api/child/requests). 주문·결제·한도·알레르기 판단은 서버와 보호자가 한다.
 * 이 화면에는 금액·결제수단·주소·다른 가족 정보·외부 링크·타이머·재촉 버튼이 없다. */
(function () {
  "use strict";
  const $main = document.getElementById("main");
  const $host = document.getElementById("sheet-host");
  const esc = BM.esc;
  const ic = (n) => `<svg class="bm-icon" aria-hidden="true"><use href="/shared/icons/sprite.svg#${n}"></use></svg>`;
  const S = { me: null, link: null, pre: true, menus: null, menuInfo: null, page: 0, route: "", param: "", reqKey: null, req: null, lastFocus: null };

  BM.onAuthRequired = () => { location.href = "/?next=" + encodeURIComponent("/child/"); };

  /* 받침 있으면 "이", 없으면 "가" */
  const ga = (w) => { const c = (w || "").charCodeAt(w.length - 1); return c >= 0xac00 && c <= 0xd7a3 && (c - 0xac00) % 28 ? w + "이" : w + "가"; };
  const parent = () => (S.link && S.link.guardian_title) || "엄마 아빠";
  /* 아동 문구표(아동 UX 5절) — [미취학, 저학년] */
  const T = {
    sent: () => [`${parent()}한테 물어봤어요. 기다려요.`, "보호자님께 물어봤어요. 대답을 기다려요."],
    approved: () => ["좋대요!", "보호자님이 좋다고 했어요."],
    rejected: () => ["오늘은 안 먹기로 했어요. 다른 걸 골라 볼까요?", "이번에는 주문하지 않기로 했어요. 다른 음식을 골라 볼 수 있어요."],
    limit: () => ["오늘은 여기까지예요.", "오늘 주문 가능한 금액을 다 썼어요. 내일 다시 볼 수 있어요(보호자님이 정한 날에 따라 달라요)."],
    closed_time: () => ["지금은 쉬는 시간이에요.", "지금은 주문 요청을 할 수 없는 시간이에요."],
    sold_out: () => ["이 음식은 지금 없어요. 다른 걸 골라요.", "지금은 이 음식을 주문할 수 없어요. 다른 음식을 골라 볼까요?"],
    expired: () => ["대답이 없었어요. 나중에 다시 해요.", "시간이 지나서 요청이 끝났어요. 나중에 다시 요청할 수 있어요."],
    test: () => ["이건 연습이에요. 진짜 음식은 안 와요.", "테스트 주문이에요. 실제 음식은 배달되지 않아요."],
    trouble: () => ["잠깐 문제가 생겼어요. 보호자님께 알려 주세요.", "잠깐 문제가 생겼어요. 보호자님께 알려 주세요."],
  };
  /* 화면 제목(짧게). 긴 안내는 그림 아래 문장으로 */
  const H1 = { sent: "보냈어요", approved: "좋대요!", rejected: "다음에 먹어요", expired: "다음에 해요", limit: "오늘은 여기까지", closed_time: "쉬는 시간",
               sold_out: "다른 걸 골라요", trouble: "잠깐만요" };
  const t = (k) => (T[k] || T.trouble)()[S.pre ? 0 : 1];
  const CODE_KEY = { menu_not_allowed: "sold_out", outside_allowed_hours: "closed_time", payment_paused: "closed_time", payment_revoked: "closed_time",
                     limit_per_order_exceeded: "limit", limit_daily_exceeded: "limit", limit_weekly_exceeded: "limit", limit_monthly_exceeded: "limit",
                     sold_out: "sold_out", restaurant_closed: "closed_time", re_request_too_soon: "sent" };
  const ART = { sent: "sent", approved: "approved", rejected: "choose", expired: "choose", sold_out: "choose", limit: "rest", closed_time: "rest", trouble: "error" };

  const listenBtn = '<button type="button" class="bm-listen" data-act="listen">' + ic("speaker") + "다시 듣기</button>";
  const head = (title) => `<div class="ch-head"><h1 class="bm-h1">${esc(title)}</h1>${listenBtn}</div>`;
  const watchNotice = () => (S.link && S.link.monitoring_notice
    ? `<p class="bm-notice bm-notice--demo">${ic("eye")}<span class="bm-notice__main"><span class="bm-notice__title">${esc(ga(parent()))} 볼 수 있어요</span></span></p>` : "");
  const withWatch = (h) => { const w = watchNotice(); if (!w) return h; const i = h.lastIndexOf('<button type="button" class="bm-btn bm-btn--block ch-stop"'); return i >= 0 ? h.slice(0, i) + w + h.slice(i) : h + w; };
  const testNotice = () => `<p class="bm-notice bm-notice--demo">${ic("info")}<span class="bm-notice__main"><span class="bm-notice__title">${esc(t("test"))}</span></span></p>`;
  const stopBtn = (act = "stop") => `<button type="button" class="bm-btn bm-btn--block ch-stop" data-act="${act}">그만할래요</button>`;
  const state = (art, title, desc, btn = "") =>
    `<div class="bm-state"><img class="bm-state__art" src="/shared/illust/${art}.svg" alt="" width="240" height="180"><p class="bm-state__title">${esc(title)}</p>${desc ? `<p class="bm-state__desc">${esc(desc)}</p>` : ""}${btn}</div>`;
  const photo = (m, cls) => (m && m.image_url
    ? `<span class="bm-photo ${cls}"><img src="${esc(m.image_url)}" alt="">${m.image_is_example ? '<span class="bm-photo__label">예시</span>' : ""}</span>`
    : `<span class="bm-photo bm-photo--placeholder ${cls}">${ic("cat-lunchbox")}</span>`);
  const loadingHtml = () => '<div class="bm-loading" role="status"><span class="bm-spinner" aria-hidden="true"></span>불러오는 중이에요</div>';
  function errorHtml(e) {
    if (e.status === 404 || e.status === 501) return head("아직 준비 중이에요") + state("empty", "아직 준비 중이에요", "조금 뒤에 다시 해요.", '<button type="button" class="bm-btn bm-btn--primary" data-act="retry">다시 해 보기</button>');
    return head(H1.trouble) + state("error", t("trouble"), "", '<button type="button" class="bm-btn bm-btn--primary" data-act="retry">다시 해 보기</button>');
  }

  function speak(text) {
    try {
      if (!("speechSynthesis" in window) || !window.SpeechSynthesisUtterance) return false;
      speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(text); u.lang = "ko-KR"; u.rate = (S.me && S.me.ui_settings && S.me.ui_settings.voice_rate) || 1;
      speechSynthesis.speak(u); return true;
    } catch (e) { return false; }
  }
  const screenText = () => [$main.querySelector("h1"), $main.querySelector(".bm-state__title"), $main.querySelector(".bm-state__desc")]
    .filter(Boolean).map((x) => x.textContent.trim()).filter((x, i, a) => x && a.indexOf(x) === i).join(". ");

  /* ── 이동 ── */
  function go(route, param) { const h = "#" + route + (param ? "/" + param : ""); if (location.hash === h) render(); else location.hash = h; }
  async function render(quiet) {
    const [route, param] = (location.hash.slice(1) || "pick").split("/");
    S.route = route; S.param = param || "";
    const fn = SCREENS[route] || SCREENS.pick;
    let tm = quiet ? null : setTimeout(() => { $main.innerHTML = loadingHtml(); }, 700);
    /* 보호자가 볼 수 있다는 표시(T-14)는 모든 화면 같은 자리(맨 아래 그만할래요 위)에 둔다 */
    try { $main.innerHTML = withWatch(await fn(S.param)); }
    catch (e) { if (e.status === 401) return; $main.innerHTML = withWatch(errorHtml(e)); }
    finally { clearTimeout(tm); }
    if (!quiet) {
      window.scrollTo(0, 0);
      const h = $main.querySelector("h1"); if (h) { h.tabIndex = -1; h.focus({ preventScroll: true }); }
      const u = S.me.ui_settings || {};
      if (u.voice_enabled !== false && u.voice_autoplay) speak(screenText());
    }
  }

  /* ── C-01 고르기 ── */
  async function loadMenus() { const r = await BM.api("GET", "/api/child/menus"); S.menuInfo = r; S.menus = r.menus || []; return r; }
  async function screenPick() {
    const r = await loadMenus();
    const keyed = r.message_key && r.message_key !== "test" && (r.orderable_now === false || !S.menus.length);
    if (keyed || (r.orderable_now === false && S.menus.length)) {
      const k = CODE_KEY[r.message_key] || (T[r.message_key] ? r.message_key : "closed_time");
      return head(H1[k] || t(k)) + state(ART[k] || "rest", t(k), "") + stopBtn();
    }
    if (!S.menus.length) return head("아직 고른 음식이 없어요") + state("empty", "아직 고른 음식이 없어요", r.empty_message || "") + stopBtn();
    const per = S.pre ? 4 : 6, pages = Math.ceil(S.menus.length / per);
    S.page = Math.min(S.page, pages - 1);
    const list = S.menus.slice(S.page * per, S.page * per + per);
    let h = head("뭐 먹고 싶어요?");
    h += '<div class="bm-pick-grid">' + list.map((m) => `<button type="button" class="bm-pick-card bm-pick-card--noband" data-act="pick" data-id="${esc(m.id)}">${photo(m, "bm-pick-card__photo")}<span class="bm-pick-card__name">${esc(m.name)}</span></button>`).join("") + "</div>";
    if (pages > 1) {
      h += `<div class="bm-actions bm-actions--row">
        <button type="button" class="bm-btn" data-act="page" data-v="-1" ${S.page === 0 ? "disabled" : ""}>${ic("arrow-left")}이전</button>
        <button type="button" class="bm-btn" data-act="page" data-v="1" ${S.page >= pages - 1 ? "disabled" : ""}>다음${ic("arrow-right")}</button></div>`;
    }
    if (list.some((m) => m.image_is_example)) h += '<p class="bm-photo-credit ch-center">음식 사진은 예시예요.</p>';
    return h + stopBtn();
  }

  /* ── C-02 확인 ── */
  async function screenConfirm(id) {
    if (!S.menus) await loadMenus();
    const m = S.menus.find((x) => String(x.id) === String(id));
    if (!m) return head(H1.sold_out) + state("choose", t("sold_out"), "", '<button type="button" class="bm-btn bm-btn--primary" data-act="go-pick">다른 거 고를래요</button>');
    S.reqKey = BM.newKey();
    return head(m.name) + photo(m, "ch-big-photo") +
      `<button type="button" class="bm-btn bm-btn--primary bm-btn--lg bm-btn--block" data-act="want" data-id="${esc(m.id)}">${ic("smile")}먹고 싶어요</button>
       <button type="button" class="bm-btn bm-btn--block" data-act="go-pick">다른 거 고를래요</button>` +
      (m.image_is_example ? '<p class="bm-photo-credit ch-center">음식 사진은 예시예요.</p>' : "") + stopBtn();
  }

  /* ── C-03~C-05 요청 상태 ── */
  function steps(r) {
    const cur = r.timeline_step;
    if (cur == null) return "";
    const names = ["접수", "만드는 중", "오는 중", "도착"], icons = ["status-received", "status-cooking", "status-delivering", "status-arrived"];
    return `<ol class="bm-steps" aria-label="음식이 오는 단계">${names.map((n, i) => {
      const done = i < cur, now = i === cur;
      return `<li class="bm-step${done ? " is-done" : ""}${now ? " is-current" : ""}${now && i === 3 ? " is-final" : ""}"${now ? ' aria-current="step"' : ""}><span class="bm-step__dot">${ic(icons[i])}</span><span>${n}</span><span class="bm-sr-only">${done ? "끝" : now ? "지금" : "아직"}</span></li>`;
    }).join("")}</ol>`;
  }
  async function screenReq(id) {
    const r = (S.req = (await BM.api("GET", "/api/child/requests/" + encodeURIComponent(id))).request);
    const name = (r.items && r.items[0] && r.items[0].name) || "";
    const again = '<button type="button" class="bm-btn bm-btn--primary bm-btn--lg bm-btn--block" data-act="go-pick">다른 거 고를래요</button>';
    if (r.status === "requested") {
      return head(H1.sent) + state("sent", t("sent"), "아직 기다리고 있어요.") + `<p class="bm-key ch-center">${esc(name)}</p>` + stopBtn("cancel");
    }
    if (r.status === "approved" || r.status === "ordered") {
      return head(H1.approved) + state("approved", S.pre ? (r.order_status_label || t("approved")) : t("approved"), S.pre ? "" : (r.order_status_label || "")) + `<p class="bm-key ch-center">${esc(name)}</p>` + steps(r) + testNotice() + stopBtn();
    }
    if (r.status === "expired") return head(H1.expired) + state("choose", t("expired"), "") + again + stopBtn();
    if (r.status === "canceled") return head("그만했어요") + state("choose", "그만했어요", "다른 걸 골라 볼 수 있어요.") + again + stopBtn();
    return head(H1.rejected) + state("choose", t("rejected"), "") + again + stopBtn();
  }

  function screenBye() {
    return head("다음에 또 봐요") + state("empty", "다음에 또 봐요", "") + '<button type="button" class="bm-btn bm-btn--primary bm-btn--lg bm-btn--block" data-act="go-pick">다시 볼래요</button>';
  }
  function screenEnd(key) {
    const k = T[key] ? key : "trouble";
    return head(H1[k] || t(k)) + state(ART[k] || "choose", t(k), "") + '<button type="button" class="bm-btn bm-btn--primary bm-btn--lg bm-btn--block" data-act="go-pick">다른 거 고를래요</button>' + stopBtn();
  }
  const SCREENS = { pick: screenPick, confirm: screenConfirm, req: screenReq, bye: screenBye, end: screenEnd };

  /* ── 시트 ── */
  function openSheet(html) { S.lastFocus = document.activeElement; $host.innerHTML = html; $host.hidden = false; const f = $host.querySelector("button"); if (f) f.focus(); }
  function closeSheet() { $host.hidden = true; $host.innerHTML = ""; if (S.lastFocus && document.contains(S.lastFocus)) S.lastFocus.focus(); }

  /* ── 동작 ── */
  async function busy(btn, fn) {
    if (btn.classList.contains("is-loading")) return;
    btn.classList.add("is-loading"); btn.disabled = true;
    try { await fn(); } finally { if (document.contains(btn)) { btn.classList.remove("is-loading"); btn.disabled = false; } }
  }
  const ACTS = {
    retry: () => render(),
    listen: () => speak(screenText()),
    page: (b) => { S.page = Math.max(0, S.page + Number(b.dataset.v)); render(); },
    pick: (b) => go("confirm", b.dataset.id),
    "go-pick": () => go("pick"),
    stop: () => go("bye"),
    want: (b) => busy(b, async () => {
      if (!S.reqKey) S.reqKey = BM.newKey();
      try {
        const r = await BM.api("POST", "/api/child/requests", { menu_id: Number(b.dataset.id) || b.dataset.id }, { idempotent: true, idempotencyKey: S.reqKey });
        S.reqKey = null; go("req", r.request.id);
      } catch (e) {
        if (e.status === 401) return;
        if (e.code === "order_in_progress") { const cur = await findActive(); if (cur) return go("req", cur.id); }
        if (e.code !== "network") S.reqKey = null;
        if (e.status === 409) return go("end", e.message_key || CODE_KEY[e.code] || "trouble");
        go("end", "trouble");
      }
    }),
    cancel: () => openSheet(`<div class="bm-sheet bm-sheet--dialog" role="alertdialog" aria-modal="true" aria-labelledby="sh-t"><h2 class="bm-sheet__title" id="sh-t">그만할까요?</h2>
      <p class="bm-sheet__desc">${esc(parent())}한테 보낸 것을 거둬요.</p><div class="bm-actions">
      <button type="button" class="bm-btn bm-btn--danger-fill bm-btn--block" data-act="cancel-do">네, 그만할래요</button>
      <button type="button" class="bm-btn bm-btn--block" data-act="sheet-close">아니요, 기다릴래요</button></div></div>`),
    "cancel-do": (b) => busy(b, async () => {
      try { await BM.api("POST", "/api/child/requests/" + encodeURIComponent(S.req.id) + "/cancel"); closeSheet(); go("req", S.req.id); }
      catch (e) { closeSheet(); if (e.status !== 401) render(true); }
    }),
    "sheet-close": () => closeSheet(),
  };
  document.addEventListener("click", (e) => {
    const b = e.target.closest("[data-act]");
    if (!b || b.disabled) return;
    const fn = ACTS[b.dataset.act]; if (fn) { e.preventDefault(); fn(b); }
  });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !$host.hidden) closeSheet(); });

  async function findActive() {
    try {
      const r = await BM.api("GET", "/api/child/requests?limit=5");
      return (r.requests || []).find((x) => x.status === "requested" || ((x.status === "approved" || x.status === "ordered") && x.timeline_step != null && x.timeline_step < 3)) || null;
    } catch (e) { if (e.status === 401) throw e; return null; }
  }
  function onEvents() { if (S.route === "req" && $host.hidden) render(true); }

  async function boot() {
    try { S.me = await BM.api("GET", "/api/me"); }
    catch (e) { if (e.status !== 401) $main.innerHTML = errorHtml(e); return; }
    if (S.me.user.role !== "child") {
      $main.innerHTML = '<h1 class="bm-h1">이 화면을 볼 수 없어요</h1>' + state("error", "어린이 계정으로 들어와야 볼 수 있어요", "", `<a class="bm-btn bm-btn--primary" href="${esc(S.me.user.home_path || "/")}">처음으로</a>`);
      return;
    }
    S.pre = S.me.user.child_age_band !== "lower_elementary";
    document.getElementById("teststrip").textContent = t("test");
    const u = S.me.ui_settings || {};
    document.documentElement.dataset.fontScale = u.font_scale >= 1.4 ? "xl" : u.font_scale >= 1.2 ? "lg" : "md";
    document.documentElement.dataset.buttonScale = u.button_scale >= 1.4 ? "xl" : u.button_scale >= 1.15 ? "lg" : "md";
    BM.poll(onEvents);
    try { const r = await BM.api("GET", "/api/me/family-links"); S.link = (r.links || [])[0] || null; } catch (e) { if (e.status === 401) return; }
    window.addEventListener("hashchange", () => render());
    if (!location.hash || location.hash === "#pick") { const cur = await findActive().catch(() => null); if (cur) { location.hash = "#req/" + cur.id; return; } }
    render();
  }
  boot();
})();
