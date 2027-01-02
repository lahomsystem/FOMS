# Architecture Decisions Log

> AI 세션 간 중요 기술/아키텍처 결정을 기록합니다.
> **규칙**: 최대 15개 유지. 초과 시 가장 오래된 것을 `docs/evolution/`로 이동.
> **현황(2026-09-07)**: 항목 25개 — 규칙 위반 상태로 정리 보류. 착수 시점 23개였고 이 세션이
> 2건(AS-AXIS-01·ept_b8 정정)을 더했다. 정리(가장 오래된 10건 이동)도 상한 개정도 이번 래칫
> 세션 범위 밖이라 **간극을 기록으로만 남긴다** — 이 줄이 없으면 다음 세션이 규칙 줄 전체를
> 무시하게 된다. 추적: `docs/plans/2026-09-07-foms-now-ratchet-ledger.md` 후속 항목.
> **검색**: 각 결정의 `키워드` 태그를 Grep 검색하여 관련 결정을 빠르게 찾을 수 있습니다.

---

### [2027-01-02] 지역 운임표가 있는 기사님은 지정한 지역 밖이면 운임이 0원이다
- **결정**: 지정한 지역 밖으로 간 날은 운임을 0원으로 센다. 같은 날 지정한 지역도 갔으면 그 지역 운임은 그대로 드린다. 주소가 비었거나 어디인지 가릴 수 없으면 0원으로 정하지 않고 보류한다.
- **사장님 결정(글자 그대로)**: 2027-01-02 "지정해놓은 지역외 운임 없음 (현재 운임 보류로 뜸)". 같은 날 결재함 G-018에서 '올리기'를 고르셨다.
- **왜**: 전에는 지정한 지역 밖이 모두 보류로 떴고, 주소의 글자만 견주어 부산 해운대구에도 대구 운임이 나갔다.
- **받아들인 위험**: 아직 마감하지 않은 달의 그런 날은 금액이 줄어든다. 운영에서 보류가 몇 건 생길지는 올리기 전에 세지 않았다. 마감한 달은 바뀌지 않는다.
- **되돌리기**: #1498에서 수당-003의 커밋 셋만 되돌린다. 올린 뒤에 마감한 달은 금액을 따로 확인한다.
- **영향**: `foms/services/installer_pay/freight_region.py`, `region_places.py`, 정산 → 설치 시공비
- **키워드**: 수당-003, 지역 운임, 지역 밖, 0원, 운임 보류

### [2027-01-01] 지사 실측비는 정한 거리를 다 채워야 더한다 — 2026년 12월 정산부터
- **결정**: 지사 기사님의 실측비는 거점에서 손님 집까지의 찻길 거리로 계산한다. 기본 거리를 넘은 뒤 정한 거리(설정의 '더하는 간격')를 다 채울 때마다 한 번 더하고, 1km가 안 되는 거리는 버린다. 2026년 12월 정산부터 쓴다.
- **함께 정해진 동작**: 거점 주소가 비었거나 거리를 못 잰 집은 합계에 넣지 않고 확인 필요에 올린다. 지사로 더하지 않은 기사님의 금액과 마감한 달은 그대로다. 금액은 정산 설정 화면에서 넣고 코드에는 적지 않는다.
- **되돌리기**: 코드만 되돌리고 DB는 그대로 둔다. 마이그레이션(instpay_05)을 내리면 실측비와 운영비용을 고친 기록이 지워진다.
- **영향**: `foms/services/installer_pay/branch_rules.py`, `branch_pay.py`, 정산 → 설치 시공비 → 설정
- **키워드**: 수당-002, 지사, 실측비, 월 운영비용, 거점 주소, instpay_05

