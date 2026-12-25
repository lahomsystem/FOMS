# 협력사 구역 진행 (R5)

전체 총괄이 이 글만 보고 어디까지 됐는지 안다. 작업이 끝날 때마다 한 줄 적고, 한 시간에 한 번은 커밋하고 올린다.

## 덩이 끝

- **덩이 `partner_admin` 끝**
- **덩이 `partner_bills` 끝**
- **덩이 `partner_portal` 끝**

확인은 커밋 `e41cf59cc` 에서 했다. 그 뒤로는 이 글과, 시험 도우미 파일 하나를 둘로 나눈 것만 바뀌었다.

| 확인 | `partner_admin` | `partner_bills` | `partner_portal` |
|---|---|---|---|
| `area_gate.py --skip smoke,compare` | 통과 12 · 실패 0 · 건너뜀 2 | 통과 12 · 실패 0 · 건너뜀 2 | 통과 12 · 실패 0 · 건너뜀 2 |
| `compare_area.py … all` | **종료 1**. 갈래 9 · 같음 2 · 다름 7 | **종료 1**. 갈래 10 · 같음 3 · 다름 7 | **종료 1**. 갈래 12 · 같음 4 · 다름 8 |
| 눌러 보는 장면 | 모두 같음 | 모두 같음 | 모두 같음 |
| 스위치를 바꾸는 순간 | 비교 4 · 다름 0 | 비교 4 · 다름 0 | 비교 4 · 다름 0(아래 '도구' 1) |

- 견주기의 종료 1 은 까닭을 모두 원문으로 확인했다. 답의 내용이 다른 것과 못 돈 것은 0 이다.
  - 화면 HTML: 스크립트와 CSS 를 싣는 줄뿐이다.
  - CSS 규칙: `!important` 를 없애느라 규칙을 나누거나 이름을 바꾼 것이다.
  - 요소 1: 도는 그림의 각도다.
  - SQL 횟수: 바탕의 설정 함수가 값과 판 번호를 따로 읽는다.
  - 보낸 요청 1: 옛 휴대폰 시공 달력에서만 스크립트 오류가 난다. 새 화면은 오류가 없다.
- 저장소 시험: `smoke_select.py --since-ref` 는 바뀐 파일이 445개라 16분 넘게 시험을 고르기만 해서 **끝까지 돌리지 못했다**. 대신 대표 파일로 고른 시험에 바뀐 시험 · 새 시험 · 규칙 시험을 더해 273파일을 돌렸다. 6,275 통과 · 93 건너뜀 · 1 실패였다. 실패는 시험 도우미가 500줄을 넘은 것이고, 둘로 나눈 뒤 그 시험과 저장 모양 시험만 다시 돌려 통과했다. 전체 시험은 돌리지 않았다.
- 기능 목록: `feature_match.py` 종료 0(1,026줄).
- 권한 표: 주소 79개의 권한 문과 주인 확인이 옛 함수와 같다.
- 저장하는 이름과 모양: 스위치를 끈 채와 켠 채 모두 통과했다.
- 열린 탭: `open_tabs.py origin/production HEAD` 는 종료 1 이다. 사라진 표시 62개는 모두 출고 파일이고 협력사 것은 0 이다.
- 속도(서른 번씩, 가운데 값 ms): 모두 기준(가운데 10% · 느린 값 15%) 안이다. 거래명세서 인쇄의 느린 값은 처음에 19% 늘었는데 세 번 다시 재니 +4% · -3% · -4% 였다.

| 화면 | 옛 → 새 | 느린 값 |
|---|---|---|
| `/partner` | 37.5 → 37.1 | 47.6 → 40.1 |
| `/partner?view=orders` | 22.6 → 22.1 | 30.7 → 24.7 |
| `/partner/shipments` | 20.6 → 19.8 | 23.4 → 22.8 |
| `/partner/statements` | 10.8 → 10.5 | 12.9 → 13.4 |
| `/partner/orders/1` | 19.5 → 19.3 | 23.5 → 25.9 |
| `/partner/orders/new` | 13.7 → 13.2 | 16.3 → 15.6 |
| `/admin/partners` | 13.5 → 13.2 | 18.8 → 16.3 |
| `/admin/partners/1/price-list` | 7.6 → 7.8 | 10.3 → 9.6 |
| `/admin/partners/1/statement-profile` | 7.2 → 7.1 | 8.9 → 8.8 |
| `/erp/partner-statements` | 7.5 → 7.6 | 8.7 → 9.7 |
| `/erp/partner-statements/1` | 7.9 → 7.7 | 11.4 → 9.7 |
| `/erp/partner-statements/1/print` | 6.2 → 6.1 | 8.0 → 9.5 |

