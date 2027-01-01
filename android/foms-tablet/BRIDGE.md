# 앱 ↔ 웹 다리 규약 (proto 1)

공장 태블릿 앱(ShellActivity WebView)과 ERP 생산 화면 웹 펜 사이의 약속이다. 앱 쪽 Kotlin 과 웹 쪽 `static/js/production/foms-production-pen-native.js` 는 이 문서 하나를 따른다. 바꿀 때는 양쪽을 한 PR 로 고친다.

## 켜지는 조건
- 앱이 문서 시작 때 `window.FomsTabletApp = {proto: 1, app: '<versionName>'}` 를 넣는다(ERP 두 출처만).
- 웹은 `window.FomsTabletApp && window.FomsTabletApp.proto === 1` 일 때만 native 파일을 받고 다리를 연다. 크롬에서는 아무것도 바뀌지 않는다.
- 웹이 `hello` 를 보내고 앱이 `ready` 로 답한 뒤에만 앱이 펜을 가로챈다. `ready` 가 없거나 proto 가 다르면 지금 웹 펜 그대로다.

## 웹 → 앱
`FomsTabletNative.postMessage(JSON 문자열)`. 기존 `'print'` 글자 그대로의 메시지는 따로 남아 있다.

| t | 칸 | 언제 |
|---|---|---|
| hello | proto | native 파일이 켜질 때 한 번 |
| open | rect{x,y,w,h}(CSS px, 쓰는 층 svg 의 getBoundingClientRect), clip{x,y,w,h}(rect 가운데 그림 칸에 보이는 부분, 0.3.7+), dpr, base_w, base_h, tool, color, width, alpha, gate{on,off,confirm,revive_px,stitch_ms,stitch_px}(펜 문턱, 0.3.8+ · stitch_ms · stitch_px 는 0.4.0+ — 아래 "펜 문턱") | 쓰기 화면이 열릴 때 |
| rect | rect, clip, dpr | 확대 · 이동 · 창 크기가 바뀔 때(rAF 로 견줘 바뀔 때만) |
| tool | tool, color, width, alpha | 도구 · 색 · 굵기를 바꿀 때 |
| lock | on(bool) | 저장 중 · 묻는 창이 떠 있을 때 on — 앱은 펜을 웹으로 넘긴다 |
| ack | id | stroke 를 objs 에 넣고 SVG 를 붙여 화면에 그려진 다음 프레임(rAF 두 번) |
| close | — | 쓰기 화면이 닫힐 때 |

tool 값: `pen` · `marker` · `arrow` · `eraser` · `text`(웹 pen-ink.js 의 이름 그대로).

### 파일 저장 save (0.4.3, `save/PageSave.kt`)
`{t:'save',name,data}` — data 는 `data:<mime>;base64,…`. 웹 코드가 부르지 않는다. 앱의 문서 시작 스크립트가 `<a download>` 의 blob: · data: 누름을 잡아 보낸다. 앱은 Download 폴더에 저장하고 알림을 띄운다. https 주소는 예전처럼 DownloadManager 가 받는다.

## 앱 → 웹
`webView.evaluateJavascript("window.FomsTabletApp.recv(" + JSON + ")")` — ERP 출처 페이지일 때만 부른다.

| t | 칸 | 뜻 |
|---|---|---|
| ready | proto, app | hello 에 대한 답 |
| stroke | id(정수, 앱이 늘림), pts[[x,y],...] | pen · marker 획 하나. 기록 좌표(base_w 기준, 소수 한 자리, 0~base 로 자름). 웹은 지금 펜 길과 똑같은 obj 를 만든다 |
| feed | kind(down/move/up), x, y(CSS px, 화면 기준 clientX/Y) | arrow · eraser · text 일 때. 웹은 지금 down/move/up 에 넘긴다 |
| diag | strokes[...] | 획 요약 묶음(1~20획, 2초에 한 번까지). 웹이 POST /api/production/pen-log 형식으로 보낸다 |

## 펜 문턱 (open 의 gate, 0.3.8+)
웹 한 곳(pen-native.js 의 `GATE`)에서 늘 보낸다. 옛 앱(0.3.7 까지)은 모르는 칸이라 무시하니 proto 는 그대로 1 이다(올리면 옛 앱 다리가 꺼진다).
앱은 open 을 받을 때마다 이 값으로 PenGateConfig 를 만들고, 펜을 새로 댈 때 바꿔 쓴다(획 도중에는 안 바꾼다).

