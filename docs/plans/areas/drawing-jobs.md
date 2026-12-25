# 도면 구역 — 서브에이전트마다 준 작업 글

공통 지시는 `drawing-worker-notes.md` 끝에 있다. 끝난 작업의 글은 지운다.

## 일꾼 메모 d1

# d1 메모
- 사본 /tmp/r19-d1 만듦
- 코드를 나눴다(service/detail_{desk,buttons,requests,order_change,cards}). 편집 스크립트 /tmp/r19-d1-edit.py · edit2.py(이미 돌림)
- 남은 것: 견주는 시험, 자리표, 옛 시험 두 갈래, 틀린 사본, by_hand
- 견주는 시험 tests/areas/drawing_detail/test_same_page.py 작성(65개 중 58 통과, 실패는 시험 쪽 손질 중)
- 견주는 시험 94개 통과(test_same_page · test_same_blueprint). 다음: 자리표 drawing_detail_paths.py 와 옛 시험, 틀린 사본, by_hand
- 자리표 drawing_detail_paths.py 만들고 옛 시험 11개를 돌림. 두 갈래 시험 도는 중: /tmp/r19-d1-old.txt · new.txt
- by_hand /tmp/r19-d1-by_hand.json, 바꾼 표 /tmp/r19-d1-tables/{R19-m0,R19-d1}.json
- 틀린 사본: 고친 함수 840곳만(/tmp/r19-d1-wrong.json), 도구 /tmp/r19-d1-fast.py, 결과 /tmp/r19-d1-w-*.txt
- 놓친 자리 메움: 올릴 권한 없음(Forbidden), 전달 기록 없는 전달 상태. 바꿔도 같은 자리: detail_buttons:36(관리자는 늘 전달할 수 있다)

## 작업 d1 — 작업실 상세 화면 주소와 도면 한 장 주소 나누기(서버)
사본: `git clone -q --shared -b clean/drawing /home/user/FOMS /tmp/r19-d1`. npm 은 필요 없다.
대상: `foms/areas/drawing_detail/` 전부. `clean_area.py drawing_detail` 에 걸린 줄을 모두 없앤다: `erp_drawing_workbench_detail` 288줄 · 갈래 22, `service/detail_page.py` 503줄 · 깊이 · `_build_handoff_thread` 63줄 · `_detail_button_permissions` 64줄 · 같은 코드, `api_blueprint_complete` 51줄, `routes/blueprint.py` 의 같은 코드, 설명글의 날짜 · 번호. 새 파일 대여섯 개 안쪽. 화면 문맥은 묶음별 함수(머리 · 도면 · 주고받은 기록 · 단추 권한 · AS · 공장 · 고객 보내기)로 만든다.
- 템플릿에 넘기는 값의 이름과 값 · 권한 · 접근 기록 · 읽음 표시(커밋) · SQL 수를 그대로 둔다.
- 옛 시험이 바꿔 끼우는 자리는 새 자리표 `tests/support/drawing_detail_paths.py`(본보기 `drawing_confirm_paths.py`)로 돌려 두 갈래(그냥 / `FOMS_NEW_AREAS=drawing_detail FOMS_NEW_AREAS_PARTIAL=1`)가 모두 통과하게 한다. 주문을 쓰는 자리를 옮기면 `docs/harness/foms_order_mutation_writer_allowlist.json` 의 path 를 맞춘다(`test_rev_99.py` 의 기준값은 늘리지 않는다).
- 견주는 시험 `tests/areas/drawing_detail/`: 템플릿에 넘긴 문맥 전체 · 답 · 저장한 것 · 기록 · SQL 수. 장면: 단계마다 · 사람마다 · `drawing_key · tab · event_id · target_no · fix` · 도면 없음 · 한 장 빠짐 · AS · 고치기 요청 · 공장 둘 · 고객 확인 · 확정 · 취소 제품 · 지운 주문 · 깨진 문서, 도면 한 장 주소 넷(올리기 · 완료 · 읽기 · 지우기)의 성공과 실패.
- `wrong_copies.py` 로 놓친 자리를 메우고 `/tmp/r19-d1-by_hand.json` 을 쓴다. 표의 `from` 이 바뀌면 적는다.

## 일꾼 메모 h1

