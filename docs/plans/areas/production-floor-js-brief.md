# 생산 현장 화면 스크립트 옮기기 (몫마다 다른 옛 파일, 지시 글에 적힘)

스크립트를 옮기는 일꾼에게 그대로 넘기는 글이다. 커밋 · 푸시는 총괄만 한다. 옛 코드와 공용 파일은 고치지 않고, 보안 약점은 파일이 아니라 보고에만 적는다.

## 준비
`git clone --shared /home/user/FOMS <사본>` → `git -C <사본> checkout -B work origin/clean/production-area` → `cd <사본>; . /tmp/foms-env.sh; export PYTHONUTF8=1; npm ci --prefer-offline`.
옛 스크립트는 한 줄이 길다(줄 수에 속지 말 것). 맡은 파일을 한 번에 하나씩, 함수 단위로 읽는다.

## 만드는 것
- 새 파일은 지시 글이 정한 자리(`frontend/production_floor/<묶음>/<부품>.ts`). 한 파일 300줄 안쪽이라 넘치면 `<부품>-<무엇>.ts` 로 나눈다.
- 옮긴 표 `tools/qa/moves/production_floor/<몫 이름>.json`(꼴은 `tools/qa/moves/packing/scripts.json`), 까닭 `<몫 이름>.by_hand.json`.
- 견주는 시험 `tests/frontend/production_floor/<부품>.test.ts`(한 파일 300줄 안쪽).
- `main.ts` · `entries.json` 은 총괄이 쓴다. 만들지 않는다.

## 정한 꼴 (이미 있는 `frontend/production_floor/lib/` 다섯 파일을 먼저 읽는다)
- 모듈 맨 위에서 `import { root, cfg } from '../lib/home'` 를 쓰고 함수는 맨 위 수준에 이름 있게 둔다. 묶음은 화면을 열 때마다 다시 도는 iife 라 모듈 변수는 그때마다 새로 생긴다.
- 부품마다 `export function startX(): void` 하나를 내보낸다. 옛 스크립트가 맨 아래에서 하던 것(처음 그리기 · 이벤트 붙이기 · 전역 내놓기)과 맨 앞의 '이 화면이 아니면 멈춤' 조건이 여기 들어간다. 총괄의 `main.ts` 가 옛 싣는 차례대로 부르고, 두 번 도는 것은 `startHome` 이 막는다.
- 옛 전역 `window.FomsX = {…}` 는 `offer('FomsX', {…})`(`frontend/shell/hub`)로 내놓고, 다른 부품은 `lib/links.ts` 의 함수로 찾는다. 다른 몫의 파일을 바로 import 하지 않는다(같은 몫 안에서는 한 방향이면 된다).
  `{ forOldScripts: true }` 는 `FomsPartsBoard · FomsPartsZoom · FomsPartsCards · FomsSheetParts · FomsSheetRework · FomsPenTapStat · FomsProdLang` 에만 준다(도면 펜 · 도면 요청 같은 옛 스크립트가 계속 쓴다).
- `links.ts` 의 타입은 함수 머리만 보고 짐작해 적은 것이다. 내가 맡은 부품의 타입만 실제에 맞게 고치고, 없는 부품이면 더한다. 남의 부품 타입이 틀려 막히면 그 칸 하나만 고치고 보고에 적는다.
- 옛 `__FOMS_PROD_HOME` 이나 `__FOMS_PROD_PARTS_BOUND` 표시는 새 코드가 세우지 않는다.
- 문서 · 창에 붙이던 이벤트, 되풀이 타이머, 지켜보는 것(MutationObserver)은 `frontend/shell/screen.ts` 의 `listenWhileShown` · `stopWhenRemoved` 로 그 화면이 사라지면 함께 떼어 낸다. 옛것은 문서에 한 번만 붙이고 지금 화면의 것을 불렀으니 직원에게는 같다. 듣는 자리 · 캡처 여부 · 붙이는 차례 · preventDefault · stopPropagation 은 그대로 둔다.
- 화면 글 · 주소 · 본문 · 헤더 · 멱등 키 꼴 · 타이머 간격 · `data-…` 이름 · class 는 한 글자도 바꾸지 않는다. 요청은 옛것이 쓰던 길(`fomsMutationFetch` · `fomsWriteFetch` · 그냥 `fetch`)과 답을 가리는 차례를 지킨다. `frontend/shell/send.ts` · `api.ts` 가 똑같이 해 줄 때만 쓰고, 다르면 내 폴더에 작은 함수로 둔다.
- 크롬 80 · 사파리 14 에서 도는 문법과 함수만 쓴다(`replaceChildren` · `at()` · `structuredClone` 금지). `innerHTML` 에 자료를 이어 붙이지 않는다.
- 처음 옮길 때는 `node tools/qa/move_script.mjs <표>` 로 옮기고 다듬어도 되고, 이름 없는 큰 함수가 대부분이면 손으로 쓰고 표의 `from` 에 옛 자리를 적어도 된다.

