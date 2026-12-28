# 설치 시공비 탭: 남은 조각을 옮기는 지도

## 1. 뼈대가 하는 일
- `frontend/crew_pay/main.ts` 가 탭을 켠다. createTab → readAddress → listenToTable → (여기에 조각을 끼운다) → loadWhenActive → stopWhenRemoved.
- 조각 하나는 `export function xxxPart(tab: Tab): Parts['xxx']` 로 만들고, main.ts 에서 `tab.parts.xxx = xxxPart(tab)` 로 끼운다. 자리는 `tab/parts.ts` 에 있고, 아직 안 끼운 자리는 아무 일도 하지 않는다.
- 옛 `bindFilters → bindDetail → bindSettings` 차례대로 listenToTable 바로 뒤에서 잇는다. close·charts 처럼 그릴 때 스스로 잇던 것도 옛 시점을 확인하고 잇는다.
- 서로 물고 도는 것만 `tab.parts` 로 부른다. 나머지는 바로 import 한다. `parts.ts` 는 `Tab` 을 몰라야 한다(순환 import 가 된다).
- document · window 에 단 귀는 떼는 함수를 `tab.stops` 에 넣는다(detail 4개, charts resize 1개, settings beforeunload 1개).
- 조각만 쓰는 상태는 `state.ts` 에 넣지 말고 그 조각 안의 변수나 `WeakMap<Tab, …>` 에 둔다. 둘 넘는 조각이 함께 쓰면 작은 파일을 따로 만든다.
- 서버 답의 형은 `tab/types.ts` 에 이어 적는다.

## 2. 옛 이름 → 새 이름 (이미 있으니 다시 만들지 않는다)
| 새 파일(tab/) | 이름 |
|---|---|
| words.ts | won signed netPay units unitsExact shortDay weekday 그대로 · dayMin→dayMinimum · dayMinText · monthLabel · kstDay→koreanDay · monthOk→isMonth · defaultMonth→lastMonth · daysInMonth · parseWon→readWon · parseNum→readDecimal · sitesText · TAX_LABELS TAX_CHIPS TAX_NOTES |
| dom.ts | el→make · add · chip · orderLink · q(이름)→need(root, 이름) 또는 slot(이름) · hide(node, x)→`node.hidden = x` |
| number-box.ts | numFormat→withCommas · numValue→numberIn · numBind→groupDigits · numSet(칸, 값)→`칸.value = withCommas(값)` |
| fields.ts | input('text')→textInput · input('date')→dateInput · input('num')→numberInput · input('num', …, true)→plainNumberInput · textarea→textArea · field · fieldHelp |
| server.ts | request(성공이면 답 전체, 실패면 RequestFailed 의 status·body) · NETWORK_MESSAGE→OFFLINE |
| state.ts | ctx→tab · filterState→filtersOf · canWrite · findPerson→personOf · closeSay→sayClosing · isYearView→`state.mode === 'year'` · closeMonth→`state.month` · isAdmin→`tab.isAdmin` |
| toast.ts · address.ts · draw.ts · load.ts | toast(ctx, 글)→toast(tab.root, 글) · urlSync→syncAddress · redrawList→drawTable · redraw→drawAll · ctx.reload()와 P.reload→reload(tab) |
| dialog.ts | openDialog: sub→context(줄은 글 또는 `{ bold, text }`) · askReason: sub→context, line→hint |

- 상태: seq→loadNumber · urlPicked→pickedFromAddress · closeMsg→closeMessage · 나머지는 그대로. ctx.els→tab.boxes(msg→message, kpis→totals, workersPop→workersList) · ctx.urls→tab.urls · ctx.year→tab.year.
- tab.urls 에는 ticks·checks·closings·statements·export 주소도 있다. `data-settlement-ip-manual-api` 는 없으니 detail-manual 이 직접 읽는다.

## 3. 이음 자리 (옛 이름 → tab.parts)
syncFilters→filters.sync · renderKpis→totals.draw · renderRows→table.drawMonth · renderYearRows→table.drawYear · markOpenRow→table.markOpen · renderClose→closing.draw · renderCharts→charts.draw · openPanel→detail.open · renderPanel→detail.draw · closePanel→detail.close · syncPanelTop→detail.placeTop · showIssues→issues.show({worker, orderId, itemRef}) · loadIssues→issues.load · hideIssues→issues.hide · openAsConfirm→issues.confirmVisit · openSettings→settings.open

