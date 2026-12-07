# T045 — 새로고침하면 로그아웃(시연 서버만) (담당: frontend-engineer)
결정 **D39**. 먼저 `CLAUDE.md`, `_common.md`, `_web_common.md`.
1. 판정: 브라우저 맨 위 창(`window.top === window`)에서 `performance.getEntriesByType('navigation')[0].type === 'reload'` 이고, 서버가 시연 모드(`GET /api/auth/demo-accounts` 가 200 — 데모 로그인이 켜진 서버에서만 200)일 때만 동작. 정식 서버(데모 로그인 꺼짐)에서는 아무것도 하지 않는다.
2. 동작: 모든 역할 로그인 칸(X-BM-Slot: app·guardian·senior·child·merchant·admin 등 실제 쓰는 슬롯 전부)에 대해 로그아웃 API 를 부르고(실패해도 계속), 그 화면의 처음 화면(로그인/시작/가족 번호 입력)으로 보낸다. 화면이 로그인 상태를 잠깐 보였다가 바뀌는 깜빡임이 없도록 판정이 끝날 때까지 본문을 가리거나 로그인 확인보다 먼저 실행.
3. `web/split.html`: 새로고침하면 두 칸 모두 로그아웃된 처음 화면(왼쪽 보호자 로그인, 오른쪽 어르신 가족 번호 또는 어린이 시작)으로. 자동 데모 로그인은 하지 않고, 위쪽 '데모 계정으로 두 화면 열기' 버튼을 누를 때만 로그인. 처음 들어올 때(새로고침이 아닌 첫 방문)도 같은지는: 첫 방문도 로그아웃 상태로 시작(버튼으로 로그인).
4. 공통 코드는 `web/shared/session-guard.js`(이미 모든 화면이 읽음)에 넣고, `web/index.html` 시작 화면도 읽게. 서비스 워커(`web/sw.js`)가 옛 파일을 주지 않도록 캐시 이름을 올린다.
5. 점검 `tests/web/check_d39.py`: 데모 서버(포트 8672, 새 DB, BM_DEMO_LOGIN=1)에서 각 화면 로그인 → 새로고침 → 로그아웃·처음 화면 확인, split 새로고침 → 두 칸 로그아웃, 버튼 → 두 칸 로그인. 데모 로그인 끈 서버(같은 포트 재시작)에서는 새로고침해도 로그인 유지. 기존 check_index·check_guardian·check_senior·check_child·check_d38 통과 유지.
쓸 수 있는 파일: `web/` 전체, `tests/web/`. 서버 파일 금지. 공개 베타(8670) 건드리지 말 것.