## 견주는 시험
도우미 `tests/frontend/production_floor/home-screen.ts` 와 화면 `pages/*.html`(24장), 싣는 차례 `pages/scripts.json`. 옛것 전부로 한 번, 맡은 옛 스크립트만 새 모듈로 바꿔 한 번 돌려 요청 · 알림 · 사건 · 오류 · 화면 · 칸 값 · 초점을 단계마다 견준다.
```ts
it('같이 쓰는 도면을 잡는다', async () => {
  const seen = await same({
    page: 'board-cutter',
    swap: { 'parts-claim': async () => { (await import('../../../frontend/production_floor/board/claim')).startClaim(); } },
    answers: [ok({ … }), refuse(409, { … }), 'cut'],
    steps: [click('[data-pp-act="take"]'), click('[data-pp-modal-run]'), wait(15000)],
  });
  expect(sentOf(seen)).toHaveLength(1);   // 헛통과를 막는다: 정말 그 일이 일어났는지 꼭 본다
  expect(changed(seen, 1)).toBe(true);
});
```
- 도우미의 정확한 쓰는 법은 파일을 읽어 확인한다(위는 꼴만 보인 것). 도우미와 `pages/` 는 셋이 함께 쓰니 고치지 말고, 모자라면 내 시험 파일 안에서 푼 뒤 보고한다.
- 칸 크기는 모두 0 이다. 크기로 갈리는 코드는 `before` 에서 `getBoundingClientRect` 따위를 흉내 낸다.
- 정상 · 거절 · 끊김 · 답이 이상함 · 다른 화면으로 떠남 · 두 번 누름 · 영어 화면을 맡은 부품에 맞게 골라 본다.
- 시험이 새 함수를 정말 지나가는지: 함수마다 첫 줄에 `throw` 를 잠깐 넣어 적은 시험이 깨지는지 스크립트로 본다. 지나가지 않는 함수가 있으면 시험을 더한다.
- 다르면 새 코드를 고친다. 옛 결함도 똑같이 두고 보고한다.

## 까닭
`python -X utf8 tools/qa/moved_same.py production_floor --kind ts --tables tools/qa/moves/production_floor > <내 폴더>/ms.txt 2>&1` 에서 내 몫의 '모자람' 만 본다. 함수마다 저마다 정말 달라진 것을 한 문장으로 적고 시험 이름을 단다: `{"옛 파일:옛 이름": {"why": "…", "test": "tests/frontend/production_floor/x.test.ts::시험 이름"}}`.

## 끝 확인 (원문을 보고)
내 몫 모자람 0 · `npm run check` · `npx vitest run tests/frontend/production_floor` · `python -X utf8 tools/qa/clean_area.py production_floor`(옮긴 이름을 아직 아무도 안 부른다는 말은 `startX` 에 한해 괜찮다).

## 돌려줄 것 (40줄 안)
새 파일과 줄 수 / 확인 원문 / `links.ts` 에서 고친 칸 / `main.ts` 가 부를 차례와 이름 / 일부러 다른 점 / 옛 결함 / 못 한 것.

