# 전달 기록 (에이전트 → 다음 담당)

## 2026-12-04
- **T011 devops-engineer → Manager·backend-engineer**: quick tunnel은 SSE 미지원 → 폴링(3~5초) + 이벤트 조회 API 권고. `GET /healthz`(DB `SELECT 1`) 필요. 고정 주소는 Cloudflare 계정·도메인 필요(CEO). → D05·D06으로 반영.
- **T007 local-market-researcher → Manager**: 2곳·4메뉴만 확인(전부 부분확인). 식신 등 403, 지도 페이지 못 엶. 지어내지 않고 중단. → Manager가 robots.txt 확인 후 조사 방법을 바꿔 보강 조사 배정 예정(D07).
- **T006 competitor-analyst → Manager**: 땡겨요 26개 중 Y 9·미확인 17. 공식 웹이 스크립트 렌더링이라 못 읽음. 수수료(2% vs 2.2%)·고객센터 시간 엇갈림. → 2차 시도 배정(D08).
- **T001 documentation-agent → Manager**: 에이전트 정의 35개(기존 17·음성팀 4·신규 14), 조직 문서 2개. docs 하위 폴더 배치는 임의로 정했으니 확인 요청. → Manager 확인 후 그대로 사용.
- **T013 child-ux-specialist → backend-engineer·qa-tester·privacy-security-engineer**: 아동은 "먹고 싶어요" 요청만, 승인·결제·한도 API는 보호자만. 미취학은 항상 승인(해제 불가). 테스트 조건 T-1~T-17. 아동 API 응답에서 결제수단·가족 건강정보 제외. 저학년 자동 승인은 기본 꺼짐(공개 여부는 CEO 결정).
- **T010 privacy-security-engineer → Manager**: 요구사항 PR-01~37 작성. law.go.kr 본문을 못 읽어 조문은 2차 확인. → 2차 시도(헤드리스 브라우저로 원문 대조) 배정.
- **T008 local-market-researcher → Manager·fact-checker**: B 묶음 9곳·122메뉴(출처 폴레, 전부 부분확인). 도시락 0곳, 폐점 7곳 제외. 본죽&비빔밥 cafe 고려대점은 A 묶음으로 넘김. → T007 2차에 폴레·공식 사이트·착한가격업소 방법 전달.
- **T012 accessibility-specialist → frontend-engineer·backend-engineer·qa-tester**: 요구사항 A01~A20, 자동 점검 C1~C20(설계만, 미실행). 사용자별 UI 설정 필드(font_scale, button_scale, voice_rate, voice_enabled)와 도움 요청 알림이 백엔드에 필요. 간격 24px·선택지 수·설정 단계는 근거 없는 설계값으로 표시. KWCAG 원문 미확인. → 설정 3종은 D09로 채택, 필드는 아키텍처 지시서에 반영.
- **T005 competitor-analyst → product-planner**: 요기요 Y 18·미확인 8(검색·정렬·상세·옵션·장바구니·재주문·즐겨찾기는 앱 전용 화면이라 미확인). 근거는 사장님포털 공식 문서와 구글플레이 설명·개발자 답글. 조리 시작 후 취소는 전화로만, 배달방식 3가지(가게배달·요기배달·포장), 주문금액 구간별 배달요금. 수수료 수치는 미확인. 비교표에서 미확인을 '없음'으로 읽지 말 것.
- **T004 competitor-analyst → product-planner·researcher**: 배민 Y 18·미확인 8(메인·목록 정렬·음식점 상세·메뉴 상세·장바구니·주문 내역·재주문·알림은 앱 전용). 공식 확인: 입점 4단계, 중개이용료(배달 2.0~7.8%, 직접배달·픽업 6.8%), 만 14세 미만은 가족계정 필요. self.baemin.com 은 접근 제한이라 우회 안 함. → 앱 설치·계정 생성 대신 공식 설명 자료로 보강(T014 researcher).
- **T014 researcher → product-planner**: 배민은 공식 「쉬운 배달앱 사용법」으로 메인·음식점 상세·메뉴 상세·옵션·주문 내역·재주문 확인(장바구니는 부분, 정렬·알림·취소·환불 규정은 미확인). 요기요는 장바구니·재주문·즐겨찾기만 부분 확인, 검색·정렬·상세·옵션 5개와 환불 규정은 미확인. CSV 합칠 때 'Y(부분)', 'Y(2차)' 값을 그대로 쓸 것.
- **T010(2차) privacy-security-engineer → backend-engineer·product-planner**: law.go.kr 현행 법령 8개를 헤드리스 브라우저로 직접 읽어 대조. 1차와 달라진 점: 열람·정정·삭제·처리정지 통지 기한 10일(시행령), 전자상거래법 제20조(통신판매중개자 고지 의무) 추가, 1차의 '50회 미만 신고 면제'는 근거 없어 삭제. PR-03·10·11·16·22·23·24 수정. 청약철회의 음식 배달 적용, 보호자의 건강정보 대리 입력 기준 등은 '확인 필요'(변호사 검토).
