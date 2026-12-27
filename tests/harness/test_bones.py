"""화면 HTML 의 뼈대와 글만 견주는 도구가, 모양만 다른 것은 넘기고 나머지는 하나도 놓치지 않는지."""

import pytest

from tools.qa.bones import bones

PAGE = """<!doctype html><html><head><title>주문</title><link rel="stylesheet" href="/a.css"><style>p { color: red }</style></head>
<body class="old"><!-- 옛 설명 --><div class="box" style="top: 1px" id="list" data-id="3">
  <p>첫째   줄</p><img class="pic" src="/x.png" alt="그림"><input name="q" value="가"></div>
<span hidden id="foms-chain-orders" data-urls="/old.js"></span><script>var a = '<p>글</p>';</script></body></html>"""


def test_only_the_look_and_the_loaded_files_may_differ():
    new = (PAGE.replace("/a.css", "/dist/b.css").replace("color: red", "color: blue").replace(' class="old"', ' class="new page"')
           .replace(' style="top: 1px"', "").replace("<!-- 옛 설명 -->", "").replace("var a", "const b").replace("첫째   줄", "첫째\n줄")
           .replace('<span hidden id="foms-chain-orders" data-urls="/old.js"></span>', "")
           .replace('<img class="pic" src="/x.png" alt="그림">', '<img alt="그림" src="/x.png" class="photo" />'))
    assert new != PAGE
    assert bones(new) == bones(PAGE)
    assert "첫째 줄" in bones(PAGE) and "주문" in bones(PAGE)


@pytest.mark.parametrize(("old", "new"), [
    ("첫째   줄", "첫 줄"),
    ("첫째   줄", "첫째줄"),
    ('data-id="3"', 'data-id="4"'),
    ('data-id="3"', ""),
    ('id="list"', 'id="rows"'),
    ('value="가"', 'value="나"'),
    ('src="/x.png"', 'src="/y.png"'),
    ('<input name="q" value="가">', ""),
    ("<p>첫째   줄</p>", "<b>첫째   줄</b>"),
    ('<input name="q" value="가"></div>', '</div><input name="q" value="가">'),
    ("<title>주문</title>", "<title>주문서</title>"),
])
def test_anything_else_that_differs_is_seen(old: str, new: str):
    assert old in PAGE
    assert bones(PAGE.replace(old, new)) != bones(PAGE)


def test_text_after_a_stray_end_tag_is_still_read():
    """짝 없는 닫는 태그가 있어도 그 뒤의 글을 빠뜨리지 않는다."""
    assert bones("</script></style><p>글</p>") == ["<p>", "글", "</p>"]


def test_the_address_of_a_file_to_load_later_is_left_out():
    old = '<button data-pen-ink="/static/js/ink.js?v=1" data-pen="/static/js/pen.js?v=1" data-ref="7">펜</button>'
    new = '<button data-pen="/static/dist/pen.js?v=" data-ref="7">펜</button>'
    assert bones(old) == bones(new) == ['<button data-ref="7">', "펜", "</button>"]
    assert bones(old) != bones(new.replace('data-ref="7"', 'data-ref="8"'))
    assert bones('<a href="/static/files/a.pdf">') != bones('<a href="/static/files/b.pdf">')