### 도구에서 모자랐던 것

1. `switch_moment.py` 는 협력사 계정만 여는 화면을 못 본다. 들르는 화면(`/erp/dashboard`)을 못 열고, 새 화면인지를 관리자 계정으로 확인한다. 도구는 고치지 않고 두 가지를 바꿔 부르는 임시 스크립트로 쟀다.
2. `smoke_select.py --since-ref` 는 바뀐 파일이 수백 개면 시험을 고르는 데서 오래 걸린다.
3. `same_script.py` 는 여러 벌을 하나로 합친 것을 적을 칸이 없다.
4. 기능 목록 도구는 `addEventListener('input')` 을 입력 칸으로, 함수 인자를 DB 칸으로 읽고, `url_for` 링크의 근거를 못 찾는다.
5. `move-script` · `same-script-command` 시험은 컴퓨터가 바쁘면 5초를 넘겨 실패한다. 한가할 때는 통과한다.

## 지나온 길

- 12-25 클라우드 총괄이 시작했다. 컴퓨터 준비를 마쳤다(`cloud_ready.sh` 43초, `APP_OK`).
- R5-m0 끝: 서버 코드를 표 여섯대로 세 폴더에 옮겼다(`same_code.py` 여섯 모두 종료 0). 스위치는 아직 켜지 않았다.
- R5-a1 코드 끝: 협력사 관리의 서버 코드를 다듬었다. `clean_area.py partner_admin` 모두 지킴. 틀린 사본 시험과 옛 · 새 견주기는 준비물이 나오면 돌린다.
- R5-b1 · b2 코드 끝: 거래명세서의 서버 코드를 다듬었다. 나눈 함수 셋(옵션 고치기 · 옵션 채우기 · 뺀 폭 이어 붙이기)은 `tests/security/test_partner_bills_split.py` 가 옛 함수와 답 · 저장한 값 · 오류 글까지 견준다. `clean_area.py partner_bills` 모두 지킴.
- R5-p1 · p2 · p3 코드 끝: 협력사 화면의 서버 코드를 다듬었다. `clean_area.py partner_portal` 모두 지킴, `same_code.py` 셋 모두 종료 0. 나눈 함수는 `tests/security/test_partner_portal_split.py` 가 옛 함수와 답 · 저장한 값을 견준다. 틀린 사본 126개 가운데 99개를 이 시험 하나로 잡았고, 놓친 27개는 시험 표(R5-q2)를 넣어 다시 잰다.
- R5-b3 코드 끝: 직원이 쓰는 거래명세서 화면 다섯을 옮겼다. 화면 시험 57개 통과. 옛 · 새 화면을 브라우저로 견주는 일은 PC 의 목록 · 한꺼번에 발행 · 입금 · 초안 · 발행본과 휴대폰의 목록까지 다름 0 이고, 나머지를 돌리는 중이다. 뜻한 차이는 일자 이름표의 클래스 하나다(`!important` 를 없애려고 바꿨고 모양은 같다).
- 양식 정보 · 빼는 폭 단추 · 재촉한 날의 저장을 바탕의 `locked_setting` · `write_setting` 으로 바꿨다. `clean_area.py` 가 `partner_admin` · `partner_bills` 모두 지킴으로 바뀌었다. 바탕이 답한 항목은 `partner-needs.tsv` 에서 지웠다.
- R5-p7 코드 끝: 협력사가 보는 거래명세서 화면 셋(월 장부 · 명세서 · 인쇄)을 옮겼다. 화면 시험 16개 통과, 옛 · 새 화면을 PC 와 휴대폰에서 단추까지 모두 눌러 견준 것이 다름 0(화면 · DB · 밖으로 나간 일). 틀(`layout.html`)은 아직 옛것이고 R5-p4 에서 바꾼다. 스크립트는 손으로 다시 써서 `same_script` 에는 '다름'으로 나온다. 옛 파일 맨 바깥의 변수 다섯(root · ack · form · groups · toggle)은 함수 안으로 들어갔다.
- R5-b3 고침: 빼는 폭을 한꺼번에 잇달아 바꾸면 첫 값이 빠지던 차이를 없앴다(한글을 조합하는 중에만 기다린다). 화면 시험을 62개로 늘렸다.
- R5-b3 다시 잼: 고친 뒤 PC 와 휴대폰의 빼는 폭, 휴대폰의 한꺼번에 발행이 모두 다름 0 이다. 휴대폰의 옵션 채우기 · 폭 단추와 태블릿은 재는 중이다.
- R5-p4 · p5 · p6 은 여덟 몫(p4a 틀 · p4b CSS · p4c 홈과 출고 · p5a 사진 · p5b 제품 항목 · p5c 새 주문 · p6a AS 접수 · p6b 주문 상세)으로 쪼갰다. p4a 부터 하는 중이다.
- R5-q2 끝: 시험 50개를 옛 자리와 새 자리에서 모두 돌게 하고, 두 협력사 자료가 섞이지 않는지 보는 시험 45개와 저장한 모양을 굳힌 시험 7개를 더했다. 고치기 전 목록 셋의 옛 · 새 결과는 관리 613 통과 1 실패, 거래명세서 701 통과 1 실패, 화면 1896 · 1897 통과에 3 · 2 실패였다. 실패 셋의 까닭은 고쳤거나 `partner-needs.tsv` 에 적었고, 덩이마다 확인할 때 다시 돌린다.
- R5-a2 코드 끝: 협력사 관리 화면 셋(협력사 · 단가표 · 명세서 양식)을 옮겼다. 화면 시험 32개 통과. PC 에서 단추를 모두 눌러 견준 여섯 일이 다름 0(화면 · DB · 밖으로 나간 일). 굴린 자리는 옛 화면끼리도 갈려 견주지 않았다. 휴대폰은 재는 중이다.
- R5-q1 끝: 견주기 준비물 · 주소 목록 · 눌러 보는 차례를 만들었다. 옛 코드끼리 견주면 주소 79개 모두 다름 0. 협력사 화면을 눌러 보는 차례는 p6b 뒤에 더한다.
- 세 덩이의 주소를 옛 · 새로 견줬다(sqlite 와 PG). 답 · DB · 밖으로 나간 일은 모두 같고, 남은 다름은 두 가지다. ① HTML 에서 스크립트와 CSS 를 싣는 줄(일부러 바꾼 것). ② SQL 횟수: 명세서를 그릴 때 한 번, 양식 정보를 저장할 때 다섯 번 는다. 바탕의 설정 함수가 값과 판 번호를 따로 읽고, 저장할 줄을 먼저 만들어 잠그기 때문이다.
- `same_code.py` 의 '다름' · '없어짐'(a1 · b1 · b2 모두 15개)은 까닭이 셋이다. 화면 함수는 템플릿 이름이 바뀌었고, 설정을 읽고 쓰는 함수는 바탕 함수로 바꿨고, 나머지는 긴 함수를 나눈 것이다. 나눈 것은 가르기 시험이 옛 함수와 견준다.
- R5-p5a 코드 끝(사진 올리기, 시험 53개를 옛 스크립트에도 걸어 통과). p5b 는 제품 고르기 창까지 끝. 브라우저 견주기는 새 주문 화면(p5c)에서 한다.
- R5-p4a(화면 틀) · p5b2(제품 항목과 왼쪽 목록) · p5b3(추가 옵션) 코드 끝. 화면 시험은 182개 통과.
- 새 바탕을 받고 없어진 `setting_version` 을 고쳤다(`test_new_areas` · 나눈 함수 견주기 · 저장 모양 시험 79개 통과). 발맞춤 장부 `seen.json` 을 만들었고 `in_step.py` 는 종료 0 이다.
- 달라진 함수의 까닭: `partner_admin` 과 `partner_bills` 는 파이썬 · 화면 모두 채웠다(`moved_same.py` 종료 0). `partner_portal` 은 파이썬 65개 · 화면 117개가 남았다.
- a2 휴대폰, b3 태블릿까지 손으로 만든 걸음을 옛 · 새로 견줘 다른 것 0.
- 도구로 견준 화면(`compare_area.py`)은 종료 1 이다. DB · 밖으로 나간 일 · 줄 수 · 못 누른 단추(0)는 모두 같고 남은 다름은 이렇다.
  - `partner_admin` screens 갈래마다 다름 12, behave 다름 3: 편집 칸의 클래스 이름(`form-control form-control-sm` → `foms-pl__input`)과 그 규칙. 뒤로 가기의 1 은 도는 그림의 각도다.
  - `partner_bills` screens 갈래마다 다름 28, behave 다름 7: 일자 라벨의 클래스 이름(`ms-auto` → `foms-pse__date-label`, `!important` 를 없애려고 바꿈)과 규칙 차례, 늦게 뜨는 알림 배지.
  - `partner_bills` behave 의 '명세서 만들기' 한 장면은 새 화면이 다 그려지기 전에 찍혔다. 같은 화면을 여는 '초안' 장면은 같지만, 끝 확인 때 다시 재서 같아지는지 본다.
