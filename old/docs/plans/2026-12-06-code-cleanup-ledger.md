# 코드 정리 — 원장 (2026-12-06)

## 지금 상태 (이 절만 읽으면 이어받을 수 있다)

- **12-08(가장 새 줄)**: 사장님 "2,3,4진행" + 답 셋("하기" · "두 군데만 합치기" · "안전한 토막만, 일곱 개" — 출고 화면 · 주문 저장 · 도면 작업실 상세는 뺌). 커밋 `2b2703680`(log_access → record_security_log 한 번 부르기 · 보안 승인 소비/sha256_file 을 `ops_approval_consume` 한 벌로 · edit_order 463 → 172줄) · `da74dd43f`(field_update 643 → 487 · 주문 현황판 484 → 396 · 실측 현황판 457 → 380). 둘 다 검토 "그대로 올려도 됨"(달라지는 것은 로그 이름 두 군데뿐). 셋째 차례(도면 작업실 현황판 547 → 205 · 퀘스트 승인 446 → 323 · 도면 전달 420 → 378)도 검토 "그대로 올려도 됨" → 커밋 `9bd814528`, 셋 다 deploy 에 올림(smoke 통과 · 스테이징 배포 일치 · PostgreSQL Lane 초록). FOMS CI 는 다른 창 커밋 db39aea52 의 안 쓰는 import(`tests/domains/test_ai_staff_eval_cases.py`) 때문에 ruff 에서 빨간불 → 그 한 줄을 지워 다시 올림. 스테이징 실화면 확인(주문 현황판 정렬 · 거르기 20가지 · 실측 현황판 · 도면 작업실 현황판 7가지 · 주문 고치기 GET 모두 200 · JS 오류 0; 저장 · 승인 · 전달은 안 누름). 사장님 "운영에 올리기" · "건너뛰고 올리기" → 운영 PR #1055 머지(07613e6f · 운영 배포 SUCCESS 확인, 원장 문서만 부딪혀 문서는 빼고 올림, PR CI 전부 초록). 덤으로 본 것: `/erp/dashboard?order=<숫자 아님>` 은 원래부터 500(`int(request.args.get(...))`) → 사장님 "옛 흠 하나 고치고 마치기" → 336fe82fe 로 고쳐 deploy 에 올림(CI 초록 · 스테이징에서 그 주소 200 확인, 운영 승격은 말씀하실 때만). `_canonical` · `build_scope` 겹침은 일부러 둠. 사장님 "1,2 진행 / 3번은 추천 하는지 객관적으로 검토 후 보고" → ① 336fe82fe 를 운영 PR #1057 로 올림(머지 8659797e · PR CI 전부 초록 · 운영 배포 SUCCESS) ② 도면 작업실 현황판 `?page=<숫자 아님>` 500 을 a19b5dffd 로 고쳐 deploy 에 올림(CI 초록 · 스테이징에서 `page=abc` · `-3` 200 확인; 상세 화면 target_no 줄은 이미 try 안이라 그대로; **운영 승격은 다시 여쭌 뒤에**) ③ 긴 함수 셋 검토(고치지 않음): 도면 작업실 상세 442줄 = 할 만함(읽기만 하는 화면 · 뗄 몫 210줄쯤), 주문 저장 494줄 = 검증 두 덩어리 50줄쯤만 · 얻는 것 적음, 출고 화면 537줄 = 미룸(11-01 뒤 파일 커밋 35건 · 오늘도 기능 커밋, 캐시 지문 · 늦게 채우기 순서가 걸림). 길이 래칫은 기준선에 없는 100줄 넘는 새 함수만 보므로 나눠도 래칫에서 얻는 것은 없음. 사장님 "도면 작업실 수정 운영에 올리기 · 도면 작업실 상세 화면만 나누기" → a19b5dffd 를 운영 PR #1059 로 올림(머지 74567f32 · PR CI 전부 초록 · 운영 배포 SUCCESS) · 상세 화면 `erp_drawing_workbench_detail` 442 → 275줄(도우미 여섯: 이력 줄 · 단추 권한 · 도면 고르기 · 변경 이벤트 · 확인 표시 · 공통 실측 사진, 모두 100줄 아래; 요청 팀 조회 · 강조 판정 · 이력 거르기는 얽혀 있어 안 뗌), 검토 "그대로 올려도 됨"(앞뒤 문장 AST 같음 · 쿼리 순서 그대로) → deploy 에 올림(f4d7efb65 — 올리다 다른 창 12d1c6e76 의 `_alive_pending_list` 두 줄과 부딪혀 그쪽 수정을 살려 풂, 스테이징 상세 화면 여섯 건 탭 둘씩 200 · JS 오류 0). 사장님 "운영에 올리기" → 운영 PR #1065 머지(a3ec5a2a · PR CI 전부 초록 · 운영 배포 SUCCESS).

