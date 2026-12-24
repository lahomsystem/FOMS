# `foms.services` — 서비스 코드 안내

업무 규칙과 여러 화면이 함께 쓰는 기능을 두는 곳이다. 주소(라우트)는 `foms/api/` 와 `foms/web/` 에 둔다.

## 쓰는 법

- 쓸 모듈을 바로 import 한다. 예: `from foms.services.common.business_calendar import ...`
- 폴더의 `__init__.py` 에 다른 모듈을 다시 내보내는 코드를 새로 넣지 않는다. 불러오는 길이 둘이 되고, 서로를 부르다 import 가 깨질 수 있다(`foms/services/orders/__init__.py` 설명 참고).
- 폴더를 새로 만들면 `tests/contracts/runtime/foms_namespace_surface_tests.py` 의 허용 목록에도 이름을 넣는다. 아무거나 담는 폴더는 만들지 않는다.

## 어디에 무엇이 있나

| 자리 | 내용 |
|------|------|
| `common/` | 여러 화면이 함께 쓰는 도구. 영업일 계산은 `common/business_calendar.py` |
| `orders/` 와 바로 아래 `order_*.py` · `erp_*.py` | 주문과 ERP 화면 |
| `files/` 와 `storage.py` | 파일 올리기 규칙과 권한, 저장소 연결 |
| `notifications/` | 알림. 실시간 알림은 `notifications/realtime_notifications.py` |
| `channel_*.py` | 채널톡 |
| `measurement/` 와 `measurement_*.py` | 실측 |
| `drawing/` 와 `drawing_*.py` | 도면 |
| `production/` 와 `production_*.py` | 생산 |
| `shipment/` 와 `shipment_*.py` | 출고 |
| `construction/` 와 `construction_*.py` | 시공 |
| `cs/` 와 `as_*.py` | 완료 화면과 AS |
| `integrations/` | 네이버 커머스 같은 바깥 서비스 연결 |
| `jobs/` | 워커가 처리하는 작업 |
