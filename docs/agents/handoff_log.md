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
- **T006(2차) competitor-analyst → product-planner·fact-checker**: 땡겨요 공식 웹 약 12쪽을 헤드리스 브라우저로 읽어 Y 9→16. 약관 확인: 만 14세 미만 가입 불가, 배달 방식 4가지(가게배달·땡배달·포장·매장식사), 조리 시작 후 단순변심 취소 불가, 고객센터 09~24시. 중개수수료는 공식 웹 2% vs 앱 설명 2.2%로 확정 못 함. 미확인 10개는 앱 전용. → fact-checker(T015)가 세 서비스 출처를 독립 대조.
- **T003 voice-lead → Manager·backend-engineer·memory-curator·speech-engineer·privacy-security-engineer**: 모델(코드 확인) LLM gpt-5(minimal)·STT gpt-4o-mini-transcribe·TTS gpt-4o-mini-tts/cedar. 기존 테스트 147 통과(legacy 사본), LLM 없는 모범 풀이 재생 기본 30/30·애매한 말 23/23·메모리 49/50·모호한 요청 50/50. 원문 10.5절 11항목: 됨 0·부분 7·없음 4.
  문제: ① 쓰는 OpenAI 모델이 모두 종료 예정(gpt-5 2026-12-11) ② 음성 서버가 브라우저가 올린 설정·주문을 그대로 믿고 역할도 접속자가 고름, cancel_order 확인 미강제 ③ 메모리에 출처·시각·확인 상태·개별 삭제 없음, 건강·알레르기 칸이 LLM 연산으로 바로 바뀜, /api/memory 권한 검사 없음.
  의존성 추가 요청: openai, loguru, numpy, pillow, jsonschema. MobileWorld 파일 6개(1,854줄)만 있으면 assistant 가 돈다(축소본으로 147 통과 확인).
  → Manager가 종료 일정을 별도로 다시 확인(web-fetch, 공식 페이지 표 원문): gpt-5 → 2026-12-11 종료(대체 gpt-6.2-sol), gpt-4o-mini-tts → 2027-01-06(대체 gpt-realtime-2.1-mini), gpt-4o-mini-transcribe → 2027-02-26(대체 gpt-transcribe 등). D10·C01로 기록.
- **T002 developer → Manager·backend-engineer·frontend-engineer·designer·qa-tester**: 기준선(v5 사본) node 로직 54/0·UI 6/0·v4 34/0, run_tests.py 160/0, ui_lint 141항목 문제 0, 백엔드 20/0, 통합 13/0, e2e A·B 각 9/9. 11/16 실행본은 split.html 수정 때문에 run_tests 154/6.
  핵심: 배포본(8443)은 v5 SQLite 백엔드를 쓰지 않음, 옮길 사용자 데이터 없음(시드만), 업무 규칙이 3벌(mock_api.js·rules.py·음성 logic.py), 최신 화면 모양은 서빙 때 문자열 치환으로 덧씌운 것, 결제는 글자뿐, 주문 상태는 시간 계산, 보호자 1:어르신 1, '저염' 태그와 나트륨 수치 불일치, 가족 번호 시도 제한 없음.
  스택(FastAPI+SQLite) 찬성. 단 file:// 지원 포기, 워커 1개 + BEGIN IMMEDIATE + 동시 주문 테스트 필요. → T016 지시서에 반영. 기준선 도우미는 tests/legacy_baseline/ 에 보존.
- **T009 payment-engineer → Manager·backend-engineer·privacy-security-engineer·devops-engineer**: 토스페이먼츠 공식 문서 약 45쪽 조사 + 결제 설계안(`docs/04_payment_design.md`). 실제 호출 api.tosspayments.com 13회·브라우저 6회: 결제 UI 렌더링과 오류 응답은 확인, **승인 성공·취소·웹훅은 미확인**(테스트 카드번호가 없어 사람의 카드 인증이 필요, 웹훅은 개발자센터 로그인 필요).
  자동결제(빌링)는 공식 문서상 '리스크 검토 및 추가 계약 후 사용' → 보호자 카드 무인 결제는 일반 연동만으로 불가. 설계: mock(기본) / toss_test(test_ 키 있을 때만, live_ 키면 시작 거부), 한도 예약 → 승인 → 결제 → 확정/해제.
  보고된 문제: 오늘 토스 문서에는 테스트 키가 없어, 공식 샘플 저장소의 옛 커밋에 있던 문서용 키로 호출했다고 스스로 보고. → Manager 판단 D12: 그 키는 더 쓰지 않는다. backend-engineer(T016)에게 설계안 반영과 소유 결정(D13)을 SendMessage 로 전달.
- **T015 fact-checker → product-planner**: 기능 행 64건 대조 — 일치 56, 부분 일치 7, 근거 없음 0, 접근 불가 1(요기요 모바일 웹 403). 본문 수치 18건 — 일치 16, 부분 일치 1, **근거 없음 1(배민 '평균 최소주문 14,079원': 인용 기사에 그 수치가 없음 → 삭제)**. 배민 사장님 앱 버전 번호 2건 정정(4.30.0→4.29.0, 4.34.0→4.33.0) 등. → product-planner(T017)가 종합 문서에 전부 반영.
- **T007(2차) local-market-researcher → fact-checker·merchant-system-engineer**: A 묶음 20곳·메뉴 307행(확인됨 18·부분확인 2). 출처는 폴레, 프랜차이즈 공식 매장찾기(본아이에프·한솥·이화수), 착한가격업소. 건강식(샐러드·포케) 0곳, 최소 주문 금액·배달비·알레르기 링크는 전부 빈칸. 본죽 제기동역점(용두동)·경동시장 쪽 3곳은 가장자리로 표시. B03 고대멸치국수는 착한가격업소로 확인됨 승격 가능. → fact-checker(T019)가 A·B 전체를 독립 대조한 뒤 merchant-system-engineer 가 최종 데이터로 합친다.
