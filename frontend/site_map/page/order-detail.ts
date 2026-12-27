/** 고른 주문의 상세 칸을 채우고 닫는다. */
import { html, setHtml, type Html } from '../../shell/html';
import { setSelectedOrderId } from './state';

type Text = string | number | null | undefined;

interface Item {
  product_name?: Text;
  name?: Text;
  spec?: Text;
  spec_width?: Text;
  spec_depth?: Text;
  spec_height?: Text;
  internal?: Text;
  color?: Text;
}

interface ManagerEntry {
  name?: Text;
  names?: string[] | null;
}

interface DateEntry {
  date?: Text;
  time?: Text;
  note?: Text;
}

/** 주문에 적힌 내용 가운데 상세 칸이 읽는 것. */
interface OrderContent {
  parties?: {
    customer?: { name?: Text; phone?: Text; phone_note?: Text } | null;
    manager?: ManagerEntry | string | null;
  } | null;
  site?: { address_full?: Text; address_main?: Text; address_note?: Text } | null;
  schedule?: { measurement?: DateEntry | null; construction?: DateEntry | null } | null;
  items?: Item[] | null;
}

/** AS 카드 아래에 회차 기록을 펼친다. 다시 누르면 접고, 한 번에 카드 하나만 펼친다. */
export async function toggleAsCardChart(orderId: number): Promise<void> {
  const card = document.querySelector(`.order-item[data-order-id="${orderId}"]`);
  if (!card) return;
  const wasOpen = card.querySelector('.as-card-chart') !== null;
  document.querySelectorAll('.as-card-chart').forEach((chart) => chart.remove());
  if (wasOpen) return;
  const holder = document.createElement('div');
  holder.className = 'as-card-chart';
  // 펼친 기록 안을 눌렀을 때 카드를 다시 누른 것이 되어 접히지 않게 한다.
  holder.addEventListener('click', (event) => event.stopPropagation());
  setHtml(holder, html`<div class="as-card-chart__status">기록 불러오는 중...</div>`);
  card.appendChild(holder);
  try {
    const response = await fetch(`/erp/as/timeline/${orderId}?readonly=1`, {
      headers: { Accept: 'text/html' },
      credentials: 'same-origin',
    });
    if (!response.ok) throw new Error('HTTP ' + response.status);
    // 서버가 만들어 준 화면 조각이라 그대로 넣는다.
    holder.innerHTML = await response.text();
  } catch {
    setHtml(holder, html`<div class="as-card-chart__status as-card-chart__status--error">기록을 불러오지 못했습니다. 다시 눌러주세요.</div>`);
  }
}

function dateTimeText(entry: DateEntry | null | undefined): string {
  const date = String(entry?.date || '').trim();
  const time = String(entry?.time || '').trim();
  if (!date || date === '-') return '-';
  return time ? `${date} ${time}` : date;
}

/** 담당자가 여럿이면 대표를 맨 앞에 적는다. 서버의 `order_manager_names` 와 같은 규칙이다. */
function managerText(manager: ManagerEntry | string | null | undefined): string {
  const entry: ManagerEntry = manager && typeof manager === 'object' ? manager : { name: manager };
  const written = String(entry.name || '').split(/[,/\n]/).map((name) => name.trim()).filter(Boolean);
  const [lead] = written;
  if (written.length === 1 && lead && Array.isArray(entry.names) && entry.names.includes(lead)) {
    return [lead, ...entry.names.filter((name) => name !== lead)].join(', ');
  }
  return written.join(', ') || '-';
}

/** 폭 · 깊이 · 높이. 따로 적힌 것이 없으면 `100x60x200` 처럼 한 줄로 적힌 규격을 나눈다. */
function itemSize(item: Item): Text[] {
  const size = [item.spec_width, item.spec_depth, item.spec_height];
  if (size.some(Boolean) || !item.spec) return size;
  const parts = String(item.spec).trim().split(/[xX*×]/).map((part) => part.trim());
  return parts.length >= 3 ? parts.slice(0, 3) : size;
}

function itemRowHtml(item: Item): Html {
  const cells = [item.product_name || item.name, ...itemSize(item), item.internal, item.color];
  return html`<tr>${cells.map((cell) => html`<td>${cell || '-'}</td>`)}</tr>`;
}

function itemsHtml(items: Item[]): Html {
  if (!items.length) return html`<div class="text-muted mt-2">제품 항목 없음</div>`;
  return html`
    <div class="table-responsive mt-3">
      <table class="table table-bordered table-sm">
        <thead class="table-light"><tr><th>제품명</th><th>규격 W</th><th>규격 D</th><th>규격 H</th><th>내부</th><th>색상</th></tr></thead>
        <tbody>${items.map(itemRowHtml)}</tbody>
      </table>
    </div>`;
}

function detailRow(label: string, value: Text): Html {
  return html`
    <div class="detail-row">
      <span class="detail-label">${label}</span>
      <span class="detail-value">${value || '-'}</span>
    </div>`;
}

function section(icon: string, title: string, body: Html | Html[]): Html {
  return html`
    <div class="detail-section">
      <div class="detail-section-title"><i class="fas ${icon}"></i> ${title}</div>
      ${body}
    </div>`;
}

function detailHtml({ parties, site, schedule, items }: OrderContent): Html {
  const customer = parties?.customer;
  return html`
    ${section('fa-user', '고객 정보', [
      detailRow('고객명', customer?.name),
      detailRow('연락처', customer?.phone),
      detailRow('주소', site?.address_full || site?.address_main),
      detailRow('담당자', managerText(parties?.manager)),
    ])}
    ${section('fa-ruler-combined', '실측 정보', [
      detailRow('실측일', dateTimeText(schedule?.measurement)),
      detailRow('시공일', dateTimeText(schedule?.construction)),
      detailRow('실측 특이사항', schedule?.measurement?.note),
      detailRow('주소 특이사항', site?.address_note),
      detailRow('연락처 특이사항', customer?.phone_note),
    ])}
    ${section('fa-box', '제품 항목', itemsHtml(items || []))}`;
}

/** 상세 칸을 먼저 보이고 내용을 받아 채운다. 휴대폰은 칸이 보이는 것을 보고 아래 창으로 올린다. */
export async function loadOrderDetail(orderId: number): Promise<void> {
  const content = document.getElementById('order-detail-content')!;
  document.getElementById('order-detail-panel')!.style.display = 'block';
  setHtml(content, html`<div class="text-muted text-center py-3"><i class="fas fa-spinner fa-spin"></i> 로딩 중...</div>`);
  try {
    const [structured] = await Promise.all([
      fetch(`/api/orders/${orderId}/structured`).then((response) => response.json()),
      // 첨부 목록은 보여 주지 않지만, 받지 못하면 상세도 실패로 알린다.
      fetch(`/api/orders/${orderId}/attachments`).then((response) => response.json()),
    ]) as [{ structured_data?: OrderContent | null } | null, unknown];
    setHtml(content, detailHtml(structured?.structured_data || {}));
  } catch (error) {
    console.error('주문 상세 로드 실패:', error);
    setHtml(content, html`<div class="text-danger">로드 실패: ${(error as Error).message}</div>`);
  }
}

export function closeOrderDetail(): void {
  document.getElementById('order-detail-panel')!.style.display = 'none';
  setSelectedOrderId(null);
  document.querySelectorAll('.order-item').forEach((item) => item.classList.remove('selected'));
}