- **12-07 검수(가장 새 줄 — "끝"이라는 아래 줄보다 이 줄이 맞다)**: 사장님 지시로 처음 계획과 대조함(정리 전 `f56cce693` ↔ `2697ff4d3`, 같은 스크립트). 계획 32항목 중 끝 21 · 사장님 답대로 남김 4 · 미룸 3 · 덜 됨 4. 사장님 답: **"시험 겹침부터 마저 해"** → 여섯째 차례 커밋 `f3655569f`(아직 push 전): 157묶음 383벌 3,290줄 → **4묶음 8벌 60줄**(직접 잼), 시험 292파일 −4,809 +742 · 새 `tests/support` 모듈 70개 2,178줄. 전체 시험 24963 passed · 721 skipped(화면 시험 24 오류는 파일 DB 가드 — 원래 로컬에서 안 돎) · 임시 PG(5442) 847 passed · 3 failed(지역 설정 C · gevent 없음 — 환경 탓, 안 건드린 파일). 남긴 넷의 까닭: 가짜 클래스 안 메서드 셋(`__init__` cs_brain_guard/settings · `request` naver_claim_approve/return_reject · `request` naver_commerce/settle_client) + 사용자 만들기 한 쌍. **끝(12-07 저녁)**: 사용자 만들기 · 로그인 도우미를 `tests/support/users.py`(create_user 하나) · `session_login.py` 두 곳으로 모음(d927b65aa, 모듈 다섯 지움). 시험 겹침 최종 **3묶음 6벌 44줄**(시작 157묶음 383벌 3,290줄) — 남긴 셋은 위 가짜 클래스 안 메서드, 까닭 붙여 둠 = 끝 기준 채움. 모음 일꾼이 한도에서 보고 없이 멈춰 직접 확인: 전체 시험 19개 실패(위자드 두 파일, `_user` 를 자리 인자로 부름) → 감싸개로 고침 → smoke 통과 → deploy push 1cd6b5ac8. 못 본 것: 변형을 합치며 시험 뜻(커밋/flush · 비밀번호 · 이름)이 달라진 곳은 시험 통과로만 확인. 운영 승격은 안 함(말씀하실 때만). 임시 PG(5442) 내림. **작은 구멍 메우기(12-07 밤, 사장님 고름)**: 안 부르는 주소 함수 넷(convert_addresses_batch · scripts/ops 의 suggest_corrections · validate_address_structure · add_correction) 지움, 낡은 기준선 줄 열 개(function_length 넷 · file_size 여섯) 걷음 — aa3e86fa2. `foms/services/address_learning_requests.py` 와 그 시험 셋은 사장님 "지우기" 답 받고 지움(표 · 모델은 둠) — 3c9d9954e. CI 는 내 커밋을 품은 24658224 에서 넷 다 초록 · 스테이징 배포 일치. `ci_shard_durations.json` 은 낡은 줄 없음(검수 글이 틀렸음 — test_foms_map_generator.py 는 실제로 있다). 남김(안 여쭘): scripts/ops 의 이제 안 불리는 `_find_similar_places` · `_update_patterns` · `_calculate_similarity` 와 foms_address_learning 의 `get_learning_statistics` · `clear_old_data` · `export_learning_data` · `import_learning_data`. 운영 승격 안 함. **12-07 밤 이어서(사장님 "1,2,3" = 운영 올리기 · 스크립트 메서드 더 지우기 · 제품 겹침 정리)**: ② scripts/ops 메서드 일곱 지움 fa5a1c5a8(deploy, `_calculate_similarity` 는 쓰는 곳 있어 남김). ① 운영 승격은 멈춤 — 완전성 판정 INCOMPLETE(내 원장 문서 커밋 여섯 + 다른 창 출고 탭 커밋 셋 0d988b8d · a893fb10 · accd7093 에 얹힘). 사장님 답: "출고 탭이 운영에 올라간 뒤에 올리기". 올릴 내 커밋 = 5fdcd94cd · 0efd1ec07 · d927b65aa · 1cd6b5ac8 · 74087ffac · aa3e86fa2 · 3c9d9954e · a201a3bfa · fa5a1c5a8 + 이 뒤 것. PR 안 만듦. ③ 제품 겹침: code_health 의 겹침 칸은 시험만 세므로 같은 셈법을 제품에 돌리니 33묶음 72벌 566줄(전의 '열 묶음 377줄'은 틀린 숫자). 사장님 답: "쉬운 19 + 조심 8묶음"(보안 승인 셋 1 · 7 · 33 과 두기 셋 3 · 16 · 31 은 안 건드림). 끝 — 27묶음을 한 벌로 모음 35fe8ec6b(33묶음 → 6묶음: 보안 승인 셋 · 두기 셋만 남음). 새 모듈 다섯(partner_staff_gate · gate_helpers · json_default · order_action_audit · structured_data_readers), 날짜 읽기 도우미는 datetime_kst 로. 감사 배선 시험은 공용 조각 원문도 함께 보게 고침, 삼키는 except 기준 151 → 150. 확인: 전체 시험 24738 passed 7 skipped · ruff 통과 · APP_OK. 남은 후보: 보안 승인 겹침 셋(설계 필요) · web/auth/routes.py log_access 몸통 40줄 · 400줄 넘는 함수 일곱. 운영 올림 끝(12-07 밤, 사장님 "그 창에 알리고 올려" · "건너뛰고 올리기") — PR #1045 머지 ce3f68df, 코드 커밋 여섯(0efd1ec07 · d927b65aa · aa3e86fa2 · 3c9d9954e · fa5a1c5a8 · 35fe8ec6b), PR CI 여섯 통과 · 운영 배포 SUCCESS. 완전성 판정이 빠졌다고 한 아홉 중 여덟은 운영에 이미 있었고(생산 화면 셋은 손으로 푼 승격이라 모양만 다름 — foms-f4 확인), 원장 문서 커밋은 AI_STATUS 가 부딪혀 뺌. 사장님 말씀(12-07): "복잡한 경우는 초과 에이전트 spawn 허용".
  - 끝: 1단계(기준 세우기) 5/5 · 2단계(죽은 것) 13 중 10 · 스위치 6/6. ruff 경고 316 → 0 · 어디서도 안 쓰는 제품 함수 53 → 21.
  - **덜 됨 ① 시험 겹침**: 끝 기준은 "177묶음 → 0 또는 까닭 붙인 목록"인데 code_health 잣대로 176묶음 517벌 4,608줄 → 157묶음 383벌 3,290줄. 까닭 목록도 없다. `_make_user` 는 공용(`tests/support/users.py`)이 있는데 옛 사본이 16벌쯤 남음. 아래 "끝" 줄이 이 항목을 남은 일에서 뺀 것은 틀렸다.
  - **덜 됨 ② 제품 겹침**: 파이썬 11묶음 414줄 → 10묶음 377줄. JS 는 0줄 건드림(사장님 "지금은 두기"). 원장에 없던 것: `wdcalculator/composition.js` 파일 안 겹침 587줄.
  - **덜 됨 ③ 긴 함수**: 100줄 넘는 함수 148 → 142 · 400줄 넘는 것 11 → 10(지도 함수는 문자열을 뺀 것뿐). 셋은 사장님 "그대로 두기", 나머지 일곱(perform_drawing_transfer 421줄 등)은 여쭌 적 없음.
  - **덜 됨 ④ 흐지부지**: `convert_addresses_batch`(address_converter.py:460, 판정 '지워도 됨'인데 남음) · `foms/services/address_learning_requests.py`("다음에 볼 것"으로 끝남).
  - 글이 틀린 곳: "시험만 쓰던 함수 48개" → 49개 · fragment_prerender 의 "474줄 · 113줄"은 줄 번호였음(시험 파일은 남기고 줄만 뺌) · 7월 184개 "전부 지우기" 답인데 승인 원장 지킴이 9개는 총괄 판단으로 남김(다시 여쭙지 않음).
  - 새로 드러난 것: 주소 다섯 지운 뒤 `scripts/ops/foms_advanced_address_processor.py` · `foms_address_learning.py`(12-24 에 파일째 지움) 메서드 셋이 부르는 곳 없음 · 기준선이 실제보다 큼(function_length 에 지운 스크립트 넷 · file_size 에 500줄 밑으로 준 다섯 — 다시 넘어도 못 잡는다) · `tests/ci_shard_durations.json` 에 지운 `foms_map_generator` 두 줄.
  - 운영: 이 작업 코드 커밋은 PR #1026 · #1030 으로 모두 올라감. 안 올라간 것은 원장 문서 커밋뿐.

