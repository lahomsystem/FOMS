import { expect, onTestFinished, test, vi } from 'vitest';
import { need, press, settled, textOf } from '../support/screen';

const SCREEN = `
  <button id="more" data-pp-sheet-open="sheet">더보기</button>
  <div id="sheet" data-pp-sheet hidden><div data-pp-sheet-close></div><a href="#x">거래명세서</a></div>
  <form data-pp-autosubmit><select><option>전체</option></select><input type="text"></form>
  <table><tr data-pp-row-href="#order"><td class="cell">주문</td><td><a class="link" href="#file">파일</a></td></tr></table>
  <div class="foms-chip-strip"><a class="foms-chip is-active">완료</a></div>
  <div data-pp-msheet-picks="care"><input type="checkbox"><input type="checkbox"></div>
  <div id="care" data-pp-msheet><b data-pp-msheet-count></b><button data-pp-msheet-close>닫기</button></div>`;

const box = document.createElement('div');

/** 문서에 거는 일은 한 번뿐이라 파일 안에서 한 번만 싣고, 시험마다 화면을 새로 그린다. */
async function openScreen(): Promise<HTMLElement> {
  box.innerHTML = SCREEN;
  document.body.append(box);
  onTestFinished(() => { window.location.hash = ''; vi.restoreAllMocks(); });
  await import('../../../frontend/partner_portal/shell/main');
  return box;
}

const sheet = () => need(box, '#sheet');

test('더보기를 누르면 창이 열리고 바깥을 누르면 닫히며 초점이 단추로 돌아간다', async () => {
  const root = await openScreen();
  await press(root, '#more');
  expect(sheet().hidden).toBe(false);
  expect(document.body.classList.contains('pp-sheet-open')).toBe(true);
  expect(document.activeElement).toBe(need(root, '#sheet a'));
  await press(root, '[data-pp-sheet-close]');
  expect(sheet().hidden).toBe(true);
  expect(document.body.classList.contains('pp-sheet-open')).toBe(false);
  expect(document.activeElement).toBe(need(root, '#more'));
});

test('Esc 로도 닫힌다', async () => {
  const root = await openScreen();
  await press(root, '#more');
  document.dispatchEvent(new KeyboardEvent('keydown', { key: 'a' }));
  expect(sheet().hidden).toBe(false);
  document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
  expect(sheet().hidden).toBe(true);
});

test('따로 묶인 화면 스크립트가 닫아도 초점이 연 단추로 돌아간다', async () => {
  const root = await openScreen();
  await press(root, '#more');
  vi.resetModules();
  const other = await import('../../../frontend/partner_portal/shell/sheet');
  other.closeSheet(sheet());
  expect(document.activeElement).toBe(need(root, '#more'));
});

test('사진을 고르면 창이 올라오고 고른 장수를 적는다', async () => {
  const root = await openScreen();
  const care = need(root, '#care');
  await press(root, '[data-pp-msheet-picks] input');
  expect(care.classList.contains('is-open')).toBe(true);
  expect(textOf(care, '[data-pp-msheet-count]')).toBe('완공 사진 1장');
  await press(root, '[data-pp-msheet-close]');
  expect(care.classList.contains('is-open')).toBe(false);
});

test('거르는 줄은 고르면 바로 보내고 글 칸은 보내지 않는다', async () => {
  const { bindBoard } = await import('../../../frontend/partner_portal/shell/board');
  const root = await openScreen();
  const submit = vi.spyOn(HTMLFormElement.prototype, 'submit').mockImplementation(() => undefined);
  bindBoard();
  need(root, 'form input').dispatchEvent(new Event('change', { bubbles: true }));
  expect(submit).not.toHaveBeenCalled();
  need(root, 'select').dispatchEvent(new Event('change', { bubbles: true }));
  expect(submit).toHaveBeenCalledTimes(1);
});

test('표의 줄을 누르면 그 화면으로 가고 줄 안의 링크는 제 주소로 간다', async () => {
  const root = await openScreen();
  await press(root, '.cell');
  expect(window.location.hash).toBe('#order');
  await press(root, '.link');
  await settled();
  expect(window.location.hash).toBe('#file');
});

test('고른 칩이 화면 밖에 있으면 가운데로 민다', async () => {
  const { revealActiveChip } = await import('../../../frontend/partner_portal/shell/board');
  const root = await openScreen();
  const strip = need(root, '.foms-chip-strip');
  const chip = need(root, '.foms-chip');
  Object.defineProperty(strip, 'clientWidth', { value: 300 });
  Object.defineProperty(chip, 'offsetWidth', { value: 60 });
  vi.spyOn(chip, 'getBoundingClientRect').mockReturnValue(new DOMRect(500, 0, 60, 30));
  revealActiveChip();
  expect(strip.scrollLeft).toBe(380);
});