## 나중에 더한 것
- 시험 도우미는 이제 실제 `static/js/foms/foms-write.js` 를 돌린다. 그래서 저장 요청은 기록에 `fetch` 로 남고, 답은 `{ok, kind, status, data, message}` 로 정리되어 온다. 시험 파일에서 따로 준비하지 않는다.
- 도면 펜이 내놓는 전역(`FomsPen` · `FomsPenTouch` · `FomsPenOwners`)은 `lib/pen-links.ts` 에서 찾는다. `links.ts` 는 300줄에 거의 찼다. 새 타입이 길면 제 묶음 폴더에 두고, 다른 부품이 정말 쓰는 것만 `links.ts` 에 더한다.
- `board().cfg` 는 모두가 같은 객체를 본다. parts 가 카드마다 `cfg.part` 를 잠깐 바꾸니, 파트는 쓸 때마다 읽고 미리 받아 두지 않는다.
- 옛 스크립트끼리 주고받던 `__FOMS_PROD_PARTS_BOUND` 의 함수는 `links.ts` 의 `hooks()` 로 읽고, 내놓을 때는 앞의 것에 더한다: `offer('__FOMS_PROD_PARTS_BOUND', { ...hooks(), syncTick }, { forOldScripts: true })`(flow 는 `flowWrote`). `static/js/foms/foms-floor-alarm.js` 가 `syncTick()` 을 부른다.
- 이미 옮긴 `frontend/production_floor/board/` 의 파일이 본보기다. 이름이 같은 도우미 함수를 또 만들기 전에 그 폴더와 `lib/` 를 grep 한다. 같은 묶음(`board`) 안의 순수한 도우미는 가져다 써도 된다.
- 끝 확인 때 고장 내 보기는 한 번이면 된다. 파일은 여섯 개 안팎, 합쳐 800줄 안쪽.
- 작업 시트 부품(`FomsProductionSheetPage` · `FomsSheetParts`)은 이제 `lib/sheet-links.ts` 에서 찾는다. 시트 · PC 시트 쪽 타입은 여기에 더한다. `links.ts` 는 287줄이다.
- board 묶음은 parts · modal · cancel · crew · give · finish · inspect-upload · inspect-photos · near · claim · swipe · viewer · zoom 이 모두 새 코드다. `modal()` 이 주는 객체의 `close` · `complete` 는 다른 부품이 감싸 바꾸니, 받아 두지 말고 쓸 때마다 `modal()?.close()` 꼴로 부른다.
- 문서 · 커밋 · 시험에 진짜 사람 이름을 쓰지 않는다(홍길동 · 김철수 · 이영희 또는 화면에 이미 있는 `시험…`).
- 이제 board 묶음 전부(sync · live · fresh 까지)와 `flow/` · `home/` 가 새 코드다. `links.ts` 는 297줄이라 **더하지 않는다**. 새 타입은 `lib/sheet-links.ts` 나 제 폴더에 둔다.
- 저장 요청이 `fomsMutationFetch` → `fomsWriteFetch` → `fetch` 차례로 나가던 것은 `lib/write.ts` 의 `write(url, body, 못읽었을때글?)` 를 쓴다(파일을 읽어 정말 같은지 본다).
- 도우미의 `log` 는 문서에 한 번 쏜 `foms:` 사건을 세 줄로 적는다. 도우미는 고치지 않는다.
- `npx vitest` 전체를 되풀이해 돌리지 말고 제 시험 파일만 돌리다가 끝에 한 번 전체를 돌린다.
- 이제 `common/`(lang · stylus-tap · row-return · while-shown)과 `actions/`(as-done · defect-report · rq-image)도 새 코드다. `write()` 는 넷째 인자로 헤더를 받는다.
- 푸시 · 커밋은 하지 않는다. `git checkout -- <파일>` · `git reset --hard` · `git add -f` · 강제 푸시 · `psql` 로 DB 고치기는 쓰지 않는다. 방금 고친 파일은 `git restore <파일>` 로 되돌린다.
- 함수 하나가 끝날 때마다 지시 글이 정한 메모 파일에 '끝난 것 · 다음 것'을 한 줄 적는다.
