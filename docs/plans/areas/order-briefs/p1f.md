# R20-p1 여섯째 몫: 화면 찍기와 누르기 — new · edit · changes · quest · stage · save
먼저 같은 폴더의 `common.md` 를 끝까지 읽고, `/tmp/order-p1-memo.md` 는 맨 아래 40줄만 읽는다. 메모는 `/tmp/order-p1f-memo.md`.
사본은 새로 뜬다: `git clone --shared /home/user/FOMS /tmp/order-p1f && cd /tmp/order-p1f && npm ci --prefer-offline && npx vite build`(npm run build 는 아직 형 오류로 멈추니 쓰지 않는다).

지금 프로필 열넷은 모두 있고 주소 견주기(api)는 끝났다. 없는 것은 화면(screens · shots · phone_shots)과 누르기(presses · phone_presses · behave · stage_steps)다. 이번 몫은 덩이 넷이다: order_new · order_edit 를 먼저 하고, 화면 조각이 있는 order_changes · order_quest · order_stage · order_save 를 그다음에 한다. 덩이 셋이 끝나면 돌아와도 된다(나머지는 새 사람이 잇는다).

할 일(덩이 하나씩, 끝날 때마다 메모에 한 줄)
1. `tools/qa/area_profiles.py` 맨 위 설명과 본보기 `tools/qa/profiles/completion.py`, `tools/qa/urls/completion_screens_pc.txt` · `completion_screens_phone.txt`, `tools/qa/behave/completion.py` 앞 80줄만 읽는다.
2. 화면 주소는 새 폴더 `foms/areas/order_<덩이>/routes/` 와 옛 템플릿에서 확인한다. 화면이 없는 덩이면 없다고 적고 넘어간다. 제 화면이 없고 다른 화면에 조각으로 끼는 덩이는 그 조각이 보이는 화면을 적는다.
3. `tools/qa/urls/order_<덩이>_screens.txt`(찍을 주소: 빈 화면 · 많은 화면 · 거르기마다 · 권한 다른 사람마다), 프로필의 screens(PC · 태블릿 · 휴대폰), shots, presses.
4. 누르기 `tools/qa/behave/order_<덩이>.py`: 그 화면의 버튼 · 창 · 거르기 · 찾기 · 여러 개 고르기 · 저장 · 오류가 왔을 때를 하나씩 눌러 답과 모양을 적는다. `LOOK` 에 `styled=True` 를 켠다. 한 파일 300줄 안쪽, 함수 50줄 안쪽.
5. 옛 코드 둘을 맞세워 판정이 모두 같음 · 빈 장면 0 이 될 때까지 고친다. 도우미는 `/tmp/claude-0/-home-user-FOMS/84061a57-cb1a-5b96-a46e-c23bc8a8cac4/scratchpad/p1c/` 의 것을 제 사본 길로 바꿔 쓴다. 견주기는 하나씩만 돌린다. '선반에 없는 바깥 파일입니다'가 나오면 그 결과를 믿지 않고 보고한다.

지킬 것: `tools/qa/` 의 도구와 옛 코드는 고치지 않는다. `tools/qa/fixtures/orders.py` 에 주문을 더하면 맨 뒤에 붙인다(차례가 번호다). 화면에서 바깥으로 나가는 요청이 있으면 막혔는지 확인하고 적는다. 누르는 자리는 지금 화면의 클래스보다 `data-*` · id · 글자로 찾는다(새 화면에서 클래스가 바뀔 수 있다). 커밋 · 푸시하지 않는다.

## 돌려줄 것(40줄 안쪽)
덩이마다 판정 원문 한 줄과 장면 수, 못 누른 것과 까닭, 다음 사람이 알 것, 옛 결함.
