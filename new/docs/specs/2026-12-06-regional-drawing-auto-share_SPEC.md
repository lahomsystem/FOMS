# 지방 주문 도면 나오면 도면+계약서 바로 보내기

작성일 2026-12-06 · 상태 승인(12-06), 구현 중 · 시안 https://claude.ai/artifact/SSFgXrT3UXeRexKjpqZPcb

## 1. 무엇을 만드는가

지방 주문은 도면팀이 도면을 영업에게 넘기는 순간, 주문 화면의 [도면+계약서 발송] 단추를 누른 것과 똑같이 고객에게 알림톡을 저절로 보낸다. 지방 주문 대시보드에는 보냈다는 표시를 붙인다. 발주사가 하우드 쪽이면 고객 상담이 하우드 채널톡에 열리므로 따로 표시한다. 처음이 아닌 도면은 저절로 보내지 않고 관리자에게 물어본다.

### 1.1 사장님이 정한 것(12-06)

| 물음 | 답 |
| --- | --- |
| 표시 모양 | 시안 A. 상태 칸 '진행 중' 아래에 배지 |
| 보내는 범위 | 지방 주문(`Order.is_regional`)만. 협력사 주문은 지금처럼 보내지 않음 |
| 보내는 때 | 도면팀이 도면을 넘긴 순간(영업 확인 전) |
| 처음 도면 | 바로 보냄 |
| 수정 요청 뒤 다시 넘긴 도면 | 저절로 보내지 않음. 관리자에게 "다시 보낼까요?"를 물음 |
| 사진 › 도면 칸에 직원이 직접 올린 파일 | 저절로 보내지 않음. 관리자에게 물음 |
| 묻는 곳 | 지방 주문 대시보드 관리자 화면 + 관리자 휴대폰 알림. 도면팀·영업 화면에는 안 뜸 |

### 1.2 화면

상태 칸 '진행 중' 배지 아래에 차례로 붙는다(시안 A). 상차 예정·설치 예정 구역의 상태 칸에도 같은 줄을 붙인다.

- **보냄**: 초록 `✓ 도면·계약서 보냄 12/06 14:20`. 사람이 단추로 보낸 것도 같이 보인다. 마우스를 올리면 저절로/직접, 계기(도면팀 넘김·관리자 확인), 받는 번호 끝 네 자리, 고객이 [문서 받기]를 눌렀는지가 나온다.
- **하우드 채널톡**: 보라 `하우드 채널톡에서 확인`. 보낸 주문 가운데 알림톡 브랜드가 하우드(`ka.resolve_brand` = `HAUD`)인 것에만 붙는다. 지금 규칙상 발주사 이름에 '라홈'이 없으면 모두 하우드로 나간다.
- **보내는 중**: 노랑 `보내는 중`.
- **못 보냄**: 빨강 `못 보냄 · 휴대폰 번호 없음` 같은 이유 한 마디. 관리자에게만 [다시 보내기] 단추가 보인다.
- **물어봄**: 노랑 `고친 도면 나옴 · 아직 안 보냄` 또는 `직접 올린 도면 · 아직 안 보냄`과 [보낼까요?] 단추. 관리자에게만 보인다. 단추를 누르면 시안 네 번째 탭과 같은 창이 뜬다(고객 이름, 주문 번호, 하우드 여부, 처음 보낸 날, 몇 번째 수정인지, 받는 번호). [보내지 않음]을 누르면 물음이 사라지고, [보내기]를 누르면 지금 단추와 같은 내용이 나간다.

### 1.3 관리자 휴대폰 알림

물음이 생기면 관리자 전체(`target_role="ADMIN"`)에게 알림 한 건을 만들고 웹푸시를 보낸다.

- 제목 `고객에게 다시 보낼까요? · <가림>(6235)`, 본문 `수정 요청 뒤 고친 도면이 들어왔습니다. 지방 주문 대시보드에서 보낼지 정해 주세요.` 직접 올린 경우 본문은 `도면 칸에 파일이 올라왔습니다.`로 시작한다.
- 처음 도면을 저절로 보내다 실패해도 같은 방식으로 `고객에게 도면을 못 보냈습니다 · 박지훈(6240) · 휴대폰 번호 없음`을 보낸다.
- 누르면 `/regional_dashboard?search_query=<주문번호>`로 간다.