- **12-07 낮(여기부터 읽는다)**: deploy `432cf0d38` 올림 · CI 네 줄 초록 · 스테이징 배포 일치. 사장님 답(일곱 번째 창): **"운영 올리고 스위치 켜"** · **"나머지 진행 해"**. 운영 승격 도구(`promote_own_to_production.py --session-id 8aa0e3d4-…`)가 `INCOMPLETE: missing baseline deps=496` 으로 멈춤 — 파일 내용 기준 판정을 다시 재는 중. 운영에는 아직 아무것도 안 올라갔고 운영 스위치도 꺼짐. 다음: 판정 확인 → 진짜 의존이면 사장님께 여쭘 / 아니면 PR → CI → 머지 → 운영 web 에 `REV_IF_MATCH_ENFORCED=1`(GraphQL variableUpsert, 프로젝트 이름 확인 뒤) → 나머지(제품 코드 겹침 · 긴 함수 · 남은 시험 겹침).
- 12-07 끝(가장 새 줄): 사장님 답 "운영에 올리기 · 긴 함수 셋 그대로 두기 · 화면 JS 겹침 지금은 두기 · 기록 머리말 모으기". 기록자 찾기 두 벌 → 한 벌(e2592f9d2). **운영 PR #1030 머지(78bc0b10) · 배포 SUCCESS** — 스테이징과 운영에 이 창 것이 모두 올라감. 남긴 할 일(따로 말씀하실 때): 그림 내보내기 JS 한 벌로(핀 올림 필요) · 시공 화면 JS 211줄 · 긴 함수 셋.
- 12-07 밤: 둘째 차례 끝 — api 겹침 둘 · 시험 도우미 넷째(domains · security 140벌) · 다섯째(tests/postgres 82벌) · 검토(R1) "동작 같음". deploy push `20888f605`(smoke 통과). 승격 워크트리 셋 정리. **이 분량은 운영에 아직 안 올림**(사장님이 정하심). 여쭐 것: 긴 함수 조건부 셋 · 그림 내보내기 JS(핀 올림) · 시공 화면 JS 211줄 · `_resolve_event_actor_and_source` 로그 문구 · 운영 승격.
- 12-07 저녁: **운영 PR #1026 머지(cafc7bcf) · 배포 SUCCESS · 운영 web `REV_IF_MATCH_ENFORCED=1` 확인.** 되돌리기는 환경 값을 끄고 web 다시 띄우기. 운영 실화면 · DB · 기록은 보지 않았다. 둘째 차례 P2 끝(api 죽은 복사본 다섯 함수 지움 · `parse_if_match_versions` 한 벌) — 확인 뒤 커밋. T3/T4 일꾼 진행 중. 남은 차례: R1 검토 → T5(tests/postgres) → smoke · rebase · deploy push.
- 12-07 오후: 사장님 "제 것만 올리기". 세션 원장 shas 가 리베이스 전 번호라 불완전 → 스테이징 커밋을 제목으로 대조해 이 창 것 36개를 새 가지 `promo/code-cleanup-20261207`(워크트리 `c:	mpoms-prod-own-cc2`)에 얹음(35개, AI_STATUS 만 부딪혀 운영 쪽 유지) → **운영 PR #1026** CI 기다림. 초록이면 머지 → 배포 확인 → 운영 web 에 `REV_IF_MATCH_ENFORCED=1`(GraphQL, 이름 assert). 옛 승격 워크트리 `foms-prod-own-1796612452-1144` 는 끝에 정리. "나머지": 첫 차례 커밋 5a94ea935(지도 문자열) · c7cc206a5(시험 겹침 셋째 · _day) 미푸시. 둘째 차례 P2(api 겹침 둘) · T3/T4(domains · security 시험 도우미) 일꾼 진행 중. J1(그림 내보내기 JS)은 핀을 안 올리면 옛 파일 기기에서 깨질 수 있고 출고 화면을 다른 창이 고치는 중이라 되돌림 — 사장님께 여쭐 것. 여쭐 것 더: 긴 함수 조건부 셋(edit_order · 도면 작업실 대시보드 · field_update) · 시공 화면 JS 211줄 · `_resolve_event_actor_and_source` 로그 문구 통일.
- 12-07 낮 판정 결과: 파일 내용 기준 367개 중 363 같음 · 4 다름(AI_STATUS 문서 · dashboard.py 와 test_regional_share_status_ui.py 는 내 변경뿐 · ghost_orders.py 만 남의 미승격 커밋 90503facd 가 끼어 있으나 내 변경은 import 한 줄이고 운영엔 이미 그 모양). 496 은 거의 전부(492) AI_STATUS 문서 커밋. `--allow-incomplete` 승인을 사장님께 여쭘. 그동안 "나머지"(제품 코드 겹침 · 긴 함수 · 남은 시험 겹침)는 planner 가 일꾼 단위로 나누는 중.
- **12-07 아침**: 스테이징 web 에 `REV_IF_MATCH_ENFORCED=1` 켬(운영은 그대로 꺼짐). 서버 응답 확인(번호 없음 428 · 옛 번호 409 · 최신 번호로 덮어쓰기 200), 설계서 6절 실화면 다섯 가지 + 번호 없는 저장 모두 됨(PC 두 창 물음 · 취소 · 덮어쓰기 / 사진 올린 직후 저장 / 태블릿 띠와 두 단추 / 새 주문 첫 저장). 시험 주문 4941 ~ 4949 는 지움. 3단계 둘째 차례 커밋 `4af97abdf`(_login 5 · _create_order 4 · _approved 2 · _rendered 6 · pg_app 5 · _count 5벌). **남은 일**: 제품 코드 겹침은 묶음마다 여쭘 · 4단계는 건마다 여쭘 · 운영 승격은 말씀하실 때만.
- **12-07 새벽**: deploy `88ff52957` 올림(smoke 통과 `24191 passed`), CI · 배포 반영 확인 중. 들어간 것: 작은 함수 두 묶음 · 한 번짜리 도구 97개 · 입장권 9개 · 도면 담당 배정 셋 지움 / 덮어쓰기 막기 스위치를 주문 편집 저장에 이음(서버 · PC · 태블릿, 기본 꺼짐) + 검토에서 나온 결함 고침(새 주문 첫 저장 번호 · 태블릿 PUSH 전 저장 · 옮기기 전 물음) / 3단계 겹친 시험 준비 함수 한 차례(make_user 7 · count_queries 22 · policy_on 21 · _login 11벌 → `tests/support/`). **남은 일**: 스테이징 web 에 `REV_IF_MATCH_ENFORCED=1` 넣고 다시 띄워 두 창 확인(설계서 6절) → 3단계 나머지(남은 겹침 450벌쯤, 본문이 같은 것만) → 제품 코드 겹침은 묶음마다 여쭘. 운영에는 안 올림 — 올리면 스위치가 꺼져 있어도 태블릿 실측 폼은 번호를 실어 띠가 뜰 수 있음(사장님께 알림). 검토가 남긴 나중 일: PC 영발 · 견적서 PUSH 뒤 번호 안 맞춤(전부터 있던 것) · 환경 값 변환 시험 없음.
- **12-06 밤 다섯 · 여섯 번째 창 뒤**: CI ruff 줄까지 초록(`f44aa38f`). 그 뒤 커밋(아직 안 올림): 작은 함수 두 묶음 지움 · 스위치 설계서 · 한 번짜리 도구 97개(55파일 −9,100줄, 커밋 제목 "한 번 쓰고 끝난 점검 · 되채우기 …"). 184개 갈래 판정 = `scratchpad/audit184_verdict.md`(가 97 지움 · 나 74 · 다 13). 남긴 것: 견적↔주문 새 연결 표 46 · 채널톡 글로 주문 만들기 14 · 비상 복구 · 열쇠 교체 18 · 승인 원장 지킴이 9.
- 돌리는 중(일꾼 넷): ① 채널톡 작은 창 입장권 9개 + 도면 담당 배정 함수 셋(`claim_drawing` · `set_drawing_assignees` · `batch_set_drawing_assignees`) 지우기 ② 스위치 서버 연결 ③ PC 덮어쓰기 다시 보내기 ④ 태블릿 실측 폼. 설계서 `docs/specs/2026-12-06-order-save-conflict-guard_SPEC.md`(승인됨). 끝나면: 직접 확인 → 정리 커밋과 스위치 커밋을 따로 → reviewer 검토(설계서 5절 4번) → 안내 문서 고침(5번) → smoke → deploy → 스테이징에서 스위치 켜고 두 창 확인 → 3단계(겹친 시험 준비 함수).
- 워크트리 `c:/tmp/foms-s-code-cleanup` · 가지 `session/code-cleanup`(바탕 origin/deploy `c0c85e4ef`). 설계서 `docs/specs/2026-12-06-code-cleanup_SPEC.md` — 승인 "1 ~ 3단계까지"(커밋 `590009abd`).
- 1단계(기준 세우기) 끝 — 커밋 `4f581c34e`(`ruff.toml` · `requirements-dev.txt` · 함수 길이 장치(기준선 147개) · `tools/harness/code_health.py` + 시험).
- 2단계 끝난 묶음(전부 커밋, 아래 '묶음 기록'): 쉬는 스크립트 · 제품 import · tools/scripts/훅 import · 죽은 함수 17개 · 주소 다섯 개 · 시험 import 107곳. 남은 ruff 경고 = F841 44 · F811 1.
- 2단계 추가 커밋: `77f992841`(Add In Program 98파일 · fragment_prerender 409줄) · `9be86d38e`(안 쓰는 변수 44 · 겹친 import 1 — ruff 경고 0) · `ba524743e`(디자이너 잔여 14파일 3,188줄 + env.py 거르개 + PG 시험 고침, 설계서 승인 12-06 "설계서대로 진행 (추천)").
- 지금(12-06 저녁): 2단계 앞 묶음 15커밋을 deploy 에 올림(`984340c7b..85d45a891`). **옮겨 붙이기(rebase)를 세 번 해서 이 원장에 적힌 커밋 SHA 는 옛 값이다(내용은 같다 — `git log --grep cleanup` 으로 찾는다).** 올린 직후 Harness CI 가 빨갰다 — 기준선을 잰 뒤 올라온 다른 창 함수 `share_bundle_send.py::send_bundle_alimtalk` 가 100줄을 넘어서. 기준선에 한 줄 넣는 수정을 따로 올림(가지 `session/code-cleanup-ratchet-fix`, 워크트리 `c:/tmp/foms-s-cleanup-fix`). 아직 못 본 것 = 85d45a891 의 FOMS CI · PG 레인(뒤 push 에 밀려 취소됨 → 뒤 커밋의 실행으로 확인) · 스테이징 배포의 마이그레이션 단계.
- 죽은 후보 판정 목록 `scratchpad/dead54_verdict.md`(저장소 밖). '지워도 됨' 가운데 안 지운 것: designer 묶음 7건(위 설계서 몫) · `convert_addresses_batch`. '사람 판단 필요' 가운데 남은 것: 최근 두 달 안 5개(남김) · 보안 함수 3개(`place_legal_hold` · `harden_control_root` · `remove_token` — 연결이 빠진 것일 수 있어 사장님께 보고만) · `SystemBuildStep` 모델.
- 주소 묶음이 남긴 것: `foms/services/address_learning_requests.py` 는 이제 제품에서 부르는 곳이 없다(시험 · 모델과 엮여 있어 남김 — 다음에 볼 것).
- 운영(production)은 사장님이 따로 말씀하실 때만.
- 시험만 쓰던 함수 48개 지움(커밋 제목 "시험만 쓰던 제품 함수 48개 지움", 아직 안 올림). 남긴 6개(시험이 다른 동작 확인에 씀): `get_rq_worker_count` · `return_failure` · `_compute_release_id` · `fetch_production_attachment_counts` · `save_erp_shipment_settings` · `compute_team_remaining_units_for_date`. PG 시험 셋(`test_wiz_pending` · `test_item_id` · `test_upload_02`)은 로컬에서 못 돌림 → CI PG 레인. `models.py` 494 · 832 · 935줄 설명글에 지운 `read_current_*` 이름이 남음(코드 아님).
- 12-06 밤: 기준선 수정 `a2a7df736` CI 네 줄 초록 · 스테이징 배포 일치(디자이너 묶음의 PG 레인 · 마이그레이션 단계 확인 끝). 함수 48개 묶음 + 흔들리는 시험(`test_graft_cells` 날씨 지금 선 좌표) 고침을 deploy 에 올림(`a2a7df736..6457e6319`) — CI 지켜보는 중(PG 시험 셋 확인할 것).
- `6457e6319` CI 네 줄 초록(PG 시험 셋 포함) · 스테이징 배포 일치. 2단계 끝. CI 에 ruff 한 줄(`ci.yml`, 커밋 제목 "ci: ruff 검사 한 줄") 올리는 중.
- 다음: ruff 줄 CI green → 사장님께 다섯 가지 + 3단계 진행 여쭘 → 3단계(겹친 시험 준비 함수 — 12-06 다시 잼: 174묶음 513벌 4,574줄, 큰 것 `_make_user` 23벌 · `_count_queries` 16벌 · `policy_on` 21벌). 끝나면 워크트리 둘(`foms-s-code-cleanup` · `foms-s-cleanup-fix`) 정리.
- 시험만 쓰는 제품 코드 조사 끝: 판정 목록 `scratchpad/test_only_verdict.md`(509개 = 지워도 됨 55(코드 887줄 · 시험 약 810줄) · 사람 판단 필요 281 · 살아 있음 165 · 이미 판정 8). '지워도 됨' 55개는 첫 push 뒤 fixer 에게(묶음: 채널 · 생산 읽기 모델 · 주문 축 · 출고 설정 · 낱개). 사장님께 여쭐 것 다섯(작업자 명부 · 배정 33개 / REV_IF_MATCH_ENFORCED 연결 빠짐 / 7월 바로잡기 함수 184개 / 네이버 시스템 계정 함수 / 옛 채널톡 일감 정리 함수).
- 최종 보고에 넣을 것: naver_ingest 의 pending_group_counts(세기만 하고 화면에 안 쓰던 조회) 지움 · 운영 web env `FOMS_FRAGMENT_PRERENDER_SHADOW_ENABLED` 는 이제 읽는 코드 없음.
- `tests/postgres/test_partner_manager_pg.py` 는 시험 하나를 덜어냈는데 PG 가 없어 돌려 보지 못함(CI PG 레인에서 확인).

