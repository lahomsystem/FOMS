# FOMS 전체 성능 검사 원장 (2026-10-01)

> 요청: "FOMS 전체 성능 검사 — 모든 페이지 로딩 속도·실행 속도, 느려진 곳, 빨라지게 할 방안"
> 방식: 6개 트랙 병렬(서브에이전트) + 감독자 코드 재확인. **조사만 했고 코드는 고치지 않았다.**
> 기준 코드: origin/deploy `51a8858fe`(스테이징), origin/production `88350fef1`(운영). 로컬 체크아웃은 origin/deploy 보다 166 커밋 뒤처져 있었다 — 아래 경로:행은 전부 origin 기준이다.
> 상세 원자료: 트랙 A `2026-10-01-full-perf-audit/A-staging-server-ttfb.md`, 트랙 D `2026-10-01-full-perf-audit/D-production-http-logs.md`. 나머지 트랙(B·C·E·F)은 보고 파일이 없어 이 원장이 유일한 기록이다.

## 트랙과 범위

| 트랙 | 범위 | 대상 | 접근 |
|---|---|---|---|
| A | 서버 응답(TTFB·render 헤더) 104경로 × 5회 | 스테이징 | claude_master 로그인, GET 만 |
| B | 화면 자산·브라우저 실행·탭 전환 | 스테이징 | Playwright headless Chrome, GET 만 |
| C | DB 쿼리·인덱스·EXPLAIN | 스테이징 DB | 읽기 전용 세션 |
| D | 실사용 HTTP 로그 30일(125만 건)·지표·RUM | 운영 + 스테이징 | Railway GraphQL query 만 |
| E | 서버 코드 hot path·스캐너 63건 분류·Jinja 컴파일 | origin/deploy 트리 | 로컬 실행 |
| F | 워커·크론·SIDEFX 실행 시간·외부 호출 | 운영 로그 30일 | Railway GraphQL query 만 |

운영은 앱 로그인·DB 접속을 하지 않았다(요청이 운영 측정을 명시하지 않음). 운영 수치는 전부 Railway 로그·지표에서 왔다.

**로그 시간의 의미(트랙 D 확인)**: Railway httpLogs 의 `totalDuration` 은 싱가포르 엣지→오리진 구간이라 한국↔싱가포르 네트워크가 들어 있지 않다(`upstreamRqDuration` 과의 차이 99% 가 1ms 이하, 앱 `req_duration` 로그와 ±2%). 아래 운영 ms 는 서버 처리 시간이다.

## 우선순위 표 (실사용 영향 × 근거 강도)

표기: [실측] 로그·EXPLAIN·브라우저에서 잰 값, [추정] 코드·계산으로 낸 값, (확인) 감독자가 코드에서 직접 재확인.

### P1 — 실사용 영향이 크고 근거가 겹치는 것

**P1-1. 실측 탭 `/erp/measurement` — 운영 실사용 1위, 서서히 느려지는 중**
- 운영 30일 [실측]: 21,052건, p50 531 · p95 2,229 · p99 2,827ms. 사용자가 응답 전에 끊은 요청 913건(4%). 9월 첫 주 → 마지막 주 p50 376→607, p95 1,713→2,445. `measurement_panel_assembly` 캐시 miss 계산이 948→1,388ms 로 거의 직선 증가(계단 아님 = 데이터 비례). 30일 계산 시간 합 10,122초로 전 경로 1위. (D)
- 원인 1 [실측]: 날짜 보충 쿼리가 날짜마다 `CAST(structured_data AS VARCHAR) ILIKE '%날짜%'` 를 OR 로 붙인다(최대 42개, 범위 모드 279개). 429~486ms · 19,206 buffers(orders heap 의 30배 = TOAST 풀기), 결과 2행. 이 가지만 빼면 2.0ms · 303 buffers. 날짜로 걸린 표본 12건은 실측일이 아니라 created_at·sent_at 같은 기록 시각 오탐이었고, 실측일 있는 ERP 주문 1,801건은 전부 `order_schedule_dates` 행이 이미 있다. `foms/services/measurement_read_model.py:218-233`, 호출 `:290`·`:466` (C, E, 확인)
- 원인 2 [실측]: 렌더마다 네이버 발송 미리보기를 캐시 없이 재계산 — raw_snapshot 을 통째로 읽고, 사용자와 무관한 결과를 사용자마다 계산. 실측 탭 쿼리 12개 중 4개. `foms/web/measurement/dashboard.py:127`·`:585` → `bulk_dispatch.py:814`·`:1179` (E)
- 원인 3 [실측]: 패널 캐시 키에 `selected_date` 가 들어가 날짜칩마다 콜드. 날짜칩 첫 클릭 801~886ms(5/5회), 웜 160~175ms. 패널 범위는 날짜와 무관(`measurement_dashboard_filters.py:86-87`), 이 값은 선택 표시에만 쓰인다(`measurement_read_model.py:355`). `foms/web/measurement/dashboard.py:266` (A, 확인)
- 콜드 로드 [실측]: 엔트리 체인이 스크립트 12개를 하나씩 받아 1,154→2,399ms(약 1.25초). `static/js/measurement/measurement-entry.js:55-56` (B)
- 계측 공백: 이 라우트에 EPT 헤더가 없다(`measurement/dashboard.py:180`). (A, E)
- 방안: ① blob 가지 제거 → `order_schedule_dates` 로 대체(486→2ms, 제거 전 "blob 에만 있는 진짜 실측일" 데이터 대조) ② 미리보기를 날짜 키 30~60초 공유 캐시 ③ 캐시 키에서 `selected_date` 제거 ④ 엔트리 체인 병렬 삽입(`async=false`) ⑤ EPT 헤더·phase 추가.

**P1-2. 대시보드 캐시가 하루 500~1,300번 통째로 비워진다 — 적중률 38~53%**
- 운영 [실측]: 무효화 하루 500~1,300회, 캐시 hit 율 늘 38~53%. miss 폭풍(짧은 몰림)은 없었다(분당 최대 73). (D)
- 원인 (확인): `invalidate_all_dashboard_slice_caches()` 를 저장 경로 13곳에서 부른다 — `foms/api/cs/as_orders.py:118`, `drawing/erp_orders_draftsman.py:443`, `erp_orders_structured.py:1214·1776·1904·1991`, `orders/call_log.py:231`, `orders/copy.py:77`, `orders/field_update.py:1001`, `quest.py:196·468·658·787`. 비우는 방식은 SCAN 후 키마다 DELETE 1회(`foms/services/common/dashboard_cache.py:478-499`)라 저장 요청 안에서 Redis 를 키 수만큼 왕복. 한 건 저장이 전 사용자 7개 탭 캐시를 비운다. (E)
- 이 항목이 P1-1·P1-3·P2-2 의 miss 비용을 증폭한다.
- 방안: ① 13곳을 바뀐 단계의 family 만 비우게(`invalidate_order_dashboard_families` 류, 계약 테스트 필수 — 덜 비우면 최대 300초 옛 숫자) ② family 세대 번호(INCR 1회) 방식으로 SCAN+DELETE 제거.

**P1-3. 통합 검색·과거 이력 검색 — 09-29 #439 이후 느려짐, 인덱스를 막는 조건 4개**
- 운영 [실측]: #439(`3038c5276`, 09-29 11:19 KST) 이후 `/api/foms/search/fragment` p50 516→636, p95 757→984. `/erp/history` p50 452→657, history `page_rows` 417→611ms(+47%). (D)
- 원인 [실측]: #439 가 이력·통합 검색을 `erp_order_dashboard_search_predicate` 로 바꿨는데(확인: diff), 이 OR 20가지 중 4가지에 맞는 인덱스가 없어 다른 trgm 인덱스까지 전부 못 쓴다 — `Order.id.cast(String).ilike`(`erp_dashboard_search.py:190`), `parties.buyer.name`·`.phone`(`:178-179`, 08-20 `872a670ee` 추가), `parties.manager->>'name'`(기존 인덱스는 `->` 형태라 불일치). 155~218ms · 약 38,100 buffers(heap 의 59배). 4가지를 빼면 0.60ms · 96 buffers(약 270배). 전화 숫자 검색 `erp_phone_digits LIKE '%x%'`(`:45`)도 btree 로 못 탄다. (C, 확인)
- 승격 전 주의: 스테이징에만 있는 `131f0c3b4`("검색 결과 위에 과거 이력 N건 더")가 대시보드 검색 때 이력 건수 질의를 추가한다 — 같은 느린 술어를 다시 타는지 승격 전에 확인. (D)
- 방안: 인덱스 4개 CONCURRENTLY(buyer name·phone `->>`, manager `->>'name'`, `erp_phone_digits` trgm) + id 가지는 숫자일 때만 `id = n`. 위험: id 부분 일치 동작이 바뀜(제품 판단). **DB 마이그레이션 = 코어 변경, Spec → 승인 필요.**

