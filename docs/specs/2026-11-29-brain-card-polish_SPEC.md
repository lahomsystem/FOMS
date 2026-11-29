# 사장님 확인 카드 다듬기 — 설계 글 (2026-11-29 · 판 1 · 승인 — 사장님 "추천대로 만들기", 원장 D318)

바탕: 온톨로지 현장 검토(저장소 밖 보고서 — 3절 "사장님 확인 줄" · 7절 "기록을 다시 읽는 장치" · 맺는 차례 "다섯째, 사장님 카드를 다듬습니다") · 온톨로지 잇기 설계 글 `docs/specs/2026-11-26-brain-ontology-linking_SPEC.md` 8절(`:181` "사장님 하루 카드 시간 — 못 잼") · 카드 비평 `docs/plans/2026-11-26-brain-decide-card-review-findings.md` S8(`:64`) · 합치기 카드 설계 글 `docs/specs/2026-11-29-brain-merge-card_SPEC.md`(꼴 · 말투를 따름) · 원장 D313 · D314 · D316 · D317 · D199.

**승인됨(11-29 · 9절 질문은 모두 추천 답).** 단계마다 스테이징 → 사장님 말씀 → 운영. 연결 수명 설계 글(`docs/specs/2026-11-29-brain-link-lifespan_SPEC.md`)의 다시 보기 줄에 이미 든 연결은 11-13 다시 보기 표본에서 뺀다(같은 연결을 두 번 묻지 않는다).

## 0. 한 줄로

카드가 "누르기 쉬운 표"라서 사장님이 무엇을 보고 승인했는지, 얼마나 봤는지, 왜 아닌지를 하나도 모른다. 카드 상자는 그대로 두고 그 안에 **근거 한 줄 · 고를 곳 · 거절 까닭 한 줄**을 넣고, **보인 시간**을 제대로 잰다. 마이그레이션은 없다.

## 1. 문제

1. **⑥ 규칙 잇기는 표 한 장이라 한꺼번에 승인만 된다.** PC 에서 ⑥ 을 열면 카드가 아니라 체크 표가 나온다(`static/js/brain/ds/ds-inbox.js:165-169` → `ds-inbox-table.js:122-143`). 표에는 근거가 없고(규칙 이름 · 이을 곳 두 칸뿐 `:98-102`) **거절 단추가 아예 없다.** 그래서 "거절 0장"은 사장님이 고른 결과가 아니라 고를 길이 없던 결과다. 11-28 아침 되채우기 47장은 단추 두 번으로 들어갔다(2절).
2. **카드 하나에 걸린 시간을 못 잰다.** 뿌리 넷:
   - 한꺼번에 승인은 시간을 아예 안 보낸다 — 화면이 번호만 보냄(`ds-inbox-act.js:132` `{ ids: part }`), 액션 표에 시간 칸이 없음(`foms/services/brain/actions.py:149-151`), 서버가 `view_ms` 없이 부름(`foms/services/brain/decide.py:321-323`) → 감사 줄에 `ms` 가 없다(`decide.py:135-143` `_timing`).
   - 잰 값이 없을 때 화면이 "없음" 대신 **0 을 보낸다** — `static/js/brain/brain-review-view.js:115`(`Number(o.viewMs) || 0`) · `ds-inbox-act.js:142`(표에서 이름 고친 줄은 `viewMs: 0`) · 옛 ③ 화면(11-25 까지 · S8). 서버는 0 을 받고(`foms/services/brain/review_rules.py:83-88` `clamp_ms`), 결정 숫자는 0 을 "5초 안 누름"으로 센다(`foms/services/brain/metrics.py:59-60`).
   - 재는 값도 "이 카드를 본 시간"이 아니라 "목록을 다시 그린 뒤 지난 시간"이다. 시작 시각을 카드를 만들 때 찍고(`ds-inbox-card.js:113` · `ds-inbox-phone.js:88` · `ds-inbox-question.js:97`), 결정할 때마다 목록 전체를 다시 그린다(`ds-inbox-act.js:47` → `ds-inbox.js:218-228`). 화면에 카드가 셋 보이면 셋의 시계가 같이 간다.
   - ⑥ 표는 표 하나에 시계가 없다.
3. **거절 까닭이 칩 하나뿐이고 글이 없다.** 거절은 칩 하나 누르면 끝(`ds-inbox-card.js:57` "까닭 하나 누르면 끝"), 까닭은 코드 다섯뿐(`foms/services/brain/constants.py:198-199`). 보통 거절 까닭은 처음부터 지금까지 **한 번도 쓰이지 않았다**(2절). 밤 배우기는 거절된 짝을 다시 안 낼 뿐(`foms/services/cs_agent/handoff_learning_link.py:231-238` `asked_before`), 왜 틀렸는지는 모른다.
4. **연결 카드에 끝 지식이 안 보인다(PC ② 연결 카드).** 연결 제안의 바뀌는 칸은 비어 있고(운영 열린 연결 제안 13장 모두 `fields` 빈 칸), 머리는 시작 지식 이름만 그린다(`ds-inbox-kit.js:61-71`). '무엇에' 잇는지 카드 첫 화면에 없다(폰은 한 줄 요약에 나온다 — `ds-inbox-phone.js:42`).
5. **카드 차례가 '쓰임 × 위험'이 아니다.** 사람 카드 → AI 카드 쓰인 횟수 순이고(`foms/services/brain/inbox.py:462-465`), ⑥ 은 화면이 다시 이름 순으로 바꾼다(`ds-inbox-view.js:72-77`). 금액에 닿는 잇기와 낱말 잇기가 같은 줄에 섞인다.
6. **11-13 규칙 잇기는 사장님이 누르지 않았다.** 사장님 "니가 전체 켜고 진행해"(D199)에 따라 측정 계정이 승인했다. 사람이 읽은 표본이 없다.

