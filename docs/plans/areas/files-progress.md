# 파일과 공유 링크 진행 (R12)

전체 총괄이 이 글만 보고 어디까지 됐는지 안다. 작업이 끝날 때마다 적고, 길어도 30분마다 커밋하고 올린다.

- **지금 하는 것**: 덩이마다 마지막 확인(z1). 서버 코드의 틀린 사본 시험이 돌고 있고, 놓친 자리를 하나씩 본다.
- **다음에 할 것**: 놓친 자리에 시험 더하기, 속도 표 다시 재기, 관문 다시 돌리기, 덩이별 "끝" 적기.

## 덩이

| 덩이 | 상태 |
|---|---|
| `files` | 서버 코드를 옮기고 나눴다(R12-f1). 마지막 확인 전 |
| `attachments` | 서버 코드를 모두 옮기고 나눴다(R12-a1 · a2 · a3). 마지막 확인 전 |
| `share` | 서버 코드(R12-s1 · s2)와 고객 화면(s3), 직원 보내기 창(s4)을 옮기고 나눴다. 마지막 확인 전 |

## 지나온 길

- 12-25 클라우드 총괄이 시작했다. 시작 커밋은 `123bc64b0` 이다. 컴퓨터 준비를 마쳤다(`cloud_ready.sh` 45초, `APP_OK`).
- 옮길 표 넷의 미리 보기가 모두 종료 0 이다.
- 표 넷을 옮겼다(R12-m1). 빈 틀 셋을 채웠다(R12-c0). `same_code.py` 는 넷 모두 "다름" 0 이고 `test_new_areas.py` 는 58개 통과다. 깨끗 검사에 걸리는 줄은 `files` 29 · `attachments` 123 · `share` 83 이다.
- R12-f1: `files` 의 긴 함수를 나눴다. `clean_area.py files` 종료 0, 옛 함수와 견주는 시험 `tests/domains/test_files_new_routes.py` 89개 통과, `same_code.py R12-f1.json` 종료 0(손으로 고친 이름 15개는 까닭과 시험을 적었다). 옛 시험 파일 12개는 옛 코드로 206개 통과이고, 새 코드로는 시험이 옛 모듈을 바꿔치기해 44개가 빨갛다. 시험 표(R12-p2)로 새 자리를 가리키게 고친다.
- R12-e1: 구역 표는 고칠 것이 없다(새 폴더의 `__init__.py` 에 적은 `OLD_AREA` 로 저절로 잡힌다). `areas.py --list "파일 · 공유 링크"` 116줄에 남의 파일이 없다. 기능 목록은 `docs/plans/areas/files.md` 한 곳에 둔다(작업표의 `files-share.md` 는 만들지 않았다). 주소 27줄의 새 위치를 모두 채웠다(수납장 현황 둘은 '뺌'). 994줄 가운데 새 위치 빈칸은 61줄이고 거의 공유 화면 몫이라 s3 · s4 뒤에 채운다. 남의 구역 파일에서 온 줄은 주인을 적어 '뺌'으로 채웠다. 줄 둘은 칸 사이 빈칸 하나가 모자라 도구가 읽지 못해 바로잡았다.
- R12-s1: 고객이 여는 주소와 직원 주소를 나눴다. 옛 함수와 견주는 시험 `tests/domains/test_share_new_routes.py` 92개 통과.
- R12-s2: 문자 · 알림톡 · 한 번에 보내기 · 상담 먼저 · 대신 문자를 나눴다. 업체는 모두 가짜로 막고, 받은 값 · 저장한 차례 · 남은 기록을 옛 함수와 견줬다(`tests/domains/test_share_new_send.py` 235개 통과). 옛 공유 시험(스위치 끔)과 s1 시험을 합쳐 522개 통과, `test_new_areas.py` 58개 통과, `clean_area.py share` 종료 0, `same_code.py R12-s1.json` 종료 0(다름은 모두 까닭과 시험을 적었다). 스위치를 켠 옛 시험과 틀린 사본 시험은 시험 표(p2)와 견주기 표(p1)가 온 뒤에 한다.
- R12-p1: 준비물(`files_share`)과 견주기 표 셋을 만들었다. 옛 코드와 새 코드의 답을 견줘 `files` 5/5 · `attachments` 5/5 · `share` 8/8 모두 다름 0(고객 화면을 옮기기 전 코드로 돌린 값이다).
- R12-s3: 고객 화면 셋(도면 · 계약서 · 묶음)을 새 자리로 옮겼다. `clean_area.py share` 종료 0, `same_script.mjs` 종료 0(다름 10개는 까닭과 시험을 적었다), 새 화면 시험 20개와 옛 답과 견주는 시험 92개 통과. 스위치를 켠 옛 공유 시험은 시험 표(R12-p2)를 붙인 뒤 다시 본다. 눌러서 견주기(`tools/qa/behave/share.py`)는 돌리는 중이다.
- R12-s4: 직원이 링크를 보내는 창을 새 자리로 옮겼다. 옛 스크립트 한 개 721줄이 새 파일 여섯 개 503줄이 됐다. 새 화면 시험 27개 통과, `clean_area.py share` 종료 0, `same_script.mjs` 종료 0(없어짐 0, 다름 28개는 까닭과 시험을 적었다). 전역 함수 `erpOpenShareModal` 은 부르는 화면이 없어 새 쪽에서 내놓지 않는다(옛 시험만 부른다).
  - **주문 구역에 알릴 것**: 갈림 줄을 `templates/orders/partials/` 의 `erp_order_js.html:25,26` · `erp_order_tab.html:632` · `erp_order_tab_mobile.html:592` 에 넣었다. 옛 줄은 그대로 두었다. 주문 화면을 옮길 때 이 갈림도 함께 옮긴다.