# h1 메모
차례: 읽기(문서 복사·hotfix) → 보낼 사람 검사(담당 없음400·사람 없음401·권한403) → AS 막기 → 파일(상태·새·옛·final·keep·picks) → 앞 검사 → 수정 요청 열림 → 때 → 계획 → 제품 연결 → hotfix 확인(작업·공장)
→ 첨부 등록 → 이력 → 상태 → hotfix 확정 → prepare → 신원 → 고침 쓰기·공장 → 제품 적기 → 공정 칸 → 저장 → (hotfix) 이벤트 → 알림 줄 → 생산 알림 → 감사 → commit
→ 신호 → 재시공 → 캐시 → 협력사 → 지방 → 작은 그림 → 폰·배지·실시간 → 생산 마무리 → 답
새 파일: service/transfer_{job,check,notice,after,sheets}.py, queries/transfer.py. execute_single_order_write 는 service/transfer.py 에 둔다(명단 그대로).
## 지금 상태 (요약)
- 한 것: 전달 함수 나누기, 옛 시험 자리 맞추기, 견주는 시험(transfer_sides.py · test_same_transfer.py · _fixed · _parts · _direct · _odd), /tmp/r19-h1-by_hand.json. 사본은 늘 돌아가는 상태다.
- 돌린 것: drawing_handoff 목록 옛 995 passed · 새 971 passed(PG 24개는 따로 24 passed), 도면 구역 시험 1398 + 1851 passed.
- 남은 것: 틀린 사본에서 놓친 자리(/tmp/r19-h1-w-three.txt)만 새 시험으로 다시 돌리기, 마지막 확인(ruff · clean_area · 길이 시험), 보고.
- 새 시험 test_same_transfer_rules.py 더함(작은 함수 바로 견주기 · AS 로 넘긴 값). 놓친 자리 다시 돌리는 중: /tmp/r19-h1-w-five.txt

## 작업 h1 — 도면 전달(perform_drawing_transfer 430줄) 나누기
사본: `git clone -q --shared -b clean/drawing /home/user/FOMS /tmp/r19-h1`. npm 은 필요 없다.
대상: `foms/areas/drawing_handoff/routes/transfer.py`, `service/{transfer,transfer_hotfix,transfer_marks,transfer_plan}.py`. `clean_area.py drawing_handoff` 에 걸린 12줄이 모두 여기 것이다.
- 이 구역에서 가장 위험한 함수다. **문서 고치기 → 저장(커밋) → 실시간 신호 → 폰 알림** 차례와 커밋 횟수 · 잠그는 때 · 되돌리는 때 · 답 글을 그대로 둔다. 먼저 함수를 끝까지 읽고 `/tmp/r19-h1-memo.md` 에 단계와 단계 사이로 넘어가는 값을 적은 뒤 나눈다. 값이 많으면 `@dataclass` 하나로 넘긴다.
- 나눈 것은 `service/transfer_*.py`(규칙) · `queries/transfer*.py`(DB 읽기 · 알림 줄 · 기록 줄)로. 새 파일 대여섯 개 안쪽. `perform_drawing_transfer` 의 이름 · 인자 · 돌려주는 값은 그대로(남의 구역이 부른다).
- 옛 시험이 바꿔 끼우는 자리는 `tests/support/drawing_handoff_paths.py` 표에 줄을 더해 두 갈래 모두 돌게 한다(`grep -rln "erp_orders_drawing\b" tests/domains`). 주문을 쓰는 자리를 옮기면 `docs/harness/foms_order_mutation_writer_allowlist.json` 의 path 와 `tests/domains/test_rev_99.py` 를 맞춘다(기준값은 늘리지 않는다).
- 견주는 시험 `tests/areas/drawing_handoff/transfer_sides.py`(돕는 파일)와 `test_same_transfer*.py`: 답 · 문서(키 차례까지) · 기록 줄 · 알림 줄 · 실시간 · 폰 알림 · 채널톡 · 부르는 차례. 장면: 첫 전달 · 다시 전달 · 한 장만 · 모두 바꿔 보내기 · 공장이 둘 · 고치기 전달 · AS · 수정 요청이 열려 있음 · 확정 뒤 · 단계 안 맞음 · 권한 없음 · 지운 주문 · 관리자 건너뛰기(까닭 있음 · 없음) · 같은 열쇠 다시 · 판 번호 다름 · 커밋 실패 · 신호 실패 · 알림 실패. 같은 폴더에 다른 일꾼(h2t)도 시험을 쓰니 파일 이름에 transfer 를 넣는다.
- `wrong_copies.py` 로 놓친 자리를 메우고 `/tmp/r19-h1-by_hand.json`(옛 파일:옛 이름 → why · test)을 쓴다. 새 파일로 옮긴 함수가 있으면 표(R19-m0)의 `from` 을 어디로 바꿀지도 적는다.

