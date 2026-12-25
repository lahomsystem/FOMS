/** 저장, 다시 계산, 발행, 수정본, 취소 단추. */
import { el, part } from '../lib/dom';
import { act, button, editList, input, mustSaveFirst, post, status, type Page } from './page';

export function drawActions(page: Page): void {
  const box = part(page.root, '[data-pse-actions]');
  box.textContent = '';
  if (page.stmt.status === 'DRAFT') draftActions(page, box);
  else issuedActions(page, box);
}

function printLink(page: Page): HTMLElement {
  const print = el('a', 'foms-ps__btn', '양식 보기 · 인쇄');
  print.href = page.root.dataset.print || '';
  print.target = '_blank';
  print.rel = 'noopener';
  return print;
}

function draftActions(page: Page, box: HTMLElement): void {
  const date = input('foms-pse__date', page.stmt.date, '명세서 일자');
  date.type = 'date';
  box.appendChild(button('저장', '', async function () {
    if (await act(page, '/save', { edits: editList(page) })) status(page, '저장했습니다.');
  }));
  if (!page.stmt.revision_of) box.appendChild(button('다시 계산', '', function () { return act(page, '/recalc'); }));
  box.appendChild(printLink(page));
  box.appendChild(el('label', 'small foms-pse__date-label', '일자'));
  box.appendChild(date);
  box.appendChild(button('발행', 'foms-ps__btn--primary', function () { return issue(page, date.value); }));
  box.appendChild(button('초안 지우기', 'foms-ps__btn--danger', function () { return discard(page); }));
}

async function issue(page: Page, date: string): Promise<void> {
  if (mustSaveFirst(page)) return;
  if (!window.confirm('발행하면 잠기고 협력사 화면에 보입니다. 발행할까요?')) return;
  const stmt = await act(page, '/issue', { date });
  if (stmt) status(page, stmt.doc_no + ' 발행했습니다.');
}

async function discard(page: Page): Promise<void> {
  if (!window.confirm('이 초안을 지울까요? 확정 옵션은 그대로라 다시 만들 수 있습니다.')) return;
  if (await post(page, '/discard')) window.location.href = page.root.dataset.list || '';
}

function issuedActions(page: Page, box: HTMLElement): void {
  box.appendChild(printLink(page));
  if (page.stmt.status !== 'ISSUED') return;
  box.appendChild(button('수정본 만들기', '', async function () {
    const reason = window.prompt('수정본을 만드는 이유를 적어 주세요. 협력사에게 보입니다.');
    if (!reason) return;
    const made = await post<{ id: number }>(page, '/revise', { reason });
    if (made) window.location.href = page.root.dataset.list + '/' + made.id;
  }));
  box.appendChild(button('취소', 'foms-ps__btn--danger', async function () {
    const reason = window.prompt('취소하는 이유를 적어 주세요. 협력사에게 보입니다.');
    if (reason) await act(page, '/void', { reason });
  }));
}
