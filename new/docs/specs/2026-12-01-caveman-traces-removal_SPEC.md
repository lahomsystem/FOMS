# 저장소에 남은 caveman 흔적 지우기 Spec
> 작성일: 2026-12-01 | 상태: 승인(2026-12-01, "좋아요, PC 정리 뒤 시작") — PC 정리 확인 뒤 구현

## 1. What — 무엇을 하는가

### 1.1 최종 결과물
PC 에서 caveman 플러그인을 지운 뒤, 저장소에 남은 caveman 흔적 넷을 지운다. "한자 금지"와 "한국 원어민 말투" 규칙은 그대로 둔다 — 지우는 것은 "caveman 보다 우선한다"는 덧말뿐이다.

### 1.2 왜
- caveman 은 답을 짧게 줄여 쓰게 하는 Claude Code 플러그인이다. 2026-08-28 에 한글 답에 한자가 섞여 나와 "한자 금지" 규칙을 넣으면서 "압축 스킬(caveman)의 축약 지시보다 이 규칙이 우선한다"를 덧붙였고, 11-29 "원어민 말투" 줄에도 같은 덧말이 붙었다.
- 사용자 결정(2026-12-01, 그대로): "니가 gstack, caveman 필요없으면 pc에서 지워". 검토 결과 저장소에서 caveman 을 실행하거나 읽는 코드는 0곳, caveman 이 켜져 있어야 통과하는 시험도 0곳이다.
- caveman 이 없으면 덧말은 없는 것을 가리키는 글이 된다.

### 1.3 할 일
| # | 파일 | 바꿈 |
|---|---|---|
| ① | `CLAUDE.md` 4행 · 5행 | 끝의 " — 압축 스킬(caveman)의 축약 지시보다 이 규칙이 우선한다" 삭제(두 군데). 규칙 본문은 그대로 |
| ② | `skills-lock.json` | 파일 삭제(caveman 스킬 7개의 잠금 파일. 읽는 코드 0곳) |
| ③ | `tests/contracts/runtime/test_ptc_physical_exactness.py` | 최상위 허용 목록의 `"skills-lock.json"` 줄 삭제(② 와 짝) |
| ④ | `.gitignore` 130행 | 주석의 "caveman 사본" 낱말 삭제(무시 규칙 `.agents/` 는 그대로) |

### 1.4 하지 않는 것
- `docs/` 안의 옛 기록 16개 파일(결정 · 조사 · 계획 문서)의 caveman 언급 — 그때의 기록이라 그대로 둔다.
- PC 쪽 설치본 지우기 — 저장소 밖이다. PC 세션 작업 카드("PC 에서 gstack · caveman 지우기")가 맡는다.

## 2. How

### 2.1 순서 조건 (가장 중요)
**PC 에서 caveman 이 지워졌다고 사용자가 알려 준 뒤에만 구현한다.** caveman 이 켜진 채로 덧말부터 지우면, PC 세션에서 한자와 토막 난 말이 돌아올 수 있다.

### 2.2 방향
- 가지: `deploy` 에서 새로 딴 가지 → `deploy` 로 PR. 운영에는 사용자가 따로 말할 때만 올린다.
- 앱 코드 변경 없음. 되돌리기는 커밋 하나 `git revert`.

## 3. Steps
- [x] 1. 사용자 확인: PC 에서 caveman 을 지웠다 — 사용자 말(12-01 "caveman, gstack 다 삭제 됐어") + PC 세션 기록(플러그인 설정 · 마켓 등록 · 캐시 · 전역 스킬, gstack 스킬 9종 · 종료 훅 · `~/.gstack` 삭제)
- [x] 2. ① ~ ④ 수정
- [ ] 3. `tests/harness` · `tests/contracts` 통과 → 커밋 → PR
- [ ] 4. `DECISIONS.md` 에 결정 기록, 05-28 "Caveman default agenting style" 결정이 끝났다고 표시

## 4. 검증 기준
- [ ] `git grep -i caveman -- ':!docs'` 결과 0줄
- [ ] `python -m pytest tests/harness tests/contracts -q` 통과(허용 목록 시험은 커밋한 나무를 읽으므로 커밋 뒤에 본다)
- [ ] `CLAUDE.md` 에 "한자를 쓰지 않는다" · "한국 원어민" 문장이 그대로 있다

## 5. 참고 자료
- `docs/specs/2026-12-01-gstack-copy-removal_SPEC.md` — 같은 날 gstack 복사본 삭제
- `docs/harness/policy/DECISIONS.md` — 05-28 caveman 결정 2건 · 09-10 "유지" 결정 · 12-01 gstack 결정의 "남은 것"
