# 작업 현황판 (Manager만 수정)

형식: `T번호 | Phase | 담당 | 제목 | 상태(TODO/DOING/REVIEW/DONE/BLOCKED) | 시도 | 산출물`

## 1차 (2026-12-04 시작) — 조직 구성, 기존 분석, 조사 (병렬)
- T001 | 조직 | documentation-agent | 에이전트 정의 35개·조직 문서 | DONE | 1 | .claude/agents/, docs/agents/organization.md
- T002 | P0 | developer | 기존 앱·백엔드 분석, 기준선 테스트 | DOING | 1 | docs/00_*.md
- T003 | P0 | voice-lead | 음성 비서·메모리 분석, 기준선 | DOING | 1 | docs/00_voice_*.md
- T004 | P1 | competitor-analyst | 배달의민족 기능 조사 | DOING | 1 | docs/01_parts/baemin.*
- T005 | P1 | competitor-analyst | 요기요 기능 조사 | DOING | 1 | docs/01_parts/yogiyo.*
- T006 | P1 | competitor-analyst | 땡겨요 기능 조사 | DOING(재시도) | 2 | docs/01_parts/ddangyo.*
- T007 | P2 | local-market-researcher | 안암 음식점 A(죽·한식·국밥·생선·건강식·도시락) | DOING(재시도: 1차 2곳·4메뉴) | 2 | data/raw/*_A.csv
- T008 | P2 | local-market-researcher | 안암 음식점 B(면·분식·아동) | DONE(9곳·122메뉴, 전부 부분확인 — 검증은 fact-checker 예정) | 1 | data/raw/*_B.csv
- T009 | P4 | payment-engineer | PG 테스트 환경 조사·결제 설계안 | DOING | 1 | docs/04_payment_design.md
- T010 | P7 | privacy-security-engineer | 개인정보·아동·건강정보 요건 조사 | DOING(재시도: 조문 원문 대조) | 2 | docs/07_privacy_requirements.md
- T011 | P10 | devops-engineer | 배포 환경 조사 | DONE | 1 | docs/research/deployment_options.md
- T012 | P5 | accessibility-specialist | 고령자 접근성 요구사항 | DOING | 1 | docs/05_accessibility_requirements.md
- T013 | P5 | child-ux-specialist | 아동 모드 요구사항 | DONE | 1 | docs/05_child_ux_requirements.md
