# 바탕이 내주는 이름

구역 코드를 쓰는 사람(총괄 · 서브에이전트)이 코드를 쓰기 전에 읽는다. **언제 쓰는지와 조심할 것**만 적었다. 부르는 법은 그 파일에 있다. 여기 없는 옛 `foms.services.*` 는 옛 자리에서 그대로 부른다. 다만 `foms.services.jobs` 와 `foms.services.storage` 는 검사가 막으니 아래의 `jobs` · `files` 를 쓴다. 찾는 이름이 안 보이면 하려는 일(보안 기록 · 작은 그림 · 길 찾기)로 찾아본다.

## 구역 달기와 스위치

| 이름 | 언제 | 조심할 것 |
|---|---|---|
| `NEW_VIEWS` (`routes/__init__.py`) | 옛 주소에 새 함수를 달 때 | 옛 함수의 로그인 · 권한 확인은 따라오지 않는다. 새 함수에 모두 적는다. 빠뜨리면 로그인하지 않은 사람에게 열린다 |
| `BLUEPRINTS` (같은 파일) | 옛 주소가 없는 새 주소 | `NEW_VIEWS` 도 있는 구역이면 새 코드가 켜진 사람에게만 답하고, 아니면 404 다. **`BLUEPRINTS` 만 있는 구역에는 스위치가 없어서, 바탕에 합치면 바로 모두에게 열린다.** 감출 것이 있으면 구역 코드가 스스로 막는다. 옛 주소가 이미 받는 길을 가로채거나 모든 화면에 걸리는 고리(`before_app_request` 따위)를 달면 그 구역이 통째로 안 달린다 |
| `area_is_new("<스위치>")` | 옛 템플릿 · 셸에서 새것과 옛것을 가를 때 | 이름이 틀려도 오류가 나지 않고 늘 거짓이다 |
| `uses_new_offline("<스위치>", db)` (`foms/platform/area_switch.py`) | 워커 · 밤 작업 | '모두'일 때만 참이다. '관리자만'은 옛 코드다 |
| `foms/core/area.py` 의 `new_areas_mark()` | 열어 둔 탭에 스위치가 바뀐 것을 알리는 릴리스 값 | 그 사람에게 켜진 구역이 없으면 빈 글자다. 구역 코드에서 부를 일은 없다 |
| `foms/core/area.py` 의 `uses_new("<스위치>")` | 옛 함수 맨 위에 두 줄로 거는 문. 돈 셈 · 저장처럼 함수 단위로 갈아 끼울 때 | `if uses_new("<스위치>"): return 새함수(…)` 로 적는다. 한 작업은 끝까지 한쪽으로만 간다. 요청 밖에서는 '모두'일 때만 참이다. 워커의 일감이나 요청 없이 돌리는 시험은 같은 파일의 `with one_job():` 으로 감싼다. 소켓 처리기(`foms/services/notifications/realtime_notifications.py`)와 `run_cpu` · `run_cpu_dedicated` 에 맡긴 함수 안에서는 부르지 않는다. 소켓은 연결이 끊길 때까지 처음 정한 쪽에 머물고, 맡긴 함수는 맡긴 쪽과 다른 코드로 갈 수 있다 |

- 스위치는 `foms/areas/<스위치>/__init__.py` 가 있는 폴더마다 하나 생긴다. 내놓을 주소가 없어 `routes` 를 두지 않은 폴더도 마찬가지다. 새 주소(`BLUEPRINTS`)만 있는 폴더와, `HAS_SWITCH = False` 를 적은 폴더에는 생기지 않는다. 옛 코드에서 갈아 끼울 곳이 하나도 없는 폴더에는 이것을 꼭 적는다. 화면만 있고 서버 코드가 없는 덩이도 이 폴더는 있어야 한다.
- 관리자가 다른 계정으로 대신 들어가 있어도 '관리자만' 단계에서 새 코드가 나온다. 협력사 · 시공 기사처럼 관리자가 직접 못 보는 화면은 이렇게 본다.
- 구역 폴더 이름은 이미 있는 옛 `templates/<이름>/` 과 같으면 안 된다(`admin` · `orders` · `production` 따위). 검사 도구가 옛 템플릿까지 새 코드로 센다.

