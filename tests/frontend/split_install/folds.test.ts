/** 접어 둔 1차 도면을 펴고 접는 단추. */
import { beforeEach, describe, expect, it } from 'vitest';
import { startFolds } from '../../../frontend/split_install/folds';
import { need, press, textOf } from '../support/screen';

startFolds();

beforeEach(() => {
  document.body.innerHTML = '<button data-spl-more="box" aria-expanded="false" data-spl-open="1차 도면 2장 보기" data-spl-close="1차 도면 접기">1차 도면 2장 보기</button><div id="box" hidden></div>';
});

const state = (): unknown[] => [need(document, '#box').hidden, textOf(document, 'button'), need(document, 'button').getAttribute('aria-expanded')];

describe('접어 둔 도면', () => {
  it('누르면 펴지고 다시 누르면 접힌다', () => {
    void press(document, 'button');
    expect(state()).toEqual([false, '1차 도면 접기', 'true']);
    void press(document, 'button');
    expect(state()).toEqual([true, '1차 도면 2장 보기', 'false']);
  });

  it('상자가 없는 단추는 아무 일도 하지 않는다', () => {
    need(document, '#box').remove();
    void press(document, 'button');
    expect(textOf(document, 'button')).toBe('1차 도면 2장 보기');
  });
});
