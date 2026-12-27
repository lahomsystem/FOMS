/** 띠의 표에서 집마다 보냈는지를 고쳐 적는다. */

/** 표의 한 줄. */
export interface DispatchRow {
  link_id: number;
  state: string;
  eligible?: boolean;
  sent_at?: string | null;
  /** 판매자센터에서 보낸 집인지. */
  sent_by_naver?: boolean;
  /** 취소 · 반품을 내어 빼고 보내는 상품주문의 수. */
  claim_excluded?: number;
  failure_reason?: string | null;
  reason?: string | null;
}

/** 지금까지 몇 집을 보냈고 몇 집이 남았는지. */
export interface DispatchState {
  state: string;
  sent: number;
  count: number;
  failed: number;
  /** 지금 보낼 수 있는 집의 수. */
  eligible: number;
  last_sent_time?: string | null;
  day_rows?: DispatchRow[] | null;
}

/** 발송 칸에 적을 것. */
interface CellWords {
  tone: string;
  label: string;
  detail: string;
}

export function rowOf(state: DispatchState, linkId: string): DispatchRow | null {
  return (state.day_rows || []).find((row) => String(row.link_id) === linkId) || null;
}

/** 지켜보는 동안 칸을 통째로 새로 적으므로 단추도 새로 만든다. 그러지 않으면 다시 보냈다가 또 실패한 집은 보낼 길이 없다. */
function retryButton(linkId: number): HTMLButtonElement {
  const btn = document.createElement('button');
  btn.type = 'button';
  btn.className = 'btn btn-sm btn-outline-danger mt-1';
  btn.setAttribute('data-naver-dispatch-retry', String(linkId));
  btn.textContent = '이 집 다시 보내기';
  return btn;
}

function sentDetail(row: DispatchRow): string {
  const sent = (row.sent_at || '') + (row.sent_by_naver ? ' · 판매자센터에서 보낸 건입니다' : '');
  if (!row.claim_excluded) return sent;
  return (sent ? sent + ' · ' : '') + '취소·반품 ' + row.claim_excluded + '건은 빼고 보냈습니다';
}

/** 처음 그린 띠(`dispatch_strip.html`)와 같은 글이어야 한다. 다르면 보낸 뒤에 말이 바뀐다. */
function cellWords(row: DispatchRow): CellWords {
  if (row.state === 'sent') return { tone: 'fw-semibold text-success', label: '발송됨', detail: sentDetail(row) };
  if (row.state === 'failed') return { tone: 'fw-semibold text-danger', label: '실패', detail: row.failure_reason || '' };
  if (row.eligible) {
    const detail = row.claim_excluded ? '클레임 ' + row.claim_excluded + '건은 빼고 보냅니다' : '';
    return { tone: 'text-muted small', label: '보낼 수 있음', detail };
  }
  return { tone: 'fw-semibold', label: '보낼 수 없음', detail: row.reason || '' };
}

/** 문서에서 줄을 찾는다. 지켜보는 동안 화면을 나갔다 왔으면 새로 그린 줄을 고쳐야 한다. */
export function paintRow(row: DispatchRow): void {
  const cell = document.querySelector(
    '[data-naver-dispatch-row="' + row.link_id + '"] [data-naver-dispatch-state-cell]');
  if (!cell) return;
  const words = cellWords(row);
  const label = document.createElement('span');
  label.className = words.tone;
  label.textContent = words.label;
  cell.textContent = '';
  cell.appendChild(label);
  if (words.detail) {
    const detail = document.createElement('div');
    detail.className = 'text-muted small';
    detail.textContent = words.detail;
    cell.appendChild(detail);
  }
  if (row.state === 'failed') cell.appendChild(retryButton(row.link_id));
}
