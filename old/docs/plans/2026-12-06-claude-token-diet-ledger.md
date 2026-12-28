# Claude 사용량 절반으로 줄이기 — 원장 (2026-12-06)

## 지금 상태 (이 절만 읽으면 이어받을 수 있다)

- 적용함: 전역 · 저장소 `autoCompactWindow` 200000 · 일꾼 정의 `fixer`(Sonnet · 창 15만) · `reviewer`(Opus) · CTX-GATE 15만 · 핫픽스 길과 큰 작업 규칙(`LONG_TASK_PROMPTS.md`) · FOMS 에서만 rea · mobbin · solapi · Gmail · 캘린더 · 드라이브 끔 · 파일 지도 `tools/harness/feature_map.py`.
- 운영: PR #1012(`99f8f369`) 배포 성공 — 14개 파일, `AI_STATUS.md` 는 뺐다.
- 운영 뒤 deploy 에만 올린 것(운영 미반영, 사장님이 "운영 올려" 해야 올린다): `c0c85e4ef`(AGENTS.md 일꾼 절 · 브리프 틀에 한글 원어민 규칙 원문 그대로 — 줄인 글에서 '화면 글'이 빠졌던 것) · `aca1be055`(CLAUDE.md "중간 보고 · 완료 보고는 한글로").
- 이 작업 값: 첫 창 약 13달러 + 운영 · 규칙 고치기 몇 달러(첫 창은 설정 전에 열려 32만까지 갔다).
- 지켜보기: Windows 작업 `ClaudeTokenDietMonitor` 가 12-07 ~ 12-13 매일 09:10 · 12-13 14:10 에 `C:/tmp/claude-usage-scan/monitor_diet.py` 를 돌려 `monitor/<날짜>.txt` 를 쓰고, 이상하거나 마지막 날이면 Windows 알림을 띄운다(12-14 저절로 지워짐).
- 메인 20만 자동 압축 확인: `claude -p "/autocompact"` 는 Git Bash 가 `/` 를 경로로 바꿔 실패한다(쓰지 마라). 사장님이 창에서 `/autocompact` 를 한 번 쳐 보거나, 1주 뒤 재기에서 메인 최대 창 ≤ 20만으로 확인한다.
- 다음: ① 12-13 알림이 오면(또는 "사용량 1주 결과 원장에 옮겨") `usage_scan3.py` · `monitor/` 최신 파일로 아래 측정표를 채운다 — 기준 주 2,380달러, 목표 1,200달러 이하 ② 사용량 화면 주간 %(Aside 로그인 뒤) ③ '목록만'(안 쓰는 스킬 끄기 · MEMORY.md 상한 2만 자)은 사장님 승인 뒤에만.
- 첫 창 기록(자세한 숫자): 가지 `session/token-diet` · 바탕 `37540d438` · 기준 태그 `token-diet-baseline`(`cd72d3688`) · 설정 사본 `C:/tmp/claude-home-baseline-20261206/`. `fixer` 정의 확인(Sonnet · 첫 창 26,728), CTX-GATE 재현 발동(269,906 / 150,000), deploy `1b41385e5` CI 초록 · 스테이징 배포 일치.

## 결정 (사장님 말 그대로)

- Q1 일꾼 모델 "고치기는 Sonnet (추천)" · Q2 창 "내 창 20만, 일꾼 15만 (추천)" · Q3 동시 일꾼 "4까지로 하자" · Q4 메인 "평소 Opus, 어려울 때만 Fable (추천)"
- 연결 도구 끄기(FOMS 에서만): "rea · mobbin (추천), solapi, Gmail · 캘린더 · 드라이브"
- 사용량 화면: "Aside 에 로그인해 둘게"
- 핫픽스: "hotfix로 처리 하는건 최대한 빨리 해야 됨으로 별도로 빼 > 가장 빨리 고쳐 올릴 수 있는 방법을 만들어" → 운영 범위 "운영까지 한 번에"
- 설계서 나머지: "창 20, worker15일 떄 큰 작업에 문제가 없을 지 생각 해 봐. 큰 작업은 어떻게 해야되는게 좋을까? fable xhigh로 생각 해 뵈"

## 재측정 (12-06, `C:/tmp/claude-usage-scan/`)

