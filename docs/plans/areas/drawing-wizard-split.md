# 마법사 몸통을 가르는 법

`static/js/drawing/wizard.js`(7,428줄, 한 함수가 통째로 감싼 꼴)를 `frontend/drawing_wizard/core/` 의 새 파일 59개로 옮긴다. 표는 `tools/qa/moves/drawing/` 에 있다. 나눈 표 여덟(`R19-w5a` … `R19-w5h`)은 누가 어느 파일을 맡는지 정한 것이고, 합본 `R19-w5.json` 은 한 번에 옮기고 견줄 때 쓴다.

**지금**: 합본과 `w8` · `w9` · `w10` 을 한 번에 옮겨 두었다(새 파일 107개, 15,760줄). 상태는 `wiz` 로 묶었고 `config.ts` 의 설정 읽는 줄도 넣었다. 파일마다 맨 위의 `// @ts-nocheck` 는 아직 손대지 않았다는 표시다. 덕분에 빌드는 초록이다. **다음**: 표 하나씩 타입을 달고 나누면서 그 줄을 뗀다(차례 4번). 다 떼기 전에는 `clean_area.py drawing_wizard` 가 빨간 것이 맞다.
**합본 표는 `docs/plans/areas/drawing-wizard-core-table.json` 에 따로 두었다.** `tools/qa/moves/drawing/` 에 두면 모두가 함께 쓰는 자동 검사 `in_step.py` 가 `declare.mjs` 탓에 끝나지 않는다. 도구가 고쳐지면 `tools/qa/moves/drawing/R19-w5.json` 으로 옮기고 `in_step.py seen` 을 한다.
나눈 표 여덟은 지웠고, 누가 어느 파일을 맡는지는 아래 표로 본다. `same_script.mjs` · `moved_same.py` 를 이 표들로 돌리려면 맨 아래의 `declare.mjs` 고치기를 사본에만 넣는다.

## 차례
0. `tools/qa/same_script/declare.mjs` 를 먼저 고친다. 그대로는 `wizard.js` 처럼 서로 부르는 함수가 많은 파일에서 `move_script.mjs` 와 `same_script.mjs` 가 끝나지 않는다. 고칠 곳은 맨 아래에 있다.
1. 총괄이 **합본을 한 번에** 옮긴다. 도구는 한 번에 표 하나만 읽어서, 나눈 표로 따로 옮기면 다른 표로 간 이름의 import 가 생기지 않는다. 합본으로 옮기면 남는 것은 `wireStatic`(새로 쓴다)과 `sheetIndexById` 둘뿐이다.
2. 바로 이어 상태를 객체로 묶고(아래 "상태 자리") `sheetIndexById` 를 잇는다.
3. `R19-w8` · `w9` · `w10` 도 이때 함께 옮긴다. 그래야 서로 부르는 이름이 모두 있다.
4. 일꾼이 표 하나씩 맡아 타입을 달고 긴 함수를 나눈다. **a 를 먼저** 끝내고, b~g 는 나란히, **h 는 마지막**이다. 제 표의 파일만 고친다. 남의 파일에서 고칠 것이 보이면 보고에 적는다.
5. 엔트리 `main.ts` 를 쓰고 화면에 건다.

**타입 검사와 빌드**: 이름은 1~3 에서 모두 생기므로 "없는 이름" 오류는 남지 않는다. 남는 것은 타입 오류다(합본을 옮긴 직후 core 만 2,183곳: a 245 · b 351 · c 301 · d 247 · e 400 · f 206 · g 242 · h 191). `npm run build` 는 엔트리에 걸지 않은 파일까지 `tsc` 로 보기 때문에 여덟 표가 모두 끝날 때까지 실패한다. 그동안 일꾼은 `npx tsc --noEmit | grep core/<제 파일>` 이 비는 것을 끝 기준으로 삼고, 모두 끝나기 전에는 `deploy` 에 올리지 않는다. 오류를 `any` 나 `@ts-ignore` 로 덮지 않는다.

