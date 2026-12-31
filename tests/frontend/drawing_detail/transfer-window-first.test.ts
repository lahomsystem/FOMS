/** 전달 창이 스크립트보다 먼저 열렸을 때. 옛 화면은 스크립트가 본문에 있어 이런 틈이 없었다. */
import { beforeEach, expect, it } from 'vitest';
import { startTransferModal } from '../../../frontend/drawing_detail/screen/choose-cards';
import { pageHtml } from './detail-screen';

const modal = (): HTMLElement => document.getElementById('dwTransferModal') as HTMLElement;
const pending = (): HTMLInputElement[] => Array.from(document.querySelectorAll<HTMLInputElement>('.dw-pending-checkbox'));
const isFileHidden = (): boolean => document.getElementById('dw-transfer-files')?.closest('[hidden]') !== null;

beforeEach(() => {
  document.body.innerHTML = pageHtml({ pending: ['s1', 's2'] });
  (document.getElementById('dw-transfer-mode') as HTMLSelectElement).value = 'KEEP';
});

it('이미 열려 있으면 전달 모드에 맞는 칸만 보인다', () => {
  modal().classList.add('show');
  startTransferModal();
  expect(isFileHidden()).toBe(true);
});

it('그사이 뺀 대기 도면은 다시 고르지 않는다', () => {
  const [first] = pending();
  if (first) first.checked = false;
  modal().classList.add('show');
  startTransferModal();
  expect(first?.checked).toBe(false);
});

it('펜으로 저장하기 전에 만든 대기 도면은 고르지 않은 채로 시작한다', () => {
  const [first, second] = pending();
  if (first) first.dataset.olderThanPen = '1';
  startTransferModal();
  modal().dispatchEvent(new Event('show.bs.modal'));
  expect([first?.checked, second?.checked, document.getElementById('dw-pending-select-toggle')?.textContent]).toEqual([false, true, '전체 선택']);
});

it('닫혀 있으면 열릴 때까지 그대로 둔다', () => {
  startTransferModal();
  expect(isFileHidden()).toBe(false);
  modal().dispatchEvent(new Event('show.bs.modal'));
  expect(isFileHidden()).toBe(true);
});