바깥 연구(보고서 3절): AI 제안이 그동안 잘 맞았을수록 틀린 제안도 더 받아들인다. 경고가 많고 쓸모가 낮으면 46 ~ 96% 를 그냥 넘긴다. 그래서 승인율 100% · 시간 0초는 칭찬이 아니라 경고로 읽는다.

## 2. 지금 측정값 (운영 · 읽기 전용 · 2026-11-29 12:56 기준 30일)

어떻게 셌나: 읽기 전용 접속(`set_session(readonly=True)`)에서 SELECT 만 — `brain_changes`(상태 · 결정 동작 · 결정한 사람 번호 · 시각) · `security_logs`(동작 `BRAIN_APPLY` · `BRAIN_REJECT` 의 `detail` 안 `ms` · `bulk` · `action` 칸만) · `brain_links` · `brain_objects`(지금 판) · `cs_agent_turns`(가린 글 칸에 대상 이름이 있는지 참 · 거짓만) · `users`(측정 계정 번호 · 켜진 관리자 수). 묶음은 `inbox_bins.card_bin` 과 같은 규칙을 스크립트에 다시 써서 갈랐다. 글 · 이름 · 금액은 찍지 않았다(스크립트는 저장소 밖).

**결정 (사람이 누른 것)**

| 묶음 | 결정 수 | 어떻게 |
|---|---|---|
| ① 한글 이름 | 72 | 한꺼번에 71 · 한 장 1 |
| ② 새로 · 바뀌는 지식 | 541 | 한 장 531 · 고쳐서 10 |
| ③ 사장님이 정할 것 | 133 | 답(거절로 닫음) |
| ④ 같은 값 표시 | 6 | 한꺼번에 |
| ⑤ 계산기 제품 · 옵션 | 170 | 한꺼번에 |
| ⑥ 규칙 잇기 | 265 | 한꺼번에 261 · 한 장 4 |
| 합 | **1,187** | 승인 1,054 · 거절 133 |

- 누가: 측정 계정 626 · 관리자 계정(측정 계정 밖) 561. 같은 기간 사람 없이 바로 들어간 것 293(① 29 · ② 231 · ⑥ 33).
- **거절 133 은 모두 ③ 답**(회사 지식이 맞음 53 · 바깥 글이 맞음 50 · 둘 다 맞음 30). 보통 거절 까닭 다섯(숫자 틀림 · 한 손님 일 · 정책 아님 · 사진 필요 · 그 밖)은 **처음부터 0번**.

**결정 시간 (감사 줄 `ms`)**

| 길 | 줄 | 시간 있음 | 0 으로 찍힘 | 0 아닌 값 가운데 |
|---|---|---|---|---|
| 한꺼번에 승인 | 508 | **0** | — | — |
| 한 장 승인 | 536 | 449 | 157 | 관리자 292줄: 가운데 4.8초 · 아래 1/4 1.8초 · 위 1/4 10.6초 · 열에 아홉 22.4초 안 · **5초 안 52%** |
| ③ 답 | 133 | 133 | 117(모두 11-25 까지) | 11-27 뒤 16줄 모두 실제 값 · 가운데 32초 |
| 고쳐서 승인 | 10 | 10 | 0 | 가운데 77.5초 |
| 아직 맞음 | 81 | 81 | 0 | 가운데 0.5초 |

- 0 으로 찍힌 한 장 승인 157줄은 관리자 54 · 측정 계정 103 — 모두 사람이 올린 제안(고칠 말 · 은퇴 · 되돌리기)을 곧바로 넣은 뒤 승인(옛 ③ 세 번 부르기 · 측정 계정 스크립트)이다. 사람이 카드를 본 시간이 아니다.
- 관리자 계정의 0 아닌 한 장 승인 292줄은 거의 모두 11-06 하루(사진 다시 배우기 145 · 옮기기 113)다.
- 관리자 계정이 잇달아 누른 사이 560번: 1초 안 142 · 1 ~ 5초 145 · 5 ~ 30초 160 · 30초 ~ 2분 75 · 2 ~ 10분 17 · 10분 넘음 21(절반이 5초 안). 측정 계정 625번 가운데 1초 안 507.
- 11-27 뒤 관리자 계정의 결정은 ③ 16(시간 있음)과 ⑥ 47(시간 없음)뿐이다.

**⑥ 되채우기 (11-27 ~ 11-28 · D314 · D316)**

- 90장 = 바로 30 + 카드 60. 카드 60 → 승인 47(관리자 계정 · 한꺼번에 승인 · 결정 시각이 서로 다른 초 **2개**) · 열림 13(밤 배우기 9 · 옮기기 묶음 4, 그 가운데 하우드 2) · 거절 0. 47장의 시간 칸 0.
- 종류: 적용 46 · 자세히 풂 18 · 씀 17 · 공정 단계 9.
- 승인 47 가운데 시작 지식 글에 대상 이름이 글자 그대로 있는 것 16 · 상담 근거가 있는 것 26(그 상담 글에 대상 이름이 있는 것 4) · 다른 선택지(같은 글에 이름이 나오는 다른 허용 끝)가 있는 것 10.

**11-13 측정 계정이 승인한 규칙 잇기 (D199)**

