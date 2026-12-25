import { expect, it, vi } from 'vitest';

import { askBeforeSubmit } from '../../../frontend/company_admin/users/confirm';

/** 단추를 누르고, 물은 글과 양식을 보냈는지를 돌려준다. */
function press(answer: boolean, selector: string) {
  document.body.innerHTML = `<form><button type="button" data-confirm="이 사용자를 삭제하시겠습니까?"><i></i> 삭제</button>
    <button type="button" id="other">다른 단추</button></form>`;
  const ask = vi.fn((_question: string) => answer);
  vi.stubGlobal('confirm', ask);
  const send = vi.fn((event: Event) => { event.preventDefault(); });
  document.querySelector('form')?.addEventListener('submit', send);
  askBeforeSubmit(document);
  document.querySelector<HTMLElement>(selector)?.click();
  return { asked: ask.mock.calls.flat(), sent: send.mock.calls.length };
}

it('확인을 누르면 양식을 한 번 보낸다', () => {
  expect(press(true, '[data-confirm] i')).toEqual({ asked: ['이 사용자를 삭제하시겠습니까?'], sent: 1 });
});

it('취소를 누르면 보내지 않는다', () => {
  expect(press(false, '[data-confirm]')).toEqual({ asked: ['이 사용자를 삭제하시겠습니까?'], sent: 0 });
});

it('물을 글이 없는 단추는 묻지 않는다', () => {
  expect(press(true, '#other')).toEqual({ asked: [], sent: 0 });
});