**P1-4. 출고 대시보드 `as-recommendations/prewarm` — 요청 하나가 평균 8초 web 을 붙잡는다**
- 운영 [실측]: 835건, p50 7,866 · p95 15,914 · 최대 23,582ms. 30일 내내 같은 수준(악화 아님, 원래 느림). web 을 월 1.8시간 점유, 한 인스턴스에서 최대 7개 동시. 출고 대시보드가 브라우저 유휴 시간에 스스로 보낸다. (D, F)
- 원인: 진짜 N+1(`foms/api/shipment/recommendations.py:472`) + 외부 호출. `/api/orders/nearby` 도 p50 9.0s, 카카오 길찾기 최대 15개 병렬에 timeout 없음(`nearby.py:116`, `erp_map.py:678`). (E, F)
- 방안: N+1 제거, 외부 호출 전 DB 세션 반환, 길게는 rq 잡으로 이동(현재 rq 1개라 별도 큐 필요).

**P1-5. AS 탭 — PC 에서 숨은 모바일 목록이 프래그먼트의 52%**
- 스테이징 [실측]: 탭 전환 다음 페인트 398ms(9탭 중 최장), 세션 첫 진입 950ms, long task 118ms. DOM 6,827개 중 61% 가 PC 에서 숨어 있고, `section.erp-as-mobile-list` 하나가 숨은 노드 3,643개 · 279KB. (B)
- 원인 (확인): 다른 탭(시공·도면·실측·대시보드)은 `{% if erp_mobile_v2_enabled and mobile_width_surfaces %}` 로 광폭 PC 에서 모바일 목록을 빼는데, AS 만 CSS `d-md-none` 으로 숨기기만 한다. `templates/cs/partials/as_dashboard_body.html:445`
- 방안: 같은 가드로 감싸기. 효과 [추정] 페인트 398→200~250ms, 첫 진입 950→약 550ms. 위험 낮음, 난이도 낮음.

### P2 — 효과가 분명하지만 범위·위험이 더 큰 것

**P2-1. 모든 대시보드의 `active_filter` 가 JSONB `meta.draft` 를 매번 풀어 읽는다**
- [실측]: 그대로 15.7ms · 3,331 buffers, 조건을 빼면 2.7ms · 645 buffers(4~5배). ERP 대시보드 쿼리 4개가 각 16~21ms → 4~5ms, 완료 API 20.2 → 6.5ms. (C)
- 위치 (확인): `models.py` `erp_draft_predicate` 의 `structured_data[("meta","draft")]`.
- 방안: 사본 컬럼 `erp_meta_draft`(GENERATED STORED 권장). 위험: 스테이징에 `meta.draft=true` 인데 status≠DRAFT 인 행 39건 — 결과 동일성 테스트 필수. **마이그레이션 = Spec → 승인.**

**P2-2. 네이버 수집 작업대 — render 예산(500ms) 초과, 데이터 비례로 느려짐**
- 스테이징 [실측]: `/admin/naver-ingest/triage` render 625ms, 이력 탭 559ms. `wb_work_groups` 472~550(09-11 기록 308~355), 그 안 `wg_sibling` 172~242 · `wg_fetch` 146 · `wg_group_queue` 106. 처리 묶음 214→319 로 늘었다. 배지 `/triage/pending-count` 콜드 674~757ms(코드 주석의 08-24 값 113ms 의 5배+). (A)
- 운영 [실측]: triage p50 466 · p95 1,401, pending-count 8,377건 p50 123. (D)
- 원인: ① 이력 탭은 처리 목록을 그리지 않는데 전체를 계산(`foms/web/admin/naver_ingest.py:2509-2510`, 템플릿 `naver_workbench.html:775`) ② 이미 읽은 행의 큰 JSON 을 다시 통째로 읽음(`:3586` → `:3924-3928`) ③ 배지 캐시가 프로세스 메모리 30초라 프로세스 4개가 각자 콜드 계산(`triage_count.py:29`, 확인) ④ 큐 쿼리가 raw_snapshot 을 통째로 실어 출력 4.7MB, 직렬화만 34ms(`naver_ingest.py:1800-1822`). (A, C, E)
- 방안: 이력 탭은 배지 캐시 값만 쓰기, sibling 재읽기 제거(두 표시 모드 동일 결과 규칙 `:3563` 유지), 배지 Redis 공유 캐시, 큐는 `_snapshot_projection`(`:1722`)·defer.

**P2-3. 탭 전환마다 공용 셸 스크립트 21~28개 재실행 + 메모리 누적**
- 스테이징 [실측]: 스왑마다 200~430KB 스크립트 재실행, Alpine·htmx 재초기화. 출처: 각 프래그먼트의 `erp_mobile_shell.html` include → `foms_app_shell.html:13-26` → `erp-shell.js:312-342` `activateScripts`. `erp_mobile_v2_enabled` 는 코호트 판정이라 광폭 PC 에서도 켜진다. 이력↔완료 100회 왕복 시 GC 뒤 heap 1.9→69.6MB, document 리스너 139→335. 완료 탭 인라인 스크립트(`templates/cs/partials/completion_scripts.html`)만 막아도 20스왑 뒤 16.7→6.1MB. (B)
- 방안: 공용 셸 스크립트 1회만 실행(레이아웃으로 이동 또는 `activateScripts` 에서 건너뛰기) — 스왑당 −10~37ms, 리스너 누적 정지 [실측 A/B]. 완료 탭 누수는 힙 스냅샷으로 붙잡는 경로 찾기.

**P2-4. 콜드 로드(배포 직후·캐시 비었을 때)**
- [실측]: 화면당 자산 124~158개, 대시보드 1,111KB. CSS 직렬 3단(HTML 407 → erp-pro 528 → 01-intro-tokens 662 → foms-tokens 793ms). 엔트리 체인 직렬 1.2초대(실측·대시보드·출고). 자산 230개 Last-Modified 가 전부 배포 시각(배포마다 재다운로드, 단 SW cache-first `static/sw.js:86-89` 덕에 체감은 작음). (B)
- 운영 RUM [실측]: LCP p95 9월 초 약 1.9초 → 09-22~25 2.6~3.7초(경고 3회) → 현재 2.3~2.6초. LOAD p95 약 2.0 → 3.7~4.4초. 같은 시기 서버 시간에는 계단이 없다 → 서버 밖 원인. (D)
- 방안: ① 엔트리 체인 병렬 삽입 `static/js/measurement/measurement-entry.js:55-56`, `static/js/orders/erp-dashboard-entry.js:47-48`, `static/js/shipment/shipment-entry.js:47-48` [추정 콜드 −0.8~1.2초] ② 결제 아이콘 PNG 4개(`static/images/pay-*.png`, 합 673KB, 640px 원본을 40px 로 표시)를 80px 로 → 27KB (확인) ③ `erp-pro/01-intro-tokens.css:4` 의 무버전 `@import foms-tokens.css` 는 `layout_head.html:207` 의 `?v=` 링크와 URL 이 달라 같은 파일을 두 번 받는다(확인 — 파일 주석은 "토큰 브리지 계약 `test_token_alias_bridge`" 때문에 남겼다고 적음, 제거 전 그 계약 확인) ④ 1단 @import 를 head `<link>` 로 펼치기 ⑤ `tablet-measure-form.js`(`layout_scripts.html:99`)·flatpickr·socket.io 를 쓰는 화면에서만. 인라인 `<script>` 를 외부+defer 로 빼는 것은 **금지**(2026-07 DCL 10초 회귀 전례).

**P2-5. Jinja 미리 컴파일 목록이 ERP 9탭과 어긋남 + 워커까지 예열**
- [실측]: 템플릿 278개 전부 컴파일 3.9초. 현재 목록 11개(`foms/services/common/template_warm.py:30`, 확인)는 9탭 템플릿(include 포함 136개)의 91% 를 안 덮는다 — 출고 `dashboard_main` 108ms, `as_dashboard_body` 96, `dashboard_grid` 95 등이 빠짐. 프로세스당 9탭 첫 방문 추가 시간 928ms → 9탭을 다 데우면 116ms. 운영 web 은 2 replica × gunicorn 2 = 4 프로세스, `--preload` 없음. 바이트코드 캐시를 쓰면 278개 전부 0.25초. (E)
- 반대로 WORKER 는 자식 6개가 각자 앱 전체를 불러오고 예열(1.7s씩)까지 해 부팅이 CPU 1개 한도에 1~2분 붙어 있다(`app_factory.py:310-311`). (F)
- 방안: 목록을 9탭 include 전체로 자동 계산 + Docker 빌드 때 바이트코드 캐시, 예열은 web 프로세스에서만.