- 앞 두 덩이는 `area_gate.py` 가 보는 12가지를 모두 통과했다. 세 구역의 까닭도 모두 채웠다(`moved_same.py` 종료 0).
- `statement_reminder` 는 새 자리에서도 옛 시험 11개를 통과한다(`moved_in_place`, 이 파일만 바꿔 끼움).
- 틀린 사본을 놓친 자리에 드문 값 시험 11개를 더했다(`tests/security/test_partner_portal_edges.py`). 옛 결함은 계획서 8절에 모았다.
- 바탕에 새로 생긴 문(`foms.core.auth` · `channeltalk` · `cache`)으로 바꿨다. 접수 시각의 분이 넘어가면 가끔 빨갛던 시험도 고쳤다.
- R5-p4b(CSS 12개로 나눔) · R5-p4c(홈 · 주문 목록 · 시공 달력 · 출고) 끝. 옛 화면과 PC · 휴대폰에서 견준 것이 다름 0 이다. '확인했어요' 단추는 준비물에 맞는 주문이 없어 화면 시험으로만 보았다.
- 협력사 관리의 틀린 사본에서 놓친 자리(없는 협력사 · 로고 · 기록 · 양식 기본값)에 시험 10개를 더했다(`tests/security/test_partner_admin_pages.py`).
- R5-p5c(새 주문) 끝: PC 와 휴대폰에서 장면 28개를 옛 화면과 견줘 다름 0 이다. R5-p6a(AS 접수 창) · R5-p6b(주문 상세)는 코드와 화면 시험이 끝났고 옛 화면과 견주는 중이다.
- 전체 총괄이 짚은 네 가지(시험 넷 · 로거 이름 · 안 부르는 함수 빼기 · '옛 코드 지울 때' 칸)를 고쳤고 새 바탕(`19010f581`)을 받았다. 세 구역 모두 `clean_area.py` 를 지킨다.
- 거래명세서의 틀린 사본에서 놓친 자리에 시험 9개를 더했다(`tests/security/test_partner_bills_pages.py`).
- 끝 확인: 세 덩이 모두 `area_gate.py`(`--skip smoke,compare`) 통과 12 · 실패 0, 견주기 `all` 은 다른 답 0 · 다른 요소 0(도는 그림의 각도만 다름), `feature_match.py` 종료 0(1,026줄)이다.
- 권한 표(R5-z2): 주소 79개의 권한 문과 주인 확인이 옛 함수와 모두 같다. 협력사에게 열린 주소 이름도 허용 목록과 같다.
- 스위치를 바꾸는 순간 · 저장소 시험 · 속도까지 모두 쟀다. 결과는 맨 위에 있다.
- 새 바탕(`51f9058ae`)의 안내대로 옛 작업 번호를 지우고 사람 이름을 지어낸 이름으로 바꿨다. `operator_required` 로 막을 화면은 이 구역에 없다.