- ⑥ 적용 **171** + 공정 단계 43 = 214. **214 모두 지금도 살아 있다.** 같은 날 ⑤ 값 잇기 85 도 측정 계정.
- 적용 171 의 짝: 가격 규칙 → 옵션 101 · 가격 규칙 → 제품 라인 26 · 정책 → 제품 라인 20 · 정책 → 옵션 13 · 규격 → 제품 라인 8 · 규격 → 옵션 3. 공정 단계 43: 정책 31 · 사실 9 · 상용구 3. 시작 지식 122개(지금 살아 있음 118).
- 시작 지식 글에 대상 이름이 있음: 적용 **46/171(27%)** · 공정 단계 20/43. 상담 근거: 0/214(모두 지식 문서에서 옮긴 것). 다른 선택지 있음: 적용 39/171 · 공정 단계 23/43.

**지금 열린 카드**: ⑥ 13 · ② 14 · ① 3 · ③ 2. 열린 ⑥ 13장: 상담 글에 대상 이름 4 · 지식 글에 대상 이름 8 · 다른 선택지 3.
**쓰인 횟수가 0 보다 큰 살아 있는 지식**: 168/558(D304 고침 뒤 쌓이는 중).

## 3. 고칠 것 (단계별 — 단계마다 스테이징 → 사장님 말씀 → 운영)

### 1단계 — 재기 먼저 (시간 · 거절 까닭 글)

1. **보인 시간 시계** — 새 작은 파일 `static/js/brain/ds/ds-inbox-clock.js`(70줄 안팎, `FOMS_DS_INBOX_CLOCK = { watch(node, id), ms(id) }`).
   - 카드가 화면에 반 넘게 보이고 창이 앞에 있을 때만 센다(IntersectionObserver · `visibilitychange`). 카드가 화면보다 크면 '화면 반을 덮음'도 보임으로 친다.
   - 여러 장이 보이면 **가장 많이 보이는 한 장에만** 센다(합이 실제로 본 시간과 같게).
   - 제안 번호로 기억한다 — 결정 뒤 목록을 다시 그려도 그 카드의 시계는 이어 간다. IntersectionObserver 가 없으면 처음 그린 때부터 잰다.
   - 카드 · ③ 질문 카드 · 폰 카드 · 표가 모두 이 시계를 쓴다(`data-shown-at` 은 뺀다).
2. **잰 값이 없으면 보내지 않는다** — `brain-review-view.js:115` 는 값이 있을 때만 `view_ms` 를 싣는다. `ds-inbox-act.js:142` 의 `viewMs: 0` 은 시계 값으로. 서버는 0 을 '잼 없음'으로 본다(`clamp_ms` 1 ~ 하루). 결정 숫자는 옛 0 줄도 '잼 없음'으로 센다.
3. **한꺼번에 승인도 표 시간을 보낸다** — `bulk_apply` 본문에 `view_ms`(표가 보인 시간). 서버는 줄마다 `ms_share` = 표 시간 ÷ 줄 수, `bulk` 1 을 감사 줄에 남긴다(한 장 시간과 따로 센다).
4. **감사 줄에 묶음 코드** — `_timing` 이 `bin`(① ~ ⑥ 코드)과 `pick`(아래 2단계)을 싣는다. 숫자 · 코드만, 글 없음(지금 규칙 그대로).
5. **거절 까닭 한 줄** — 거절 칸(카드 · 폰 펼침)에 한 줄 글 칸을 더한다.
   - ② 같은 내용 카드: 있는 까닭 칩을 '하나 고르기'로 바꾸고(누르면 눌림 표시만, 바로 안 보냄) 그 아래 한 줄 글 칸 + [거절 보내기]. 칩을 고르고 글을 2자 넘게 적어야 단추가 켜진다.
   - 연결 카드: 까닭 칩이 맞지 않는다(숫자 · 사진 · 한 손님 일은 연결 까닭이 아니다) — 칩 줄은 숨기고 한 줄 글 칸만. 코드는 `other`.
   - 서버: `reject` 액션에 `note`(한 줄 · 2 ~ 80자 · 줄바꿈 없음 · 가림 · 한자 관문 `text_gates`). **비워도 받는다** — 새 화면 스위치 밖 사람이 쓰는 옛 화면(`templates/brain/index.html` · `brain-inbox.js:238`)이 막히지 않게. 운영 스위치 `FOMS_GRAFT_BRAIN_UI` 는 켜짐 · 사람 목록(코호트)이다.
   - 글은 `brain_changes.gates.decision.note` 에 남긴다(5절). '방금 정한 것 되돌리기'(`decide.py:257-286`)가 다시 열면 같이 뺀다(③ 답 `drop_answer` 와 같은 꼴).
6. **결정 숫자를 묶음마다** — `metrics.py` 에 묶음마다 결정 수 · 승인 · 다른 곳 · 둘 다 · 거절 · 까닭 글 있는 거절 · 시간 있는 비율 · 가운데 시간 · 5초 안 비율. 측정 계정 결정은 뺀다(사용자 이름 `claude_master` 를 한 번 찾아 그 번호 줄을 뺌 — 사람마다 묶는 것은 지금처럼 안 한다).

### 2단계 — 연결 카드 (⑥ 한 장씩 · 근거 한 줄 · 고를 곳 · 차례)

