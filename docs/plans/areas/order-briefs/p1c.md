# R20-p1 셋째 몫: 표 넷(inbox · list · lookup · edit)
먼저 같은 폴더의 `common.md` 를 읽고, 그다음 `/tmp/order-p1-memo.md` 의 '둘째 몫' 아래만 읽는다. 사본은 새로 뜬다: `git clone --shared /home/user/FOMS /tmp/order-p1c && cd /tmp/order-p1c && npm ci --prefer-offline && npm run build`. 준비물 · 주소 목록 19개 · 표 다섯(quest 등)은 이미 저장소에 있다. 다시 만들지 않는다.

## 이번 몫(이것만)
1. `tools/qa/profiles/order_inbox.py` · `order_list.py` · `order_lookup.py` · `order_edit.py` 를 쓴다. 본보기는 `tools/qa/profiles/order_quest.py`(짧다). 쓰는 법은 `tools/qa/area_profiles.py` 맨 위 설명만 본다.
2. 덩이마다 스크래치패드의 `old_old.py order_<덩이> api`(사본 길이 `/tmp/order-p1` 로 박혀 있으면 새 사본으로 바꾼다)로 옛 코드 둘을 맞세워 모두 같음 · 빈 장면 0 을 만든다. 흔들리면 준비물의 `steady()` 처럼 준비물에서 값을 못 박는다.
3. lookup 읽기는 `pg=True` 로만 돌리고 nearby 의 `=> 500` 을 다시 채운다.
4. 빈틈 (2) `order_list_write.txt` 관리자 복사의 담당 번호가 진짜 영업인지 고친다. (4) open-for-customer 가 늘 빈 목록인 까닭을 찾아, 준비물에 자료를 더해 값이 나오게 한다.

## 정해 둔 것
- 견주기는 하나씩만 돌린다(다른 일꾼 둘이 같은 컴퓨터를 쓴다). `tools/qa/` 의 도구와 옛 코드는 고치지 않는다. 고치는 것은 준비물 · 주소 목록 · 새 표뿐이다. 준비물을 바꾸면 이미 같음이던 덩이에 번질 수 있으니, 끝에 quest 하나를 다시 돌려 같음을 본다.
- 화면 찍기와 누르기 · new · save · stage 는 다음 사람 몫이다.

## 돌려줄 것
덩이마다 판정 원문 한 줄, 아직 안 된 것, 다음 사람이 알 것. 메모는 덩이 하나가 끝날 때마다 `/tmp/order-p1-memo.md` 맨 아래에 한 줄.
