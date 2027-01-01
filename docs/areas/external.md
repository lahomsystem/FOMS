# 외부 연동 탭

지금 맞는 사실만 적는다. 바뀐 이력은 커밋에 있다. '확인 못 함'이라고 적은 것은 저장소만 보아서는 알 수 없는 것이다.

## 무엇에 쓰고 누가 쓰나

화면 하나가 아니라, 회사 밖이나 직원 휴대폰으로 오가는 것을 모은 탭이다. 넷으로 나뉜다.

| 구역 | 하는 일 | 누가 쓰나 |
|---|---|---|
| 네이버 | 네이버 주문을 모아 우리 주문에 붙이고, 발주확인 · 발송처리 · 취소 · 반품을 네이버로 보낸다 | 네이버 주문을 맡은 직원, 관리자 |
| 채널톡 | 영발 · 실측 · 발주 · 도면방 · AS · 견적서를 직원 단체방에 올리고, 채널톡에서 온 글을 받는다 | 영업 · CS · 도면팀 |
| 알림 | 종 알림, 휴대폰 푸시, 급한 호출, 공지, 알림톡 | 모든 직원 |
| 파일 · 공유 링크 | 주문 첨부를 올리고 보고, 도면과 계약서를 손님께 링크로 보낸다 | 모든 직원, 손님(로그인 없이) |

## 주소

| 주소 | 하는 일 |
|---|---|
| `/admin/naver-ingest` · `/admin/naver-ingest/triage` | 네이버 수집 상태 · 네이버 작업대 |
| `/api/channel/push-manual` · `/push-preview` · `/push-estimate` | 채널톡으로 보내기 · 미리보기 · 견적서 그림 보내기 |
| `/api/channel/webhooks` · `/api/channel/functions/v1` | 채널톡이 우리를 부르는 자리 |
| `/erp/api/notifications` 와 그 아래 `/push` · `/erp/api/urgent-call` | 종 알림 · 휴대폰 푸시 · 급한 호출 |
| `/admin/notices` · `/api/notices` | 공지 쓰기 · 읽기 |
| `/api/kakao/alimtalk/…` · `/admin/alimtalk-failures` | 실측 알림톡 미리보기와 보내기 · 못 간 알림톡 |
| `/s/…` | 손님이 여는 공유 링크 |
| `/api/orders/<주문 번호>/attachments` · `/api/files/…` | 첨부 · 파일 보기와 내려받기 |

## 주요 파일

| 구역 | 옛 코드(직원이 지금 쓰는 것) | 새 코드(꺼 놓은 것, `foms/areas/` 아래) |
|---|---|---|
| 네이버 | `foms/services/integrations/naver_commerce/` · `foms/web/admin/naver_ingest.py` | `naver` · `naver_desk` · `naver_act` · `naver_dock` |
| 채널톡 | `foms/api/channel/` · `foms/services/channel_*.py` · `foms/services/security/channel_order/` | `channel_push` · `channel_inbound` |
| 알림 | `foms/services/notifications/` · `foms/api/notifications/` · `foms/api/notices/` · `foms/api/kakao/` | `alerts` · `notify` · `notice_board` · `alimtalk` |
| 파일 · 공유 링크 | `foms/api/share.py` · `foms/services/share_consult.py` · `foms/api/files/` · `foms/services/files/` | `files` · `attachments` · `share` |

- 채널톡으로 나가는 통로(`channel_client.py` · `channel_send.py` · `channel_memo.py`)는 11조(공용) 파일이다. 새 코드도 `foms/core/channeltalk.py` 를 거쳐 이 파일을 그대로 부른다. 고치기 전에 총괄에게 알린다.
- 시험: `tests/domains/` 의 `test_channel_*` · `test_notify_*` · `test_share_*`, 새 코드는 `tests/areas/` 와 `tests/frontend/` 의 같은 이름 폴더다. 구역마다 돌릴 시험은 `tools/qa/test_lists/` 에 적혀 있다.
- 기능 목록은 `docs/plans/areas/` 의 `naver.md` · `channel.md` · `notices.md` · `files.md` 다. 크니 필요한 곳만 찾아 읽는다.