## 결정 (사장님 말 그대로)

- 시작할 일 "전체 다 진행" · 도구 "둘 다 깔기 (추천)"(ruff · vulture) · 쉬는 묶음 "목록 보고 하나씩 정하기 (추천)" · 운영 접속 기록 "한 번 확인하기 (추천)"
- `Add In Program`: "브레인 디자이너, wd 플래너는 더이상 안 써. wd 계산기는 뭐야?" → 둘은 빼는 쪽으로 읽었고 지우기 직전에 한 번 더 여쭘. WD 계산기 폴더는 설명드리고 정함(설계서 8.1).
- 쉬는 스크립트: "끝난 한 번짜리 작업 (추천), 옛 손 시험 · 빈 껍데기 (추천)" — 이 두 묶음만(목록 설계서 8.2). 비상 운영 도구 · 점검 · 관리 도구는 남김.
- 안 불린 주소: "확실한 다섯 개만 (추천)"(설계서 8.3)
- 진행: "1 ~ 3단계까지"
- (세 번째 창) `Add In Program` 세 묶음: "셋 다 지우기 (추천)"
- (세 번째 창) FOMS 안 디자이너 잔여(표 연결 `foms/persistence/designer` 1,523줄 · `tools/designer` 4개 945줄 · 시험): "표 연결까지 정리" — 선택지 설명 그대로 '따로 설계서를 써서 보여 드린 뒤에' 한다. DB 자료는 건드리지 않는다. `migrations/env.py` 68줄이 이 모델을 불러온다(migrations 는 손대지 않기로 한 것과 부딪힘 — 설계서에서 다룸).
- (세 번째 창) `fragment_prerender.py`: "파일째 지우기 (추천)" — 딸린 시험 `test_graft_cells.py` 474줄쯤 · `test_ptc_physical_exactness.py` 113줄쯤 같이.

