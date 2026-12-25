# 템플릿 · CSS 손보기 (모든 템플릿 작업이 함께 쓰는 글)
먼저 common.md 와 web.md(스크립트도 다루니)를 읽는다. 창이 요약되면 이 글과 메모만 다시 읽는다.

목표 한 줄: 맡은 템플릿 · CSS 가 clean_area 에서 0줄이 되고, 직원이 보는 화면은 한 점도 달라지지 않는다.

1. 새 템플릿 · CSS 는 이미 글자 그대로 복사돼 있다. 새 파일만 고친다. 옛 템플릿 · 옛 CSS · 틀(templates/partials/shared/layout_*.html · foms_app_shell.html)은 고치지 않는다.
2. 새 템플릿이 끼우는 조각은 새 폴더에 있는 것으로 바꾼다(`templates/order_*/`, 여럿이 쓰는 것은 `templates/order_rules/shared/`). 새 폴더에 없는 공용 조각은 옛 길 그대로 둔다. 조각마다 받는 값이 같은지 본다.
3. 화면 안의 script → TS 파일(표에 `옛 템플릿#번째:이름`, 쓰는 법 docs/plans/areas/tool-templates.md 46~65줄 · 92줄부터 끝), style → 구역 CSS, style= → 클래스, on…= → 뿌리 요소에 건 듣개 하나(`data-*` 로 누른 것을 가린다). 서버가 찍던 값은 `data-*` 로.
   style= 가 서버 값이나 스크립트로 바뀌는 자리(display:none 을 스크립트가 켜고 끔)는 켜고 끄는 쪽도 함께 본다. 스크립트가 `el.style.display` 로 켜면 클래스로 감춘 것은 안 켜질 수 있다. 가장 안전한 것은 `hidden` 이 아니라 옛 결과와 같은 계산된 모양이다. 켜고 끄는 스크립트가 남의 몫이면 보고한다.
4. CSS: `!important` 는 이기려는 상대 규칙을 찾아 선택자 힘으로 이길 수 있으면 뺀다. 틀이나 바깥 라이브러리가 `!important` 로 걸어 둔 것을 이겨야 하면 그 줄에 `/* noqa: FOMS1 — 이기려는 상대 */`. flatpickr 이 붙이는 class 가 "쓰는 화면이 없는 CSS" 로 걸리면 그 줄에 까닭을 단다. 그림은 파일 옆 ./img/… 로 적으면 빌드가 고친다. 500줄 넘는 CSS 는 화면의 자리별로 나눈다. main.css 에 적을 @import 차례를 보고한다(차례가 이긴 쪽을 정한다).
5. 300줄 넘는 템플릿은 화면의 자리별 조각으로 나눈다(바깥 for · set 이 조각 안에서도 통하는지 본다). 조각 이름은 자리를 말하게 짓는다. 주석의 날짜 · '사장님' · 설계서 번호는 뺀다.
6. 회사 이름 글자는 `current_company()` 로 읽는다(템플릿에서 바로 불린다). 비교하는 자리는 `default_orderer`(똑같은지) · `brand_keyword`(들어 있는지). 스크립트에는 `data-*` 로 넘긴다.
7. 옛 화면과 견주기: ① `python -X utf8 tools/qa/same_template.py <표>` · `same_css.py <표>` ② 같은 자료로 옛 템플릿과 새 템플릿을 앱에서 그려 태그 · 글 · 속성 차례를 견주는 시험 `tests/areas/<스위치>/test_same_<작업>.py`(style= 를 뺀 자리와 새로 단 class · data-* 만 달라야 한다. 그 자리를 시험에 이름으로 적는다) ③ Playwright 로 옛 것과 새 것을 PC 1440 · 휴대폰 390 에서 띄워, 고친 요소마다 `getComputedStyle` 과 자리(getBoundingClientRect)를 견준다. 스위치를 켠 화면을 띄우는 법은 `tools/qa/compare_area.py` 머리글과 /tmp/order-p1-memo.md 맨 아래 40줄.
8. 까닭: 표 옆 `<표 이름>.by_hand.json` 에 결과 글의 화살표 왼쪽 이름 그대로.
9. main.ts · main.css · entries.json 은 고치지 않는다. 넣을 줄을 보고한다. 확인할 때 잠깐 넣었으면 되돌리고 그렇다고 적는다.
10. 끝 확인과 돌려줄 글은 web.md 11 · 14번과 같다. 화면을 견준 결과(다른 요소 수)를 숫자로 적는다.
11. 스크립트 표 파일이 아직 없으면 새로 만든다(옛 템플릿 `<script>` 를 꺼내는 표). 있는 표는 줄만 더한다.
