"""화면에 있는 것을 줄글로 옮겨 적는다. 옛 화면과 새 화면을 줄마다 견주는 도구들이 함께 쓴다.

    lines = read(page, Screen(whole=(".erp-completion",), texts=(".erp-completion",)), base)

요소마다 한 줄이다: 들여쓰기 · 이름 | 속성 | 제 글 | 막힘 | 골라짐 | 값 | 굴린 만큼. 속성과 class 와 style 은 적힌 차례가 달라도
같게 읽는다. 끝에는 초점이 놓인 곳과 주소를 적는다.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any

from tools.qa.before_after import clean

#: 그래프의 자리는 셈하는 차례만 달라도 소수점 열몇째 자리가 어긋난다. 화면에는 드러나지 않으므로 여섯째 자리까지만 견준다.
LONG_DECIMAL = re.compile(r"\d+\.\d{7,}")


@dataclass(frozen=True)
class Screen:
    """화면에서 무엇을 옮겨 적을지.

    Attributes:
        whole: 안에 든 요소를 모두 적을 곳(선택자).
        texts: 눈에 보이는 글을 통째로 적을 곳(선택자).
        unseen: 적지 않을 속성과 style 의 이름. 옛 코드와 새 코드가 저마다 붙이는 표시처럼 화면에 드러나지 않는 것만 적는다.
        restless: 값을 적지 않을 칸(선택자). 앞뒤로 갈 때 브라우저가 되살린 값과 스크립트가 넣은 값이 돌릴 때마다 엎치락뒤치락하는 칸이다.
        styled: 요소마다 계산된 모양까지 적는다. CSS 가 앞뒤에 그려 넣는 글과 그림글자도 적는다.
        history: 뒤로 가기 기록까지 적는다.
        storage: 브라우저에 담아 둔 값 가운데 이름이 이 꼴인 것을 적는다(비우면 적지 않는다).
    """

    whole: tuple[str, ...]
    texts: tuple[str, ...] = ()
    unseen: tuple[str, ...] = ()
    restless: tuple[str, ...] = ()
    styled: bool = False
    history: bool = False
    storage: str = ""


READ = r"""(screen) => {
  const STYLES = ['display','visibility','color','background-color','font-size','font-weight','line-height','width','height','margin','padding',
    'border','position','opacity','z-index','flex','grid-template-columns','gap','transform','overflow'];
  const out = [], written = [], unseen = new Set(['data-started', ...screen.unseen]);
  const tidy = text => text.replace(/\s+/g, ' ').trim();
  const value = a => a.name === 'class' ? [...new Set(tidy(a.value).split(' '))].sort().join(' ')
    : a.name === 'style' ? a.value.split(';').map(one => one.replace(/\s+/g, '')).filter(one => one && !unseen.has(one.split(':')[0])).sort().join(';')
    : tidy(a.value);
  const attributes = el => [...el.attributes].filter(a => !unseen.has(a.name) && !/mounted|bound/i.test(a.name))
    .map(a => [a.name, value(a)]).filter(([name, said]) => said || !['class', 'style'].includes(name)).map(pair => pair.join('=')).sort().join('|');
  const ownText = el => {
    const runs = [''];
    for (const n of el.childNodes) { if (n.nodeType === 3) runs[runs.length - 1] += n.data; else if (n.nodeType === 1) runs.push(''); }
    return runs.map(tidy).filter(Boolean).join('~');
  };
  const hasValue = el => 'value' in el && !['BUTTON', 'LI'].includes(el.tagName) && !screen.restless.some(selector => el.matches(selector));
  const state = el => (el.disabled ? '|막힘' : '') + (el.checked ? '|골라짐' : '')
    + (hasValue(el) ? '|값=' + el.value : '') + (el.scrollTop > 0 ? '|굴림=' + Math.round(el.scrollTop) : '');
  const drawn = (el, side) => { const said = getComputedStyle(el, side).content; return ['', 'none', 'normal'].includes(said) ? '' : ';' + side + said; };
  const look = el => { const cs = getComputedStyle(el); return '|모양=' + STYLES.map(name => cs.getPropertyValue(name)).join(';') + drawn(el, '::before') + drawn(el, '::after'); };
  const walk = (el, depth) => {
    if (['SCRIPT', 'STYLE', 'LINK'].includes(el.tagName)) return;
    out.push(' '.repeat(depth) + el.tagName + '|' + attributes(el) + '|' + ownText(el) + state(el) + (screen.styled ? look(el) : ''));
    for (const child of el.children) walk(child, depth + 1);
  };
  for (const found of screen.whole.flatMap(selector => [...document.querySelectorAll(selector)])) {
    if (written.some(root => root.contains(found))) continue;
    written.push(found);
    walk(found, 0);
  }
  for (const found of screen.texts.flatMap(selector => [...document.querySelectorAll(selector)]))
    out.push('글=' + found.innerText.replace(/[ \t]+/g, ' ').replace(/ *\n\s*/g, '\n'));
  const at = document.activeElement;
  out.push('초점=' + (at ? at.tagName : '') + (!at || at === document.body ? '' : '|' + attributes(at)));
  out.push('주소=' + location.pathname + location.search + location.hash + ' 굴림=' + Math.round(scrollY) + ' 몸=' + value({name: 'class', value: document.body.className}));
  if (screen.history) out.push('기록=' + JSON.stringify(history.state) + ' 길이=' + history.length);
  if (screen.storage) out.push('담아 둔 값=' + JSON.stringify(Object.entries(localStorage).filter(([name]) => new RegExp(screen.storage).test(name)).sort()));
  return out;
}"""


def rounded(line: str) -> str:
    """소수점 아래가 일곱 자리를 넘는 수를 여섯 자리로 반올림한다."""
    return LONG_DECIMAL.sub(lambda found: f"{float(found[0]):.6f}".rstrip("0").rstrip("."), line)


def read(page: Any, screen: Screen, base: str) -> list[str]:
    """지금 화면을 옮겨 적는다. 실행할 때마다 바뀌는 것(서버 주소 · 무작위 번호)은 지운다."""
    page.wait_for_function("document.body !== null")  # 화면이 새로 열리는 순간에는 몸통이 아직 없다
    return [rounded(clean(line, base)) for line in page.evaluate(READ, asdict(screen))]


def shows(lines: list[str]) -> bool:
    """옮겨 적은 줄에 화면의 요소가 하나라도 있는지. 없으면 엉뚱한 화면을 보고 있다."""
    return any(line[:1].isupper() for line in lines)
