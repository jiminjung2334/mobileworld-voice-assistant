# T047 — 구성원별로 계속 쓰는 가족 번호(서버) (담당: backend-engineer)
결정 **D41**. 먼저 `CLAUDE.md`, `_common.md`, `_dev_common.md`, `docs/09_security_test_results.md`(S-02).
약속(두 담당 공통):
- `GET /api/family/members/{member_id}/code` (보호자 본인 가족만) → `{"code": "12345678", "created_at": ..., "reusable": true}`. 구성원에게 번호가 아직 없으면 새로 만들어 준다.
- `POST /api/family/members/{member_id}/code/rotate` (멱등키) → 새 번호 `{"code", "created_at", "reusable": true}`, 옛 번호 즉시 무효.
- 기존 가족 번호 입력(redeem) API·화면 흐름은 그대로: 이 번호를 넣으면 몇 번이든 그 구성원 기기 세션이 생긴다. 틀린 번호 시도 제한은 지금 한도 유지.
- 기존 초대 발급 API(15분 번호)는 호환을 위해 남기되, 화면은 새 API 만 쓴다.

1. 저장: 평문 금지. `BM_SECRET_KEY` 에서 파생한 키로 되돌릴 수 있게 암호화(표준 라이브러리 또는 이미 설치된 패키지만; 새 의존성이면 requirements 와 이유)해 보관 + 찾기용 HMAC. 마이그레이션 `130_family_codes.sql`(기존 데이터 보존).
2. 번호 8자리, 같은 시점 다른 구성원과 겹치지 않게. 데모 가족 4명은 시드에서 번호를 미리 만든다(번호 자체는 로그·문서에 적지 말 것).
3. 감사 기록: 조회·바꾸기·사용(성공/실패)마다 audit(번호 값은 남기지 않음).
4. 권한: 보호자 본인 가족 구성원만, 아니면 404. 구성원 연결 해제 시 번호도 무효.
5. 테스트 `tests/api/test_family_codes.py`: 조회·재조회 같은 번호, 바꾸기 후 옛 번호 실패·새 번호 성공, 같은 번호 여러 번 redeem 성공, 다른 보호자 404, 틀린 번호 시도 제한, DB 에 평문 없음. 전체 `pytest tests/api -q` 실제 출력. 기존 테스트가 '한 번만'을 가정하면 D41 에 맞게 고치고 이유를 적기.
6. `docs/03_api_contract.md` 갱신, handoff_log.
쓸 수 있는 파일: `backend/`, `tests/api/`, `docs/03_api_contract.md`, `docs/agents/handoff_log.md`. web/ 금지(T048). 포트 8674.