| 칸 | 기본 | 뜻 |
|---|---|---|
| on | 0.09 | 이 필압 이상이 나오면 획 후보가 된다 |
| off | 0.09 | 살아난 뒤 이 값 아래면 보류(끝 꼬리) |
| confirm | 0.2 | 이 값 이상이 나와야 그린다(뜬 펜 가짜 선 막기) |
| revive_px | 0 | 힘이 빠졌다 다시 누르면 선을 끊고 새 선을 연다(12-17). 보류 경로가 이 px 이하면 옛날처럼 잇는다. 0 = 늘 끊음, 윗한도 400 |
| stitch_ms | 0 | 이어 붙이기 시간(0.4.0+, 아래 "이어 붙이기"). 앞 펜 UP 뒤 이 ms 안에 다시 닿아야 잇는다. 0 = 끔, 0~400 |
| stitch_px | 0 | 이어 붙이기 거리(0.4.0+). 앞 획 마지막으로 그린 점에서 이 px(화면) 안에 닿아야 잇는다. 0 = 끔, 0~80 |

칸이 빠지면 그 칸만 앱 기본값, 숫자가 아니거나 규칙(0 < off ≤ on ≤ confirm ≤ 1, 0 ≤ revive_px ≤ 400, 0 ≤ stitch_ms ≤ 400, 0 ≤ stitch_px ≤ 80)에 어긋나면 통째로 앱 기본값을 쓴다. stitch_ms 는 반올림해 정수 ms 로 쓴다.

### 이어 붙이기 (0.4.0)
12-19 올도큐브 iPlay 60 Pad Pro(t1201)에 손바닥을 반쯤 대고 쓰면, 펜을 누르고 있는데도 기기가 획 중간에 UP 을 보냈다. 다시 닿은 조각 가운데는 최대 필압이 0.075~0.195 뿐이라 confirm(0.2)을 못 넘고 버려진 것이 있었다. confirm 은 뜬 펜 가짜 선(최대 0.094~0.113) 때문에 낮출 수 없어서, 앞 선에 바로 이어지는 조각만 확정을 건너뛴다.

- 잇는 조건: stitch_ms · stitch_px 가 둘 다 0 보다 크고, 바로 앞 조각이 저장됐고(버려졌으면 안 잇는다), 같은 도구 · 색 · 굵기이며, 새 펜 DOWN 이 앞 펜 UP 뒤 stitch_ms 안, 앞 획 마지막으로 그린 점에서 stitch_px 안이다(경계 값 포함). 선을 그리는 도구(펜 · 형광펜)만 잇고 지우개와 글(text)은 그대로다.
- 이은 조각은 on · confirm 을 건너뛰고 off 이상 표본이 처음 나올 때 바로 그린다. 그 앞의 약한 표본(필압 0 포함)은 버린다. 살아난 뒤 꼬리 · 끊기 규칙은 그대로다.
- 이은 조각은 앞 획 마지막으로 그린 점에서 시작해 틈 없이 그린다. 앞 획은 지금처럼 펜을 떼는 즉시 보내고, 이은 조각은 그 끝 점에서 시작하는 새 stroke 로 따로 보낸다(웹에서 되돌리기는 조각마다 한 번).
- 앞 획 없이 새로 그은 획은 예전 규칙 그대로라, 최대 0.11 짜리 뜬 펜 선은 여전히 버린다.
- 기본은 꺼짐이다. 기기에서 upms · jump(아래 요약)를 재 본 뒤 웹이 켠다.

## 펜 점 단위 녹화 rec (0.4.2, `rec/`)
ready 에 `rec:1` 이 있으면 앱이 녹화를 안다. 설계서 docs/specs/2026-12-20-tablet-pen-raw-recording_SPEC.md. 잉크 화면(open)이 닫혀 있어도 동작한다.

