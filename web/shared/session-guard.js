/* D39(T045) 시연 서버에서 새로고침하면 로그아웃 — 이 파일은 defer 없이 /shared/api.js 바로 뒤에서 읽는다(화면 코드보다 먼저).
 * - 맨 위 창(window.top === window)이고 탐색 종류가 'reload' 일 때만 판단한다. 나란히 보기 안의 칸(iframe)은 split.html 이 맡는다.
 * - 시연 서버 판정: GET /api/auth/demo-accounts 가 200(데모 로그인이 켜진 서버만 200, 꺼지면 404). 정식 서버에서는 아무것도 안 한다.
 * - 시연 서버면 모든 로그인 칸(X-BM-Slot)에 POST /api/auth/logout(실패해도 계속) → 그 화면의 처음 화면으로 보낸다.
 * - 판단이 끝날 때까지 본문을 가리고, 화면 코드의 BM.api 호출(로그인 확인 포함)을 잠깐 기다리게 해서 로그인 화면이 비쳤다 바뀌는 일이 없게 한다.
 * - 나란히 보기처럼 직접 다루려는 화면은 <html data-reload-reset="manual"> 로 끄고 BMReset.reset({force:true}) 를 부른다. */
(function () {
  "use strict";
  if (window.BMReset) return;
  const SLOTS = ["app", "guardian", "senior", "child", "merchant", "admin"];
  const START = { app: "/?role=general", guardian: "/?role=guardian", senior: "/?role=senior", child: "/?role=child", merchant: "/merchant/", admin: "/admin/" };
  const de = document.documentElement;
  let isTop = false; try { isTop = window.top === window; } catch (e) { isTop = false; }
  let navType = ""; try { const n = performance.getEntriesByType("navigation")[0]; navType = n ? n.type : ""; } catch (e) { navType = ""; }
  const isReload = navType === "reload";
  async function isDemoServer() {
    try { const r = await fetch("/api/auth/demo-accounts", { headers: { "X-BM-Slot": "app" }, credentials: "same-origin", cache: "no-store" }); return r.status === 200; }
    catch (e) { return false; }
  }
  async function logoutAll(slots = SLOTS) {
    await Promise.all(slots.map((s) => fetch("/api/auth/logout", { method: "POST", headers: { "X-BM-Slot": s }, credentials: "same-origin" }).catch(() => null)));
    try { sessionStorage.removeItem("bm_proxy"); } catch (e) { /* */ }
  }
  /* force: 새로고침이 아니어도(나란히 보기 첫 방문) 시연 서버면 로그아웃. 로그아웃했으면 true. */
  async function reset({ force = false, slots = SLOTS } = {}) {
    if (!isTop || !(force || isReload)) return false;
    if (!(await isDemoServer())) return false;
    await logoutAll(slots);
    return true;
  }
  window.BMReset = { SLOTS, isTop, isReload, reset, logoutAll, isDemoServer, ready: Promise.resolve(false) };
  if (de.dataset.reloadReset === "manual" || !isTop || !isReload || !window.BM) return;

  de.classList.add("bm-resetting");
  const st = document.createElement("style");
  st.textContent = "html.bm-resetting body{visibility:hidden}";
  (document.head || de).appendChild(st);
  const api = BM.api;
  const release = () => { if (BM.api === gated) BM.api = api; de.classList.remove("bm-resetting"); };
  const ready = reset().then((done) => {
    if (!done) { release(); return false; }
    const to = START[de.dataset.slot] || "/";
    if (location.pathname + location.search + location.hash === to) { release(); return true; }   // 이미 처음 화면 주소면 그대로 진행
    location.replace(to);
    return new Promise(() => {});   // 옮겨 가는 동안 화면 요청은 보내지 않는다
  }, () => { release(); return false; });
  function gated() { const a = arguments, self = this; return ready.then(() => api.apply(self, a)); }
  BM.api = gated;
  window.BMReset.ready = ready;
})();

/* 세션 만료 전 경고 (접근성 A11, T034).
 * GET /api/me 의 session.{expires_at, idle_expires_at} 중 먼저 오는 시각 5분 전에 안내를 띄운다.
 *  - 안 써서 끝나는 경우(idle): [계속 쓰기] → GET /api/me 로 세션을 늘린다(서버가 1분마다 늘림).
 *  - 무조건 끝나는 시각(expires_at): 늘릴 수 없으니 정직하게 "다시 로그인" 안내. 데모 세션이면 같은 데모 계정으로 다시 들어가기.
 * 사용: <script src="/shared/session-guard.js"></script>  (/shared/api.js 바로 뒤, defer 없이 — 아래 D39 부분이 화면 코드보다 먼저 돌아야 한다)
 * 판단은 서버 시각이 기준이 아니라 기기 시계 기준이므로 몇 초 어긋날 수 있다. */
