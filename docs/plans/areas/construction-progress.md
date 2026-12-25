# 시공 구역 진행 글 (R7)

- **지금 하는 것**: 옮길 표대로 서버 코드를 새 자리로 옮기고(h1 · h2 · h3 · w1 · w2 · w3 · s1) 견주기 준비물(p1 · p2)을 만든다.
- **다음에 할 것**: 서버 코드의 긴 함수를 나누고, 이어서 화면 조각(f1 ~ f5)을 옮긴다.

가지 `clean/construction`(바탕 `clean/base`, 시작 커밋 `123bc64b0`). 계획서 `docs/plans/2026-12-25-r7-construction-plan.md`, 작업표 `construction-tasks.json`.
덩이(스위치)는 셋이다: `construction_home`(시공 화면) · `construction_work`(시공 처리) · `as_installer`(AS 기사).

## 작업별 상태

| 작업 | 무엇 | 상태 |
|---|---|---|
| 준비 | 컴퓨터 준비 · 글 읽기 | 끝(`cloud_ready.sh` 종료 0) |
| p1 · p2 | 견주기 준비물 · 시험 표 | 하는 중 |
| c0 | 빈 틀 셋 | 하는 중 |
| h1 · h2 · h3 | 시공 화면 서버 | 하는 중 |
| w1 · w2 · w3 | 시공 처리 서버 | 하는 중 |
| s1 | AS 기사 | 하는 중 |
| f1 ~ f5 | PC · 태블릿 · 휴대폰 · 현장 상세 · 완료 확인 창 | 아직 |
| z1 · z2 · z3 | 덩이마다 견주기 | 아직 |

## 정한 것과 까닭

- 계획서와 지침서가 다르면 지침서를 따른다. 그래서 바탕(`foms/core` · `frontend/shell` · 등록 파일)은 고치지 않는다. 옛 코드가 바뀌었는지는 공용 `in_step.py` 와 장부로 본다.
- 도면 고르기 둘(`as_visit_drawings.py` · `my_drawings.py`)은 공용 틀이 옮긴다. 새 코드는 옛 자리에서 부른다.

## 갈림 줄을 넣은 자리

아직 없다.