1. **⑥ 을 한 장씩** — `inbox_bins.py:43` `ADMIN_WIDE_BINS` 에서 ⑥ 을 뺀다(9절 질문 1). 그러면 `ds-inbox.js:165` 이 ⑥ 을 표가 아니라 카드(`ds-inbox-card.js`)로 그린다. `bulk_apply` 는 ⑥ 연결 · 다시 보기 카드가 섞이면 통째 거절한다(합치기 카드와 같은 막기 `decide.py:305-306`). 화면 '등급 A 모두 승인'에서도 뺀다(`ds-inbox-view.js:165-172`). ①④⑤ 는 표 그대로.
2. **근거 한 줄** — 새 `foms/services/brain/card_evidence.py`(200줄 안). 카드 모두에 대해 한 번에 읽는다(카드마다 따로 읽지 않음). 고르는 차례:
   - ㉮ **상담 글** — 제안 근거 `case:<번호>` 의 가린 직원 답(`cs_agent_turns.staff_reply_masked`) · 가린 손님 말(`masked_question`)에서 대상 이름(이름 · 한글 이름 · 다른 이름, 띄어쓰기 뺀 꼴 `labels.norm`)이 든 문장 하나. 연결이 아닌 ② 카드는 제안 글과 낱말이 가장 많이 겹치는 문장.
   - ㉯ **지식 글** — 시작 지식 글에서 대상 이름이 든 문장 하나.
   - ㉰ 둘 다 없으면 "지식 글에 「끝 이름」 이름은 없어요." 한 줄(이름 없는 잇기가 더 위험하다는 표시 — 11-13 적용 171 가운데 125).
   - 80자에서 자르고 이름 앞뒤를 남긴다. 보이기 직전에 가림 · 한자 관문을 한 번 더 — 걸리면 줄을 안 보인다.
3. **고를 곳** — 같은 파일 `link_choices`. 시작 지식 글에 이름이 나오는 다른 살아 있는 지식 가운데: 허용 짝(`link_allowed` · `NARROW_ENDS`) · 같은 브랜드나 공통 · 아직 안 이어짐 · 같은 짝 열린 제안 없음 · 은퇴 아님. 많아야 둘(이름이 하나만 가리키는 것 먼저 → 긴 이름 먼저). 승인할 때 같은 함수로 다시 세어, 화면이 보낸 키가 그 안에 있어야 받는다(합치기 `plan_moves` 와 같은 생각).
4. **고르기 한 번에 저장** — 새 액션 `link_pick`(새 `foms/services/brain/link_pick.py` · 180줄 안 · `POST /api/brain/proposals/<번호>/pick`). 권한은 승인과 같다(⑥ 은 사장님만). 한 저장점 안에서:
   - `this` — 지금 제안 승인(`apply_decision` 그대로).
   - `other` — 고른 끝으로 사람 연결 제안을 만들어 곧바로 넣고, 처음 제안은 거절로 닫는다(코드 `other` · 결정 동작 `link_pick_other` · `gates.decision = {pick, to, note}`). 처음 짝은 밤 배우기가 다시 안 낸다(`asked_before` 가 거절을 본다).
   - `both` — 처음 제안 승인 + 고른 끝 연결도 넣는다. '언제 어느 쪽인지' 한 줄은 비워도 되고, 적으면 두 연결의 실음 칸 `when` 에 남는다(9절 질문 4).
   - 하나라도 막히면 모두 되돌린다. 연결 카드는 등급 B 확인 칸을 그리지 않는다 — 끝 이름이 적힌 단추를 누르는 것이 확인이다(지금은 바뀌는 칸이 비어 확인할 글이 없다). ⑥ 이 넓은 묶음에서 빠지면 `change_view` 의 `confirm`(`inbox.py:397-398`)이 빈 확인 칸을 만들게 되므로, 연결 동작이면 `confirm` 을 비우고 `link_pick` 이 확인 값을 서버에서 채운다(한꺼번에 승인 ① · ④ 와 같은 꼴 `decide.py:317-320`).
   - '방금 정한 것' 줄: `other` 를 누른 뒤에도 [되돌리기]가 뜬다 — 처음 제안을 다시 열고 새로 넣은 연결을 뺀다(③ `undo_edit` 와 같은 꼴, 본문 `undo_link`).
5. **차례 = 쓰임 × 위험** — 새 `foms/services/brain/card_rank.py`(60줄 안). `inbox.py:462-465` `_card_order` 는 이 함수를 부르기만(줄 수 늘리지 않음). `shown_ai_ids`(`inbox.py:137-150`)도 같은 값으로 고른다.
   - 차례 값 = (1 + 쓰인 횟수) × 위험. 쓰인 횟수는 카드의 지식(연결은 시작 지식) — 지금 카드 재료 `usage_count` 그대로.
   - 위험 3: 가격 규칙 · 사장님 결정 · 상용구 · 연결 `value_from` · `quantity_from` · `excludes` · `requires`. 위험 2: 정책 · 규격 · 제작 조건 · 도면 규칙. 위험 1: 그 밖. 연결은 (연결 종류 · 시작 유형 · 끝 유형) 가운데 큰 값.
   - 사람이 올린 카드는 지금처럼 먼저(기다리는 사람이 있다). 같은 값이면 오래된 것 먼저. 화면에는 값을 안 보인다.
   - `ds-inbox-view.js:72-77` 의 ⑥ 이름 순 바꾸기를 지운다(서버 차례 그대로).
6. **하루 장 수** — 화면은 자르지 않는다. 카드를 만드는 스크립트(되채우기 · 3단계 다시 보기)가 하루 상한만큼, 같은 차례 값으로 골라 올린다(9절 질문 2).

### 3단계 — 11-13 연결 다시 보기 표본

