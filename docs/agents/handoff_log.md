# 전달 기록 (에이전트 → 다음 담당)

## 2026-12-04
- **T011 devops-engineer → Manager·backend-engineer**: quick tunnel은 SSE 미지원 → 폴링(3~5초) + 이벤트 조회 API 권고. `GET /healthz`(DB `SELECT 1`) 필요. 고정 주소는 Cloudflare 계정·도메인 필요(CEO). → D05·D06으로 반영.
- **T007 local-market-researcher → Manager**: 2곳·4메뉴만 확인(전부 부분확인). 식신 등 403, 지도 페이지 못 엶. 지어내지 않고 중단. → Manager가 robots.txt 확인 후 조사 방법을 바꿔 보강 조사 배정 예정(D07).
- **T006 competitor-analyst → Manager**: 땡겨요 26개 중 Y 9·미확인 17. 공식 웹이 스크립트 렌더링이라 못 읽음. 수수료(2% vs 2.2%)·고객센터 시간 엇갈림. → 2차 시도 배정(D08).
- **T001 documentation-agent → Manager**: 에이전트 정의 35개(기존 17·음성팀 4·신규 14), 조직 문서 2개. docs 하위 폴더 배치는 임의로 정했으니 확인 요청. → Manager 확인 후 그대로 사용.
- **T013 child-ux-specialist → backend-engineer·qa-tester·privacy-security-engineer**: 아동은 "먹고 싶어요" 요청만, 승인·결제·한도 API는 보호자만. 미취학은 항상 승인(해제 불가). 테스트 조건 T-1~T-17. 아동 API 응답에서 결제수단·가족 건강정보 제외. 저학년 자동 승인은 기본 꺼짐(공개 여부는 CEO 결정).
- **T010 privacy-security-engineer → Manager**: 요구사항 PR-01~37 작성. law.go.kr 본문을 못 읽어 조문은 2차 확인. → 2차 시도(헤드리스 브라우저로 원문 대조) 배정.
- **T008 local-market-researcher → Manager·fact-checker**: B 묶음 9곳·122메뉴(출처 폴레, 전부 부분확인). 도시락 0곳, 폐점 7곳 제외. 본죽&비빔밥 cafe 고려대점은 A 묶음으로 넘김. → T007 2차에 폴레·공식 사이트·착한가격업소 방법 전달.