## 서버 (`foms/core/`)

| 이름 | 언제 | 조심할 것 |
|---|---|---|
| `auth` 의 `login_required` · `role_required` · `current_user` · `get_user_by_id` · `get_user_by_username` · `get_request_user` · `check_password` · `user_team` · `is_accounting_or_admin` · `ROLES` · `TEAMS` | 로그인과 역할로 막기, 사람 찾기, 역할과 팀 이름표 | 구역들이 옛 `foms.web.auth` 에서 부르던 이름은 모두 여기 있다. 옮길 표에는 `"foms.web.auth": "foms.core.auth"` 로 적고 `borrowed.json` 의 그 줄은 지운다. `foms.web.auth.routes` 에서 가져온 옛 파일이 있으면 `"foms.web.auth.routes": "foms.core.auth"` 를 그 위에 적는다(위에서부터 먼저 맞는 줄을 쓴다). `user_team` 에는 팀 글자가 아니라 사람을 넘긴다 |
| `auth` 의 `operator_required` · `is_platform_operator` · `OPERATOR_ROLES` | 백업 · 서버 상태 · 운영 승인처럼 회사 일이 아니라 프로그램 자체를 돌보는 화면 막기 | 지금은 관리자와 같은 사람이다. 여러 회사가 쓰게 되면 여기서 회사 관리자와 가른다. 막힌 사람에게 하는 일(안내 글 · 돌려보내기 · 보안 기록)은 `role_required` 와 같다 |
| `auth.log_access` | 보안 기록 남기기 | **부르면 그때까지 쓴 것이 모두 커밋되고 설정 잠금도 풀린다.** 그래서 저장을 마친 뒤에 부른다. 함께 저장하거나 함께 되돌려야 하면 `auto_commit=False` 로 부른다. 세션을 인자로 받은 함수에서는 그 세션을 `db=` 로 함께 넘긴다 |
| `settings` 의 `saved_setting` · `read_setting` · `locked_setting` · `write_setting` | 저장해 둔 설정(`SystemSetting`) | `saved_setting` · `locked_setting` 은 `.value` 와 `.version` 을 함께 준다(줄이 없으면 None 과 0). 화면에 판 번호를 내줄 때는 `saved_setting`, 고쳐 쓸 때는 `locked_setting` 으로 읽는다. 목록처럼 dict 가 아닌 설정은 `saved_setting(…).value` 로 읽는다. `read_setting` 은 dict 에만 쓰고, 다른 모양이면 `TypeError` 가 난다. 커밋과 되돌리기는 부르는 쪽이 한다 |
| `saved_settings(db, 이름들)` | 날마다 한 줄씩 쌓인 기록을 한 달 치 읽을 때 | 이름마다 값과 판 번호를 준다. 줄이 없는 이름은 빠진다 |
| `saved_setting(db, 이름, fresh=True)` | 옛 코드가 읽을 때마다 DB 에서 새로 읽던 자리 | 잠그지는 않는다. 그 줄을 고치기 전에 부른다. 고쳐 놓고 아직 DB 로 내려보내지 않은 것은 사라진다 |
| `write_setting(db, 이름, 값, expected_version=…, description=…)` | 설정 저장 | 화면이 보낸 판 번호는 숫자로 바꿔 넘긴다. 번호가 다르거나 None 이면 `SettingConflictError`(409). 옛 코드가 428 을 주던 자리는 구역 코드가 먼저 막는다. 화면 없이 도는 뒷일만 `expected_version` 을 아예 적지 않는다. `description` 은 새 줄에만 적힌다 |
| `settings` 의 `job_record` · `locked_job_record` · `new_job_record` | 밤 작업 같은 뒷일이 어디까지 했는지 적어 두는 줄 | 사람이 화면에서 고치는 설정에는 쓰지 않는다. 판 번호를 견주지도 올리지도 않는다. 줄이 아직 없으면 잠기지 않으니, 처음 만드는 일이 겹칠 수 있으면 부르는 쪽이 따로 막는다 |
| `settings` 의 `env_text` · `env_is_set` · `env_bool` · `data_file` · `is_production` | 환경 값 · 함께 배포되는 자료 파일 | 구역 코드는 `os.environ` 을 직접 읽지 않는다. `env_text` 는 빈칸뿐인 값을 없는 것으로 본다. 빈칸만 적힌 것과 안 적힌 것을 가려야 하면 `env_is_set` 을 함께 쓴다. `env_bool`(`flag` 도 같다)은 빈 글자를 꺼짐으로 본다. 옛 코드 네 곳은 뜻이 달라 그대로 바꾸면 안 된다: `files/cpu_offload.py`(끄는 말이 아니면 켜짐) · `handoff_learning_photos.py`(0 만 아니면 켜짐) · `channel_security.py`(false 만 아니면 켜짐) · `channel_integration.py`(true 글자일 때만 켜짐). 이 넷은 `env_text` 로 읽고 옛 셈을 그대로 옮긴다 |
| `company.current_company()` | 회사마다 다른 값(브랜드 이름 · 채널 번호 · 상담 여는 시각 `brands`, AI 가 말하는 브랜드 `ai_brand`, 기본 발주사 `default_orderer`, 제2공장 이름 `factory2_label`, 고객팀 짧은 이름 `cs_team_short`) | 함수 안에서 부른다. 템플릿에서도 `current_company()` 로 읽고, 화면 스크립트는 템플릿이 `data-*` 로 넘긴 값을 읽는다. 발주사가 똑같은지 볼 때는 `default_orderer`, 이름이 들어 있는지 볼 때는 `brand_keyword` 다. 지금은 두 값이 같아서 바꿔 써도 티가 나지 않는다. `ai_brand` 는 없을 수도 있다(None). 브랜드의 `code` 를 DB 열쇠에 넣을 때는 소문자로 바꾼다. 없는 값은 구역에 적지 말고 `-needs.tsv` 에 적는다 |
| `clock` 의 `parse_datetime_utc` · `parse_iso_as_utc` · `coerce_date` · `md_hm` | 저장된 글자를 시각이나 날짜로 바꿀 때 | 닮았지만 서로 다르다. `parse_iso_as_utc` 는 UTC 로 바꾸지 않고, `coerce_date` 는 시간대를 보지 않고 날만 뗀다. 옛 함수가 하던 것과 같은 것을 고른다 |
| `clock` 의 `now_kst` · `get_today_kst` · `now_utc_naive` · `to_utc_naive` · `format_datetime_kst` · `server_now` | 지금 시각, DB 에 넣을 시각, 화면에 보일 시각 | `server_now` 만 빼고 옛 `foms.services.datetime_kst` 와 같은 함수다. 옮길 표에는 `"foms.services.datetime_kst": "foms.core.clock"` 한 줄로 적는다. `parse_iso_date` 만 문에 없으니, 그것도 쓰는 파일은 이름마다 적는다. `server_now` 는 운영에서는 UTC, 개발 PC 에서는 한국 시각이라, 이미 그 시각으로 저장해 둔 자료와 맞출 때만 쓴다 |
| `auth.event_actor_and_source` | 주문 이력에 누가 어느 길로 했는지 남길 때 | 옮길 표의 `keep_calling` 에 `"foms.services.order_date_sync:_resolve_event_actor_and_source": "foms.core.auth:event_actor_and_source"` 를 적는다 |
| `auth.signed_in_value` | 저장하는 도중에 누가 했는지 알아낼 때 | 세션에 적힌 그대로라 숫자가 아닐 수도 있다. 사람까지 찾으려면 `current_user` 를 쓴다 |
| `browser` 의 `recall` · `remember` | 로그인한 브라우저가 작은 값을 기억해야 할 때(지금 쓰는 초안 번호 따위) | 세션 쿠키에 담기므로 번호 몇 개만 넣는다. `remember` 에 빈 값을 주면 지우고, 적힌 것과 같으면 쿠키를 다시 보내지 않는다. 요청을 처리하는 동안에만 부른다 |
| `realtime` 의 `live_socket` · `has_app_context` | 열려 있는 화면에 바로 신호를 보낼 때 | 알림을 보내려는 구역은 이 문이 아니라 `foms/areas/notify/service/shared.py` 의 함수를 부른다. 앱을 띄우지 않는 워커에서도 도는 코드는 먼저 `has_app_context` 로 묻는다 |
| `ai` | 클로드와 Voyage 를 부를 때 | `from foms.core import ai` 로 가져와 `ai.new_client()` 처럼 부른다. 이름만 따로 가져오면 시험의 가짜가 먹지 않는다. 오류의 원인이 `ai.NEVER_SENT` 이면 한 글자도 안 나간 것이라 다시 불러도 돈이 두 번 들지 않는다. `EmbedUnavailable` 은 부르는 함수가 있는 자리의 것을 잡는다 |
| `threads` 의 `Lock` · `Event` · `as_completed` 따위 | 옛 코드가 스레드를 쓰던 자리를 그대로 옮길 때 | 새로 짜는 코드는 대기열(`jobs`)에 맡긴다 |
| `db` 의 `get_db` · `db_session` | DB 세션 | 요청 안에서는 `get_db()`, 워커와 밤 작업처럼 요청이 없는 곳에서는 `db_session` 이다. `db_session` 은 다 쓰면 `db_session.remove()` 로 직접 닫는다 |
| `db.new_session` | 지금 하는 저장과 따로 커밋할 때 | `with new_session() as mine:` 으로 열어 꼭 닫는다. 요청의 세션에서 아직 커밋하지 않은 것은 보이지 않는다 |
| `db` 의 `with hold_lock(db, "이름") as held:` | 서버 여러 대 가운데 한 곳만 할 일 | 꼭 `with` 로 쓴다. 못 쥐면 기다리지 않고 `held` 가 거짓이다. 안에서 커밋해도 풀리지 않는다. 이름은 옛 잠금 이름에서 `foms:` 를 뺀 것이다(`foms.naver_settle_sync.run` 은 `naver_settle_sync` 로 적는다). `foms:` 로 시작하지 않는 옛 잠금 넷(`erp-draft:` · `as-upload-anchor:` · `regional_missing_alert_state` · `haud_consult_alert`)은 기다리는 잠금이라 바꾸지 않고 옛 코드를 그대로 옮긴다 |
| `memo.TimedMemo` | 몇 초 낡아도 되는 값 | 커밋한 뒤에 `forget` 한다. `forget` 은 그 프로세스에서만 잊는다(웹은 서버마다 프로세스가 둘이다). DB 객체는 담지 않는다. 옛 코드의 기억과는 따로다 |
| `memo.once_per_request("구역.이름", …)` | 요청 하나에서 여러 번 쓰는 값 | 이름은 모든 구역이 함께 쓰니 점 앞에 구역을 적는다. 저장한 뒤에는 옛 값이다 |
| `cache.cache_name` | 옛 Redis 이름이 `foms:` 로 시작할 때 | 옛 이름이 `foms:` 로 시작하지 않으면 옛 상수를 그대로 가져온다 |
| `cache.get_or_compute_dashboard_slice` | 현황판 캐시 | 옛 코드도 같은 칸을 읽으니 값의 모양을 바꾸지 않는다 |
| `cache` 의 비우기 함수 · 보관 시간(`TTL_…`) · 칸 이름(`KEY_VERSION`) · `RedisError` | 옛 `dashboard_cache` 를 부르던 자리 | 이름이 모두 있으니 `keep_calling` 에 `"foms.services.common.dashboard_cache": "foms.core.cache"` 한 줄이면 된다 |
| `cache.get_dashboard_redis` | Redis 에 직접 넣고 꺼낼 때 | 구역 코드는 `redis` 를 직접 부르지 못한다. Redis 가 없거나 붙지 못하면 None 을 주니, 그때 어떻게 할지 적어 둔다. 붙은 뒤에 난 오류는 `cache.RedisError` 로 잡는다 |
| `jobs` 의 `enqueue_named` · `enqueue_geocode_order_address` · `enqueue_naver_…` · `enqueue_thumbnail_generation` 따위 | 워커가 뒤에서 할 일 | 커밋한 뒤에 부른다. 거짓이면 안 들어간 것이다. `enqueue_list_thumb_generation` · `enqueue_part_thumb_generation` · `enqueue_naver_settle_sync` 는 참 · 거짓이 아니라 글자를 주니 `…_QUEUED` · `…_DUPLICATE` · `…_UNAVAILABLE` 과 견준다. 두 번 넣는 것은 부르는 쪽이 막는다. 옮길 표에는 `"foms.services.jobs.queue": "foms.core.jobs"` 한 줄로 적는다 |
| `jobs.enqueue_side_effect` | 저장과 함께 되거나 함께 안 되어야 하는 뒷일 | **이것만 커밋하기 전에 부른다.** 저장할 것들 사이에 줄 하나를 더 넣을 뿐이라, 저장을 되돌리면 함께 사라진다 |
| `jobs.get_rq_runtime_status` | 대기열과 워커가 살아 있는지 볼 때 | `worker_count_known` 이 거짓이면 워커 수 0 은 '없다'가 아니라 '모른다'는 뜻이다 |
| `jobs.run_cpu` | 그림처럼 무거운 셈 | 그 안에서 DB · `g` · 회사 번호를 쓰지 않는다 |
| `notify` 의 `fan_out_new_notification` · `enqueue_push_for_notification` · `emit_erp_notification_to_users` · `invalidate_badge_cache_for_user_ids` · `resolve_notification_recipient_user_ids`, `notify_people` 의 `broad_recipient_ids` · `manager_name_recipient_ids` · `team_condition` | 앱 안 알림, 폰 푸시, 실시간 신호, 배지 숫자, 받을 사람 고르기 | 알림 줄 만들기 → `fan_out_new_notification` → 커밋 → 푸시 · 실시간 · 배지 차례로 부른다. 한 번에 다 하는 함수는 두지 않는다. 알림 글을 만드는 함수는 옛 `foms/services/notifications/` 에서 그대로 부른다 |
| `channeltalk` 의 `send_group_message` · `send_user_chat_message` · `send_private_memo` · `open_api_get` 따위 | 채널톡으로 글 보내기, 상담과 파일 읽어 오기 | 시험에서는 옛 `foms.services.channel_client` 의 `requests` 만 가짜로 바꾸면 보내기와 읽기가 함께 막힌다. 단추를 단 안쪽 메모만 `foms.services.channel_memo` 의 `requests` 를 쓰니 그것도 바꾼다 |
| `alimtalk` 의 `send_alimtalk` · `maybe_send_measure_alimtalk` · `send_construction_alimtalk` 따위 | 손님에게 실측 예약 · 시공일 알림톡을 보낼 때 | **알림 구역의 새 코드는 부르지 않는다.** 옛 파일이 새 코드를 부르게 되면 끝없이 돈다. 이름은 옛것과 같고 둘만 다르다: `_ineligible_reason` 은 `ineligible_reason`, `_valid_dates` 는 `valid_dates` 다. 그 둘을 쓰는 파일은 옮길 표의 모듈 줄 위에 이름으로 따로 적는다. 옛 `_env_flag` 는 `settings.env_bool` 로 바꾼다(`y` 도 켜짐으로 보는 것만 다르다) |
| `address` 의 `FOMSAddressConverter` · `geocode_order_address` | 주소를 좌표로 바꾸거나 길을 찾을 때(거리와 시간) | `geocode_order_address` 는 쓰던 DB 연결까지 닫는다. 고친 것은 먼저 저장하고, 읽어 둔 주문은 다시 읽는다. 기다릴 필요가 없으면 `jobs.enqueue_geocode_order_address` 에 맡긴다. 변환기는 쓸 때마다 새로 만들어도 된다. 한 번 찾은 좌표는 옛 모듈이 기억한다. 옮길 표에는 `"foms.services.common.address_converter:FOMSAddressConverter": "foms.core.address:FOMSAddressConverter"` 처럼 이름까지 적는다 |
| `files` 의 `get_storage` · `file_view_url` · `file_download_url` · `list_thumb_url` · `mid_thumb_url` | 파일 올리기 · 읽기 · 지우기, 파일을 보는 주소와 작은 그림 주소 | 올리기 · 읽기 · 지우기는 `get_storage()` 의 `upload_file` · `read_file_bytes` · `delete_file` 이다. 주소 둘은 옛 `build_file_view_url` · `build_file_download_url` 에서 `build_` 를 뺀 이름이다. 옮길 표에는 `"foms.api.files:build_file_view_url": "foms.core.files:file_view_url"` 처럼 적는데, 왼쪽은 옛 파일이 가져온 자리(`foms.api.files` 나 `foms.api.files.routes`) 그대로다. 작은 그림 만들기를 맡기는 `schedule_part_thumb` 는 옛 `foms/services/files/part_thumb_schedule.py` 에서 부른다 |
| `order_doc` 의 `execute_order_mutation` · `editing` · `lock_order_row` · `read_doc` | 주문 문서(`structured_data`) 읽기와 고치기 | 고칠 때는 `execute_order_mutation` 안에서 `editing` 을 쓴다. `read_doc` 은 옛 `_ensure_dict` 와 같은 함수다. 옮길 표에는 `"foms.services.erp_display:_ensure_dict": "foms.core.order_doc:read_doc"` 로 적는다. `MutationResult` · `RevisionConflictError` · `execute_single_order_write` 따위는 문에 없으니 옛 `foms.services.orders.revision` 에서 부른다. 그래서 표에도 모듈째 적지 않고 이름마다 적는다 |
| `order_doc` 의 `shipping_price` · `deposit_amount` · `item_price` | 주문 문서에서 돈 꺼내기 | `shipping_price` 는 배송비가 아니라 출고가(품목 합에 배송비 따위를 더하고 할인을 뺀 값)다. `deposit_amount` 는 예약금, `item_price` 는 품목 한 줄의 단가다. 앞의 둘은 값이 없으면 None 이다 |