- (네 번째 창) 디자이너 잔여 설계서: "설계서대로 진행 (추천)"
- (다섯 번째 창) 작업자 명부 "무엇인지 먼저 설명 듣기" · 스위치 "연결하는 설계서 쓰기" · 7월 도구 184개 "전부 지우기" · 작은 둘 "둘 다 지우기"
- (여섯 번째 창) 작업자 명부: "도면담당배정은 안써. 도면팀이 자체배정해 . 출고 시공담당은 ai출고담당을 만들어 i가 출고표를 짜게 할예정" → 도면 담당 배정 함수만 지움. 시공 담당 · 기사 명단 쪽은 지우라는 말씀이 없어 남김(총괄 해석 — 보고에 밝힘).
- (여섯 번째 창) 남은 87개: "채널톡 작은 창 입장권 (9개)"만 지움 · 스위치 설계서: "설계서대로 진행 (추천)"

## 총괄이 덧붙여 정한 것 (사장님 답이 아님 — 틀리면 되돌린다)

- `migrations/` 는 손대지 않기로 했으므로 ruff 검사 범위에서도 뺀다(안 쓰는 import 8곳이 남지만 고치지 않는다).
- 함수 길이 장치는 파일 크기 장치와 같은 규칙으로 한다: 기준선에 없는 100줄 넘는 함수가 **새로 생길 때만** 빨개진다. 이미 긴 함수가 더 길어지거나 짧아지는 것은 막지 않는다.