(function () {
  "use strict";
  if (window.BMSession) return;
  const WARN_MS = 5 * 60 * 1000;
  let timer = null, host = null, lastMe = null, tickT = null, lastFocus = null;
  const mode = () => document.documentElement.dataset.mode || "general";
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  function deadline(me) {
    const s = me && me.session; if (!s) return null;
    const abs = s.expires_at ? Date.parse(s.expires_at) : Infinity;
    const idle = s.idle_expires_at ? Date.parse(s.idle_expires_at) : Infinity;
    const at = Math.min(abs, idle);
    if (!isFinite(at)) return null;
    return { at, absolute: abs <= idle, kind: s.kind };
  }
  function close() {
    if (host) { host.remove(); host = null; }
    clearInterval(tickT);
    if (lastFocus && document.contains(lastFocus)) lastFocus.focus();
  }
  function minutesLeft(at) { return Math.max(0, Math.ceil((at - Date.now()) / 60000)); }
  function open(d) {
    if (host) return;
    lastFocus = document.activeElement;
    const child = mode() === "child";
    const title = child ? "곧 다시 들어와야 해요" : "곧 자동으로 로그아웃돼요";
    const left = () => `${minutesLeft(d.at)}분쯤 뒤에`;
    const demoRelogin = d.absolute && d.kind === "demo" && lastMe && lastMe.user && lastMe.user.id != null;
    const desc = d.absolute
      ? (demoRelogin ? `<span data-left>${left()}</span> 데모 사용 시간이 끝나요. [계속 쓰기]를 누르면 같은 데모 계정으로 다시 들어가요.`
                     : `<span data-left>${left()}</span> 로그인 시간이 끝나요. 이 시간은 늘릴 수 없어서, 끝나면 다시 로그인해 주세요. 하던 일은 그 전에 마쳐 주세요.`)
      : `<span data-left>${left()}</span> 쓰지 않은 시간이 길어서 로그아웃돼요. 계속 쓰시려면 [계속 쓰기]를 눌러 주세요.`;
    const canContinue = !d.absolute || demoRelogin;
    host = document.createElement("div");
    host.className = "bm-sheet-host bm-session-warn";
    host.innerHTML = `<div class="bm-sheet bm-sheet--dialog" role="alertdialog" aria-modal="true" aria-labelledby="bm-sw-t" aria-describedby="bm-sw-d">
      <h2 class="bm-sheet__title" id="bm-sw-t">${esc(title)}</h2><p class="bm-sheet__desc" id="bm-sw-d">${desc}</p>
      <p class="bm-sheet__desc" data-err role="alert" hidden></p>
      <div class="bm-actions">${canContinue ? '<button type="button" class="bm-btn bm-btn--primary bm-btn--block" data-sw="keep">계속 쓰기</button>' : ""}
      <button type="button" class="bm-btn bm-btn--block" data-sw="close">${canContinue ? "닫기" : "알겠어요"}</button></div></div>`;
    document.body.appendChild(host);
    tickT = setInterval(() => { const el = host && host.querySelector("[data-left]"); if (el) el.textContent = left(); }, 15000);
    host.addEventListener("click", async (e) => {
      const b = e.target.closest("[data-sw]"); if (!b) return;
      if (b.dataset.sw === "close") { close(); return; }
      b.disabled = true; b.classList.add("is-loading");
      try {
        let me;
        if (d.absolute && demoRelogin) me = await BM.api("POST", "/api/auth/demo-login", { user_id: lastMe.user.id }, { noRedirect: true });
        else me = await BM.api("GET", "/api/me", undefined, { noRedirect: true });
        close(); watch(me);
        if (BM.toast) BM.toast("계속 쓸 수 있어요");
      } catch (err) {
        b.disabled = false; b.classList.remove("is-loading");
        const p = host && host.querySelector("[data-err]");
        if (p) { p.hidden = false; p.textContent = err.status === 401 ? "이미 로그아웃됐어요. 다시 로그인해 주세요." : (err.message || "다시 눌러 주세요."); }
      }
    });
    const f = host.querySelector("button"); if (f) f.focus();
  }
  /* 정해진 때가 되면: 무조건 끝나는 시각이면 바로 안내. 안 써서 끝나는 시각이면, 화면이 보이는 중에는
     폴링이 세션을 늘리고 있으니 /api/me 를 다시 읽어 새 시각으로 다시 잡고, 화면이 가려져 있으면 안내를 띄운다
     (가려진 동안 불필요하게 세션을 늘리지 않으려고 이때는 서버를 부르지 않는다). */
  function due() {
    const d = deadline(lastMe); if (!d) return;
    if (d.at <= Date.now()) return;
    if (d.at - Date.now() > WARN_MS) { schedule(); return; }
    if (d.absolute || document.hidden) { open(d); return; }
    refresh(true);
  }
  function schedule() {
    clearTimeout(timer);
    const d = deadline(lastMe); if (!d) return;
    const wait = d.at - WARN_MS - Date.now();
    if (wait <= 0) { if (d.at > Date.now()) open(d); return; }
    timer = setTimeout(due, Math.min(wait, 2147483000));
  }
  async function refresh(fromDue) {
    try { lastMe = await BM.api("GET", "/api/me", undefined, { noRedirect: true }); }
    catch (e) { return; }
    if (fromDue) { const d = deadline(lastMe); if (d && d.at - Date.now() <= WARN_MS) { open(d); return; } }
    schedule();
  }
  function watch(me) { if (me) { lastMe = me; schedule(); } else refresh(); }
  window.BMSession = { watch, check: (me) => { lastMe = me; const d = deadline(me); if (d && d.at - Date.now() <= WARN_MS && d.at > Date.now()) open(d); else schedule(); return d; }, close };
  const start = () => { if (window.BM && document.documentElement.dataset.slot) refresh(); };   // 시작 화면·나란히 보기(슬롯 없음)는 경고 안 함
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();