**P2-6. 워커 재배포 공백 — 큐를 처리하는 프로세스가 0개인 시간 월 50분**
- 운영 [실측]: WORKER 30일 244회 재배포(주로 08~16시). 새 rq 준비 p50 20s · p90 32s 인데 옛 컨테이너는 약 7초 뒤 내려감(WORKER 는 healthcheck 없음) → 공백 157회, p50 15.5s, 최대 248s, 합계 50분(업무시간 45분). 최대 248s 는 09-30 16:35 KST — 새 컨테이너가 Redis 에 3.5분 연결 실패, 워커 감시 push 2건 실제 발송. (F)
- 방안: ① `worker_supervisor.py:76-123` 에서 rq 먼저 띄우고 나머지 루프 10~15초 늦게 ② 예열 web 만(P2-5) ③ `RAILWAY_DEPLOYMENT_OVERLAP_SECONDS`(운영 설정 변경 = 사용자 승인) ④ WORKER CPU 한도 1→2. 위험: 겹치는 동안 루프 두 벌(수집·정산은 같은 결과, 자동발송은 DB 로 막힘).

**P2-7. timeout 없는 외부 호출 — 무한 대기 가능**
- (확인) 웹푸시 `foms/services/notifications/push_sender.py:503`·`:753` `webpush(...)` 에 timeout 인자 없음(pywebpush 기본 None). SIDEFX 단일 루프에서 걸리면 전달·하트비트·감시가 모두 멈출 수 있다 [추정].
- (확인) 카카오 길찾기 `foms/services/common/address_converter.py` `calculate_route(..., timeout=None)` 기본값을 `erp_map.py:678`·`nearby.py:116` 이 그대로 쓴다 — web 요청이 DB 커넥션을 쥔 채 기다린다.
- 나머지는 timeout 있음: 네이버 30s(재시도 3), R2 10/15s, solapi 5s, 카카오·채널톡 10s.
- 방안: `webpush(timeout=10)`, 길찾기 3~5초. 위험·난이도 낮음.

### P3 — 원인 미확정·조사 필요·작은 것

**P3-1. 09-09 KST 부터 HTML 화면에만 느린 꼬리가 생겼다 — 원인 미확정**
- 운영 [실측]: p50 은 그대로인데 p95 가 2~3배(production 379→752, `/` 415→1,234, regional 345→1,132, trash 563→1,318). 700ms 초과 비율 0.7~2% → 11~15%. 오래 떠 있던 인스턴스에서도 같아 배포 직후 콜드가 아니다. 같은 기간 JSON API 는 변화 없음. 의심 범위 운영 머지 #322(`b12bd29d4`)~#339(`3888da9ab`), 배포별 비율이 들쭉날쭉해 커밋 확정 못 함. 기존 구간 계측(DashCache·EPT-B7)이 못 잡는 구간이다. gevent 루프 막힘은 아님(느린 요청 중 배지 p95 51→78ms). (D)
- 다음 단계: 공용 before_request·context processor·레이아웃 렌더에 phase 계측을 넣고 운영에서 하루 받아 확정. 그 전에 코드를 고치지 않는다.
- 2026-10-02 판정(운영 diag 824줄): 늘어난 ~650ms 는 **템플릿 그리기가 아니라 context processor 안의 SQL 대기**다(render_template 이 update_template_context 를 먼저 부르므로 예전 계측엔 렌더 안으로 보였다). 아침 10~11시에 몰리고 오후엔 거의 없다 — 부하 의존. 어느 processor·어느 쿼리인지는 미확정(진행 기록 10-02 재측정 참고).

**P3-2. 계측 공백 — 104경로 중 85경로가 서버 시간 헤더 없음**
- 9탭 중 `/erp/measurement`(`measurement/dashboard.py:180`)·`/erp/drawing-workbench`(`workbench.py:565`)·`/erp/completion`(`completion_dashboard.py:539`) 없음. 작업대 `/triage/pane`(`naver_ingest.py:2615`)은 구간을 재고도 헤더를 안 붙여 값이 버려진다. `/edit/<id>`, 모바일 상세, 태블릿 시트 6종, 주문 상세 JSON API 5종, 정산 API 전부 없음. DASH-SLICES 헤더는 시공 대시보드에만. `/erp/dashboard` 는 헤더가 렌더 이후만 재서 Δ103ms 중 약 85ms 가 비어 있다(`foms/web/orders/dashboard.py:175,179,202,332,367,381`). (A, E)

**P3-3. RUM 전송의 20% 가 429 로 버려진다**
- 운영 [실측]: `/api/foms/rum` 67,836건 429 — RUM 표본이 치우쳤을 수 있다. 기본 rate limit 이 라우트·사용자별 키로 요청마다 Redis 약 2회 왕복(E 로컬 확인). (D, E)
- 방안: RUM 엔드포인트를 rate limit 에서 빼거나 별도 한도.

**P3-4. 생산 탭이 PC 에서도 칸반 전량(최대 300행)을 읽고 가공**
- `foms/web/production/dashboard.py:153·215·230` — 칸반은 모바일 v2 + 터치에서만 그린다(`dashboard_body.html:152`). deploy 에서 생산 탭이 50초 하트비트 대상에 들어가 비용이 커졌다(`erp-shell.js:52`). 운영 production p95 870ms. (E, D)
- 방안: 칸반 계산을 모바일 v2 + 터치일 때만(변경 칩 숫자 `:254` 는 따로 세기).

**P3-5. 하트비트가 304 여도 매번 전체 렌더**
- `erp-shell.js:62-63`, 렌더 전 304 단계(S2b) 미연결(`history.py:142` 관측 하나뿐). 활성 탭 하나가 시간당 약 336회 렌더 [추정]. (E)
- 방안: S2b 연결. 위험: 키에 빠진 조건이 있으면 옛 화면이 나감 — 난이도 상.

**P3-6. 정산 API·휴지통**
- `/api/settlement/aggregates` Δ228ms, `/api/settlement/rows` Δ202ms — 전체 주문 JSON 을 다 읽고 파이썬에서 거름(`foms/services/settlement_aggregation.py:528-538`, `settlement_rows.py:384-386`). `/trash` Δ130 — 한 번에 전체(`foms/web/orders/trash.py:276`). `/metropolitan_dashboard` Δ170 — 메뉴 링크 못 찾음(사용 여부 확인 후 은퇴 검토). 빈도 낮음. (A)

**P3-7. 워커 쪽 작은 것** (F)
- 썸네일 잡마다 R2 클라이언트 초기화(135잡 135줄) — `run_rq_worker.py` 에서 미리 불러오기 [추정 잡당 0.3~0.6s].
- "전체 다시 읽기" 89잡이 61초 직렬(10-01 08:20) — 잡 1개 + 100건 단위 조회(`naver_ingest.py:5102,5266`, `client.py:492`).
- 네이버 429 2건(그중 반품 승인 실패 1건) — 클레임 호출에 초당 2회 속도 조절.
- 잠금 쥔 채 외부 호출(p50 0.7~1.1s): 초안 알림톡(`erp_order_draft_send.py:271` 행 잠금 → `:288` solapi), `push-manual`(`channel_integration.py:403` advisory lock, 1,109건), 도면 전달 R2 직렬 업로드.

**P3-8. 그 밖의 작은 것**
- Redis 초기화가 한 번 실패하면 그 프로세스는 재시작 전까지 캐시를 안 씀(`dashboard_cache.py:191-229`) — 60초 뒤 재시도. (E)
- 출고 설정 무캐시 조회 요청당 1~3회(`erp_shipment_settings.py:214`), 사용자 재조회(`auth/routes.py:303`, `listing.py:277`, `edit.py:254·655`). (E)
- `layout_scripts.html:1085` `bell-shake infinite` — 유휴 3초당 AS 203ms·대시보드 91ms 메인 스레드 [실측 headless]. (B)
- `erp-mobile-shell.js:8` 강제 레이아웃을 PC 에서 건너뛰기(스타일 −17ms). (B)
- sync.js 이중 실행(`layout_scripts.html:77` + `foms_p2_surface_bundle.html:9`). (B)
- 죽은 파일 `static/css/foundation/style.css`(33KB, 참조 0). (B)

**P3-9. DB 관리**
- `pg_stat_statements` 가 preload 는 됐는데 `CREATE EXTENSION` 이 안 돼 쓸 수 없다 — 스테이징·운영 모두 켜고 `track_io_timing=on`(운영은 승인). (C)
- idx_scan=0 인 인덱스 116개 17MB. 단 product·items0·meas_date trgm 은 검색 OR 이 막혀서 0회일 뿐 — P1-3 을 고치면 쓰인다. 진짜 정리 후보(완전 중복 5쌍 등)는 운영 통계로 재확인 후. orders 인덱스 44개 28MB(본체 5MB), 갱신의 82% 가 non-HOT. (C)
- 연결 풀: gevent 워커 2, 프로세스당 5+5, 대기 10초(`db.py:33-38`). 운영 30일 풀 고갈 0건 — 지금은 문제 아님, 풀 대기 계측이 없다. (C, D, F)

