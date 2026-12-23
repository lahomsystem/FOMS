# 회사 지식 연결 수명 — 설계 글 (2026-11-29 · 판 1 · 승인 — 사장님 "추천대로 만들기", 원장 D318)

바탕: 현장 검토 '온톨로지 연결 방식 현장 검토'(저장소 밖 보고서 — 4절 밤 배우기 · 7절 남은 구멍 · '넷째, 링크의 수명을 관리합니다') ·
온톨로지 잇기 설계 글 `docs/specs/2026-11-26-brain-ontology-linking_SPEC.md` 7.1 · 7.2 · 8절 · 9절 끝줄(`:189` "잇기는 판이 아니라 키에
붙는다 … 이번에는 품질 수에 … 수만 띄운다") · 합치기 카드 설계 글 `docs/specs/2026-11-29-brain-merge-card_SPEC.md` 2절 5(옮김 · 뺌 · 그대로) ·
원장 D301 · D309 · D313 ~ D317.

**승인됨(11-29 · 12절 물음은 모두 추천 답 — Q1 가 · Q2 정한 종류만 · Q3 10 · Q4 다시 확인 칸 · Q5 합치기 끝난 뒤 · Q6 누른 사장님).** 단계마다 스테이징 → 사장님 말씀 → 운영.

## 0. 지켜 온 사장님 답 (글자 그대로)

| 날 | 답 |
|---|---|
| 11-26 | "뻔한 것은 AI가 바로" — 금액 · '같이 안 돼요' · 합치기는 늘 사장님께, AI 가 바로 넣은 것은 나중에 지울 수 있음(D301) |
| 11-27 | "공정 단계만 여쭙게 하고 켜기"(D309) |
| 11-27 | "30개 넣고 하루 60장씩 올리기"(D314) |
| 11-29 | ⑥ "중복 먼저 합치고 그 뒤 올리기"(169장 멈춤 — D317) |
| 늘 있던 규칙 | 화면은 있는 칸만 · 사장님 말 · 한꺼번에 저절로 승인하지 않는다 · 사장님 답에 덧붙이는 일은 먼저 여쭌다 |

11-29 | "추천대로 만들기"(이 글 — D318).

## 1. 문제

1. **연결은 이름표에 붙는다.** 지식의 판에 붙지 않는다. 연결 줄에는 종류 · 시작 키 · 끝 키만 있다(`foms/persistence/brain/models.py:101-119`).
   그래서 이은 뒤 끝 지식 글이 바뀌어도 연결은 조용히 산다. 아무도 다시 보지 않는다.
2. **은퇴해도 연결이 남는다.** 은퇴는 상태 '은퇴'인 새 판만 쓴다(`foms/services/brain/apply.py:227-247` `_write_object` — 연결을 닫는 것은
   지우기 갈래뿐). 읽는 쪽(챗봇 · 벡터 찾기 · 이웃 찾기)은 은퇴 지식을 이미 건너뛴다(`foms/services/brain/read.py:64-71` `effective_clauses`).
   그러니 남은 연결은 쓸모없이 수만 흐린다.
3. **지우기는 사람이 이은 연결까지 닫는다**(`apply.py:232-236`). 항목 하나 되돌리기로 지운 지식을 다시 만들면 그 연결은 돌아오지 않는다
   (판 되돌리기만 되살린다 — `foms/services/brain/rollback.py` `_closed_by_deletes`).
4. **밤 이어 붙이기는 그 밤 새로 배운 지식만 본다**(`foms/services/cs_agent/handoff_learning_link.py:177-187` `night_sources` — 그 날 0시 뒤 ·
   만든 이가 배우기 에이전트). 나중에 대상 지식이 생기거나 이름표가 바뀌거나 합쳐져도, 그 이름을 말하는 옛 지식을 다시 잇는 길이 없다.
   되채우기가 유일한 뒷길이다.
5. **품질 수가 부풀어 있다.** '잇기 뒤 글이 바뀐 끝 항목'(`foms/services/brain/quality.py:316-328`)은 판 번호만 본다. 확인 날 · 다른 이름만
   바뀐 판도 센다(2절 — 실제로 글이 바뀐 것은 셋 가운데 하나 꼴).

## 2. 지금 측정값 (운영 · 2026-11-29 한국 날 · 읽기만)

**잰 법**: 운영 DB 에 읽기 전용 세션으로 붙어 SELECT 만 했다. 지식 판 줄 · 연결 줄 · 제안 줄을 모두 읽어 파이썬으로 셌다. 글 · 이름 · 키 ·
금액은 내지 않았다. '지금 판' = `superseded_at IS NULL`(연결도 같다 — 연결의 `valid_to` 는 유효 끝일 뿐 지금 판 표시가 아니다).
'살아 있음' = 지금 판 · 상태 '반영' · 유효 끝이 없거나 오늘 뒤. **'이을 때 판'** = 끝 지식의 판 줄 가운데 기록 시각(`recorded_at`)이 그 연결
지금 판의 기록 시각보다 늦지 않은 마지막 줄. '글이 바뀜' = 이을 때 판과 지금 판의 `name` 또는 `text`(띄어쓰기 뺀 꼴)가 다름.

| 무엇 | 수 | 어떻게 |
|---|---|---|
| 지금 판 지식 | 602 (반영 558 · 은퇴 44) | `brain_objects` 지금 판 · 상태별 |
| 지금 연결 | 398 (모두 유효 기간 안) | `brain_links` 지금 판. 연결 줄 전체도 398 — **연결이 닫히거나 판이 바뀐 적이 한 번도 없다** |
| 종류별 | 적용 223 · 값 출처 86 · 공정 단계 48 · 자세히 풂 16 · 쓰는 낱말 11 · 같이 못 함 8 · 사본 자리 6 | `kind` |
| 누가 승인 | 측정 계정 312 · 그 밖 사람 53 · AI 바로 33 | `human_approver_id` · 그 연결 판을 만든 제안의 `decided_action`(`auto_learn`) |
| **은퇴 지식에서 나가는 연결** | **8** (은퇴 지식 6개) | 시작 키 지금 판 `status = 'retired'` |
| └ 나눠 보면 | 적용 5 · 공정 단계 3 / 사람 승인 5 · AI 바로 3 / 모두 보통 은퇴 제안 · 모두 이은 뒤 은퇴 · 끝은 모두 살아 있음 | 은퇴 판을 만든 제안의 `action` · 기록 시각 견줌 |
| 은퇴 지식을 가리키는 연결 · 끝 키가 없는 연결 | 0 · 0 | 끝 키 지금 판 상태 · 없음 |
| 품질 수 지금 셈(판이 바뀐 끝) | 끝 지식 149 · 연결 268 | `quality._changed_after_link` 와 같은 규칙 — 끝 판 > 1 · 연결 기록 < 끝 지금 판 기록 · 같은 제안 아님 |
| └ **이름 · 글이 실제로 바뀐 연결** | **74** (양 끝 살아 있음 **71** · 시작이 은퇴 3) | 이을 때 판 ↔ 지금 판 `name` · `text` |
| └ 판만 바뀐 것(쪽 기준) | 확인 날 · 확신만 106 · 다른 이름만 72 · 실음 칸 다른 칸만 34 · 그 둘이 섞인 것 12 | 쪽마다 바뀐 칸 묶음으로 셈 |
| 71 의 쪽 | 시작 글만 52 · 양쪽 11 · 끝 글만 8(모두 공정 단계 연결 → 공정 단계 설명이 바뀜) | 쪽마다 |
| 71 의 종류 | 적용 41 · 공정 단계 24 · 사본 자리 2 · 같이 못 함 2 · 값 출처 1 · 자세히 풂 1 | `kind` |
| 71 누가 승인 | **측정 계정 68** · 그 밖 사람 2 · AI 바로 1 | 위와 같음 |
| 71 이은 날 | 11-13 64 · 11-19 4 · 11-06 2 · 11-27 1 | 연결 기록 시각(한국 날) |
| 글이 얼마나 바뀜 | 바뀐 쪽 82 가운데 비슷함 0.6 아래 61 · 0.6 ~ 0.9 19 · 0.9 넘음 2 | 이을 때 글 ↔ 지금 글 글자 견줌 비율 |
| 한 지식이 띄우는 연결 | 바뀐 끝 지식 37개 · 연결 5개 넘는 것 6개 · 가장 많은 것 10개 | 74 기준 |
| 다시 볼 줄(79)의 브랜드 | 라홈 31 · 라홈 + 공통 44 · 하우드 + 공통 4(넷 다 끝 글만 바뀐 공정 단계 연결) · 라홈 + 하우드 0 | 양 끝 지식 브랜드 |
| 이름 맞춤으로 사람 연결을 대신 볼 수 있나 | 없다 — 시작 글이 바뀐 74 가운데 사람 승인 적용 · 쓰는 낱말 · 자세히 풂 43 에서 35 는 **이을 때도** 끝 이름이 글에 없었다 | 그 연결 끝 이름표가 시작 글에 글자 그대로 있나(이을 때 글 · 지금 글) |
| AI 바로 넣은 연결의 이름 맞춤 | 시작 글이 바뀐 AI 바로 연결 1 — 끝 이름이 지금 글에도 그대로 하나를 가리킴(3.6 에 따라 안 띄움) | 위와 같음 + 이름이 가리키는 지식 수 |
| 지우기 | 반영된 지우기 0 · 지우기가 닫은 연결 0 | `op = 'delete'` 반영 · 그 시각에 닫힌 연결 |
| 밤 뒷길 후보(아직 안 이어진 글자 맞춤 짝) | 끝 이름이 시작 지식 마지막 판보다 **뒤에** 생김: 이름이 하나를 가리킴 42(시작이 배우기 에이전트 24 · 그 밖 18) · 여럿 12 | 시작 사실 · 정책 · 상황 · 제작 조건 → AI 바로 세 종류로 이을 수 있는 끝 · 모두가 보는 · 지금 연결 없음 |
| └ 끝이 더 오래된 짝 | 하나를 가리킴 114 · 여럿 75 | 되채우기 몫(이 글 밖) |
| 다시 확인 칸 지금 | 지식 79줄(모두 가격 규칙 · 7일 안 확인 날) · '아직 맞음' 81번(11-15 ~ 22, 측정 계정 아님) | `stale_after` · `action = 'recheck'` |
| 사람 결정 속도 | 최근 14일 하루 6 ~ 86 · 결정한 사람 칸으로 나누면 측정 계정 200 · 그 밖 289 | 반영 · 거절된 제안의 결정 시각(AI 바로 · 옮기기 뺌) |
| 열린 제안 · 합치기 카드 | 32 · 열린 합치기 6장 | `status = 'open'` |

**읽는 법**

- 반대 검사자의 '119개'는 다시 세면 판 기준 연결 268 · 끝 지식 149, 글 기준 연결 74 다. 품질 수는 셋 가운데 둘이 판만 바뀐 것이다.
- **다시 볼 줄은 규칙 전 79 다** — 글이 바뀐 연결 71 + 은퇴 지식에서 나가는 연결 8. 3.6 규칙(하우드 끝 4줄 · 이름이 그대로 남은 AI 바로
  연결 1줄을 뺌)을 걸면 74, Q2 추천대로 끝 설명만 바뀐 공정 단계 연결 4줄을 더 빼면 **70**(글 62 + 은퇴 8). 돈 · 조합 종류는 5줄(사본 자리 2 ·
  같이 못 함 2 · 값 출처 1) · 적용 46 · 공정 단계 19.
- 71 가운데 68 은 측정 계정이 11-13 에 대신 승인한 규칙 연결이다. 사장님이 그대로 두기를 누르면 '사장님이 본 연결'이 된다(현장 검토
  '다섯째'의 다시 확인과 같은 일이 저절로 함께 된다).
- 사람이 이은 연결은 이름 맞춤으로 판정할 수 없다. 그래서 사람 연결은 글이 바뀌면 늘 사람이 다시 본다.
- 지우기는 운영에서 한 번도 없었다. 그래서 5단계는 작게 한다.
- 연결 판 2 가 운영에 한 줄도 없다. 그대로 두기 · 닫기가 처음 그 길을 쓴다 — 시험으로 못 박는다(11절 위험 2).

## 3. 고른 꼴 — 판 번호를 저장하지 않고 이력에서 센다 (마이그레이션 없음)

### 3.1 이을 때 판은 이미 이력에 있다

판 줄과 연결 줄은 쌓기만 한다(`models.py:7-9`). 둘 다 기록 시각이 있다. 그래서 '이 연결을 이을 때 끝 지식이 몇 판이었나'는 언제든 다시 센다.

```
이을 때 판(연결 L, 끝 E) = E 의 판 줄 가운데 recorded_at <= L.recorded_at 인 마지막 줄
```

- L 은 **그 연결의 지금 판**이다. 그대로 두기를 누르면 새 판이 생겨 기준이 오늘로 옮겨 간다(3.4).
- 같은 반영에서 함께 쓴 줄은 기록 시각이 같다 → '뒤에 바뀜'이 아니다(엄격히 '보다 뒤'만). 합치기(연결 옮기기 + 남길 지식 고침)와
  `supersedes` 의 유효 끝 찍기가 여기 든다. 운영에 같은 순간 쓰기 1건.
- 셈은 함수 하나(`foms/services/brain/link_life.py` `end_then`)가 한다. 품질 수 · 다시 보기 목록 · 시험이 같은 함수를 쓴다.

### 3.2 왜 연결에 판 칸을 더하지 않나 (`brain_links.from_version` · `to_version` 정수 두 칸 안)

1. 같은 사실을 두 곳에 둔다. 이력에 이미 있다.
2. 지금 398 줄은 어차피 이력에서 셈으로 채워야 한다. 셈이 있으면 칸이 필요 없다.
3. 연결을 쓰는 길 여섯(반영 · 합치기 옮기기 · 판 되돌리기 다시 더하기 · 되채우기 · 밤 붙이기 · 옮기기)이 모두 칸을 맞게 채워야 한다.
   합치기로 옮긴 연결의 '남길 지식 판'처럼 틀리기 쉬운 곳이 생긴다.
4. 마이그레이션 · create_all 레인 · 모델 견주기 시험(`tests/domains/test_brain_store.py`)이 붙는다. 되돌리려면 칸을 지우는 마이그레이션이 또 든다.

### 3.3 왜 실음 칸(JSONB)에 판 번호를 적지 않나

1. 합치기 옮기기(`merge_apply.link_values`)와 판 되돌리기 다시 더하기(`rollback._readd_link`)가 실음 칸을 그대로 베낀다. 옛 판 번호가 따라다닌다.
2. 사본 자리 연결은 실음 칸이 닫혀 있다(`foms/services/brain/gates.py:227` — 지문 · 확인 날만).
3. 지금 398 줄에 적으려면 연결마다 새 판을 써야 한다. 'AI 가 배운 것' 지우기는 연결 판이 바뀌면 조용히 건너뛴다(`learned.py:168`).

### 3.4 그대로 두기 = 연결 새 판 (다시 확인 '아직 맞음'과 같은 꼴 — `recheck.py:95-122`)

사람 제안 하나를 만들고 곧바로 반영 동작으로 넣는다.

| 칸 | 값 |
|---|---|
| `op` | `link_add`(그대로 — `ck_brain_changes_op` 안) · `base_version` = 지금 연결 판 |
| `action` | `link_keep`(새 이름 — `action` 칸은 값 제약 없음, 정본은 `foms/services/brain/actions.py`) |
| 값 칸 | 지금 연결 값 그대로(`merge_apply.link_values`) + 실음 칸 `checked_at` = 오늘(사본 자리 연결이 이미 쓰는 칸 이름) |
| `proposed_by` · 근거 | `user:<사장님>` · `["link_recheck:<까닭 코드>"]`(키 · 글 없음) |
| 반영 | `apply_change(action="link_keep", detail={"recheck": 1, "link": 1, "ms": …})` → 새 연결 판 · 확신 '확정' · 사람 승인자 = 누른 사장님 |

- 반영 동작이 **지금 규칙으로 다시 본다**: 허용 짝 · 좁힘 · 링크 제약(근거 종류 끝 · 맞서는 짝 · 고리) · 바깥 자리 실재. 못 지나면 그대로 둘 수
  없다 — "이 연결은 지금 규칙으로 둘 수 없어요 — 닫아 주세요."
- 감사 줄 `recheck: 1` 이라 결정 시간 숫자에서 빠지고 '다시 확인' 수에 든다(`foms/services/brain/metrics.py:57` · `:86` — 바꿀 것 없음).

### 3.5 닫기 = 연결 빼기

| 칸 | 값 |
|---|---|
| `op` | `link_remove` · `base_version` = 지금 연결 판 |
| `action` | `link_close` |
| 반영 | `apply_change(action="link_close", detail={"recheck": 1, "link": 1, "ms": …})` → 지금 연결 판 닫힘(이력은 남음) |

- 닫은 연결은 밤 붙이기 · 되채우기가 다시 잇지 않는다 — `handoff_learning_link.asked_before`(두 길이 같이 쓰는 거르기)에 '닫기로 뺀 같은 연결'을
  `refused_before` 로 더한다.

### 3.6 다시 볼 까닭 (셈만 — 저장하지 않는다)

| 까닭 코드 | 조건 | 줄 글 | 단추 |
|---|---|---|---|
| `from_retired` | 시작 지식 지금 판이 은퇴 · 기간 끝남 | "'○○' 지식이 은퇴했어요. 이 연결도 닫을까요?" | 닫기 |
| `to_retired` | 끝 지식 지금 판이 은퇴 · 기간 끝남 | "가리키는 '○○' 지식이 은퇴했어요." | 닫기 |
| `from_text` | 시작 지식 이름 · 글이 이을 때 판과 다름 | "이은 뒤 '○○' 글이 바뀌었어요." + 이을 때 글 · 지금 글 | 그대로 두기 · 닫기 |
| `to_text` | 끝 지식 이름 · 글이 다름(12절 Q2 — 추천: '적용' → 제품 · 옵션, '공정 단계' → 공정 단계는 뺌) | 같음 | 그대로 두기 · 닫기 |

**띄우지 않는 것**: 확인 날 · 확신 · 보기 범위 · 다른 이름 · 실음 칸 다른 칸만 바뀐 판 · 같은 반영에서 함께 쓴 판 · 바깥 자리(계산기 · 설정 ·
사본 자리) 끝 · **AI 가 바로 넣은 연결**(사람 승인자 없음 · `auto_learn`)인데 새 글에도 끝 이름이 글자 그대로 있고 그 이름이 하나를 가리킬 때
(넣을 때와 같은 7.2 조건 1 · 2 — 그 근거가 아직 서 있다. 쓰기는 없다) · **하우드 지식이 한쪽 끝인 연결**(D317 '하우드는 멈추고 라홈만' —
하우드 쪽은 읽기만, 합치기 카드와 같은 규칙).

### 3.7 하루 상한 — 10줄 (12절 Q3)

- 쌓아 두는 카드가 없다(목록을 그때그때 센다). 그래서 '하루 올리는 수'가 곧 '하루 보이는 수'다.
- 보이는 수 = 10 − 오늘(한국 날) 사장님이 정한 수(`decided_action` 이 `link_keep` · `link_close` 인 제안). 상수 `LINK_RECHECK_PER_DAY = 10`
  (`foms/services/brain/constants.py` — 코드 + 설계 글로만 바꾼다).
- 까닭: 사장님 하루 카드 시간 목표는 '보통 날 5분 안'(`docs/specs/2026-11-26-brain-ontology-linking_SPEC.md:181`). ② 카드 한 장 어림이
  25초다(`static/js/brain/ds/ds-inbox-view.js:16-17`) — 이을 때 글 · 지금 글을 읽는 줄도 그만큼 든다. 10 × 25초 ≈ 4분. 되채우기 60장은
  ⑥ 한 장 5초(`:24-25`) × 60 = 5분이라 같은 품이다. 지금 70줄(Q2 추천)은 7일에 다 본다. 이번 주에는 다시 확인 칸에 가격 규칙 지식 79줄도
  함께 온다(2절).
- 줄 차례: ① 은퇴(`from_retired` · `to_retired`) ② 돈 · 조합 종류(값 출처 · 사본 자리 · 수량 표 · 꼭 같이 · 같이 못 함 · 대체) ③ 그 밖 —
  글이 많이 바뀐 차례. **같은 시작 지식 줄은 붙여서** 보인다(그 지식 글을 한 번 읽고 여러 줄을 정하게).

## 4. 고칠 것 — 단계별

| 단계 | 무엇 | DB | 돈 |
|---|---|---|---|
| 1 | 재는 자 바로잡기 | 없음(읽기만) | 0 |
| 2 | 다시 보기 목록 · 그대로 두기 · 닫기 | 없음(있는 칸에 새 판 줄) | 0 |
| 3 | 은퇴한 지식의 연결 | 없음 | 0 |
| 4 | 밤 뒷길(옛 지식도 잇기) | 설정 칸 하나(설정 표 JSON 한 줄 안) | 밤 부르기 상한 · 하루 돈 상한 그대로 |
| 5 | 지우기 (작음 — 운영 0건) | 없음 | 0 |

### 단계 1 — 재는 자 바로잡기

- 새 `foms/services/brain/link_life.py`: `end_then` · `recheck_rows(session, viewer, today)`(3.6 까닭 · 상한 전 전체 줄).
- `quality.py` `link_measures`: `changed_after_link`(판만 봄)를 빼고 `recheck_links`(위 함수의 전체 수) · `retired_out`(은퇴 지식에서 나가는
  지금 연결 수)을 낸다. 옛 칸을 읽는 곳은 시험뿐이다(`tests/domains/test_brain_link_measures.py`).
- 숫자가 149 에서 70 으로 내려 보인다. **셈이 바뀐 것이지 고친 것이 아니다** — 원장에 같이 적는다.
- 끝 기준: 운영 자료로 미리 센 수가 2절과 같다(`recheck_links` — Q2 추천이면 70, 모두 띄우면 74 · `retired_out` 8).

### 단계 2 — 다시 보기 목록 · 그대로 두기 · 닫기

| 파일 | 고침 |
|---|---|
| `foms/services/brain/link_life.py` | 차례 · 하루 상한 · 줄 재료(`recheck_links_view`) · 정하기(`decide_link` — 3.4 · 3.5, 사장님만) |
| `foms/services/brain/apply.py:307` | 같은 연결(종류 · 시작 · 끝)이 이미 있으면 개수 상한을 세지 않는다 — 자기 자신을 세어 '최대 1' 종류(값 출처 등)의 그대로 두기가 막힌다. 3줄 |
| `foms/services/brain/proposals.py:324` | '이미 있는 링크다'를 `action == "link_keep"` 이고 기준 판이 지금 연결 판일 때만 건너뛴다. 2줄 |
| `foms/services/brain/rollback.py:193-198` | **결함 막기**: 판 되돌리기가 기준 판 있는 연결 더하기(그대로 두기)를 '더한 연결'로 보고 **빼 버린다**. 뺀 뒤 기준 판 줄을 다시 더하게 `readd` 에 한 줄 |
| `foms/services/brain/learned.py:107` | 그대로 두기로 판이 바뀐 AI 연결이 'AI 가 배운 것'에서 '없음'으로 보이지 않게 — 연결이 있고 그 판을 사람이 만들었으면 '그 뒤 사람이 봄' 상태 |
| `foms/services/cs_agent/handoff_learning_link.py:231-238` | `asked_before` 에 닫기로 뺀 연결(`link_close`) |
| `foms/services/brain/constants.py` | `LINK_KEEP_ACTION` · `LINK_CLOSE_ACTION` · `LINK_RECHECK_PER_DAY` · `TO_TEXT_SKIP`(Q2) |
| `foms/services/brain/actions.py` | 액션 `recheck_link`("연결 다시 보기" · 사장님만 · 폰 됨 · 값 `kind` · `from` · `to` · `version` · `answer`(keep · close) · `view_ms`). 닫은 이름 `link_keep` · `link_close` 를 `SYSTEM_ACTIONS`(`:83`)에 |
| `foms/services/brain/action_runner.py` | 갈래 하나 |
| `foms/api/brain_review.py` | `GET /recheck` 응답에 `links` · `counts.links`(사장님만) · `POST /recheck/link`(정책 `MANAGER_MUTATION` + 서비스가 사장님만 — 다른 사람은 404). 블루프린트 등록은 그대로(`foms/platform/blueprints.py` 같은 묶음) |
| `templates/brain/ds/inbox.html:37` | 주소 데이터 한 줄 `data-recheck-link-url` |
| `static/js/brain/ds/ds-inbox-recheck.js` | 연결 줄 그리기 · 두 단추(5절) |

끝 기준: 시험(9절) · 스테이징 실화면에서 합성 연결 하나를 그대로 두기 → 목록에서 빠짐 → 끝 글을 고치면 다시 뜸 · 다른 하나 닫기 → 밤
붙이기 미리 돌리기에서 `refused_before`. 운영은 사장님이 말할 때.

### 단계 3 — 은퇴한 지식의 연결 (12절 Q1 — 추천 가)

- **(가) 띄우기(추천)**: 단계 2 의 `from_retired` · `to_retired` 줄이 맡는다. 더할 코드가 없다. 지금 8줄은 첫날 맨 앞에 온다.
  합치기에서 '옮기지 못한 연결'(은퇴한 지식에 남는 것 — 합치기 설계 글 2절 5 '그대로')도 같은 줄로 뜬다. 합치기 카드는 그대로 둔다.
- (나) 은퇴할 때 같이 닫기: 은퇴 반영에서 나가는 연결을 같은 저장점에서 닫고, 은퇴 카드에 "승인하면 이 지식에서 나가는 연결 N개도 닫혀요"
  한 줄, 판 되돌리기 · 항목 되돌리기가 그 연결을 되살리게(`_closed_by_deletes` 를 은퇴까지). 합치기 은퇴 자식은 빼야 한다(연결 옮기기 전에
  닫혀 버린다 — `merge_apply.py:82-96` 차례). 고르면 판 2 로 따로 쓴다.
- 끝 기준: `retired_out` 8 → 0(사장님이 닫으면). 들어오는 연결(`to_retired`)은 지금 0.

### 단계 4 — 밤 뒷길 (옛 지식도 잇기)

- 새 `foms/services/cs_agent/handoff_learning_back.py`(120줄 안) — `handoff_learning_link.py` 는 472줄이라 본체를 넣지 않는다.
  1. **대상**: 지금 판 · 반영 · 기간 안 · 모두가 보는 정체 유형 지식 가운데, 지금 판이 그 밤 0시(한국) 뒤에 생겼고 **첫 판이거나 앞 판과
     이름표(이름 · 한글 이름 · 다른 이름)가 다른 것**. 합치기 남길 지식(다른 이름이 더해짐)이 여기 든다.
  2. **이름**: 그 대상의 이름표 가운데 띄어쓰기 뺀 3자 이상이고 가리키는 지식이 그 대상 하나뿐인 것(`label_owners` · `quality._labels` 그대로).
  3. **옛 지식**: 지금 판 · 반영 · 기간 안 · 모두가 보는 사실 · 정책 · 상황 · 제작 조건 가운데, 오늘 생긴 것이 아니고, 글에 그 이름이 있고, 대상과
     지금 연결이 없는 것. 만든 이는 가리지 않는다. 대상 · 옛 지식 모두 라홈 · 공통만(하우드 멈춤 — D317).
  4. 한 번 부르기에 `BACK_ITEMS = 10` 개까지. 그 밤 새로 배운 지식(`night_sources`)이 먼저이고 남는 자리만 쓴다(`MAX_ITEMS` 20 안).
- `handoff_learning_link.run_link` 에서 스위치가 켜져 있으면 `picked` 뒤에 붙인다(3 ~ 5줄). 그 뒤 길은 그대로다 — 글자 맞춤 + AI → 거르기 →
  7.2 조건 다섯이 다 맞을 때만 바로, 그 밖은 지금처럼 열린 제안 또는 버림(`_attach` · `_file_all`).
- **사람 근거 둘이 없는 옛 지식**(사람 · 옮기기가 만든 판)은 에이전트 제안의 근거 관문에 막힌다. 넣지 않고 수만 센다(`back_held=`). 사장님 ⑥
  카드로 올릴지는 Q5(추천: 합치기 끝난 뒤).
- 스위치: `foms/services/cs_agent/handoff_learn_settings.py` 에 `Field("handoff_learn_link_back", "새로 생기거나 합친 지식을 옛 지식에도
  잇기", KIND_BOOL, False, …)` — 있는 패널에 한 줄로 저절로 그려진다(설정 칸 틀). 처음 끔 → 스테이징 확인 → 운영 켬은 사장님.
- 돈: 한 밤 부르기 상한(3번) · 하루 돈 상한 그대로. 그 밤 새로 배운 지식이 없고 옛 지식만 있으면 한 번 더 부를 수 있다(어림 0.4 ~ 0.6달러 —
  온톨로지 잇기 설계 글 7.1).
- 로그 `[CS 붙이기]` 줄에 `back=`(보낸 옛 지식) · `back_held=`.
- 끝 기준: 시험 · 스테이징 합성 지식으로 '새 대상 → 그 이름을 말하는 옛 사실'이 그 밤 보내짐. 운영은 켠 다음 날 `back=` · `auto=` 를 보고한다.
  지금 쌓인 몫(2절 42짝)은 켠 뒤에도 대상이 다시 바뀔 때만 잡힌다 — 한꺼번에 채우는 일은 되채우기 몫이다.

### 단계 5 — 지우기 (작음 — 운영 0건)

- 지우기 카드(승인 대기 ②)에 한 줄: "승인하면 이 지식에 닿은 연결 N개도 닫혀요 — 사람이 이은 것 M개." 재료는 `link_life.touching(key)`,
  `inbox.change_view` 에는 한 칸만(`foms/services/brain/inbox.py` 486줄).
- 지우기 감사 줄에 `links_closed` · `human_links_closed`(수만).
- 'AI 가 배운 것' 지우기(`learned.py:176`)와 문장으로 고치기 되돌리기(`foms/services/brain/change_request_apply.py:239`)가 새로 만든 지식을
  지울 때, **사람이 이은 연결이 닿아 있으면 막는다** — "사람이 이은 연결이 있어요 — 회사 지식 카드에서 은퇴로 해 주세요."(`learned.py:174`
  막기와 같은 꼴)
- 항목 되돌리기(`action_runner.py:86` `_item_rollback`)로 지운 지식을 다시 만들면, 그 지우기가 함께 닫은 연결을 다시 더한다
  (`rollback._closed_by_deletes` · `_readd_link` 를 같이 쓴다 — 새로 쓰지 않는다).

## 5. 화면 — 있는 칸 '다시 확인' (승인 대기 `?tab=recheck`)

자리: `templates/brain/ds/partials/inbox_recheck.html` 의 목록 `ol[data-ds-recheck]`. 지식 줄 아래에 연결 줄을 같은 카드 꼴
(`li.f-card.f-card-compact.fb-recheck`)로 붙인다. 새 칩 · 요약 상자 · 새 CSS 없음. 글은 `textContent` 만, 인라인 스타일 없음.

- **위 한 줄**(`data-ds-recheck-line`): "다시 볼 지식 N개 — … · 다시 볼 연결 M개(오늘 K개)". 사장님이 아니면 지금 글 그대로.
- **연결 줄**:
  - 첫 줄: "<시작 지식 한글 이름> → <끝 지식 한글 이름> · <연결 이름>"(연결 이름은 `foms/services/brain/display.py:76` `LINK_DISPLAY`).
    시작 이름을 누르면 지식 카드로.
  - 둘째 줄: 3.6 의 까닭 글.
  - 글이 바뀐 줄만: "이을 때: …" · "지금: …"(각 120자 — 지식 줄 `snippet` 과 같은 길이).
  - 단추: [그대로 두기](주 단추) · [닫기]. 은퇴 줄은 [닫기] 하나. 그 연결에 열린 제안이 있으면 [기다리는 수정 먼저 보기](지식 줄과 같은 말).
  - 누른 뒤 상태 줄: 그대로 두기 → "그대로 둘게요. 글이 또 바뀌면 다시 보여 드려요." · 닫기 → "닫았어요. AI 가 이 연결을 다시 잇지 않아요."
- 오늘 몫을 다 보면 목록 끝에 한 줄: "오늘 볼 연결은 다 봤어요. 내일 또 보여 드려요."
- 탭 수(`data-ds-count="recheck"`)는 지식 줄 + 오늘 보일 연결 줄.
- 폰 폭에서 그대로 쓴다(지금 다시 확인 칸과 같다).
- '연결', '은퇴', '닫기', '다시 확인'은 이미 화면에 있는 말이다. '그대로 두기'는 합치기 카드의 '그대로 둬요'와 같은 말.

## 6. 권한 · 막기

1. **사장님(ADMIN)만** 연결 줄 · 수 · 단추를 본다(D167 '① 만 상담팀장, 나머지는 사장님'). 상담팀장 · 다른 팀장은 지식 줄만 지금처럼.
2. 쓰기는 늘 `apply_change` 하나 — 권한 · 보기 범위(양 끝) · 기준 판 · 허용 짝 · 링크 제약 · 바깥 자리를 다시 본다(3.4).
3. 화면의 연결 판 ≠ 지금 판 → 충돌("그 사이 연결이 바뀌었어요. 목록을 다시 불러올게요.").
4. 그 연결(같은 종류 · 시작 · 끝)에 열린 제안이 있으면 막는다(`BRAIN_OPEN_PROPOSAL`).
5. 한꺼번에 승인 없음 — 줄마다 한 번. 바로 반영(`AutoLearn`) 길로는 부르지 않는다. 저절로 닫거나 저절로 그대로 두는 길도 없다.
6. 볼 수 없는 끝이 있는 연결은 줄에도 수에도 들지 않는다(틀 설계서 4절 '모아 센 수에도 범위' — `quality.py:9-11`). 하우드 끝 연결도 뺀다(3.6).

## 7. 안 할 것

- 연결에 판 칸 · 새 표 · 마이그레이션(3.2 · 3.3).
- 글이 바뀌었다고 저절로 닫기 · 저절로 그대로 두기.
- 은퇴할 때 저절로 닫기 — Q1 (나)를 고를 때만, 판 2 로.
- 바깥 자리(계산기 · 설정) 값이 바뀐 것 — 계산기 다리 일이다(사본 점검 `copy_check.py` 는 아무 데서도 부르지 않아 2026-12-24 에 지웠다).
- 연결에 브랜드 칸 · 조건 칸(현장 검토 2절 — 규칙 표 일).
- 측정 계정이 승인한 연결 가운데 글이 안 바뀐 244개(312 − 68)를 다시 보기 — 현장 검토 '다섯째' 일, 따로 여쭌다.
- 밤 뒷길이 사장님 ⑥ 카드를 올리는 것 — Q5 답 뒤.
- 합치기 카드의 글 · 동작 바꾸기.
- 다른 이름(사실상 연결)의 사람 확인 — 따로.
- 품질 '이어진 지식' 비율에서 은퇴 지식 연결 빼기 — 은퇴 지식하고만 이어진 살아 있는 지식이 지금 0개.
- 끝이 더 오래된 글자 맞춤 짝(2절 189짝)을 밤마다 훑기 — 되채우기 몫이고, ⑥ 멈춤(D317)과 부딪친다.

## 8. 줄 상한 (파이썬 500 · JS 300 — `tests/harness/test_file_size_ratchet.py:214`)

| 파일 | 지금 | 더함 |
|---|---|---|
| `foms/services/brain/apply.py` | 469 | 3 |
| `foms/services/cs_agent/handoff_learning_link.py` | 472 | 7 안(뒷길 본체는 새 파일) |
| `foms/services/brain/inbox.py` | 486 | 1(지우기 줄 재료는 `link_life`) |
| `quality.py` 348 · `proposals.py` 360 · `rollback.py` 210 · `learned.py` · `actions.py` 313 · `action_runner.py` 202 · `brain_review.py` 259 · `handoff_learn_settings.py` 53 | | 몇 줄씩(`quality.py` 는 옛 셈을 빼서 준다) |
| 새 `foms/services/brain/link_life.py` | — | 300 안(넘으면 정하기를 `link_life_act.py` 로) |
| 새 `foms/services/cs_agent/handoff_learning_back.py` | — | 120 안 |
| `static/js/brain/ds/ds-inbox-recheck.js` | 98 | 70 안 |

## 9. 시험 (모두 합성 지식 — 실제 지식 글 · 금액 없음, 키는 `fact/test-a` 같은 것)

`tests/domains/test_brain_link_life.py`
- `test_end_then_is_last_version_at_or_before_link` · `test_same_instant_write_is_not_after`
- `test_name_or_text_change_raises_row` · `test_meta_label_payload_only_change_not_raised`
- `test_to_side_change_skipped_for_thing_ends`(Q2 답대로)
- `test_auto_link_still_named_not_raised` · `test_auto_link_name_gone_raised` · `test_human_link_always_raised_on_text_change`
- `test_retired_source_and_target_rows_close_only`
- `test_keep_writes_new_link_version_confirmed_owner_approver` · `test_keep_row_comes_back_after_next_text_change`
- `test_keep_at_max_one_kind_passes`(값 출처 최대 1) · `test_keep_blocked_when_rules_now_fail`(허용 짝 · 근거 종류 끝)
- `test_close_removes_link_and_night_step_refuses_again`(`asked_before` → `refused_before`, 되채우기도)
- `test_daily_cap_counts_today_decisions_kst`(한국 날이 바뀌면 다시 10)
- `test_order_retired_then_money_then_changed_grouped_by_source`
- `test_admin_only_rows_counts_and_action`(상담팀장 · 직원 — 줄 · 수 없음, 동작 404)
- `test_open_proposal_on_link_blocks` · `test_hidden_end_not_listed` · `test_haud_end_not_listed` · `test_stale_screen_version_conflict`
- `test_no_migration_op_constraint_unchanged`(제안 줄 `op` 은 `link_add` · `link_remove`, 모델 견주기 그대로)

`tests/domains/test_brain_link_life_rollback.py`
- `test_release_rollback_of_keep_restores_previous_version`(빼 버리지 않음) · `test_release_rollback_of_close_readds`
- `test_merge_undo_blocked_after_keep_on_moved_link` · `test_learned_list_shows_seen_after_keep`

`tests/domains/test_brain_link_measures.py`(고침) — `test_recheck_links_matches_queue_total` · `test_retired_out_count`

`tests/domains/test_cs_learn_link_back.py`
- `test_switch_off_no_back_sources` · `test_new_target_pulls_old_source_naming_it`
- `test_merged_keep_new_alias_pulls_old_source` · `test_linked_or_shared_name_skipped`
- `test_today_sources_first_back_fills_room_only` · `test_back_source_without_two_people_counted_not_filed`
- `test_log_line_has_back_counts`(숫자만 — 글 · 키 없음)

`tests/domains/test_brain_delete_links.py`
- `test_delete_card_line_counts_links` · `test_delete_audit_counts` · `test_learned_undo_blocked_by_human_link`
- `test_change_request_undo_blocked_by_human_link` · `test_item_rollback_of_delete_readds_links`

`tests/domains/test_brain_recheck_links_js.py`(node) — 줄 글 · `textContent` 만 · 단추 둘(은퇴 줄은 하나) · 오늘 다 봄 한 줄 · 파일 줄 상한.

`tests/postgres/test_brain_link_life_pg.py` — 그대로 두기 잠금 · 개수 상한(같은 때 두 반영) · 판 되돌리기(PostgreSQL 레인 — CI 몫).

검증 명령: `python -m pytest tests/domains/test_brain_link_life*.py tests/domains/test_brain_link_measures.py tests/domains/test_cs_learn_link*.py
tests/domains/test_brain_delete_links.py tests/domains/test_brain_recheck_links_js.py tests/domains/test_brain_review.py tests/domains/test_brain_merge*.py
tests/domains/test_brain_learned.py tests/domains/test_brain_link_backfill.py tests/domains/test_brain_store.py -q` → `python -c "import app; print('APP_OK')"` →
push 전 `scripts/ops/pre_push_smoke.ps1` 한 번.

## 10. 되돌리기

- **코드**: 커밋을 되돌리면 된다. DB 꼴이 그대로라 데이터 손질이 없다. 그대로 두기가 쓴 새 연결 판(실음 칸 `checked_at` 하나 더)과 닫은
  연결은 보통 판 줄이라 옛 코드가 그대로 읽는다. 옛 셈의 품질 수(`changed_after_link`)도 같이 돌아온다.
- **줄 하나**: 그대로 두기는 값이 같아 되돌릴 일이 거의 없다. 꼭 되돌리려면 그 날 판 되돌리기(단계 2 고침으로 앞 판 값을 다시 더함). 닫기는
  판 되돌리기가 다시 더하거나, 지식 카드에서 사람이 다시 잇는다(이 사람 제안은 `refused_before` 에 막히지 않는다 — 밤 · 되채우기만 막힘).
- **밤 뒷길**: 스위치 끔. 바로 넣은 연결은 'AI 가 배운 것'에서 지운다(있는 길).
- **지우기 막기**: 코드 되돌리기. 막힌 동안 은퇴로 대신한다.

## 11. 위험 (큰 것부터)

1. **그냥 눌러 주기** — 70줄을 모두 그대로 두기로 누르면 숫자만 줄고 연결은 그대로다(현장 검토 3절 '승인율 100%는 경고'). 그대로 두기 ·
   닫기 수와 줄을 본 시간(`ms`)을 감사 줄에 남기고 원장에 주마다 적는다. 사람이 이은 연결 43 가운데 35 는 이름 맞춤이 아니었으니 글을 읽어야 한다.
2. **연결 판 2 가 처음 생긴다** — 운영 연결 398 이 모두 판 1 이다. 판 1 만 보던 곳이 더 있을 수 있다. 찾은 곳: 판 되돌리기(빼 버림 — 고침) ·
   'AI 가 배운 것' 상태(없음으로 보임 — 고침) · 합치기 되돌리기 `_untouched`(맞게 막음). 시험 9절이 셋을 모두 두드린다.
3. **시계 차** — 기록 시각은 앱 컨테이너 시계로 찍는다. 두 컨테이너 차이는 아주 작지만 같은 순간 차례가 뒤집힐 수 있다. '보다 뒤'만 세고
   (같은 순간은 아님) 지금 같은 순간 쓰기 1건을 시험 자료로 둔다.
4. **글 하나 고침이 줄을 많이 띄움** — 바뀐 끝 37개 가운데 연결 5개 넘는 것 6개(가장 많은 것 10). 같은 지식 줄을 붙여 보이고, 하루 상한이 막는다.
5. **이번 주 다시 확인이 붐빈다** — 가격 규칙 79줄의 확인 날이 7일 안에 몰린다(14일 주기). 그래서 연결은 하루 10 으로 시작한다.

## 12. 열린 물음 (사장님이 정할 것 — 질문 창 안에 설명을 넣어 여쭌다)

| 번호 | 물음 | 고를 것 | 추천 · 까닭 |
|---|---|---|---|
| Q1 | 은퇴한 지식에서 나가는 연결(지금 8개) | (가) 다시 확인에 띄우고 사장님이 닫기 · (나) 은퇴할 때 같이 닫기 | **(가)** — 저절로 닫는 일을 새로 만들지 않는다. 되돌리기가 쉽다. 은퇴는 드물다(은퇴 44개 가운데 연결 남은 것 6개) |
| Q2 | 가리키는 쪽 글만 바뀐 연결 | 정한 종류만 띄우기 · 모두 띄우기 | **정한 종류만** — 제품 · 옵션을 가리키는 '적용', 공정 단계를 가리키는 '공정 단계' 연결은 끝 설명이 바뀌어도 뜻이 같다. 74 에서 4줄 더 빠짐(→ 70) |
| Q3 | 하루 몇 줄 | 5 · **10** · 20 | **10** — 하루 4분 · 70줄 7일. 이번 주 가격 규칙 지식 다시 확인 79줄과 겹친다 |
| Q4 | 어디에 띄우나 | 다시 확인 칸 · 승인 대기 ② 한 장씩 | **다시 확인 칸** — '아직 맞음'과 같은 꼴이라 열린 제안이 쌓이지 않는다. ② 에 열린 '빼기' 제안으로 두면 그 지식의 '아직 맞음' · 합치기 · 밤 배우기 고침이 '열린 제안'에 막히고(`recheck.py:112` · `merge_plan.py:243` · `handoff_learning_gates.py:240`), 그대로 두기를 '거절'로 남기면 나중에 사람이 그 연결을 빼려는 제안까지 '거절된 같은 안'으로 막힌다(`proposals.py:140`) |
| Q5 | 밤 뒷길에서 사람 근거 없는 옛 지식의 연결 | 합치기 끝난 뒤 ⑥ 카드로 · 바로 ⑥ 카드로 · 늘 수만 | **합치기 끝난 뒤** — 11-29 "중복 먼저 합치고 그 뒤 올리기"와 같은 차례. 그때까지는 바로 넣을 것만 넣고 나머지는 수만 |
| Q6 | 그대로 두기를 누른 연결의 승인한 사람 | 누른 사장님으로 · 처음 승인한 사람 그대로 | **누른 사장님으로** — 지금 글을 보고 정한 사람이 승인자다. 측정 계정이 대신 승인한 68개가 사장님이 본 연결이 된다 |

## 13. 지킬 것

- 운영 반영 푸시 · 운영 설정 켬은 사장님이 말할 때만. 운영 지식은 사장님이 화면에서 누를 때만 바뀐다(이 글의 어떤 단계도 운영 연결을 한꺼번에
  쓰지 않는다).
- 공개 저장소 — 시험 · 로그 · 문서에 지식 글 · 이름 · 키 · 금액 · 고객 · 직원 이름을 넣지 않는다. 숫자만.
- 화면은 있는 칸만, 글은 사장님 말. 돈 가드(밤 부르기 상한 · 하루 돈 상한)는 느슨하게 하지 않는다.
- 하우드 쪽 지식은 읽기만 하고 쓰지 않는다(D317 — 밤 뒷길도 라홈 · 공통만, 있는 밤 배우기 범위 그대로).

## 14. 확인 못 한 것

- 열린 합치기 6장이 승인되면 은퇴 13개에 남을 연결(옮기지 못한 것) 수 — `plan_moves` 로 미리 세지 않았다.
- 글이 바뀐 71줄 하나하나가 실제로 틀린 연결이 됐는지 — 글을 읽지 않았다(숫자만 냄).
- 측정 계정이 승인한 연결을 사장님이 직접 본 적이 있는지.
- 'AI 가 배운 것' · 지식 카드 수정 기록이 판 2 연결을 화면에서 어떻게 보이는지 — 실화면 확인 전.
- 밤 뒷길에서 AI 가 옛 지식을 받았을 때 얼마나 맞히는지 — 실제 모델로 돌리지 않았다.
- 끝이 계산기 · 설정인 연결에서 그 자리 값이 바뀐 것(7절 밖).