1. **관리자 스크립트** `scripts/maintenance/brain_link_recheck.py`(`brain_merge_cards.py` 와 같은 꼴 — 기본 미리 돌려 보기 · 수만 냄 · `--apply` · 운영은 `--i-have-owner-approval` · `--max-per-day`).
2. **고르는 법**: 측정 계정이 11-13(한국 날)에 승인했고 지금 살아 있는 ⑥ 연결(적용 171 · 공정 단계 43). 라홈 · 공통만(하우드 멈춤 — D317). 기본 30장 = 시작 글에 대상 이름이 **없는** 것 20 + 있는 것 10, 그 안에서 짝(가격 규칙 → 옵션 · → 제품 라인 · 정책 · 규격 · 공정 단계)마다 고르게. 씨앗 값을 고정해 다시 돌려도 같은 표본. 한 짝 묶음에서 틀림이 둘 넘으면 그 묶음 나머지를 다음 날부터 하루 상한 안에서 차례로 올린다(9절 질문 5).
3. **카드 꼴**: 그 연결의 빼기 제안 한 줄(`op = link_remove` · `action = "link_recheck"` · 만든 이 `agent:brain_recheck` · 근거 `recheck_of:<그때 제안 번호>`). 주 상한 · 4주 닫힘 밖(`UNCAPPED_AI_ACTIONS` 에 더함). 묶음 ⑥ · 사장님만 · 한꺼번에 안 됨 · 폰 승인 안 됨.
4. **단추** — 같은 `link_pick` 액션:
   - `keep` "맞아요 — 그대로 둬요": 연결은 그대로. 카드는 거절이 아니라 `expired` · 결정 동작 `recheck_keep` · 결정한 사람 = 사장님으로 닫는다(거절로 닫으면 나중에 사람이 이 연결을 빼려 할 때 '같은 제안이 거절됨'에 막힌다 — `proposals.py:140-151`).
   - `drop` "틀려요 — 빼기": 까닭 한 줄을 **꼭** 받고 빼기 제안을 넣는다. 밤 배우기가 같은 짝을 다시 안 내게 `asked_before` 가 '다시 보기로 뺀 짝'도 거절로 본다(`handoff_learning_link.py:231-238` 두 줄).
   - `other` "「끝」으로 옮기기": 빼기 + 고른 끝으로 새 연결.
5. 재는 것: 표본 30장의 맞음 · 틀림 · 옮김 수와 윌슨 아래 끝(30 가운데 0 틀림이면 약 89% — 보고서 3절). 원장에 한 줄.

### 4단계 — 거절 까닭을 밤 배우기 재료로 · 어림 분을 잰 값으로

1. 새 `foms/services/brain/reject_notes.py`(80줄 안) `notes_about(session, keys)` — 사람이 적은 거절 · 빼기 까닭 가운데 시작 · 끝 · 항목 키가 `keys` 안인 것, 새 것부터 열 줄. 글은 저장할 때 관문을 지난 것만.
2. 밤 이어 붙이기 부르기(`handoff_learning_link_prompt.py:136-145`)의 꼬리(캐시 앞부분 밖)에 머리 "[사장님이 거절한 잇기와 까닭](같은 짝은 내지 않는다 · 비슷한 짝은 까닭을 보고 고른다)" + 그 밤 이을 지식에 닿는 줄. 놓을 자리 판정자(`handoff_learning_place.py:166-182` `decided_lines`)에도 그 후보에 닿는 고침 거절 까닭을 붙인다(`MAX_DECIDED` 안에서).
3. 밤 로그 한 줄에 `refused_lines=n`(실렸는지 센다).
4. 묶음 줄 '약 n분'(`ds-inbox-view.js:14-27` 고정 초 — ⑥ 5초)은 30일 시간이 열 줄 넘게 쌓인 묶음부터 잰 가운데 값으로(`inbox()` 응답에 `est_secs` 한 칸). 2단계에서 ⑥ 고정 초는 25초(② 와 같게)로.

**줄 상한**(파이썬 500 · JS 300 — `tests/harness/test_file_size_ratchet.py:214`): `inbox.py` 486(+3 안 — 재료는 새 파일) · `apply.py` 469(손대지 않음 — 거절 글은 `decide.py` 가 씀) · `decide.py` 327 · `actions.py` 313 · `handoff_learning_link.py` 472(+2) · `ds-inbox.js` 297(손대지 않음 — 시계 · 고르기는 새 파일과 `ds-inbox-act.js` 167) · `ds-inbox-view.js` 279(지우는 줄이 더 많다) · `ds-inbox-card.js` 154 · `ds-inbox-phone.js` 203. 새 JS 둘(`ds-inbox-clock.js` 70 · `ds-inbox-linkpick.js` 120 안).

## 4. 안 할 것

- **자동 승인 · 한꺼번에 승인을 늘리지 않는다.** 연결 카드 · 다시 보기 카드 · 합치기 카드는 폰에서 승인하지 않는다(지금 규칙 `review_rules.py:66-68` 그대로). 폰에서는 보고 거절만.
- 새 칩 · 꾸밈 꼬리표 · 요약 상자 · 그림을 만들지 않는다. 카드에 시계 · 차례 값 · 확신 같은 기계 말을 보이지 않는다.
- ② 같은 내용 카드에 '다른 자리' 선택지(새 지식 대신 ○○ 지식에 덧붙이기)를 만들지 않는다 — 합치기 · 놓을 자리 일이 먼저다.
- 조건을 셈하지 않는다. '둘 다'의 한 줄은 사람 · 판정자가 읽는 글일 뿐이다 — 셈하는 규칙 표는 보고서 '셋째' 일이다.
- ③ 질문 카드는 바꾸지 않는다(11-27 뒤 시간이 제대로 잰다). 거절 칩 코드도 새로 안 만든다.
- 사람마다 숫자를 묶지 않는다(측정 계정만 뺀다).
- 멈춘 되채우기 169장은 올리지 않는다(D317 '중복 먼저 합치고 그 뒤').
- 하우드 쪽 지식에 다시 보기 카드를 만들지 않는다.
- DB 칸 · 표 · 마이그레이션을 만들지 않는다.

## 5. 데이터 모양 — 마이그레이션 없음

**거절 · 고르기 글 = `brain_changes.gates` 안 칸 하나 `decision`**(JSONB · SQLite 는 JSON — 지금 칸):

