# 생산 구역 진행 글

계획서는 `docs/plans/2026-12-25-r17-production-plan.md`, 가지는 `clean/production-area` 다. 창이 바뀌면 이 글부터 읽고 이어 간다.

## 지금 상태 (2026-12-25)

- 바탕 `73f5bff90` 에서 시작했다. `cloud_ready.sh` 결과는 `APP_OK`, 선반은 못 찾은 파일 0 이다.
- 옮길 표 19장(`tools/qa/moves/production/`)을 미리 보기로 돌려 모두 종료 0 을 확인했다. 아직 옮긴 코드는 없다.
- 다음 할 일: a1(폴더와 스위치 자리) → 표 하나(m1 자재)를 끝까지 해 보기 → 나머지 표.

## 계획에서 바꾼 것

1. `production_screen` 스위치를 따로 두지 않고 `production_floor` 의 둘째 단계로 합친다. 그래서 스위치는 일곱이 아니라 여섯이다.
   계획서는 `area_switch.install` 에 겹침 검사가 없다고 보았지만, 지금 바탕은 두 구역이 같은 주소를 달면 `ValueError` 를 내고 `test_endpoints_do_not_overlap` 도 막는다.
   첫 단계에서는 옛 템플릿을 그대로 그려 HTML 을 글자까지 견주고, 그다음에 화면을 옮긴다. 켜는 것은 한 번이다.
2. 펜 기록과 도면 수정 요청은 `owners.md` 6절대로 생산이 옮긴다. 파이썬 열하나는 `R17-added.json` 이 적은 대로 `production_marks` 에 넣는다.
   스크립트 열둘과 `pen-record.css` 는 작업 j10 으로 더한다. 도면 최종 펜 화면도 싣는 파일이라 옛 파일은 남긴다.
3. 계획서가 바탕 파일을 고치라고 한 곳은 고치지 않고 `production-needs.tsv` 에 적는다.
4. z1(뒤에서 도는 일)은 스위치를 운영에서 14일 켠 뒤의 일이라 이번에 하지 않는다.

## 갈림 줄을 넣은 옛 파일

아직 없다.

## 안내서에서 막히거나 모호했던 것

1. **`tools/qa/in_step.py` 가 바탕에 없다.** 덩이가 끝났다는 기준에 들어 있어 지금은 그 줄을 채울 수 없다. 이름을 남기는 도구 `leave_names.py` 와 `tests/support/moved_in_place.py` 도 없다. 생길 때까지는 `git diff <옮길 때 커밋> origin/clean/base -- <옛 파일>` 로 보고 "도구로는 못 봄"이라고 적는다. 작업 a3 도 이 도구를 기다린다.
2. **구역 묶음 이름과 스위치 이름이 다르다.** 이 묶음은 스위치가 여섯이다. 명령의 `<스위치>` 자리에 묶음 이름 `production` 을 넣으면 돌지 않는다.
3. **스위치가 없는 폴더(`production_base`)를 어떻게 두는지 안내서에 없다.** 코드를 보니 `routes` 폴더를 두지 않으면 된다. `TITLE` 과 `OLD_AREA` 는 그래도 적어야 한다. 이런 폴더는 `compare_area.py` 와 `area_tests.py` 로 따로 견줄 수 없어, 그것을 부르는 스위치를 견줄 때 함께 본다.
4. **안내서와 `owners.md` 와 계획서가 서로 다를 때의 차례가 일부만 적혀 있다.** 안내서가 계획서보다 먼저라는 말은 있지만 `owners.md` 자리는 없다. 더 나중에 정한 글이라 `owners.md` 를 계획서보다 먼저로 보았다.
5. **가지 이름이 안내서와 다르다.** 받은 지시대로 `clean/production-area` 를 쓴다.