**`address` · `alimtalk` · `cache` · `channeltalk` · `files` · `jobs` · `notify` 의 문은 부를 때마다 옛 함수를 다시 찾아 부른다.** 그래서 두 가지가 달라진다.
- 옮길 표의 `keep_calling` 에 문을 적는다. 예: `"foms.services.jobs.queue": "foms.core.jobs"`. 적으면 `same_code` 가 '표대로만 다름'으로 보고, 안 적으면 '부르는 것이 다름'으로 본다. 모듈째 한 줄로 적는 것은 그 파일이 쓰는 이름이 문에 모두 있을 때만 된다. 하나라도 없으면 `"모듈:이름": "문:이름"` 으로 이름마다 적는다.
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
| `html` 의 `html` · `setHtml` | 화면 조각을 만들어 넣을 때 | ``html`<b>${값}</b>` `` 꼴로 쓴다. 끼운 값은 저절로 글자로만 들어간다. 미리 바꿔서 넣으면 `&amp;` 같은 글자가 그대로 보인다 |
| `zoom.pageZoom` | 잰 자리(`getBoundingClientRect` · 마우스 · 손가락)에 맞춰 무엇을 놓을 때 | 잰 값은 직원이 정한 배율이 곱해진 크기이고 CSS 에 적는 값은 곱하기 전 크기다. 그래서 잰 값을 `pageZoom()` 으로 나눠 적는다 |
| `live` 의 `onNotification` · `onBadge` | 화면을 열어 둔 사이에 온 알림을 들을 때 | 둘 다 그만 듣는 함수를 준다. `screen.stopWhenRemoved` 로 묶는다. 소켓으로 오지 않는 알림은 `onBadge` 로만 알 수 있다 |
| `dates` 의 `parseDay` · `shiftIso` · `dayTitle` · `dayWithWeekday` | 날짜 글자(YYYY-MM-DD) 셈과 표시 | `parseDay` 는 날짜가 아니면 null 이다. 오늘이 며칠인지는 부르는 쪽이 넘긴다 |
| `bridges/` 의 `reason-sheet.askReason` · `order-detail.openOrderDetail` · `photos.uploadPhotos` · `photos.prepPhotoInput` · `shell.shell` · `blueprint.openBlueprint` | 아직 옛 스크립트인 것(까닭 묻기 · 주문 상세 · 사진 올리기 · 셸 · 도면 보기)을 부를 때 | 그 스크립트가 화면에 없으면 `askReason` 은 거짓, `uploadPhotos` 와 `shell()` 은 null 을 준다. `shell()` 이 준 것은 담아 두지 말고 쓸 때마다 다시 부른다. 주인 구역이 새로 만들면 이 파일만 바뀐다 |
| `bridges/save-image.saveImage(그림, 파일이름)` | 화면에서 만든 그림을 파일로 저장할 때 | 저장 스크립트가 화면에 없으면 거짓을 준다. 저장하지 못하면 화면에 그대로 보일 까닭을 담아 던진다 |