## 2. 코드 조사와 설계

| 확인 지점 | 확인한 내용과 설계 |
| --- | --- |
| `foms/api/drawing/erp_orders_drawing.py` `perform_drawing_transfer`(:181, 커밋 :530) | 도면팀이 넘기는 길(`/transfer-drawing` :603, 마법사 `/drawing-wizard/transfer-pending` wizard.py:1709)이 모두 이 함수로 모인다. 커밋 뒤에 이미 협력사 알림·썸네일·푸시 등록이 붙어 있으니 그 줄에 갈고리 하나를 더 붙인다. 실패해도 넘기기는 되돌리지 않는다(`partners/notify.py:116` `_after_commit` 틀). |
| `foms/services/orders/drawing_customer_send.py` `drawing_round_info`(:57) | `round`, `transfer_count`, `is_append`로 처음과 아닌 것을 가른다. **처음** = `round == 1 and transfer_count == 1`. 그 밖(수정본, 수정 요청 없이 한 번 더 넘긴 것, 생산 단계 바로 반영)은 모두 **물어봄**. |
| `foms/api/files/order_routes.py` :378(커밋 :493), `direct_upload.py` :204(커밋 :297) | 사진 › 도면 칸 업로드. `OrderAttachment(category='drawing')`만 남고 주문의 도면 상태는 안 바뀐다. 지방·비협력사 주문이면 커밋 뒤 **물어봄**만 만든다. 한 번에 여러 장 올려도 물음은 하나로 묶는다. |
| `foms/api/share.py` `api_share_create`(:835) · `api_share_send_alimtalk`(:1539) | 두 라우트 몸통에 발송이 들어 있고 `session`·`url_for`에 기댄다. :1574~1701을 `send_bundle_alimtalk(order, *, actor_user_id, trigger)`로 떼어 내고 라우트는 얇게 감싼다. 앞선 예 `foms/api/share_sms_fallback.py`처럼 `foms/api` 안에 두고 워커가 부른다. 워커에서 링크 주소를 만드는 법은 구현 첫 단계에서 확인한다(앱 컨텍스트 + 바깥 주소 설정). |
| `SHARE_ALIMTALK` 이벤트(:1632) · 아웃박스 중복 막기(:1631~1657) | 지금 중복 막기는 `share_id` 단위 5초 칸이라 새 토큰마다 뚫린다. 자동 발송은 아웃박스 `dedupe_key = regional_auto_share:<order_id>:r<round>:t<transfer_count>`로 주문·회차 단위로 막는다. 이벤트 payload는 지금 모양 그대로에 `auto: {trigger}`만 더해, 도면 탭의 "이번 회차 보냄" 표시와 맞춘다. |
| `foms/services/kakao_alimtalk.py` `resolve_brand`(:397) | 하우드 배지 판정에 그대로 쓴다. 보내는 서식 고르기(상담 먼저 → 버튼 2개 → 링크 1개)도 지금 그대로다. |
| `foms/services/notifications/push_sender.py` `_DEFAULT_P1_TYPES`(:128) | 새 알림 유형 `REGIONAL_SHARE_ASK`를 넣어야 푸시가 나간다. 운영·스테이징에 P1 유형을 env로 덮어쓴 값이 있으면 거기에도 넣는다(배포 전 확인). 만들기는 `app_expiry.py:132` 틀(Notification → `fan_out_new_notification` → 커밋 뒤 `enqueue_push_for_notification(db=)`). |
| `foms/web/measurement/dashboard.py` `regional_dashboard`(:735) | `drawing_ctas`처럼 주문 id → 표시값 사전을 미리 만들어 넘긴다. 새 빌더 `build_share_status(db, orders, current_user)`는 지방 주문 id 묶음으로 이벤트 한 번만 읽는다. 관리자 판정은 `erp_permissions._is_admin_user`. |

### 2.1 저절로 보내는 흐름

