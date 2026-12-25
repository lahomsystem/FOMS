# 바탕이 내주는 이름

구역 코드를 쓰는 사람(총괄 · 서브에이전트)이 코드를 쓰기 전에 읽는다. **언제 쓰는지와 조심할 것**만 적었다. 부르는 법은 그 파일에 있다. 여기 없는 옛 `foms.services.*` 는 옛 자리에서 그대로 부른다.

## 구역 달기와 스위치

| 이름 | 언제 | 조심할 것 |
|---|---|---|
| `NEW_VIEWS` (`routes/__init__.py`) | 옛 주소에 새 함수를 달 때 | 옛 함수의 로그인 · 권한 확인은 따라오지 않는다. 새 함수에 모두 적는다. 빠뜨리면 로그인하지 않은 사람에게 열린다 |
| `BLUEPRINTS` (같은 파일) | 옛 주소가 없는 새 주소 | 새 코드가 켜진 사람에게만 답하고, 아니면 404 다. 옛 주소가 이미 받는 길을 가로채거나 모든 화면에 걸리는 고리(`before_app_request` 따위)를 달면 그 구역이 통째로 안 달린다 |
| `area_is_new("<스위치>")` | 옛 템플릿 · 셸에서 새것과 옛것을 가를 때 | 이름이 틀려도 오류가 나지 않고 늘 거짓이다 |
| `uses_new_offline("<스위치>", db)` (`foms/platform/area_switch.py`) | 워커 · 밤 작업 | '모두'일 때만 참이다. '관리자만'은 옛 코드다 |
| `foms/core/area.py` 의 `uses_new("<스위치>")` | 옛 함수 맨 위에 두 줄로 거는 문. 돈 셈 · 저장처럼 함수 단위로 갈아 끼울 때 | `if uses_new("<스위치>"): return 새함수(…)` 로 적는다. 한 작업은 끝까지 한쪽으로만 간다. 요청 밖에서는 '모두'일 때만 참이다. 워커의 일감이나 요청 없이 돌리는 시험은 같은 파일의 `with one_job():` 으로 감싼다. 소켓 처리기(`foms/services/notifications/realtime_notifications.py`)와 `run_cpu` · `run_cpu_dedicated` 에 맡긴 함수 안에서는 부르지 않는다. 소켓은 연결이 끊길 때까지 처음 정한 쪽에 머물고, 맡긴 함수는 맡긴 쪽과 다른 코드로 갈 수 있다 |

- 스위치는 `foms/areas/<스위치>/__init__.py` 가 있는 폴더마다 하나 생긴다. 화면만 있고 서버 코드가 없는 덩이도 이 폴더는 있어야 한다.
- 관리자가 다른 계정으로 대신 들어가 있어도 '관리자만' 단계에서 새 코드가 나온다. 협력사 · 시공 기사처럼 관리자가 직접 못 보는 화면은 이렇게 본다.
- 구역 폴더 이름은 이미 있는 옛 `templates/<이름>/` 과 같으면 안 된다(`admin` · `orders` · `production` 따위). 검사 도구가 옛 템플릿까지 새 코드로 센다.

## 서버 (`foms/core/`)