- 4주 합: 재측정 9,526달러 · 일꾼 67% — `usage_scan3.py usage_scan3_out_rerun.txt` (지시서 9,521)
- H1 뒤집힘: 최근 1주 메인 최대 창 631,930 · 일꾼 966,485, 창 20만 넘는 요청 값 몫 메인 74.1% · 일꾼 81.3% — `usage_scan5.py usage_scan5_out.txt`. 원인: 공식 문서 "2.1.334 전 판은 자동 압축 창 1M", 지금 2.1.332.
- H2 맞음: 첫 요청 창 중앙 general-purpose 57,918 · Explore 25,920 · fork 237,000 (최근 2주).
- 가격: Sonnet 5.5 캐시 읽기 0.20(지시서 0.10 틀림, Opus 5.5 와 같음). 일꾼 전부 Sonnet 이어도 약 −13%(지시서 −31%).
- 에이전트 팀 흔적 없음(최근 2주 일꾼 종류 general-purpose · Explore · fork · web-fetch).
- 사용량 % : Aside 로그인 화면에 막힘 → 사장님이 로그인해 두기로.
- 핫픽스 길 재료: CI 중앙값 deploy FOMS CI 3.7분 · PG 2.7분, 운영 PR FOMS CI 4~5분.

## 측정표 (기준 = 11-08 ~ 12-06 4주 · 적용 뒤 = 아직 1주가 안 됨)

| 항목 | 기준 | 적용 뒤 1주 |
|---|---|---|
| 주간 API 값 | 2,380달러(4주 평균) | |
| 일꾼 몫 | 67% | |
| 요청당 평균 창 메인 / 일꾼 | 32만 7천 / 29만 6천 (최근 1주 28만 5천 / 31만 3천) | |
| 창 20만 넘는 요청의 값 몫 | 약 80% | |
| 일꾼 한 명당 값 중앙 | 6.10달러 | |
| 일꾼 중 Sonnet 몫 | 0.2% | |
| 커밋 하나당 값 | (단계 5 에서 채움) | |
| 첫 push CI 초록 비율 | (단계 5 에서 채움) | |

적용 기록: 운영 #1012(`99f8f369`) · deploy `c0c85e4ef` · `aca1be055`(운영 미반영) · 지켜보기 작업 `ClaudeTokenDietMonitor`(12-07 ~ 12-13, 12-14 저절로 지워짐).

## 목록만 (실행 안 함 — 단계 4 에서 채움)

- 큰 파일 쪼개기 순서(4주 Read 값 순, `usage_scan4_out.txt`): 설계서 `2026-11-23-production-self-claim-and-factory2_SPEC.md` 25달러 · `AGENTS.md` 20(맨 위 일꾼 절로 처리함) · 원장 `2026-11-09-tablet-production-ui-ledger.md` 13 · `templates/production/partials/home_parts.html` 13 · `static/css/contexts/production/home.css` 12 · `foms/web/production/home.py` 11 · `foms/web/shipment/dashboard.py` 11 · `foms/services/production_home_read_model.py` 9 · `static/css/contexts/production/parts.css` 9. 합쳐도 4주 100달러 남짓(1%) — 쪼개기는 값보다 일꾼이 헤매는 시간 문제라 따로 일감으로. 설계서 · 원장은 '지금 상태' 틀로 먼저 줄인다.
- 스킬 · 커넥터 정리 후보(끄는 것은 따로 승인): 사용자 스킬 paseo 6개(저장소에 미추적 `paseo.json` 이 있어 쓰는지 먼저 물을 것) · claude.ai 묶음 design 7개 · 문서 만들기(docx · pptx · xlsx · pdf) — 스킬 목록 설명이 메인 · 일꾼 시작 짐마다 실린다. 사용자 MCP `jev` 는 상담 초안에 쓰니 둔다.
- MEMORY.md 줄 수 상한 → 글자 수 상한 안: 지금 59줄 · 19,424자. 한 줄에 여럿을 이어 붙여 줄 수만 지키고 있어 줄 수 상한이 크기를 못 막는다. `tests/harness/test_harness_drift_guard.py` 의 60줄 상한을 "20,000자"로 바꾸는 안 — 이번엔 안 바꾼다(지시서 §2.4: 큰 손 아님).