```json
{"decision": {"pick": "reject | other | both | keep | drop", "note": "이 규칙은 여닫이에만 걸려요", "to": "lahom/option-예시", "when": "천장이 높을 때"}}
```

- 닫힌 줄에만 쓴다(거절 · 고르기 · 다시 보기 결정). `note` · `when` 은 한 줄 2 ~ 80자 · 가림 · 한자 관문을 지난 것만. 글은 사람이 적은 것뿐이다.
- 다른 곳이 아닌 까닭:
  - `fields` — 같은 제안 다시 막기(`proposals.py:140-151`)가 거절 줄의 `fields` '후' 값을 견준다. 글을 넣으면 그 견주기가 어긋나 거절한 안이 다시 온다.
  - `evidence` — 근거 번호 목록이고 근거 관문(서로 다른 사람 둘)이 센다.
  - `reason` — 제안한 쪽의 글이다.
  - `security_logs.detail` — 감사 줄은 숫자 · 코드만 둔다(`metrics.py:3-9` · `decide.py:11`). 회사 전체 보안 기록 표라 글을 두지 않는다.
  - 새 칸 — 글 한 줄 하나 때문에 서비스 넷 배포 마이그레이션은 무겁다. 찾기는 JSON 경로로 된다(`inbox.py:101` 이 이미 `fields[(...)]` 로 읽는다).
- `gates` 를 읽는 곳은 모두 이 칸을 모른 척한다: 카드는 관문 이름 표에 있는 이름만 싣고(`inbox.py:385-394`), 옮기기 검사는 값이 `"fail"` 인지만 보며(`doc_import.py:275` — 객체는 같을 수 없다), 고쳐 넣기는 열린 제안만 합친다(`decide.py:173`). 시험이 이것을 지킨다(7절).

**감사 줄 `detail`**(지금 꼴에 칸만 더함 · 숫자 · 코드): `ms`(1 이상 · 잰 때만) · `ms_share`(한꺼번에 승인) · `bin`(묶음 코드) · `pick`(코드) · `noted`(1 = 까닭 글 있음).

**연결 실음 칸 `when`**: '둘 다' 고르기에 적은 한 줄만(연결 실음 칸은 사본 연결 말고는 칸이 열려 있다 — `gates.py:227-245`).

**이름 목록에 더하는 것(코드 상수 · DB 제약 없음)**: 액션 `link_pick` · 만든 이름 `link_recheck`(`brain_01` "검사 제약은 걸지 않는다") · 결정 동작 `link_pick_other` · `recheck_keep` · 에이전트 화면 이름 `brain_recheck` → "다시 보기(표본)". 거절 코드는 그대로.

**API 꼴**

| 경로 | 본문 | 답 |
|---|---|---|
| `GET /api/brain/inbox` | — | 카드 `main` 에 `proof: {from: "case" \| "item" \| "none", text}` · `choices: [{key, label, type}]`(연결만 · 둘까지) · `recheck: {approved_on}`(다시 보기만) · 응답에 `est_secs`(4단계) |
| `POST …/proposals/<번호>/reject` | `{code, note?, view_ms?}` | 지금과 같음 |
| `POST …/proposals/<번호>/pick` | `{pick, to?, when?, note?, base_version, view_ms?}` | `{change_id, pick, added?}` |
| `POST …/proposals/bulk-apply` | `{ids, view_ms?}` | 지금과 같음 |
| `POST …/proposals/<번호>/reopen` | `{undo_edit?, undo_link?}` | 지금과 같음 |

## 6. 화면 — 있는 카드 상자 안만

그림(저장소 밖 · 지어낸 가구 보기 · 손님 · 금액 없음): `C:\Users\USER\AppData\Local\Temp\claude\6e1e1701781f52ad\72115c98-d544-4383-b3f9-f740d10eabfc\scratchpad\card_polish\card_pc.png`(PC 1280 · 왼쪽 지금 / 오른쪽 바꾼 뒤) · `card_phone.png`(폰 390 · 위 지금 / 아래 바꾼 뒤) · 원본 `mock.html`(실제 `foms-ds.css` · `brain-ds-shell.css` · `brain-ds-inbox.css` 사본을 씀).

**PC 연결 카드**(⑥ 을 열면 — ② 카드와 같은 상자 `ds-inbox-card.js:140-151`, 위에서 아래로):

| 줄 | 지금 | 바꾼 뒤 |
|---|---|---|
| 머리 | 유형 · 시작 지식 이름 · AI 제안 | 그대로 |
| 승인의 뜻 | "규칙과 제품 · 옵션을 잇기만 해요. 글 · 금액은 그대로예요." | 그대로 |
| 물음 | (없음 — 표 줄 하나) | "「높이 추가비」를 어디에 이을까요?"(③ 카드 "어느 쪽이 맞아요?"와 같은 꼴) |
| 이유 | (표에는 없음) | 있는 이유 줄 그대로 — 앞 "밤 배우기 이어 붙이기 —" 기계 머리는 뺀다(`ds-inbox-kit.js:113-116`) |
| 근거 한 줄 | (없음) | "상담 글 · 「…」" / "지식 글 · 「…」" / "지식 글에 「…」 이름은 없어요." — 이유 줄과 같은 꼴(굵은 머리 + 글, 바탕 글자 크기) |
| 자세히 보기 | (없음) | 있는 서랍 그대로 |
| 단추 | 표 아래 [체크한 줄 승인] | [「슬라이딩 붙박이장」에 잇기](승인) · [「여닫이 붙박이장」에 잇기] · [둘 다 잇기](선택지 있을 때만) · [거절] · [나중에] |
| 거절 칸 | (없음) | "왜 아닌지 한 줄로 적어 주세요 — AI 가 다음 밤에 읽어요" + 한 줄 칸 + [거절 보내기] |

