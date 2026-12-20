# 태블릿 펜 "점 단위 녹화" 설계서 (앱 0.4.2) — 초안, 사장님 승인 전

**무엇을**: 태블릿 펜이 보내는 신호를 점 하나까지 그대로 받아 적는 "녹화" 기능을 넣는다. 평소엔 꺼져 있고, 기록 쓰기 화면에서 단추를 누른 동안만(길어야 2분) 적는다.
**왜**: 손날을 완전히 붙이면 선이 끊기는데 기본 메모 앱은 안 끊긴다(12-20 사장님 확인). 요약 숫자로는 끊긴 순간 펜이 어디서 어떻게 움직였는지 못 본다. 녹화가 있으면 규칙을 고칠 때마다 녹화에 다시 돌려 끊김 · 잘못 붙임 수를 세고, 0 일 때만 올린다.
**무엇이 적히나**: 좌표 · 시간 · 필압 같은 숫자만. 주문 번호 · 손님 이름 · 도면 그림은 적지 않는다. 녹화 중 쓴 글씨는 다시 그려 볼 수 있으니 시험 글씨만 쓴다.
**사장님이 할 일**: ① 주 태블릿에 앱 0.4.2 를 한 번 깐다(그 뒤 켜고 끄기는 다시 안 깐다). ② 기록 쓰기 화면 위 [펜 녹화] 단추를 누르고 화면이 시키는 세 가지를 쓴다(3분쯤). ③ 같은 것을 메모 앱에도 써서 화면을 찍어 보낸다.

## 이미 아는 것(원장 12-17~12-20)
- 손날은 앱 창에 아예 안 온다(wpc=1, 진단 화면 fing 0). WebView 없는 진단 화면에서도 0.1초에 끊김 → 기기가 펜을 누른 채로 UP 을 보낸다.
- 끊김 4~93ms(12-20) · 진짜 뗌 11~100ms(빠른 글씨) 가 겹침. HOVER 는 둘 다 옴(UP 순간 ENTER, DOWN 순간 EXIT).
- 녹화로 가를 핵심: 틈 사이 HOVER 좌표 · 거리 축이 획을 그대로 잇는지(펜이 판에 붙은 채 움직임) 아니면 공중으로 다른 자리로 가는지.

## 만드는 것
1. **앱 0.4.2(code 15)** — 쓰는 동작은 0.4.1 그대로, 녹화만 더함.
   - ShellActivity.dispatchTouchEvent · dispatchGenericMotionEvent 의 super 앞에 고리. 꺼져 있으면 불린 하나 읽기뿐.
   - 줄 = 사건 × 포인터 × historical 표본, 전부 정수(x · y · 필압은 floatToRawIntBits, 나머지 1000배). 사건: 번호 · 층 · 받은 시각 · eventTime · downTime · action · pointerCount · historySize · flags · source · deviceId · buttonState · classification. 포인터: id · toolType · x · y · pressure · size · touchMajor/Minor · toolMajor/Minor · orientation · 거리 · 기울기 · rawX/Y.
   - InkOverlay 판단 자리마다 Rec.mark(코드, a, b) 한 줄: 길 고름 · 조각 시작 · gate 살아남 · 잘림 · 저장 · 버림 · 취소 · 보냄 · ack · 펜 포인터 잃음 · 열린 조각 지움.
   - 미리 잡은 IntArray 에만 쓰고, 글자로 바꾸기 · 압축 · 파일은 멈춘 뒤 다른 스레드.
   - 스스로 꺼짐: 2분(앱 윗한도 5분) · 4만 줄.
2. **다리** proto 1 에 `t:'rec'` 더함(양쪽 모두 모르는 t 는 무시함을 확인). 앱은 멈춘 뒤 3,000줄씩 gzip→base64 조각을 앱 캐시에 두고, 웹이 pull 로 하나씩 끌어가 서버로 보낸다(다시 보내기 규칙은 웹에 → 앱 다시 안 깜).
3. **서버** `POST /api/production/pen-rec`, `GET /api/production/pen-rec/state`. 응답 {success, data, error}. base64 풀기 → gunzip(풀린 크기 1MiB 상한) → 줄마다 "줄 종류 글자 + 정수만" 검사(기기 꼬리표만 `[a-z0-9_.-]{1,24}`). 몸 상한 160KiB, 녹화당 조각 40개, 계정당 빈도 제한. 허용 계정은 환경변수 목록(비면 아무도 못 씀), 기능 끝 날짜 상수(2027-01-31).
   - 저장 R2 비공개 `diag/pen-rec/<날짜>/<계정>-<sid>/<번호>.csv.gz`, 30일 보관(올릴 때 지난 것 지움). DB · 마이그레이션 없음.
4. **웹** 새 `foms-production-pen-rec.js` + 기록 쓰기 위 얇은 띠(펜 녹화 · 다음 · 멈춤 · 보내기), 녹화 중엔 "펜 녹화 중" 늘 보임. pen-native.js 는 넘겨주는 몇 줄만(300줄 래칫).
5. **도구** `tools/ops/pen_rec.py`(내려받기 · 시간 줄 찍기 · 끊긴 순간 ±200ms 뽑기 · 지우기) + Kotlin JVM 재생 시험(PenGateRecordedTest 선례, 진짜 PenGate · PenJoin · Stitcher 를 쓰는 거울, 녹화 속 판단 줄과 100% 같아야 믿음) → 규칙 후보별 끊김 · 잘못 붙임 점수.

## 시험 절차(정답 묶음) — 띠의 [다음]이 차례 표시
1. 손날 완전히 붙여 가로줄 10줄(정답 10획). 2. 손날 떼고 빠른 짧은 획 10번(정답 10획). 3. "가구 도면" 손날 떼고 한 번 · 붙이고 한 번.

