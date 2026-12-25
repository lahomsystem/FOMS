# 협력사 구역 진행 (R5)

전체 총괄이 이 글만 보고 어디까지 됐는지 안다. 작업이 끝날 때마다 한 줄 적고, 한 시간에 한 번은 커밋하고 올린다.

## 지금

- 12-25 클라우드 총괄이 시작했다. 컴퓨터 준비를 마쳤다(`cloud_ready.sh` 43초, `APP_OK`).
- R5-m0 끝: 서버 코드를 표 여섯대로 세 폴더에 옮겼다(`same_code.py` 여섯 모두 종료 0). 스위치는 아직 켜지 않았다.
- R5-a1 코드 끝: 협력사 관리의 서버 코드를 다듬었다. `clean_area.py partner_admin` 에 남은 것은 `SystemSetting` 한 줄뿐이고, 바탕을 기다린다. 틀린 사본 시험과 옛 · 새 견주기는 준비물이 나오면 돌린다.
- R5-b1 · b2 코드 끝: 거래명세서의 서버 코드를 다듬었다. 나눈 함수 셋(옵션 고치기 · 옵션 채우기 · 뺀 폭 이어 붙이기)은 `tests/security/test_partner_bills_split.py` 가 옛 함수와 답 · 저장한 값 · 오류 글까지 견준다. `clean_area.py partner_bills` 에 남은 것은 `SystemSetting` 두 줄이다.
- R5-p1 · p2 · p3 코드 끝: 협력사 화면의 서버 코드를 다듬었다. `clean_area.py partner_portal` 모두 지킴, `same_code.py` 셋 모두 종료 0. 나눈 함수는 `tests/security/test_partner_portal_split.py` 가 옛 함수와 답 · 저장한 값을 견준다. 틀린 사본 126개 가운데 99개를 이 시험 하나로 잡았고, 놓친 27개는 시험 표(R5-q2)를 넣어 다시 잰다.
- R5-b3 코드 끝: 직원이 쓰는 거래명세서 화면 다섯을 옮겼다. 화면 시험 42개 통과. 옛 · 새 화면을 브라우저로 견주는 일은 PC 의 목록 · 한꺼번에 발행 · 입금 · 초안 · 발행본과 휴대폰의 목록까지 다름 0 이고, 나머지를 돌리는 중이다. 뜻한 차이는 일자 이름표의 클래스 하나다(`!important` 를 없애려고 바꿨고 모양은 같다).
- 양식 정보 · 빼는 폭 단추 · 재촉한 날의 저장을 바탕의 `locked_setting` · `write_setting` 으로 바꿨다. `clean_area.py` 가 `partner_admin` · `partner_bills` 모두 지킴으로 바뀌었다. 바탕이 답한 항목은 `partner-needs.tsv` 에서 지웠다.
- 일꾼이 하는 중: 준비물(R5-q1) · 시험 표(R5-q2) · 협력사 관리 화면(R5-a2). 총괄이 하는 중: R5-b3 의 나머지 견주기.

| 덩이(스위치) | 주소 | 상태 |
|---|---|---|
| `partner_admin` | 17 | 서버 다듬음, 화면 하는 중 |
| `partner_bills` | 29 | 서버 · 화면 다듬음, 견주는 중 |
| `partner_portal` | 33 | 서버 다듬음, 화면 아직 |

## 정한 것과 까닭

- 계획서의 R5-a0 · R5-c0 은 바탕 파일(`areas.py` · `new_areas.py` · `area_switch.py` · `foms/core/` · `vite.config.mjs`)을 고치라고 하지만, 안내서를 따라 고치지 않는다. 빈 틀은 폴더만 만들고, 모자란 것은 `partner-needs.tsv` 에 둔다.
- 남의 구역 함수 가운데 `foms.api` · `foms.web` 에 있는 것은 `borrowed.json` 에 적고 빌려 쓴다. 계획서 4-3 의 ⑦(알림 · 채널톡 · AS 접수 · 제품 목록 창구)을 기다리지 않아도 된다.
- `foms.core.jobs` 에 `enqueue_geocode_order_address` 가 이미 있다. 알림 도우미도 `foms.core.notify` 에 있다. needs 에서 그 두 줄을 지웠다.
- 주문 문서를 쓰는 자리가 사본만큼 늘어 `foms_order_mutation_writer_allowlist.json` 에 두 줄을 더하고 `test_rev_99.py` 의 기준 수를 34 에서 40 으로 올렸다. 옛 파일을 지울 때 도로 내린다.

## 남은 것

- 확인까지 끝난 작업은 m0 하나다. 나머지는 위 '지금'을 본다.
- 바탕을 기다리는 것: 설정 한 줄을 잠그고 읽고 쓰는 창구. 세 파일(`partner_admin/service/statement_profile.py` · `partner_bills/service/statement_reminder.py` · `width_presets.py`)이 `SystemSetting` 을 바로 쓴다. 계층 규칙은 예외를 적어 넘길 수 없어, 이 창구가 생기기 전에는 `clean_area.py` 가 두 덩이에서 종료 1 이다.

## 안내서에서 막히거나 모호했던 것 (12-25)

막힌 것
1. '끝났다는 기준'에 든 `in_step.py` 가 바탕에 없다. 올라올 때까지는 옛 파일이 옮긴 뒤로 바뀌었는지 `git diff` 로 본다.
2. '끝났다는 기준'은 `compare_area.py … all` 이 모두 같음인데, 이 컴퓨터에는 `FOMS_CDN_SHELF` 가 없어 화면 모양 견주기를 믿을 수 없다. 덩이마다 이 항목은 '전체 총괄이 확인할 것'으로 남는다.
3. `partner_portal` 은 협력사 계정만 쓰는 화면이라 스위치의 '관리자만' 단계에서 새 코드로 갈 길이 없다. `area_switch.py` 가 대신 들어간 세션을 관리자로 봐야 한다(`partner-needs.tsv` 첫 줄). 만드는 데는 걸리지 않고, 운영에서 켤 때 걸린다.

모호한 것
4. 계획서와 안내서가 바탕 파일을 고쳐도 되는지를 다르게 적었다. 위에 적은 대로 안내서를 따랐다.
5. `<구역>` 이 두 뜻으로 쓰인다. 진행 글과 `moves` 폴더는 구역 묶음(`partner`)인데, `clean_area.py` 는 `borrowed.json` 을 스위치 이름의 폴더(`tools/qa/moves/partner_admin/`)에서 찾는다. 도구가 읽는 자리에 두겠다.
6. 계획서는 이 구역의 주소를 79개로, 기능 목록 `partner.md` 는 82개로 센다. 목록에는 출고 구역의 `foms/api/shipment/partner_request.py` 주소 셋이 더 들어 있다. 계획서를 따라 셋은 출고 구역 몫으로 본다.
