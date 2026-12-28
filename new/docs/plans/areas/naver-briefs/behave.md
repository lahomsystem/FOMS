# R18-p6 둘째 몫: 눌러 보기 목록과 표
먼저 `/tmp/naver-briefs/common.md`, 그다음 `/tmp/naver-p6/.notes.md` 의 '새 일꾼에게(누르기와 표)' 절을 읽는다. 일할 폴더 `/tmp/naver-behave`.
고칠 파일: `tools/qa/behave/naver*.py`(새로) · `tools/qa/profiles/naver{,_desk,_act,_dock}.py`. 필요하면 준비물 `tools/qa/fixtures/naver_ingest.py` 에 쿠폰 쓴 주문을 더한다(그때는 네 스위치의 api 를 옛 대 새로 다시 견준다).
- 표의 빈 칸 `new_mark` · `windows` · `screens` · `behave` · `shots` · `presses` 를 채우고 임시 값 `root` 를 바로잡는다. 본은 `profiles/completion.py`.
- 새 화면은 아직 없다. 옛 대 옛으로 두 번 돌려 흔들리지 않는지만 본다. 저장하거나 보내는 단추는 behave 에서 누른다.
- 차례: naver_desk → naver_act → naver_dock → naver. 덩이 하나가 끝날 때마다 `.notes.md` 에 적는다. 창이 여러 번 요약되면 끝난 덩이까지만 돌려준다.
- 브라우저는 한 번에 하나만 띄운다(다른 일꾼과 CPU 를 나눠 쓴다).
끝났다는 기준: `compare_area.py <스위치> . screens --here 1` 과 `behave --here 1` 이 옛 대 옛에서 같음(스위치를 켤 수 없어 도구가 막으면 `same_actions.py` · `same_styles.py` 로 본다) · 빈 장면 없음 · ruff 통과.
