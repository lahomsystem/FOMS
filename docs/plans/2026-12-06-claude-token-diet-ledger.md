# Claude 사용량 절반으로 줄이기 — 원장 (2026-12-06)

## 지금 상태 (이 절만 읽으면 이어받을 수 있다)

- 워크트리 `c:/tmp/foms-s-token-diet` · 가지 `session/token-diet`(바탕 origin/deploy `37540d438`) · 메인 체크아웃 기준 `cd72d3688`(로컬 태그 `token-diet-baseline`). 사본 `C:/tmp/claude-home-baseline-20261206/`(+ `dot-claude.json` · `project-claude/settings.local.json`).
- 설계서 승인됨(12-06 "승인, 바꿔"). 적용함: 전역 `autoCompactWindow` 200000 · `~/.claude.json` FOMS 두 경로 `disabledMcpServers`(rea · mobbin · claude.ai Gmail · Google Calendar · Google Drive) · 메인 체크아웃 `.claude/settings.local.json` `disabledMcpjsonServers: [solapi]` · 메모리 `feedback_advisor_worker_split.md` 갱신 + `project_token_diet_2026_12.md` 새로.
- 워크트리에서 고침(아직 커밋 전): `.claude/settings.json`(autoCompactWindow · env) · `.claude/agents/fixer.md` · `reviewer.md` · `.claude/hooks/ctx_gate.py` + 시험 · `CLAUDE.md` 두 줄 · `AGENTS.md` 일꾼 절 · `LONG_TASK_PROMPTS.md` ⑤ 핫픽스 · 큰 작업 규칙 · `tools/harness/feature_map.py` + 시험 · `docs/plans/briefs/_TEMPLATE.md` · `DECISIONS.md` · `AI_STATUS.md`(상단 정확히 4,000자) · 설계서 · 원장. 닿는 시험 91개 파일 1,966 통과.
- 커밋 `7447a297f`(가지 `session/token-diet`, 아직 push 안 함). 이 작업 값(12-06 첫 창 끝): 메인 6.92달러 · 조언 일꾼(Fable xhigh 2회) 2.55달러 = 9.47달러. 첫 창은 전역 20만을 바꾸기 전에 열려 257,350 까지 갔다 — 설정은 열린 창에 바로 먹지 않는다(새 창에서 확인).
- push: deploy `1b41385e5`(smoke 통과 · `smoke && git push`). 메인 체크아웃은 남의 미커밋 11개가 21커밋 ff 를 막아 ff 못 함 → 내 파일 7개만 `git checkout origin/deploy -- <경로>` 로 넣음(스테이지된 상태, 남의 파일과 겹침 없음 — 그 창이 ff 하면 저절로 맞는다).
- 단계 5 확인:
  - `fixer`: 새 창(`claude -p`, 메인 체크아웃)에서 부름 → 기록상 모델 claude-sonnet-5-5 · 요청 3 · 첫 창 26,728(general-purpose 중앙 57,918 의 46%) · 최대 창 33,239 · 0.10달러 — `usage_scan5.py usage_scan5_fixer.txt <세션>`. 정의가 먹는다.
  - CTX-GATE: 이 세션 기록을 훅에 넣어 재현 → "[CTX-GATE] 지금 창 269,906 토큰 (문턱 150,000)" 발동.
  - 메인 20만 자동 압축: 이 창은 설정 전에 열려 확인 불가. `claude -p "/autocompact"` 는 Git Bash 가 `/` 를 경로로 바꿔 실패(0.85달러 버림 — 쓰지 말 것). **사장님이 새 창에서 `/autocompact` 를 한 번 쳐 200000 인지 보기**, 또는 1주 뒤 재기에서 메인 최대 창 ≤ 20만 확인.
- deploy CI 초록(`ci_watch.py` ALL GREEN) · Railway 스테이징 `1b41385e` 배포 일치(`check_deploy_drift.py` exit 0).
- **이 작업에 쓴 값(API 환산)**: 이 창 메인 8.13 + 조언 일꾼(Fable xhigh) 2.55 + `fixer` 확인 창 1.27 + 실패한 `/autocompact` 창 0.85 = **약 12.80달러**(목표 60달러 안). 이 창 최대 창 272,842 — 설정을 바꾸기 전에 열린 창이라 20만이 안 먹었다.
- 다음: ① 1주 뒤(12-13) 새 창에 "`usage_scan3.py` · `usage_scan5.py` 돌려 12-06 원장 측정표를 채워" ③ 사용량 화면 주간 %(사장님 Aside 로그인 뒤) ④ 목록만 낸 것(아래)은 따로 승인.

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

## 목록만 (실행 안 함 — 단계 4 에서 채움)

- 큰 파일 쪼개기 순서(4주 Read 값 순, `usage_scan4_out.txt`): 설계서 `2026-11-23-production-self-claim-and-factory2_SPEC.md` 25달러 · `AGENTS.md` 20(맨 위 일꾼 절로 처리함) · 원장 `2026-11-09-tablet-production-ui-ledger.md` 13 · `templates/production/partials/home_parts.html` 13 · `static/css/contexts/production/home.css` 12 · `foms/web/production/home.py` 11 · `foms/web/shipment/dashboard.py` 11 · `foms/services/production_home_read_model.py` 9 · `static/css/contexts/production/parts.css` 9. 합쳐도 4주 100달러 남짓(1%) — 쪼개기는 값보다 일꾼이 헤매는 시간 문제라 따로 일감으로. 설계서 · 원장은 '지금 상태' 틀로 먼저 줄인다.
- 스킬 · 커넥터 정리 후보(끄는 것은 따로 승인): 사용자 스킬 paseo 6개(저장소에 미추적 `paseo.json` 이 있어 쓰는지 먼저 물을 것) · claude.ai 묶음 design 7개 · 문서 만들기(docx · pptx · xlsx · pdf) — 스킬 목록 설명이 메인 · 일꾼 시작 짐마다 실린다. 사용자 MCP `jev` 는 상담 초안에 쓰니 둔다.
- MEMORY.md 줄 수 상한 → 글자 수 상한 안: 지금 59줄 · 19,424자. 한 줄에 여럿을 이어 붙여 줄 수만 지키고 있어 줄 수 상한이 크기를 못 막는다. `tests/harness/test_harness_drift_guard.py` 의 60줄 상한을 "20,000자"로 바꾸는 안 — 이번엔 안 바꾼다(지시서 §2.4: 큰 손 아님).