| 덩이(스위치) | 주소 | 상태 |
|---|---|---|
| `partner_admin` | 17 | 끝 |
| `partner_bills` | 29 | 끝 |
| `partner_portal` | 33 | 끝 |

## 정한 것과 까닭

- 계획서의 R5-a0 · R5-c0 은 바탕 파일(`areas.py` · `new_areas.py` · `area_switch.py` · `foms/core/` · `vite.config.mjs`)을 고치라고 하지만, 안내서를 따라 고치지 않는다. 빈 틀은 폴더만 만들고, 모자란 것은 `partner-needs.tsv` 에 둔다.
- 남의 구역 함수 가운데 `foms.api` · `foms.web` 에 있는 것은 `borrowed.json` 에 적고 빌려 쓴다. 계획서 4-3 의 ⑦(알림 · 채널톡 · AS 접수 · 제품 목록 창구)을 기다리지 않아도 된다.
- `foms.core.jobs` 에 `enqueue_geocode_order_address` 가 이미 있다. 알림 도우미도 `foms.core.notify` 에 있다. needs 에서 그 두 줄을 지웠다.
- 주문 문서를 쓰는 자리가 사본만큼 늘어 `foms_order_mutation_writer_allowlist.json` 에 두 줄을 더하고 `test_rev_99.py` 의 기준 수를 34 에서 40 으로 올렸다. 옛 파일을 지울 때 도로 내린다.