## 일꾼 메모 r1

# 작업 r1 메모 (사본 /tmp/r19-r1)
한 것
- 코드 나눔: queries/list_page · remake, service/list_ask · list_page · list_row_events · list_row_rights 새로. routes/list_page, service/list_rows · list_filter · list_status · board 고침. clean_area 모두 지킴.
- 옛 시험 자리표(두 갈래). 견주는 시험 셋과 도우미 list_world.py. 초안 시험은 본 파일에 합치고 지움.
- by_hand: /tmp/r19-r1-by_hand.json. 표의 from 을 바꾼 본: /tmp/r19-r1-tables/{R19-m0,R19-r1}.json (세 이름이 list_rows.py 에서 list_row_events.py 로).
하는 중
- 틀린 사본 확인(고친 함수만): 결과 /tmp/r19-r1-wo-{board,filter,page,rest}.txt
남은 것
- 놓친 자리 다시 확인, 옛 시험 두 갈래 마지막 확인, APP_OK, 보고.
- 견주는 시험을 더 채움(이름 · AS 전달 · 걸린 시간 · 처음 적은 제품). 놓친 자리는 /tmp/r19-r1-w-again.json 으로 다시 본다.
- 마지막 확인 도는 중: /tmp/r19-r1-last-{old,new}.txt(옛 시험 두 갈래), /tmp/r19-r1-ba.txt(before_after), /tmp/r19-r1-wo-{page,a2}.txt
- by_hand 다섯 줄 더함(모두 열셋). 사본의 R19-r1.by_hand.json 에도 합침.

## 작업 r1 — 작업실 목록 화면 주소와 보드 나누기(서버)
사본: `git clone -q --shared -b clean/drawing /home/user/FOMS /tmp/r19-r1`. npm 은 필요 없다.
대상: `foms/areas/drawing_workbench/` 의 `routes/{list_page,board}.py`, `service/{board,list_filter,list_rows,list_status,handover_badge}.py`. `clean_area.py drawing_workbench` 의 줄 가운데 이 파일들 것을 모두 없앤다: `erp_drawing_workbench_dashboard` 207줄, `_filter_workbench_rows` 갈래 15, `list_rows.py` 504줄 · `_row_latest_fields` 60줄 · `_build_workbench_row` 99줄, `build_board_b4` 54줄, 설명글의 날짜 · 번호. 새 파일 대여섯 개 안쪽.
- 화면 주소가 템플릿에 넘기는 값의 이름과 값, 캐시 열쇠, 데워 둔 값을 읽는 길, 304 · 조각(fragment) 답, 휴대폰 · 태블릿 가림을 그대로 둔다. 새 코드가 옛 코드보다 DB 를 더 부르면 안 된다.
- 옛 시험이 바꿔 끼우는 자리는 `tests/support/drawing_workbench_paths.py` 에 줄을 더해 두 갈래(그냥 / `FOMS_NEW_AREAS=drawing_workbench FOMS_NEW_AREAS_PARTIAL=1`)가 모두 통과하게 한다.
- 견주는 시험 `tests/areas/drawing_workbench/test_same_{list_page,list_rows,board}.py`: 템플릿에 넘긴 문맥 전체 · 답 머리글 · SQL 수. 장면: `status · unread · due_today · overdue · dday3 · pending · include_confirmed · assignee · sort · page · focus_order · q` 하나씩과 섞은 것, 사람마다(도면 · 영업 · 관리자 · 보는 사람만 · 프리랜서), 빈 목록, 깨진 문서.
- `wrong_copies.py` 로 놓친 자리를 메우고 `/tmp/r19-r1-by_hand.json` 을 쓴다. 표의 `from` 이 바뀌면 적는다.