| 이름 | 언제 | 조심할 것 |
|---|---|---|
| `auth` 의 `login_required` · `role_required` · `current_user` · `get_request_user` · `check_password` · `user_team` · `ROLES` · `TEAMS` | 사람과 역할 | `log_access` 는 옛 `foms.web.auth` 의 것과 같다. **부르면 그때까지 쓴 것이 모두 커밋되고 설정 잠금도 풀린다.** 그래서 저장을 마친 뒤에 부른다. 함께 저장하거나 함께 되돌려야 하면 `auto_commit=False` 로 부른다 |
| `settings` 의 `saved_setting` · `read_setting` · `locked_setting` · `write_setting` | 저장해 둔 설정 | `saved_setting` · `locked_setting` 은 `.value` 와 `.version` 을 함께 준다(줄이 없으면 None 과 0). 화면에 판 번호를 내줄 때는 `saved_setting`, 고쳐 쓸 때는 `locked_setting` 으로 읽는다. `read_setting` 은 dict 설정에만 쓰고, 다른 모양이면 `TypeError` 가 난다. 커밋과 되돌리기는 부르는 쪽이 한다 옛 코드가 읽을 때마다 DB 에서 새로 읽었으면 `saved_setting(db, 이름, fresh=True)` 로 적는다. |
| `write_setting(db, 이름, 값, expected_version=…, description=…)` | 설정 저장 | 화면이 보낸 판 번호는 숫자로 바꿔 넘긴다. 번호가 다르거나 None 이면 `SettingConflictError`(409). 옛 코드가 428 을 주던 자리는 구역 코드가 먼저 막는다. 화면 없이 도는 뒷일만 `expected_version` 을 아예 적지 않는다. `description` 은 새 줄에만 적힌다 |
| `settings` 의 `env_text` · `env_bool` · `data_file` · `is_production` | 환경 값 · 함께 배포되는 자료 파일 | 구역 코드는 `os.environ` 을 직접 읽지 않는다. `env_bool`(`flag` 도 같다)은 빈 글자를 꺼짐으로 본다. 옛 코드 네 곳은 뜻이 달라 그대로 바꾸면 안 된다: `files/cpu_offload.py`(끄는 말이 아니면 켜짐) · `handoff_learning_photos.py`(0 만 아니면 켜짐) · `channel_security.py`(false 만 아니면 켜짐) · `channel_integration.py`(true 글자일 때만 켜짐). 이 넷은 `env_text` 로 읽고 옛 셈을 그대로 옮긴다 |
| `company.current_company()` | 회사마다 다른 값(브랜드 이름 · 채널 번호 · 상담 여는 시각 `brands`, AI 가 말하는 브랜드 `ai_brand`, 기본 발주사 `default_orderer`, 제2공장 이름 `factory2_label`, 고객팀 짧은 이름 `cs_team_short`) | 함수 안에서 부른다. 템플릿에서도 `current_company()` 로 읽는다. 발주사가 똑같은지 볼 때는 `default_orderer`, 이름이 들어 있는지 볼 때는 `brand_keyword` 다. 없는 값은 구역에 적지 말고 `-needs.tsv` 에 적는다 |
| `clock` 의 `parse_datetime_utc` · `parse_iso_as_utc` · `coerce_date` · `md_hm` | 저장된 글자를 시각이나 날짜로 바꿀 때 | 닮았지만 서로 다르다. `parse_iso_as_utc` 는 UTC 로 바꾸지 않고, `coerce_date` 는 시간대를 보지 않고 날만 뗀다. 옛 함수가 하던 것과 같은 것을 고른다 |
| `auth.event_actor_and_source` | 주문 이력에 누가 어느 길로 했는지 남길 때 | 옮길 표의 `keep_calling` 에 `"foms.services.order_date_sync:_resolve_event_actor_and_source": "foms.core.auth:event_actor_and_source"` 를 적는다 |
| `ai` | 클로드와 Voyage 를 부를 때 | `from foms.core import ai` 로 가져와 `ai.new_client()` 처럼 부른다. 이름만 따로 가져오면 시험의 가짜가 먹지 않는다. 오류의 원인이 `ai.NEVER_SENT` 이면 한 글자도 안 나간 것이라 다시 불러도 돈이 두 번 들지 않는다. `EmbedUnavailable` 은 부르는 함수가 있는 자리의 것을 잡는다 |
| `threads` 의 `Lock` · `Event` · `as_completed` 따위 | 옛 코드가 스레드를 쓰던 자리를 그대로 옮길 때 | 새로 짜는 코드는 대기열(`jobs`)에 맡긴다 |
| `db` 의 `hold_lock(db, "이름")` | 서버 여러 대 가운데 한 곳만 할 일 | 못 쥐면 기다리지 않고 거짓을 준다. 이름은 옛 잠금 이름에서 `foms:` 를 뺀 것이다. `foms:` 로 시작하지 않는 옛 잠금 넷(`erp-draft:` · `as-upload-anchor:` · `regional_missing_alert_state` · `haud_consult_alert`)은 기다리는 잠금이라 바꾸지 않고 옛 코드를 그대로 옮긴다 |
| `memo.TimedMemo` | 몇 초 낡아도 되는 값 | 커밋한 뒤에 `forget` 한다. `forget` 은 그 프로세스에서만 잊는다(웹은 서버마다 프로세스가 둘이다). DB 객체는 담지 않는다. 옛 코드의 기억과는 따로다 |
| `memo.once_per_request("구역.이름", …)` | 요청 하나에서 여러 번 쓰는 값 | 이름은 모든 구역이 함께 쓰니 점 앞에 구역을 적는다. 저장한 뒤에는 옛 값이다 |
| `cache.cache_name` | 옛 Redis 이름이 `foms:` 로 시작할 때 | 옛 이름이 `foms:` 로 시작하지 않으면 옛 상수를 그대로 가져온다 |
| `cache.get_or_compute_dashboard_slice` | 현황판 캐시 | 옛 코드도 같은 칸을 읽으니 값의 모양을 바꾸지 않는다 |
| `cache` 의 비우기 함수 · 보관 시간(`TTL_…`) · 칸 이름(`KEY_VERSION`) · `RedisError` | 옛 `dashboard_cache` 를 부르던 자리 | 이름이 모두 있으니 `keep_calling` 에 `"foms.services.common.dashboard_cache": "foms.core.cache"` 한 줄이면 된다 |
| `jobs.enqueue_*` · `enqueue_named` | 뒤에서 할 일 | 커밋한 뒤에 부른다. 거짓이면 안 들어간 것이다. 두 번 넣는 것은 부르는 쪽이 막는다 |
| `jobs.run_cpu` | 그림처럼 무거운 셈 | 그 안에서 DB · `g` · 회사 번호를 쓰지 않는다 |
| `notify` · `notify_people` | 알림 | 줄 만들기 → `fan_out_new_notification` → 커밋 → 푸시 · 실시간 · 배지 차례다 |
| `channeltalk` | 채널톡으로 글 보내기 | 시험에서는 이 한 자리만 가짜로 바꾸면 된다 상담과 파일을 읽을 때는 `open_api_get` 을 쓴다. |
| `alimtalk` | 손님에게 알림톡을 보낼 때 | 알림 구역의 새 코드는 부르지 않는다. 옛 파일이 새 코드를 부르게 되면 끝없이 돈다 |
| `address` 의 `FOMSAddressConverter` · `geocode_order_address` | 주소를 좌표로 바꾸거나 거리를 잴 때 | `geocode_order_address` 는 쓰던 DB 연결까지 닫는다. 고친 것은 먼저 저장하고, 읽어 둔 주문은 다시 읽는다. 기다릴 필요가 없으면 `jobs.enqueue_geocode_order_address` 에 맡긴다 |
| `files` | 파일 저장소와 파일 주소 | 저장소는 `get_storage()` 로 얻는다. 올리기도 그 안의 `upload_file` 이다 |
| `order_doc` 의 `editing` | 주문 문서 고치기 | `execute_order_mutation` 안에서만 부른다 |

