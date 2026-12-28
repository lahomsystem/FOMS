# R18-f1 둘째 몫: 클레임 까닭 · 클레임 상태 · 발송
먼저 `/tmp/naver-briefs/common.md` 를 끝까지 읽는다. 일할 폴더 `/tmp/naver-f1b`.
고칠 파일: `foms/areas/naver/service/{claim_reasons,claim_state,dispatch}.py` 와 거기서 나누는 새 파일(service · queries 아래) · 시험 `tests/areas/naver/test_twin_f1b.py`. 앞 일꾼이 `claim_guard` · `household` · `link_state` 를 끝냈으니 읽기만 한다.
까닭: 손님 택배와 돈이 걸린 처리다. 네이버에 잘못 보내면 되돌릴 수 없다.
- 나누기 전에 `dispatch_order`(169줄)의 경우를 표로 적고(`.notes.md`) 그 경우를 모두 지나는 견줌 시험부터 만든다. 앞 일꾼의 `/tmp/naver-f1/.notes.md` 에 경우 표가 있으니 그 부분만 찾아 읽어도 된다.
- `dispatch_order` 는 범위 정하기 → 막을 것 가리기 → 네이버 부르기 → 결과 적기 네 걸음으로 나눈다. 네이버를 부르는 차례와 commit · rollback 자리, 잠금은 그대로다. 네이버가 일부만 받은 답 · 모두 거절한 답 · 부르다 끊긴 때 · 이미 보낸 줄 · 취소가 들어온 줄 · 다시 누른 때를 견준다.
- 연결 줄의 상태 칸 이름과 값 모양, 오류 글을 바꾸지 않는다(되돌리면 옛 코드가 읽는다). 다른 일꾼이 부르는 이름과 받는 값도 바꾸지 않는다.
끝났다는 기준: `clean_area.py naver` 에 제 파일 줄 0(남으면 까닭) · 옛 시험(`naver.txt` · `naver_act.txt`) 초록 · 돈 · 저장 · 막는 규칙의 틀린 사본이 살아남지 않음.