## 채널톡이 나가는 길

모든 길이 `channel_client.ensure_target_allowed` 를 지나야 채널톡에 닿는다.

| 부르는 함수 | 무엇이 나가나 | 부르는 곳 |
|---|---|---|
| `send_group_message` | 직원 단체방 글과 파일 | 영발 · 실측 · 발주 · 도면방 · 담당자 개인방 · AS · 견적서, 마법사 초안, 긴급 실측, 도면 빠짐 · 재제작 알림, 협력사 주문 삭제, 주문 접수 실패 회신 |
| `send_user_chat_message` · `send_user_chat_buttons` | 손님 상담 글, 단추 글 | 손님이 상담에 확인코드를 보냈을 때의 도면 · 계약서 링크 |
| `label_user_chat` | 상담에 손님 이름과 설명 적기 | 위와 같음 |
| `send_public_bot_message` · `send_private_memo` | 상담 AI 의 답과 내부 메모 | 상담 AI(10조) |

## 스위치와 지금 상태

- `FOMS_CHANNEL_SEND_ALLOWLIST`: 스테이징에서 글을 받아도 되는 방과 상담 번호를 쉼표로 적는다. 없거나 비어 있으면 스테이징에서는 아무 데도 보내지 않는다. 운영에서는 읽지 않는다. 번호는 Railway 변수에만 넣고, 글을 보내는 서비스(web · WORKER · SIDEFX)마다 넣는다. 지금 들어 있는지는 확인 못 함.
- `FOMS_CS_MEMO_TEST_CHAT_IDS`: 상담 AI 가 쓰는 시험 상담 번호다. 상담 AI 의 글은 여기에 적은 상담으로만 나간다.
- `FOMS_OUTBOUND_MSG_ALLOWLIST`: 스테이징에서 알림톡과 문자를 받아도 되는 전화번호다.
- `CHANNEL_GROUP_…`: 종류마다 보낼 단체방 번호다. 스테이징에도 직원들이 쓰는 실제 방 번호가 들어 있다.
- `FOMS_PARTNER_MEASURE_CATCH_UP`: 빠진 협력사 영발을 챙겨 보낸다. 적지 않으면 운영에서만 켜진다.
- 새 코드 스위치는 `/admin/area-switches` 에서 켠다. 스테이징에는 모두 올라가 있고 꺼 두었다고 `docs/AI_STATUS.md` 12월 31일 '코드 전면 재작성' 줄에 적혀 있다. 실제 값은 DB 에 있어 확인 못 함. 운영에는 이 탭의 새 코드가 아직 없다.

## 꼭 지킬 규칙과 이유

1. **스테이징에서는 허용한 방으로만 채널톡을 보낸다.** 방 번호와 열쇠가 운영과 같아서, 막지 않으면 시험 주문이 직원 단체방에 올라간다.
2. **스테이징인지는 Railway 프로젝트 이름으로 가린다.** Railway 환경 이름은 스테이징도 `production` 이라 쓸 수 없다. 이름이 `-PRODUCTION` 으로 끝나면 `FOMS_ENV` 가 무엇이든 운영, `-DEV` 로 끝나면 스테이징이다. 둘 다 아니면 `FOMS_ENV` 가 `staging` 일 때만 막는다. 모를 때 막으면 운영 알림이 끊기기 때문이다.
3. **막힌 글(`test_server_blocked`)은 다시 보내지 않는다.** 뒤에서 저절로 보내는 코드를 만들면 이 값을 보고 끝낸다. 본보기는 `measure_same_day_delivery.py` 다.
4. **채널톡에 쓰는 요청을 새 파일에 만들지 않는다.** 만들면 `tests/domains/test_channel_send_guard.py` 가 걸린다.
5. **받았는지 모르는 글은 저절로 다시 보내지 않는다**(`may_have_been_sent`). 다시 보내면 같은 글이 두 번 올라간다.
6. **네이버 발송처리는 본품부터, 취소와 반품은 추가구성상품부터 보낸다.** 네이버가 정한 순서다. 되돌릴 수 없는 승인 · 거부는 보내기 직전에 네이버에서 다시 읽는다.
7. **옛 코드를 고치면 새 코드도 함께 고친다.** `python -X utf8 tools/qa/in_step.py` 가 적어 주는 명령으로 장부에 적는다.

