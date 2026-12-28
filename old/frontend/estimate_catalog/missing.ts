/** 계산기에 없어 담당자에게 넘긴 가구 목록. 카드는 관리자에게만 그려지고, 목록이 비면 숨긴 채 둔다. */
import { html, setHtml, type Html } from '../shell/html';
import { field, scrollToForm } from './fields';

interface MissingProduct {
  name: string;
  count: number;
  last_date?: string | null;
  in_calculator?: boolean;
}

function drawRow({ name, count, last_date: lastDate, in_calculator: added }: MissingProduct): Html {
  const action = added
    ? html`<span class="badge bg-success">계산기에 있음</span>`
    : html`<button type="button" class="btn btn-sm btn-primary" data-name="${name}">계산기에 넣기</button>`;
  return html`<tr><td>${name}</td><td>${count}건</td><td>${lastDate}</td><td class="text-end">${action}</td></tr>`;
}

/** 제품 입력 칸을 비우고 이름만 채운다. 값과 견적 규칙은 관리자가 넣고 저장한다. */
function fillName(name: string): void {
  field('resetFormBtn').click();
  field('productName').value = name;
  scrollToForm('productForm', {});
  field('productName').focus();
}

export async function startMissing(): Promise<void> {
  const card = document.getElementById('missingProductsCard');
  if (!card?.dataset.url) return;
  const body = document.getElementById('missingProductsBody')!;
  body.addEventListener('click', (event) => {
    const button = (event.target as Element).closest<HTMLElement>('[data-name]');
    if (button) fillName(button.dataset.name!);
  });
  try {
    const response = await fetch(card.dataset.url, { credentials: 'same-origin', headers: { Accept: 'application/json' } });
    const answer = await response.json();
    const items: MissingProduct[] | undefined = answer.success ? answer.data?.items : undefined;
    if (!Array.isArray(items) || !items.length) return;
    setHtml(body, html`${items.map(drawRow)}`);
    card.classList.remove('d-none');
  } catch (error) {
    // 없어도 제품을 넣을 수 있는 도움 칸이라 화면에는 알리지 않고 숨긴 채 둔다.
    console.warn('계산기에 없는 가구 목록을 읽지 못했습니다', error);
  }
}