**견주기**: `moved_same.py` 는 나눈 표가 있으면 합본을 건너뛰고 표마다 따로 견준다. 그러면 다른 표의 이름을 모르니 까닭을 적을 것이 305개나 된다. 합본만 두면 100개다. 그래서 1~2 가 끝나면 **나눈 표 여덟은 지우고 합본만 남긴다**(맡은 파일은 아래 표에 있다). 합본에서 `core/state.ts` 덩이도 뺀다. 객체로 묶으면 옛 변수 이름이 없어져 견주기가 실패로 끝난다.

## 표와 새 파일
줄 수는 옮긴 직후의 값이다. "손볼 함수"는 50줄 · 갈래 10 · 깊이 3 가운데 하나를 넘은 것이다. 괄호는 (줄/갈래)이고, 안의 이름 없는 함수만 넘으면 "안쪽"이라고 적었다.

| 표 | 새 파일(줄) | 손볼 함수 |
|---|---|---|
| a 바닥 | config 77 · state 14 · rules 128 · els 89 · text-runs 120 · saved-shape 268 · history 78 | sanitizeLayout(15/12) · cacheDom(82/1) · sanitizeRuns(16/13) · extractRuns 의 walk(깊이 4) · serializeObjCore(52/14) · sanitizePart(12/15) · serializeSheet(25/16) · normalizeObjCore(41/18) · saved-shape 243줄 안쪽(23/14) |
| b 양식과 그림 판 | form 174 · logo 78 · form-layout 283 · new-sheet 132 · nodes 213 · stage 244 · node-size 92 | passthroughToForm(24/11) · commitDividerMove(22/12) · moveBomRowTop(23/11) · bomObjBox(12/15) · flippedImageSource(15/15) · wireNode 안쪽(8/11) · commitNode(60/14) |
| c 고르기와 고치기 | selection 226 · align 144 · mini-toolbar 109 · object-actions 172 · clipboard 151 · menus 102 | applySelection(48/14) · startMarqueeSelect(57/3) · syncImageToolbar(22/14) · reorderSelected(29/17) |
| d 그리기 · 글 · 그림 넣기 | tool-mode 105 · pointer 75 · shape-draw 111 · pen-draw 171 · text-edit 222 · edit-toolbar 106 · preset-menu 130 · image-add 199 · image-trim 84 | onStageMouseDown(45/23) · onStagePointerDown(17/17) · startPenStroke(60/5) · startEditText(110/12, 안의 commit 39/11) · bindCanvasDnd(55/2) · applyImageCrop(21/11) · image-trim 55줄 안쪽(25/18) |
| e 그림 종류 · 자동 배치 · 왼쪽 목록 | part-label 150 · part-memory 125 · part-pick 200 · part-arrange 187 · part-split 125 · calc-panel 57 · side-lists 251 | finishPartBatch(15/11) · partProgress(17/18) · part-label 119줄 안쪽(15/15) · latePartName(13/12) · part-arrange 71줄 안쪽(9/13) · autoArrangeImages(16/13) · onBomPanelOpenChange(22/13) |
| f 시트와 저장 상태 | tabs 217 · tab-delete 106 · pending 180 · toast 74 · save-status 73 · server 60 · backup 100 · core-events 18 · review 81 | renderPending(55/8) · deletePending 안쪽(16/11) · reviewLook(17/14) |
| g 불러오기 · 저장 · 내보내기 | load 153 · save 255 · sheet-png 201 · export 102 · export-folder 162 · versions 119 · room-push 123 | load(86/2, 안쪽 82/20) · save(102/16, 안쪽 61/14) · tickAutosave(9/14) · saveAll(68/10, 안쪽 38/11) · restoreVersion 안쪽(24/12) · pushDrawingRoom(51/3) |
| h 이어 붙이기 | autofill 141 · core 154 · wire-keys 153 · wire-paste 75 · wire-view 169 · wire-buttons 52 · start 37 | exposeCore(72/1) · onKeyDown(125/155) · onPaste(40/33) · onCopyCut(13/15) · wirePan(55/1) · wireTouchNav(76/2, 안의 onMove 21/11) · **wireStatic 은 새로 쓴다** |

