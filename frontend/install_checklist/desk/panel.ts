/** 오른쪽 체크리스트 칸을 그린다. */
import { html, NOTHING, setHtml, type Html } from '../../shell/html';
import { board, type Wizard } from './board';
import { isChecked, isPlaceHidden } from './checked';
import { isPlaced, MOST_LETTERS, rowsOf, written, type Row, type Sheet } from './rows';

/** 처음 한 번만 그리는 틀. 적고 있던 [추가] 칸의 글이 지워지지 않게 목록만 다시 그린다. */
export function buildPanel(panel: HTMLElement, canEdit: boolean): void {
  setHtml(panel, html`
    <button type="button" class="ck-foldbtn" data-ck-fold></button>
    <div class="ck-in ck-head">시공 체크리스트<em data-ck-count></em>
      <button type="button" class="dws-products-toggle" data-ck-fold title="접기" aria-label="접기">▸</button></div>
    <p class="ck-in ck-sub">저장하면 시공 기사님 휴대폰에 보입니다. 고객과 공장에 나가는 도면에는 나오지 않습니다.</p>
    <p class="ck-in ck-sub ck-warn" data-ck-hidden hidden>고친 도면을 전달해야 기사님 휴대폰에 위치가 보입니다.</p>
    <ul class="ck-in ck-list" data-ck-rows></ul>
    ${canEdit ? html`
      <div class="ck-in ck-add"><textarea data-ck-new rows="1" maxlength="${MOST_LETTERS}" aria-label="새로 확인할 내용" placeholder="확인할 내용을 적고 Enter"></textarea>
        <button type="button" class="dws-btn" data-ck-add>추가</button></div>
      <div class="ck-in ck-foot"><button type="button" class="dws-btn" data-ck-copy>이 내용을 다른 시트에도 넣기</button></div>` : NOTHING}`);
}

function placeButton(row: Row): Html {
  const armed = board.waiting === row.id ? ' arm' : '';
  return isPlaced(row)
    ? html`<button type="button" class="ck-pos has${armed}" data-ck-place="${row.id}" title="누르면 위치를 다시 표시합니다">위치 ✓</button>`
    : html`<button type="button" class="ck-pos${armed}" data-ck-place="${row.id}">위치 표시</button>`;
}

function rowHtml(sheet: Sheet, row: Row, number: number, canEdit: boolean): Html {
  const isDone = isChecked(sheet.id, row);
  return html`<li class="ck-row${isDone ? ' done' : ''}${row.id === board.selected ? ' on' : ''}" data-ck-row="${row.id}">
    <span class="ck-num">${number}</span>
    <div><textarea rows="1" maxlength="${MOST_LETTERS}" data-ck-text="${row.id}" aria-label="확인할 내용" placeholder="확인할 내용"${canEdit ? NOTHING : html` readonly`}>${row.text}</textarea>
      ${isDone ? html`<span class="ck-ok">✓ 기사님 확인</span>` : NOTHING}</div>
    ${canEdit ? html`${placeButton(row)}<button type="button" class="ck-x" data-ck-remove="${row.id}" aria-label="삭제">×</button>` : NOTHING}</li>`;
}

/** 글이 길면 칸도 따라 길어지게 한다. */
export function growToText(box: HTMLTextAreaElement): void {
  box.style.height = 'auto';
  if (box.scrollHeight) box.style.height = `${box.scrollHeight + 2}px`;
}

/** 창 크기가 바뀌어 칸이 좁아지면 글이 더 여러 줄이 된다. 그때도 끝까지 보이게 한다. */
export function growWithPanel(panel: HTMLElement): void {
  let width = panel.clientWidth;
  new ResizeObserver(() => {
    if (panel.clientWidth === width) return;
    width = panel.clientWidth;
    panel.querySelectorAll('textarea').forEach(growToText);
  }).observe(panel);
}

/** 다시 그려도 적고 있던 칸과 글자 자리를 지킨다. */
function keepTyping(list: HTMLElement, draw: () => void): void {
  const before = document.activeElement;
  const typing = before instanceof HTMLTextAreaElement && list.contains(before) ? before : null;
  draw();
  if (!typing) return;
  const again = textBox(list, typing.dataset.ckText ?? '');
  again?.focus({ preventScroll: true });
  again?.setSelectionRange(typing.selectionStart, typing.selectionEnd);
}

export function textBox(panel: HTMLElement, id: string): HTMLTextAreaElement | null {
  return panel.querySelector<HTMLTextAreaElement>(`[data-ck-text="${CSS.escape(id)}"]`);
}

export function drawPanel(panel: HTMLElement, wizard: Wizard): void {
  const sheet = wizard.sheet() ?? null;
  const count = written(sheet).length;
  const list = panel.querySelector<HTMLElement>('[data-ck-rows]');
  if (!list) return;
  panel.hidden = !sheet || (!wizard.canSave() && count === 0);
  panel.classList.toggle('fold', board.isFolded);
  panel.querySelector('.ck-foldbtn')!.textContent = `◂ 체크리스트 ${count}`;
  panel.querySelector('[data-ck-count]')!.textContent = `${count}개`;
  panel.querySelector<HTMLElement>('[data-ck-hidden]')!.hidden = !sheet || !isPlaceHidden(sheet.id);
  panel.querySelector('[data-ck-copy]')?.toggleAttribute('disabled', count === 0 || wizard.state().sheets.length < 2);
  if (!sheet) return;
  keepTyping(list, () => setHtml(list, html`${rowsOf(sheet).map((row, index) => rowHtml(sheet, row, index + 1, wizard.canSave()))}`));
  list.querySelectorAll('textarea').forEach(growToText);
}