## 4. 몫 나누기 (줄 수는 옛 파일)
| 몫 | 옛 조각(줄) | 새 파일(tab/ 아래) | 채울 자리 | 먼저 끝나야 할 몫 |
|---|---|---|---|---|
| 가 665 | rows 299 · kpis 87 · close 279 | table/rows.ts table/year-rows.ts table/people.ts(visiblePeople pickedPeople ipMoney ipPartial ipGroupKey) table/totals.ts closing/check-cell.ts(decoratePerson) closing/notices.ts(blockText noticeText noticesOf) closing/actions.ts(bindClose actButton) | table, totals | 없음 |
| 나 675 | filters 193 · footbar 186 · statement-img 296 | filters/part.ts filters/workers.ts closing/bar.ts(renderClose) closing/excel.ts statement/canvas.ts statement/save.ts | filters, closing | 가 |
| 다 563 | settings 148 · settings-rules 267 · settings-phone 90 · settings-regions 58 | settings/part.ts settings/rules.ts settings/phone.ts settings/regions.ts | settings | 없음 |
| 라 667 | settings-extra 270 · extra 152 · override 245 | settings/workers-box.ts settings/freight-box.ts settings/as-box.ts entries/extra.ts entries/catalog.ts(loadCatalog) entries/override.ts(openFix dayFixButton lineFixButton) | 없음(바로 import) | 다 |
| 마 676 | issues 237 · issues-fix 293 · issues-fix2 128 · issues-region 18 | issues/part.ts issues/visit.ts(openAsConfirm) issues/fix.ts issues/fix-kit.ts issues/pickers.ts issues/settings-cache.ts(ipSettings) | issues | 라 |
| 바 549 | detail-edited 50 · detail-manual 272 · advance 227 | panel/edited.ts panel/manual.ts panel/manual-dialog.ts panel/advance.ts panel/small-table.ts(detTable ownDetTable placeRow dayRange) | 없음 | 가 |
| 사 636 | detail-as 82 · detail-pending 49 · detail-picks 207 · detail-remake 186 · detail-check 112 | panel/as-cell.ts panel/pending.ts panel/picks.ts panel/remake.ts panel/ticks.ts | 없음 | 마 · 바 · 아 |
| 아 381 | charts 290 · adjust 91 | charts/part.ts charts/bars.ts panel/adjust.ts | charts | 가 |
| 자 756 | detail 202 · detail-cells 299 · inquiry 255 | panel/part.ts panel/place.ts panel/cells.ts panel/day-table.ts panel/inquiry.ts | detail | 라 · 마 · 바 · 사 · 아 |

- 차례: ① 가 + 다 → ② 나 + 라 + 바 + 아 → ③ 마 → ④ 사 → ⑤ 자. 한 줄에 적은 것은 함께 해도 된다. 다만 `parts.ts` · `types.ts` · `main.ts` · `support.ts` 는 모두가 만지니 제 줄만 더하고, 총괄이 합친다.
- 새 파일 이름은 권하는 이름이다. 300줄이나 함수 50줄을 넘으면 더 나눈다.

## 5. 몫을 넘나드는 함수
- manualSum(detail-manual, 세 줄)은 rows·charts·detail 이 함께 쓴다. '가'가 `tab/sums.ts` 로 먼저 옮긴다.
- inquiryGuard(inquiry)는 '확인 끝' 칸이 쓴다. '가'가 딸린 refresh·mine 과 함께 `tab/inquiry-list.ts` 로 옮기고, '자'는 그것을 가져다 쓴다. 받아 둔 문의 목록(ctx.inq)도 거기에 둔다.
- 엑셀(downloadExcel)과 명세서(runStatementImages)는 close 가 부르지만 '나'에 있다. '가'는 그 두 단추만 비워 두고, '나'가 actions.ts 에 잇는다.
- ipSet(받아 둔 설정)은 issues-fix 가 채우고 detail-cells·detail-picks 가 읽는다. `issues/settings-cache.ts` 하나로 모은다. settings-rules·settings-phone 의 `P.ipSet` 은 이름만 같은 다른 것(설정 화면 도우미)이다.
- issues-region 은 ipFixCell 을 감싸 NO_REGION 을 FREIGHT_HELD 처럼 고치게 한다. fix.ts 안의 갈림 하나로 합친다.
- detail-remake 는 pickMarks(detail-picks)·panelState(adjust)·decoratePerson(close)를 감싸 재시공 표시를 덧붙인다. 새 코드에서는 감싸지 않고, 그 세 함수가 panel/remake.ts 의 함수를 바로 부르게 한다. 그래서 '사'가 '가'와 '아'의 파일도 한 줄씩 고친다. 그전까지는 재시공 줄이 든 자료로 표를 견주지 않는다.
- 재시공 칩은 색 이름이 'remake' 다. `dom.ts` 의 ChipTone 에 '사'가 더한다.
- issues 의 `P.onIssuesView` 는 만드는 곳이 없다. 옮기지 않고 보고에 적는다.

## 6. 시험과 표
- `tests/frontend/crew_pay/support.ts` 가 옛 스크립트 34개를 싣던 차례대로 띄우고 새것과 견준다. 제 조각을 끝내면 `NOT_MOVED` · `NOT_MOVED_ATTRIBUTES` · `NOT_MOVED_REQUESTS` 에서 제 이름이 적힌 줄을 지운다. 두 조각이 적힌 줄은 나중 조각이 지운다. 마지막에는 세 상수가 비고, 상수도 지운다.
- 시험은 `openBoth(…)` 로 둘을 띄워 같은 것을 누르고 `outcomeOf` 를 견준다. 옛 함수 하나만 볼 때는 `loadOld().run('옛 이름', …)`.
- 표는 몫마다 따로 만든다(`tools/qa/moves/crew-pay/R6-c6-<몫>.json`). `"after": ["R6-c6.json"]` 을 적고, 앞 몫의 이름을 쓰면 그 표도 적는다. 함수와 `var` 만 적을 수 있고, `P.` 로 단 상수는 적지 못한다.
- 옛 js·css 를 새 파일로 잇는 `assets` 는 이번 표에 네 개만 있다. 제 옛 js 를 제 표의 `assets` 에 `dist/crew-pay.js` 로 적는다. CSS 는 이번에 모두 옮겼다.
- clean_area 의 '쓰는 화면이 없는 클래스' 지적은 그 클래스를 그리는 조각이 들어오면 줄어든다. 다 끝난 뒤에도 남으면 옛 코드도 안 쓰던 클래스다.