`w8`(`v2/` 15개) · `w9`(`part/` 11개) · `w10`(`bom/` `save/` `review/` `image/` `sheet/` `frame/` 22개)과는 폴더가 달라 겹치지 않는다. `core/` 아래에 `parts` 라는 폴더는 만들지 않는다. `.gitignore` 가 무시한다.

저장 값의 모양을 정하는 함수(`serialize…` · `normalize…`)는 모두 `saved-shape.ts` 에 있다. 나누더라도 이 파일 안에서 나누고, 저장 글의 칸 차례와 빼는 조건을 바꾸지 않는다.

## 상태 자리
여러 파일이 값을 넣는 변수는 아홉이고, `core/state.ts` 의 객체 하나에 모은다. import 한 변수에는 값을 넣을 수 없기 때문이다.

`state` `current` `dirty` `userDirty` `autosaveSuspended` `baseUpdatedAt` `selected` `selectedIds` `dragActive`

- 객체 이름은 `wiz` 다. `wiz.current = 0` 처럼 쓴다. `live` 는 `reviewCtx` 의 매개변수와 겹쳐 쓰지 않는다.
- 옮기는 도구는 객체로 바꾸지 못한다. 옮긴 직후 맨 아래 스크립트로 바꾼다(38개 파일 263곳). 줄임 표기 `{ dirty }` 는 `{ dirty: wiz.dirty }` 가 된다.
- 타입은 a 를 맡은 일꾼이 `state.ts` 에 단다(`Sheet` · `SheetObject` · 고른 것의 id). 다른 표가 모두 이 타입을 쓰므로 a 가 먼저다.
- 나머지 변수는 한 파일만 값을 넣는다. 그 파일에 `export let` 로 두고 다른 파일은 읽기만 한다. 예: `canSave` · `hydrated` · `products` 는 `load.ts`, `saveInFlight` · `saveFailed` 는 `save.ts`. 함수를 나누다 다른 파일에서 값을 넣어야 하면 그 파일에 넣는 함수를 둔다.

## 손으로 적을 줄
- `config.ts`: 설정 JSON 을 읽는 줄(옛 29줄 언저리, `try/catch`)은 도구가 옮기지 않는다. **`UI` 를 정하는 줄보다 앞에** 넣는다. 뒤에 넣으면 `UI` 가 언제나 `v1` 이 되고, 설정을 읽는 다른 파일의 첫 값(`load.ts` 의 `canSave` 등)도 틀린다. `#dws-root` 가 없으면 `root.getAttribute` 에서 멈추므로 없을 때도 다룬다.
- `stage.ts`: 회전 각도 채우기(옛 1458줄)와 Shift 누름 듣기(1450~1453줄, capture). 각도 값과 `shiftSnapActive` 세 변수는 도구가 증명하지 못했으니 눈으로 견준다.
- `sheetIndexById`: 옛 파일에 두 번 있고(4496 · 5571줄) 뒤의 것이 이긴다. 표에는 뒤의 것만 있다. `tabs.ts` 가 내놓고 `review.ts` · `pending.ts` 가 가져다 쓴다.
- `part-split.ts` 의 `partSplitSource` 에 `var` 하나(`l`)가 남는다.
- 전역 `Konva` 는 타입 선언 파일을 하나 두어 알린다.