## 검증
- 서버: 글자 섞인 줄 · 압축 폭탄 · 상한 넘김 · 허락 안 된 계정 · 끝 날짜 지남 거절, 통과분은 그대로 저장.
- 앱: 2분 스스로 멈춤(시계 주입) · 버퍼 참 → 멈춤 · 조각 합치면 원본과 같음 · 녹화 켠 채 쓴 획 요약이 끈 때와 같은 범위.
- 12-20 요약과 맞춤: 닿은 채 46~49px 튀어 잘림 2번, UP 뒤 4~93ms 다시 닿음 6번이 녹화에서도 보여야.

## 가설(전부 추측) — 녹화로 가름
H1 기기가 UP 을 보내고 메모 앱은 짧은 틈을 메운다(틈 사이 HOVER 좌표 · 거리 축) · H3 펜 좌표가 손날 쪽으로 튐(이웃 표본 거리 대 시간) · H4 펜 포인터 번호 바뀜 · H5 FLAG_CANCELED UP · H6 시스템 필기 입력 가로챔 · H7 묶음 전달 지연 · H8 우리 문턱(confirm 0.2 · off 0.09 · revive 10px) 탓(재생에서 기기 탓 N · 우리 탓 M). WebView 터치 나눔(H10)은 진단 화면도 끊겨 가능성 낮음.

## 일 나누기(같은 파일은 한 명만)
A 앱 녹화기(fixer high) · B 서버(fixer medium) · C 웹 띠(fixer medium) · D 도구 · 재생 틀(fixer high, A 형식 굳은 뒤) · E 검토(reviewer high). A · B · C 동시.

## 확인 못 한 것
올도큐브 거리 · 기울기 축 여부, 22칸 실물 압축률, R2 가 스테이징 · 운영 web 에 붙어 있는지와 지우기 권한, 0.4.2 를 한 대에만 까는 법(tablet-version.json 은 13대 모두에 뜸 — 녹화는 기본 꺼짐이라 다른 태블릿엔 영향 없음), 메모 앱이 어떻게 그리는지.

## 약속(세 일꾼이 같이 지킨다 — 12-20 총괄 확정)
**다리(proto 1 그대로, 모르는 t 는 양쪽 다 무시)**
- 앱 → 웹 `ready` 에 `rec: 1` 을 더한다(0.4.2 부터). 웹은 `rec` 이 없으면 녹화 띠를 아예 안 보인다.
- 웹 → 앱 `{t:'rec', op:'start', max_s:120}` · `{t:'rec', op:'step', n:1..9}`(띠의 [다음] — 앱은 M 줄로 적기만) · `{t:'rec', op:'stop'}` · `{t:'rec', op:'pull', seq:k}` · `{t:'rec', op:'drop'}`(다 보낸 뒤 앱 캐시 지움).
- 앱 → 웹 `{t:'rec', op:'state', on:bool, sid:'[a-z0-9]{12}', rows:n, ms:n, chunks:n, why:'user'|'time'|'full'|''}` — 시작 · 멈춤 · 1초마다(켜져 있을 때). 멈춘 뒤 조각이 준비되면 chunks>0 으로 한 번 더.
- 앱 → 웹 `{t:'rec', op:'chunk', sid, seq, total, rows, gz:'<base64>'}` — pull 한 번에 하나. 없는 seq 면 `{t:'rec', op:'err', code:'no_chunk'}`.
- 쓰기 화면이 안 열려 있어도(close 뒤에도) rec 는 받는다(diag 와 같음). 녹화는 앱 어디서 쓰든(진단 화면 포함) 다 적는다.

**조각 안 글(gunzip 뒤) — 줄마다 `^[A-Z](,-?[0-9]{1,12}){0,40}$`, 줄 끝 `\n`, 글자 · 따옴표 · 소수점 없음**
- 첫 조각 첫 줄 `H,1,<app versionCode>,<시작 epoch ms>,<화면 w px>,<화면 h px>,<density×1000>`. 줄 종류 E(사건) · P(포인터 표본) · M(판단 · 차례 표시)는 앱 일꾼이 정하고 앱 코드 맨 위 주석과 `RecFormat.kt` 에 칸 이름을 적는다(D 일꾼이 읽는다).

**서버**
- `GET /api/production/pen-rec/state` → `{success, data:{allowed:bool, until:'2027-01-31'}}`. allowed = 로그인 · 생산 첫 화면 볼 수 있음 · 계정 번호가 환경변수 `FOMS_PEN_REC_USER_IDS`(쉼표 목록, 비면 아무도 안 됨) 안 · 오늘(KST) ≤ 2027-01-31.
- `POST /api/production/pen-rec` 몸 JSON `{sid, seq:0..39, total:1..40, rows:int, dev:'[a-z0-9_.-]{1,24}', gz:'<base64>'}`. allowed 아니면 403 `NOT_ALLOWED`. 검사 실패 400 `BAD_REC`(아무것도 안 씀). 풀린 크기 1MiB 넘으면 400. 몸 160KiB(request_limits). 계정당 1분 60번.
- 통과하면 받은 gz 바이트 그대로 R2 비공개 `diag/pen-rec/<KST 날짜>/<계정 번호>-<sid>/<seq 3자리>.csv.gz`. 첫 조각(seq 0)일 때 `diag/pen-rec/` 아래 30일 지난 날짜 폴더를 지운다(실패해도 받기는 성공). 응답 `{success:true, data:{seq}}`. 로그 한 줄 `foms_pen_rec` (계정 · sid · seq · 줄 수 · 바이트).