- 다시 보기 카드: 승인의 뜻 자리에 "11월 13일 Claude 가 대신 승인한 연결이에요. 맞는지 한 번 봐 주세요." · 물음 "「높이 추가비」가 「여닫이 붙박이장」에 걸리는 게 맞아요?" · 단추 [맞아요 — 그대로 둬요] · [「…」로 옮기기] · [틀려요 — 빼기](누르면 거절 칸과 같은 한 줄 칸) · [나중에].
- ② 같은 내용 카드: 근거 한 줄(상담 글)을 이유 줄 아래에. 거절 칸은 칩 하나 고르기 + 한 줄 칸 + [거절 보내기].
- 폰: 연결 · 다시 보기 카드는 지금처럼 'PC 에서 볼 것'에 접힌다. 펼침 칸(`ds-inbox-phone.js:64-82`)에 근거 한 줄과 한 줄 거절 칸. 누르는 것 44px 이상(틀 CSS 그대로).
- 글자 · 단추 크기는 줄이지 않는다(PC 80% 배율). 새 꼬리표 · 색 없음. 인라인 스타일 없음 — 새 규칙 셋(거절 줄 배치 · 고른 칩 눌림 표시 · 단추 줄 줄바꿈)은 `static/css/contexts/brain/ds/brain-ds-inbox.css` 에(새 화면은 `erp-pro.css` 를 싣지 않는다 — `templates/brain/ds/layout.html:6-8`). 같은 말은 한 번 — 단추에 끝 이름이 있으니 카드 위에 '이을 곳' 줄을 따로 두지 않는다.
- 글은 모두 `textContent` · 요청은 `brain-dom.js` 한 곳(try/catch · `data.success`).

## 7. 시험 계획 (새 파일 — 합성 지식 · 합성 상담 글만)

`tests/domains/test_brain_card_time.py`
- `test_bulk_apply_records_table_time_share` · `test_bulk_apply_without_time_writes_no_ms`
- `test_zero_ms_counts_as_not_measured` · `test_timing_detail_has_bin_and_pick_codes`
- `test_metrics_by_bin_counts_median_fast_share` · `test_metrics_skip_measure_account`

`tests/domains/test_brain_reject_note.py`
- `test_reject_note_saved_in_gates_decision` · `test_reject_note_mask_and_hanja_gate` · `test_reject_note_one_line_2_to_80`
- `test_reject_without_note_still_accepted` · `test_reopen_drops_decision_note`
- `test_rejected_before_still_blocks_same_proposal_with_note` · `test_gates_readers_ignore_decision_key`(카드 관문 줄 · 옮기기 `fail` 검사)

`tests/domains/test_brain_link_pick.py`
- `test_pick_this_applies_original` · `test_pick_other_closes_original_adds_chosen` · `test_pick_both_adds_two_links_with_when`
- `test_pick_other_key_must_be_server_choice` · `test_pick_conflict_rolls_back_everything` · `test_pick_permission_admin_only_for_rules_bin`
- `test_rules_bin_not_in_admin_wide_bins` · `test_bulk_apply_refuses_rule_link_and_recheck_cards` · `test_link_card_has_no_grade_b_confirm`
- `test_reopen_undo_link_removes_added_link` · `test_night_step_does_not_repropose_picked_away_pair`

`tests/domains/test_brain_card_evidence.py`
- `test_proof_prefers_masked_case_sentence_naming_target` · `test_proof_falls_back_to_source_sentence` · `test_proof_says_name_missing`
- `test_proof_hidden_when_gate_fails` · `test_proof_cut_to_80_keeps_name` · `test_choices_allowed_pairs_same_brand_max_two`
- `test_choices_skip_linked_retired_open` · `test_inbox_evidence_batch_query_count`(카드 수와 상관없이 질의 수 고정)

`tests/domains/test_brain_card_rank.py`
- `test_rank_is_usage_plus_one_times_risk` · `test_people_cards_first` · `test_money_links_before_word_links` · `test_shown_ai_ids_use_same_rank`

`tests/domains/test_brain_link_recheck.py`
- `test_recheck_sample_seeded_and_stratified` · `test_recheck_dry_run_writes_nothing_counts_only` · `test_recheck_blocks_production_without_flag`
- `test_recheck_keep_closes_as_expired_not_rejected` · `test_recheck_drop_needs_note_and_removes_link` · `test_recheck_drop_blocks_night_reproposal`
- `test_recheck_cards_admin_only_not_bulk_not_phone` · `test_recheck_daily_cap` · `test_recheck_skips_haud`

`tests/domains/test_brain_reject_notes_learning.py`
- `test_link_prompt_tail_has_refused_lines` · `test_refused_lines_not_in_cached_prefix` · `test_place_judge_gets_item_reject_notes` · `test_night_log_counts_refused_lines`

`tests/domains/test_brain_card_polish_js.py`(node)
- `test_clock_counts_visible_time_only` · `test_clock_one_card_at_a_time` · `test_clock_survives_rerender_by_change_id`
- `test_apply_body_omits_missing_ms` · `test_link_card_buttons_name_targets` · `test_reject_send_needs_line`
- `test_rules_bin_keeps_server_order` · `test_textcontent_only_no_inline_style` · `test_new_files_under_300_lines`

고칠 시험: `test_brain_inbox_bins.py`(⑥ 넓은 묶음 밖) · `test_brain_review_js.py`(본문 시간) · `test_brain_ds_inbox_js.py`(⑥ 표 → 카드 · 어림 초) · `test_brain_merge.py`(한꺼번에 막기 목록).