### 틀리게 고쳐도 시험이 잡지 못하는 자리

아래는 고쳐도 답 · 저장한 값 · 화면이 같아서 시험으로 가를 수 없다.

- `partner_admin`: `routes/pages.py` 33 · 34 · 123줄, `service/price_list.py` 213줄.
- `partner_bills`
  - `option_correct.py` 102 · 144줄과 `option_fill.py` 92 · 105 · 144줄의 `or ""`: 빈 값이 뒤에서 어차피 빈 글자가 되거나 같은 까닭으로 거절된다.
  - `option_correct.py` 155줄의 `flag_modified`: 깊은 사본을 다시 넣으므로 없어도 저장된다.
  - `statement_edits.py` 44줄의 `int`: 이미 정수다.
  - `routes/pages.py` 41줄은 새 템플릿이 쓰지 않는 값이고, 53줄은 외래 키 때문에 생길 수 없는 경우이고, 82줄은 메뉴가 없는 화면에 넘기는 메뉴 이름이다. 셋 다 옛 코드와 같다.
- `partner_portal`
  - `drawing_confirm.py` 55 · 185줄: 바로 뒤에서 한 번 더 거른다. `info_edit.py` 63줄과 `schedule_request.py` 72줄: 빈 값 처리가 두 곳에 겹쳐 있다.
  - `orders.py` 155줄의 `str`: 오류 글이 같다. `schedule_request.py` 197 · 212 · 278줄: 앞에서 이미 걸러 그 값이 올 수 없다.

### 옛 코드와 다른 작은 것 넷

검토에서 나온 것이고 막을 것은 없었다.

1. 양식 정보와 폭 단추를 처음 저장하는 사람이 거의 동시에 둘이면 늦은 쪽이 옛 코드에서는 500, 새 코드에서는 409(먼저 저장한 사람이 있다는 안내)를 받는다.
2. 저장된 판 번호가 0 이면 화면에 옛 코드는 1, 새 코드는 0 을 준다.
3. 발행을 재촉한 날을 고칠 때 새 코드는 설정 줄의 판 번호를 1 올리고, 겹치면 `SettingConflictError` 를 낸다. 이 번호를 읽는 곳은 없다.
4. 단가표를 저장할 때 `headers` 와 `types` 가 둘 다 목록이 아니면 둘 다 500 이지만 기록에 남는 오류 글이 다르다.

## 남은 것

구역에서 만들 것은 남지 않았다. 아래는 전체 총괄이 합칠 때나 그 뒤에 할 일이다.

- 합친 뒤 CI 에서 전체 시험을 돌린다. 이 가지는 푸시해도 CI 가 돌지 않는다.
- `template_warm.py` 에 새 템플릿 이름을 넣는다(`partner-needs.tsv`).
- 견주기 프로필의 `partner_admin` 화면은 협력사 1번의 단가표를 연다. 스테이징에 1번이 없으면 번호를 바꾼다.

## 옛 코드 지울 때