**`cache` · `channeltalk` · `files` · `jobs` · `notify` 의 문은 부를 때마다 옛 함수를 다시 찾아 부른다.** 그래서 두 가지가 달라진다.
- 옮길 표의 `keep_calling` 에 문을 적는다. 예: `"foms.services.jobs.queue": "foms.core.jobs"`. 적으면 `same_code` 가 '표대로만 다름'으로 보고, 안 적으면 '부르는 것이 다름'으로 본다.
- 시험에서 옛 자리의 함수를 가짜로 바꾸면, 문으로 불러도 가짜가 불린다. 문의 함수가 옛 함수와 같은 것인지 `is` 로 견주는 시험은 틀린다.

## 화면 (`frontend/shell/`)

| 이름 | 언제 | 조심할 것 |
|---|---|---|
| `start.startScreen` | 화면 시작 | 두 번째 칸에는 옛 화면 전용 스크립트만 남기는 이름을 적는다 |
| `api.getData` · `postData` | 답이 `{success, data}` 일 때 | `data` 칸이 없거나 0 이면 거절로 본다. 실패를 던지지 않는 `getReply` 도 같다. 옛 주소 셋 가운데 하나쯤은 `data` 가 없으니 답을 먼저 보고, 없으면 `getWhole` 로 답을 통째로 받는다 |
| `api.reasonText` · `reasonOrStatus` | 서버가 준 까닭을 화면에 보일 때 | `String()` 으로 꺼내지 않는다. 서버 오류 답은 까닭이 묶음으로 온다 |
| `send.send` | 저장 | JSON 이면 `Content-Type` 을 직접 적는다. 15초가 지나면 끊는다. 부를 때마다 새 열쇠를 붙이니, 같은 저장을 다시 보낼 때는 처음 열쇠를 `headers` 에 적는다 |
| `screen.listenWhileShown` | 화면이 떠 있는 동안 듣기 | `onSwapped` 는 이 화면을 떠날 때도 불린다 |
| `screen.announceChange` | 저장한 뒤 목록을 다시 받게 할 때 | 목록을 못 받아도 던지지 않는다 |
| `screen.stopWhenRemoved` | `onNotification` · `onBadge` · `whenOffered` 를 쓸 때 | 묶지 않으면 화면을 떠난 뒤에도 계속 듣는다 |
| `hub.offer` · `ask` · `whenOffered` | 구역끼리 창을 빌려줄 때, 옛 스크립트가 부르는 이름을 이어 줄 때(`forOldScripts`) | 이름은 `Foms` 로 시작한다. 화면 요소를 붙들지 않는다. 옛 스크립트가 `let` · `const` 로 만든 것은 못 찾는다 |
| `shared-scripts` 의 `toast` · `openBigPhotos` · `showModal` | 알림 줄 · 사진 크게 보기 · 창 | – |
| `bridges/*` | 아직 옛 스크립트인 것(까닭 묻기 · 주문 상세 · 사진 올리기 · 셸 · 도면 보기 · 그림을 파일로 저장)을 부를 때 | 주인 구역이 새로 만들면 이 파일만 바뀐다 `save-image.saveImage` 는 저장 스크립트가 없는 화면이면 false 를 돌려주고, 저장하지 못하면 화면에 보일 까닭을 던진다 |