검증 명령: `python -m pytest tests/domains/test_brain_card_time.py tests/domains/test_brain_reject_note.py tests/domains/test_brain_link_pick.py tests/domains/test_brain_card_evidence.py tests/domains/test_brain_card_rank.py tests/domains/test_brain_link_recheck.py tests/domains/test_brain_reject_notes_learning.py tests/domains/test_brain_card_polish_js.py tests/domains/test_brain_inbox_bins.py tests/domains/test_brain_review.py tests/domains/test_brain_review_js.py tests/domains/test_brain_ds_inbox_js.py tests/domains/test_brain_merge.py tests/domains/test_brain_reopen.py -q` → `python -c "import app; print('APP_OK')"` → push 전 `scripts/ops/pre_push_smoke.ps1` 한 번. 스테이징 실화면(Playwright · `service_workers='block'`): ⑥ 카드 한 장 고르기 → 감사 줄에 `ms` · `bin` · `pick` 있음 · 거절 한 줄이 `gates.decision.note` 에 남음.

## 8. 되돌리기

- 단계마다 커밋 하나 이상 — 되돌리기는 `git revert`. DB 모양은 안 바뀌어 되돌릴 마이그레이션이 없다.
- 남는 자료는 해가 없다: `gates.decision` · 감사 줄 새 칸은 옛 코드가 읽지 않는다. 연결 `when` 은 연결에 그대로 붙어 있을 뿐이다.
- ⑥ 을 표로 되돌리기 = `ADMIN_WIDE_BINS` 에 ⑥ 한 줄 다시.
- 다시 보기 카드: 열린 카드는 스크립트 `--withdraw` 로 닫는다(지금 '기간 끝남 · withdraw' 꼴). 사장님이 뺀 연결은 판 되돌리기(`rollback.py`) 또는 같은 짝 사람 제안으로 다시 넣는다.
- 시계가 잘못 돌면 `ms` 가 비어 들어갈 뿐이다(결정은 그대로 되고, 숫자에 '잰 비율'로 드러난다).

## 9. 열린 질문 (사장님께 — 추천 답 붙임)

1. **⑥ 규칙 잇기를 표(한꺼번에)에서 한 장씩 카드로 바꿀까요?** — 추천: **한 장씩.** 47장이 단추 두 번으로 들어갔고 표에는 거절 길도 시간도 없어요. 대신 하루 장 수를 막아 부담을 줄여요(질문 2). (표를 두시면: 줄마다 근거 한 줄 · [거절] 칸을 넣고, 시간은 표 시간 ÷ 줄 수로만 재요.)
2. **스크립트가 하루에 몇 장까지 올릴까요?** — 추천: **20장**(다시 보기 10 + 되채우기 · 밤 10). 지금 잰 한 장 가운데 값으로 어림 10분 안.
3. **거절할 때 까닭 한 줄을 꼭 적게 할까요?** — 추천: **새 화면에서는 꼭**(2자 넘게). 서버는 옛 화면 때문에 비워도 받고, '까닭 글 있는 거절 비율'을 잰다.
4. **'둘 다 잇기'의 조건 한 줄을 연결에 남길까요?** — 추천: **남긴다, 비워도 됨.** 화면은 이 카드에서만 보이고 밤 판정자가 읽어요. 나중에 규칙 표로 옮길 때 재료가 돼요.
5. **11-13 연결 다시 보기 표본은 몇 장?** — 추천: **30장**(글에 이름이 없는 것 20 · 있는 것 10, 짝마다 고르게). 한 짝 묶음에서 틀린 것이 둘 넘으면 그 묶음 나머지도 하루 상한 안에서 차례로.
6. **'맞아요'로 확인한 연결의 승인한 사람을 사장님으로 바꿀까요?** — 추천: **안 바꾼다.** 바꾸려면 연결 새 판을 써야 하고, 그러면 같은 지식의 다른 열린 카드가 '지식이 바뀌었어요'에 걸려요. 다시 보기 카드에 사장님 확인이 남는 것으로 충분해요.
7. **측정 계정이 누른 결정을 숫자에서 뺄까요?** — 추천: **뺀다**(사람이 누른 것만 승인율 · 시간으로 센다).
8. **상담 글 한 줄을 상담팀장(층 승인자)에게도 보일까요?** — 추천: **보인다.** 그 카드를 정할 수 있는 사람이고 이미 가린 글이에요. ⑥ 은 사장님만이라 실제로는 ② 상담 층 카드뿐이에요.
9. **열린 ⑥ 13장 가운데 하우드 2장은?** — 추천: **그대로 둔다**(하우드는 멈춤 — 다시 켤 때 정해요).

## 10. 확인 못 한 것

- 사장님 계정과 다른 관리자 계정을 숫자로 가르지 않았다(사람마다 묶지 않는 규칙) — '관리자 계정'은 측정 계정 밖 관리자 모두다.
- 상담 글 한 줄이 가린 뒤에도 뜻이 남는지(가림 표시가 많은 문장) — 표본 4장만 이름이 있어 읽어 보지 않았다(글을 찍지 않음).
- 다른 선택지 셈은 스크립트 어림이다(허용 짝을 '제품 라인 · 옵션 / 공정 단계 / 용어'로 줄여 셈) — 코드의 허용 짝 표로 다시 세면 조금 다를 수 있다.
- 폰에서 IntersectionObserver 가 화면 크기(70 ~ 130%) 배율 아래 반 넘게 보임을 맞게 재는지 — 스테이징 실기기로 본다.
- 옛 화면(스위치 코호트 밖)을 실제로 누가 쓰는지 — 운영 스위치 값은 '켜짐 · 사람 목록'까지만 봤다.
