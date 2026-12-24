# WDCalculator (canonical web slice — FR20)

## 목적

견적 계산기 코드가 어디에 있는지 알려 주는 안내문이다. 이 디렉터리에는 코드가 없다.

## 주요 모듈

| 자리 | 역할 |
|------|------|
| `foms/api/wdcalculator/blueprint.py` | 화면(`/wdcalculator`, `/wdcalculator/product-settings`)과 JSON API |
| `foms/services/wdcalculator/` | 가격 계산 · 제품 목록 · 표시 순서 · 프리랜서 견적 |
| `wdcalculator_db.py` · `wdcalculator_models.py`(루트) | 견적 계산기 DB 연결과 표 |
| `templates/wdcalculator/` | 화면 틀 |
| `static/js/wdcalculator/` | 화면 스크립트 |

## 읽기 순서

1. `foms/platform/blueprints.py` — blueprint 등록
2. `foms/api/wdcalculator/blueprint.py`
3. `foms/services/wdcalculator/`
4. `static/js/wdcalculator/` — 불러오는 순서와 파일별 역할은 `docs/context/wdcalculator-static-js-chunk-map.md` 참고

## 금지 의존성

- quarantine/non-product 트리 import 금지.
- 다른 모듈을 그대로 다시 내보내기만 하는 파일을 새로 만들지 않는다.
