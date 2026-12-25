# 관리자 · 기록 구역 진행 글

- **덩이 `records` 끝**
- **덩이 `operations` 끝**
- **덩이 `company_admin` 끝**

확인한 결과(12-25, 바탕 `b477b7bee` 위에서)

| 확인 | 결과 |
|---|---|
| `area_gate.py records operations company_admin --skip smoke` | 통과 12 · 실패 0 · 도구 없음 0 · 건너뜀 2(smoke 와 compare 는 아래처럼 따로 돌렸다) |
| `area_gate.py company_admin --skip smoke`(스크립트 싣는 방식을 고친 뒤) | 통과 12 · 실패 0 · 도구 없음 0 · 건너뜀 2 |
| `smoke_select.py --since-ref b477b7bee --run` | 7334 passed, 103 skipped |
| 눌러 보며 견주기 `records` | 갈래 3 · 같음 3 · 다름 0 |
| 눌러 보며 견주기 `operations` | 갈래 1 · 같음 1 · 다름 0 |
| 눌러 보며 견주기 `company_admin` | 갈래 7 · 같음 7 · 다름 0 |
| `feature_match.py … --list admin-records` | 모두 577줄 · 채워진 것 577 |
| 운영 점검의 틀린 사본 225가지 | 뜻이 같은 10곳만 빼고 모두 잡음 |

가지 `clean/admin-records` · 계획서 `docs/plans/2026-12-24-r3-admin-records-plan.md` · 기능 목록 `admin-records.md`

## 덩이

| 덩이 | 맡는 화면과 주소 | 상태 |
|---|---|---|
| `records` | 보안 로그 · 파일 열람 기록 · 내 변경 로그 | 끝 |
| `operations` | 백업 상황판 · 승인 화면 · 화면 속도 모으기 · 점검 주소 | 끝 |
| `company_admin` | 관리자 홈 · 사용자 관리 · 팀별 메뉴 · 발송 후 미등록 초안 | 끝 |

켜기(R3-e)와 옛 코드 지우기(R3-f1)는 전체 총괄이 한다.

## 정한 것과 까닭

- 관리자 홈의 '메뉴 관리' 탭은 새 화면에 넣지 않는다. 사장님이 12-25 에 「새 화면에서 빼기 (추천)」를 고르셨다. 저장 주소 `POST /admin/update_menu` 는 옛 코드가 그대로 답한다.
- '변경 사유 집계'(`/admin/change-reasons`)는 새 코드로 옮기지 않는다. 사장님이 12-25 에 빼기로 하셨다. 이 구역을 새 코드로 바꾸는 날까지 옛 화면이 그대로 열린다. 만들어 두었던 새 파일은 지웠다. '내 변경 로그'(`/change-logs`)는 남긴다.
- 역할 확인 · 비밀번호 확인 · 설정 도구는 12-25 낮에 바탕(`foms.core`)에 들어와서 그것을 쓴다. 아직 빌려 쓰는 것은 초안 첨부 지우기 예약 하나뿐이고 `tools/qa/moves/company_admin/borrowed.json` 에 적었다.
- 빌려 쓰는 이름은 덩이 폴더(`records` · `operations` · `company_admin`)마다 따로 적는다. `clean_area.py` 가 `admin-records` 폴더가 아니라 덩이 이름의 폴더를 읽는다. 옮길 표는 `tools/qa/moves/admin-records/` 에 그대로 둔다.
- 견주기 준비물은 계획서처럼 하나로 묶지 않고 덩이마다 `tools/qa/fixtures/<덩이>.py` 로 만든다. 한 덩이에 줄을 더해도 다른 덩이의 화면 숫자가 흔들리지 않는다.
- `company_admin` 은 둘로 나눠 차례로 만든다. 사용자 관리를 먼저 만들고, 그 위에 관리자 홈 · 미등록 초안 · 팀별 메뉴를 이었다.
- 관리자 홈의 채널톡 경고는 옛 코드가 서버 글을 HTML 로 넣었다. 새 코드는 글자로만 넣는다. 보이는 글은 같다.

## 전체 총괄이 알아 둘 것

- 켜기 전에 스테이징에서 사용자 수정 · 삭제 · 가입 승인을 한 번씩 해 본다. 이 화면들은 관리자만 쓰므로 '관리자만' 켜도 사실상 모두에게 켜는 것과 같다.
- 사용자를 가리키는 표가 새로 생기면 옛 `foms/services/user_deletion.py` 와 새 `foms/areas/company_admin/service/user_removal.py` 를 같이 고친다. 옛 코드를 지울 때까지다.
- 옛 코드를 지울 때 `docs/harness/foms_untrusted_dom_sinks.json` 과 `docs/harness/foms_orm_bypass_write_allowlist.json` 에서 옛 파일의 줄을 뺀다.
- 사용자 추가 · 수정이 저장에 실패하면 새 코드는 오류의 종류를 서버 로그에 한 줄 남긴다. 옛 코드는 남기지 않았다. 화면에 나오는 글은 같다.
- 일부러 틀리게 바꾼 사본을 다 돌려 보지는 않았다. 사용자 관리의 입력 확인(`user_form` · `menu_choice_form`)과 목록(`user_pages`) 일부, 화면 속도 저장(`rum_store.py`) 네 줄이 남았다. 이 함수들은 옛 답과 맞대는 시험은 통과한다.

## 안내서에서 막히거나 모호했던 것

1. 이 구역에는 `admin-records-tasks.json` · `-boundary.tsv` · `-needs.tsv` 가 없다. 다른 구역에는 있다. 작업 차례는 계획서의 표를 따르고, 필요한 것 목록은 새로 만들었다.
2. 계획서의 첫 작업(R3-c0)은 `foms/core/auth.py` 와 `settings.py` 에 이름을 더하라고 하는데, 안내서는 구역 총괄이 `foms/core` 를 고치지 못하게 한다. 바탕에는 역할 확인 · 비밀번호 확인 · 설정 쓰기가 아직 없다. 빌려 쓰는 쪽으로 정했다.
3. 계획서는 옛 코드(초안 첨부 지우기)와 `tools/` 의 감사 범위 도구도 고치라고 한다. 안내서의 '옛 코드 전부 건드리지 않기'와 부딪쳐서, 고치지 않고 `-needs.tsv` 에 적었다.
4. (풀림) 처음에는 `in_step.py` 가 없어서 확인을 건너뛰었다. 바탕을 새로 받은 뒤 장부를 만들었고, 지금은 이 확인까지 통과한다.
5. (풀림) 처음에는 클라우드에 `FOMS_CDN_SHELF` 가 없어 화면 모양 견주기를 믿을 수 없었다. 바탕을 새로 받은 뒤 `cloud_ready.sh` 를 한 번 더 돌려 생겼고, 견주기를 처음부터 다시 했다.
6. 계획서 R3-a1 은 `tools/qa/areas.py` 에 새 폴더 이름을 더하라고 하는데, 지금은 `__init__.py` 의 `OLD_AREA` 로 저절로 세므로 할 일이 없다.