- R12-a3: 버려둔 올리기 치우기 · 완전히 지운 주문의 파일 모으기를 나눴다. 옛 함수와 견주는 시험 `tests/domains/test_attachments_new_cleanup.py` 18개 통과(고른 지울 파일 목록이 글자 그대로 같다). 워커가 부르는 셋을 새 함수로 바꿔 끼운 PostgreSQL 시험 `test_upload_02.py` · `test_wiz_delete.py` 도 통과. 휴지통에 넣기 · 되살리기 주소는 a1 에서 함께 다듬는다.
- 옛 시험 45개를 시험 표(`tests/support/{files,attachments,share}_paths.py`)로 돌렸다(`74d652859`). 스위치를 켠 `files` 목록 172개, `share` 목록 452개 통과. 스위치를 끈 세 목록 854개 통과. `attachments` 를 켠 목록은 a1 · a2 를 합친 뒤에 돌린다.
- 치우기 시험을 둘 늘렸다: 파일 열쇠가 비어 있는 임시 첨부, 다른 연결이 쥔 줄을 건너뛰는지(PostgreSQL `test_upload_02.py`). 일부러 잠금을 뺀 사본은 이 시험에서 빨갛다.
- 준비물을 휴대폰 직원 화면까지 켜서 띄운다. 보내기 창을 찍는 장면 셋을 더했다. 태블릿은 길게 찍을 때 창이 닫혀 첫 장면만 견준다.
- R12-p2: 시험 표를 마쳤다. 옛 합본 자물쇠는 옛 것 한 벌을 새 코드가 함께 쓴다.
- 공유 화면 나란히 찍기: 고객 화면 여섯 장면은 PC · 태블릿 · 휴대폰 모두 같다. 보내기 창은 장면이 서로의 열람 횟수를 올려 다르게 나왔다. 다른 장면이 열지 않는 주문으로 바꿔 다시 찍는 중이다.
- R12-a2 앞쪽: 올리기 표 · 아이폰 사진 바꾸기 · 작은 그림 만들기를 나눴다. 옛 함수와 견주는 시험 `tests/domains/test_attachments_new_{pictures,upload_ticket}.py` 를 더해 `test_attachments_new_*.py` 와 `test_new_areas.py` 가 206개 통과다. 새 코드는 옛 파일의 일꾼 줄 둘(`_executor` · `_thumbnail_executor`)을 함께 쓴다. 옛 코드를 지울 때 그 둘을 옮긴다.
- 나란히 찍기(`side_by_side.py share`): PC 9 장면 · 휴대폰 9 장면이 옛 화면과 같다. 태블릿은 링크 창 장면 하나가 달랐다. 길게 찍느라 화면을 세로로 늘리면 주문 화면이 스스로 다시 열리는데 그 도중에 찍힌 탓이고, 눈에 보이는 첫 화면은 점 하나 다르지 않았다. 태블릿에서는 이 장면을 찍지 않는다.
- R12-s4 화면 견주기: 옛 화면과 새 화면이 PC 9 · 휴대폰 9 · 태블릿 6 장면에서 모두 같다(`side_by_side.py share` 종료 0). 보내기 창을 눌러 견준 세 장면도 다름 0 이다. 옛 코드에서 새 코드로 바뀌는 순간(`switch_moment.py share`)은 돌리는 중이다.
- R12-a1: 첨부 보기 · 찾기 · 고치기 · 지우기 주소를 나눴다. 옛 함수와 견주는 시험 `tests/domains/test_attachments_new_{routes,remove}.py` 99개 통과(스위치 켬). 옛 시험 목록(새로 만든 시험을 뺀 16개 파일)은 스위치를 켜도 꺼도 231개 통과. 새 권한 함수는 앱 안에서만 부른다(옛 함수는 앱 밖이면 담당자 이름 찾기를 건너뛰었는데, 그렇게 부르는 곳은 옛 시험뿐이라 시험을 고쳤다).
- R12-a2 뒤쪽: 올리기 주소(서버를 거쳐 올리기 · 바로 올리기)를 나눴다. 첨부로 적는 일은 두 길이 함께 쓴다. 옛 함수와 견주는 시험 `tests/domains/test_attachments_new_{upload,direct_upload}.py` 223개 통과. 첨부 시험 목록 전체는 스위치를 끄고 702개 통과. `same_code.py R12-a1.json` 종료 0.
- `files` 와 `share` 의 시험 목록과 `test_new_areas.py` 를 도는 `area_tests` 가 2471개 모두 통과했다.
- 공유 화면의 규칙 견주기(`same_styles.py`)에서 다름 18곳은 모두 `!important` 를 떼고 선택자를 좁힌 규칙이다. 요소마다 잰 모양은 모두 같다.
- 첨부 쓰기 견주기: 받은 값이 틀리거나 주문이 없으면 사용자를 읽기 전에 거절하도록 고쳐, 답과 DB 를 부르는 횟수가 모두 같아졌다(`compare_area.py attachments` 의 쓰기 두 갈래 84줄씩 다름 0).
- 기능 목록 994줄의 칸을 모두 채웠다(`feature_match.py files attachments share --list files` 종료 0).
- 관문(`area_gate.py`): 9개 통과, `area_tests` 만 실패했다. 옛 코드 3173개는 모두 통과, 새 코드는 3171개 통과 · 2개 실패였다. 둘 다 `test_heic_convert.py` 에서 시험이 바꿔치는 자리가 옛 모듈로 적혀 있던 탓이라 시험 표를 고쳤고, 그 파일은 켜도 꺼도 11개 통과다.
- 권한: 주소 25개를 사람 아홉 갈래로 같은 요청에 부르는 목록(`tools/qa/urls/{files,attachments,share}_people.txt`)을 더했다. 옛 코드와 새 코드가 돌려준 번호가 모두 같다.
- 공유 화면 눌러서 견주기 전체(`same_actions.py share`)가 `비교 24 · 다름 0` 이다. DB 에 남은 208줄과 밖으로 나간 일 4줄도 같다.
- 첨부 올리기 장면 일곱 개(`tools/qa/behave/attachments.py`)를 만들었다. 첫 실행은 여러 장이 한꺼번에 올라가며 번호 차례가 엇갈려 다르게 나왔다. 마무리 요청을 고른 차례대로 보내게 고쳐 다시 돌리는 중이다.
- 틀린 사본 시험(`files` 368곳): 잡음 320 · 놓침 48. 놓친 곳을 하나씩 보고 뜻 있는 자리에 시험을 더하고 있다.
- 첨부 올리기 · 지우기 장면(`same_actions attachments`): DB 211줄 · 밖으로 나간 일 62줄이 옛 코드와 같다. 장면별 화면은 견주는 중이다.
- 틀린 사본 시험(`share` 화면 스크립트 70곳): 놓친 셋 가운데 둘(서버 시각의 시간대 · 저장 실패 뒤 내 휴대폰 보내기)에 시험을 더했다. 남은 하나는 잠긴 단추를 한 번 더 막는 줄이라 답이 같다. 고객 화면의 회차 제목과 끊긴 내려받기의 임시 파일 닫기에도 시험을 더했다.
- 고객 화면 · 보내기 창의 틀린 사본 70곳에서 놓친 16곳을 보고 시험 14개를 더했다(`contract-save.test.ts` 새로, 나머지 셋에 더함). 이제 놓치는 것은 3곳이고 모두 결과가 같아 놓쳐도 되는 자리다. `tests/frontend/share` 61개 통과.
- 첨부 올리기 · 지우기 장면(`tools/qa/behave/attachments.py`)을 PC 와 휴대폰에서 눌러 옛 코드와 견줬다. 여덟 묶음 모두 다름 0 이다(보낸 요청 · DB 211줄 · 저장소에 나간 일 68줄도 같다). 첨부 올리기 시험은 `228 passed` 다.
- 넓은 시험(`smoke_select.py --run`): `10 failed, 24320 passed, 255 skipped`. 우리 때문에 난 일곱은 고쳤고, 고친 뒤 그 시험 파일들은 모두 통과했다(넓은 시험 전체를 다시 돌리지는 않았다). 나머지 셋은 우리 몫이 아니다. `test_evals_run_same` 은 혼자 돌리면 통과하고, `test_cs_case_memory_pg` 는 이 컴퓨터 DB 의 지역 설정이 C 라서 실패하며, `test_settlement_channel_export_scope::test_stopping_partway_closes_the_database_cursor` 는 시작 커밋에서도 똑같이 실패한다.
- 여럿이 함께 쓰는 파일을 둘 고쳤다. `foms_order_mutation_writer_allowlist.json` 에 새 `upload_ticket.py` 한 줄을 더했고, `tests/contracts/assets/test_asset_manifest.py` 는 갈림 줄의 새것 쪽을 빼고 견주게 했다.
- 관문(`area_gate.py files attachments share --skip smoke`): `통과 12 · 실패 0 · 도구 없음 0 · 건너뜀 2`. 건너뛴 둘은 넓은 시험과 화면 견주기이며, 따로 돌렸다.
- 틀린 사본에서 공유 직원 주소 · 열람 기록 · 파일 이름 자리를 놓쳐 시험을 더했다(`test_share_new_staff.py` · `test_share_new_names.py`).