| 방향 | 메시지 | 뜻 |
|---|---|---|
| 웹→앱 | `{t:'rec',op:'start',max_s}` | 켠다(기본 120초 · 한도 300초). 이미 켜져 있으면 무시하고 state 만 다시 보낸다 |
| 웹→앱 | `{t:'rec',op:'step',n}` | 띠의 [다음] 표시 1..9 (M 줄 코드 20) |
| 웹→앱 | `{t:'rec',op:'stop'}` | 멈춘다 |
| 웹→앱 | `{t:'rec',op:'pull',seq}` | 조각 하나를 달라 |
| 웹→앱 | `{t:'rec',op:'drop'}` | 조각을 지운다 |
| 앱→웹 | `{t:'rec',op:'state',on,sid,rows,ms,chunks,why}` | 켤 때 · 멈출 때 · 켜진 동안 1초마다 · 조각이 다 만들어졌을 때 |
| 앱→웹 | `{t:'rec',op:'chunk',sid,seq,total,rows,gz}` | gz = gzip → base64(줄바꿈 없음). rows = 그 조각 글의 줄 수(첫 조각은 H 줄 포함) |
| 앱→웹 | `{t:'rec',op:'err',code}` | 예: `no_chunk` |

멈춘 까닭 why: `user` · `time` · `full`. 줄 칸(E · P · M)과 M 코드 표는 `rec/RecFormat.kt` 머리 주석이 정본이다.
조각은 메모리에만 있다(앱이 죽으면 사라진다). 진단 화면(MainActivity)에서도 같은 고리로 적는다.

## 쓰던 내용 지키기 (0.4.5)
- 웹 화면은 저장하지 않은 내용이 있는지 `window.fomsUnsaved = {이름: function () { return true/false; }}` 에 걸어 둔다. 화면을 떠나거나 저장이 끝나면 false 를 돌려줘야 한다.
- 앱은 '뒤로' · 서버 바꾸기 전에 이것을 물어, 하나라도 참이면 "쓰던 내용이 아직 저장되지 않았어요. 나갈까요?" 를 띄운다. 1.5초 안에 답이 없으면 화면이 멈춘 것으로 보고 그렇게 알린다. 새 버전 알림도 쓰는 중이면 5분 뒤로 미룬다.
- 직원이 [나가기]를 누르면 앱이 `window.FomsTabletApp.leavingAt = Date.now()` 를 적는다. 웹(`static/js/runtime/erp-shell.js`)은 3초 안이면 같은 것을 또 묻지 않는다.

## 화면이 죽거나 멈췄을 때 (0.4.5)
앱이 화면을 스스로 다시 띄우고 보던 주소로 돌아간다(1분 안에 또 그러면 생산 첫 화면으로). 기록은 `t:'diag'` 묶음에 섞어 보낸다: `{ev:'page_gone',crash:0|1}` = 화면이 죽음, `{ev:'page_hang'}` = 25초 넘게 답이 없어 끝냄.

## 누르지 않고 업데이트 (0.4.6)

안드로이드 12 이상에서 이 앱에 설치가 허용돼 있으면 새 버전을 뒤에서 받아 두고, 앱을 벗어난 뒤 5초(화면 끔 포함) 또는 밤 0시~5시에 30분 넘게 만지지 않았을 때 묻지 않고 바꾼다. 쓰던 것이 있거나 도면 크게 보기 말고 다른 창이 열려 있으면, 또는 사진 고르기 · 인쇄 중이면 미룬다. 설치 직전에 서버의 버전을 다시 확인해 거둬들인 것은 버린다. 바뀌면 앱이 닫히고, 다시 열려면 앱을 누른다.
막히면 그 버전은 예전처럼 묻는다. 0.4.5 이하에서 0.4.6 으로 올 때는 권한이 없어 한 번 눌러야 한다.

## 숨은 메뉴 (0.4.5)
왼쪽 위 모서리(72 × 96dp)를 손가락 하나로 5초 동안 움직이지 않고 누르면 열린다. 펜 쓰기 화면에서는 열리지 않는다. 0.4.4 까지의 '5번 두드리기'는 [닫기]를 여러 번 누를 때 열려서 없앴다.

## 앱이 펜을 가로채는 조건
open 이고 lock 이 아니며, 사건에 STYLUS/ERASER 포인터가 있고 그 DOWN 위치가 rect 안일 때(clip 이 오면 clip 안이기도 해야 한다 — 0.3.7 부터, 확대한 그림이 위 메뉴를 덮어도 메뉴는 웹이 받는다). 손가락만 있으면 통째로 WebView(두 손가락 확대 · 이동 그대로). 펜이 떠난 지 0.6초 안의 손가락(그림 칸 안에서만 — 0.4.4)과 touchMajor 가 큰 손바닥은 버린다.