## 문제 없음 (조치 불필요로 판정)

- 자원 포화 없음: web CPU 최대 0.43/2 vCPU, 메모리 0.68/6GB, Postgres 0.57 vCPU. 시간대별 p95 평탄 — 부하 경합이 아니라 요청 하나의 일 크기 문제. (D)
- gunicorn 시간 초과 0, DB 풀 고갈 0, OOM 0. 5xx 40건은 09-29 psycopg3 사건 10건 + 09-30 16:39~16:56 플랫폼 502 24건(엣지 dial timeout·내부 DNS 실패). (D)
- 워커 잡: 3,247건, 느려진 잡 없음 — 9월 둘째 주부터 p50 약 절반(썸네일 2.80→1.07s). 정산 루프 41/41 OK, 야간 cron 단계마다 0.4~1.7s. WORKER 메모리 0.6→1.1GB 한 번 상승 후 평평(누수 아님). (F)
- ERP 9개 fragment 는 스테이징 예산 안, 09-11 증거와 ±10ms — 최근 회귀 없음. (A)
- 정적 스캐너 high 2건(시공 `scripts.html`, 출고 `dashboard_scripts.html` 다중 script)은 **오탐** — 스크립트를 막아도 29.5→26.8ms, 13.2→12.3ms [실측 A/B], entry 싱글톤 정상. (B)
- 스캐너 63건 중 49건은 콜드 경로(관리자 23, 백필·워커 26). hot path 14건 중 실제 조치 대상은 전체 비우기 2건 + N+1 1건(P1-2, P1-4 에 흡수). (E)
- 매 요청 공통 비용은 작다: 사용자 조회 1쿼리, Redis 약 2왕복, 컨텍스트 프로세서 0.3~0.4ms, 주요 22경로 lazy load 0. (E)
- 한국↔싱가포르 네트워크 tail 은 기규명(재조사 안 함).

## 성능 밖 발견

- 운영 SIDEFX `FOMS_WORKER_WATCHDOG_ENABLED=1` 이고 09-30 에 감시 push 가 실제로 나갔다. 메모에는 "09-29 사용자가 당분간 꺼 두기로 함" — 서로 맞지 않는다, 확인 필요. (F)
- 로컬 `C:\DEV\FOMS` 의 deploy 체크아웃이 origin/deploy 보다 166 커밋 뒤, 9 커밋 앞. 수정 작업 전에 워크트리를 origin 기준으로 열 것.

## 진행 기록

- 2026-10-01: 6트랙 조사 완료, 이 원장 작성. 감독자 재확인: P1-1 원인 1·3, P1-2 호출처 13곳·SCAN+DELETE, P1-3 술어·#439 diff, P1-5 가드 누락, P2-1 술어, P2-2 ③, P2-4 ②③, P2-5 목록, P2-7 두 곳. 수정은 아직 없음.
- 2026-10-01: 쉬운 수정 5건 `a86754a2c` — P1-5 AS 탭 생략 표식, P2-7 timeout 2곳, P2-4② 결제 아이콘 673→51KB(120px), P2-5 예열 목록 9탭 29개 추가·WORKER 자식 예열 생략, P1-1③ 패널 캐시 키에서 selected_date 제거. 음성 대조군·smoke 통과. 스테이징 실측 전.
- 2026-10-01: 실측 탭 P1-1① blob ILIKE 보충 가지 제거 + ⑤ EPT 헤더·phase(panel·main_rows·hydrate·sales_delivery·naver_preview)·DASH-SLICES. 근거: 스테이징 주문 3,520건 중 "정식 실측일이 일정표에 없는 주문" 0건(검출기 음성 대조군 3/3 검출, 3건 모두 평평한 컬럼 안전망에 걸림). 운영 데이터 확인(사용자 승인 1회, 읽기 전용, `tools/perf/measurement_osd_gap_check.py`): 주문 4,517건 · 일정표 있는 주문 3,786건 중 누락 **0건**. P1-1② 네이버 미리보기 캐시는 **하지 않기로** — 스테이징 캡처에서 미리보기 쿼리 합 약 6ms 라 이득이 작고, 발송 직후 옛 상태를 보여 줄 위험(불가역 조작)이 더 크다. 배포 후 `naver_preview` 구간 실측으로 다시 판단.
- 곁가지 발견(미조치): "내 담당" 필터 `erp_permissions.py:268` `_json_like_condition` 도 structured_data 통째 LIKE 다 — mine 필터를 켠 모든 대시보드에 해당, 실측 후 판단.
- 2026-10-01: 운영 반영 PR #483(production `920db1973`, 16:25 KST 배포, `check_deploy_drift` 일치). 배포 후 web Traceback 0. web 4 프로세스 예열 40개 각 1.08~1.26초(예산 4초 안), WORKER 예열 로그 0.
  - **운영 실측(Railway 로그 `[DashCache] slice=measurement_panel_assembly result=miss compute_ms`)**: 수정 전 중앙값 1,361ms(n=2,162, 최대 4,182) → 수정 후 46.5ms(n=12, 최대 77). 약 29배.
  - 운영 첫 구간 값(`[EPT-B7] route=erp_measurement_dashboard`): panel 1~61 · main_rows 1~37 · hydrate 7~28 · sales_delivery 14~15 · **naver_preview 34~68ms**. 캐시가 맞을 때 가장 큰 구간이 네이버 미리보기다 — 캐시를 넣으려면 발송·연결·수집 시 무효화가 같이 있어야 한다(다음 후보).
  - 남은 확인: 하루 뒤 HTTP 로그로 `/erp/measurement`·`/erp/as` p50/p95 를 수정 전 30일(531/2,229ms · 129/586ms)과 비교.
- 2026-10-01: 운영 첫 비교(`tools/perf/prod_route_latency_compare.py`, 배포 뒤 0.8시간, 예비): `/erp/measurement` p50 593→267ms · p95 2,445→1,438ms, `/erp/as` p95 같은 시간대 1,162→323ms.
- 2026-10-01: 후속 3건(사용자 "전부 다") — 병렬 에이전트 3 + 감독 diff 검토. deploy 반영, 운영 승격은 사용자 요청 시.
  - P1-2 캐시: 운영 7일 무효화 로그 4,500줄을 요청 ID 로 묶어 원천 순위(PUT /structured 34% · 첨부 complete 10%(대상 밖) · payment-confirm 7% · quest 승인 5%). 13곳 판정 표대로 범위 축소, AS 전이·copy·field_update·삭제는 broad 유지. 날짜 동기화는 바뀐 일정 종류의 탭만(08-10 "날짜 = 전부" 를 뒤집음 — 근거: 도면 큐는 접수순 id, 이력은 날짜 미보관). 남은 위험: 엔진 밖에서 단계 코드 없이 workflow.stage 와 날짜를 함께 바꾸면 최대 300초 옛 숫자.
  - P1-4 예열: 원인 1순위는 길찾기 캐시가 AS 추천 무효화(하루 33회)에 같이 지워진 것. 30일 모달 열기·적용 호출 0건 — **예열이 아무도 안 읽는 캐시를 채운다**(자동 예열 끄기는 제품 판단, 사용자 결정 대기).
  - P1-3 설계서 `docs/specs/2026-10-01-search-index-perf_SPEC.md`: 막는 가지는 4개가 아니라 5개(전화 숫자 포함). 스테이징에만 있는 `131f0c3b4` 는 대시보드 검색마다 182ms 를 더한다 — 인덱스가 운영에 깔리기 전 승격 금지.
