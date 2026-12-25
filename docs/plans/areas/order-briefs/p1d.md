# R20-p1 넷째 몫: 표 다섯(rules · upkeep · new · save · stage) 가운데 new · save · stage 의 주소 목록과 표
먼저 같은 폴더의 `common.md` 를 읽고, `/tmp/order-p1-memo.md` 는 맨 아래 40줄만 읽는다. 사본은 새로 뜬다: `git clone --shared /home/user/FOMS /tmp/order-p1d && cd /tmp/order-p1d && npm ci --prefer-offline && npx vite build`(npm run build 는 휴지통 타입 오류로 멈추니 쓰지 않는다). 준비물과 다른 덩이의 표 아홉은 이미 저장소에 있다. 다시 만들지 않는다.

## 이번 몫(이 차례로, 하나 끝날 때마다 메모에 한 줄)
1. order_new: 주소는 `foms/areas/order_new/routes/__init__.py` 의 NEW_VIEWS 에 있는 것 전부. `tools/qa/urls/order_new_read.txt` · `order_new_write.txt` 와 `tools/qa/profiles/order_new.py`.
2. order_save: 같은 방법. 판 번호(If-Match) 맞음 · 틀림 · 없음, 멱등 열쇠 같은 것 두 번, 권한 없는 사람, 휴지통 주문 갈래를 넣는다.
3. order_stage: 같은 방법. 단계 쌍은 계획서 6 · 7절에서 grep "단계 쌍" 으로 찾아 목록 넷(status · force · bulk · field_pairs)을 만든다. 목록이 너무 길면 만드는 작은 스크립트를 스크래치패드에 두고 결과 파일만 저장소에 둔다.
4. rules · upkeep 은 주소가 없다. 표에 무엇을 적어야 하는지 `tools/qa/area_profiles.py` 맨 위에서 확인하고, 주소 없는 덩이도 표가 필요하면 가장 작은 표를 쓴다.
본보기: `tools/qa/profiles/order_edit.py` · `order_list.py`, `tools/qa/urls/order_edit_write.txt`.

덩이마다 옛 코드 둘을 맞세워 모두 같음 · 빈 장면 0 · 예상하지 못한 500 0 을 만든다. 도우미는 `/tmp/claude-0/-home-user-FOMS/84061a57-cb1a-5b96-a46e-c23bc8a8cac4/scratchpad/p1c/` 의 것을 제 사본 길로 바꿔 쓴다. 견주기는 하나씩만 돌린다. `tools/qa/` 의 도구와 옛 코드는 고치지 않는다. 준비물에 주문을 더하면 맨 뒤에 붙인다(차례가 번호다).
끝에 changes · detail · trash 를 한 번씩 다시 돌려 앞 사람이 주문 여섯을 더한 뒤에도 같음인지 본다.

## 돌려줄 것
덩이마다 판정 원문 한 줄, 갈래 수, 아직 안 된 것, 다음 사람이 알 것.