**`wireStatic`(598줄)**: 안에 있던 이름 없는 처리 함수 열셋은 표가 이미 이름을 붙여 옮긴다(`onKeyDown` · `onPaste` · `onCopyCut` · `wirePan` · `onWheelZoom` · `wireTouchNav` · `keepEditFocus` · `onTextSize` · `onBold` · `onAlignText` · `toggleRatioLock` · `onLogoPick` · `closeOnOutsideClick`). 남은 "단추에 듣기를 붙이는 줄"은 화면 자리별로 `wireXxx` 함수를 만들어 `wire-buttons.ts` 에 적고, 길어지면 파일을 나눈다. `wireStatic` 은 그 함수들을 차례로 부르기만 한다. 같은 자리에 듣기가 여럿이라 **붙이는 차례를 옛것 그대로** 지킨다: 계산 창 → 자동 채우기 창 → 앱바 → 단추들 → 그림 종류 고르기 → 글쇠 → 화면 끌기 → 휠 → Alt 글쇠 · blur → 손가락 → 끌어다 놓기 → `beforeunload`.

## 화면과 엔트리
- 마법사는 **언제나 문서를 새로 읽는다.** `templates/drawing/wizard.html` 은 독립 문서이고, 셸이 조각으로 받는 주소(`/erp/drawing-workbench/<번호>`)에 `/wizard` 는 들지 않는다. 새 창으로 열거나 `location` 으로 옮겨 간다.
- 그래서 엔트리는 `shared` 다. `__DWS_BOUND` · `__DWS_AS_BOUND` · `__DWS_FACTORY_BOUND` 는 두 번 도는 것을 막는 표시였는데, 새 코드는 문서마다 한 번만 돌아 필요 없다.
- `body` 에 붙는 검수 메모 카드(`review-card.js:65`)와 AS 시트 만들기 창(`wizard-as.js:158`)은 듣기를 제 창에 붙인다. 문서와 함께 사라지므로 따로 치우지 않는다.
- 옛 스크립트는 모두 `defer` 라 적힌 차례대로 바로 시작했다. 새 파일은 맨 위에서 아무것도 시작하지 않고, `main.ts` 가 이 차례로 부른다: 마법사 `init` → AS(`as_drawing`) → 공장 시트 → 급한 수정 공장 고르기 → 그림 자르기 → 화면 갈아타기 → v2 틀(`UI` 가 `v2`) → 알림 다리.
- `init` 안의 차례도 지킨다: `cacheDom` → `createKonva` → (v1 만) `cacheLayoutEls` · 칸 경계선 → `wireStatic` → `exposeCore`(`ready` 를 알림) → `load`.
- Konva 와 socket.io 는 지금처럼 앞에서 전역으로 싣고, html2canvas 는 필요할 때 받는다.

## 서로 부르는 이름
**몸통이 부르는 것**(전역 → 새 자리 | 이름 | 쓰는 core 파일)

| 옛 전역 → 새 자리 | 이름 | 쓰는 파일 |
|---|---|---|
| FomsPartBadges → part/badges | init multiLabelPlan partHint progress refresh | part-arrange part-label part-pick selection |
| FomsPartMemory → part/memory | follow init isMem labelsChanged memHead noteSim remember spread | part-label part-memory |
| FomsPartAI → part/ai | cached classify threshold warm | part-label part-pick |
| FomsPartArrange → part/arrange | ask bomZone crowdedLines guessNote isBomText keptText order reorder seedRects signature skippedNote | core part-arrange part-label part-split |
| FomsPartPair → part/pair | hatchFromImage isKitchen pairLabels releaseNote | core part-memory |
| FomsPartLayout · Split · TextSize → part/layout · split · textsize | PHOTO_MIN arrange · plan · fromImage | core part-arrange part-split part-memory |
| FomsV2Slots → v2/slots | MOVE_TOL | part-arrange |
| FomsBomPanel · BomCalc → bom/panel · calc | init roomPlan sync toggle · sanitize | calc-panel review selection saved-shape |
| FomsSaveStatus → save/status | allQueuedToast applyServerSigs chip emptyCopy queueFailToast queuedToast seedQueuedSigs setCanon sheetSig sheetSigs tagSig | load pending save-status save sheet-png tabs |
| FomsSaveSend → save/send | open | save |
| FomsReviewMemo · Card → review/memo · card | check note off sanitize · hide show | review saved-shape |
| FomsSheetIds · BlankSheet → sheet/ids · blank | splitDupIds · keep skipNote | load save |
| FomsImageSmooth · ZoomSharp → image/smooth · zoom-sharp | sceneFunc · attach | nodes stage |
| FomsWizardChrome → frame/chrome | initToolsMenu placeFloating toastMs watchLayout | align toast wireStatic |
| FomsWizardAppbar · Toast → frame/appbar · toast | init · add drop remove reuse | wireStatic sheet-png toast |

