# order-p1 메모
지시 글: /tmp/claude-0/-home-user-FOMS/84061a57-cb1a-5b96-a46e-c23bc8a8cac4/scratchpad/briefs/common.md , p1.md (같은 폴더). 사본 /tmp/order-p1
## 진행

## 진행 (요약 뒤)
- npm ci / build 끝(종료 0). 주소 69개 목록 /tmp/p1-urls.txt. 코드 읽기 도우미 /tmp/r.sh.
- 누를 장면 자리 = tools/qa/behave/<이름>.py. 옛 대 옛은 compare_area.jobs() 에서 --new-env/--must-run 을 뺀 임시 스크립트로 돌린다(스크래치패드).
- 읽은 덩이: changes detail edit(routes) field inbox list lookup new. 남은 것: quest save stage trash.
- 코드는 다 읽음. 다음: orders.py 쓰기
- orders.py 설계: 이름 있는 주문은 앞번호, 단계 쌍 주문은 번호를 못 박아 100+10*i+j(옛 단계 i → 새 단계 j). ENV 로 마법사 · 인라인 · 제안함(FOMS_GRAFT_BRAIN_UI/ACTIONS _ENABLED) · 가짜 알림톡/채널톡 값 켬. 표에 적을 답 상태(=>)는 옛 코드로 한 번 돌려 채우되 뜻을 확인한다.
- orders.py 가 뜬다(/tmp/p1-up.sh, 이름 주문 1~39, 제안 1~12, 단계 쌍 100~199). 다음: 주소 상태 채우는 스크립트 + 표 12개
- 목록 채우는 도구 /tmp/claude-0/-home-user-FOMS/84061a57-cb1a-5b96-a46e-c23bc8a8cac4/scratchpad/p1_probe.py <목록> -w. quest 읽기·쓰기 목록 씀, changes·detail·trash 목록 초안 씀(changes_write 의 EV1~4 를 실제 번호로)
- 총괄 알림: 허락 창이 뜨는 명령을 쓰지 않는다(git checkout -- 파일, git reset --hard, git add -f, 강제 푸시, psql 로 DB 고치기). 되돌릴 때는 git restore <파일>. 커밋·푸시는 총괄이 한다(나는 하지 않는다). 한도가 차면 말없이 멈출 수 있으니 덩이마다 메모를 적는다.
- quest·changes·detail 읽기/쓰기 목록 끝(상태 채움). trash 는 쓰기 목록 손보는 중. 목록 여럿 돌리기: 스크래치패드/run_probe.sh <이름...>
- 주문 40 = 버린 초안(되살리기 409). trash 목록 끝

[이어서] edit_read/edit_write/field_write 목록 probe 끝(EGRESS 빈 목록). inbox_read 는 모두 404(꺼짐) -> 켜지는 조건 찾는 중.
- 준비물 ENV 에 GRAFT *_COHORT=all, CELL_PC/TABLET/MOBILE 더함(코호트가 비면 꺼짐). inbox_read 다시 채움
- (바로잡음) field_pairs · stage_pairs_status · _force · _bulk 는 아직 쓰지 않았다. before_after 폼은 같은 이름 칸 여럿(selected_order)을 못 보냄 -> behave 로

## 끝난 것 · 다음 것 (총괄 말로 첫 몫에서 멈춤)
- 끝난 것: tools/qa/fixtures/orders.py, 주소 목록 19개(quest · changes · detail · trash · edit · field · inbox · list · lookup). 모두 probe rc=0, EGRESS []. 옛 대 옛 견주기는 한 번도 안 돌림.
- 메울 빈틈: (1) inbox_write 의 승인이 AI 직원 수준 0 으로 거의 다 409 -> 준비물에 수준 심기. (2) list_write 의 관리자 copy 는 영업 담당 번호가 틀림(3 은 영업이 아님) -> users["sales"].id 확인. (3) nearby kind=construction 은 좌표를 줘도 500, measurement 는 200 -> 바깥 조회 탓이 아닐 수 있음, 까닭 모름. (4) open-for-customer 늘 빈 목록(가짜 전화 010-0000-0000 이 까닭인지 확인).
- 다음 것: new · save · stage 목록, 단계 쌍 목록 넷, 표 12개, screens, behave, endpoint 69개 확인, old_old.py 로 옛 대 옛.
- 도우미는 스크래치패드의 p1_probe.py(목록 이름만 준다, tools/qa/urls 기준) · run_probe.sh · old_old.py(안 돌려 봄).

