/** 보낸 링크 목록 · 고객이 본 기록 · 회수. */
import { type Html, NOTHING, html, setHtml } from '../shell/html';
import { KIND_LABELS, type Reply, currentOrderId, errorLabel, readReply, sending, setNotice, showIssued } from './send-parts';

interface Link {
  share_id: number;
  kind: string;
  status: string;
  created_at: string | null;
  view_count?: number;
}

interface Seen {
  snapshot_id: number;
  first_viewed_at: string | null;
  view_count?: number;
  source?: string;
  summary?: { balance_amount?: number; deposit_amount?: number; items_count?: number } | null;
}

const STATUS_LABELS: Readonly<Record<string, string>> = { active: '활성', expired: '만료', revoked: '회수됨' };

const KOREAN_TIME = new Intl.DateTimeFormat('en-CA', {
  timeZone: 'Asia/Seoul', year: 'numeric', month: '2-digit', day: '2-digit',
  hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
});

/** 서버 시각을 한국 시각 'YYYY-MM-DD HH:MM' 으로 바꾼다. 시간대가 적히지 않은 값은 세계 표준시로 본다. */
function koreanMinute(value: string | null): string {
  if (!value) return '';
  const iso = value.replace(' ', 'T');
  const moment = new Date(/(Z|[+-]\d{2}:?\d{2})$/i.test(iso) ? iso : `${iso}Z`);
  if (Number.isNaN(moment.getTime())) return value.replace('T', ' ').slice(0, 16);
  const part = Object.fromEntries(KOREAN_TIME.formatToParts(moment).map(({ type, value: text }) => [type, text]));
  return `${part.year}-${part.month}-${part.day} ${part.hour}:${part.minute}`;
}

/** 도면 링크에는 고객이 본 기록이 쌓이지 않으므로 그 단추가 없다. */
function linkButtons(link: Link): Html {
  const seen = link.kind === 'estimate' || link.kind === 'bundle'
    ? html`<button type="button" class="btn btn-outline-secondary btn-sm text-nowrap" data-share-history="${link.share_id}">고객이 본 내용</button>`
    : NOTHING;
  const revoke = link.status === 'active'
    ? html`<button type="button" class="btn btn-outline-danger btn-sm text-nowrap" data-share-revoke="${link.share_id}">회수</button>`
    : NOTHING;
  return html`${seen}${revoke}`;
}

function linkRow(link: Link): Html {
  const tone = link.status === 'active' ? 'text-bg-success' : 'text-bg-secondary';
  const about = `${KIND_LABELS[link.kind] ?? link.kind} · ${koreanMinute(link.created_at)} · 열람 ${link.view_count || 0}회`;
  return html`
    <li class="list-group-item d-flex justify-content-between align-items-center gap-2 flex-wrap">
      <span class="small">${about}</span>
      <span class="d-flex align-items-center gap-2 flex-shrink-0">
        <span class="badge text-nowrap ${tone}">${STATUS_LABELS[link.status] ?? link.status}</span>
        ${linkButtons(link)}
      </span>
    </li>`;
}

function won(value: number | undefined): string {
  return `${(Number(value) || 0).toLocaleString('ko-KR')}원`;
}

function seenRow(seen: Seen): Html {
  const views = seen.view_count ?? 0;
  const when = `${koreanMinute(seen.first_viewed_at)}${views > 1 ? ` · ${views}회` : ''}${seen.source === 'stored' ? ' · 발급 저장본' : ''}`;
  const { balance_amount: balance, deposit_amount: deposit, items_count: items } = seen.summary ?? {};
  return html`
    <li class="list-group-item d-flex justify-content-between align-items-center gap-2">
      <span class="small">${when}
        <br><span class="text-muted">잔금 ${won(balance)} · 예약금 ${won(deposit)} · 품목 ${items || 0}개</span></span>
      <button type="button" class="btn btn-outline-primary btn-sm text-nowrap flex-shrink-0" data-share-history-open="${seen.snapshot_id}">그때 화면 보기</button>
    </li>`;
}

function seenList(reply: Reply<{ items?: Seen[] }> | null): Html {
  if (!reply?.success || !reply.data) return html`<div class="small text-danger">기록을 불러오지 못했습니다.</div>`;
  const items = reply.data.items ?? [];
  if (!items.length) return html`<div class="small text-muted">아직 고객이 열람한 기록이 없습니다.</div>`;
  return html`
    <div class="small fw-semibold mb-1">고객이 본 계약서 기록 (${items.length}건)</div>
    <ul class="list-group list-group-flush">${items.map(seenRow)}</ul>`;
}

/** 계약서 링크는 여는 때마다 지금 내용을 보여 준다. 고객이 언제 얼마짜리를 봤는지 목록 아래에 편다. */
export async function openHistory(shareId: string): Promise<void> {
  const box = document.getElementById('erp-share-history');
  if (!box) return;
  setHtml(box, html`<div class="small text-muted">불러오는 중…</div>`);
  try {
    setHtml(box, seenList(await readReply(`/api/share/history/${shareId}`)));
  } catch {
    setHtml(box, html`<div class="small text-danger">기록을 불러오지 못했습니다 — ${errorLabel('network')}</div>`);
  }
}

function renderList(links: Link[] | undefined): void {
  const box = document.getElementById('erp-share-list');
  if (!box) return;
  if (!links?.length) {
    setHtml(box, html`<div class="small text-muted">발급된 링크가 없습니다.</div>`);
    return;
  }
  setHtml(box, html`<ul class="list-group list-group-flush">${links.map(linkRow)}</ul>`);
  // 목록을 새로 그리면 펴 둔 기록이 어느 링크의 것인지 알 수 없어 비운다.
  const history = document.getElementById('erp-share-history');
  if (history) setHtml(history, NOTHING);
}

export async function refreshList(): Promise<void> {
  const orderId = currentOrderId();
  if (!orderId) return;
  try {
    const reply = await readReply<{ items?: Link[] }>(`/api/share/list/${orderId}`);
    if (reply?.success && reply.data) renderList(reply.data.items);
  } catch {
    setNotice(`이력을 불러오지 못했습니다 — ${errorLabel('network')}`);
  }
}

export async function revoke(shareId: string): Promise<void> {
  if (!window.confirm('이 공유 링크를 회수할까요? 고객은 즉시 열람할 수 없게 됩니다.')) return;
  try {
    const response = await fetch(`/api/share/revoke/${shareId}`, { method: 'POST', credentials: 'same-origin' });
    const reply = await response.json() as Reply<unknown> | null;
    if (!reply?.success) {
      setNotice(`회수 실패 — ${errorLabel(reply?.error)}`);
      return;
    }
    if (String(sending.issued?.shareId) === shareId) {
      sending.issued = null;
      showIssued('');
    }
    await refreshList();
  } catch {
    setNotice(`회수 실패 — ${errorLabel('network')}`);
  }
}
