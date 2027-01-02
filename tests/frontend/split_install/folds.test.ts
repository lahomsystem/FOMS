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

  it('접는 도면을 보고 있었으면 맨 앞 도면으로 돌아간다', () => {
    document.body.innerHTML = `<div><button id="first">냉장고장</button><span id="box"><button class="is-active">홈바장</button></span>
      <button data-spl-more="box" data-spl-open="보기" data-spl-close="접기">접기</button></div>`;
    const pressed: string[] = [];
    need(document, '#first').addEventListener('click', () => pressed.push('first'));
    void press(document, '[data-spl-more]');
    expect(pressed).toEqual(['first']);
    void press(document, '[data-spl-more]');
    need(document, '#box .is-active').classList.remove('is-active');
    void press(document, '[data-spl-more]');
    expect(pressed).toEqual(['first']);
  });

  it('상자가 없는 단추는 아무 일도 하지 않는다', () => {
    need(document, '#box').remove();
    void press(document, 'button');
    expect(textOf(document, 'button')).toBe('1차 도면 2장 보기');
  });
});