## 둘째 몫(p1b.md, briefs 폴더): 표 다섯 + 옛 대 옛 api
- order_quest 표 끝. 옛 대 옛 api: 같음 4 (17·17·36·36). 다음: 준비물에 AI 직원 수준 심기 → changes·detail·trash·field
- 준비물에 AI 직원 수준(ai_staff_levels)과 제안 13(맡지 않은 일 → 409)을 넣음. inbox_write 승인 줄의 base_version 을 1(8번은 2)로 고치는 중
- inbox_write 승인: 1~9 가 실제로 실행됨(409 는 두 번 누름 · 옛 바탕 · 맡지 않은 일). 알림톡은 DNS 에서 막히고 본문은 effects 에 남는다
- (3) nearby 시공 조회 500 의 까닭: load_construction_nearby_valid_items 가 PostgreSQL 함수 jsonb_extract_path_text 를 써서 SQLite 준비물에서만 깨진다. PostgreSQL 로 돌리면 200(가까운 주문 29 가 나옴). order_lookup 표를 쓸 사람은 읽기를 pg=True 로만 돌리고 목록의 nearby => 500 을 지운다(p1_probe.py --pg 로 다시 채움)
- trash 5갈래 · quest 4갈래(준비물 바꾼 뒤 다시) 모두 같음. 흔들림 셋 고치는 중: qr.svg(서버 포트가 그림에 들어감) · changes 의 restore 영수증 지문 · field 의 order_id "글자"(SQLite 404, PostgreSQL 500)
- changes: 4갈래 모두 같음. 되돌리기 영수증 지문에 무작위 묶음 번호가 들어가 준비물 `steady()` 로 못 박음
- detail: 5갈래 모두 같음. QR 그림에 서버 포트가 들어가 준비물 `steady()` 가 주소를 foms.test 로 못 박음
- trash: 5갈래 모두 같음. 지운 시각이 같은 주문 때문에 PostgreSQL 차례가 흔들려(5줄) 지운 시각을 1분씩 띄움. read-pg 세 번 더 돌려 같음
- field: PostgreSQL 로만 견줌(번호가 글자면 SQLite 404 · PostgreSQL 500 이라 한 목록에 못 담음). write-pg 같음
- 다섯 표의 page · away(/erp/completion) 는 준비물에서 열린다. test_lists/order_*.txt 다섯이 없어 test_area_tools 5개 빨감

## 셋째 몫(p1c.md): 사본 /tmp/order-p1c, 도우미는 스크래치패드 p1c/ (old_old.py · p1_probe.py · run_probe.sh 가 새 사본을 본다). npm run build 는 order_trash 타입 오류로 멈춰 npx vite build 로 만듦
- (4) 까닭 둘: 끝이 모두 0 인 번호는 찾기에서 빠지고, 준비물이 저장 API 를 거치지 않아 erp_phone_digits 가 비었다. 주문 41~46(home_*)을 더함. (2) 담당 번호 5 가 시험영업(3 은 시험회계, 12 는 퇴사한 영업)
- lookup 3갈래 · list 5갈래 · inbox 6갈래 옛 대 옛 모두 같음. edit 돌리는 중 → 다음 quest 다시
- edit 4갈래 같음. quest 다시 돌리는 중
- quest 다시 4갈래 같음. lookup·list·edit 의 api-read-pg 를 세 번씩 더 돌림(흔들림 확인). test_area_tools 64개 통과. p1c 몫 끝

## 넷째 몫(p1d.md): 사본 /tmp/order-p1d(ci·build 끝), 도우미 스크래치패드 p1d/
- 머리글(If-Match 등)은 견주기 도구가 못 보내므로 준비물 steady() 가 주소의 ?header.If-Match=1 을 머리글로 바꿔 주게 한다
- order_new: 7갈래 모두 같음(read 47 · write 77 · send 24줄). 준비물에 방금 보낸 초안 qa-just, FOMS_FIXTURE_SENDS=ok 보낸 척, NO_PROXY=* 더함. 뿌리 고침
- order_save: 8갈래 모두 같음(read 264 · put 104 · write 106 · version 13줄, SQLite · PostgreSQL). 표 profiles/order_save.py. 다음 order_stage
- order_stage: 주소 목록 여덟(write 205 · 쌍 목록 넷 211씩 · complete 49 · undo 30 · undo_off 9)과 표 세 개(stage · rules · upkeep) 만듦. 준비물의 시공 끝 표시를 item_construction_done 칸으로 바로잡고 48 half_again · 49 half_made 더함. 옛 대 옛 도는 중(/tmp/p1d-cmp-stage.log), 다음 order_new·save·changes·detail·trash 다시
- 옛 코드가 한꺼번에 고친 주문을 메모리 차례로 돌아 stage write 가 흔들림 → 준비물 changed_in_order() 로 번호 차례로 못 박음. 뒤에서 도는 rest.sh(/tmp/p1d-rest.log) 끝나면 stage write·write-pg·bulk 세 번 더, new 다시
- p1d 몫 끝: new 7 · save 8 · stage 16갈래와 앞의 여덟 구역 모두 같음, stage write·bulk 세 번 더 같음, test_area_tools 74 통과. 커밋 안 함
