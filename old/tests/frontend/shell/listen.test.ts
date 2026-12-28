/** 화면을 떠나면 단 듣기가 떨어지는지, signal 을 모르는 브라우저에서도 그런지 본다. */

import { expect, it, onTestFinished, vi } from 'vitest';
import { listen } from '../../../frontend/shell/listen';

it.each([undefined, { capture: true }, { passive: false }])('떠나면 듣기가 떨어지고 addEventListener 에는 signal 을 넘기지 않는다 (%o)', (options) => {
  const added = vi.spyOn(EventTarget.prototype, 'addEventListener');
  onTestFinished(() => { added.mockRestore(); });
  const leaving = new AbortController();
  const target = document.createElement('div');
  const heard = vi.fn();
  listen(leaving.signal, target, 'click', heard, options);
  target.click();
  leaving.abort();
  target.click();
  expect(heard).toHaveBeenCalledTimes(1);
  expect(added.mock.calls.some(([, , given]) => typeof given === 'object' && 'signal' in given)).toBe(false);
});

it('이미 떠난 화면이거나 자리가 없으면 달지 않는다', () => {
  const leaving = new AbortController();
  const target = document.createElement('div');
  const heard = vi.fn();
  listen(leaving.signal, null, 'click', heard);
  leaving.abort();
  listen(leaving.signal, target, 'click', heard);
  target.click();
  expect(heard).not.toHaveBeenCalled();
});