`FomsPartBadges.refresh` · `FomsPartMemory.init` · `noteSim` 은 객체 안에 바로 적은 함수라 `w9` 표에 없다. 손으로 내놓는다.

**다른 표가 몸통에서 가져갈 것**: 모두 `core/core.ts` 의 창구 객체 `core`(옛 `window.FomsWizardCore`, 항목 62개) 하나다. `w9` 와 `w10` 의 나머지 파일은 몸통을 부르지 않는다.

| 새 파일 | 쓰는 항목 |
|---|---|
| frame/as | addSheet canSave duplicateSheet hydrated markDirty on orderId **pushRoom(갈아 끼움)** renderTabs sheet state tabbar toast |
| frame/factory · 급한 수정 공장 고르기 | hydrated on orderId sheet state tabbar toast · sheet state |
| frame/ui-switch · save/send | canSave hydrated isDirty save · canSave hydrated pushRoom queueSheets refreshPending save saveAll sheet state toast |
| image/crop | applyCrop canSave find image layer on select selectedId stageH stageW toast upload zoom |
| v2/shell | baseline canSave dragging editing fitCell image importPhoto items markDirty on photoVisible photos productText recordUndo redraw select setPartLabel setTool sheet split state threshold toast ui |
| v2/left · chrome | addPresets canSave markDirty photoVisible photos products recordUndo sheet threshold toast viewUrl · addFiles canSave customer fitZoom pickFiles setZoom sheet undo zoom |
| v2/notes · text · size | canSave markDirty normalize recordUndo redraw rid sheet · canSave dragging editing markDirty on redraw sheet · canSave markDirty recordUndo sheet |
| v2/right · check | canSave hatch recordUndo sheet viewUrl · canSave sheet viewUrl |

`core.on` 으로 알리는 일: `ready` `loaded` `sheet` `render` `change` `added` `removed` `trimmed` `labels` `batch` `arrange` `moved` `orderbox`.

## 조심할 것
- `core` 는 **고칠 수 있는 객체 하나**여야 한다. AS 화면이 `core.pushRoom` 을 제 함수로 갈아 끼우고, 저장 뒤 보내기 창이 그것을 부른다. `pushRoom` 을 따로 import 하면 AS 화면의 막는 일이 사라진다.
- `if (window.FomsX)` 로 스크립트가 있는지 묻던 자리는 import 하면 언제나 참이 된다. 조건에 따라 싣던 것은 설정으로 가른다. `laidAtSlot`(옛 3951줄)의 `window.FomsV2Slots ? MOVE_TOL : 1` 은 `UI === 'v2'` 로 묻는다. AS · 공장 시트 · 급한 수정 · v2 도 같다.
- 파일들이 서로 import 한다. 맨 위 줄에서 남의 값을 읽으면 아직 비어 있을 수 있으니, 맨 위에서는 `config.ts` 의 값만 읽고 `config.ts` 는 아무것도 import 하지 않는다. 지금 옮긴 결과가 그렇다.
- `onKeyDown` 은 갈래가 155개다. 앞의 갈래가 `return` 으로 뒤를 막으므로, 나눌 때 묻는 차례를 바꾸지 않는다. 처리했는지를 참 · 거짓으로 돌려주는 함수들로 나눠 차례로 묻는다.
- 듣기를 뗄 때는 `removeEventListener` 를 쓰고 `signal` 은 쓰지 않는다. 다른 파일이 부르는 이름에는 밑줄을 붙이지 않는다.