옛 스크립트나 옛 템플릿의 글자를 읽는 시험은 그때 동작을 보는 시험으로 바꾼다. 옛 함수와 견주는 시험(`test_partner_*_split.py` · `test_partner_portal_edges.py`)은 함께 지운다. `test_rev_99.py` 의 기준 수도 도로 내린다.

아래는 새 코드에 옮겨 두었지만 아직 옛 자리의 것이 불린다. 옛 파일을 지울 때 부르는 쪽을 새 자리로 잇는다.

- `foms/areas/partner_bills/service/statement_reminder.py` 의 발행 대기 알림 `remind_unissued_partner_statements`. 지금은 `scripts/maintenance/run_notification_escalation.py` 가 옛것을 부른다.
- `foms/areas/partner_bills/service/payments.py` 의 `unpaid_order_ids`. 지금은 출고의 `foms/web/shipment/dashboard.py` 와 `phone_sheet.py` 가 옛것을 부른다.
- `foms/areas/partner_portal/` 의 함수 14개
  - `service/schedule_request.py`: `partner_request_after` · `pending_request_counts` · `pending_request_rows` · `pending_request_orders` · `shipment_pending_requests` · `recent_partner_schedule_changes`
  - `service/notify.py`: `notify_partner_drawing_ready` · `notify_partner_as_visit` · `notify_partner_construction_done` · `notify_partner_construction_undone`
  - `service/notify_listeners.py`: `register_partner_construction_date_listener`. 등록은 한 번만 한다. 지금은 `foms/services/order_date_sync.py` 가 옛것을 등록한다.
  - `service/item_options.py`: `prepare_review_options`
  - `queries/notices.py`: `create_partner_notice`
  - `queries/order_list.py`: `partner_turn_count`
- `foms/areas/partner_admin/service/logo.py` 의 `partner_logo_mode`. 지금은 도면 쪽이 옛것을 부른다.
- 옮기지 않고 뺀 것: 옛 `foms/services/partners/orgs.py` 의 `load_partner_org_names`. 옛 코드에서도 부르는 곳이 없다. 옛 파일과 함께 지운다.

## 안내서에서 막히거나 모호했던 것 (12-25)

막힌 것
1. (풀림: 새 바탕에 있다) '끝났다는 기준'에 든 `in_step.py` 가 아직 바탕에 없다(05:45 UTC 확인. 앞서 '풀림'이라고 적은 것은 틀렸다). 구역 장부도 그래서 못 만들었다. 올라올 때까지는 옛 파일이 바뀌었는지 `git diff` 로 본다. 05:45 UTC 에 `origin/deploy` 10f89ebf8 과 견주니 협력사 옛 파일에 다른 것이 없다.
2. (풀림: `cloud_ready.sh` 가 선반을 만든다) '끝났다는 기준'은 `compare_area.py … all` 이 모두 같음인데, 이 컴퓨터에는 `FOMS_CDN_SHELF` 가 없어 화면 모양 견주기를 믿을 수 없다. 덩이마다 이 항목은 '전체 총괄이 확인할 것'으로 남는다.
3. (풀림: 바탕의 `area_switch.py` 103줄이 대신 들어간 세션을 관리자로 본다) `partner_portal` 은 협력사 계정만 쓰는 화면이라 스위치의 '관리자만' 단계에서 새 코드로 갈 길이 없다. `area_switch.py` 가 대신 들어간 세션을 관리자로 봐야 한다(`partner-needs.tsv` 첫 줄). 만드는 데는 걸리지 않고, 운영에서 켤 때 걸린다.

모호한 것
4. 계획서와 안내서가 바탕 파일을 고쳐도 되는지를 다르게 적었다. 위에 적은 대로 안내서를 따랐다.
5. `<구역>` 이 두 뜻으로 쓰인다. 진행 글과 `moves` 폴더는 구역 묶음(`partner`)인데, `clean_area.py` 는 `borrowed.json` 을 스위치 이름의 폴더(`tools/qa/moves/partner_admin/`)에서 찾는다. 도구가 읽는 자리에 두겠다.
6. 계획서는 이 구역의 주소를 79개로, 기능 목록 `partner.md` 는 82개로 센다. 목록에는 출고 구역의 `foms/api/shipment/partner_request.py` 주소 셋이 더 들어 있다. 계획서를 따라 셋은 출고 구역 몫으로 본다.