## 바탕에 바란 것과 답

총괄들이 `docs/plans/areas/<구역 묶음>-needs.tsv` 에 적은 것에 답한다. 바탕을 합칠 때마다 이 절을 본다.

| 바란 것 | 답 |
|---|---|
| 셸 · 옛 템플릿에서 새것과 옛것을 고르는 줄 | 직접 넣는다. `AREA_MOVE_GUIDE.md` 1절의 '갈림 줄' |
| 새 템플릿 미리 데우기(`template_warm.py`) | 구역을 합칠 때 전체 총괄이 넣는다. 이름은 `-needs.tsv` 에 적어 둔다 |
| 환경 값(`CHANNEL_DESK_URL` · 서명 열쇠) 읽기 | `foms.core.settings.env_text("이름")` |
| 역할로 막기 · 역할과 팀 이름표 · 비밀번호 확인 | `foms.core.auth` 에 있다. 새 비밀번호를 정하는 것은 옛 `foms.services.security` 를 그대로 부른다 |
| 설정 한 줄 잠그고 쓰기 | `foms.core.settings` 의 `locked_setting` · `write_setting` |
| 보안 기록을 같은 저장 묶음에 더하기 | 구역의 `queries/` 에 둔다. 따로 저장해도 되는 기록은 `log_access` |
| 요청 밖에서 스위치 묻기 · 대신 들어간 세션을 관리자로 보기 | 들어 있다 |
| 파일 올리기 | `foms.core.files.get_storage().upload_file`. 사진 줄이기 · 크기 한도 같은 `foms/api/files` 의 것은 `borrowed.json` 에 적고 빌린다 |
| 첨부 신호 · AS 접수 · 견적 제품 목록 · 초안 첨부 지우기 | 주인 구역이 옮길 때까지 `borrowed.json` 에 적고 빌린다 |
| 채널톡 방에 글 보내기 | 채널톡으로 바로 보내는 것은 `foms.core.channeltalk`. `run_manual_push` 는 `borrowed.json` 에 적고 빌린다 |
| 협력사 문(`partner_required` 따위) · 주소를 좌표로 바꾸기 · 길 찾기 · 엑셀 쓰기 | 옛 `foms/services` 자리에서 그대로 부른다 |
| 시험에서 바깥으로 나가는 것 막기 | 모든 시험에서 저절로 막힌다. 나가려 한 시험은 실패하고 어디로 가려 했는지 표로 나온다. 견주기 서버도 같다 |
| 저장하는 주소가 감사 기록을 남기는지 세는 도구가 새 구역도 보게 하기 | 지금도 `foms/` 전체를 훑지만, `NEW_VIEWS` 의 함수에는 주소 꾸밈이 없어 세지 않는다. 옛 함수와 남긴 기록이 같은지는 같은 답 시험으로 본다 |
| 옛 코드가 바뀌면 빨개지는 검사 | `tools/qa/in_step.py` |
| 30일 동안 안 쓰인 주소 목록 | 저장소에 두지 않는다(누구나 본다). 전체 총괄이 사장님께 여쭙고, 빼기로 한 것이 생기면 여기에 적는다. 적힌 것이 없으면 모두 옮긴다 |
| 계획서에 나오는데 저장소에 없는 도구(`gen_…` · `unused_by_area.py`) | 계획을 세울 때 쓰고 버린 것이다. 만들어 둔 표를 그대로 쓴다 |
| 스위치가 없는 폴더(`production_base` 처럼 여러 스위치가 함께 쓰는 것) | `routes` 폴더를 두지 않으면 스위치가 생기지 않는다. 견주기와 시험은 그것을 부르는 스위치로 본다 |
