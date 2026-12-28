/** 주문 번호와 고객명 열을 글 길이에 맞추고, 머리 줄의 손잡이를 끌어 열 너비를 바꾸게 한다. */

const LEAST_WIDTH = 50;
/** 배지는 글자 너비에 안팎 여백을 더해 잰다. */
const BADGE_SPACE = 16;

/** 화면에 보이지 않는 자리에 글을 넣어 너비를 잰다. */
class Ruler {
  private readonly span = document.createElement('span');

  constructor(font: string) {
    Object.assign(this.span.style, { position: 'absolute', visibility: 'hidden', whiteSpace: 'nowrap' });
    this.span.style.font = font;
    document.body.appendChild(this.span);
  }

  text(text: string): number {
    this.span.innerText = text;
    return this.span.offsetWidth;
  }

  html(html: string): number {
    this.span.innerHTML = html;
    return this.span.offsetWidth;
  }

  remove(): void {
    this.span.remove();
  }
}

function partWidth(node: Node, ruler: Ruler): number {
  if (node instanceof HTMLElement) {
    return node.matches('span.badge') ? ruler.text(node.innerText) + BADGE_SPACE : node.offsetWidth;
  }
  const text = node.nodeType === Node.TEXT_NODE ? node.textContent?.trim() : '';
  return text ? ruler.text(text) : 0;
}

/** 고객명 칸은 조각마다 잰 합과 통째로 잰 것 가운데 넓은 쪽을 쓴다. */
function cellWidth(cell: HTMLElement, ruler: Ruler): number {
  if (!cell.classList.contains('customer-name-cell')) return ruler.text(cell.innerText.trim());
  const parts = Array.from(cell.childNodes, (node) => partWidth(node, ruler));
  return Math.max(parts.reduce((sum, width) => sum + width, 0), ruler.html(cell.innerHTML));
}

function fitColumn(head: HTMLTableCellElement): void {
  const ruler = new Ruler(window.getComputedStyle(head).font);
  const widths = [ruler.text((head.querySelector('div') ?? head).innerText.trim())];
  head.closest('table')?.querySelectorAll<HTMLTableRowElement>('tbody tr').forEach((row) => {
    const cell = row.cells[head.cellIndex];
    if (cell) widths.push(cellWidth(cell, ruler));
  });
  ruler.remove();
  const isName = head.classList.contains('th-customer-name');
  head.style.width = `${Math.max(...widths) + (isName ? 40 : 25)}px`;
  if (isName) head.style.minWidth = '120px';
}

function startResizing(): void {
  let held: { head: HTMLElement; startX: number; startWidth: number } | null = null;

  const onMove = (event: MouseEvent): void => {
    if (!held) return;
    const width = held.startWidth + event.pageX - held.startX;
    const least = parseInt(window.getComputedStyle(held.head).minWidth, 10) || LEAST_WIDTH;
    if (width > least) held.head.style.width = `${width}px`;
  };
  const onUp = (): void => {
    held?.head.classList.remove('resizing');
    document.removeEventListener('mousemove', onMove);
    document.removeEventListener('mouseup', onUp);
    document.body.classList.remove('resizing');
    held = null;
  };

  document.querySelectorAll<HTMLElement>('.table-fixed-header table thead th').forEach((head) => {
    head.querySelector<HTMLElement>('.resize-handle')?.addEventListener('mousedown', (event) => {
      event.preventDefault();
      held = { head, startX: event.pageX, startWidth: head.offsetWidth };
      document.addEventListener('mousemove', onMove);
      document.addEventListener('mouseup', onUp);
      document.body.classList.add('resizing');
      head.classList.add('resizing');
    });
  });
}

/** 화면을 갈아 끼울 때마다 새 표에 건다. */
export function startColumnWidth(): void {
  for (const selector of ['th.th-id', 'th.th-customer-name']) {
    const head = document.querySelector<HTMLTableCellElement>(selector);
    if (head) fitColumn(head);
  }
  startResizing();
}