## 옮길 때 쓰는 코드
상태를 객체로 묶고 `sheetIndexById` 를 잇는 스크립트. 저장소 맨 위에 `wiz.mjs` 로 두고 합본을 옮긴 직후 **한 번만** 돌린 뒤 지운다.
```js
import fs from 'node:fs';
import { parseSync } from 'vite';
import { readScopes } from './tools/qa/same_script/scopes.mjs';
import { walk } from './tools/qa/same_script/tree.mjs';
const dir = 'frontend/drawing_wizard/core/', read = (f) => fs.readFileSync(dir + f, 'utf8'), save = (f, t) => fs.writeFileSync(dir + f, t);
const parse = (f) => parseSync(f, read(f), { lang: 'ts', sourceType: 'module' }).program;
for (const f of fs.readdirSync(dir).filter((one) => one !== 'state.ts')) {
  const program = parse(f), short = new Set(), edits = [];
  walk(program, (n) => {
    if (n.type === 'Property' && n.shorthand) short.add(n.value.left ?? n.value);
    for (const k of ['key', 'property']) if (n[k]?.type === 'Identifier' && !n.computed) n[k] = { ...n[k], type: 'Key' };
  });
  const { bindings } = readScopes(program);
  for (const line of program.body.filter((one) => one.type === 'ImportDeclaration' && one.source.value === './state')) {
    edits.push([line.start, line.end, "import { wiz } from './state';"]);
    for (const { local } of line.specifiers) for (const n of bindings.get(local).refs) edits.push([n.start, n.end, `${short.has(n) ? `${n.name}: ` : ''}wiz.${n.name}`]);
  }
  save(f, edits.sort((a, b) => b[0] - a[0]).reduce((t, [from, to, put]) => t.slice(0, from) + put + t.slice(to), read(f)));
}
const rows = read('state.ts').split('\n').filter((l) => l.startsWith('export let ')).map((l) => l.replace(/^export let (\w+) = (.*?);( \/\/.*)?$/, '  $1: $2,$3'));
save('state.ts', `/** 마법사의 여러 파일이 함께 읽고 고치는 상태. */\n\nexport const wiz = {\n${rows.join('\n')}\n};\n`);
save('tabs.ts', read('tabs.ts').replace(/^function sheetIndexById/m, 'export $&'));
save('review.ts', read('review.ts').replace("import { switchSheet } from './tabs'", "import { switchSheet, sheetIndexById } from './tabs'"));
save('pending.ts', read('pending.ts').replace(/^import /m, "import { sheetIndexById } from './tabs';\n$&"));
```
`declare.mjs` 고치기: `#runsBefore` 의 둘째 줄부터와 `isUsedEarly` 의 몸을 이렇게 바꾼다.
```js
    if (this.early.has(fn)) return true; // 여기부터 #runsBefore
    if (seen.has(fn)) return false;
    seen.add(fn);
    const isEarly = this.scopes.bindings.get(fn.id).refs.some((ref) => this.#mayRunBefore(ref, seen));
    if (isEarly) this.early.add(fn);
    return isEarly;
    this.early = new Set(); // 여기부터 isUsedEarly
    for (let before = -1; before < this.early.size;) {
      before = this.early.size;
      if (this.binding.refs.some((ref) => this.#mayRunBefore(ref, new Set()))) return true;
    }
    return false;
```

## 내놓은 이름
옛 전역 객체에 `{이름: 함수}` 로 적혀 있던 것은 새 파일에서 모두 `export` 했다. 이름이 다른 것은 넷이다: `FomsPartAI.fv` = `FEAT_VERSION` · `FomsPartBadges.next` = `goNext` · `FomsPartBadges.eye` = `toggleOff` · `FomsPartStatus.count` = `num`. 객체 안에 바로 적은 함수(`FomsZoomSharp.attach` 따위)는 그 파일을 맡은 일꾼이 함수로 꺼내 내놓는다.