0.4.4 부터: 손바닥이 남아 있어 앱이 묶음을 붙들고 있는 동안에도, 펜이 쓰는 중이 아니고 그림 칸 밖(머리 줄 단추)에 새로 닿은 펜 · 손가락은 그 포인터 하나만 떼어 WebView 에 한 손 누름(DOWN → MOVE → UP)으로 보낸다. 손바닥만큼 넓은 닿음은 보내지 않는다. 도중에 펜이 그림 칸에 닿으면 보내던 누름은 CANCEL 로 끝낸다. 예전에는 손을 다 뗄 때까지 모두 버려 필기 뒤 [저장] · [닫기]가 가끔 눌리지 않았다.

## 젖은 선 지우기
pen · marker 획은 앱이 androidx.ink 로 그린다. PenGate 가 Save 면 stroke 를 보내고, 웹의 ack 가 오면 그 젖은 선을 지운다. Discard 면 바로 지운다. ack 가 1초 안에 안 오면 지우고 diag 에 적는다.

## diag 한 획 요약 (pen_log.py 규칙: 키 `^[a-z]{1,8}$`, 글자 값 `^[a-z0-9_.-]{1,24}$`, 수 목록 1~64개, 키 40개까지, 한 번에 1~20획)
하나라도 어기면 서버가 묶음째 버린다. 앱은 줄에 넣기 전에 같은 규칙으로 걸러 낸다(`diag/DiagJson.kt` 의 DiagRules).

### 보내는 줄 (`diag/DiagQueue.kt`, 메모리에만)
- 진단 화면 요약과 앱 잉크 요약이 같은 줄 하나를 탄다. 2,000획까지 들고, 넘치면 가장 오래된 것부터 버린다.
- 다리가 ready 이고 ERP 출처 페이지일 때만 `{t:'diag', strokes:[...]}` 를 보낸다. 한 묶음 20획까지, 묶음 사이는 2초 이상.
- 앱이 서버로 직접 보내지 않는다(CSRF 토큰이 없다). 늘 웹을 거친다. 진단 화면에서 모은 것은 ERP 화면이 열리면 나간다.
- 진단 화면 위에 "서버로 보냄 N획 · 남은 M획" 이 뜬다(N = 웹으로 넘긴 획 수).

