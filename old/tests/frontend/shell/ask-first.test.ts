/** 묻고 보내는 단추가 무엇을 묻고 답에 따라 무엇을 하는지 본다. 옛 화면과 견주는 것은 test_same_l1h_b.py 가 한다. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import { askFirst } from '../../../frontend/shell/ask-first';

const QUESTION = '이 주문을 휴지통으로 이동하시겠습니까?';
const PAGE = `<div id="screen">
  <button type="button" data-ask-first="${QUESTION}"><i class="fas fa-trash"></i></button>
  <button type="button" id="plain">다른 단추</button></div>`;

type Seen = { asked: unknown[][]; stopped: boolean[] };

/** 단추를 누른 뒤 무엇을 물었고, 문서까지 온 누름이 막혀 있었는지를 적는다. */
function press(answer: boolean, selector: string, starts: number): Seen {
  const confirm = vi.fn(() => answer);
  vi.stubGlobal('confirm', confirm);
  document.body.innerHTML = PAGE;
  const root = document.querySelector<HTMLElement>('#screen')!;
  for (let turn = 0; turn < starts; turn += 1) askFirst(root);
  const stopped: boolean[] = [];
  const watch = (event: Event): void => { stopped.push(event.defaultPrevented); };
  document.addEventListener('click', watch);
  document.querySelector(selector)!.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
  document.removeEventListener('click', watch);
  return { asked: confirm.mock.calls, stopped };
}

afterEach(() => {
  document.body.innerHTML = '';
  vi.unstubAllGlobals();
});

describe('보내기 전에 묻기', () => {
  it.each([true, false])('답이 %s 이면 그대로 따르고, 까닭을 묻는 쪽에도 누름이 닿는다', (answer) => {
    expect(press(answer, 'i', 1)).toEqual({ asked: [[QUESTION]], stopped: [!answer] });
  });

  it('다른 단추를 누르면 묻지 않는다', () => {
    expect(press(false, '#plain', 1)).toEqual({ asked: [], stopped: [false] });
  });

  it('같은 화면에 두 번 걸어도 한 번만 묻고, 갈아 끼운 화면에서도 다시 묻는다', () => {
    expect(press(false, 'i', 2).asked).toHaveLength(1);
    expect(press(false, 'i', 1).asked).toHaveLength(1);
  });

  it('아니오라고 한 뒤 같은 화면에서 또 눌러도 다시 묻는다', () => {
    press(false, 'i', 1);
    const confirm = vi.fn(() => false);
    vi.stubGlobal('confirm', confirm);
    const again = new MouseEvent('click', { bubbles: true, cancelable: true });
    document.querySelector('[data-ask-first]')!.dispatchEvent(again);
    expect([confirm.mock.calls, again.defaultPrevented]).toEqual([[[QUESTION]], true]);
  });

  it('물을 준비가 된 단추만 보내는 단추로 바뀐다', () => {
    press(false, '#plain', 1);
    expect([...document.querySelectorAll('button')].map((button) => button.type)).toEqual(['submit', 'button']);
  });
});