## 조심할 것 · 지운 가설

- 운영 접속 기록은 승인받은 한 번을 이미 썼다. 다시 조회하지 않는다.
- vulture 가 "죽었다"고 해도 믿지 않는다(모듈 21개 중 17개가 살아 있었고, WAM 주소도 살아 있었다). 건마다 세 가지 확인: vulture 결과 · 저장소 글자 검색 · 이름 글자로 부르는 곳이 아닌지.
- `Add In Program` 은 문서 말고도 `foms/README.md` · `tests/contracts/runtime/foms_namespace_surface_tests.py` · `tests/contracts/runtime/test_ptc_physical_exactness.py` 가 가리킨다(앞서 "문서뿐"이라고 한 것은 틀렸다).
- 백업 성공 알림 주소(`/api/ops/backup-heartbeat`)가 32일 동안 0번 — 지울 이유가 아니라 백업 알림이 안 오고 있다는 신호일 수 있다. 사장님께 백업 상황판 확인을 알림.
- 조사에 쓴 스크립트는 저장소 밖 임시 폴더에 있다(재부팅하면 사라질 수 있다) — 1단계에서 `tools/harness/code_health.py` 로 옮긴다. 운영 조회 스크립트는 옮기지 않는다.

## 묶음 기록 (커밋마다 한 줄)

- `590009abd` 설계서.
- `5773fbb56` 쉬는 스크립트 두 묶음 지움(56파일, −5,162줄). 확인: 지운 이름 `git grep` 0줄(문서 기록 제외) · 닿는 시험 189개 통과.
- `4f581c34e` 1단계 도구 묶음. 확인: 새 장치 시험 14 passed.
- `20223424b` 제품 안 쓰는 import 85곳(57파일). 확인: 제품 F401 0 · APP_OK · 모듈 · 주소 · 표 목록 전후 같음 · contracts + harness 685 passed.
- `ee40d675b` 루트 허용 목록에 `ruff.toml` · `requirements-dev.txt`(1단계 커밋이 남긴 빨간 시험 고침).
- `7c578d766` tools · scripts · 훅 import 19곳 · 변수 3곳(17파일).
- `a224d76b3` 죽은 함수 · 클래스 17개(16파일 230줄).
- `82528d8e8` 주소 다섯 개(규칙 625 → 620) + 기준값 둘 고침. 확인: contracts + harness 685 passed · domains + services 22,542 passed.
- `777b91bca` 시험 import 107곳(79파일, 시험 수 25,838 그대로).