### 앱 잉크 (InkOverlay, 획 하나)
`{src:'app', gate:'save'|'drop', n:표본 수, ms:시간, pmax:최대 필압(소수 셋째 자리), tail:버린 꼬리 표본 수, tailpx:꼬리 px(소수 첫째 자리), held:되살린 보류 표본 수, stitch:0|1, len:움직인 길이 px, box:그은 범위 긴 변 px, gapms:앞 펜 UP 뒤 ms(-1 = 첫 획), mdl:기기 이름}` — len · box · gapms · mdl 은 0.3.2 부터(작게 쓴 획과 뜬 펜 가짜 가르기). 0.3.3 부터 획 잇기를 꺼서 stitch 는 늘 0, 획은 펜을 떼는 즉시 보낸다. 0.3.4 부터 젖은 선 · 저장 점은 마지막 3점 평균으로 다듬은 점(pen/Smooth.kt), len · box 는 다듬기 전 실제 점 기준 0.3.5 부터 필압이 0.2 를 한 번도 넘지 않은 획은 그리지 않고 버린다(뜬 펜 가짜 선, PenGate confirmThreshold) · cx:1 = 운영체제가 획을 취소함 · palm:N = 획 도중 닿은 손가락·손바닥 수. 0.3.6 부터 젖은 선 끝 점이 앞 점과 같으면 0.01px · 1ms 밀어 닫는다(pen/WetClose.kt, 깜빡임). 0.3.7 부터 펜은 clip(보이는 그림 칸) 안에서만 받는다. 웹은 앱 획을 화면 1px 대신 기기 1/4px 로 거른다(작은 글자 점 보존). 0.3.8 부터 펜을 댄 채 힘이 빠졌다 다시 누르면 한 DOWN~UP 안에서도 획을 끊어 앞 획을 그 자리에서 보내고(요약에 cut:1), 다시 누른 자리부터 새 획을 연다(gate.revive_px). 글(text)은 펜을 뗀 자리에 상자를 열어서 끊지 않는다. 0.3.9 부터 앱 · 진단 요약 모두 창 전체 포인터 기록을 붙인다(diag/WinTouch.kt): wpc 함께 닿은 포인터 수 최댓값 · wtt 본 도구 종류 글자(u 모름 · f 손가락 · s 펜 · m 마우스 · e 지우개 · p 손바닥) · wmaj 펜 아닌 포인터 touchMajor 최댓값 px · wat 펜 아닌 포인터를 처음 본 때(획 시작 기준 ms, 없으면 키 없음) · wdn 획 도중 새로 내려온 펜 아닌 포인터 수 · wcx 창이 받은 취소 사건 수. 진단 요약은 end(up · pup · cancel · lost) 도 붙고, p · d 가 다음 획에 덮여 쓰이던 것을 고쳤다. 0.4.0 부터 upms(앞 펜 UP 에서 이번 DOWN 까지 ms. 펜을 댄 채 끊긴 조각과 첫 획은 키 없음) · jump(앞 획 마지막으로 그린 점에서 이번 첫 표본까지 px, 소수 첫째 자리, 그린 획이 없으면 키 없음) · stch(위 "이어 붙이기"로 이었으면 1, 아니면 키 없음)를 붙인다. 옛 stitch 칸(0.3.3 부터 늘 0)과 stch 는 다른 칸이다. 0.4.1 부터 앞 펜 UP 뒤 새로 댄 획에 펜 HOVER 기록을 붙인다(diag/PenGap.kt, Activity.dispatchGenericMotionEvent 에서 셈): hv 사이에 온 HOVER 사건 수(0 도 적음) · hvx 그중 HOVER_EXIT 수(0 이면 키 없음) · hvf 앞 UP 에서 첫 HOVER 까지 ms · hvl 마지막 HOVER 에서 이번 DOWN 까지 ms(HOVER 가 없으면 둘 다 키 없음). 기기가 펜을 놓친 조각과 진짜로 뗀 획을 가르려고 잰다(12-19 t1201 손날 전체 = 약 0.1초마다 UP · 282ms 쉼).
ack 가 1초 안에 안 오면 `ack:0` 이 붙는다.

### 진단 화면 (RawSignalView, 펜 DOWN ~ UP 하나)
| 키 | 값 |
|---|---|
| src | `'diag'` |
| dev | Build.MODEL 을 소문자로, `[a-z0-9_.-]` 만 남겨 24자까지(남는 것이 없으면 `unknown`) |
| ph | 시험 차례: `hover`(뜬 채 10초) · `normal`(보통 획 20) · `quick`(빨리 떼기 20) · `palm`(손날 대고 쓰기) · `button`(펜 단추) · 그 밖은 `none` |
| tool | `'stylus'` 또는 `'eraser'` |
| n · ms | 표본 수 · 처음부터 끝까지 ms |
| pmax · pmin | 최대 · 최소 필압(소수 셋째 자리) |
| p | 표본별 필압, 고르게 솎아 64개까지(소수 셋째 자리) |
| d | 앞 표본에서 움직인 px, 고르게 솎아 64개까지(소수 첫째 자리). 표본이 하나면 키가 없다 |
| gate | 획 끝에서 PenGate 를 돌린 판정 `'save'` 또는 `'drop'`(취소된 획은 drop) |
| tail · tailpx · held | 앱 잉크와 같은 뜻(PenGate 통계의 이 획 몫) |
| fing | 획 동안 손가락 포인터가 있었으면 1, 없으면 0 |
| tmaj | 획 동안 모든 포인터 touchMajor 의 최댓값(px, 소수 첫째 자리) |
| upms | 앞 펜 UP 에서 이번 DOWN 까지 ms(0.4.0+). 이 화면의 첫 획은 키가 없다 |
| jump | 앞에 저장된 획의 마지막 점에서 이번 첫 표본까지 px(0.4.0+, 소수 첫째 자리). 저장된 획이 없으면 키가 없다 |