1. `perform_drawing_transfer` 커밋 뒤 갈고리가 조건을 본다: 스위치 켜짐, `is_regional`, 협력사 아님, 처음 도면, 이 회차에 이미 보낸 `SHARE_ALIMTALK`(직접 보냄 포함)가 없음.
2. 맞으면 아웃박스에 발송 일을 넣고 바로 돌아온다. 도면팀 화면은 기다리지 않는다.
3. 워커가 `send_bundle_alimtalk(trigger='drawing_transfer')`로 공유 링크를 만들고 보낸다. 발송한 사람은 비워 두고(시스템), 이벤트에 `auto`를 남긴다.
4. 실패하면 이벤트가 `failed`로 남고, 관리자 알림을 보낸다. 같은 회차를 다시 저절로 보내지는 않는다.
5. 처음이 아니면 2~4 대신 **물어봄** 이벤트(`REGIONAL_SHARE_ASK`, payload `{reason: revision|append|manual_upload, round, transfer_count}`)와 관리자 알림을 만든다.

### 2.2 물음 상태

`structured_data`에는 쓰지 않는다(JSONB를 건드리면 큰 주문이 느려진다). 이벤트로만 판정한다.

- 열린 물음 = 가장 최근 `REGIONAL_SHARE_ASK` 뒤에 `SHARE_ALIMTALK sent`도 `REGIONAL_SHARE_ASK_CLOSED`도 없는 것.
- [보내기] → `POST /api/regional-share/<order_id>/send`(관리자만) → `send_bundle_alimtalk(trigger='admin_ask', actor=관리자)`.
- [보내지 않음] → `POST /api/regional-share/<order_id>/dismiss`(관리자만) → `REGIONAL_SHARE_ASK_CLOSED`.
- [다시 보내기](실패 건)도 `/send`를 쓴다.
- 응답은 `{'success','data','error'}`. 화면 JS는 새 파일 하나(300줄 안), `fetch` try/catch, 창은 페이지 안 모달. 색은 `erp-pro.css`에 넣고 인라인 스타일은 쓰지 않는다.

### 2.3 켜고 끄기

`SystemSetting` 스위치 `regional_auto_share`(기본 꺼짐). 스테이징에서 켜고 실호출로 확인한 뒤 운영에서 켠다. 끄면 저절로 보내기와 물음 만들기가 모두 멈추고, 화면의 보냄 표시는 그대로 보인다.

## 3. 구현 전에 더 정한 것(12-06)

1. **못 보낸 건 [다시 보내기]**는 관리자에게만 보인다. 직원은 지금처럼 주문 화면 단추로 보낼 수 있다.
2. **수정 요청 없이 한 번 더 넘긴 도면**(빠진 장 추가 등)도 관리자에게 물어본다.

## 4. 시험과 확인

- 단위: 처음/수정본/추가 넘김/직접 업로드/협력사/지방 아님/스위치 꺼짐/이미 직접 보냄 → 보냄·물어봄·아무것도 안 함 판정 표.
- 중복: 같은 회차 넘기기 두 번, 워커 재시도 → 알림톡 한 번.
- 라우트: `/send`·`/dismiss` 관리자 아님 403, 협력사 주문 409.
- 대시보드: 지방 주문 100건에서 쿼리 수 +1 이하, `pre_push_smoke` 성능 가드 통과.
- 스테이징: `CLAUDE-TEST-` 주문에 `claude_master` 번호로 라홈·하우드 각 1건 실제 발송, 대시보드 배지·관리자 푸시를 Playwright로 찍어 확인. 운영은 스위치만 켜고 첫 실사용을 지켜본다.

## 5. 수정 범위

| 파일 | 변경 |
| --- | --- |
| `foms/api/share.py` + 새 `foms/api/share_bundle_send.py` | 발송 몸통 떼어 내기, 라우트는 감싸기만 |
| `foms/api/drawing/erp_orders_drawing.py` | 커밋 뒤 갈고리 한 줄 |
| `foms/api/files/order_routes.py`, `direct_upload.py` | 커밋 뒤 갈고리 한 줄 |
| 새 `foms/services/orders/regional_auto_share.py` | 판정·물음 이벤트·관리자 알림·대시보드 빌더 |
| 새 `foms/api/regional_share.py` + `foms/platform/blueprints.py` | `/send`·`/dismiss` |
| 워커 처리기(sidefx 아웃박스) | 발송 일 처리 |
| `foms/services/notifications/push_sender.py` | `REGIONAL_SHARE_ASK` P1 등록 |
| `foms/web/measurement/dashboard.py`, `templates/measurement/regional_dashboard.html`, `static/css/foundation/erp-pro.css`, 새 JS | 배지·단추·창 |
| `tests/domains/` | 위 시험 |