## 전에 문제가 생겼던 곳

- **스테이징의 시험 주문이 직원 단체방에 [긴급 실측] 으로 올라갔다**(1-01). 채널톡만 스테이징을 가려 막는 곳이 없었다.
- **협력사 영발이 빠졌다**(12-29에 고침). 사진 전송이 끊기면 영발까지 나가지 않았다. 이제 서버가 챙겨 보낸다.
- **네이버 취소 승인이 중간에 어긋났다**(12-31에 고침, 운영 #1478).
- **채널톡 단추를 동시에 누르면 같은 글이 두 번 나갔다**(9-09). 보내기 전에 주문마다 잠근다.
- **채널톡이 401 로 거절했다**(8-27). 죽은 토큰을 버리고 한 번만 다시 받는다.
- 네이버 쪽에 남아 있는 결함은 `docs/plans/areas/naver-progress.md` 의 '옛 코드의 결함' 절에 모여 있다.

## 확인하는 법

명령 앞에는 모두 `. /tmp/foms-env.sh;` 를 붙인다. 시간은 클라우드 컴퓨터(CPU 넷)에서 잰 것이다.

| 무엇을 보나 | 명령 | 걸린 시간 |
|---|---|---|
| 스테이징 채널톡 막음 | `python -m pytest -q -p no:cacheprovider tests/domains/test_channel_send_guard.py tests/domains/test_measure_same_day_delivery.py` | 10초 안쪽 |
| 옛 코드와 새 코드가 맞는지 | `python -X utf8 tools/qa/in_step.py` | 1분 |
| 채널톡 · 공유 링크 · 상담 AI 와 규칙 시험 | `python -m pytest -q -n 4 -p no:cacheprovider $(grep -hv '^#' tools/qa/test_lists/{channel_push,channel_inbound,share,assistant}.txt \| sort -u) tests/contracts` | 3분 |

- 네이버 · 알림 · 파일은 같은 명령에서 목록 이름만 바꾼다(`naver` · `naver_desk` · `naver_act` · `naver_dock` · `alerts` · `alimtalk` · `notice_board` · `files` · `attachments`). 걸리는 시간은 재지 않았다.
- `tests/postgres/test_cs_case_memory_pg.py` 의 시험 하나는 클라우드 컴퓨터의 DB 지역 설정이 달라 늘 실패한다. 고친 것과 상관없다.
- 채널톡 · 알림톡 · 문자는 실제로 보내서 확인하지 않는다. 시험에서는 가짜로 바꿔 끼운다.

## 지금 하는 것과 다음에 할 것

- 1월 1일 현재 고치고 있는 것은 없다.
- 남은 것: 스테이징에서 막힌 글을 사람이 눌러 보냈을 때, ERP 화면에는 '채널톡 API 오류: 스테이징에서는…', 협력사 화면에는 '잠시 뒤 다시 시도'라고 나온다. 스테이징에서만 보이는 글이라 두었다.
- 남은 것: 스테이징에서 `FOMS_PARTNER_MEASURE_CATCH_UP` 을 일부러 켜면, 막힌 협력사 영발을 하루에 여덟 번까지 다시 시도한다. 글은 나가지 않는다. 고칠 파일은 협력사 탭(8조)이 맡는다.

## 실제 기기로 사람이 볼 것

- 아이폰과 안드로이드: 카카오톡 안에서 손님 링크 열기, 도면과 계약서 저장하기
- 아이폰: 사진 여러 장 올리기(HEIC), 휴대폰 푸시를 눌렀을 때 맞는 화면이 열리는지