- 2026-10-01: PR #485(production `a51c7ae1`) 운영 반영 — 캐시 범위 축소·출고 예열·설계서/도구. 승격 의존 `4c849ca0f` 는 생성 인벤토리만 겹쳐 승격 트리에서 재생성, 문서 3개는 운영 쪽 유지. perf-gate `/erp/completion` 이 예산 경계(135·100 vs 107ms)에서 흔들려 재실행 통과.
- 2026-10-01: 사용자 결정 — 출고 예열 PC 전용(`isWideMousePc`, 핀 20261001b), 검색 설계 추천안 승인 → `search_trgm_00` 인덱스 5개(PG 레인 음성 대조 5/5). 합성 데이터에서 플래너가 trgm 대신 ERP 활성 부분 인덱스를 고른 사례가 있어 **스테이징 EXPLAIN 확인 뒤 운영**.
- 2026-10-02: deploy `70d600a5`(인덱스·PC 예열) CI 4종 green(Harness 포함 — 다른 세션이 context_processors 래칫 복구). **스테이징 검증(§9-2·3, 실데이터 읽기 전용)**: alembic `search_trgm_00`, 새 인덱스 5개 indisvalid=true(24~248kB). 이력 "<가림>" 184→0.46ms · 통합 "<가림>" 184→0.57ms · 통합 "5678" 165→0.41ms · 이력 "5678" 47→0.15ms, 모두 BitmapOr·Seq Scan 없음. 1글자·11자리는 그대로(설계서 예상대로). 운영 승격은 사용자 요청 대기.
- 2026-10-02: PR #488(production `564e48d6`) 운영 반영 — 검색 인덱스·출고 예열 PC 전용. 사전 확인(읽기 전용): alembic nvmirror_00·pg_trgm 1.6·오래 열린 트랜잭션 0·주문 4,523. 반영 뒤: alembic `search_trgm_00`, 인덱스 5개 indisvalid=true(48~296kB), web Traceback 0. 남은 일: 운영 HTTP 로그로 `/api/foms/search/fragment`·`/erp/history`·`/erp/measurement`·`/erp/as`·prewarm 전후 비교(`tools/perf/prod_route_latency_compare.py`, 분할 07:25Z·11:31Z·15:30Z).
- 2026-10-02: 남은 후보 3건(사용자 "이어서", 병렬 에이전트 3 + 감독 diff 검토) → deploy `35181b9b`, CI 4종 green.
  - P2-3 셸 재실행: `data-foms-run-once` 문서당 1회 + 스왑 직전 Bootstrap 전부 dispose(누수 원인 = Bootstrap 전역 인스턴스 목록이 스왑마다 생기는 서랍·모달을 쥠, 완료 탭 자체는 무죄). 로컬: 스왑당 스크립트 22→2, 100스왑 heap 19.2→4.1MB, 옛 DOM 7,842→2. 덤: 탭 전환 뒤 토스트·하단 탭 반응 사라지던 기존 결함 해소.
  - P3-1 09-09 꼬리: 원인 미확정. 시작 = 09-08 22:39(#322) 뒤 09-09 아침, 늘어난 약 650ms 는 render_template 안, 같은 인스턴스 HTML 겹침 32% vs 혼자 7.7%. #322·#323·#325 는 원인 아님. 진단 계측 `request_phase_profile`(req_duration diag=pre·ctx·tpl·cmp·sql·sqlr·acq·conn·cpu·gc2, X-FOMS-REQ-DIAG) — 운영 하루치로 판정.
  - P2-6 워커 공백: 예열 생략(10-01) 뒤에도 rq 준비 중앙값 17초·공백 13초(5회). 감독자가 rq 먼저, 루프는 rq Listening 표식 또는 30초 뒤(`FOMS_SUPERVISOR_DEFER_LOOPS_SECONDS`), rq 부모가 잡·저장소 모듈 미리 import(boto3 150~215→4ms). CPU 1개 로컬 재현 rq 준비 37~39→7~9초. Railway OVERLAP·CPU 2 는 보류 권고(배포 뒤 재측정).
  - 스테이징 실화면 검증(`35181b9b`, Playwright, 쓰기 0): 셸 재실행 45전환 모두 0, 이력↔완료 100전환 heap 69.6→4.2MB·document 리스너 335→142·옛 DOM 39,771→2, 다음 페인트 AS 398→286~303 · 대시보드 241→237 · 시공 181→164 · 생산 137→129ms. 데스크톱+모바일 동작 40/40, 새 오류 0(기존: 시공 `CONSTRUCTION_GATE_MISSING_LABELS` 중복 선언, 서랍 링크 이동 시 Bootstrap null.classList). `X-FOMS-REQ-DIAG` HTML 에만 붙음 확인.
- 2026-10-02: PR #490(production `76d4210c`) 운영 반영 — 탭 전환 재실행·누수 차단, 워커 rq 먼저, 꼬리 진단 계측. perf-gate 가 다른 세션의 perf-gate 개편(기계 보정·예산 시드) 중 AS·생산에서 4~7ms 초과로 2회 실패 → 사용자 "조금 뒤 다시" → 10:09 KST 재실행 통과(healthz base 246ms). 배포 뒤: web·WORKER Traceback 0, **WORKER `queue consumer ready after 4.5s`**(이전 rq 준비 중앙값 17~20초) 뒤 루프 5개 기동. 꼬리 `req_duration diag` 는 업무시간 하루치 뒤 판정.
- 2026-10-02: 3차 묶음(사용자 "다른 후보 더") → deploy `b5784e1d`, CI 4종 green.
  - P2-4 첫 로드: 실측·대시보드 엔트리 체인 병렬 다운로드·순서 실행(로컬 RTT 100ms 모사 콜드 load 실측 3,056→1,895 · 대시보드 2,777→1,991ms, 웜 손해 없음). 출고 체인은 다중 script 가드, foms-tokens 이중 다운로드는 `test_token_alias_bridge`·WAM 레이아웃 의존이라 보류(계약 변경 승인 필요, 추정 70~100ms).
  - P2-2 네이버 작업대: 이력 탭 처리 목록 생략·형제 재읽기 제거(원천=형제 1,233행)·배지 Redis 공유. **스테이징 실측: 이력 탭 render 650→165~181ms**. 처리 탭은 918·824·1017·763(수정 전 642·885·690·815) — wg_sibling 178→62 로 줄었으나 손대지 않은 wg_fetch 148→199·wg_group_queue 92→147 이 올라 판정 보류(흔들림/데이터 증가). raw_snapshot 투영은 필드 누락 위험으로 보류.
  - P3-4 생산 칸반 PC 생략(HTML 바이트 동일), P3-8 Redis 초기화 60초 재시도, P3-3 RUM 429 는 원장 전제 오류 — 원인(INP 입력마다 전송)은 PR #481 에서 해소, 반영 뒤 운영 429 0건(계약만 추가).
- 2026-10-02 16:47 KST: 운영 재측정(Railway httpLogs·앱 로그 읽기만, `tools/perf/prod_route_latency_compare.py`). 비교 기준은 직전 3일(09-28~10-01, 추석 주간인 7일 전은 제외), 서버 처리 시간 `upstreamRqDuration` 중앙값/p95. PR #494 는 production `593a957f`(10-02 11:54 KST 배포) 기준.
  - 실측 탭(PR #483): `/erp/measurement` 588→235ms(−60%) · p95 2,445→1,066(−56%), n 4,253→1,314. AS `/erp/as` 155→111(−28%) · p95 785→370(−53%).
  - 검색 인덱스(PR #488, 00:30 KST 분할): `/api/foms/search/fragment` 615→231ms(−62%) · p95 966→697. 이력 `/erp/history` 114→79(−31%) · p95 −27%, p99 1,455→1,790 은 n 197 의 꼬리 몇 건이라 판정 안 함.
  - 출고 예열(PR #485, PC 에서만): 호출 수가 하루 약 43회→약 17회(20시간 14회)로 줄었다(1회 서버 7~10초). 1회 시간은 n<30 이라 판정 보류.
  - 네이버 작업대(PR #494, EPT-B7 render_ms, `wb_history`·`wb_tab_count` 로 탭 구분): **이력 탭** 중앙값 228(오늘 오전 배포 전)·304(직전 3일)→**147ms**, p95 600·850→**222ms**(n 28). 처리 탭 460·607→390ms, p95 1,187·1,544→1,068(n 47). HTTP 전체로는 528→379(−28%), 같은 시간대 677→379(−44%).
  - 09-09 꼬리(P3-1, diag 줄 400ms 초과 824건, 01:12~07:47Z): 판정표 규칙은 어느 것도 주원인이 아니다 — tpl 중앙 8ms·sqlr 0·acq 3ms·cmp≥50 은 15건·gc2≥50 은 86건(10%). 대신 **ctx(context processor 전체)가 300ms 이상인 HTML 이 389/682(57%)**, 그 요청들의 중앙값 ctx 669·SQL 753·CPU 93ms → processor 안에서 DB 를 기다린다. 이 요청들은 SQL 문장 수가 오히려 적다(대시보드 11 vs 35) — 쿼리 몇 개가 느린 것이지 많은 게 아니다. 시간대 의존이 크다: 10~11시 KST 67~76%, 15~16시 5~21%. 인스턴스 6개 모두 같은 양상. 스테이징 claude_master 로 같은 화면을 부르면 ctx 0ms, 네이버 하단 배지 GROUP BY 도 스테이징 16ms(담당 필터 1ms) — 부하 없이는 재현되지 않는다.
  - 다음 단계(P3-1): diag 에 processor 별 시간을 붙여(`ctxp=이름:ms`) 다음 오전 피크를 받거나, 운영 DB 읽기 전용 `pg_stat_statements` 상위 쿼리로 바로 이름을 댄다(둘 다 사용자 승인 필요). 이름이 나오기 전에는 고치지 않는다.
- 2026-10-04: 4차 묶음(사용자 "미뤄 둔 3건 이어서" → "3건 모두 올리기") → deploy `d7d6793f` CI 4종 green → PR #495 production `5822c41c`(배포 SUCCESS, 직후 web Traceback 0 — 일요일 밤이라 작업대 표본 0, 평일 오전에 재측정).
  - P2 첫 로드 ③ 토큰 CSS: `01-intro-tokens.css` 의 무버전 `@import ../foms-tokens.css` 를 걷고, erp-pro 를 싣는 두 템플릿(layout_head·channel/wam/layout)이 erp-pro 바로 앞 `?v=` 링크 하나로 싣는다(옛 @import 사본 자리와 같은 캐스케이드). 계약 `test_token_alias_bridge` 는 글자 대신 "erp-pro 싣는 모든 템플릿이 토큰을 바로 앞에 정확히 1회, 같은 URL" 을 지키고, 렌더 기반 회귀 테스트·토큰 본문/핀 자물쇠 추가. 스테이징 `/erp/dashboard`·`/erp/shipment` 에서 토큰 1회 확인(속도 이득 70~100ms 는 추정, 실측 안 함).
  - 출고 엔트리 체인: 실측·대시보드와 같은 병렬 다운로드·순서 실행. 막던 것은 `perf_scan` fragment-multi-script(파샬에 script 2개) — 태블릿 도메인 시트를 체인 끝으로 옮겨 파샬 1개로 해소(가드 무수정). 로컬 RTT 100ms 모사 콜드 1,458→1,361ms, 웜 같음. 대가: 콜드에서 도메인 시트 연결이 약 110ms 늦다.
  - P2-2 ④ 작업대 스냅샷 투영: 처리 목록·형제 조회가 raw_snapshot 통째 대신 읽는 경로만(`foms/web/admin/naver_list_snapshot.py`, PG16+ `JSON_OBJECT … ABSENT ON NULL`, 행마다 한 번만 풀도록 `OFFSET 0` 울타리). 스테이징 1,241행 옛/새 동치 0 불일치, 처리 탭 HTML 989,781자 바이트 동일. EXPLAIN SERIALIZE: 실행 38.7→56.8 + 직렬화 35.6→2.3 = **DB 합 74→59ms**, 출력 5.5→2.75MB, 파이썬 디코드 약 70→35ms. 그러나 스테이징 실화면 `wg_fetch` 140→137ms(n 8) — 잡음 안이라 효과 미확인. 운영 행 수는 더 적다.
  - 부수 발견(미조치): nav 배지 `_snapshot_projection` 이 참조마다 스냅샷 압축 풀기를 반복 — 스테이징 155~176ms·버퍼 약 5.7만 vs 통째 읽기 39ms. 같은 울타리 수정 후보이고, P3-1 아침 DB 대기와 겹칠 수 있다(배지 콜드 674~757ms). 그 밖에 통째 읽기: 유령 탭 재결제 후보 500행(`ghost_orders.py:761`), 이력 탭 153행, 작업 묶음 Orders 의 structured_data.
- 2026-10-04: nav 배지 얇은 조회 울타리(사용자 "배지 세기 고치기" → "지금 운영에 올리기") → deploy `3c12c934` CI 4종 green → PR #496 production `08d05481`(10-05 08:4x KST 배포 SUCCESS, web Traceback 0). `_snapshot_projection` 이 원본을 20번 넘게 참조해 참조마다 TOAST 를 다시 풀던 것을, 처리 목록과 같은 울타리(안쪽 `#> '{}'` + OFFSET 0, `naver_list_snapshot.fenced_snapshot_source`)에서 한 번만 풀게. 스테이징 읽기 전용 A/B: 2,835행 실행 **412→103ms**, 공유 버퍼 적중 133,301→8,788, 행·문서·순서 전부 동일, 배지 244=244. 스테이징 실화면 `/` 콜드(Redis 30초 만료 뒤) diag: 렌더 안 SQL(sqlr) 86~93ms·tpl 약 350ms(웜 19ms) — 이제 배지 콜드의 대부분은 DB 가 아니라 파이썬 묶음 계산(약 250ms CPU)이다. 남은 같은 문제 후보: 유령 탭 `_ghost_snapshot_projection`(`ghost_orders.py`, 다른 세션 미커밋 편집 중이라 보류).
- 2026-10-05: 5차 묶음(사용자 "남은 항목 착수", 병렬 에이전트 6 + 감독 검토) → deploy `c5820629` CI 4종 green(PG 레인 포함), 스테이징 화면 7곳 200·Traceback 0. 운영 미반영(승인 대기).
  - P3-1 진단: diag 줄 끝에 context processor 별 시간 `ctxp=이름:ms/sqlms`(5ms 이상, 뒤에 등록된 것·블루프린트·람다 포함). 스테이징 `/erp/dashboard` 첫 값 `ctxp=inject_foms_nav_badges:19/18` — 하단 메뉴 배지(모바일 v2 셸, 프로세스별 30초 캐시)가 첫 후보. 운영 반영 뒤 평일 오전 피크로 확정.
  - P3-2: `/erp/drawing-workbench`·`/erp/completion`·작업대 `/triage/pane` 에 EPT-B7 헤더(스테이징 19·11ms 확인).
  - P3-8 서버: 출고 설정 요청당 1회(g, 저장·롤백 시 무효화), 같은 요청 사용자 재조회 제거(ERP 수정 4→1, 목록 2→1). 화면: 종 흔들기 무한→3번(유휴 메인 스레드 AS 70→22ms·대시보드 28→14ms, **화면 동작 변화**), PC 하단 탭 높이 강제 레이아웃 생략(33.7→1.4ms), sync.js 2→1회, 죽은 style.css 삭제.
  - P3-6: 정산 모집단이 판정이 읽는 경로만(울타리, 공용 `foms/services/common/jsonb_projection.py`) — 출력 3,675→801kB, 파이썬 디코드 약 50ms 절감, DB 실행 그대로. 스테이징 동치: 집계 13조합·실무 576조합 JSON 바이트 동일. 휴지통 표시 준비 88→24ms(HTML 동일).
  - P3-7: R2 어댑터를 rq 부모가 한 번 만들어 물려줌(잡당 약 5ms·로그 2줄 제거), 네이버 클레임 5종 0.5초 간격(429 사전 차단). "전체 다시 읽기" 묶음 잡·잠금 안 외부 호출은 제안만(발송 잠금은 중복 발송 방지라 그대로).
  - 설계서(승인 대기): `docs/specs/2026-10-05-perf-db-draft-flag-and-stats_SPEC.md`(P2-1 = 부분 인덱스 + id 목록 판정 권고, 스테이징 대시보드 쿼리 합 56.4→9.5ms 하한; P3-9 pg_stat_statements 켜기 절차·인덱스 정리 후보), `docs/specs/2026-10-05-heartbeat-304-before-render_SPEC.md`(P3-5 재개안 — 9월 시도는 적중 21%로 보류됐었다; 운영 304 렌더 하루 3,474건·1,334초).
  - 성능 밖 발견(미조치): ① 스테이징 실주문 4건(4237·4266·4301·4308)이 `meta.draft` 가 남아 모든 화면에서 숨어 있다 — 08-03 초안 되살아남 수정(`106df4c11`) 전 생긴 것, 운영 건수 미확인 ② 휴지통 복원이 초안 표식을 안 지운다(`foms/web/orders/trash.py:316`) ③ 대시보드 요약 숫자 캐시 키에 date·field·risk·status 필터가 없어 최대 300초 다른 필터 숫자를 보일 수 있다(코드 확인, 화면 미확인) — 생산 요약 키에 날짜·팀, 시공 mine 키에 이름·팀도 없음.
- 2026-10-05: 5차 묶음 운영 반영(사용자 "종 흔들기만 빼고 올리기") — 종 3번만 흔들기는 되돌림 커밋 `ad36eb8c`(테스트가 "계속 흔든다" 결정을 잠금)까지 함께 실어 순변화 없음. PR #498 production `73718aee`(배포 SUCCESS, web·WORKER Traceback 0, rq 부모 `preloaded=…,foms.services.storage`). 다음 평일 오전 피크의 `ctxp` 로 P3-1 범인 이름을 받는다.
- 2026-10-05: 숨은 실주문 운영 확인(사용자 승인 1회, 읽기 전용, 이름·전화 미출력): `meta.draft=true` 이면서 status≠DRAFT 인 **살아 있는 주문 7건**(4237·4266·4301·4308·4409 MEASURE/RECEIVED 07-01~07-15, 4600 RECEIVED 08-01, **5078 RECEIVED 09-01**), 삭제된 것 52건, status=DRAFT 인 것 0건. 5078 은 08-03 초안 되살아남 수정(`106df4c11`) **뒤에** 생겼다 — 아직 그 상태를 만드는 길이 남아 있다. 데이터는 손대지 않음. 원인 조사·DB 설계서 실행(스테이징)·하트비트 재개는 진행 중.
- 2026-10-05: 6차 묶음(사용자 "DB 설계서 추천안대로 스테이징부터"·"하트비트 전체 재개") → deploy. 운영 미반영.
  - P2-1: 초안 술어의 `meta.draft` 가지를 부분 인덱스 `ix_orders_meta_draft_true`(마이그레이션 `draftidx_00`, CONCURRENTLY·INVALID 이면 배포 중단) + 번호 목록 대조로. 스테이징 읽기 전용 동치: 전 행 3,524 × 필터 4종·앱 쿼리 94개·네이버 후보 237회 차이 0(음성 대조 status-only 는 18쿼리 차이). 숨은 실주문은 그대로 숨김. 대시보드류 33쿼리 합 704→394ms(로컬 PG17 에 스테이징 표 사본, 하한 393), `/erp/dashboard` 52→8ms, 완료 API 13→2.9ms(설계 기대 0.6 — 플래너 추정 오차, `= ANY(ARRAY())` 형이면 0.41ms 이나 설계 밖이라 보류). 인덱스 없이 새 코드가 돌면 오히려 느림(816→1,085ms) — 마이그레이션 유효성 검사가 관문.
  - P3-9 스테이징: `pg_stat_statements` 확장 1.11 설치·`track_io_timing=on`(사용자 승인, 스테이징만). 4,795/5,000 칸이라 dealloc 감시 필요. 운영은 별도 승인.
  - P3-5: 0단계 — 240초 하트비트가 50초 탭 3개를 또 부르던 중복 제거(탭당 시간당 29~43회, 운영 추정 하루 330~470건). 1단계 — 생산 탭 렌더 전 304 키 그림자 관측(`foms/services/production_fragment_version.py`·`common/fragment_prerender.py`, 응답 불변·기본 꺼짐 `FOMS_FRAGMENT_PRERENDER_SHADOW_ENABLED`, Redis 끄기 키). 키 비용 스테이징 약 13ms(렌더의 9~13%). 렌더 입력 기록 계약·변이 21종·음성 대조 11. 다음: 운영 env 켜기(승인) → 영업일 5일 관측 → 2단계.
  - 숨은 주문 원인 조사서 `docs/plans/2026-10-05-hidden-draft-flag-orders-investigation.md`: 6건은 08-03 수정 전 레이스 잔재(지금 코드는 닫힘), 5078(09-01)은 휴지통 복원 경로 유력(초안 "버리기" → 복원이 표식을 안 지움, 로컬 재현). 단계 쓰기 3곳도 초안을 안 거른다. 데이터 정리 때 실측 알림톡이 지난 날짜를 안 걸러 7월 안내가 지금 나갈 위험 — 정리 방법·운영 읽기 R1~R9 는 승인 대기.
- 2026-10-05: 6차 묶음 운영 반영 — PR #499 production `b137aa04`(마이그레이션 `draftidx_00` 운영 약 1초·인덱스 valid 16kB, web Traceback 0). 운영 web 에 `FOMS_FRAGMENT_PRERENDER_SHADOW_ENABLED=1`(GraphQL variableUpsert skipDeploys, 이 배포부터 적용) — 공휴일이라 `[FragVer2]` 줄은 아직 0. 스테이징 관측 확인: new→hit, 304 그대로, key_ms 46~135(렌더 145~185 — 설계 기준 30% 를 넘을 수 있어 관측 판정 대상).
- 2026-10-05: 운영 `pg_stat_statements` 켬(사용자 "지금 켜기"): `CREATE EXTENSION`(1.11)·`ALTER SYSTEM SET track_io_timing=on`·reload 만 실행. 08-25 부터 쌓인 4,827종·호출 1,770만 회가 이미 있다(dealloc 26). 사전 점검: 슈퍼유저·preload 됨·5분 넘는 트랜잭션 0.
- 2026-10-05: 숨은 주문 원인 확정(운영 읽기 R1~R9, 승인 1회): 5078 = 초안 생성 00:16 → 같은 직원 휴지통 "주문 1개 복원" 00:22, ORDER_CREATED 없음 → **휴지통 복원 경로 확정**. 나머지 6건 = 08-03 전 레이스 잔재(7월 복원 기록 없음, 마지막 쓰기 = 자동저장). R6·R7 = 0(레이스 재발 없음). 지운 초안 중 34건 이상은 지금 복원하면 같은 모양. 실측 알림톡 자동 발송 30일 0건. 수정 설계서 `docs/specs/2026-10-05-hidden-draft-orders-fix_SPEC.md`(복원 = 초안으로 되돌리고 편집 화면으로, 단계 쓰기 5길 409, 밤 감시) — 스테이징 확인: 숨은 4건 모두 직원이 같은 고객을 새 주문으로 다시 넣어 두었다 → 그냥 되살리면 중복. 운영 정리는 주문별 결정·승인 대기.
- 2026-10-05: 숨은 초안 재발 막기(사용자 "초안은 복원 못 하게"·"스테이징까지 진행"·"올리기"·7건 정리 "보류") → deploy `ed0f96d6` CI 4종 green → PR #501 production `f7d0c49c`(web·WORKER Traceback 0). 운영 숨은 7건 데이터는 그대로. 규칙 한 곳 `foms/services/orders/draft_guard.py`("meta.draft 참 ⇒ status ∈ {DRAFT, DELETED}"): 휴지통 복원 2길(일괄·모바일)이 초안을 서버에서 거절하고 목록에 "작성 중 초안 — 복원 불가"(스테이징 지운 초안 35건 모두 비활성 확인), 단계·상태 쓰기 5길(정본 전이·강제 변경·일반 상태·칸 수정 status·퀘스트 승인)이 초안을 409 `DRAFT_NOT_PROMOTED`(관리자도), 복원은 주문별 `ORDER_RESTORED` 감사·버리기는 `ORDER_DRAFT_DISCARDED` 이벤트. 감시 도구 `tools/ops/check_draft_flag_invariant.py`(읽기만, 위반 exit 3)는 7건 정리 뒤 `tools/cron/nightly.py` 의 `cleanup_order_drafts` 다음에 건다. 새 테스트 46건(가드를 끄면 초안 거절 28건 전부 실패 확인), 전체 12,485 passed.
- 2026-10-05: 주문 대시보드 숫자판 캐시 키 결함 수정(사용자 "요약 숫자 문제 확인") → deploy `39ff6291` CI 4종 green → PR #503 production `c8919be8`. 숫자판은 `_q_stats`(검색어·내 담당·오늘·날짜+현장·위험·상태·팀을 복제 전에 건다)에서 세는데 키 v4 가 date·field·risk·status 를 빠뜨려 TTL 300초 동안 앞 필터 숫자가 나왔다. 스테이징 실화면 전: status=ON_HOLD 목록 0건인데 단계 합계 532(필터 없는 값) → 후: 0, 필터 없음 532. 키 v5 + '오늘'은 KST 날짜. 생산·시공 키는 확인 결과 빠진 축 없음(설계서 하트비트 조사의 주장 정정). 정적 계약 "복제 전 filters.* ⊆ 키 축" 추가.
- 2026-10-06: 평일 운영 재측정(예약이 창 재시작으로 사라져 13:30 수동 실행, 로그 읽기+pg_stat_statements 스냅샷 1회·reset 없음). **P3-1 범인 확정 = `inject_foms_nav_badges` 의 `GROUP BY orders.status` 배지 개수 쿼리**: 09:00~13:30 ctx≥300 457건 전부에서 최장 processor, p50 694·p95 1,294ms, 99% SQL 대기(ctx≥300 비율 56%·ctx 중앙 696ms — 10-02 61%·663ms 와 같음). pgss: 담당자 필터형이 11,731회·평균 696ms 로 총 실행 시간 2위, 비슷한 10종 합계 1위, 회당 공유 블록 약 11만·디스크 0 (4,570행에 `structured_data` `#>>`·ILIKE 반복 해제 연산 비용). 작업대 처리 탭 p50 390→731·p95 1,068→1,427ms 이지만 wg_fetch·wb_work_groups·wb_ghosts 는 같거나 감소, wb_template 평균 123→260ms 만 늘어 배지 쿼리 섞임으로 추정; 이력 p50 124ms(표본 11). `[FragVer2]` 607줄 MISMATCH·race·abandon 0, hit 63%·miss_same_body 21%·miss 10%·new 6%, key_ms p50 65 > render_ms p50 41(키 비용 30% 초과 98%) — 지금 모양으론 미리 그리기 이득 없음. HTTP 같은 시간대: /erp/dashboard p50 −46%·/erp/measurement −47%(p95 1.1~1.2초 유지), triage +20%·production/dashboard +19%, /trash(24건)·settlement(0건) 판정 보류. 한계: pgss 는 08-25 누적, 11:18 KST 운영 배포 `0aa58303` 로 창 중간 캐시 비움. 후보: 배지 쿼리 초안 판정을 부분 인덱스 술어로·담당자 필터 정규화·전체 1회 세고 파이썬 거르기.
- 2026-10-06: P3-1 배지·실측 목록 "내 주문" 조건 수정(사용자 "추천안으로 스테이징까지"·"실측 화면 목록도 같이"·"지금 운영에 올리기") → deploy `2a3df97c`·`108d8feb` CI green → PR #508 production `4b07fac0`(web·WORKER Traceback 0). 공통 헬퍼 `erp_permissions.mine_membership_clause`(조건별 `orders_mine` id UNION 멤버십). 스테이징: 영업 배지 90→7ms, 실측 메인 목록 37~43→7~9ms, 시공 1→3~4ms. 동일성 배지 14명·실측 31명×4경로 124/124. 운영 효과 확인은 다음 평일 pgss 새 queryid(`orders_mine` 포함) 평균·ctxp 로(기대 배지 100ms 이하). 설계서 `docs/specs/2026-10-06-nav-badge-count-query_SPEC.md`.
- 2026-10-07: PR #508 운영 효과 확인(09~13시 KST vs 10-06 같은 시간대, 로그+pgss 스냅샷 1회·reset 없음). ctx≥300 388건 55% → 124건 29%, 그 중앙 689→395ms; 배지 처리기 p50 688→394·p95 1,237→761ms(여전히 느린 요청 최장 processor). 1초 넘는 요청 160→32건, 주원인 SQL 대기→CPU. pgss `orders_mine` 배지 꼴 2종 평균 221ms(678회)·9ms(795회) vs 옛 OR 691ms; 실측 목록 옛 OR 꼴 하루 호출 증가 0. 경로 p95(전후 하루, 분할 10-07 00:00Z): /erp/measurement 1,159→659, /erp/dashboard 1,182→660, triage 1,367→967, production/dashboard 1,136→487. 한계: pgss 누적이라 옛 배지 꼴 +327회가 배포 전 1시간 40분 몫인지 못 가름, 02:16Z 무관 배포(#511). 남은 꼬리: 무거운 배지 꼴 221ms(도면·관리자 범위 추정).
- 2026-10-07~08: "내 주문" UNION 확대 운영 반영 — 이력·통합 검색·도면 작업대 PR #512 production `d8ae4a81`(10-07, Traceback 0); 60일 범위 화면 7곳 HYBRID(가벼운 조건은 범위 넣은 UNION, 도면 문서 ILIKE 만 OR, `is_doc_scan_mine_cond` 명시 표시) PR #514 production `0cc902d4`(10-08, web·WORKER Traceback 0). 스테이징 17명 최악 44~54% 감소·+10ms 넘는 사용자군 없음·동일성 119/119. 승격 때 선행 의존으로 잡힌 캐시 탭별 비우기(3679913b)는 운영에 이미 `6c35846e`·`3559a317` 로 있어 제외; 인벤토리 줄 번호만 승격 브랜치에서 재생성. 설계서 `docs/specs/2026-10-07-mine-filter-scoped-screens_SPEC.md`.
- 2026-10-08: 오전(00:00~01:22Z) 효과 측정 — 배지 p50 366→26ms, ctx≥300 28%→4%, 옛 OR 꼴 25종 호출 증가 0(#508 의문 해소), HYBRID 꼴 평균 1~12ms. 반면 경로 p50 1.4~1.7배(대시보드 136→210, 실측 205→318). 운영 읽기 진단: 이력은 지금 UNION 이 최선(도면·관리자 옛 OR 418~593 → 14~74ms, HYBRID 는 전체 기간이라 약 300ms 로 탈락, 29명 최대 71ms, 동일성 40/40); pgss 285~391ms 꼴은 10-07 19:34~19:51 KST 17분에만 나타남(원인 미확정). 경로 느려짐은 코드 아님(판정 꽤 확실): 정적 파일 4→6·알림 수 22→32ms 등 무관 경로까지 고르게 1.4~1.5배, 부하 17% 감소에도 web vCPU 0.020→0.021 동일 = 공유 서버 흔들림. diag cpu 115→292 는 400ms 문턱 선택 효과(배지가 빨라져 가벼운 요청이 표본에서 빠짐). 다음 평일 가벼운 경로가 돌아오는지로 확정.
- 2026-10-12: 평일 재측정(09~13시 KST vs 10-07 같은 시각, 로그·지표 읽기만) — **10-08 느려짐은 공유 서버 흔들림으로 확정**: 가벼운 경로 p50 알림 수 23→23·rum 19→20(10-08 32·28), 요청당 CPU 10-07 0.50~0.59·10-08 0.65·10-12 0.47~0.58. 부하 1.47배(분당 41.2→60.7)에도 화면 p50 ±10% 안(대시보드 146→135, 실측 246→234, 생산 117→126, 이력 35→37, 시공 160→169, AS 96→89), 5xx 0. diag cpu 중앙 170·292·162 = 10-08 은 표본 치우침. 남은 꼬리: 배지가 특정 시간대(00:00~00:25Z 72건 중 45, 02:30~03:30Z 65건 중 61)에만 약 380ms(DB 366) — 사용자별 30초 캐시라 특정 사용자 몫으로 추정(로그에 사용자 없음), 10-08 의 배지 4% 도 그 사용자 부재 몫일 수 있음. pgss 무거운 배지 꼴(도면 문서 ILIKE 갈래 추정) 후보.
- 2026-10-12: 배지 꼬리 원인 확정(운영 읽기) — 사용자 1명(영업팀·관리자 역할·이름≠아이디·내 주문 자동)만 무거운 꼴(도면 문서 전체 ILIKE 갈래 2개). 꼬리 71건 중 67건 한 PC, 대조 31/31 같은 사용자. 갈래의 인덱스/통째 읽기 비용 차이 3% 라 GIN 대기 목록이 쌓이면 통째 읽기로 바뀜(04:50 77ms → 05:05 412ms). 대안: 배지를 팀 기준으로(235→4ms, 의미 변경) 또는 도면 담당 칸 전용 인덱스(마이그레이션). **사용자 결정 변경: 배지를 팀 기준으로**(관리자 역할도 소속 팀 범위, 팀 없으면 all; `dashboard_counts._badge_mine_scope`).
- 2026-10-13: 배지 팀 기준(PR #538 production `169927f7`, 10-12 08:08Z) **효과 확인** — 09~13시 KST vs 10-12: diag 배지 p50 382→23·p95 490→49ms, 200ms 초과 196건 중 119 → 168건 중 4; 해당 PC 배지 DB 200ms 초과 78→0번(중앙 393→8ms). pgss 무거운 배지 꼴 +281번은 배포 전 몫(추정 310~390) 안, 영업 범위 꼴 +1,453번 평균 7.9ms. 화면 p50 은 전체로 1.5배 느렸으나 무관 경로(알림 수 23→35·rum 20→33)도 같이 느려 공유 서버 흔들림(추정); 그 PC 화면 중앙 28~32% 빨라짐. 한계: 하루 한 쌍, 창 안 재배포 5번.
- 2026-10-14: 서버 흔들림 확인(09~13시 KST, 로그·지표 읽기만) — 10-12 수준 미복귀(약 1.35배)지만 원인은 코드·부하·재배포 아님: 운영 web 2대 중 1대만 계속 느림(알림 수 p50 27 대 34ms, 요청당 CPU 0.48 대 0.77). 10-13 도 서버별로 갈림(느린 4대 1.00~1.06, 정상 4대 0.37~0.51), 01:45~03:00Z 배포 묶음은 정상(알림 수 23). 10-13 #544 부터 Python 코드 변경 0, 10-14 재배포 0·분당 47.6건(10-12 60.7). 정상 쪽 서버 화면 p50 은 10-12 와 비슷(대시보드 146·생산 147). 5xx 0. 판정: 공유 호스트 배치 운(느린 인스턴스) — 재배포 시 다른 호스트로 옮겨지면 풀릴 것(추정). 한계: 호스트 직접 계측 없음.
- 2026-10-14 오후: 사용자 승인으로 운영 web 같은 코드 재배포(GraphQL serviceInstanceRedeploy, 05:08:50Z, SUCCESS). 05:11~05:35Z 새 두 대 모두 정상 이상: 알림 수 p50 19/20ms(10-12 23), rum 16/14, 요청당 CPU 0.37/0.34(직후 10분 제외), 대시보드 113/97·실측 176/148·생산 106/99ms(10-12 135/234/126), 5xx·Traceback 0. **느린 인스턴스(공유 호스트 배치) 판정과 맞음.** 한계: 오후 24분·서버당 25~41건.
- 남은 것(2026-10-05 기준): ① #512·#514 운영 효과 측정(평일 오전 로그·pgss) ③ 운영 숨은 초안 7건 정리(보류, 메모리·설계서 §3) ④ 하트비트 2단계(관측 영업일 5일 뒤, 키 비용 기준 30% 초과 우려) ⑤ 제안만: 완료 API `= ANY(ARRAY())`(2.9→0.4ms), 네이버 "전체 다시 읽기" 한 잡 묶음, 잠금 안 외부 호출.
