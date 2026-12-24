# Auth (canonical web slice — FR20)

## 목적

인증·세션·로그인/프로필 **페이지**의 canonical web owner를 둔다.

## 주요 모듈

| 모듈 | 역할 |
|------|------|
| `__init__.py` | 패키지 초기화 |
| 기타 `*.py` | 인증 관련 페이지 라우트 |

로그인 · 회원 관리 · 비밀번호 재설정 주소는 모두 이 디렉터리의 `routes.py` 에 있다. 인증만 따로 다루는 API 폴더는 없다.

## 읽기 순서

1. `foms/platform/blueprints.py` — auth blueprint 등록
2. 본 디렉터리

## 금지 의존성

- quarantine/non-product 트리 import 금지.
