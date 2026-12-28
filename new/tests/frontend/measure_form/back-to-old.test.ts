/** 스위치를 옛 코드로 되돌린 뒤 돌아온 탭이 옛 스크립트를 싣도록 화면을 새로 읽는지 본다. */

import { beforeEach, describe, expect, it, vi } from 'vitest';
import { reloadIfOldFormReturns } from '../../../frontend/measure_form/back-to-old';

const FORM = '<div class="foms-tablet-measure-split"></div>';
const NEW_FORM = `${FORM}<script type="text/plain" src="/static/dist/measure-form.js?v=1"></script>`;

let leaving: AbortController;
const reload = vi.fn<() => void>();

/** 셸이 본문을 갈아 끼운 것처럼 한다. */
function show(html: string): void {
  document.body.innerHTML = html;
  document.dispatchEvent(new Event('foms:erp-shell-fragment-swapped'));
}

beforeEach(() => {
  reload.mockReset();
  leaving = new AbortController();
  document.body.innerHTML = NEW_FORM;
  reloadIfOldFormReturns(leaving.signal, reload);
});

describe('스위치를 옛 코드로 되돌린 탭', () => {
  it('다른 화면에 갔다가 옛 양식으로 돌아오면 한 번 새로 읽는다', () => {
    leaving.abort();
    show('<p>주문 목록</p>');
    expect(reload).not.toHaveBeenCalled();
    show(FORM);
    show(FORM);
    expect(reload).toHaveBeenCalledTimes(1);
  });

  it('새 양식으로 돌아오면 새로 읽지 않고 지켜보기를 그만둔다', () => {
    leaving.abort();
    show(NEW_FORM);
    show(FORM);
    expect(reload).not.toHaveBeenCalled();
  });

  it('화면을 떠나지 않았으면 새로 읽지 않는다', () => {
    show(FORM);
    expect(reload).not.toHaveBeenCalled();
  });
});
