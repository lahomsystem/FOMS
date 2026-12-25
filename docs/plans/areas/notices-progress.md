# 알림 — 진행 글

**지금 하는 것:** 준비를 마쳤고, 옮길 표를 확인하는 작업(p0)과 뒤에서 도는 첫 묶음(n1)을 시작한다.

**다음에 할 것:** p1(준비물) · p2(시험 길 표) · c0(빈 틀) → n1 → n2 → n3. 그동안 k1.

가지 `clean/notices`. 계획서 `docs/plans/2026-12-25-r8-notices-plan.md`, 작업표 `notices-tasks.json`, 옮길 표 `tools/qa/moves/notices/`.

## 이어서 할 때 볼 것

- 컴퓨터가 새것이면 `bash tools/qa/cloud_ready.sh` 부터 돌리고, 명령마다 앞에 `. /tmp/foms-env.sh;` 를 붙인다.
- `docs/guides/AREA_MOVE_GUIDE.md` 가 계획서보다 먼저다. 계획서에는 옛 파일에 이름만 남기라고 되어 있지만 그 일은 하지 않는다. 뒤에서 도는 코드는 새 자리에 옮겨 두고 `tests/support/moved_in_place.py` 로 똑같이 도는지만 본다.
- 바탕(`foms/core` · `frontend/shell` · `tests/conftest.py` · `tools/qa` 도구)은 고치지 않는다. 필요한 것은 `notices-needs.tsv` 에 적는다.
- 알림 구역의 새 코드는 `foms.core.alimtalk` 를 부르지 않는다. 끝없이 돈다.

## 작업별 상태

| 작업 | 상태 |
|---|---|
| p0 옮길 표 | 하는 중. 표 열두 장의 미리 보기가 모두 종료 0 |
| p1 준비물 · 주소 목록 · 견주기 표 | 아직 |
| p2 시험 길 표 · '한 번만' 시험 | 아직 |
| c0 빈 틀 넷 | 아직 |
| n1 글 · 규칙 · 갈 곳 | 아직 |
| n2 받는 사람 · 배지 · 실시간 | 아직 |
| n3 휴대폰 알림 보내기 | 아직 |
| n4 재촉 · 되새김 | 아직 |
| n5 시공자 알림 · 시공일 알림톡 | 아직 |
| n6 도면 마감 · 당일 실측 | 아직 |
| added 새로 맡은 알림 파일 | 아직 |
| k1 알림톡 · 문자 보내기 | 아직 |
| k2 알림톡 화면 서버 | 아직 |
| k3 주문 화면의 알림톡 창 셋 | 아직 |
| a1 종 알림 주소 | 아직 |
| a2 휴대폰 알림 받기 | 아직 |
| a3 알림 패널 | 아직 |
| a4 급한 알림 창 · 관리자 알림 보내기 | 아직 |
| b1 공지 서버 | 아직 |
| b2 관리자 공지 화면 | 아직 |
| b3 직원 공지 창 · 목록 | 아직 |

## 정한 것과 까닭

- 폴더는 넷이다: `notify`(뒤에서 도는 코드) · `alerts` · `notice_board` · `alimtalk`. `notices` 는 옛 `templates/notices/` 와 이름이 겹쳐 쓰지 못한다.