## 바탕에 바란 것과 답

총괄들이 `docs/plans/areas/<구역 묶음>-needs.tsv` 에 적은 것에 답한다. 바탕을 합칠 때마다 이 절을 본다.

| 바란 것 | 답 |
|---|---|
| 셸 · 옛 템플릿에서 새것과 옛것을 고르는 줄 | 직접 넣는다. `AREA_MOVE_GUIDE.md` 1절의 '갈림 줄' |
| 새 템플릿 미리 데우기(`template_warm.py`) | 구역을 합칠 때 전체 총괄이 넣는다. 이름은 `-needs.tsv` 에 적어 둔다 |
| 환경 값(`CHANNEL_DESK_URL` · 서명 열쇠) 읽기 | `foms.core.settings.env_text("이름")` |
| 역할로 막기 · 역할과 팀 이름표 · 비밀번호 확인 | `foms.core.auth` 에 있다. 새 비밀번호를 정하는 것은 옛 `foms.services.security` 를 그대로 부른다 |
| 설정 한 줄 잠그고 쓰기 | `foms.core.settings` 의 `locked_setting` · `write_setting` |
| 보안 기록을 같은 저장 묶음에 더하기 | `foms.core.auth.log_access(…, auto_commit=False)`. 구역의 `queries/` 에서 `models.SecurityLog` 를 더해도 된다 |
| 요청 밖에서 스위치 묻기 · 대신 들어간 세션을 관리자로 보기 | 들어 있다 |
| 파일 올리기 | `foms.core.files.get_storage().upload_file`. 사진 줄이기 · 크기 한도 같은 `foms/api/files` 의 것은 `borrowed.json` 에 적고 빌린다 |
| 첨부 신호 · AS 접수 · 견적 제품 목록 · 초안 첨부 지우기 | 주인 구역이 옮길 때까지 `borrowed.json` 에 적고 빌린다 |
| 채널톡 방에 글 보내기 | 채널톡으로 바로 보내는 것은 `foms.core.channeltalk`. `run_manual_push` 는 `borrowed.json` 에 적고 빌린다 |
| 협력사 문(`partner_required` 따위) · 화면 권한(`erp_permissions`) · 정책 표(`order_mutation_policy`) · 셸 조각 머리글(`erp_shell_http`) | 옛 `foms/services` 자리에서 그대로 부른다 |
| 주소를 좌표로 바꾸기 · 길 찾기 · 알림톡 · AI | 문이 생겼다. 위의 `address` · `alimtalk` · `ai` |
| 엑셀 쓰기 | 수당 구역이 옮긴다. 그때까지 옛 `foms/services/installer_pay/workbook_writer.py` 를 그대로 부른다 |
| 시험에서 바깥으로 나가는 것 막기 | 모든 시험에서 저절로 막힌다. 나가려 한 시험은 실패하고 어디로 가려 했는지 표로 나온다. 견주기 서버도 같다 |
| 저장하는 주소가 감사 기록을 남기는지 세는 도구가 새 구역도 보게 하기 | 지금도 `foms/` 전체를 훑지만, `NEW_VIEWS` 의 함수에는 주소 꾸밈이 없어 세지 않는다. 옛 함수와 남긴 기록이 같은지는 같은 답 시험으로 본다 |
| 옛 코드가 바뀌면 빨개지는 검사 · 손본 함수의 옛 글 기억하기 | `tools/qa/in_step.py` 와 구역 묶음의 장부 `seen.json`. 새 코드를 처음 올릴 때 `python -X utf8 tools/qa/in_step.py seen <구역 묶음> --area "<areas.py 의 구역 이름>"` 으로 장부를 만든다. 장부가 없으면 자동 검사가 빨개진다 |
| 30일 동안 안 쓰인 주소 목록 | 저장소에 두지 않는다(누구나 본다). 전체 총괄이 사장님께 여쭙고, 빼기로 한 것이 생기면 여기에 적는다. 적힌 것이 없으면 모두 옮긴다 |
| 계획서에 나오는데 저장소에 없는 도구(`gen_…` · `unused_by_area.py`) | 계획을 세울 때 쓰고 버린 것이다. 만들어 둔 표를 그대로 쓴다 |
| 화면 주소가 없는 폴더(`production_base` 처럼 여러 스위치가 함께 쓰는 것) | `__init__.py` 에 `HAS_SWITCH = False` 를 적고 `routes` 폴더를 두지 않는다. 이 코드는 부르는 구역의 스위치를 따른다. 옛 함수도 갈아 끼울 것이 있으면 이 줄을 빼고 그 함수 맨 위에 `uses_new("<폴더 이름>")` 을 건다. 견주기와 시험은 그것을 부르는 스위치로 본다 |
| 회사 이름이나 빈 그릇이 검사에 걸릴 때 | 설명글과 주석에 적은 회사 이름은 세지 않는다. 코드에 꼭 남겨야 하는 낱말과 모듈 맨 위의 빈 그릇은 그 줄에 `# noqa: FOMS1 — 까닭` 을 적는다. 내용을 채워 둔 표는 걸리지 않는다 |
| 쓰는 화면이 없는 CSS 라고 나올 때 | 이름을 이어 붙여 만드는 화면과 옛 스크립트까지 찾아본 결과다. 정말 안 쓰면 지운다. 달력처럼 바깥 라이브러리가 붙이는 class 는 그 줄에 `/* noqa: FOMS1 — 까닭 */` 을 적는다 |
| CSS 안의 그림 | 파일 옆의 `./img/…` 로 적으면 빌드할 때 `/static/dist/…` 로 바뀐다. 4KB 보다 작은 그림은 CSS 안에 들어간다 |
| 쓰기 권한이 새 함수에도 걸리는지 | 걸린다. 문지기가 주소 이름을 보고 막는다. 시험에서는 꺼져 있으니 `app.config["AUTH_POLICY_ENABLED"] = True` 로 켜고 본다 |
| 로그인 없이 토큰으로 들어오는 주소의 회사 | 지금은 1번 회사로 돈다. 토큰으로 회사를 찾는 길은 둘째 회사를 넣을 때 만든다 |
| 여러 구역이 끼워 쓰는 화면 조각을 둘 자리 | 주인 구역의 `templates/<스위치>/shared/` 에 두고, 받는 값의 이름을 조각 맨 위에 적는다 |
| 템플릿 필터를 등록하는 자리 | 공용 틀 구역이 만든다. 그때까지 옛 필터를 그대로 쓴다 |
