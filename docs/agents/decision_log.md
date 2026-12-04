# 결정 기록

| 번호 | 날짜 | 결정 | 이유 | 결정자 |
|---|---|---|---|---|
| D01 | 2026-12-04 | 새 폴더 `coursework/bapmajung-platform`에서 진행하고 기존 자산은 `legacy/`에 사본으로 가져온다. 원본(agent-company, bapmajung_web, 음성 저장소)은 읽기 전용. | agent-company에 v5 실행 결과 137개 파일이 커밋되지 않은 채 남아 있고, bapmajung_web은 시연 서버가 실행 중이라 직접 고치면 기존 결과·시연이 깨질 수 있다. | Manager |
| D02 | 2026-12-04 | 스택(잠정): Python 3.12 + FastAPI + SQLite(WAL) + 빌드 없는 HTML/CSS/JS + PWA. | 기존 백엔드(표준 라이브러리+SQLite)와 음성 서버(FastAPI)가 모두 Python이고 화면은 빌드 없는 정적 파일이라, 하나의 FastAPI 서버로 합치는 것이 가장 단순하다. T002·T003·T011 분석 결과로 확정한다. | Manager |
| D03 | 2026-12-04 | 에이전트 실행 방식: Manager(메인 세션)가 Agent 도구로 서브에이전트를 띄우고, 서브에이전트가 `.claude/agents/` 역할 정의와 `docs/agents/briefs/` 지시서를 읽고 일한다. Agent Teams는 쓰지 않는다. | 이 세션은 다른 폴더에서 시작돼 프로젝트 정의 에이전트 타입을 직접 고를 수 없다. 쓰지 않은 기능을 썼다고 적지 않기 위해 방식을 명시한다. | Manager |
| D04 | 2026-12-04 | 커밋은 Manager가 작업 단위로 한다(서브에이전트는 커밋하지 않는다). 병렬 작업은 파일 소유 범위를 나눠 한 작업 폴더에서 진행한다. | 여러 에이전트가 동시에 git 색인을 건드리면 충돌한다. 파일 범위를 나누면 worktree 병합 비용 없이 병렬 진행이 가능하다. | Manager |