### [2026-12-31] 운영에는 자동 검사를 통과한 PR만 병합한다 — GitHub 설정으로 막는다
- **결정**: `production` 보호에 필수 검사 다섯을 더한다: `test (1)` · `test (2)` · `test (3)` · `harness` · `pg-lane`. 관리자도 넘지 못한다. `perf-gate`는 문서만 바뀐 PR에서 돌지 않아 병합이 막히므로 넣지 않는다. 병합 전에 가지를 최신으로 맞추는 조건(strict)은 켜지 않는다.
- **사장님 결정(글자 그대로)**: 2026-12-31 "다 올려"(도면-001 1단계 올리기 · 이 설정 더하기 · 출고-003 예외로 올리기, 세 가지를 여쭌 데 대한 답)
- **왜**: 전에는 검사가 실패해도 병합할 수 있었다.
- **받아들인 위험**: GitHub 검사가 고장 나면 급한 수정도 막힌다. 그때는 사장님께 여쭙고 이 조건만 잠시 끈다. 검사 이름이나 나눈 수를 바꾸면 이 설정도 함께 바꿔야 한다. 안 바꾸면 없는 검사를 기다리느라 병합이 막힌다.
- **되돌리기**: `gh api -X DELETE repos/lahomsystem/FOMS/branches/production/protection/required_status_checks`
- **함께 정한 예외**: 출고-003(#1483)은 `promote_completeness` 끝 번호가 2였지만 이번 한 번만 `--allow-incomplete`로 올렸다. 걸린 7개 가운데 둘은 같은 내용이 운영에 이미 있었고, 다섯은 스테이징의 파일 버전 표시 방식과 그 시험 · 설명글이었다. 다음 일의 근거로 쓰지 않는다.
- **영향**: GitHub 설정, `.github/workflows/`의 검사 이름
- **키워드**: 운영 보호, 필수 검사, branch protection, required checks, allow-incomplete

### [2026-12-28] 사진 · 동영상 올리기는 줄여서 올린다 — 최종 검수 사진도 줄인다
- **결정**: 사진이나 동영상을 올리는 기능을 만들거나 고칠 때는 줄이기를 꼭 넣는다. 원본 그대로 올리던 최종 검수 사진도 다른 사진과 같게 긴 변 1920px로 줄인다. 줄이지 않는 것은 도면 · 로고 · 서명 · 화면 갈무리 PNG뿐이고, 새로 더하려면 사장님께 먼저 여쭙는다.
- **사장님 결정(글자 그대로)**: 2026-12-28 "생산 최종검수 사진 resizing 적용 시켜 > 모든 사진 동영상업로드 구현 시 resizing 적용 하게 명문 화 해"
- **왜**: 검수 사진은 하자 다툼 때 쓸 증거라며 만들 때 원본을 올리게 했다. 운영에서 재니 검수 사진 30장이 평균 6.17MB(모두 2MB 넘음)였고, 줄여 올리는 시공 사진은 평균 0.50MB였다.
- **받아들인 위험**: 줄이면 아주 작은 흠은 원본보다 덜 또렷하고, 사진 파일 안의 찍은 시각 정보도 빠진다. 올린 사람과 올린 시각은 ERP가 따로 남긴다. 이미 올라간 30장은 그대로 둔다. 동영상은 같이 쓰는 줄이기 도구가 아직 없다(최근 30일에 11개, 모두 합쳐 약 60MB).
- **되돌리기**: 이 결정의 커밋을 되돌린다.
- **영향**: `AGENTS.md` §코딩 규약, `CLAUDE.md`, `static/js/production/foms-production-inspect-upload.js`, `frontend/production_floor/board/inspect-upload.ts`, `foms/services/files/heic_convert.py`
- **키워드**: 사진 줄이기, 리사이징, resizing, 동영상, 최종 검수 사진, compressImageFile, HEIC

### [2026-12-25] 코드 전면 재작성 — 깨끗한 코드는 그대로 옮기고, 모든 구역을 한꺼번에 만들고, 새 기능도 멈추지 않는다
- **결정**: ① 이미 기준에 맞는 옛 코드는 도구로 그대로 옮기고 엉킨 곳만 새로 쓴다. 기준은 그대로다. ② 남은 구역을 한꺼번에 만든다. 구역마다 총괄을 하나 두고, 이 PC 와 클라우드(이미 공개된 코드만)를 함께 쓴다. ③ 12-23 의 '옮기는 구역의 새 기능은 잠시 미룸'을 거둔다. 새 기능은 계속 만들고, 옛 코드를 고치면 새 코드도 함께 고쳤는지 검사(`tools/qa/in_step.py`)가 본다. ④ 바탕을 스위치 꺼 둔 채 운영에 올리고, 완료부터 켠다. ⑤ 지난 30일 아무도 안 연 화면 가운데 '변경 사유 집계' · '수도권 주문판' · '과거 이력의 옆 창'은 옮기지 않는다('내 변경 로그'는 남긴다). ⑥ 구역을 모두에게 켜기 전에, 새벽에 진짜 자료로 옛 화면과 새 화면을 견줘 다른 것이 몇 개인지만 적는 장치를 만든다. 운영에 켤 때는 다시 여쭌다.
- **사장님 결정(글자 그대로)**: 2026-12-25 "이번주 일요일 까지 한도가 90프로 이상 남았고 1월 4일까지 사용량 2배 가능하니 최대한 활용해야돼" · 「이 방법으로 하기 (추천)」 · 「새 기능도 계속 만들기 (추천)」 · 「클라우드도 함께 쓰기 (추천)」 · 「올리고 완료부터 켜기 (추천)」 · 「변경 사유 집계, 수도권 주문판, 과거 이력의 옆 창」 · 「만들기 (추천)」
- **왜**: 파이썬 함수 13,433개 가운데 71%는 이미 기준에 맞는다. 시험으로 옮긴 함수 49개 가운데 42개는 옛것과 같다는 것을 도구가 증명했다. 다시 쓰면 옮겨 적다가 틀릴 일만 늘어난다.
- **받아들인 위험**: 구역 여럿이 함께 바뀌는 동안 옛 코드와 새 코드를 둘 다 고쳐야 하는 수정이 생긴다. 검사가 빠뜨린 것을 막는다.
- **되돌리기**: 구역마다 스위치를 '옛 코드'로 돌린다. 코드는 앞 버전으로 다시 배포한다.
- **영향**: `docs/guides/AREA_MOVE_GUIDE.md`, `docs/plans/areas/owners.md`, `docs/specs/2026-12-25-night-compare_SPEC.md`, `docs/plans/2026-12-22-clean-code-plan.md`
- **키워드**: 구역 총괄, 클라우드, 발맞춤 검사, in_step, 그대로 옮기기, 안 쓰는 화면, 미리 견주기, 구역 스위치

### [2026-12-25] 푸시는 적힌 글자가 아니라 실제로 올라가는 곳으로 판정하고, GitHub 에서 deploy 되돌리기 · 지우기를 막는다
- **결정**: ① 가드가 `git push` 를 실제로 올라가는 브랜치로 판정한다. `HEAD` · `@` 는 지금 브랜치 이름으로 풀어 본다. `( … deploy) > 파일` 처럼 괄호로 묶어 결과를 파일로 받는 꼴도 읽는다. 어디로 가는지 읽을 수 없거나 여러 브랜치를 한꺼번에 올리는 꼴(`--all` · `refs/heads/*` · `xargs git push`)은 묻고, `--mirror` 와 보호 브랜치 지우기는 막는다. ② GitHub 설정에서 `deploy` 의 강제 푸시와 지우기를 막았다(관리자도 막힌다). 평소 푸시에는 아무 조건도 걸지 않았다.
- **사장님 결정(글자 그대로)**: 2026-12-25 「고치기 (추천)」 · 「막기 (추천)」
- **왜**: 메인 폴더(`deploy`)에서 `git push origin HEAD` 를 치면 남의 커밋이 섞여 있어도 묻지 않고 올라갔다. `production` 과 달리 `deploy` 에는 GitHub 잠금이 없어서, `--mirror` 나 지우기 명령 하나로 `deploy` 가 옛날로 돌아가거나 사라질 수 있었다.
- **잰 것**: 12-11 ~ 12-25 에 이 PC 에서 친 명령 89,324개를 가드에 다시 넣었다. 이 빈틈으로 샌 명령은 0개, 고친 뒤 새로 묻는 명령도 0개다. 9월 28일부터 남은 `deploy` 기록 2,271개에 되돌린 적은 없다. 잠금은 임시 브랜치에 먼저 걸어, 앞으로 올리기는 되고 강제 푸시와 지우기만 거절되는 것을 확인했다.
- **받아들인 위험**: `deploy` 이력을 고쳐 써야 할 일이 생기면 잠금부터 풀어야 한다. 가드는 명령의 글자만 읽으므로 스크립트 파일 안에서 하는 푸시는 여전히 모른다(강제 푸시와 지우기는 GitHub 가 막는다).
- **되돌리기**: 잠금은 `gh api -X DELETE repos/<소유자>/<저장소>/branches/deploy/protection` 으로 푼다. 가드는 이 결정의 커밋을 되돌린다.
- **영향**: `tools/harness/guard_policy.py`, `tools/harness/shell_shape.py`, `tests/harness/test_guard_push_destination.py`, `AGENTS.md`, GitHub `deploy` 브랜치 보호 설정
- **키워드**: 가드, git push origin HEAD, 괄호, 넘겨쓰기, --mirror, --all, xargs, 브랜치 보호, 강제 푸시, 브랜치 지우기

### [2026-12-25] 클라우드 세션에서는 가드가 묻지 않고, 까닭을 말하며 거절한다
- **결정**: ① 환경값 `CLAUDE_CODE_REMOTE` 가 `true` 인 클라우드 세션에서는 셸 가드가 '확인' 창을 띄우는 대신 거절한다. 거절 글에는 무엇 때문에 막았는지와, 알고 있으면 대신할 방법을 적는다. 이 컴퓨터에서는 지금처럼 묻는다. ② 푸시할 곳을 읽을 때 `> $폴더/기록` 같은 넘겨쓰기 기호와 파일 이름은 빼고 읽는다. checkout · reset 등 다른 git 명령은 빼기 전과 뺀 뒤를 견줘 더 센 판정을 쓴다.
- **왜**: 클라우드에서 일하던 총괄 셋(도면, 수당 · 시공비, 회사 지식)이 확인 창에서 멈췄다. 클라우드에는 그 창을 눌러 줄 사람이 없다. 게다가 가드가 기록 파일 이름을 푸시할 곳으로 잘못 읽어, 묻지 않아도 될 것을 물었다.
- **사장님 결정(글자 그대로)**: 2026-12-25 「바꾸기 (추천)」
- **받아들인 위험**: 클라우드에서는 꼭 필요한 명령도 허락받을 길이 없다. 그런 일은 이 컴퓨터에서 한다.
- **되돌리기**: `.claude/hooks/guard_shell.py` 의 `_in_cloud` 가 늘 거짓을 돌려주게 하면 클라우드에서도 다시 묻는다.
- **영향**: `.claude/hooks/guard_shell.py`, `tools/harness/guard_policy.py`, `tools/harness/shell_shape.py`, `AGENTS.md`
- **키워드**: 가드, 클라우드, CLAUDE_CODE_REMOTE, 묻기, 거절, 넘겨쓰기, 푸시 대상을 읽을 수 없음

### [2026-12-24] 코드 전면 재작성 — 안 쓰는 옛 코드를 운영에서도 지우고, 정산은 마감 바로 뒤에 새 화면으로 바꾼다
- **결정**: ① 아무도 쓰지 않는 옛 코드와 서버 부품을 지운 것(D-2 · D-3)을 12-24 밤 10시 뒤에 운영에 올린다(#1410). 운영에서만 고칠 줄이 다른 파일 여섯 개는 운영에 맞춘다. ② 스위치를 껐을 때만 나오던 옛 화면(네이버 주문 옛 화면, 휴대폰 출고 옛 카드, 작은 것 다섯)을 지운다. 스테이징에서 먼저 보고, 운영에 올릴지는 다시 여쭌다. ③ 완료 화면에 단추가 없는 기능 셋(엑셀 내려받기 · 정산 내용 옆 창 · '현금영수증 발행함' 표시)은 새 코드로 옮기지 않는다. ④ 새 정산 화면으로 바꾸는 날은 달 마감 바로 다음으로 잡고, 새 화면으로 마감을 한 번 치른 뒤에 옛 코드를 지운다. ⑤ 인터넷이 끊긴 동안 모아 둔 저장을 누른 차례대로 한 번씩만 보내게 고치고 운영까지 올린다. 하루가 지난 것은 보내지 않고 화면에 알린다.
- **사장님 결정(글자 그대로)**: 2026-12-24 「오늘 밤 10시 뒤에」 · 「맞춰서 올리기 (추천)」 · 「모두 지우기 (추천)」 · 「셋 다 빼기 (추천)」 · 「다음 달 10일쯤」 · 「고쳐서 운영까지 (추천)」
- **왜**: 옛 코드가 남아 있으면 새로 쓸 양이 그만큼 늘고, 안 쓰는 부품에서 나오는 보안 경고를 계속 떠안는다. 정산은 숫자가 맞는지를 마감 한 번으로 확인해야 옛 코드를 지울 수 있다.
- **받아들인 위험**: 옛 화면을 지운 뒤에는 스위치로 되돌릴 수 없고, 앞 버전을 다시 배포해야 한다.
- **되돌리기**: `docs/plans/2026-12-22-clean-code-plan.md` 4절 "되돌리는 차례"대로 서비스마다 앞 버전으로 돌린다.
- **영향**: `docs/plans/2026-12-22-clean-code-legacy.md`, `docs/plans/2026-12-22-clean-code-plan.md`, `docs/plans/2026-12-24-p1-settlement-completion-plan.md`
- **키워드**: 옛 코드 지우기, D-2, D-3, D-4, 스위치 옛 쪽, 정산 마감, 끊긴 동안 저장, 현금영수증 발행함

### [2026-12-24] Opus 5.6 만 자동 압축 창을 20만에서 35만으로 올린다 — CTX-GATE 는 27만
- **결정**: 전역 · 저장소 `modelSettings["claude-opus-5-6"].autoCompactWindow: 350000`. 다른 모델은 `autoCompactWindow: 200000`, 고치기 일꾼은 15만 그대로. `ctx_gate.py` 문턱은 15만 → 27만. 12-06 "창 20만" 결정 가운데 Opus 5.6 몫만 바꾼다.
- **왜**: Opus 5.6 은 요청마다 창이 약 5,200토큰씩 늘고 압축 직후에 이미 약 9만 4천이 차 있어, 20만에서는 요청 12번(중앙값)마다 압축됐다. 최근 5일 요청 9,339건에 창 크기만 바꿔 계산하니 35만이 가장 쌌다(API 단가로 20만보다 17% 적음, 압축 661 → 196번). 30만 · 40만과는 2% 안쪽 차이다. 공식 기본값은 40만이지만 창이 찰수록 정확도가 떨어진다고 해서 작은 쪽을 골랐다.
- **사장님 결정(글자 그대로)**: 2026-12-24 "바꿔"
- **받아들인 위험**: 비용은 API 단가로 계산해서 구독 한도가 같은 비율로 줄지는 모른다. 27만 알림은 모델을 가리지 않아, 창이 20만인 다른 모델 메인에서는 알림보다 압축이 먼저 온다.
- **되돌리기**: 두 설정의 `claude-opus-5-6` 에서 `autoCompactWindow` 를 빼고 `DEFAULT_GATE_TOKENS` 를 150_000 으로.
- **키워드**: autoCompactWindow, modelSettings, Opus 5.6, 압축, 35만, ctx_gate, FOMS_CTX_GATE_TOKENS

### [2026-12-24] 화면 파일(CSS · JS)의 버전 숫자를 손으로 적지 않는다 — 파일 내용에서 저절로 만든다
- **결정**: ① 템플릿이 화면 파일을 부를 때는 `asset_url('css/…')` 만 쓴다. 파일 내용의 지문(12자리)이 주소에 저절로 붙는다. ② 묶음 CSS 는 `@import` 대신 `templates/partials/shared/css_bundles/` 의 `<link>` 목록으로 싣고, 진입 JS 셋(대시보드 · 실측 · 출고)이 싣는 목록은 `templates/partials/shared/js_chains/` 에 둔다. 파일을 더하거나 뺄 때는 이 목록을 고친다. ③ 하루 캐시는 주소의 버전이 지금 파일 내용과 맞을 때만 준다. ④ 손으로 적은 `?v=` 가 다시 생기면 시험이 막는다. 일부러 둔 곳은 `tests/contracts/assets/test_hand_pins.py` 에 까닭과 함께 적는다.
- **왜**: 화면 파일을 고칠 때마다 숫자를 손으로 올렸고, 시험에도 같은 숫자가 적혀 있어 함께 고쳐야 했다. 12-23 에는 두 창이 같은 숫자를 써서 숫자만 다시 맞추느라 파일 열두 개를 고쳤다. 그대로 뒀으면 공장 태블릿이 옛 화면을 계속 썼을 것이다.
- **사장님 결정(글자 그대로)**: 2026-12-23 "남은 곳도 자동으로 (추천)" · "이대로 바꾸기 (추천)"
- **받아들인 위험**: 바꾸는 배포 한 번에는 모든 기기가 화면 파일을 한 번씩 새로 받는다. 서버가 바뀌는 몇 초 동안 연 화면은 새로 고쳐야 할 수 있어서, 운영에는 업무가 끝난 뒤에 올린다.
- **되돌리기**: 커밋만 되돌리면 옛 날짜 번호가 살아나 기기가 옛 파일을 하루 더 쓸 수 있다. 되돌린 뒤 꼭 `python tools/qa/asset_pin_codemod.py . --bump-all --write` 를 돌려 함께 올린다.
- **영향**: `foms/services/asset_urls.py` · `foms/platform/app_factory.py` · 템플릿 120여 파일 · `tools/qa/asset_pin_codemod.py` · `tests/contracts/assets/` · 설계서 `docs/specs/2026-12-23-asset-url-auto_SPEC.md`
- **키워드**: 버전 숫자, asset_url, 지문, ?v=, css_bundles, js_chains, bump-all, 손 번호, 캐시

### [2026-12-24] 모든 화면에 닿는 파일을 고친 푸시는 GitHub 에서 먼저 통과시키고 올린다 — PC 는 GitHub 가 못 하는 시험만
- **결정**: ① `models.py` 처럼 모든 화면에 닿는 파일을 고치면 `deploy_push.py` 가 임시 브랜치 `deploy-check/…` 에 먼저 올려 GitHub 검사 셋을 통과시킨 뒤 deploy 에 올린다. PC 는 브라우저 시험과 윈도우 시험만 돌리고, 큰 시험 차례도 그때만 쥔다. ② 보통 푸시는 지금처럼 PC 에서 관계있는 시험만 돌린다. 여기에 관계있는 데이터베이스 시험이 더해졌다(`tools/harness/pg_test_server.py`). ③ 검사가 깨지면 앞 커밋의 결과와 견준다. 새로 깨뜨린 것이 없을 때만 올리고, 가릴 수 없으면 올리지 않는다. ④ GitHub 를 쓸 수 없으면 전처럼 PC 에서 전부 돌린다.
- **왜**: 이런 푸시가 하루 한두 번인데, 한 번에 PC 를 8~14분 쓰고 그동안 다른 창의 큰 시험이 기다렸다. 데이터베이스 시험은 PC 에서 건너뛰어, 올린 뒤에야 깨진 것을 안 일이 11-20~12-23 에 17번 있었다.
- **사장님 결정(글자 그대로)**: 2026-12-23 "PC에 더하고 큰 것은 GitHub 먼저 (추천)" · "이대로 만들기 (추천)"
- **받아들인 위험**: GitHub 를 기다리는 사이 다른 창이 올리면 규칙 검사와 마이그레이션 갈래 검사만 다시 한다. 두 변경이 섞여 생기는 고장은 올린 뒤 GitHub 가 잡는다. PC 가 맡을 시험을 잘못 가리면 그 시험은 올리기 전에도 뒤에도 돌지 않는다. 그래서 목록을 손으로 적지 않고 시험 소스에서 찾는다.
- **되돌리기**: `FOMS_GITHUB_FIRST=off`(늘 PC 에서 전부), `FOMS_PG_LANE=off`(PC 의 데이터베이스 시험 끄기), `FOMS_SMOKE_FULL=1`(그 푸시만 PC 에서 전부), 커밋 revert.
- **영향**: `tools/harness/{github_first,github_checks,pc_only_tests,smoke_select,deploy_push}.py`, `.claude/hooks/post_push_watch.py`, `.github/workflows/{ci,harness-ci,postgres-lane}.yml`, `docs/guides/PRE_PUSH_SMOKE.md`, `AGENTS.md` · 설계서 `docs/specs/2026-12-23-pc-github-tests_SPEC.md`
- **키워드**: GitHub 먼저, deploy-check, github_first, pc_only_tests, FOMS_GITHUB_FIRST, FOMS_PG_LANE, 임시 브랜치, 물려받은 실패

### [2026-12-23] 코드 전면 재작성 — 안전망을 운영에 올리고, DB 구조를 바꾼 배포도 되돌리게 하고, 첫 외부 회사 전에 서울 서버로 옮긴다
- **결정**: ① 안전망(0단계)과 안 쓰는 CSS 정리를 운영에 올린다(#1400, 12-23 23:17). ② 운영 SIDEFX 의 Railway 설정에 배포 직전 명령 `sh predeploy.sh wait sidefx` 를 넣는다. ③ DB 구조까지 바꾼 배포도 web 을 앞 버전으로 되돌릴 수 있게 하고 운영까지 올린다. ④ 2026-02-13 부터 여는 단추가 없는 ERP 대시보드의 '도면 전달' 창을 지운다. ⑤ 첫 외부 회사를 받기 전에 서울에 있는 서버로 옮긴다. 지금은 계획에만 적고, 서버를 사거나 운영을 옮기는 일은 그때 따로 여쭌다. ⑥ 운영에 올리다가 운영 서버가 쓰지 않는 파일에서만 부딪히면, 여쭙지 않고 그 파일은 운영에 있는 것을 그대로 둔다. 서버가 쓰는 파일이 부딪히면 지금처럼 멈추고 여쭌다.
- **사장님 결정(글자 그대로)**: 2026-12-23 「안전망과 CSS 정리 함께 (추천)」 · 「운영에도 넣기 (추천)」 · 「고쳐서 운영까지 (추천)」 · 「지우기 (추천)」 · 「계획에 넣기 (추천)」 · 「빼고 올리기 (추천)」
- **왜**: 새로 쓴 코드를 구역마다 바꿔 넣으려면, 망가진 코드를 막는 검사와 되돌리는 길이 먼저 있어야 한다. 최근 30일 가운데 16일에 DB 구조를 바꾼 배포가 있었는데, 그런 배포에서 문제가 나면 web 을 앞 버전으로 되돌리지 못했다. Railway 는 한국에 서버가 없다.
- **받아들인 위험**: 앞 버전으로 되돌려도 DB 는 되돌아가지 않는다. 꼭 채워야 하는 칸을 더했거나 제약을 바꾼 배포를 되돌리면, 서버는 켜져도 그 표에 저장할 때 오류가 날 수 있다. 되돌아갈 버전에 ③의 고침이 들어 있어야 효과가 있다.
- **되돌리기**: ②는 그 설정 칸을 비운다. ③은 커밋 하나를 revert 한다.
- **영향**: `tools/ops/{run_migrations,revision_history}.py`, `docs/plans/2026-12-22-clean-code-plan.md` · 설계서 `docs/specs/2026-12-23-web-rollback-across-migration_SPEC.md`, `docs/specs/2026-12-23-multi-company_SPEC.md`
- **키워드**: 되돌리기, rollback, alembic_version, 배포 직전 검사, SIDEFX, 서울 서버, 도면 전달 창, 승격 부딪힘

### [2026-12-23] 시험은 창에 CPU 를 양보한다 — 푸시와 큰 시험은 보통보다 한 칸 아래, 손으로 돌린 작은 시험은 가장 낮은 순위
- **결정**: ① `tests/_big_run_lock.py` 가 시험을 시작할 때 CPU 순위를 낮춘다. 푸시할 때 도는 시험과 큰 시험(일꾼 둘 이상)은 보통보다 한 칸 아래, 손으로 돌린 작은 시험은 가장 낮은 순위다. 푸시에서 맨 먼저 도는 규칙 검사만 보통 순위다. 시험은 지금처럼 모두 돌고, 일꾼 수와 줄 서는 규칙도 그대로다. ② PC 가 바쁘면 고장이 없어도 깨지던 커밋 원장 시험 넷은 두 커밋의 시각을 못 박아 고쳤다. 같은 까닭으로 깨질 수 있는 시험 셋과, 여러 시험이 함께 쓰는 준비물 서버(`tools/qa/fixtures`)도 고쳤다. 준비물 서버는 포트 번호를 미리 고르지 않고 스스로 받은 번호를 쓴다. ③ 전체 시험 막기를 훅에도 넣는 안은 뺐다. 12-23 19:11 에 들어간 `tests/_whole_run_guard.py` 로 거의 풀렸다.
- **왜**: CPU 를 80~100% 채우는 것은 여러 창이 돌리는 시험이고('지시 지키기' 를 포함한 훅은 1% 안팎이다), 시험이 창이 하는 일과 같은 순위로 돌아 창까지 느려졌다. PC 가 97~98% 찼을 때 푸시 시험의 순위만 번갈아 바꿔 견주니, 화면을 그리는 흉내에서 5ms 넘게 늦은 장이 23.4% 에서 2.2% 로, `git status` 가 242ms 에서 181ms 로 줄었다. PC 가 덜 찼을 때는 차이가 거의 없다.
- **사장님 결정(글자 그대로)**: 2026-12-23 「시험이 양보하게 고치는 설계서 쓰기 (추천)」 · 「순위와 시험만 고치기 (추천)」 · 2026-12-24 「그대로 두기 (추천)」(다시 잰 값과, PC 가 꽉 찼을 때 푸시가 더 밀리는 점을 말씀드린 뒤)
- **받아들인 위험**: 푸시가 빨라지는 고침이 아니다. 창이 무거운 일을 하면 푸시는 그만큼 밀린다(위와 같은 때 푸시 시험이 얻는 CPU 가 18% 줄었다).
- **다시 볼 때**: 올린 뒤 푸시가 열 번 쌓이거나 12-26 이 되면 다시 잰다. 되돌리는 기준은 설계서 5절에 있다.
- **다시 잰 결과(2026-12-24)**: 푸시 67번을 보니 되돌리는 기준에 걸린 것이 없어 그대로 둔다. 시험 시간은 가운데값 152초로 기준(200초) 안이고, 시간 한도에 걸린 헛깨짐은 한 번이다. PC 가 100% 찼을 때 5ms 넘게 늦은 장이 52.3% 에서 11.2% 로 줄었다. 대신 그때 돈 푸시 하나는 시험이 656초(어림의 3.4배, 하네스 시험의 어림이 짧게 나오는 탓도 섞였다) 걸렸다. 빌드나 화면 확인처럼 시험이 아닌 일은 양보하지 않아서, 그런 일이 몰리면 창도 덜 나아지고 푸시도 더 밀린다.
- **되돌리기**: 순위를 바꾼 커밋 하나를 revert 한다(시험 고침은 따로 커밋했다).
- **영향**: `tests/_big_run_lock.py`, `tests/harness/{test_push_first_queue,post_commit_support,test_ledger_second_review,test_post_commit_ledger,test_session_commit_ledger,test_keep_ledger}.py`, `tests/domains/test_dashboard_redis_init_retry.py`, `tools/qa/fixtures/__init__.py`, `tools/qa/local_pg.py`, `tests/harness/test_fixture_server_port.py`, `docs/guides/PRE_PUSH_SMOKE.md` · 설계서 `docs/specs/2026-12-23-tests-yield_SPEC.md`
- **키워드**: CPU 순위, BELOW_NORMAL, IDLE, big_run_lock, 화면 끊김, 커밋 원장 시험, 준비물 서버 포트 번호, 전체 시험 막기

### [2026-12-23] 푸시 시험: 하네스를 고쳐도 관계있는 시험만, 통째 시험은 CI 에, 운영 PR 은 deploy 푸시와 함께 — 12-22 결정 ②를 더 좁힘
- **결정**: ① 하네스를 고치면 관계있는 하네스 시험만 돌린다. ② CI 시간표 · `foms/platform` 의 표 파일은 전체 시험을 부르지 않는다. 설치 목록(`pyproject.toml` · `uv.lock`)은 앱 꾸러미도 담고 있어 그대로 전체다. ③ 저장소를 훑는 도구를 불러 쓰는 시험은 늘 돌린다. ④ 문서만 고친 푸시는 앱 켜기와 ruff 를 건너뛴다. ⑤ `push_own_session_commits.py` 도 규칙 검사와 ruff 를 거친다. ⑥ 짝이 똑같거나 늘 건너뛰던 시험 일곱을 지웠다. 돈 · 권한 · 보안 · 데이터 시험은 줄이지 않는다. ⑦ 통째 시험은 손으로 시작하지 못하고, 큰 시험은 온 차례대로 돌며, 푸시는 시험할 때부터 올릴 때까지 차례를 쥔다. CI 나누기는 따로 올린다. ⑧ 운영 승격을 요청받은 일은 deploy 푸시와 운영 PR 을 함께 연다.
- **왜**: 12-22 에 고친 뒤 다시 재니 푸시 한 번 올리는 데 드는 시간이 줄지 않았다. 하네스 푸시는 시험에만 가운데값 459초가 걸렸고, 전체 시험을 부른 푸시 여덟 번이 314분을 썼다.
- **사장님 결정(글자 그대로)**: 2026-12-23 "이대로 만들기 (추천)" · "함께 열기 (추천)"
- **받아들인 위험**: 여기서 빠진 시험의 고장은 푸시하고 5분쯤 뒤 CI 에서 안다.
- **되돌리기**: `FOMS_SMOKE_FULL=1`(그 푸시만 전체), `FOMS_RUN_ALL=1`(손으로 전체), 커밋 revert.
- **영향**: `tools/harness/{smoke_select,smoke_index,smoke_docs_only,quick_checks,deploy_push,push_own_session_commits}.py`, `tests/{_big_run_lock,_whole_run_guard}.py`, `scripts/ops/pre_push_smoke.ps1`, `CLAUDE.md`, `docs/guides/{PRE_PUSH_SMOKE,LONG_TASK_PROMPTS}.md` · 설계서 `docs/specs/2026-12-23-push-faster-2_SPEC.md`
- **키워드**: pre-push, smoke_select, quick_checks, maxfail, 전체 시험, 하네스 시험, 함께 열기

### [2026-12-23] 코드 전면 재작성 — 한 구역씩 새로 써서 스위치로 바꾸고, 안전망부터 만든다
- **결정**(사장님 질문 창 답 글자 그대로): ① 「한 구역씩 (추천)」 ② 「올리고 시작 (추천)」 ③ 「그 구역만 잠시 미룸 (추천)」 — 옮기는 중인 구역의 새 기능만 미루고 급한 수정은 언제나 받는다.
- **기술 스택**(사장님이 총괄에게 맡기심): Python 3.12 · 얇은 Flask · SQLAlchemy 2.0 새 문법 · PostgreSQL 유지, 입력 검사 Pydantic 2, 브라우저 코드 TypeScript + Vite, 상태가 복잡한 네 화면만 Preact. 까닭과 측정값은 계획서 3절.
- **이유**: 첫째 원칙이 "운영 서비스가 멈추면 안돼" 다. 운영에 하루 평균 19번 새 코드가 올라가므로 전체 복제본을 한꺼번에 바꾸면 모든 수정을 두 번씩 해야 하고, 되돌릴 때도 전부 되돌려야 한다.
- **영향**: `docs/plans/2026-12-22-clean-code-plan.md`(작업표) · `-meta-prompt.md`(실행 지시서) · `-ledger.md` · `-legacy.md`
- **키워드**: 클린코드, 전면 재작성, 구역 스위치, 기술 스택, broken_refs

### [2026-12-23] '지시 지키기' 장치를 셋으로 줄여 다시 짓는다 — 작업 카드 · 폴더 지문 · 장부 감시를 없앤다
- **키워드**: keep, orderkeep, 말씀 장부, owner.jsonl, judge.jsonl, 판정 일꾼, mockup-judge, 작업 카드 폐기, order_gate, 허락 말씀, 핫픽스
- **결정**: ① 말씀은 창마다 장부에 모두 적고, 압축된 뒤와 `fixer` · `mockup-judge` 가 시작할 때 글자 그대로 다시 넣는다. ② 판정 일꾼은 표지 없이 부르고 결과를 버리지 않는다. ③ 운영에 병합한 뒤 어느 말씀이 허락이었는지 보고에 적게 한다. 작업 카드와, 말씀을 '지시 · 지시 아님'으로 나누는 일은 없앤다. 막는 자리는 셸로 장부를 고치는 명령 하나뿐이다(12-14 「둘 다 막기」를 40줄로 지킴). 방식은 `log` 그대로다.
- **사장님 결정(글자 그대로)**: 「이대로 만들기 (추천)」 · 허락 말씀이 없을 때 멈출지: 「7일은 기록만 하기 (추천)」 · hotfix 뒤에 짧은 말이 붙은 글: 「핫픽스로 보기 (추천)」 · 옛 장치를 재는 실험: 「미루고 새 장치로 재기 (추천)」
- **왜**: 옛 장치는 1만 2천 줄이 넘는데 규칙이 막은 적이 0번이고 판정 결과의 42 ~ 44% 를 버렸다. 켜나 끄나 결과물이 같았고 시간은 두 배 넘게 들었다. 실제 결함을 찾은 것은 판정 일꾼뿐이었다.
- **하루 본 결과(2026-12-24)**: 훅 고장 0번, 압축 뒤 말씀은 모두 들어갔다. 아무도 부르지 않던 옛 코드 44개 파일을 지웠다(설계서 8절).
- **효과 재기 끝(2026-12-23 밤)**: 장치를 끄고 긴 일을 돌려도 36점 만점이라 이 일로는 차이를 가릴 수 없었다. 사장님 「재기 마치고 장치는 그대로 (추천)」. 더 재지 않는다.
- **7일 본 결과와 결정(2026-12-30)**: 12-24 ~ 12-30 아침까지 운영 병합 62개 가운데 허락 말씀 없이 올린 것 0개. 보고에 허락 이야기를 빠뜨린 25개도 말씀 장부에서 허락을 모두 찾았다. 사장님이 「지금처럼 기록만 하기 (추천)」를 고르셔서 운영 병합을 막지 않는다. 훅 고장은 2번(git 시간 초과), 훅에 걸린 시간은 하루 평균 2,364초로 목표(1,800초)를 넘었다.
- **되돌리기**: `docs/harness/policy/order_gate.json` 의 `mode` 를 `off` 로(말씀은 계속 적힌다). 통째로는 갈아타기 커밋을 revert 한다.
- **영향**: `.claude/hooks/keep/`, `.claude/settings.json`, `.claude/agents/*.md`, `tools/harness/{order_ledger_keep,order_ledger_policy,keep_report,push_followup}.py` · 설계서 `docs/specs/2026-12-22-keep-rebuild_SPEC.md`

### [2026-12-22] 푸시 시험: 규칙 검사를 맨 먼저, 전체 시험은 모든 화면에 닿는 파일일 때만, 푸시가 줄에서 먼저 — 12-09 의 "넓거나 못 고르면 전체"를 바꿈
- **결정**: ① 규칙 검사 네 파일(파일 길이 · 함수 길이 · 상태 문서 4,000자 · 불러오기 규칙)을 맨 먼저 돌리고, 걸리면 그 자리에서 멈춘다(`# smoke-select: rule-first` 표지). ② 앱 시험 전체는 `models.py` · `app.py` · `requirements*.txt` · `tests/conftest.py` · `foms/platform/` 처럼 모든 화면에 닿는 파일을 고칠 때만 이 PC에서 돌린다. 이름을 적은 시험이 없는 파일은 그 파일을 쓰는 소스를 따라가 시험을 찾고, 그래도 없으면 화면에 알리고 CI 에 맡긴다. 바뀐 파일 수 · 고른 양 · 명령 줄 길이를 보고 전체로 되돌아가던 규칙은 없앤다. ③ 푸시 시험은 창에서 따로 돌린 시험보다 먼저 간다. 따로 돌린 시험은 15분까지만 비켜 준다. 시험 파일이 8개 이하면 줄을 서지 않는다. ④ 시안 비교 도구 시험 여섯 개는 `tools/qa` 나 그 시험을 고칠 때만 돌린다.
- **왜**: 12-22 하루 푸시 47번을 재니 한 번에 보통 10분, 열 번에 한 번은 26분을 넘겼다. 줄에서 기다린 것이 기록에 남은 것만 86분이었고, 적어도 13번은 시험 2만 4천 개를 전부 돌렸다. GitHub 는 같은 시험을 푸시마다 4~6분에 끝낸다. 시험에서 걸린 12번 가운데 10번은 30초면 아는 규칙 검사였는데 평균 12분 뒤에 알려 줬다.
- **사장님 결정(글자 그대로)**: 2026-12-22 "①②③도 다 고치기 (추천)" · 앞서 "이대로 만들기 (추천)"(④와 예상 시간)
- **받아들인 위험**: 전체 시험만 잡아내는 고장은 스테이징에 올라간 뒤 5분쯤 지나 안다. 열흘 동안 까닭을 알 수 있는 실패 60번 가운데 앱이 잘못돼 걸린 것은 많아야 3번이었고, 새 도구로도 그 세 번의 시험은 모두 골라진다. 운영 승격 PR 의 검사는 그대로다.
- **되돌리기**: `FOMS_SMOKE_FULL=1`(그 푸시만 옛 전체 길), 커밋 revert 한 번(전부).
- **영향**: `scripts/ops/pre_push_smoke.ps1`, `tools/harness/{smoke_select,smoke_index,smoke_docs_only,pytest_from_list}.py`, `tests/_big_run_lock.py`, `AGENTS.md`, `docs/guides/PRE_PUSH_SMOKE.md` · 설계서 `docs/specs/2026-12-22-push-faster_SPEC.md`
- **키워드**: pre-push, smoke, smoke_select, rule-first, big_run_lock, pytest_from_list, 줄 서기, 전체 시험

### [2026-12-22] 푸시 되돌리기는 사본부터, 커밋은 그 순간 적기, 설정 파일은 추적에서 빼기, 가드는 메인 폴더만 좁게 — 12-02 "가드는 그대로"의 두 줄을 바꿈
- **결정**: ① `deploy_push.py` 는 rebase 가 멈추면 고쳐진 추적 파일의 사본을 `docs/harness/runtime/rebase-keep/` 에 먼저 남기고 `reset --merge` 로 되돌린다. 거절될 때만 `rebase --abort` 를 쓴다. ② git `post-commit` 훅이 커밋하는 순간 원장에 적는다(커밋 · revert = 만든 것, cherry-pick = 들여온 것, amend · rebase = 적지 않음). 원장 쓰기에 잠금을 걸고, smoke 앞에서도 남의 커밋을 검사한다. ③ `.claude/settings.local.json` 을 추적에서 뺀다. ④ 메인 폴더에서만 `stash drop/clear` · 가지를 옮기는 `reset` · 강제 `checkout/switch` · 폴더 전체 되돌리기를 묻는다. (2026-12-23 사장님 답 「지우기 전에 묻기 (추천)」 — stash 는 모든 작업 폴더가 함께 쓰므로 `stash drop/clear` 는 세션 폴더에서도 묻는다.) ⑤ 내 PC(127.0.0.1, 포트 5440~5499)의 `CREATE DATABASE` 한 문장과, 세션 폴더에서 파일 이름을 적은 `checkout --` 는 묻지 않는다.
- **사장님 결정(글자 그대로)**: 「셋 다 설계서 쓰기 (추천)」 · 「둘 다 넣기 (추천)」 · 설계서를 보고: 「다섯 가지 모두 만들기 (추천)」 · ③을 운영에도: 「스테이징에서 확인한 뒤 운영에도 올리기 (추천)」 · 메인에서 커밋만 푸는 명령: 「묻기 (추천)」 · 스테이징에는: 「검토까지 마치면 바로 올리기 (추천)」
- **왜**: 12-21 에 푸시 도구의 되돌리기가 다른 창이 고치던 `sentry_setup.py` 를 지웠다. 푸시 검사는 약 630번 가운데 122번 멈췄는데 모두 자기 창 커밋이었다. 설정 파일 하나 때문에 창들이 서로의 stash 를 꺼내거나 지웠다. DB 쓰기 물음 42건 가운데 38건, `checkout --` 물음 85건 가운데 69건이 헛물음에 가까웠다.
- **바꾼 앞선 결정**: 2026-12-02 "지킬 것"의 `checkout --` · DB 쓰기를 위 두 꼴만 푼다. `docs/specs/2026-12-09-prod-readonly-probe_SPEC.md` 5절이 미룬 둘을 다룬다.
- **지킬 것**: 운영에 닿는 명령의 물음은 그대로다. 세션 폴더에서도 `reset --hard` 는 묻는다. `git stash pop` 은 한 주 뒤 다시 세어 정한다.
- **되돌리기**: 단위마다 커밋이 따로라 하나씩 revert 한다. post-commit 은 `.git/hooks/post-commit` 도 지운다. 설정 파일은 사본을 뜬 뒤 되돌린다.
- **영향**: `tools/harness/{deploy_push,deploy_push_scope,rebase_keep,rebase_keep_copy,rebase_keep_notice,pre_command_head,record_git_commit_ledger,commit_claim_limit,session_commit_ledger,broken_ledger,post_rewrite_hook,record_post_commit,session_worktree,guard_policy,shared_checkout_policy,narrow_allow_policy}.py`, `.gitignore`, `AGENTS.md` · 설계서 `docs/specs/2026-12-22-push-ledger-guard-fixes_SPEC.md`
- **키워드**: deploy_push, rebase abort, rebase-keep, post-commit, 커밋 원장, settings.local.json, guard_policy, stash drop, checkout --, CREATE DATABASE, 헛물음

### [2026-12-22] Claude 5.6 하네스 검토 뒤 정한 것 — 등급 표시를 지우고, 핫픽스 표시를 넓히고, 일 지키기를 다시 짓는다
- **키워드**: 등급 표시, 등급제 폐기, 핫픽스, hotfix, 운영 승격, deploy_push, 커밋 원장, settings.local.json, guard_policy, orderkeep, 일 지키기 다시 짓기
- **결정**(사장님 질문 창 답 글자 그대로): ① 등급 표시 「지침 줄과 시험까지 지우기 (추천)」 — `CLAUDE.md` 의 등급 줄, `docs/guides/LONG_TASK_PROMPTS.md` 의 표시 표 · 표시 규칙, 시험 `test_task_grade_marker_ssot_is_guide` 를 지웠다. 크기별 틀(① ~ ④)은 복사해 쓰는 본보기로 남긴다. ② 급한 고침 표시 「맨 앞 · 맨 끝, 한글 · 영어 모두 (추천)」 — 말씀 맨 앞이나 맨 끝의 `핫픽스` · `hotfix` 가 운영 승격 요청을 겸한다. 글 가운데에 지나가듯 나온 것은 아니다(12-06 "맨 앞이 `핫픽스`"를 넓힘). ③ 푸시 도구 · 커밋 원장 · `.claude/settings.local.json` 「셋 다 설계서 쓰기 (추천)」, 가드의 틈과 헛물음 「둘 다 넣기 (추천)」 — 설계서 `docs/specs/2026-12-22-push-ledger-guard-fixes_SPEC.md` 를 먼저 쓰고 코드는 승인 뒤에 고친다. ④ 일 지키기 장치 "지금 바로 Opus max로 지시 시키기 장치를 분석하고 완벽하게 rebuild 해 봐" — 다시 짓는다. ⑤ 일 지키기를 고치던 다른 창에는 「제가 그 창에 알리기 (추천)」.
- **이유**: 검토자 여섯(Fable 5.2 xhigh 셋 · Opus 5.6 max 셋)이 따로 본 결과, Opus 5.6 덕에 뺄 수 있는 장치는 아직 없다(나아진 것은 한글 쓰기와 도구 묶어 부르기 둘, 5.6 기록은 다섯 시간 남짓). 등급 표시는 사장님 글 1,029개에서 한 번도 쓰이지 않았다. 사장님은 12-12 뒤 급한 고침을 17번 모두 영어 hotfix 로, 주로 글 끝에 쓰셨다. 푸시 검사는 다섯 번에 한 번꼴로 멈췄는데 멈춘 커밋은 모두 자기 창 것이었고, 12-21 에는 푸시 도구의 되돌리기가 다른 창이 고치던 파일을 지웠다. 일 지키기는 규칙이 막은 적이 0번이고 판정의 42 ~ 44% 가 버려졌다.
- **영향**: `CLAUDE.md` · `docs/guides/LONG_TASK_PROMPTS.md` · `tests/harness/test_harness_drift_guard.py`. 핫픽스를 알아보던 훅 코드는 2026-12-23 다시 짓기에서 없앤다. 새 규칙은 지침 글로만 지킨다.

### [2026-12-17] 휴대폰 알림 글에 무슨 일인지까지 싣고, 누르면 그 일 화면으로 — 09-30 "고객 이름 · 주문번호만"을 넓힘
- **키워드**: Web Push, push_text, type_catalog, notifications.facts, link_target, /erp/notifications/<id>/open, 잠금화면, 겹침 줄이기, push_overlap, 긴급 [주문 열기]
- **결정**: ① 알림 row 에 정해진 종류 · 정해진 항목만 담는 `facts` 칸을 두고(날짜 · 도면 장 번호 · 바뀐 항목 이름 · 개수 · 직원 이름 20자), 잠금 화면 글은 이것으로 "무슨 일 · 고객"을 쓴다. 주소 · 사유 · 메모 같은 자유 글은 계속 싣지 않는다. ② 누를 곳은 저장하지 않고 `/erp/notifications/<id>/open` 이 누르는 순간 폰/PC 와 받는 팀을 보고 정한다(같은 사이트 경로만). ③ 같은 사람 · 같은 주문 · 같은 묶음 · 2분 안 알림은 앞선 것만 울리고(긴급 제외) 나머지는 `push_overlap_skipped` 로 남긴다. ④ 생산 주문 변경(시공일 · 품목 취소 · 주문 취소)은 생산팀 + 담당 영업, 도면 바뀜은 생산팀만, 도면팀 "바로 반영"은 종 목록에만 둔다. ⑤ 긴급 알림 빨간 창에 [주문 열기].
- **이유**: 사장님 요청(2026-12-17) — 알림 글이 "확인이 필요한 새 알림" 처럼 두루뭉술하고 눌러도 엉뚱한 화면으로 갔다. 잠금 화면에 날짜 · 도면 번호 · 항목 이름 · 직원 이름이 보이는 것은 사장님이 질문 창에서 "둘 다 함"으로 감수했다.
- **영향**: 설계서 `docs/specs/2026-12-17-notification-text-and-link_SPEC.md`, `foms/services/notifications/{facts,link_target,type_catalog,push_text,push_overlap,push_sender}.py`, `foms/web/notification_open.py`, 마이그레이션 `notiffacts_01`.

### [2026-12-11] 시안 그대로 · 처음 지시 지키기 — 글로 부탁하지 않고 작업 카드와 훅으로 막는다 (대체됨: 2026-12-23)
- **결정**: ① 저장소 파일을 처음 고칠 때 가벼운 작업 카드가 저절로 열리고, 사장님 글은 받는 즉시 장부에 적는다. 큰 일 사유(spec · planner · new-screen · screens≥3 · files≥10 · mockup)가 서면 원문 · 시안 칸 · 목표 기준이 없는 고치기를 막는다. ② 판정은 만든 쪽이 아니라 판정 일꾼(`mockup-judge`, 고치기 도구 없음)만 하고, 훅이 그 보고를 카드에 옮긴다. ③ 압축 · 새 창 뒤에는 원문을 출처 문장과 함께 다시 넣는다. ④ 처음엔 `log` 로 돌리고, 7일 뒤 헛막음이 20% 아래면 `enforce` 로 바꾼다. ⑤ 한자 규칙은 "한자 글자는 쓰지 않는다 — 한자말은 쓴다"로 고친다. ⑥ 브라우저는 시안 비교 · 시험은 Playwright, 진짜 브라우저 문제 · 바깥 조사는 Aside 로 나눈다. ⑦ 포콕 스킬은 통째로 깔지 않고 네 가지만 우리 식으로 들인다.
- **왜**: 큰 작업 결과가 처음 설계 · 시안과 달라지고, 구현 중에 처음 지시를 잊고, 결과 수준이 떨어졌다. 글로 된 규칙은 압축 · 일꾼 넘김에서 새고, 만든 쪽이 스스로 매기면 늘 후하게 나온다(바깥 근거 §1.4).
- **사장님 결정(글자 그대로)**: 2026-12-11 "등급제를 폐기" · "늘 열고, 큰 일이면 더 검사 (추천)" · "6판 고치고 바로 만들기 (추천)" · "aside가 더 직접 컨트롤 할 수 있는 범위가 넓을텐데?" · 한자는 한문 글자만 쓰지 말라는 뜻(한자말은 써도 됨).
- **되돌리기**: `docs/harness/policy/order_gate.json` 의 방식을 `off` 로(훅은 남고 아무것도 안 함), 또는 U20 훅 등록 커밋 revert.
- **영향**: `.claude/hooks/orderkeep/*`, `.claude/hooks/order_hook.py`, `.claude/agents/{fixer,reviewer,planner,mockup-judge}.md`, `tools/harness/{task_card*,order_*,promote_open_card}.py`, `tools/qa/*`, `CLAUDE.md`, `AGENTS.md`, `docs/design/mockups/README.md`. 정본 `docs/specs/2026-12-11-mockup-fidelity-and-order-keeping_SPEC.md`
- **키워드**: orderkeep, task_card, mockup-judge, mockup_compare, order_gate, hanja, aside-browser, pocock

### [2026-12-09] 푸시 전 smoke 를 바뀐 파일로 고르는 가벼운 방식으로 되돌리고, 올리기에 줄을 세운다 — 09-22 "타깃 목록 없앰"을 뒤집음
- **결정**: ① `pre_push_smoke.ps1` 기본을 바뀐 파일 이름이 나오는 시험만 고르는 방식(`tools/harness/smoke_select.py`)으로 바꾼다. 넓게 닿는 파일이거나 고를 수 없으면 전체로 돈다. ruff 를 새로 넣었다. `-Full` · `FOMS_SMOKE_FULL=1` 이면 예전 전체다. ② 새 명령 `python tools/harness/deploy_push.py` 가 받기 · 맞추기 · 섞임 검사 · push 만 잠금 안에서 한 창씩 하고, 거절되면 두 번 다시 시도한다. ③ ci · harness-ci · postgres-lane 은 deploy 에서 커밋마다 끝까지 돈다(묶음에 sha). perf-gate 취소는 `ci_watch` 가 뒤 커밋 것으로 대신 본다.
- **왜**: 여러 창이 deploy 에 올리며 거절당하고 CI 가 취소돼 한 번 올리는 데 11~20분이 걸렸다. 09-22 에 목록을 없앤 까닭은 손으로 고른 목록이 낡아서 못 잡았기 때문인데, 이번에는 바뀐 파일에서 기계가 고른다. 지난 빨간불 30건에 견줘 보니 커밋이 직접 낸 빨간불 16건을 모두 잡았고, 놓친 4건은 날짜 · 흔들림 시험이었다.
- **되돌리기**: `FOMS_SMOKE_FULL=1`(smoke 만), `FOMS_PUSH_NO_LOCK=1`(줄 서기만), 커밋 revert 한 번(전부).
- **영향**: `scripts/ops/pre_push_smoke.ps1`, `tools/harness/{deploy_push,push_lock,smoke_select,ci_watch,push_own_session_commits}.py`, `.github/workflows/{ci,harness-ci,postgres-lane}.yml`, `AGENTS.md`, `CLAUDE.md`, `docs/guides/PRE_PUSH_SMOKE.md` · 설계서 `docs/specs/2026-12-09-push-queue-lean-smoke_SPEC.md`
- **키워드**: pre-push, smoke, smoke_select, deploy_push, push_lock, ci-cancel, ruff

### [2026-12-09] 설치 시공비 엑셀은 사람마다 한 장인 xlsx — 영업 수수료 J2(CSV 만) 를 이 화면에 한해 바꿈
- **결정**: 정산 > 설치 시공비의 내려받기는 기사님마다 시트 한 장인 xlsx 로 만든다. 새 꾸러미 없이 파이썬 표준 `zipfile` + XML 로 직접 쓴다(`foms/services/installer_pay/export.py`). 영업 수수료와 다른 내려받기는 그대로 J2(엑셀에서 열리는 CSV, BOM · CRLF)를 따른다.
- **왜**: 사장님이 "엑셀은 사람마다 한 장"이라고 직접 답하셨고, CSV 로는 한 파일에 여러 장을 담을 수 없다. `foms/` 안 pandas · openpyxl · xlsxwriter import 금지 계약(`tests/domains/test_settlement_channel_export.py`)은 그대로 지킨다.
- **영향**: `docs/specs/2026-12-09-installer-pay_SPEC.md` §5.6.3 · `docs/specs/2026-11-06-freelancer-sales-commission_SPEC.md` J2(바뀌지 않음, 예외 하나)
- **키워드**: installer_pay export, xlsx, zipfile, J2

### [2026-12-09] 남이 고쳐 쓴 커밋은 아무 것도 아니다 — 올릴 때 한 번 묻는다
- **결정**: post-rewrite 훅(`tools/harness/record_rewrite_ledger.py`)이 git 이 주는 첫 인자(`amend`·`rebase`)와 환경 변수 `CLAUDE_CODE_SESSION_ID`(돌린 세션)를 읽는다. amend 는 돌린 세션 = 옛 주인일 때만, rebase 는 내용이 같으면(`git diff-tree -U0` → `git patch-id --verbatim`) 누가 돌렸든 옛 주인에게, 달라졌으면 돌린 세션 = 옛 주인일 때만 새 번호를 이어 적는다. 그 밖에는 어느 원장에도 적지 않고 `record_rewrite_ledger.log` 에 `[skip]` 한 줄(새·옛 번호, 돌린 세션, 옛 주인, 폴더)을 남긴다. `git commit --amend` 를 보는 기록 훅(`record_git_commit_ledger.py`)도 고치기 전 커밋이 돌린 세션 것일 때만 적는다.
- **왜**: 세션 B 가 세션 A 의 커밋에 자기 파일을 넣어 amend 하거나 충돌을 다르게 풀어도 새 번호가 A 것으로 적혀, B 의 내용이 묻지 않고 A 의 push 에 같이 올라갔다.
- **사장님 결정(글자 그대로)**: 2026-12-09 "①②③ 한꺼번에" · 고친 커밋 = 아무 것도 아님.
- **남는 한계**: 돌린 세션을 모르면 "남"으로 쳐 묻는 쪽으로 기운다. 내용 지문을 못 구하면 "달라졌다"로 친다.
- **키워드**: record_rewrite_ledger, patch-id, CLAUDE_CODE_SESSION_ID, post-rewrite · 설계서 `docs/specs/2026-12-09-guard-wrapper-and-ledger-attribution_SPEC.md`

### [2026-12-08] 작업 폴더 직접 만들기(`git worktree add`)는 막는다 — 7월 "선택 표준, 강제 아님"에서 바뀜
- **결정**: Bash 에서 FOMS 저장소에 `git worktree add` 를 치면 가드가 묻지 않고 deny 하고, `python tools/harness/session_worktree.py create --name <이름>` 으로 안내한다. 통과: 승격 가지(`-b`/`-B promote/…`) · `.claude/worktrees/` 폴더 · FOMS 가 아닌 저장소 · `list`/`remove`/`prune` · 글자뿐인 명령(`echo`). 판정 `tools/harness/worktree_add_policy.py`.
- **왜**: 12-08 한 세션이 직접 만든 폴더에서 푸시하다 "레저 없음" 물음 앞에서 1시간 55분을 기다렸다. 직접 만든 폴더는 `foms-s-` 이름이 아니라 개발 서버 · DB 보호와 `cleanup` 이 못 본다. 7월(2026-07-27)에는 "도구를 권하되 강제는 아님"이었다.
- **사장님 결정(글자 그대로)**: "막기" — 묻게 하면 사람이 자리에 없을 때 또 기다린다.
- **남는 한계**: python 안에서 git 을 부르거나 PowerShell 도구로 치면 못 막는다(안내이지 안전장치가 아님). 안전은 같은 설계의 F1~F3(원장 읽기 · 이어 적기 · 내용 짝 찾기)이 맡는다.
- **키워드**: worktree add, worktree_add_policy, session_worktree, guard_policy · 설계서 `docs/specs/2026-12-08-push-guard-rebase-ledger_SPEC.md`

### [2026-12-06] 모델 자동 배정 — 메인 Opus medium 지휘 · 어려운 설계는 planner(Fable xhigh) 일꾼
- **결정**: 메인은 `opus` medium. 어려운 설계 · 큰 계획은 총괄이 판단해 `.claude/agents/planner.md`(fable · xhigh · 읽기 도구 · maxTurns 40)에 맡긴다. 고치기 fixer(Sonnet) · 검토 reviewer(Opus), effort 는 일마다 총괄이 정한다. 모델은 별칭(opus · fable · sonnet)이라 새 모델이 나오면 저절로 따라간다.
- **왜**: 사장님 "어려운 설계인지 아닌지를 내가 판단을 잘 못하겠어" — 메인 창은 스스로 모델을 못 바꾸니, Fable 은 생각하는 일꾼으로 잠깐만 쓴다(창 전체 Fable 보다 싸다). 사장님 "그렇게 바꾸고 운영까지".
- **되돌리기**: planner.md 삭제, CLAUDE.md 모델 배정 줄 되돌리기, 전역 `model` 은 사본 `settings.before-model-pick.json`.

### [2026-12-06] Claude 사용량 절반 — 창 20만 · 일꾼 정의 둘 · 동시 4명 · CTX-GATE 15만 · 핫픽스 길
- **결정**: 전역 · 저장소 `autoCompactWindow: 200000`. 일꾼 정의 `.claude/agents/fixer.md`(sonnet · medium · 15만 · maxTurns 80) · `reviewer.md`(opus · high · 메인 창 물려받음 · maxTurns 60), 찾기는 내장 Explore, 부를 때 model · effort 를 넣지 않는다, 동시 4명, Fable 일꾼 금지. 안전망 env `CLAUDE_CODE_SUBAGENT_MODEL=sonnet`, `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS` 삭제. `ctx_gate.py` 문턱을 창의 55% 에서 절대 15만 토큰(`FOMS_CTX_GATE_TOKENS`)으로. 큰 작업 규칙 · 핫픽스 길(`핫픽스` = 운영 승격 요청 겸함)은 `docs/guides/LONG_TASK_PROMPTS.md`. FOMS 에서만 rea · mobbin · solapi · Gmail · 캘린더 · 드라이브 끔(로컬 설정). 파일 지도 `tools/harness/feature_map.py` · 브리프 틀 `docs/plans/briefs/_TEMPLATE.md` · AGENTS.md 맨 위 '일꾼이 알아야 할 것'.
- **왜**: 최근 4주 API 값 환산 9,526달러(주 2,380) 중 일꾼 67% · 거의 전부 Opus, 값의 약 80% 가 창 20만 넘는 요청. 지금 판(2.1.332)은 `auto` 압축 창이 사실상 100만이라 지난 1주에도 일꾼 창 96만 6천. Sonnet 5.5 캐시 읽기가 Opus 5.5 와 같은 0.20 달러라 모델만 바꿔선 13% 안팎 — 창 묶기가 가장 큰 손.
- **사장님 결정(글자 그대로)**: "고치기는 Sonnet (추천)" · "내 창 20만, 일꾼 15만 (추천)" · "4까지로 하자" · "평소 Opus, 어려울 때만 Fable (추천)" · 핫픽스 "운영까지 한 번에" · 최종 "승인, 바꿔".
- **뒤따른 승인(12-06 같은 날)**: MEMORY.md 상한을 60줄 → 20,000자(`tests/harness/test_harness_drift_guard.py` — 한 줄에 이어 붙이면 줄 수가 크기를 못 막음) · 스킬 design 묶음 · 문서 만들기(docx · pptx · xlsx · pdf) 끔, paseo 는 둔다.
- **되돌리기**: 사본 `C:/tmp/claude-home-baseline-20261206/` · 로컬 태그 `token-diet-baseline` · 항목별 방법은 설계서 §3 표.
- **키워드**: autoCompactWindow, fixer, reviewer, CLAUDE_CODE_SUBAGENT_MODEL, ctx_gate, FOMS_CTX_GATE_TOKENS, 핫픽스, feature_map, 사용량 절반 · 설계서 `docs/specs/2026-12-06-claude-token-diet_SPEC.md`

### [2026-12-02] deploy 푸시 확인 창 — 내 커밋인데 못 알아봐서 묻던 경우를 고친다(1단계)
- **결정**: ① 원장 훅이 `git -C <폴더> commit` · `git -c 이름=값 commit` 처럼 전역 옵션이 낀 커밋도 적는다. ② 이 세션의 `revert` · merge 커밋은 만든 것으로, `cherry-pick` 은 들여온 것(`imported`)으로 적는다 — 메인 체크아웃 푸시 판정은 둘 다 이 세션 몫으로 본다. ③ 물어야 하는 결과가 나오면 `git fetch origin deploy` 를 한 번 하고 다시 센다(15초 제한, 실패하면 그대로 묻는다). ④ 세션을 열 때 커밋 번호를 이어 주는 git post-rewrite 훅이 없으면 깐다. ⑤ 확인 창 문구에 바로 칠 수 있는 명령을 적는다.
- **왜**: PC 가드 기록 09-11 ~ 12-02 의 1,631건 가운데 850건(52%)이 이 확인 창이다("타 세션 커밋 포함" 393 · "레저 없음" 363 · "worktree 레저 밖" 94). 코드로 확인한 헛물음: 글자 "git commit" 이 붙어 있을 때만 적던 훅 · 적는 길이 없던 revert · merge · cherry-pick · 낡은 `origin/deploy` 기억 · worktree 도구를 돌린 PC 에만 깔리던 훅.
- **지킬 것**: 다른 창의 안 올라간 커밋이 섞이면 지금처럼 묻는다(07-16 사고). 세션 worktree 의 세탁 검사(`sync` · "ledger 밖 커밋")와 승격 도구는 `imported` 를 내 것으로 치지 않는다(07-27 결정). 하지 않은 것: 커밋 실패 출력(`error:`)이 있을 때 reflog 로 인정하기(다른 창 커밋을 내 것으로 적을 수 있다) · 어차피 거절될 푸시 통과시키기(판정이 HEAD 기준이라 `다른가지:deploy` 를 잘못 통과시킬 수 있다). "레저 없음"을 통과로 바꿀지는 PC 기록(달별 건수 · 세션 id 가 바뀌는지)을 더 본 뒤 정한다.
- **키워드**: deploy_push_scope, session_commit_ledger, imported, record_commit_ledger, post-rewrite, 타 세션 커밋 포함, 레저 없음 · 설계서 `docs/specs/2026-12-02-push-scope-ask-reduction_SPEC.md`

### [2026-12-02] 안 쓰는 스킬 넷 삭제 — wayfinder · writing-great-skills · handoff · overnight
- **결정**: `.claude/skills/` 에서 `wayfinder` · `writing-great-skills` · `handoff` · `overnight` 를 지웠다. 남은 스킬은 `diagnosing-bugs` · `perf-guard` · `perf-audit` 셋이고 `/perf-gate` 명령과 solapi 연결도 남긴다(사용자 결정: "perf gate는 남겨" · solapi "남겨요" · overnight "안 써요, 지워요"). `docs/guides/LONG_TASK_PROMPTS.md` 의 밤샘 무인 대목은 세션 릴레이로 고쳐 적었다. `diagnosing-bugs` 안의 다른 도구용 설정(`agents/openai.yaml`)과 `settings.local.json` 의 죽은 `youtube` 줄도 지웠다.
- **왜**: 지난 90일 커밋 3,145건에서 네 스킬의 흔적은 저장소에 넣은 커밋 하나뿐이고, 작동하는 문서(CLAUDE · AGENTS · 시험 · 도구)가 가리키지 않는다. `overnight` 는 09-10 에 폐기한 SDD 절차에 기대고 있었다.
- **키워드**: skills, wayfinder, writing-great-skills, handoff, overnight, 밤샘 무인, LONG_TASK_PROMPTS · 설계서 `docs/specs/2026-12-02-skills-mcp-cleanup_SPEC.md`

### [2026-12-02] PC 기록으로 확인한 하네스 정리 — 겹치는 확인 도구 · 죽은 smoke 블록 · 안 걸린 가드 · 세션 끝 import 문지기 · 버그 묶음 시험
- **결정**: ① `tools/harness/verify_result.py` · `spec_utils.py` 와 그 시험을 지웠다(smoke 와 하네스 CI 는 `import app` → `APP_OK` 를 직접 본다). ② `pre_push_smoke.ps1` 의 인벤토리 재생성 블록을 지웠다. ③ 가드(`guard_policy.py`)에서 pip · npm 전역 설치 · `Remove-Item` 확인 규칙을 지웠다 — `del /s /q <드라이브>` 거부는 남겼다. ④ 세션 끝 `import app` 문지기(`quality_check.py`)와 그것만을 위한 `track_edits.py` · 훅 등록을 지웠다. ⑤ `test_bugfix_packet_manifest.py` · `tools/tests/run_packet.ps1` 을 지웠다.
- **왜**: PC(foms-d3)의 가드 기록 09-11 ~ 12-02 1,631건에서 pip 0건 · `Remove-Item` 0건 · npm 전역 1건이었다. 세션 끝 문지기는 09-22 ~ 12-01 에 막음 0 · timeout 0 · 오류 0 이었고 같은 확인을 smoke 와 CI 가 한다. `verify_result.py` 는 `--require-spec` 없이 불려 판정이 바로 윗단계 `APP_OK` 와 같았다(한 번에 약 8초). 인벤토리 블록은 부르는 도구가 11-30 에 없어져 늘 SKIP 이었다. 버그 수정 124묶음은 07-28 에 원장이 "124/124 완결"로 끝났다.
- **지킬 것**: 실제로 걸리는 가드는 그대로다 — `rm` 재귀 삭제 거부 56건 · `reset --hard origin` 거부 20건 · DB 파괴 거부 7건 · Railway 293건 · `checkout --` 257건 · DB 쓰기 89건 · 강제 푸시 · production 푸시. 매니페스트 `docs/harness/foms_bugfix_packet_tests.json` 과 `tools/ops/check_foms_remediation_readiness.py` 는 남겼다(릴리스 점검 도구가 읽고 `tests/domains/test_release_gate.py` 가 지킨다). 세션 격리 확인 창(가드가 묻는 것의 46%)은 설계를 바꾸는 일이라 따로 다룬다.
- **키워드**: verify_result, spec_utils, quality_check, track_edits, Stop 훅, guard_policy, pip, Remove-Item, run_packet, 인벤토리 재생성 · 설계서 `docs/specs/2026-12-02-pc-evidence-cleanup_SPEC.md`

### [2026-12-01] 길을 거치는 시험은 길의 시계를 합성 날짜에 묶는다 · 연초에 말한 연말 날은 지난 일
- **결정**: ① 화면 · API 길(route)을 거치는 시험이 고정 날짜의 합성 재료를 쓰면, 그 길 모듈이 읽는 시계(`now_utc_naive` · `get_today_kst`)를 합성 재료의 날짜에 묶는다(monkeypatch). 해 · 날짜를 글자로 못 박아 견주지 않고, 한도에 걸리는 날짜는 오늘에서 계산한다. ② 상담 글의 해 없는 'M월 D일'은 올해 그 날이 아직 오지 않았어도 작년 같은 날이 지난 지 30일 안이면 날짜로 읽지 않는다(`foms/services/cs_agent/graft_step.py` `_JUST_PASSED_DAYS`). 해를 적은 글은 적힌 대로 읽는다.
- **왜**: 서비스 함수는 `today=` · `now=` 를 받지만 길은 실제 시계를 넘긴다. 그래서 합성 날짜에서 날이 멀어지면 시험이 누구에게나 깨진다 — 11-30 에 승인 대기 화면 시험 3개가 그랬고, 가짜 날짜 일곱 개로 전체를 돌리니 2027-01-01 · 03-23 · 06-01 · 07-07 에 터질 것이 넷 더 있었다. ②는 그 점검이 드러낸 앱 동작이다: 1월 2일의 '12월 30일'을 올해 12월 30일로 읽어 AS 방문 옮기기를 제안했다. 사용자 결정(고른 답 그대로): "지난 날로 읽게 고쳐요".
- **지킬 것**: 가짜 날짜 점검에서 늘 나오는 3개(`test_guard_push_effective_repo.py` 2개 · `test_order_change_reason_api.py::test_stats_counts_by_code_and_skipped`)는 도구 탓이다 — 진짜 시계(`git` · DB 기록 시각)와 가짜 파이썬 시계가 섞여서 그렇다. 점검에 쓴 `time-machine` 은 저장소 의존성에 넣지 않았다.
- **키워드**: 날짜 폭탄, time bomb, time-machine, FUTURE_NOW, now_utc_naive, get_today_kst, _JUST_PASSED_DAYS, _resolve · 기록 `docs/plans/2026-12-01-test-date-bombs-audit.md`

### [2026-12-01] 작업 이력 문서(AI_CHANGELOG)를 더 적지 않는다 — 기록은 커밋 메시지와 PR 본문
- **결정**: `docs/AI_CHANGELOG.md` 에 작업마다 줄을 더하던 일을 그만둔다. `docs/AI_STATUS.md` 는 세션이 읽는 상단 40줄(진행 중 · 알려진 이슈)만 고치고 "최근 완료" · "핵심 모듈" 절은 더 쌓지 않는다. 옛 내용은 지우지 않는다. 사용자 결정(그대로): "이력 문서 그만 쓰기".
- **왜**: 이력 문서는 27만 자 · 207줄로 "최근 20개만" 규칙을 넘겨 쌓였고, 줄마다 적는 내용이 커밋 메시지 · PR 본문과 같다. 9월 11일 뒤 커밋의 20%가 현재 상태 문서를 건드렸고, 여러 창이 같은 표 첫 줄에 줄을 더해 PR 끼리 충돌했다(12-01 에는 기록 커밋 때문에 운영 cherry-pick 이 막혔다).
- **지킬 것**: 이력 문서의 줄을 옮기거나 지우지 않는다 — 사고 문서(`docs/incidents/`)가 줄 번호로 인용한다. 상단 40줄 4,000자 예산 시험은 그대로다. 결정은 계속 이 문서에 적는다.
- **키워드**: AI_CHANGELOG, AI_STATUS, 기록 방식, 작업 이력 · 설계서 `docs/specs/2026-12-01-record-method_SPEC.md`
### [2026-12-01] 지침 마저 줄이기 — AGENTS.md 의 "모든 IDE · 모든 LLM" 틀 · 문제 수정 정책 5줄 · 겹치는 기본 정보
- **결정**: `AGENTS.md` 를 "Claude Code 세션이 `CLAUDE.md` 다음으로 읽는 절차 문서"로 고쳐 적고, Cursor · Codex 구절, 문제 수정 정책 5줄(두 줄로), `CLAUDE.md` 와 겹치는 스택 · 배포 · 커밋 줄을 지웠다. `CLAUDE.md` 의 "서브에이전트 보고는 주장이다" 줄과 `LONG_TASK_PROMPTS_EASY.md`(169줄)를 지웠다. 사용자 결정(그대로): "시작, 초록이면 합치기" · 쉬운 판 "안 써요, 지워요".
- **왜**: 지운 글은 모델이 기본으로 하는 일(근본 원인 수정 · 에러 삼키지 않기 · 위임 결과 직접 확인)을 다시 시키거나, 11-30 에 지운 Cursor · Codex 장치를 전제로 한 글이다. 9월 실험에서 지침을 뺀 쪽도 품질이 같았고, 사실까지 뺀 쪽만 31% 느렸다 — 그래서 사실(푸시 · 승격 절차, 성능 가드, 인코딩 계약, 계정 규칙, 프로젝트 고유 코딩 규약)은 글자 그대로 남겼다.
- **키워드**: AGENTS.md, CLAUDE.md, 문제 수정 정책, LONG_TASK_PROMPTS_EASY, 지침 다이어트 · 설계서 `docs/specs/2026-12-01-guideline-trim_SPEC.md`

### [2026-12-01] caveman 을 PC 에서 지우고 저장소의 "caveman 보다 우선" 덧말 · skills-lock.json 삭제
- **결정**: PC 의 caveman 플러그인 · 전역 스킬과 gstack 설치본(스킬 9종 · 종료 훅 · `~/.gstack`)을 지웠다(PC 세션). 저장소에서는 `CLAUDE.md` 4 · 5행의 "압축 스킬(caveman)의 축약 지시보다 이 규칙이 우선한다" 덧말 두 군데, `skills-lock.json`, 최상위 허용 목록의 그 줄, `.gitignore` 주석의 낱말을 지웠다. "한자 금지"와 "한국 원어민 말투" 규칙 본문은 그대로다.
- **왜**: 사용자 결정(그대로) "니가 gstack, caveman 필요없으면 pc에서 지워" → "caveman, gstack 다 삭제 됐어". caveman 은 답을 줄여 쓰게 하는 플러그인이라 한글 말투 규칙과 부딪혀 덧말로 눌러 왔다(2026-08-28 한자 섞임, 11-29 원어민 말투 지시). 저장소에서 caveman 을 실행하거나 읽는 코드는 0곳, 켜져 있어야 통과하는 시험도 0곳이었다.
- **지킨 순서**: PC 에서 지워진 것을 사용자 말과 PC 세션 기록으로 확인한 뒤에 덧말을 지웠다. 거꾸로 하면 PC 세션에서 한자 · 토막 난 말이 돌아올 수 있었다. 이로써 05-28 의 caveman 결정 둘(기본 응답 방식 · gstack + caveman 경계)과 09-10 의 "caveman 유지"는 끝났다.
- **키워드**: caveman, skills-lock.json, 압축 스킬, 한자 금지, 원어민 말투, gstack · 설계서 `docs/specs/2026-12-01-caveman-traces-removal_SPEC.md`

### [2026-12-01] CI 1번 조각의 먼저 찬 값 15 → 130 · 시험 개당 값 0.06 → 0.015 · 시간표는 리눅스에서 잰다
- **결정**: `tests/conftest.py` 의 `_SHARD_ONE_HEAD_START_SECONDS` 를 15 → 130, `_SHARD_SECONDS_PER_TEST` 를 0.06 → 0.015 로 바꾸고, `tests/ci_shard_durations.json` 을 리눅스 · 일꾼 넷에서 다시 잰 값(1,669 파일 · 시험 24,249개)으로 바꿨다. 사용자 결정(고른 답 그대로): "시작, 초록이면 합치기".
- **왜**: 새 방식 CI 15번에서 1번 조각이 12번 가장 오래 걸렸다(작업 중앙값 240 · 184 · 216초). 1번만 지는 Redis 컨테이너 · Redis 시험 · UI 구조 스텝이 약 36초인데, 15 는 시간표 초 단위라 CI 로는 4초어치였다(시간표 1초 = CI 0.27 ~ 0.3초). 값을 바꾸면 파일 1,000여 개가 조각을 옮기는데, 0.06 으로는 새 배정이 어긋났다 — 무게가 같다는 두 조각이 152 대 132초. 0.06 은 11-29 CI 한 번에서 뽑은 값이었고, 같은 코드도 러너에 따라 1.65배까지 벌어진다.
- **지킬 것**: 두 상수의 단위는 CI 초가 아니라 **시간표 초**다. 값을 다시 맞출 때 CI 한 번으로 정하지 않는다 — 러너 차이가 ±40초라 여러 번의 중앙값이나 같은 기계에서 조각별로 번갈아 잰 값을 쓴다(같은 기계도 잰 때에 따라 15%쯤 다르니 한 묶음 안에서만 견준다). 배정은 여전히 경로만의 함수다(CI-SHARD-01).
- **키워드**: CI-SHARD-01, _SHARD_ONE_HEAD_START_SECONDS, _SHARD_SECONDS_PER_TEST, ci_shard_durations, head start · 설계서 `docs/specs/2026-12-01-ci-shard-one-weight_SPEC.md`

### [2026-12-01] CI 조각은 수집 전에 나눈다 — "빠짐 없음"의 근거가 바뀌었다
- **결정**: `FOMS_TEST_SHARD` 조각 배정을 수집 뒤(`pytest_collection_modifyitems`)에서 수집 전(`pytest_ignore_collect`)으로 옮겼다. 조각마다 시험 파일 전부를 모은 뒤 2/3 를 버리던 시간(조각당 75~101초)이 33~42초가 됐다. 같이 Redis 컨테이너를 1번 조각에만 띄우고, 설치를 pip 에서 uv 로 바꿨다.
- **왜**: 가장 긴 조각의 절반이 시험 몸통이 아니라 준비였다. 같은 날 옛 CI 네 번 대 새 CI 세 번: 조각 하나의 중앙값 306 → 217초, 가장 긴 조각 332~365초 → 217 · 306 · 255초(러너에 따라 같은 코드가 1.65배까지 느리다).
- **지킬 것**: 빠지는 파일이 없다는 보장은 이제 "배정이 경로만의 함수"라는 데서 나온다(`ci_shard_of` — 표에 없는 경로는 crc32). 이 함수에 수집 결과나 실행 순서처럼 조각마다 다를 수 있는 입력을 넣지 않는다. 시험 개수는 `tests/ci_shard_durations.json` 의 `tests` 에서 읽는다(갱신 `tools/harness/refresh_ci_shard_durations.py`).
- **키워드**: CI-SHARD-01, pytest_ignore_collect, ci_shard_of, CI-REDIS-ONE-01, CI-UV-01 · 설계서 `docs/specs/2026-12-01-ci-speed_SPEC.md`

### [2026-12-01] 인벤토리 JSON 을 커밋하지 않는다 — 문지기는 시험 코드의 기준값 한 줄
- **키워드**: 인벤토리, inventory, failopen, EXTERNAL, UNAUDITED, _EXTERNAL_BASELINE, _KNOWN_UNAUDITED, refresh_inventories, 줄 번호 맞춤
- **결정**: `docs/harness/foms_{failopen,order_mutation_writer,state_writer,orm_bypass_write,audit_coverage}_inventory.json` 과 `tools/harness/refresh_inventories.py` 를 지웠다. 시험은 그 자리에서 코드를 훑어 판정한다. "커밋해 둔 JSON 과 견주기"에 기대던 문지기 셋은 시험 코드 안의 기준값으로 바꿨다 — `test_rev_99.py` `_EXTERNAL_BASELINE = 34`, `test_state_guard.py` `_EXTERNAL_BASELINE = 19`, `test_audit_coverage_inventory.py` `_KNOWN_UNAUDITED`(이름 3개). 늘면 빨강, 줄면 "낮춰 굳혀라"고 알려 주는 빨강이다.
- **이유**: 9월 11일 이후 커밋의 15%(408건)가 이 JSON 을 건드렸고 줄 번호만 맞추는 커밋이 9월 8 → 10월 12 → 11월 42건이었다. 기준이 JSON 인데 그 JSON 을 푸시 전 도구가 자동으로 다시 만들어, 새로 생긴 것이 그대로 새 기준이 됐다(기록 없는 쓰기 라우트 0 → 3건, 정본 밖 주문 직접 쓰기 24 → 34건). 같은 저장소에서 새지 않은 문지기는 시험 코드의 숫자 한 줄인 `_SWALLOW_BASELINE`(180 → 159)뿐이었다. 사용자 결정(12-01, 고른 답 그대로): "진짜로 막게 해요".
- **영향**: `tests/domains/test_{failopen_inventory,rev_99,state_guard,table_version_counter,confirm_drawing_gate,audit_coverage_inventory}.py`, `tools/harness/*_scan.py` 5개(실행하면 수치만 찍는다), `tools/ops/check_foms_remediation_readiness.py`. 새 쓰기 라우트에 기록을 안 달거나 정본 엔진 밖에서 주문을 직접 고치면 이제 시험이 빨개진다. `pre_push_smoke.ps1` 의 인벤토리 단계는 도구가 없어 `[SKIP]` 으로 지나간다(블록 자체는 PC 에서 지운다). 설계서 `docs/specs/2026-11-30-inventory-no-snapshot_SPEC.md`.

### [2026-12-01] gstack 저장소 복사본 삭제 · 화면 확인은 Playwright
- **결정**: `.agents/skills/gstack/`(269개)과 `tools/harness/setup_gstack.ps1` 을 지웠다. 브라우저 지침은 "Playwright 로 직접 띄워 화면을 찍어 본다" 하나로 한다(`CLAUDE.md` · `AGENTS.md`). PC 의 gstack 설치본은 저장소 밖이라 그대로다.
- **왜**: 복사본은 Codex 용 틀뿐이었다(완성본 `SKILL.md` 0개 · 실행 파일 없음 · 부르는 코드 0곳 · 8월 2일 뒤 수정 0건). 9월 11일 뒤 gstack 을 쓴 기록은 browse(9 · 10월)와 design-review(한 번)뿐이고 11월부터는 화면 확인을 전부 Playwright 로 했다. 사용자 결정(복사본 "지워요" · 지침 "Playwright 로 바꿔요").
- **남은 것**: 없음 — caveman 은 같은 날 PC 에서 지웠고 저장소 흔적도 정리했다(위 결정).
- **키워드**: gstack, .agents, Playwright, browse, design-review, caveman · 설계서 `docs/specs/2026-12-01-gstack-copy-removal_SPEC.md`

### [2026-11-30] 하네스 걷어내기 3차 — 부르는 곳 없는 도구 · 쓰기 전용 기록 · Cursor 용 훅 삭제
- **키워드**: 하네스, ablation, 걷어내기, Cursor, SESSION_LOG, EDIT_LOG, COMPACT_CHECKPOINT, ctx_gate, 인벤토리, perf 스킬
- **결정**: ① 부르는 곳이 없는 도구 · 문서(문서 꾸러미 도구와 프로필, `.agents/workflows`, `audit_skills.py`, `ptc_workspace_*.ps1`, 운영 안내서, `/status` 명령)를 지웠다. ② Claude 훅에서 `SESSION_LOG` · `EDIT_LOG` · 압축 전 체크포인트 · Stop 훅의 인벤토리 다시 만들기를 뺐다. ③ Cursor 용 훅 11개 · 규칙 5개를 지우고 성능 점검 스킬은 `.claude/skills/` 로 옮겼다. `ctx_gate` 는 그대로 둔다.
- **이유**: 9월 11일 이후 커밋 2,708건 중 Claude 2,683건 · Cursor 6건(10월 30일 하루) · Codex 0건이다. `SESSION_LOG` 는 읽는 곳이 없었고, 체크포인트 내용은 git 과 Claude Code 압축 요약이 대신한다. Stop 훅의 인벤토리 다시 만들기는 줄 번호만 바뀐 것을 되돌리는 `refresh_inventories.py` 와 반대로 움직였다(줄 번호만 맞추는 커밋 9월 8 → 10월 12 → 11월 42건). 사용자 결정(11-30, 고른 답 그대로): Cursor "이제 안 써요", `ctx_gate` "그대로 둬요".
- **영향**: `.claude/hooks/*`, `.claude/settings.json`, `.claude/skills/perf-*`, `.cursor/`(삭제), `tools/harness/hook_log_utils.py`, `tests/harness/*`, `AGENTS.md`, `CLAUDE.md`. 이번에 하지 않은 것(gstack 저장소 복사본 · AI_STATUS/AI_CHANGELOG 기록 방식 · 가드 규칙 줄이기 · 세션 격리 도구 · 인벤토리 방식)과 까닭은 설계서 `docs/specs/2026-11-30-harness-cleanup-v3_SPEC.md` §1.3. 되돌리기는 커밋 넷을 따로 `git revert`(Cursor 를 되살리려면 마지막 두 커밋을 함께).

### [2026-11-29] 한글 글은 한국 원어민(한글 마스터)의 말로 — CLAUDE.md 한 줄
- **키워드**: 한글, 원어민, 화면 글, 말투, caveman, CLAUDE.md
- **결정**: 한글로 내보내는 글 전부(대화 답 · 질문 창 · 화면 글 · 알림 · 문서)를 한국 원어민이 평소에 하는 말로 쓴다는 줄을 저장소 `CLAUDE.md` 응답 절과 전역 `~/.claude/CLAUDE.md` 에 넣었다. 압축 스킬의 축약 지시보다 앞선다.
- **이유**: 사장님 말씀(11-29, 글자 그대로) — "전반적으로 한글이 매우 어색해서 무슨 소리인지 모르겠어, claude정책에 한글 출력은 한글master, 한국 원어민 persona로 출력 하게 적어". 회사 지식 승인 대기 카드의 글을 사장님이 읽고도 무엇을 하라는지 알 수 없었다. 메모리의 '사장님이 쓰는 말로' 규칙만으로는 같은 실패가 되풀이됐다.
- **영향**: `CLAUDE.md`, `~/.claude/CLAUDE.md`, 회사 지식 화면 글(고침 제안은 원장 `docs/plans/2026-10-27-cs-ai-agent-ledger.md` D324).

### [2026-11-23] 생산 파트 '알아서 맡기' 고침 · 계정 여러 파트 · 2공장 — 3판 승인
- **결정**: 설계서 `docs/specs/2026-11-23-production-self-claim-and-factory2_SPEC.md` 3판을 사장님이 승인("이대로 만들기 시작"). 1단계(맡기 취소 · 담당 바꾸기 · 바뀐 기록 · 제작 완료 막기 · 검수 순서 · 칸 아래 이름) → 2단계(계정마다 파트 여러 개) → 3단계(2공장) 순서로 스테이징에 내고, 운영은 사장님이 말할 때만 올린다.
- **사장님이 정한 것**: 일은 파트별로 알아서 맡는다(배정 화면 없음) · 빈 담당 글은 "미정" · 운영에 이미 있는 글은 그대로 두고 새로 생기는 글만 새 말로 · 도면 일부만 완료 체크된 주문은 반장이 공정 체크칸을 눌러도 체크 안 됨 · 체크는 파트 권한이 있는 직원만, 반장은 초월 권한이 있되 체크 전에 한 번 더 묻는다 · 담당이 바뀐 기록을 모든 공정에 표시(알림 띠 없음) · 2공장은 1공장이 넘칠 때 도면 한 장 단위로 나눔, 공장 지정은 도면팀만 · 시공자가 공장마다 상차, 제작 완료도 공장마다 따로 · 패킹 체크도 공장마다 따로(3단계에서 다시 설계).
- **이유**: 파트 화면 점검(11-23)에서 파트 일이 반쯤인데 제작 완료가 눌리는 구멍과 맡기를 풀 수 없는 막힘이 나왔고, 2공장 흐름이 새로 알려졌다. 목업 2판을 다섯 눈(글 · 접근성 · 디자인 · 사용자 걸어 보기 · CSS)으로 비평해 3판을 만들었다.
- **영향**: 1단계에 마이그레이션 하나(`prodpart_01_handover` — 표시 줄에 넘겨받기 전 담당 칸 둘). 화면 글 원칙: 지어낸 쉬운 말("아무도" · "끝")이 아니라 사장님 · 현장이 쓰는 말(미정 · 완료 · 미완료 · 담당 · 상차). 목업 `docs/design/mockups/production-self-claim-factory2-v3.html`, 원장 `docs/plans/2026-11-09-tablet-production-ui-ledger.md`.

### [2026-11-22] 생산 화면 7판 — 지금 날짜 탭 그대로 + 도면 내려옴 · 마감 색 · 마감 알림(꺼 둔 채)
- **키워드**: drawing_arrival, drawing_deadline, deadline_state, drawing_blocker, fph_wait, DRAWING_DEADLINE_DUE, drawing_deadline_alert, FOMS_DRAWING_DEADLINE_ALERT_ENABLED, FOMS_DRAWING_DEADLINE_ALERT_ONLY_USERS, drawing_deadline_alert_state, drawing_notice_target, 도면 마감, 내려옴, 기다림
- **결정**: 사장님(2026-11-22 — 시안 일곱 판 뒤 "지금 구현된 메인 화면이 가장 낫다, 업그레이드만", 설계서 `docs/specs/2026-11-22-production-drawing-arrival-upgrade_SPEC.md` 2판 승인).
  - 새 판을 만들지 않는다. 날짜 탭(왼쪽 띠 + 오른쪽 그날 장)을 뼈대로 두고 얹는다. 띠의 날 범위 · 줄 높이(80% 에서 38px, 2026-11-23 "지금 그대로")는 그대로.
  - "도면 내려옴" = 주문이 생산 단계로 넘어간 때. 도면 마감 = 시공일 − 2영업일(`drawing_arrival.py` 한 곳). 색 넷: 지남 빨강 · 오늘/내일(다음 영업일) 짙은 호박색 · 다 옴 초록 · 그 밖 남색 — 색 값은 시험으로 못 박음(색약 ΔE ≥ 6).
  - 띠의 시공 있는 모든 날(오늘 · 지난 7일 포함)에 "도면 x/n". 그날 장은 그날 시공 주문만, 순서 기다림 → 만들 것 → 제작 완료(다른 날 미리 보기 뺌). 기다림 칸에 까닭 다섯 · 도면 담당 · 영업 담당.
  - 자동 알림: 마감 날 08:00 · 18:00, 그 뒤 일하는 날 아침마다, 내려오거나 시공일이 지날 때까지. 받는 사람 = 도면 담당 + 영업 쪽, 담당 없으면 도면팀 전원 + 영업 + 관리자. 벨 + 폰만(채널톡 방 · 알림톡 · 문자 안 씀). **스위치 꺼 둔 채 배포**, 운영은 미리 보기 사흘 뒤 사장님 승인으로 켠다.
  - 일 나누는 방법 = **파트별로 알아서 자기 일을 맡는다**(사장님 2026-11-23). 반장이 나눠 주는 화면은 만들지 않는다 — 지금 파트 화면의 "카드 골라 맡기 · 이름 맡음"이 그 방식이다. PC 4일 판은 "추후 통보" — 묻지 않고 기다린다.
  - "내려옴" 정의는 운영 실자료(앞으로 4일 시공 50건 중 38건이 도면 전달됨 · 영업 확인 전)를 본 뒤에도 그대로 — 사장님 "영업이 ERP 를 제대로 안 써서 그런 것"(2026-11-23). 도면 전달됨을 내려옴으로 치지 않는다.
- **이유**: 생산팀 실제 흐름이 "출고 일자별로 도면이 다 내려왔는지 체크 → 분배 → 작업"이고, 도면은 늦어도 시공 2영업일 전에 내려와야 한다.
- **남는 위험**: 알림은 실서버에서 아직 한 번도 돌지 않았다. `FOMS_PUSH_P1_TYPES` 가 설정된 환경은 새 종류를 거기 더해야 폰 알림이 간다. 옛 PC 벨 화면은 새 종류를 작업실로 열지 않는다.
- **영향**: `foms/services/production/drawing_arrival.py`, `production_home_days.py`, `production_home_read_model.py`, `late_rule.py`, `production_sheet_view.py`, `foms/services/notifications/drawing_deadline_*.py`, `drawing_notice_target.py`, `scripts/maintenance/run_notification_escalation.py`, `templates/production/partials/home_{date,day_pane,date_macros,parts,steps,all}.html`, `sheet.html`, `tools/ops/drawing_deadline_alert_preview.py`.

### [2026-11-22] 태블릿 터치 — 내 공정 [끝]은 확인 창 없이 바로 저장 + 되돌리기 · 회색 단추는 누르면 까닭을 말한다 · 작은 단추는 '44px ÷ 화면 크기'
- **키워드**: foms-production-home-steppane, view=panel, step_panel_for, 되돌리기, aria-disabled, pointer_hint, foms_ptr, any-pointer, data-foms-shell-checked-at, etag_ignore, data-foms-production-work, foms-ui-zoom, 44px, 터치 점검
- **결정**: 사장님(2026-11-22 질문 창 — "안 눌러지거나 여러 번 눌러야 되는 버튼이 갑자기 너무 많아졌어" 전수 검사 뒤).
  - 내 공정 판 [<공정> 끝]은 **확인 창을 빼고** 한 번에 저장한다. 잘못 누른 것은 저장 직후 8초 동안 뜨는 [되돌리기](같은 공정 API `done:false`)로 취소한다. 두 번 누름은 저장 답까지 잠금 + 새 화면 뒤 600ms 잠금(그 사이 누르면 다시 600ms)으로 막는다. 줄의 [끝]은 숨긴 채 둔다.
  - 작업 시트 [제작 완료]의 "공정 4칸을 다 켠 뒤" 규칙은 그대로. 회색일 때 눌러도 조용하던 것을 **누르면 남은 공정을 글로 알린다**(`disabled` 대신 `aria-disabled`). "남은 공정까지 한 번에 끝내기"는 넣지 않는다(공정 칸 기록이 실제 작업 시각과 달라진다).
  - 내 공정 탭은 고른 줄의 판만 그리고 다른 줄 판은 누를 때 받는다(`view=panel`) — 모든 줄 판을 숨겨 그리던 것이 조각을 3.9배로 불렸다.
  - 가로 터치 태블릿에서 36px 아래로 보이던 누름 칸은 `calc(44px / var(--foms-ui-zoom, 1))` 로 보이는 44px. 레일 가운데 화면 크기 숫자는 태블릿에서 눌리지 않는다(누르다 100% 로 튀던 것). 100% 미만에서만 레일 맨 위 'F' 를 숨기고 칸 틈을 없앤다.
  - 포인터 쿠키(`foms_ptr`): 주 포인터 coarse 또는 터치 화면이 있는 폰 · 태블릿이면 터치. 서버 읽기는 `feature_flags.pointer_hint` 한 곳, 쿠키 없음 = "모름".
  - 생산 첫 화면 조각은 받은 시각을 본문에 두지 않는다(304 가 되게). 50초 미리 받기는 생산 쓰기 팀 · 태블릿 레일만, 보고 있는 화면은 받지 않는다.
- **이유**: 흉내 기기 1,780번 누름에서 버려진 눌림은 0 이었고, 느낌의 원인은 어제 올린 것 셋(무거워진 내 공정 탭 · 조용한 회색 단추 · 1번 → 3번 누름)과 80% 에서 작아진 단추였다.
- **남는 위험**: 실기기 손가락으로는 확인하지 못했다. 위 탭(`?tab=`)은 60초 뒤 누르면 서버를 다녀온다. 대시보드 줄 선택 체크(19px)와 다른 화면의 35px 단추 약 45종은 그대로다. 키보드 덮개 태블릿(주 포인터 fine)은 '44px ÷ 화면 크기' 규칙이 먹지 않는다.
- **영향**: `foms/web/production/home.py`, `foms/services/production/{home_step_panel,pc_view}.py`, `foms/services/feature_flags.py`, `foms/services/common/erp_shell_http.py`, `static/js/production/foms-production-home-{steps,steppane}.js`, `foms-production-{sheet-page,edit,home}.js`, `static/js/runtime/{erp-shell,foms-release-watch,foms-pointer-hint-boot,foms-wide-surface-recover}.js`, `static/css/foundation/foms-tablet-*.css`, `static/css/contexts/production/{home,sheet}.css`, 설계서 `docs/specs/2026-11-21-production-my-steps-panel_SPEC.md`.

### [2026-11-22] 생산 화면 = 공장은 태블릿 · PC 는 보기 전용 확인 화면 · 생산 쓰기는 관리자 · 생산팀만
- **키워드**: can_write_production, can_ack_production_change, PRODUCTION_EDIT, PRODUCTION_ACK, write_access, pc_view, production_screen_flags, late_rule, production_late_level, foms_prod_edit, 고치기, 보기 전용, nav_target, 일하는 날, 시공일
- **결정**: 사장님(2026-11-21 질문 창, 설계서 `docs/specs/2026-11-21-production-pc-viewer_SPEC.md` §13). 공장은 태블릿을 쓰고, PC 는 관리자 · 다른 부서가 생산 진행을 확인하는 화면이다.
  - 생산 쓰기 API 여덟(start · complete · rework · cancel · uncomplete · steps · defect · hold)은 모든 기기에서 관리자 + 생산팀만(`can_write_production` 한 곳). CS · 영업은 보기만(지난 30일 CS · 영업 생산 쓰기 = 영업 매니저 제작 시작 4건, CS 0건).
  - [확인했어요](change-ack)는 사람마다 기록이라 생산 화면을 볼 수 있는 사람 누구나(`can_ack_production_change`, VIEWER 제외).
  - PC(포인터 fine)는 쓰기 단추를 그리지 않는다. 관리자 · 생산팀만 [고치기](세션 쿠키 `foms_prod_edit`, 2시간)로 켠다.
  - 도면 · 시공 · 출고 팀도 생산 첫 화면을 본다. PC · 폰 · 태블릿 메뉴 · 알림 · 바로가기의 '생산' = `/erp/production/home`(`nav_target.py`). 옛 보드 주소는 남기고, 넘겨주기는 2주 뒤 접속 기록을 보고 따로 정한다.
  - 늦음 · 빠듯 색은 일하는 날(주말 · 공휴일 뺌, `business_calendar.py`)로 센다. 줄의 D-n 글은 달력 날.
  - 시공일은 모든 생산 줄 · 칸 · 카드 · 판에 늘 보인다(사장님 "아주 중요한 정보"). '바뀜' 이 날짜를 대신하지 않는다.
- **이유**: PC 로 생산 탭을 쓰는 사람이 없고, 옛 보드는 공정 진행(재단 · 엣지 · 조립 · 검수)을 못 보여 준다. 화면만 숨기면 같은 계정이 태블릿 · 직접 호출로 누를 수 있어 서버에서 막는다.
- **남는 위험**: 쿠키 없는 첫 태블릿 요청은 쓰기 단추를 빼고 한 번 다시 받는다(`data-foms-write-omitted`). 옛 보드 폰 "공정 n/4" 창은 CS · 영업에게 단추가 보이나 누르면 403. 성능 예산의 생산 칸 값은 옛 보드 값을 옮긴 것(스테이징 실측 10KB · 서버 103ms 로 통과).
- **영향**: `foms/services/production/{write_access,pc_view,late_rule,nav_target,home_access}.py`, `foms/api/production/*`, `foms/web/production/home.py`, `templates/production/partials/home_pc_*.html`, `static/css/contexts/production/pc.css`, 메뉴 계약 · 셸 9탭.

### [2026-11-21] [제작 완료]는 검수까지 끝나야 — 서버도 막는다 · 공정 칸을 쓴 주문만 · 단계 강제 변경은 비상구
- **키워드**: production_complete_ready, production_steps_missing, production_complete_block_body, STEPS_INCOMPLETE, 검수까지, 제작 완료, 공정 칸, 규칙 밖, stage-override, 비상구, ADMIN_OVERRIDE
- **결정**: 사용자 선택(2026-11-21 "서버도 막기" · "공정 칸을 쓴 주문만 막기"). 공정 칸을 한 칸이라도 켠 주문은 4칸(재단 · 엣지 · 조립 · 검수)을 다 켜야 제작 완료 API · 일반 단계 쓰기(생산 → 시공)가 통과한다. 한 칸도 안 켠 주문은 막지 않는다. 판정은 `foms/services/production/steps.py` 한 함수(`production_steps_missing` → `production_complete_ready` · `production_complete_block_body`)이고 화면 · 서버가 같이 쓴다.
- **이유**: 화면만 회색이면 다른 단추 · 일괄 쓰기 · 칸 고치기로 검수 전 주문이 시공으로 넘어간다. 운영 생산팀은 아직 공정 칸을 안 써서(11-12 실측: 생산 중 4집 모두 기록 없음, 원장 `docs/plans/2026-11-09-tablet-production-ui-ledger.md:495`) 모든 주문을 막으면 생산이 멈춘다.
- **남는 위험**: 칸을 쓰다 만 주문은 4칸을 다 켜거나 모두 꺼야 풀린다. 관리자는 사유를 적어 한 번 뚫거나(`ADMIN_OVERRIDE`) 단계 강제 변경(`stage-override`, 이 규칙을 타지 않음)으로 넘긴다.
- **영향**: `foms/services/production/steps.py`, `foms/api/production/orders.py`, `foms/api/orders/{status,field_update}.py`, `foms/services/orders/stage_override.py`, `templates/production/{sheet.html,partials/tablet_sheet.html}`, `static/js/production/foms-production-sheet-page.js`, 시험 `tests/domains/test_production_complete_requires_inspect.py` · `tests/postgres/test_production_complete_inspect_pg.py`, 설계서 `docs/specs/2026-11-09-tablet-production-ui_SPEC.md` §12.2.

### [2026-11-02] 푸시 가드·커밋 원장은 명령이 실제로 도는 저장소로 판정한다 · 배포 확인 도구는 먼저 fetch · CI 본 스위트 3조각
- **키워드**: guard_policy, _push_scope_root, effective_repo, git_command_dir, record_commit_ledger, deploy_push_scope, 타 세션 커밋 포함, 레저 없음, payload cwd, check_deploy_drift, REMOVED, ci_watch fetch, CI-SHARD-01, FOMS_TEST_SHARD, 메인 체크아웃 낡음
- **결정**: 사용자 선택(2026-11-02 "①② 고치기 설계부터" 뒤 "검사 나눠 돌리기도 같이"). 설계서 `docs/specs/2026-11-02-push-guard-effective-repo_SPEC.md` F1~F5.
  - push 범위 판정과 커밋 원장 기록은 `git -C` → 같은 명령의 앞선 `cd` → 훅 입력 `cwd` → 메인 순서로 정한 실효 저장소에서 한다. 해석할 수 없거나 origin 이 다르면 가드는 묻고, 원장은 기록하지 않는다.
  - `check_deploy_drift.py` 는 판정 전에 fetch 하고, 더 새 LIVE 배포가 덮은 REMOVED 머리는 일치로 본다. `ci_watch.py` 는 로컬에 없는 SHA 면 fetch 를 한 번 한다.
  - FOMS CI 본 스위트는 파일 경로 crc32 기준으로 3조각을 동시에 돈다. (12-23 바뀜: 4조각. 하네스 · 문서 · PostgreSQL 시험도 일꾼을 나눠 돈다 — 설계서 2026-12-23-push-faster-2 §3.5)
- **이유**: 계측(설계서 §1)상 기계 시간은 짧았다. 시간은 사람 승인 대기와 거짓 판정에서 샜다.
  - 가드가 늘 메인 체크아웃(10-21 에 멈춘 로컬 deploy)을 봐서, 30일 동안 deploy 푸시 승인 요청이 468번(10분 넘게 기다린 것 170번) 떴다.
  - 원장에는 메인 HEAD(남의 커밋)가 이 세션 몫으로 적혀 `promote --session-id` 가 남의 커밋을 고를 위험이 있었다.
  - 낡은 로컬 ref 탓에 50초 만에 끝난 운영 반영을 21분 헛기다렸다.
- **남는 위험**:
  - 훅은 메인 체크아웃 파일로 돈다. 메인을 origin/deploy 로 맞추기 전에는 이 수정이 훅에 적용되지 않는다(F5, 맞추는 방법은 사용자와 따로 정한다).
  - 고친 날 이전 기록이 든 세션 키로 승격할 때는 `--shas` 를 쓴다.
  - 워크트리에서 rebase 하면 post-rewrite 훅이 워크트리 원장만 승계하므로, 메인 원장에는 옛 SHA 가 남는다.
- **영향**: `tools/harness/{guard_policy,effective_repo,record_git_commit_ledger,ci_watch}.py`, `.claude/hooks/{guard_shell,record_commit_ledger,post_push_watch}.py`, `tools/ops/check_deploy_drift.py`, `tests/conftest.py`, `.github/workflows/ci.yml`, 시험 3개(`tests/harness/test_guard_push_effective_repo.py`·`test_check_deploy_drift.py`, `tests/domains/test_ci_shard_contract.py`).

### [2026-10-28] 코드 작업을 끝내기 전 Jev 점검(jev_gate)은 필수가 아니다 · 상담 에이전트의 Jev 사용은 그대로
- **키워드**: Jev, TypeSafe, jev_gate, jev_review, jev_verify, jev_screen, jev_compare, ~/.claude/skills/jev, When to call, 끝내기 전 점검, 되돌림 확인, 상담 에이전트, CS 초안, 하네스 재점검
- **결정**: 사용자 선택(2026-10-28 "1"). 사용자 범위 스킬 `~/.claude/skills/jev/SKILL.md` 의 로컬 규칙에서 "큰 변경(파일 3개 이상 또는 100줄 이상)을 끝내기 전 `jev_gate` 1회"를 뺀다. 코드 작업이 끝났는지는 실제 검사(시험·스모크·CI)로 판정하고, `jev_gate`·`jev_review` 는 사용자가 요청할 때만 부른다. 나머지 세 경우(남의 보고 전달·실행으로 확인 못 하는 주장 → `jev_verify`, 바깥 글 → `jev_screen`)와 상담 초안(가린 글에 screen·verify·compare — 같은 날 다른 창에서 받은 사용자 허락)은 그대로 둔다. MCP 등록(`@jkudish/jev-mcp@latest`, 같은 날 사용자 지시)도 그대로다.
- **이유**: 처음 실제로 쓴 점검(2026-10-28 AI 도면팀원 설계서 §9, 파일 6개·122줄)에서 지적 두 개 중 하나는 증거 글이 모호해서 생긴 헛짚음이었다. 다른 하나(시험 빈칸 점수)는 어느 시험이 빠졌는지 짚지 못했고, 실제 빈칸(`review_stats` 시험)은 다시 훑다가 찾았다. 빠진 시험은 고친 곳을 잠깐 되돌려 시험이 깨지는지 보는 쪽이 더 정확했다. 또 스킬 설명에 "꼭 부를 것"을 적어도 세 번 모두 부르지 않았다(2026-10-07 새 세션 시험 2회, 10-28 §9 작업) — 지켜지지 않는 규칙은 훅으로 강제하거나 빼야 하는데, 효용이 낮아 뺀다. 사용자는 처음에 "Jev 전부 빼기"를 골랐으나 상담 에이전트 사용과 부딪혀 다시 물었고, 상담 쪽은 두기로 했다.
- **남는 위험**: 끝내기 전 두 번째 눈이 하나 줄어든다. 다음 하네스 재점검(2027-03)에서 "끝냈다고 한 뒤 빠진 시험이 드러난 사례"가 반복되면 되돌림 확인을 규칙이나 훅으로 둘지 본다.
- **영향**: `~/.claude/skills/jev/SKILL.md`(저장소 밖 — 설명 줄 · When to call · Local data rules 한 줄), 메모리 `project_jev_mcp_setup.md`. 저장소 코드 변경 없음.

### [2026-09-30] 시공·생산 보드의 팀 승인 코드 삭제는 버그 수정이다 — 셸 전환 뒤 확인창 없이 두 번 승인되던 것 · 핀은 올리지 않는다
- **키워드**: approveQuestTeam, erp-btn-approve-team, __FOMS_CONSTR_SCRIPTS_BOUND, construction/dashboard.js, production/partials/scripts.html, erp-dashboard-detail-dom.js, 셸 전환, 이중 승인, ?v= 핀, max-age 86400, TEAM_LABELS, STAGE_LABELS
- **결정**: 시공 `static/js/construction/dashboard.js` 와 생산 인라인 `templates/production/partials/scripts.html` 의 `approveQuestTeam`·`.erp-btn-approve-team` body 위임·`loadQuestDetail` 과 이제 쓰지 않는 전역 `TEAM_LABELS`·`STAGE_LABELS`·`label()` 을 지운다. 시공 `scripts.html` 의 `?v=` 핀은 올리지 않는다(선택지 a).
- **이유**: 이것은 "죽은 코드 정리"가 아니다. 두 파일 모두 전역 classic script 다. 주문 대시보드 체인(`erp-dashboard-entry.js`)은 최초 1회만 실리지만 시공 `dashboard.js` 는 화면을 바꿀 때마다 다시 실행된다. 그래서 주문 대시보드 → 시공 → 주문 대시보드로 돌아오면 ① 시공판 전역 `approveQuestTeam`(확인창 없음, 버튼 인자 없음)이 주문 대시보드판을 덮어쓰고 ② 시공의 body 위임(`__FOMS_CONSTR_SCRIPTS_BOUND` 로 한 번만 묶임)이 `erp-dashboard-detail-dom.js:863` 위임과 함께 불려, 확인창 없이 승인 POST 가 두 번 나갔다. 같은 이름 전역 `TEAM_LABELS`·`STAGE_LABELS`·`label` 도 같은 방식으로 주문 대시보드 전역을 덮어썼다. 브리프(`docs/plans/2026-09-30-pc-quest-followups-brief.md` F3)의 "옛 파일도 동작 같아 무해" 전제는 틀렸다 — 옛 파일이 바로 이 버그다. 핀을 올리지 않는 까닭: 이 삭제는 이미 있던 버그를 고치는 것이라 새 회귀가 아니고, `?v=` 자산의 max-age 가 86400(`foms/platform/app_factory.py:144`)이라 옛 캐시 기기도 최대 1일 안에 고친 파일을 받는다. 핀을 올리려면(선택지 b) 성능 가드의 "script 3개" 빚을 먼저 갚아야 해서 범위 밖이다.
- **남는 위험**: 핀을 올리지 않아 옛 파일을 캐시한 기기는 최대 1일 동안 기존 동작(셸 전환 뒤 이중 승인)을 그대로 겪는다. 새로 생기는 위험은 없다.
- **영향**: `static/js/construction/dashboard.js`, `templates/production/partials/scripts.html`, tests `test_pc_board_state_grid.py`(삭제 계약).

### [2026-09-30] 웹푸시 enqueue 는 worker 가 0대여도 Redis 에 넣는다 · 꺼낸 job 은 30분 넘은 알림이면 버린다
- **키워드**: Web Push, enqueue_push_for_notification, queue_unavailable, worker_count, waiting_for_worker, QUEUED_PUSH_STALE_AFTER, WORKER 재배포, rq
- **결정**: Redis 가 닿으면 worker 수와 상관없이 push job 을 enqueue 한다(확실히 0대면 reason `waiting_for_worker`). Redis 가 없거나 닿지 않거나 enqueue 가 실패할 때만 queue_unavailable 로 표기한다. rq 진입점(`send_push_for_notification_task`)은 `max_age=QUEUED_PUSH_STALE_AFTER`(30분)로 불러 오래된 알림은 reason `stale` 로 보내지 않는다(SIDEFX outbox 경로 STALE_AFTER 와 같은 값).
- **이유**: 2026-08-26 결정("worker 가 확실히 0대면 막는다", `test_enqueue_known_zero_workers_still_marks_unavailable`)은 WORKER 재배포 중 약 1분 동안 생긴 알림의 폰 배너를 재시도 없이 버렸다 — 2026-09-30 운영 시험 알림 801 이 `push_queue_unavailable` 로 사라졌다. job 은 Redis 에 남아 있다가 worker 가 뜨면 나가므로 막을 이유가 없다. 대신 worker 가 오래 멈췄다 돌아올 때 밀린 배너가 쏟아지지 않게 30분 상한을 둔다. 긴 정지는 WORKER_STALLED 감시자가 따로 알린다.
- **영향**: `foms/services/notifications/push_sender.py`, `foms/services/jobs/tasks.py`, tests `test_push_sender.py`(0대 계약 테스트를 대체).

### [2026-09-30] 주문 알림의 휴대폰 배너(Web Push)에 고객 이름을 싣는다 · 도면 전달 취소도 배너로
- **키워드**: Web Push, push_sender, _build_payload, _order_customer_name, 고객 이름, 잠금화면, generic payload, DRAWING_TRANSFERRED, DRAWING_REVISION, DRAWING_TRANSFER_CANCELLED, MEASURE_SAME_DAY_ADDED, P1
- **결정**: ① 주문에 걸린 알림의 배너는 고객 이름(최대 20자)과 주문번호를 싣는다 — 도면 도착 "도면 도착 · {고객}" / "주문 #N ({고객}) 도면이 준비됐어요", 수정 요청 "도면 수정 요청 · {고객}", 전달 취소 "도면 전달 취소 · {고객}", 당일 실측은 제목 그대로 본문 "{고객} 실측이 오늘 긴급 추가됐어요", 그 밖의 주문 유형은 일반 제목 뒤 " · {고객}" + 본문 앞 "주문 #N ({고객})". 이름은 워커가 알림 1건당 주문을 한 번 읽어 얻는다(structured_data 고객 이름 → 없으면 customer_name 칸). 알림 row 의 title/message(주소·사유·메모)는 계속 싣지 않는다. 주문이 없거나 이름을 못 찾으면 예전 일반 문구, 워커 건강 알림은 그대로. ② `DRAWING_TRANSFER_CANCELLED` 를 P1 push 유형에 넣는다.
- **이유**: 사용자 요청(2026-09-30) — 영업이 휴대폰·태블릿 배너만 보고 어느 주문(고객)의 도면인지 알 수 없었다("도면 알림 / 확인이 필요한 새 알림이 있습니다"). 잠금화면에 고객 이름이 보이는 것은 사용자가 감수했다. Phase 3C 이래의 "push payload 는 generic(고객명·주문번호 금지)" 규칙을 이 범위(고객 이름·주문번호)만큼 대체한다.
- **영향**: `foms/services/notifications/push_sender.py`, `foms/services/notifications/escalation.py`(설명), tests `test_push_sender.py`·`test_push_badge_ttl.py`·`test_measure_same_day_card_link.py`. `static/sw.js` 는 title/body 를 그대로 보여 주므로 변경 없음.

### [2026-09-30] 도면 작업실 진행 막대 — 전체는 열린 일만 · 누적 완료는 따로 · 저장만 해도 작업중 · 마법사 저장이 담당 자동 지정
- **키워드**: 도면 작업실, pipeline, 대기중, 작업중, 확정대기, 누적 완료, _workbench_bucket, count_confirmed_drawing_orders, 담당자 자동 지정, drawing_assignee_write, WIZARD_AUTO
- **결정**: ① 전체 = 대기중+작업중+수정요청+확정대기(토글·검색과 무관), 완료는 떨어진 "누적 완료" 칸(최상위 drawing_status 우선). 기본 목록에서 완료 주문은 빠진다(토글·완료 칸·검색 때만). ② 한 판정 함수 `_workbench_bucket` 이 칸 숫자·칸 클릭 목록·행 이름표를 함께 정한다 — 담당자 id 가 있거나 마법사 저장 작업(pending 또는 objects 있는 시트)이 있으면 작업중, 모르는 상태값은 대기중. ③ 도면 담당이 없는 주문을 도면팀 활성 사용자가 마법사로 저장(PUT·시트 PNG)하면 같은 잠금 쓰기 안에서 그 사람을 담당으로 넣는다(이력 "도면 담당자 자동 지정: 이름 (마법사 저장)", OrderEvent change_method WIZARD_AUTO, 알림 없음 — 수동 지정과 같음). 도면팀 아닌 관리자는 넣지 않는다.
- **이유**: 운영 측정(읽기 전용) — 칸 합 122 대 전체 84(완료가 전 단계 누적이라 다른 모집단), 저장만 한 주문(5361)이 대기중. 사용자 결정 2026-09-30.
- **영향**: `foms/web/drawing/workbench.py`, `foms/services/drawing_workbench_read_model.py`, `foms/services/orders/drawing_assignee_write.py`(새), `foms/api/drawing/erp_orders_draftsman.py`·`wizard.py`, `templates/drawing/partials/workbench_dashboard_body.html`·`workbench_dashboard_styles.html`.

### [2026-09-30] 도면 마법사 부가 쓰기 3곳도 행 잠금 + 버전 +1 · 옛 파일 삭제는 공통 판정
- **키워드**: 도면 마법사, wizard, sheet-png, pending delete, version-snapshot, lock_order_row, execute_single_order_write, mutation_version, drawing_key_safety, split_deletable_keys, lost update
- **결정**: 시트 PNG 대기 등록·대기 삭제·버전 스냅샷 라우트는 첫 조회를 `lock_order_row` 로 잠그고(시트 PNG 는 업로드를 잠금 밖에서 한 뒤 잠근다), 쓰기는 `execute_single_order_write`(정책 `DRAWING_WIZARD_SHEET_PNG`·`DRAWING_WIZARD_PENDING_DELETE`·`DRAWING_WIZARD_SNAPSHOT`)로 버전을 1 올린다. 시트 재저장의 옛 대기 파일과 30개 넘는 옛 스냅샷 파일은 커밋 뒤 `split_deletable_keys(scope='drawing')` 가 지워도 된다고 한 것만 지운다.
- **이유**: 세 곳이 잠금 없이 읽은 옛 dict 를 통째로 되써서 그 사이 커밋된 수정요청·전달을 지웠다(PG 두 세션 음성 대조로 세 곳 모두 재현). 도면 결함 2차 설계서 §10-14(재저장이 전달된 현재 도면 파일을 지울 수 있음)도 함께 닫는다. 2차에서 승인한 2a-1② 패턴의 연장.
- **영향**: `foms/api/drawing/wizard.py`, tests `test_drawing_route_version_bump.py`·`test_drawing_wizard_sheet_png_key_safety.py`(새)·`tests/postgres/test_drawing_wizard_writes_row_lock_pg.py`(새), 인벤토리 3종.

### [2026-09-30] 도면 수정 요청은 출처로 나누지 않는다 · 주문 변경 이력은 도면 쪽만 본다
- **키워드**: 도면, 수정 요청, rev_sales, rev_customer, rev_post, source, received_via, 내 의견, 고객 요청, ERP_ORDER_CHANGED, 주문 변경, can_ack_order_change
- **결정**: ① 수정 요청 버튼·시트·요청 고치기에서 "누구 말인가요(고객 요청/내 의견)"와 "어떻게 받았나요"를 없애고 라벨은 모두 "수정 요청". 새 화면은 `source`·`received_via` 를 보내지 않는다(API 는 옛 호환으로 계속 받는다, 옛 기록의 "고객 요청 · N차" 표시는 남긴다). 지난 회차 요약은 "수정요청 N건" 하나. ② 도면 작업실의 주문 변경 이력(모바일 분홍 말풍선·상태 줄, PC 변경 이력 카드·타임라인 항목·JSON 내려받기)은 도면 작업 참여자 + 관리자(`can_ack_order_change`)만 본다 — 영업 아이디에는 그리지 않는다.
- **이유**: 사용자 결정(2026-09-30) — 출처 구분은 쓰는 사람에게 짐이었고, 주문 변경은 영업이 스스로 바꾼 것이라 도면 화면에서 다시 볼 까닭이 없다. 2026-09-29 T2 의 "영업은 읽기 전용으로 본다"를 대체한다.
- **영향**: `foms/services/orders/drawing_customer_send_bar.py`·`drawing_customer_send_view.py`, `foms/web/drawing/workbench.py`, `templates/drawing/partials/workbench_detail_body.html`·`workbench_mobile_handoff.html`·`workbench_customer_send_modals.html`, `static/js/foms/drawing-customer-ok.js`·`drawing-revision-edit.js`(핀 20260930b).

### [2026-09-30] 도면 탭에서 고객에게 바로 보낸다 — 보내기는 언제나, 확정은 고객 OK 뒤
- **키워드**: 도면, 고객 보내기, customer_send, drawing_round_info, 회차, share_doc_label, FOMS_SHARE_ROUND_DOC_LABEL, round_at, pair_ids, to_phone, request-revision/edit, 고객 요청 출처
- **결정**: 도면 작업실(PC 결정 바·모바일 도면 방)에서 기존 공유 API(create·send-alimtalk·send-sms·revoke)로 확정 전에도 고객에게 보낸다. 버튼 목록은 서버가 한 번 판정(`customer_send.bar`)하고 PC·모바일이 같은 목록을 그린다. 회차 = 1 + 마지막 전달 앞 수정요청 수(요청 없는 추가 전달은 같은 회차). 발송 이벤트에 발송 순간 회차 표지(round_at·round)와 짝 링크(pair_ids)를 싣고, 발송 전 단계 실패 링크는 곧바로 회수한다. 내 폰 문자·복사는 '보냄'이 아니라 '링크를 만들었어요'. 수정요청에 출처(고객/영업)·받은 경로를 선택 필드로 남기고, 도면팀 반영 체크 전에는 영업이 요청을 고칠 수 있다(`POST /api/orders/<id>/request-revision/edit`). 고객 OK = 수령 확정 + (권한 있으면) 고객 컨펌 승인을 차례로(2a-2 게이트 그대로). 이번 발송만 다른 번호(`to_phone`, 원문 저장 안 함)와 주문 번호 저장(인라인 필드 — 첫 조회 행 잠금). 보낸 회차의 전달 취소는 경고만 하고 영업에게 먼저 알리기(긴급 호출)를 권한다. 도면팀 PC 에도 긴급 호출 창. 고객 링크 제목은 2차부터 'N차 도면 확인'. 알림톡 #{문서종류} 회차 이름은 `FOMS_SHARE_ROUND_DOC_LABEL`(기본 꺼짐) — 운영 테스트 발송 1회 확인 뒤 켠다.
- **이유**: 영업이 도면 확정 뒤 고객에게 보내려면 ERP 주문 화면으로 옮겨 가야 했다. 목업 v4 와 호환 점검표 C1~C21(사용자 확인).
- **영향**: `foms/services/orders/drawing_customer_send*.py`·`drawing_revision_source.py`·`drawing_revision_edit.py`(새), `foms/api/share.py`, `foms/api/drawing/erp_orders_revision.py`, `foms/web/drawing/workbench.py`, `templates/drawing/partials/workbench_detail_body.html`·`workbench_mobile_handoff.html`, `static/js/foms/drawing-customer-send.js`·`drawing-customer-ok.js`(새), `templates/orders/share_view.html`·`share_bundle_view.html`. 설계서 `docs/specs/2026-09-29-drawing-tab-send-to-customer_SPEC.md`.

### [2026-09-29] 도면이 수령 확정된 최신본이 아니면 고객컨펌 → 생산으로 넘기지 않는다
- **키워드**: 도면, C21, M3, M16, confirm_drawing_gate, effective_drawing_status, COMMAND_REQUIRED, DRAWING_STATUS, 제작 시작, 수정 제작, 생산 배지, 강제 변경
- **결정**: 생산으로 넘어가는 조건은 허용 목록(`drawing_status == CONFIRMED`, 한글 단계값 '고객컨펌' 도 같게 본다). 고객 컨펌 승인·재전이·전이 엔진(CUSTOMER_CONFIRM·PRODUCTION_START) 모두 같은 술어를 잠금 아래에서 본다. 일반 상태 쓰기(단건·일괄·상태 칸)로 도면→고객컨펌·고객컨펌→생산을 넘기는 것은 막는다(409 COMMAND_REQUIRED, 사용자 결정 Q1). 생산 대기의 [제작 시작]과 제작완료의 [수정 제작]은 도면이 RETURNED·TRANSFERRED 면 막고(409 DRAWING_STATUS, Q2·추가 결정), 생산 보드·모바일 생산 카드에 '도면 수정 중' 배지를 단다. 관리자(ADMIN)는 사유를 적고 뚫으며 그 순간의 도면 상태를 기록한다. 팀장(MANAGER)의 단계 강제 변경은 허용하되 경고하고 도면 상태를 기록한다(Q5). 수정요청은 고객확인(blueprint.customer_confirmed)을 무효로 하고 그 요청을 취소하면 되살린다(M16). 도면 상태는 `effective_drawing_status` 한 함수로 읽는다(최상위 우선, 중첩은 폴백).
- **이유**: 수정요청 중(RETURNED)에도 고객컨펌 승인·제작 시작이 통과해 옛 도면으로 생산될 수 있었다(C21). 운영 측정 ②(2026-09-29): 지금 고객컨펌·생산 단계 주문 0건이라 반영 즉시 막히는 주문은 없다.
- **영향**: `foms/services/orders/confirm_drawing_gate.py`(새), `drawing_gate_followups.py`(새), `foms/api/quest.py`, `foms/api/production/orders.py`, `foms/api/orders/status.py`·`field_update.py`, `foms/services/orders/order_transition_service.py`·`stage_override.py`·`admin_override.py`·`quest_approve_cta.py`, 생산 보드·주문 대시보드·모바일·태블릿 템플릿. 설계서 `docs/specs/2026-09-29-drawing-defects-batch2_SPEC.md` §4.2.

### [2026-09-29] 도면 파일을 지우는 길은 "지워도 되는 키" 판정 하나를 거친다 — 수정요청 취소는 파일을 지우지 않는다
- **키워드**: 도면, M5, M2, M7, drawing_key_safety, drawing_revision_files, INVALID_REVISION_FILE, REVISION_CANCELLED, DRAWING_IN_USE, file_retained, ATTACHMENT_PURGE_GRACE
- **결정**: 수정요청 files 는 이 주문 `drawing_gateway/` 정본 key 만 받고 그 밖은 400 INVALID_REVISION_FILE(files 없으면 빈 목록 200, 상한 20). 전달 취소 회수·첨부 삭제·STORAGE_DELETE 핸들러는 `drawing_key_safety` 로 자기 주문 서버 폴더이면서 도면 기록·마법사·도면 이미지 현재값·살아 있는 첨부 행이 쓰지 않는 key 만 지운다. 전달 취소 회수 파일은 7일 뒤 지우고 그때 다시 확인한다. 수정요청 취소는 `REVISION_CANCELLED`(원래 요청·취소자·이유)로 남기고 참고사진을 지우지 않는다(Q3 추천안: 도면팀 반영 중에도 취소 허용). 첨부 탭에서 지금 전달된 도면은 삭제 409 DRAWING_IN_USE, 교체된 옛 도면은 행만 휴지통·파일 보존(file_retained)이고 복구 API 가 저장소를 확인해 되살린다. 화면은 저장된 파일 URL 을 믿지 않고 key 로 다시 만든다. 도면 라우트 7개와 주문 변경 확인은 첫 조회를 행 잠금(`lock_order_row`)으로 하고 쓰기는 `execute_single_order_write`(mutation_version +1)로 한다.
- **이유**: 클라이언트가 보낸 key 로 남의 주문 파일을 지울 수 있었고(M5), 수정요청 취소가 기록과 참고사진을 지웠으며(M2), 전달 취소가 아직 쓰는 파일을 지웠다(M7). 동시에 누르면 한쪽 쓰기가 사라졌다. 운영 측정 ②: 저장된 도면 파일 key 중 남의 주문 경로 0건.
- **영향**: `foms/services/orders/drawing_key_safety.py`(새), `drawing_revision_files.py`(새), `foms/services/orders/revision.py`, `foms/api/drawing/erp_orders_revision.py`·`erp_orders_drawing.py`·`erp_orders_draftsman.py`·`wizard.py`, `foms/api/files/order_routes.py`, `foms/services/storage_delete_handler.py`, `foms/services/files/purge_policy.py`.

### [2026-09-29] 도면 분류 업로드는 서버가 `orders/<id>/drawing/` 에 둔다 · 내부 첨부 탭만 교체된 옛 도면을 '교체됨'으로 보인다
- **키워드**: 도면, M10, M14-a, R3, R4, R1, include_superseded, can_transfer_drawing, triage_orphan_drawing_uploads
- **결정**: category=drawing 업로드(multipart·direct)는 서버가 `orders/<id>/drawing/` 폴더로 저장해 전달에서 빠지지 않는다. 전달 버튼 권한은 서버와 같은 술어 하나(`can_transfer_drawing`). 첨부 개수는 교체된 옛 도면을 빼고 센다. ERP 내부 첨부 탭은 목록 API `include_superseded` 로 옛 도면을 '교체됨' 배지로 흐리게 보이고, 고객 링크·생산·시공은 계속 숨긴다. 전달 못 된 고아 업로드 정리는 `tools/ops/triage_orphan_drawing_uploads.py`(dry-run 기본, 적용은 고른 행만·파일 보존·별도 승인).
- **이유**: 작업실·ERP 전달 창에서 직접 올린 도면이 `attachments/` 로 가 전달 필터에 걸려 400 이 났다(M10, 8~9월 고아 53개). 담당 아닌 도면팀에게 전달 버튼이 켜졌다(M14-a).
- **영향**: `foms/api/files/direct_upload.py`·`order_routes.py`, `foms/web/drawing/workbench.py`, `static/js/orders/dashboard/erp-dashboard-attachments.js`·`erp-dashboard-core.js`, `static/js/orders/erp-order-shared.js`.

### [2026-09-29] 주문 폼 전체 저장은 도면 축·도면 배정·퀘스트·고객확인을 바꾸지 못한다
- **키워드**: 도면, structured PUT, lock_server_owned_keys, SERVER_LOCKED_KEYS, drawing_status, drawing_current_files, drawing_assignee_user_ids, quests, blueprint, M1
- **결정**: `PUT /api/orders/<id>/structured` 는 도면 축(`drawing`·`drawing_status`·`drawing_current_files`·`drawing_transfer_history` 등)·`drawing_wizard`·`quests`·`blueprint`·`assignments.drawing_assignee_user_ids`(+옛 `drawing_assignees`)를 클라이언트가 무엇을 보내든 저장 순간의 서버값으로 고정한다(서버에 없으면 버린다). 폼 JS 는 이 키들을 PUT 에 싣지 않고 화면 사본에서만 유지한다. 관리자 예외는 없다.
- **이유**: 폼은 연 순간의 스냅샷을 되실어 보내고 도면 API 는 버전을 올리지 않아, 폼을 연 뒤 들어온 수정요청·재전달·담당 변경을 저장 한 번이 되돌렸다. 1차(확정 때 재계산 제거) 뒤로는 되돌려진 현재 도면이 그대로 확정본·고객 링크가 된다. 운영 측정 ①(2026-09-29): 1차 배포 뒤 실제 피해 0건.
- **영향**: `foms/services/orders/structured_form_projection.py`, `foms/api/erp_orders_structured.py`(`_force_preserve_drawing_transfer_history` 삭제), `static/js/orders/erp-order-shared.js`. 설계서 `docs/specs/2026-09-29-drawing-defects-batch2_SPEC.md` §4.1.

### [2026-09-29] 도면 수령 확정은 파일을 지우지 않는다 — 교체된 옛 도면은 화면에서만 뺀다
- **키워드**: 도면, 수령확정, drawing_confirm_cleanup, superseded_drawing_keys, R2, 파일삭제, C8, C8-X
- **결정**: 수령 확정은 `drawing_current_files` 와 `CONFIRM_RECEIPT.files` 만 정한다. 스토리지·`OrderAttachment` 삭제는 없다. 이력으로 현재본을 다시 계산하지 않는다(전달 API 가 계산해 둔 `drawing_current_files` 를 그대로 쓴다). 교체된 옛 도면(TRANSFER·CONFIRM_RECEIPT 에 올랐지만 현재본에 없는 key)은 고객 링크·목록 API·생산/시공/출고 미리보기·발주 PUSH 에서 뺀다.
- **이유**: 수정요청 참고사진·첨부 탭 업로드가 R2 에서 삭제됐고(C8, 운영 2장 손실), 재계산이 전달 API 와 다르게 풀려 옛 도면을 되살렸다(C8-X). 근거 원장 `docs/plans/2026-09-29-drawing-defects-verification-ledger.md`.
- **영향**: `foms/services/drawing_confirm_cleanup.py`, `foms/api/share.py`, `foms/api/files/order_routes.py`, `foms/api/channel/channel_integration.py`, `foms/services/construction_dashboard_display.py`, `foms/services/erp_mobile_order_display.py`.
- **대체**: `docs/evolution/EVOLUTION_DECISIONS.md` [2026-02-27] 도면 파일 생명주기.

### [2026-09-29] psycopg2 를 저장소에서 뺀다 (psycopg3 전환 단계 3)
- **키워드**: psycopg2, psycopg2-binary, psycopg, dict_row, Jsonb, ensure_schema, data_doctor, bulk_complete_past_construction, pg_error_code
- **결정**: psycopg2 를 직접 쓰던 곳을 모두 psycopg 로 옮기고 `requirements.txt` 에서 `psycopg2-binary` 를 뺀다. 도구는 `RealDictCursor` → `row_factory=dict_row`, `extras.Json` → `Jsonb`(대상 컬럼은 모두 JSONB), 연결은 `ClientCursor`(도구 SQL 이 psycopg2 바인딩 기준). `ensure_schema.py`(predeploy)·일회성 `scripts/migrations/` 는 `db_url_resolver` 정본 함수를 쓴다. `pg_error_code` 의 `pgcode` 분기는 죽은 코드라 삭제(`sqlstate` 만).
- **이유**: 단계 2 로 앱·SIDEFX·cron·alembic 은 이미 psycopg 다. 남은 psycopg2 는 되돌리기용이었는데, 두 드라이버를 같이 두면 SQLAlchemy 2.0 의 `postgresql://` 기본값(psycopg2)이 다시 조용히 쓰일 길이 남는다.
- **영향**: `tools/ops/{ensure_schema,data_doctor,bulk_complete_past_construction,bulk_complete_past_construction_core,naver_return_watch}.py`, `scripts/migrations/` 7개, `foms/services/db_url_resolver.py`, 테스트 4곳. 계약 `test_psycopg2_is_gone_from_code_tests_and_requirements`(tests 포함 전 저장소, 음성 대조). PG 레인이 드라이버 차이 1건을 잡았다: psycopg2 는 튜플을 `IN (a, b)` 로 풀었지만 psycopg 는 따옴표 문자열 하나로 보내 `IN %(x)s` 가 문법 오류 → 리스트 + `= ANY(%(x)s)`/`<> ALL(%(x)s)`, 계약 `test_no_tuple_placeholder_after_in`. 되돌리기 = 단계 2 커밋 이전으로(드라이버 상수만으로는 안 됨 — psycopg2 재설치 필요).

### [2026-09-29] PostgreSQL 드라이버를 psycopg(3) + ClientCursor 로 바꾸고 psycogreen 을 뺀다 (psycopg3 전환 단계 2)
- **키워드**: psycopg, psycopg3, psycopg2, psycogreen, ClientCursor, gevent, wait_c, PG_SQLALCHEMY_DRIVER, postgres_dbapi_connect
- **결정**: `PG_SQLALCHEMY_DRIVER = "psycopg"`, 원시 연결은 `psycopg.connect(..., cursor_factory=ClientCursor)`(psycopg2 와 같은 클라이언트 쪽 바인딩, 준비문 없음). `app.py` 의 psycogreen 블록과 `requirements.txt` 의 psycogreen 삭제. psycopg2-binary 는 직접 쓰는 운영 도구(단계 3)와 되돌리기용으로 남긴다.
- **이유**: psycogreen 은 2020-02-22 이후 새 판이 없고 psycopg2 에만 걸린다. psycopg 3.1.14+ 는 gevent 패치를 스스로 감지한다 — 단 import 시점에 대기 함수를 고르므로(`psycopg/waiting.py`) 패치보다 늦게 import 해야 한다(`app.py` 첫 블록 계약). 서버 쪽 바인딩은 `text()` 900여 곳의 차이를 SQLite 테스트가 못 잡아서 열지 않는다.
- **첫 PG 레인에서 드러난 드라이버 차이 2건(근본 수정)**: ① URL 로 만든 엔진(SIDEFX·cron·alembic·도구·레인)은 creator 를 안 거쳐 서버 쪽 바인딩이었다 → `db_url_resolver` 의 `Engine` `connect` 이벤트가 모든 psycopg 연결에 `ClientCursor` 를 건다(`tests/postgres/test_psycopg_client_binding_pg.py`, 음성 대조 `AmbiguousParameter`). ② 마이그레이션 7개의 `execute(text("COMMIT"))` 뒤 CONCURRENTLY DDL 은 psycopg2 가 트랜잭션 상태를 추적하지 않아서만 통했다 → `op.get_context().autocommit_block()` 으로(계약: 마이그레이션에 문자열 COMMIT 금지).
- **영향**: `foms/services/db_url_resolver.py`, `app.py`, `requirements.txt`, `migrations/versions/` 7개. 계약 `tests/domains/test_pg_driver_single_source.py`(psycogreen 부재·ClientCursor), `tests/contracts/runtime/test_gevent_patch_runs_first.py`, PG 레인 `tests/postgres/test_gevent_db_cooperation_pg.py`. 되돌리기 = 상수 `"psycopg2"` + `postgres_dbapi_connect` 의 psycopg2 분기 + psycogreen 복원.

### [2026-09-28] PostgreSQL 드라이버 이름은 `db_url_resolver` 한 곳에서만 정한다 (psycopg3 전환 단계 1)
- **키워드**: psycopg2, psycopg3, psycopg, driver, sqlalchemy_url, PG_SQLALCHEMY_DRIVER, postgres_dbapi_connect, pg_error_code, pgcode, sqlstate, psycogreen, alembic, sidefx, cron
- **결정**: 모든 SQLAlchemy 엔진은 `foms.services.db_url_resolver.sqlalchemy_url()` 로 `postgresql+<PG_SQLALCHEMY_DRIVER>` 를 명시하고, 원시 연결은 `postgres_dbapi_connect()`, 오류 코드는 `pg_error_code()` 로만 읽는다. 지금 값은 `psycopg2` 그대로다(동작 변화 0). 계획 `docs/plans/2026-09-28-psycopg3-migration-plan.md`.
- **이유**: 드라이버를 적지 않은 `postgresql://` 는 SQLAlchemy 2.0 에선 psycopg2, 2.1 에선 psycopg 로 열린다. SIDEFX·cron 3개·alembic 이 이 주소를 썼기 때문에 psycopg2 를 빼거나 SQLAlchemy 를 올리는 순간 조용히 멈추거나 드라이버가 바뀌었다. psycopg3 오류에는 `pgcode` 가 없다(`sqlstate` 만).
- **영향**: `db.py`·`wdcalculator_db.py`·`foms/services/audit_writer.py`·`foms/services/sidefx_worker.py`·`migrations/env.py`·`alembic.ini`·`tools/cron/cleanup_order_drafts.py`·`tools/ops/purge_*.py` 3개·운영 도구 8개, `foms/services/app_init.py`·`db_indexes.py`(잠금 대기 판정), PG 레인 픽스처. 계약 `tests/domains/test_pg_driver_single_source.py`. 범위 밖: `scripts/migrations/`, psycopg2 직접 사용 도구(단계 3).

### [2026-09-28] 언어는 유지하고 Flask 3.1·Werkzeug 3.1 로 올린다 — 비밀번호 해시 방식은 한 곳에서 명시
- **키워드**: flask3, werkzeug3, stack, language-migration, pbkdf2, scrypt, hash_password, max_form_memory_size, urlencoded
- **결정**: 언어·프레임워크 이전(TS·Go·Java·C#·FastAPI·Django·SPA)은 하지 않고 백엔드는 같은 언어 현대화(Flask 3.1.3·Werkzeug 3.1.9·Jinja2 3.1.6)로 간다(판정 보고서 `docs/plans/2026-09-28-foms-language-migration-assessment-report.md`). 비밀번호 해시는 `foms.services.security.password_policy.hash_password` 한 곳이 `pbkdf2:sha256` 60만 회를 명시한다(사용자 결정: 지금과 같게 — Werkzeug 3 기본 scrypt 불채택). Werkzeug 3 가 뺀 urlencoded 폼 1 MiB 메모리 한도는 `FomsRequest` 가 직접 건다.
- **이유**: fix 표본 80건 중 다른 언어로만 막혔을 결함 0건, 사고 15건 중 0건. Flask 2.3·Werkzeug 2.x 는 24개월 내내 보안 패치 창 밖이고 FOMS 폼 한도에 걸린 CVE-2024-49767 이 있다. Werkzeug 3 는 method 를 비우면 scrypt 로 바뀌어 운영 저장 방식이 조용히 달라지므로 방식 명시가 필요했다.
- **영향**: `requirements.txt`, `foms/services/security/password_policy.py`, 해시 호출 7곳(`naver_commerce/accounts.py`·`scripts/ops/db_admin.py`·`scripts/ops/railway_reset_admin.py`·`tools/ops/bootstrap_admin.py`), `foms/platform/request_limits.py`, `tests/conftest.py`(scrypt 기본값 차단·SSOT 반복수 완화), `tests/domains/test_password_kdf_contract.py`(방식 표류 봉인). `app.py:20-36` 옛 해시 호환 패치는 운영 해시 분포 확인 전까지 유지.

### [2026-09-23] REV-00 잠금 조회 전에 identity map 의 clean Order 를 비운다
- **키워드**: revision, execute_order_mutation, lost update, identity map, FOR UPDATE, populate_existing, measurement_visits
- **결정**: `foms/services/orders/revision.py` `execute_order_mutation` 이 `SELECT … FOR UPDATE` 직전에 `_expire_clean_cached_orders` 로 대상 id 의 **변경 없는(clean)** Order 만 expire 한다. dirty 객체는 건드리지 않는다. `populate_existing` 은 쓰지 않는다.
- **이유**: 핸들러가 잠금 전에 같은 주문을 읽어 두면(예: 사전 no-op 판정) FOR UPDATE 조회가 identity map 의 그 낡은 객체를 값 갱신 없이 돌려준다. 그러면 mutation 이 낡은 `structured_data` 를 deepcopy 해 통째로 되써서 그 사이 다른 요청의 JSONB 변경이 사라지고(lost update), If-Match 도 낡은 `mutation_version` 과 비교한다. 새 실측 방문 체크 API(`foms/api/orders/measurement_visit.py`) 리뷰에서 재현됐다. `populate_existing` 은 autoflush=False 세션에서 호출자가 이미 고친 dirty 값까지 덮어써 다른 호출부를 깨므로 기각.
- **영향**: `foms/services/orders/revision.py`, `foms/api/orders/measurement_visit.py`, 회귀 테스트 `tests/domains/test_measurement_visit_api.py::test_stale_identity_map_does_not_lose_other_structured_data_write`. 모든 `execute_order_mutation` 호출부에 적용(expire 된 객체는 잠금 조회 결과로 다시 채워져 추가 쿼리 없음).

### [2026-09-22] pre_push_smoke 게이트에서 타깃 목록을 없앤다
- **키워드**: pre-push, smoke, gate, pytest, xdist, ci-red, 인벤토리, concurrency
- **결정**: 기본 게이트는 손으로 고른 타깃 배열 대신 전체 스위트를 `-n auto --dist loadfile` 로 돌린다(`tests/harness` 만 제외, `-Full` 에서 포함). `tests/visual` 도 목록 없이 통째로 돌리고, 브라우저 픽스처 테스트는 `tests/visual/conftest.py` 의 `pytest_collection_modifyitems` 가 skip 으로 떨어뜨린다. 인벤토리 생성물은 `tools/harness/refresh_inventories.py` 가 먼저 재생성하되 `lineno` 만 밀린 변화는 되돌린다. `ci.yml`·`harness-ci.yml`·`postgres-lane.yml` 에 `concurrency` + `cancel-in-progress` 를 둔다.
- **이유**: 2026-09-22 계측에서 최근 CI red 20건이 **전부** 타깃 배열 밖 파일이었다(핀·캐시체인·레지스트리·인벤토리 계약). 게이트가 느려서가 아니라 목록이 좁아서 못 잡았다. 12코어 기준 33타깃 직렬 130초(379 테스트) 대신 전체 10,204 테스트를 104초에 본다 — 더 빠르면서 27배를 본다. 손으로 유지하는 목록은 낡는다는 것이 이 저장소의 반복 실패 양식이다(CI-VISUAL-01 등재 목록 red 2주 반, as_timeline 호출부 명단 4커밋 연속 red, CI-PROMOTE-01 base 필터로 운영 사고 3건). 인벤토리를 무조건 재생성하면 깨끗한 트리에서도 lineno 때문에 3파일 68줄이 바뀌어 공유 워킹트리에 충돌을 만들고, `--check` 는 lineno 까지 보므로 초록 트리에서 exit 1 을 내 게이트로 쓸 수 없다.
- **영향**: `scripts/ops/pre_push_smoke.ps1`, `tools/harness/refresh_inventories.py`, `tests/visual/conftest.py`, `.github/workflows/ci.yml`, `.github/workflows/harness-ci.yml`, `.github/workflows/postgres-lane.yml`, `docs/guides/PRE_PUSH_SMOKE.md`, `AGENTS.md`

### [2026-09-11] NVCLAIM-PARTIAL-01 — 네이버 취소·반품 부분 선택, 표식 기반 집 잠금 완화
- **키워드**: naver, claim, cancel, return, partial, product_order_ids, cancel_scope, household-lock, bulk-dispatch, FAQ-3880
- **결정**: ① 부분 선택은 취소·반품 둘 다 ② 거부·승인 부분 선택은 범위 밖 ③ 본품 선택 시 남은 추가구성은 서버(`plan_claim_scope`)가 자동 동반 + 재검사(빠지면 0건 전송) ④ 취소 축에도 FAQ 3880 범위 규격(`addon_return_gap`) ⑤ 부분 취소 뒤 남은 라인은 발주확인·발송 허용 — 성공 표식 `fulfillment.cancel_scope ∈ {partial, household}`, partial 행만 대상에서 빼고 household·옛 키 없음 표식과 취소 실패 잔존(`last_error_action == "cancel"`)은 집 전체 차단 유지 ⑥ 재결제·추가결제 집 허용 ⑦ 수량 일부 취소 범위 밖(호출자 `quantity` 금지 계약) ⑧ 취소 버튼은 형제 클레임으로 집을 잠그지 않는다(`can_cancel` 은 `household_claimed` 를 안 보고 `cancel_sendable_count`·서버 `_claim_guard(scope=todo)` 가 라인 단위로 거른다) ⑨ 벌크 발송 pre-check(`bulk_dispatch._blocking_reason`)도 `_cancel_guard` 거울. `product_order_ids` 의미 3종은 전 계층 동일: None=집 전체 / []=400·FulfillmentError / [id…]=그 라인만. 게이트 `FOMS_NAVER_PARTIAL_CLAIM_ENABLED`+`_COHORT`.
- **이유**: 운영 #2354 — 본품·추가구성 4건 집에서 1건만 취소해야 했는데 화면·서비스가 집 단위라 못 했고, 부분 취소 뒤 남은 3건의 발송이 옛 `canceled_at` 표식에 집 전체로 막혔다. 형제의 `CANCEL_DONE` 이 pane 을 열었는지에 따라 버튼이 달라지는 것(M-4)은 화면의 거짓말이다. 클레임은 불가역이라 서버가 범위를 재검사하고 하나라도 어긋나면 0건 전송한다.
- **영향**: `foms/services/integrations/naver_commerce/{fulfillment,bulk_dispatch,queue}.py`, `foms/services/jobs/tasks.py`, `foms/services/feature_flags.py`, `foms/web/admin/naver_ingest.py`, `templates/admin/partials/naver_workbench_pane.html`, `static/js/admin/naver-workbench.js`, `static/css/admin/naver-workbench.css`, `tests/services/integrations/test_naver_partial_claim*.py`(50), 핀 `?v=20260911a`. 정본 `docs/specs/2026-09-11-naver-partial-claim_SPEC.md` §11·§11-1, 브리프 `docs/plans/2026-09-11-naver-partial-claim-brief.md`.

### [2026-09-10] 하네스 ablation v2 — 걷어낼 것은 복제·리마인더·절차, 남길 것은 1줄 사실과 코드 가드
- **키워드**: harness, ablation, claude-md, agents-md, hooks, guard-policy, memory, superpowers, drift-guard, heredoc
- **결정**: 정적 감사(274행 판정) + 헤드리스 실험(Fable 5.1 12회, Opus 5 4회)로 상시 로드 텍스트를 재구성했다. 프로젝트 CLAUDE.md 108→35줄(정책 본체는 AGENTS.md, 원자 사실은 두 파일에 자구 동일 + 가드), 전역 CLAUDE.md 42→5줄, MEMORY.md 159→54줄(154건 전수 판정, DELETE 108), MEMORY-GATE·동시편집 경고 훅 해제(ctx_gate 는 타 세션이 같은 날 실제 창 점유 판정으로 재작성해 유지, 2주 재관측), superpowers off(16회 실행에서 Skill 호출 0), gstack 57→9종. 가드 인프라 결함 5종(테스트 로그 오염 55%·캡 300·`/c/tmp` 오탐·heredoc 본문 판정·라벨)을 고쳐 2주 뒤 실효 재판정이 가능하게 했고, 텍스트가 못 막던 셋(인라인 스타일 76행·`git add -f`·승격 PR 범위)을 코드로 옮겼다. orca·caveman 은 사용자 결정으로 유지.
- **이유**: 실험에서 세 팔(현행/최소/무규칙)의 결과 품질이 같았다 — 텍스트 규칙은 품질을 만들지 않는다. 무규칙 팔은 관례를 매번 재발견해 턴 +31%·시간 +35% 였으므로 사실은 저장소 문서(AGENTS.md)와 1줄 포인터로 남긴다. 상시 텍스트의 진짜 비용은 토큰이 아니라 복제(RESOLVE 61건)와 상충(6쌍)이었고, 되돌림은 드리프트 가드 테스트 12종이 막는다.
- **영향**: `CLAUDE.md`, `AGENTS.md`, `docs/guides/LONG_TASK_PROMPTS.md`, `.claude/settings.json`, `.claude/hooks/*`, `.cursor/hooks/*`, `tools/harness/{guard_policy,guard_log,hook_log_utils,promote_own_to_production}.py`, `tests/harness/*`, `~/.claude/{CLAUDE.md,settings.json,skills,projects/c--DEV-FOMS/memory}`(백업 `C:/tmp/*-20260910`). 정본: `docs/plans/2026-09-09-harness-ablation-v2-*.md`. 남은 것: §8 인벤토리 키 재정의(별도 `**B`), 전역 allow 정리, 파일 단위 세션 귀속, 2주 뒤 가드 재판정.

### [2026-09-07] 정정 — `ept_b8_staging_session_from_login.py` 는 삭제되지 않았고 perf-gate 의 라이브 의존이다
- **키워드**: harness, ablation, correction, ept-b8, perf-gate, staging, dead-code, decision-drift, 2027-02
- **결정**: 아래 [2026-08-03] 하네스 전면 ablation 항목이 `tools/harness/ept_b8_staging_session_from_login.py` 를 "참조 0건" DEAD 3종의 하나로 삭제했다고 적은 것은 **현행 저장소 상태와 어긋난다**. 그 파일은 **지금 존재하고**(`ls tools/harness | grep ept_b8` → `ept_b8_staging_session_from_login.py`), `.github/workflows/perf-gate.yml:44` 주석이 그 스크립트를 게이트 import 체인의 **라이브 의존**으로 명시한다("게이트 import 체인은 순수 stdlib(erp_navigation_contract) + requests(ept_b8 로그인, staging_perf_gate) 뿐이라 flask/앱 전체 설치가 불필요하다 → requests 만"). 이 항목은 그 모순을 **기록**하는 것이지 고치는 것이 아니다 — 워크플로도 스크립트도 건드리지 않고, [2026-08-03] 항목 본문도 당시 판정의 기록이므로 그대로 둔다.
- **이유**: 경과는 이미 다른 정본에 남아 있다 — `docs/AI_STATUS.md:101` 이 "ablation이 삭제한 perf-gate 라이브 의존 `ept_b8_staging_session_from_login.py`는 로컬 복원 커밋 `2819e0ae`(원격은 원래 보유 — push 시 empty cherry-pick 주의)" 라고 적는다. 즉 삭제 → 라이브 의존 발각 → 복원까지 끝났는데 **결정 원장만 옛 판정을 유지**하고 있었다. 이대로 두면 다음 ablation(2027-02)이 같은 "참조 0건" 을 근거로 같은 파일을 다시 지운다 — 같은 실패를 두 번 하는 자리다. 남는 교훈 둘: (1) [확인됨] 지금의 유일한 참조는 **워크플로 주석**이라 코드 심볼 grep 에는 안 걸린다. DEAD 판정은 `.yml` 주석까지 훑어야 성립한다. (2) [추정] 2026-08-03 의 "참조 0건" 이 그 주석을 지나쳤을 가능성이 크지만, 당시 무엇을 어떤 범위로 grep 했는지 적은 줄이 없어 단정하지 않는다(그 범위는 `미상(근거 없음)`).
- **영향**: 기록만. `tools/harness/ept_b8_staging_session_from_login.py`(무변경) · `.github/workflows/perf-gate.yml:44`(무변경) · 본 파일 [2026-08-03] 항목(무변경 — 이 항목이 정정을 얹는다) · `docs/plans/2026-09-06-foms-system-review-report.md:83`(R8, 정본 문서가 현행 코드와 어긋나는 축)

### [2026-09-02] 네이버 규격 감사 — 불가역 호출은 재시도하지 않고, 게이트는 endpoint 범례로만 잠근다
- **키워드**: naver, commerce-api, audit, retry, idempotency, cancel-reason, beforeClaim, sunset, approve
- **결정**: <가림> 사고(NVCLAIM-ORDER-01)를 **일반화된 실패 유형**으로 놓고 전 쓰기 경로를 감사했다 — *네이버 문서·FAQ 에만 있고 우리 코드에는 없는 규칙 + 위반이 불가역 + 실패 신호가 약함*(`failProductOrderInfos[].code` 가 사유 불문 `"9999"`, 공식 #1233). 13건 중 5건을 고쳤다. (1) **불가역 클레임 호출 재시도 금지** — `_request(retry=False)` 를 취소요청·취소승인·반품접수·반품승인·반품거부 5곳에. 문서가 "재호출 전 상태 재확인"을 요구하는데 우리는 다시 읽지 않으므로 맹목 재전송은 중복 클레임이고, **타임아웃은 "안 나갔다"가 아니다**. 401 토큰 재발급 1회는 요청이 서버에 닿지 않은 경우라 유지. (2) **`request_return(approve=True)` 의 승인 0건도 실패다** — "부분 실패는 실패다" 를 못 지킨 다섯 번째 자리였고, 독립 경로 `approve_return` 은 이미 예외를 올려 두 경로의 완료 판정이 갈려 있었다. 접수 실패와 승인 실패는 **다음 할 일이 달라** 사유 문장을 갈라 낸다. (3) **취소 사유 게이트를 endpoint 문서 범례 7종으로 좁혔다** — 상위집합이 #1170 의 **읽기 축** 귀책 표(18종)라 `WRONG_DELAYED_DELIVERY` 를 다시 넣어도 테스트가 초록이었다(막으라고 만든 사고를 통과시켰다). 읽기 표는 `READABLE_CLAIM_REASONS` 로 이름을 갈랐다. (4) **`beforeClaim` 안전장치** — 공지 #3608 이 2026-10-28 부터 `data[n].cancel/return/exchange` 를 우리가 쓰는 조회 API 응답에서 뺀다. 취소·반품은 우리가 신/구를 다 읽어 넘기지만 `beforeClaim` 은 **한 번도 안 읽었다**. 판정을 추정으로 바꾸지 않고 **읽는 그릇만** 늘렸고(`_claim_holders`), 얇은 투영에도 등재했다. (5) **`client.py` 도스트링 정정** — "취소 거부 API 는 존재하지 않는다"는 사실이 아니다(#2823: "발송 처리함으로서 취소 요청을 거부"). 없어서 안 하는 게 아니라 `_claim_guard` 가 막아서 안 하는 것이다.
- **이유**: 감사가 문서만으로 두 개를 풀었다 — **배치 배열 순서가 처리 순서다**(공식 #171: "각 주문건의 발송 처리를 순서대로 진행하게 됩니다 … 일부분은 실제 발송 처리가 진행될 수 있습니다") → `dispatch_call_order` 가 실제로 작동하고 동시에 배치가 절반만 적용될 수 있다는 것도 확인. **`RETURN_INDIVIDUAL` 선택이 옳다**(#2580, 2025-06-25 시행: `RETURN_DESIGNATED`/`RETURN_DELIVERY` 는 API 입력을 무시하고 상품정보 택배사가 자동 수거). **네이버에 질의할 창구는 없다**(사용자 확인) — 문서·FAQ·공식 Discussions 가 전부이므로, 답이 없는 자리는 추정 대신 **안전측 기본값 + 계약 테스트**로 닫는다. F3 는 운영 실측으로 반증됐다(2026-09-02, 표본 1 — 구매자 귀책 사유로 접수해도 `holdbackStatus` 가 비었다). **F2 는 닫았다**: 순서 규격(#1321) 위에 **범위 규격**(판매자센터 FAQ 3880 — 본상품을 반품하려면 그 추가구성 상품을 모두 접수)을 얹어, 빠진 추가구성상품이 있으면 **한 건도 보내지 않는다**(`addon_return_gap`). 네이버에 맡기면 안 되는 이유는 거절이 **본품에만** 오기 때문이다 — 대상에 든 추가상품은 그사이 접수에 성공하고, 그 모양이 곧 이번 사고다. 본품별로 나누지 않고 **집 전체**를 보는 것은 귀속(`attribution`)이 추정이라서다(상위집합이라 위반은 못 놓치고, 대신 더 자주 막는다). 화면(`grp.return_scope_gap`)도 같은 술어로 버튼을 잠그되 사유와 상품주문번호를 말한다. 취소 축은 **NOT IN DOCS** 라 검사하지 않는다. **나머지 5건도 2026-09-02 에 닫았다** — 다섯 다 *판정은 그대로 두고 근거와 관측을 코드에 남기는* 방향이다. **F10**(상): `approve_cancel`·`reject_return` 이 수집 시점 스냅샷으로 불가역 호출을 결정했다(반품 승인만 재조회를 해서 같은 등급 세 경로의 규율이 갈려 있었다) → `fresh_claim_statuses`+`_stale_scope_guard` 로 보내기 직전 재조회, **못 읽으면 안 보낸다**, 어긋난 라인은 사유를 남겨 실패로 센다. **F7**: 거부 순서가 `id.asc` 에 **우연히** 기대던 것을 `dispatch_call_order` 로 명시(NOT IN DOCS 추정임을 도스트링에). **F13**: 모양 미상 200 은 판정 유지 + 여러 건짜리 호출일 때 응답 키와 함께 경고 로그. **F8**: 승인 가능 상태를 `..._DOCUMENTED`/`..._OBSERVED` 로 갈랐다(합집합 불변 — 좁히면 접수 직후 수거완료를 지나는 실사용 건이 막힌다), 관측 축 승인마다 로그로 실측 축적. **F12**: `product_class_known` 신설 — 판정은 그대로 두고 화면이 `본품` 이라 단정하지 못하게 `구성 미상` 으로 말한다. 계약 테스트 12종 신규, 전부 음성 대조군 확인.
- **영향**: `foms/services/integrations/naver_commerce/{client,fulfillment,mapping}.py`, `foms/web/admin/naver_ingest.py`, `tests/services/integrations/{test_naver_legacy_claim_field_sunset,test_naver_return_approve,test_naver_addon_claim_order,test_naver_return_wiring}.py`, `templates/admin/partials/naver_workbench_pane.html`, `docs/plans/2026-09-02-naver-addon-claim-order-ledger.md`

### [2026-09-02] 네이버 클레임은 추가상품 먼저, 발송은 본품 먼저 — 방향이 반대인 두 규칙
- **키워드**: naver, commerce-api, claim, return, cancel, addon, productClass, ordering, fulfillment, irreversible
- **결정**: 네이버 커머스API 는 **한 집(묶음) 안 상품주문 호출 순서를 작업 종류별로 반대로** 요구한다. 정본은 공식 FAQ [Discussion #1321](https://github.com/commerce-api-naver/commerce-api/discussions/1321)(author `commerce-api-naver`, GitHub API 로 원문 검증): **클레임 요청·승인**(취소 요청/승인, 반품 요청/승인, 교환 재배송) = `추가구성상품 → 본상품`, **발송 처리·취소 철회** = `본상품 → 추가구성상품`. 판별은 `productOrder.productClass == "추가구성상품"`(`constants.ADDON_PRODUCT_CLASS`) — **전체 범례가 미공개라 부정 판정만 안전**하고 본품 값 화이트리스트는 금지다(#2588). 반품 접수는 상품주문 1건씩이고 배치가 없어 **순서는 전적으로 호출자 책임**이다(#1410). 그래서 `fulfillment.py` 에 정렬 SSOT 두 벌 `claim_call_order()`(추가상품 먼저)·`dispatch_call_order()`(본품 먼저)를 두고, 클레임 5경로와 발송 2경로에 각각 적용한다. 다중 본품 집에서도 **평면 정렬**(`[추가상품 전부…, 본품 전부…]`)을 쓴다 — 임의의 본품에 대해 그 추가상품이 전부 접두부에 있으므로 모든 per-main 선행조건을 만족하는 상위집합이고, 본품군별 인터리브는 불가역 호출 순서를 `attribution.py` 의 **추정 휴리스틱**(스스로 `REASON_UNRESOLVED` 를 내고 미정 옵션을 아무 본품에나 붙이는)에 묶으므로 기각한다. 부수 결정: 부분 실패는 **실패다**(`if failures:` — 취소 경로와 규율 통일, 4곳), 반품 접수 클레임 가드는 **라인 스코프**로 내리되 **진행 중 교환 집만 예외**로 집 단위 차단을 유지한다(R-4 회귀 방지).
- **이유**: 2026-09-02 운영 사고 — <가림> 집(ERP 5026) 반품 4건 중 추가상품 3건만 환불 확정되고 본품 `2026082754601551` 이 `추가상품 반품진행 후, 본 상품 반품진행을 할 수 있습니다.` 로 실패했는데 **시스템은 성공으로 끝났다**. 호출 순서가 `_links_of_group` 의 `ORDER BY id ASC`(=수집 순서, 보통 본품 먼저)여서 규격의 정반대였고, `if failures and not ok_ids:` 때문에 성공이 하나라도 있으면 예외가 안 올랐으며, 집 배지가 first-non-empty-wins 라 `반품 완료` 로 표시됐고, 성공한 형제의 클레임이 집 단위 가드를 켜서 **남은 본품 재시도까지 영구히 잠갔다**. 오류 문자열은 문서에 없고 실패 코드는 사유 불문 `"9999"` 로만 오므로(#1457) **메시지 파싱이 아니라 순서로 예방**하는 것이 유일하게 견고하다. 발송 방향도 오늘 코드로 강제되지 않고 `id ASC` 와 우연히 일치할 뿐이라, 변경 피드 재수집으로 추가상품 id 가 더 작은 집이 생기면 **대칭 사고**가 일괄 발송처리에서 난다(폭발 반경 더 큼).
- **영향**: `foms/services/integrations/naver_commerce/fulfillment.py`, `foms/web/admin/naver_ingest.py`, `foms/services/integrations/naver_commerce/order_candidates.py`, `templates/admin/naver_workbench.html`, `templates/admin/partials/naver_workbench_pane.html`, `tests/services/integrations/`, `docs/specs/2026-09-02-naver-addon-claim-order_SPEC.md`, `docs/plans/2026-09-02-naver-addon-claim-order-ledger.md`

### [2026-08-26] CI 시간의 진범은 느린 테스트가 아니라 테스트당 고정세
- **키워드**: ci, pytest, pbkdf2, werkzeug, create_all, xdist, ci_watch, docs-scope, timeout
- **결정**: FOMS CI `Run tests` 839초를 계측해 **PBKDF2 600,000 반복 676초(73%)** + **매 테스트 83테이블 `create_all`/`drop_all` 146초(17%)** 로 분해했다(실제 테스트 로직은 92~98초, 11%). 세 갈래로 고친다. (1) 테스트 레인 한정 `werkzeug.security.DEFAULT_PBKDF2_ITERATIONS = 10` — **모듈 상수 패치여야 한다**(호출 시점에 읽으므로 early-bound import 에도 먹는다. 함수 교체 방식은 `from werkzeug.security import ...` 한 모듈에 적용되지 않아 65초가 조용히 남는다). 운영은 `password_policy.py` 가 `method=` 없이 호출해 영향 없음. (2) 스키마는 세션에 한 번, 테스트마다 전 테이블 DELETE + `after_create` 싱글턴 시드 5종 재주입(`tests/postgres/conftest.py` 의 TRUNCATE+재시드 구현을 SQLite 로 이식). (3) `pytest-xdist -n auto --dist loadfile`. 각 완화는 봉인 계약으로 잠근다(`test_password_kdf_contract.py`, `test_docs_facing_registry.py`). 부수 결정: **`concurrency: cancel-in-progress` 는 기각**, 대신 `ci_watch` 를 fail-closed 로(green = `success` 하나뿐). 문서 전용 커밋은 워크플로를 건너뛰지 않고 **무거운 스텝만** 바꾼다.
- **이유**: `--durations` 상위 40건이 전체의 9%뿐이라 "느린 테스트 찾기"로는 잡히지 않는다. 병목이 꼬리가 아니라 모든 테스트에 균일하게 붙는 고정세여서, 분포가 5ms 미만 2,897건 / 100ms 이상 1,695건으로 갈리고 후자 평균 537ms 가 해시 생성 269ms + 대조 258ms 와 일치한다. 항목별 실측 합이 총시간을 오차 2% 로 재구성돼 숨은 병목이 없음도 확인됐다. 워크플로를 통째로 건너뛰지 않는 이유는 그 커밋에 런이 아예 없어지면 `ci_watch` 가 "런 없음"과 green 을 구분하지 못하기 때문이고, 이는 커밋 단위 cherry-pick 승격 정책과 정면으로 충돌한다.
- **영향**: `tests/conftest.py`, `tests/domains/test_password_kdf_contract.py`, `tests/domains/test_docs_facing_registry.py`, `tests/domains/test_static_js_syntax.py`, `tests/domains/test_auth_finance.py`, `tests/postgres/test_ops_approval.py`, `tests/harness/test_ci_watch.py`, `tools/harness/ci_watch.py`, `pytest.ini`, `requirements.txt`, `.github/workflows/{ci,harness-ci,postgres-lane,perf-gate,rum-daily,visual-baseline-linux,coding-research-center-weekly}.yml`, `docs/plans/2026-08-26-ci-speed-ledger.md`

### [2026-08-18] AS-AXIS-01 — AS 목록의 술어를 파생 사본 status 에서 AS 축 투영으로 옮긴다
- **키워드**: AS-AXIS, as_axis_status, as_lifecycle, derive_as_axis_status, asaxis_00, projection, sync_erp_flat_columns, incident-2026-08-14, drift-audit, negative-control
- **결정**: AS 대시보드 술어를 `orders.status` 단독에서 **AS 축 투영 `as_axis_status`** 로 교체해 2026-08-14 사고(AS 55건 증발)의 **구조적 원인**을 제거한다. 정본은 `as_lifecycle` 인데 목록 술어가 파생값 `orders.status` 단독이라 아무 write 나 그 컬럼을 덮으면 목록이 통째로 증발했다. 구성: 플랫 투영 `as_axis_status`(부분 인덱스, 마이그레이션 `asaxis_00`) + 유도 SSOT `derive_as_axis_status` + `sync_erp_flat_columns` 동기화 + 백필·드리프트 감사 도구, 술어 교체 4곳(근거 줄 병기: "탭 2·모집단 3·지도 1" — 합이 4와 어긋나지만 원문 표기를 그대로 옮긴다). 곁가지 근본수정: `blueprint_projection._legacy_orders` 가 전체 컬럼 SELECT 라 새 컬럼 추가만으로 alembic 체인 왕복이 깨져 `load_only` 로 축소.
- **이유**: 2026-08-14 일괄 완료처리가 AS 접수/완료 주문 55건의 `status` 를 `COMPLETED` 로 덮어 AS 대시보드에서 증발시켰고(기록은 무손상, 복구 55/55), 그때 들어간 것은 가드였지 구조 변경이 아니었다 — 술어가 파생 사본을 보는 한 다음 쓰기 경로가 또 덮는다. **실측으로 바뀐 설계가 2건**이라 이 결정의 값이 여기 있다. ① **날짜 폴백 제거** — 백필하니 미완료가 54→67로 늘었고 늘어난 건 전부 `as_received_date` 만 남은 옛 주문(운영 18건, 3~5월, AS 이벤트 0)이라 화면 무변동을 택했다(재백필 후 구/신 53/53·426/426·집합차 0). ② **투영 암묵삭제 금지** — 2단 배포 후 스테이징 사고 재현에서 레거시 AS 주문이 여전히 증발했다: 일괄 상태변경이 sync 를 지나는데 lifecycle 없는 행은 근거가 status 뿐이라 재유도하면 None 이 되어 투영이 삭제된다. **유도값이 있을 때만 갱신**하도록 고쳤고, 이 "값 없으면 안 지움" 규약이 이후 방어선이 된다. 검증: 스테이징 실브라우저 사고 재현(강제 완료 후에도 AS 완료 탭 유지·`as_axis_status` 보존), 드리프트 507건 0, PG 레인 737 green(체인 왕복+인덱스 가드), AS 도메인 845, smoke 323.
- **영향**: `models.py`, `migrations/versions/asaxis_00_as_axis_status.py`, `foms/services/orders/state_axes.py`, `foms/services/erp_sync_columns.py`, `foms/services/as_dashboard_helpers.py`, `foms/web/cs/as_dashboard.py`, `foms/services/map_snapshot.py`, `foms/services/orders/blueprint_projection.py`, `tools/ops/{backfill_as_axis_status,audit_as_axis_drift}.py`, `tests/domains/test_as_axis_projection.py`, `tests/postgres/test_scale_as.py` | 커밋 `29fb31b5`·`0a533944`·`e061beb7` | 근거 `docs/AI_CHANGELOG.md:49` | 사고 원장 `docs/incidents/2026-08-14-as-dashboard-bulk-complete-vanish.md`. **후속 사고**: 이 투영이 `sync_erp_flat_columns` 의 `is_erp_order` 게이트 안에만 있어 비ERP AS 주문에서 새어 나간 자리가 2026-09-03 에 드러났다(`docs/incidents/2026-09-03-as-axis-projection-escape.md`) — 결정 자체가 아니라 동기화 배선의 결함이다.

### [2026-08-07] guard_policy ask 완화 2건 (임시폴더 삭제·기본 pip 설치)
- **키워드**: harness, guard-policy, ask, pip, supply-chain, remove-item, temp, bypass-permissions
- **결정**: 상시 반복되던 ask 프롬프트 2종을 대상 기준으로 좁힌다. (1) `Remove-Item -Recurse -Force`는 삭제 대상이 **전부 임시폴더 루트 하위**(`c:/tmp`·`%TEMP%`·`%TMP%`)일 때만 allow — 루트 자체·`..` 상위 탈출·그 외 경로는 ask 유지(세션 worktree 청소 `c:/tmp/foms-*`가 실제 반복 케이스). (2) `pip install`은 기본 PyPI 설치를 allow로 뒤집고, **공급망 벡터만** ask로 남긴다 — 대체 인덱스(`-i`/`--index-url`/`--extra-index-url`/`-f`/`--find-links`), 신뢰 우회(`--trusted-host`), 원격 URL·VCS 직접 설치(`http(s)://`/`git+`/`hg+`/`svn+`/`bzr+`). `=` 결합형(`--index-url=...`)도 동일 판정. deny 계층(rm 루트 재귀·`del /s /q <drive>`·DB 파괴·force push)은 무변경.
- **이유**: 훅의 `ask`는 bypassPermissions 모드에서도 프롬프트를 띄우므로, 전건 발화는 마찰만 남기고 방어 효과는 소진된다(항상 승인되는 게이트 = 게이트 아님). 위험 신호가 실제로 높은 형태에만 프롬프트를 집중시키는 편이 신호 대 잡음 비가 낫다. **잔존 리스크**: 일반 이름 오타·환각 패키지(typosquat/slopsquat)는 이 판정으로 막히지 않는다 — 코드가 아니라 운영 규율(설치 전 패키지명 사용자 보고)로 보완하며, 재발 시 requirements.txt 등재분만 allow 하는 안으로 되돌린다.
- **영향**: `tools/harness/guard_policy.py`(`_classify_powershell_remove`·`_classify_pip`·`_temp_roots`/`_is_temp_path`/`_ps_remove_targets` 신설), `tests/harness/test_guard_policy.py`(CASES 21건 추가 + `%TEMP%` monkeypatch 단위 테스트). Claude/Cursor 훅 양측이 같은 모듈을 소비하므로 판정 동시 반영.

### [2026-08-03] 하네스 전면 ablation (Boris Cherny 6개월 삭제 주기 도입)
- **키워드**: harness, ablation, claude-md, hooks, skills, plugins, ssot, token
- **결정**: 유튜브 3편(Boris Cherny YC 인터뷰 원본 포함)+Anthropic 공식 문서+병렬 감사 4기 기반 전면 정리. (1) 확정 쓰레기 삭제 — `.git-broken-144553/`(OneDrive 사고 잔해), `tools/harness/` DEAD 3종(`ept_b8_staging_session_from_login.py`·`import_gstack_source_slice.py`·`strict_canonical_b12_clean_room.ps1`, 참조 0건), `.superpowers/`(완료 SDD 산출물), 훅 중복 문구 2곳(`session_start.py` 정적 RPI 안내·`quality_check.py` 체크리스트 — 둘 다 CLAUDE.md 재진술 확인). (2) 규칙 SSOT화 — `AGENTS.md`=공통 정책 전문, `CLAUDE.md` 181→108줄(포인터화), `.cursor/rules/00·01` 중복 절 제거. (3) MEMORY.md 다이어트. (4) 전역 SDD → 위임·검증 프로토콜(위임=독립 3+/파일 10+/다task만, 검증 무신뢰·파일 핸드오프 유지). (5) ponytail 비활성·superpowers SessionStart 훅 무력화(스킬은 온디맨드 유지)·범용 발췌 스킬 7종 삭제(프로젝트 특화 5종 유지). **생존 판정 기준**: 결정적 안전·검증(guard_policy·Stop import 게이트·ci_watch·pre_push_smoke·정적 스캐너)과 멀티세션 환경 보완(세션 레저·worktree 격리·동시편집 감지)은 모델 지능과 무관하므로 전량 보존. 다음 ablation: 2027-02.
- **이유**: 상시 로드 컨텍스트 실측 ~26k 토큰/세션 중 절반이 정책 다중 사본(근본원인 정책 4벌·git 규칙 3벌)+구형 모델 보정 장치. 훅 주입은 400~600토큰으로 무해 실측. Anthropic 공식: CLAUDE.md 200줄 이하, "절대 금지 규칙엔 instruction이 아니라 hook", 재추가는 같은 지점 반복 실패 시에만.
- **영향**: `CLAUDE.md`, `AGENTS.md`(불변·SSOT 승격), `.cursor/rules/{00,01}`, `.claude/hooks/{session_start,quality_check}.py`, `.claude/skills/`(12→5종), `~/.claude/CLAUDE.md`, `~/.claude/settings.json`(ponytail off), superpowers cache hooks.json, 메모리 3건 갱신+1건 신규.

### [2026-07-27] 세션 worktree 격리 Phase 1 (선택 표준 + ledger union 소유 판정)
- **키워드**: harness, worktree, session-isolation, deploy, union, sync, cleanup, multi-agent
- **결정**: 2026-07-16 스펙 §2.6 Phase 1 집행. 동시 2+창 코드 편집 시 `session_worktree.py create`로 `c:/tmp/foms-s-*` + `session/*` 브랜치 분리(**선택 표준, 강제 아님**). 소유 판정은 세션별 ledger 키가 아니라 **worktree-로컬 ledger union**(`deploy_push_scope` 분기) — worktree는 며칠 살며 세션 키가 누적되므로(실측 35세션/11일) 단일 세션 전제가 거짓이기 때문. `sync`는 rebase 전 union 부분집합 검증으로 cherry-pick 유입 세탁 차단, `cleanup`은 dry-run 기본. 공유 DB 보호는 코드 3중(startup DDL 자동 생략·alembic env.py 차단·문서). 핫파일 4종은 공유 트리 직렬화. kill criteria: 4주 create<3이면 CLI 삭제. **ledger 승계는 post-rewrite 훅**(`record_rewrite_ledger.py`)이 전담 — `create`가 공유 `.git/hooks`(git-common-dir)에 설치하므로 **메인 트리를 포함한 전 worktree**의 rebase/amend에서 발화해 old→new SHA를 세션별로 승계한다(`sync`는 소유 검증·rebase만, ledger를 통째로 재기록하지 않는다 — 한 세션으로 소유가 붕괴되기 때문). squash는 new_sha 그룹의 old가 전부 단일 세션 소유일 때만 승계(세탁 차단), 나머지는 사유를 런타임 로그에 기록.
- **이유**: push/승격 수준 격리(Phase 0)로도 워킹트리 레이스·stash 오염·검증 트리 오염은 남음. gstack-autoplan 듀얼 보이스 리뷰(CEO 20건·Eng 25건)가 v1의 단일세션 전제 거짓·ledger 세탁 경로·cp949 전멸을 적발해 union 판정으로 재설계.
- **영향**: `tools/harness/{session_worktree,session_commit_ledger,deploy_push_scope,record_rewrite_ledger,guard_policy}.py`, `run.py`, `migrations/env.py`, `tests/harness/test_session_worktree.py`, `AGENTS.md`/`CLAUDE.md`/`.cursor/rules/00-project-context.mdc`, `docs/plans/2026-07-27-session-worktree-isolation-phase1.md`.

### [2026-07-22] production promote baseline 완전성 (cherry patch-id)
- **키워드**: harness, production, promote, cherry-pick, completeness, patch-id, baseline
- **결정**: 세션 소유권 격리와 별층으로 production 승격 전 `promote_completeness` 사전검사 필수. 알고리즘 = 승격 SHA 파일 교집합 × `git log base..sha -- files` × `git cherry +`만 missing(`-`=이미 동등, ancestry-only false positive 제거). runner `promote_own_to_production.py`는 incomplete 기본 차단·`--allow-incomplete`만 우회·`gh pr --base production`(직접 `HEAD:production` 금지)·충돌 시 exit 3·자동 해결 금지. guard_policy 자동 차단은 후속.
- **이유**: 2026-07-22 승격에서 세션 isolation은 정상 동작했으나 deploy tip 부모(미승격 PC 미러 등) 때문에 cherry-pick 충돌. 소유≠baseline 완전.
- **영향**: `tools/harness/promote_completeness.py`, `promote_own_to_production.py`, `tests/harness/test_promote_*`, `AGENTS.md`/`CLAUDE.md`, `docs/specs/2026-07-22-promote-completeness-design.md`.

### [2026-07-16] deploy push 세션 격리 (ledger + ask + own-only WT)
- **키워드**: harness, deploy, push, session-isolation, worktree, ledger, multi-agent
- **결정**: 공유 워킹트리에서 `git push … deploy` 시 `origin/deploy..HEAD`를 세션 레저와 대조한다. 타 세션/미확인 커밋이면 **ask**(deny 아님). 승인 이원화: 전체 포함 / 자기 몫만(`push_own_session_commits.py` = `c:/tmp` 임시 worktree + cherry-pick). 상시 창별 worktree 강제는 하지 않음(Phase 1 선택). production/force 기존 가드 우선.
- **이유**: 2026-07-16 12:37 사고 — 알림 세션 push에 WD 계산기 커밋 동반. production cherry-pick 규칙만으로는 deploy 오염을 못 막음. 전창 worktree 강제는 OneDrive·공유 PG·머지 비용으로 FOMS에 비효율(찬성/반대/중립 토론 결론).
- **영향**: `tools/harness/{session_commit_ledger,deploy_push_scope,push_own_session_commits,record_git_commit_ledger}.py`, `guard_policy.py`, Cursor/Claude guard·commit 훅, `AGENTS.md`/`CLAUDE.md`, `docs/specs/2026-07-16-deploy-push-session-isolation-design.md`. 검증: harness 관련 126 passed, `APP_OK`.

### [2026-07-16] 훅 배선 P0 수리 + 검증 기반 스킬 생태계 개편 (SDD 채용)
- **키워드**: harness, hooks, CLAUDE_PROJECT_DIR, deadlock, skills, superpowers, sdd, ponytail, ecc, taste, mcp, youtube
- **결정**: (1) `.claude/settings.json` 훅 7개 command를 상대경로에서 `${CLAUDE_PROJECT_DIR}` 절대경로로 수리 — Bash `cd`로 루트 이탈 시 훅 로드 실패(exit 2)→전 Bash 차단 데드락이 실증된 P0 결함. (2) `quality_check.py` 현대화 — 자체 로거 제거→`hook_log` SSOT, 구식 `{"message"}`→`systemMessage`, EDIT_LOG 파싱 shared_utils 위임 (Stop `import app` 게이트 로직 불변). (3) 스킬 생태계 개편: superpowers·ponytail(기본 lite) 플러그인 설치, 전역 CLAUDE.md의 Advisor/Worker를 **SDD 통합 프로토콜**로 개정(파일 핸드오프·2판정 리뷰·모델 티어링·progress ledger 흡수), 프로젝트 `.claude/skills/`에 발췌 11종 이식(mattpocock 4: diagnosing-bugs·wayfinder·handoff·writing-great-skills / ECC 5: postgres-patterns·python-testing·database-migrations·error-handling·api-design / taste 2: redesign-existing-projects·minimalist-ui, FOMS 가드 주입). (4) `.mcp.json`에 youtube(uvx mcp-youtube-transcript, 무키) 추가, yt-dlp 설치. last30days는 훅 없이 전역 스킬만.
- **이유**: 유튜브 추천 스킬 7종을 repo clone 후 소스 수준 검증 — "최신=우월" 가설은 부분만 성립. **기각**: ECC 통설치(278스킬 전량 노출 ~1만 토큰 상시 + JS편향 훅 29종이 기존 6훅과 충돌 + camelCase/immutability 규칙이 JSONB flag_modified 패턴과 충돌; continuous-learning v1은 로그만·v2 기본 OFF, AgentShield 미번들 — 과장 실증), taste v2/v1/soft(React/Tailwind 하드코딩 + 밀집 ERP를 명시적 OUT OF SCOPE — 디자인 QA·개선은 기존 gstack-design-review가 스택 불가지론·CSS-first·실브라우저 검증루프로 객관적 우월), mattpocock spec/tdd/implement류(RPI·SDD와 중복, /implement 인라인 구현은 격리 열등). **채택 근거**: SDD는 A/W와 동형이며 4규율이 정교, diagnosing-bugs tight-loop는 3자 비교 디버깅 방법론 최강, FOMS 하네스 코어(guard_policy·ci_watch·Stop 게이트)는 2026 모범 구현이라 보존.
- **영향**: `.claude/settings.json`, `.claude/hooks/quality_check.py`, `.claude/skills/*`(11종 신규), `.mcp.json`, `CLAUDE.md`(MCP 문구·스킬 우선순위 절), `~/.claude/CLAUDE.md`(전역 SDD 개정), `~/.claude/settings.json`(플러그인 2종), `%APPDATA%/ponytail/config.json`, 메모리 2건. 검증: 데드락 시나리오 재현 통과, quality_check 게이트 시나리오 exit 계약 확인, APP_OK.

### [2026-07-09] 하네스 가드 우회 봉합 + ci_watch false-green 수정
- **키워드**: harness, guard, bypass, tokenizer, ci_watch, false-green, post-push, adversarial-review
- **결정**: 07-08 재설계 신규 코드에 대한 적대적 침투 리뷰에서 확정된 결함을 근본 수정. (G-1) `guard_policy`가 개행을 `;`와 동급 세그먼트 경계로 인식 — 다줄 명령 2번째 줄부터 위험 명령이 첫 명령 인자로 흡수되던 우회 봉합. (G-2) `KEY=VAL` prefix·`env/nohup/timeout/xargs` 래퍼·`bash/sh -c` 문자열·서브셸/명령치환 내부 git push를 재귀 전처리(`_unwrap_segment`, 깊이 상한 5)로 실명령 판정. (C-1) `ci_watch` 블로킹 모드가 폴링 상한 도달 시 미완 run을 ALL GREEN(exit 0)으로 오판하던 false-green을 `all_completed` 재확인 후 exit 4로 수정. `post_push_watch`의 부분문자열 push 오탐을 `find_push_segments` 토크나이저 재사용으로 교체. Cursor `_sanitize_command`의 개행 뭉갬도 보존으로 수정해 양 훅 경로 봉합.
- **이유**: 07-08의 5자 검수는 설계·결정 검수(무엇을 퇴역)였고 구현체 적대 침투는 별도 각도였다 — 같은 각도 반복은 다른 층 결함을 못 잡는다. 셸 문법 변형은 무한이라 문자열 가드는 마찰층이고 최종 벽은 GitHub branch protection(PR 필수, 실동작 확인됨). 이번은 마찰층의 실증된 12종 우회 + CI 게이트 무력화 경로를 메운 것. false positive는 0 유지.
- **영향**: `tools/harness/guard_policy.py`(+284), `tools/harness/ci_watch.py`, `.claude/hooks/post_push_watch.py`, `.cursor/hooks/guard_shell.py`, `tests/harness/{test_guard_policy,test_ci_watch,test_post_push_hook}.py`, `docs/specs/2026-07-09-harness-guard-bypass-hardening_SPEC.md`. 검증: `pytest tests/harness` 238 passed, 우회 12종+대조군 5종 Advisor 직접 재주입 ALL PASS, `APP_OK`.

### [2026-07-08] 분류기·Codex 래퍼 퇴역 (하네스 재설계 Phase 1a)
- **키워드**: harness, classifier, retirement, codex-wrapper, preflight, gstack-qa, phase1a
- **결정**: `tools/harness/task_classifier.py`(789줄)+preflight 훅(`user_prompt_submit.py`/`before_submit_prompt.py`/`prompt_router.py`)과 `tools/harness/run_codex.ps1`(855줄)을 원자 퇴역한다. QA 래퍼 체인(`run_gstack_qa.ps1`·`gstack_qa_skill.ps1`)도 공동 퇴역 — 소비자가 prompt_router(동시 퇴역)와 문서뿐이고, 실사용 QA는 이 체인을 거치지 않는 gstack browse/qa 스킬(Claude/Cursor 세션 내 Skill 호출) 경로이기 때문이다. 작업 레벨·RPI 판단은 문서 규칙(CLAUDE.md 새 세션 시작 프로토콜)으로 대체하고, 코어 변경 게이트는 Stop 훅·pre_push_smoke·branch protection이 코드로 강제한다. Codex 세컨드 오피니언은 on-demand `gstack-codex` 스킬로 대체한다. `setup_gstack.ps1`(벤더 런타임 점검)·`verify_result.py`·번들 도구는 보존.
- **이유**: 재설계 보고서 `docs/plans/2026-07-08-harness-control-system-redesign-report.md` §9.1·§9.2 — 분류기는 강제력 0 실측+레벨 오염 33%+RPI 게이트 우회 가능(N1)으로 4자 만장일치 폐기, Codex 래퍼는 90일간 막은 실패 0건·7월 활동 0·PS 레벨 함수 3종 죽은 코드로 만장일치 퇴역. 래퍼가 분류기의 유일한 구조적 소비자라 A+B는 단일 원자 변경으로 실행.
- **영향**: `tools/harness/{task_classifier,prompt_router}.py`·`tools/harness/{run_codex,run_gstack_qa,gstack_qa_skill}.ps1`·`tests/harness/{test_task_classifier,test_run_codex_levels}.py`·`.claude/hooks/user_prompt_submit.py`·`.cursor/hooks/before_submit_prompt.py` 삭제, `.claude/settings.json`(UserPromptSubmit 배선·allowlist)·`.cursor/hooks.json`(beforeSubmitPrompt)·`tests/harness/test_hooks_smoke.py`·`CLAUDE.md`·`AGENTS.md`·`.cursor/rules/00-project-context.mdc`·`docs/guides/HARNESS_ENGINEERING_OPERATOR_GUIDE.md`·`.agents/skills/gstack/VENDOR.md` 갱신

### [2026-07-05] Claude-main 하네스 업그레이드 (훅 패리티·MCP 정본화·Stop 게이트)
- **키워드**: claude, harness, hooks, mcp, stop-gate, preflight, classifier, korean-keywords
- **결정**: Claude Code를 메인 러너로 전환하며 (1) Claude 훅을 Cursor와 패리티로 확장 — `SessionStart`(AI_STATUS/RPI 안내 주입)·`UserPromptSubmit`(task_classifier preflight 자동 주입, low&비RPI는 생략)·`PreCompact`(COMPACT_CHECKPOINT 갱신) 신설, (2) Stop 훅을 조언성 리마인더에서 결정적 게이트로 승격 — `.py` 편집 pending 시 `import app` 실패면 exit 2로 턴 종료 차단, (3) 프로젝트 MCP 정본을 루트 `.mcp.json`으로 이동하고 `postgres`/`context7`만 유지 (`filesystem`·`memory`·`sequential-thinking`·`mcp-reasoner`·`markitdown` 퇴역 — 네이티브 도구/파일 메모리/extended thinking이 대체), (4) task_classifier 레벨 키워드에 한글 동의어 추가(영어 전용이라 한글 프롬프트 전부 low 오분류되던 결함), (5) CLAUDE.md에서 Cursor 러너 라우팅 절 제거(AGENTS.md/.cursor rules 소관). 플러그인 패키징(P5)은 가치 대비 유지비로 defer.
- **이유**: `.claude/settings.json`의 `mcpServers` 블록은 Claude Code가 인식하는 정본 위치가 아니고, Cursor 훅 8종 대비 Claude 훅 3종만 배선되어 Claude 메인 전환 시 자동 라우팅·체크포인트·검증 게이트가 사라진다. 2026 공식 best practice는 결정적 검증 게이트·MCP 최소화·CLAUDE.md 슬림화를 권고한다.
- **영향**: `.mcp.json`(신규), `.claude/settings.json`, `.claude/hooks/{session_start,user_prompt_submit,pre_compact}.py`(신규), `.claude/hooks/{track_edits,quality_check,shared_utils}.py`, `tools/harness/task_classifier.py`, `tests/harness/test_claude_stop_gate.py`(신규), `tests/harness/test_task_classifier.py`, `CLAUDE.md`, `docs/harness/bundles/*`(재생성), `docs/specs/2026-07-05-claude-main-harness-upgrade_SPEC.md`, `.gitignore`

### [2026-06-30] 모바일 안전 업로드 압축 표준
- **키워드**: 업로드, 모바일, 압축, Presigned, 병렬, R2
- **결정**: 이미지 압축 동시성과 R2 PUT 업로드 동시성을 분리한다. 모바일/coarse pointer는 압축 1개·업로드 3개, 데스크톱은 압축 2개·업로드 5개를 기본값으로 사용한다. batch presigned session은 `client_id`를 echo 하여 파일명이 중복돼도 frontend가 올바른 session/key를 매칭한다.
- **이유**: 2026-02-26의 최대 10개 병렬 표준은 direct upload 속도 개선에는 유효했지만, 클라이언트 이미지 압축이 도입된 뒤 모바일에서 CPU/RAM spike와 탭 종료 위험을 만들 수 있다. 압축 후 size로 session을 발급해야 서버 검증과 저장 metadata도 실제 업로드 파일과 일치한다.
- **영향**: `static/js/runtime/upload-progress.js`, `foms/api/files/direct_upload.py`, ERP/AS/시공/도면/채팅 업로드 UI

### [2026-06-17] GDM + bespoke specialist agent retirement
- **키워드**: gdm, retirement, gstack, caveman, cursor, claude, codex, agents
- **결정**: repo-local GDM(`grand-develop-master`, `GDM_EXECUTION_PLAN`)과 bespoke Cursor/Claude specialist agent 계층을 활성 운영 모델에서 퇴역한다. 앞으로 Cursor IDE, Cursor 내 Claude, Cursor 내 Codex는 `AGENTS.md`/`CLAUDE.md`/`.cursor/rules` 공통 정책, RPI·verify-result 워크플로, gstack skills, caveman response style을 기준으로 운영한다. 역사적 GDM audit/evolution/plan 문서는 archive evidence로 보존하되 현재 진입점으로 안내하지 않는다.
- **이유**: 현재 실제 운영은 caveman과 gstack skills 중심이며, GDM 및 bespoke agent 계층은 중복된 역할·명령·컨텍스트 표면을 만들어 일상 작업에서 discoverability와 토큰 비용을 악화시킨다. gstack/caveman 경계를 유지하면서 FOMS hard safety/RPI 정책을 상위 기준으로 두는 편이 더 단순하고 현재 사용 방식과 일치한다.
- **영향**: `.cursor/agents/*`, `.claude/agents/*`, `.claude/commands/{gdm,audit,backend,frontend,db,deploy,migrate,explore,evolve,rca,research,review}.md`, `.cursor/rules/14-incident-rca.mdc`, `docs/plans/2026-04-05-cursor-claude-codex-harness-engineering-master-plan.md`, `docs/harness/bundles/*_HARNESS.md`, `tools/research_center/self_upgrade_manifest.json`, `tools/research_center/coding_research_center.py`, `tools/research_center/README.md`, `docs/guides/RAILWAY_LOCAL_TO_REMOTE_SYNC.md`, `scripts/ops/sync_local_to_railway.ps1`, `docs/specs/2026-06-17-gdm-retirement_SPEC.md`, `docs/ARCHIVE_INDEX.md`, `docs/AI_STATUS.md`

### [2026-06-05] backup feature retirement + backups/ 거버넌스 제거
- **키워드**: backup, retirement, governance, dual-spec, PTC, allowlist, FOMS_RUNTIME_OUTPUT_ROOT, railway-postgresql
- **결정**: `SimpleBackupSystem` / `/api/simple_backup` / `/api/backup_status` / `backups/` 트리를 전부 폐기한다. production 백업 정본은 Railway PostgreSQL 자체 백업/스냅샷이며, 로컬 운영자 백업은 `scripts/ops/sync_local_to_railway.ps1` (`${FOMS_RUNTIME_OUTPUT_ROOT}/dumps/foms.dump`)로 단일화한다. PTC root allowlist + dual-spec(2026-04-07 §2.6.1, 2026-04-13 §2.2.1/§2.5) + clean-room 스크립트 + `.gitignore` + git 트리를 단일 PR에서 동시 갱신했다. backup 재도입 차단을 위한 별도 negative gate는 두지 않으며, allowlist exactness + RPI 절차가 게이트 역할을 한다.
- **이유**: `SimpleBackupSystem`은 Windows pg_dump.exe 경로 하드코딩 + ephemeral filesystem 가정으로 Railway Linux 컨테이너에서 시작부터 실패한다. admin UI 버튼은 production에서 silent fail만 일으켜 사용자 신뢰를 깎았다. 동시에 `backups/` 디렉터리를 quarantine으로 governance allowlist에 박아둔 채 `.gitkeep`만 트리에 두는 구조는 dual-spec lock과 PTC test의 짐만 늘렸다. 로컬 안전망(Phase 4 OrderScheduleDate)은 유지하되 출력은 `${FOMS_RUNTIME_OUTPUT_ROOT}/dumps/`로 합쳐 mental model을 0개 더한다.
- **영향**: `foms/api/backup.py` 삭제, `foms/services/admin/backup_service.py` 삭제, `foms/platform/blueprints.py` backup_bp 등록 제거, `templates/admin/admin.html` 백업 카드/버튼/JS 제거, `scripts/ops/simple_backup_system.py` 삭제, `scripts/maintenance/🚨_간단_백업.bat` 삭제, `scripts/ops/clone_prod_to_deploy.ps1` 삭제, `scripts/maintenance/backup_order_schedule_dates.py` 출력 경로 repath, `tests/contracts/runtime/test_ptc_physical_exactness.py` allowlist, `tests/contracts/runtime/foms_namespace_surface_tests.py` B11B 클러스터, `tools/harness/strict_canonical_b12_clean_room.ps1`, `.gitignore`, `docs/specs/2026-04-07-repo-structure-governance_SPEC.md` §2.6.1, `docs/specs/2026-04-13-foms-modular-monolith-rebaseline_SPEC.md` 6곳, `docs/plans/2026-04-16-strict-final-canonical-tree-physical-tree-code-convergence-plan.md` 4곳, `foms/README.md`, `backups/.gitkeep` 삭제, `docs/specs/2026-06-05-backup-feature-retirement_SPEC.md` 신규.

### [2026-05-31] Mobile tablet redesign P0~P3 (Decision Log D01–D10)
- **키워드**: mobile, tablet, ERP_MOBILE_V2, HTMX, Alpine, feature-flag, cohort, MIGRATION_ROADMAP
- **결정**: `docs/design/REVIEW_ENTRY.md` Decision Log D01–D10을 코드 SSOT로 실행. P0~P3는 feature flag default OFF + cohort 점진 출시. HTMX/Alpine는 new surface only(D06). 신규=마법사+OrderDraft, 수정=인라인+critical explicit save(D07). Bottom nav HTMX는 P3-01 별도 flag.
- **이유**: 70% 기존 ERP mobile shell 재사용, `erp-shell.js` 회귀 회피, ops 롤백은 cohort/env OFF로 즉시 가능.
- **영향**: `foms/services/feature_flags.py`, `foms/api/*`, `static/js/foms/*`, `templates/partials/shared/erp_mobile_*`, `tests/domains/test_p*_gate.py`, `docs/design/MIGRATION_ROADMAP.md`

### [2026-05-30] Global team skills surface
- **키워드**: skills, gstack, global-team-install, cursor, claude, codex, context
- **결정**: Cursor IDE 안에서 Claude·Codex 플러그인을 함께 쓰는 운영 모델은 `~/.claude/skills/gstack`을 단일 global team install source/runtime으로 사용한다. Repo-local `.agents/skills/gstack`, user-level `~/.cursor/skills`·`~/.codex/skills`의 gstack/caveman 복사본, `~/.claude/skills/gstack-*` top-level generated duplicate, 그리고 `~/.claude/skills/gstack/.{agents,cursor,factory,gbrain,hermes,kiro,openclaw,opencode,slate}` host trees는 discoverable skills 중복으로 보며 quarantine 대상으로 둔다.
- **이유**: Cursor context panel에서 Skills가 약 146K tokens(사용 context의 약 80%)를 점유했고, 조사 결과 1,209개 `SKILL.md` 중 normalized unique는 132개뿐이었다. 같은 gstack skill이 20벌 이상 발견되면 full-body/metadata 주입이 폭증해 일상 코딩 context가 고갈된다.
- **영향**: `~/.claude/skills/gstack`, `~/.cursor/skills`, `~/.codex/skills`, `.agents/skills`, `tools/harness/cleanup_global_skills.ps1`, `tools/harness/setup_gstack.ps1`, `tools/harness/run_gstack_qa.ps1`, `tools/harness/run_codex.ps1`

### [2026-05-28] Caveman default agenting style
- **끝남(2026-12-01)**: caveman 을 PC 에서 지우고 저장소 흔적을 정리했다 — 위 [2026-12-01] 결정.
- **키워드**: caveman, token, response-style, cursor, claude, codex, bundles
- **결정**: `caveman`을 수동 호출용 skill에만 두지 않고 FOMS 기본 응답 스타일로 승격한다. `AGENTS.md`, `CLAUDE.md`, `.cursor/rules/00-project-context.mdc`, 새 `.cursor/rules/20-caveman-default.mdc`, harness manifest/profile/bundle에 반영한다.
- **이유**: 웹 리서치상 caveman은 내부 추론이 아니라 agent-visible prose 절감 도구이며, 항상 적용하려면 skill 설치만으로는 부족하고 상위 규칙/세션 컨텍스트가 필요하다. 단, 보안 경고·파괴적 작업·migration·data deletion·force push·production deploy에서는 full clarity가 우선한다.
- **영향**: `AGENTS.md`, `CLAUDE.md`, `.cursor/rules/00-project-context.mdc`, `.cursor/rules/20-caveman-default.mdc`, `tools/harness/manifest.yaml`, `tools/harness/profiles/*.yaml`, `docs/harness/bundles/*`

### [2026-05-28] Fresh gstack + caveman skills boundary
- **키워드**: skills, gstack, caveman, cursor, claude, codex, safety-policy
- **결정**: 기존 gstack 파생/generated 중복 skills를 삭제하고 `garrytan/gstack` 원본 fresh install(`gstack-*` 네임스페이스)과 `Shawnchee/caveman-skill`의 `caveman`만 Cursor/Claude/Codex skills 계층에 둔다. FOMS 위험 명령 판단은 `tools/harness/safety_policy.py`로 공용화하고 Cursor/Claude guard가 이를 사용한다.
- **이유**: 이전 tree는 upstream source, generated host outputs, runtime assets, nested host packages가 섞여 있어 출처·중복·안전 우선순위가 불명확했다. fresh source와 공용 safety adapter를 분리해야 gstack 역할 skills와 caveman 압축이 FOMS hard safety/RPI 정책을 덮지 않는다.
- **영향**: `.agents/skills`, `~/.cursor/skills`, `~/.claude/skills`, `~/.codex/skills`, `tools/harness/safety_policy.py`, `.cursor/hooks/guard_shell.py`, `.claude/hooks/guard_shell.py`, `tools/harness/setup_gstack.ps1`, `docs/context/analysis/skills-fresh-rebuild-*.md`

### [2026-05-13] FOMS Brain AX Designer add-in stack boundary
- **키워드**: foms-brain, ax, designer, wdplanner-v2, r3f, babylon, langgraph, add-in, pgvector
- **결정**: WDPlanner 대체 제품인 FOMS Brain AX Designer는 기존 `Add In Program/WDPlanner`의 Babylon.js/Electron 구현을 확장하지 않고, `/wdplanner-v2` 병행 운영 add-in으로 새 React/Vite + R3F/Drei/Zustand 프론트를 둔다. AI orchestration은 FOMS backend/worker의 LangGraph가 담당하고, vector memory는 FOMS PostgreSQL + pgvector 경계를 우선한다. Next.js/Supabase는 독립 SaaS 전환 결정 전까지 도입하지 않는다.
- **이유**: 최초 AX 제품 목표는 R3F/Drei 기반 설계 UX와 LangGraph 중심 self-evolving ontology를 요구한다. 기존 WDPlanner의 Babylon/Electron 노하우 일부는 기능 inventory로 참고하되, FOMS 운영 경계에서는 Flask modular monolith + static add-in + API/worker 구조가 인증/DB/source-of-truth drift를 줄인다.
- **영향**: `docs/plans/2026-05-13-foms-brain-ax-designer-blueprint-v2-implementation-map.md`, future `Add In Program/FOMSBrainDesigner`, `static/designer`, `foms/web/designer`, `foms/api/designer`, `foms/services/designer`, `foms/persistence/designer`, `migrations/versions/*designer*`

### [2026-04-30] Shared harness task classifier
- **키워드**: harness, classifier, prompt-router, codex, claude, cursor, wave3
- **결정**: Cursor `beforeSubmitPrompt`, `run_codex.ps1`, Claude/Codex 플러그인 preflight가 `tools/harness/task_classifier.py`의 단일 결정적 JSON 분류 결과를 사용한다. 분류 결과는 `route_kind`, `level`, `context_mode`, runner별 bundle, RPI, 사용자 방향 확인, 자원 힌트를 포함한다.
- **이유**: 기존에는 `prompt_router.py`의 intent 분류와 `run_codex.ps1`의 Wave 3 level 분류가 분리되어 Cursor/Codex/Claude 경로 간 drift와 과장된 자동화 기대가 생겼다. 플러그인 hook 한계를 인정하되 같은 preflight 결과를 공유해야 운영 품질이 안정된다.
- **영향**: `tools/harness/task_classifier.py`, `tools/harness/prompt_router.py`, `tools/harness/run_codex.ps1`, `tests/harness/*`, `AGENTS.md`, `CLAUDE.md`, `.cursor/rules/00-project-context.mdc`, `docs/guides/HARNESS_ENGINEERING_OPERATOR_GUIDE.md`, `docs/harness/bundles/*`

### [2026-04-19] 견적 결제정보 accounts + 레거시 단일 필드 병행
- **키워드**: estimate, payment_info, accounts, 견적, ERP, 하위호환
- **결정**: `ESTIMATE_PAYMENT_INFO`는 다중 계좌 `accounts[]`를 정식 필드로 두고, 기존 단일 `bank`/`account`/`holder`는 프리뷰·API 소비자 하위 호환용으로 유지한다. 출고 설정 실측담당자 행의 너비는 인라인이 아니라 `.setting-mm-phone` 등 CSS 클래스로만 제어한다.
- **이유**: 계약서에 은행별 계좌를 나열해야 하며, 구버전 JSON/클라이언트는 단일 필드만 기대할 수 있다. 인라인 스타일은 프로젝트 UI 규칙과 충돌한다.
- **영향**: `foms/services/orders/estimate_defaults.py`, `static/js/orders/estimate-preview.js`, `static/css/foundation/erp-pro/09-mobile-erp-optimization.css`, `templates/shipment/partials/settings_body.html`

### [2026-04-11] Step 8 packaging defer after re-evaluation
- **키워드**: packaging, src-layout, pyproject, railway, worker, alembic, app-root
- **결정**: Step 8에서는 repo-root `foms/` boundary를 current canonical runtime layout로 유지하고, full `src/foms` migration과 packaging-only `pyproject.toml` hardening은 모두 defer한다. packaging revisit는 `app:app` / Railway / worker / Alembic / tests import contract가 repo-root cwd에 의존하지 않도록 정리된 뒤 별도 ADR/plan로 다시 연다.
- **이유**: 현재 web/worker/alembic/test/harness가 root `app.py`, root `db.py`/`models.py`, `migrations/env.py`, `foms/services/jobs/tasks.py`의 repo-root depth contract, repo-root pytest/bootstrap에 강하게 결합돼 있다. 이 상태에서 `src` 이동이나 metadata만 추가하면 안정성보다 split-brain과 false-confidence 위험이 크다.
- **영향**: `docs/specs/2026-04-07-repo-structure-governance_SPEC.md`, `docs/plans/2026-04-11-step8-*`, `docs/AI_STATUS.md`, `docs/ARCHIVE_INDEX.md`, future packaging ADR 및 boot/worker/alembic/test contract work


