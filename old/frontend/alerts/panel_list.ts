/** 알림 목록을 받아 창에 그린다. */
import { html, NOTHING, setHtml, type Html } from '../shell/html';

interface Notice {
  id?: number | string | null;
  title?: string | null;
  message?: string | null;
  notification_type?: string;
  created_at?: string | null;
  deep_link_url?: string | null;
  is_read?: boolean;
  is_urgent?: boolean;
  /** 급한 알림을 확인한 때. */
  ack_at?: string | null;
}

interface ListAnswer {
  success?: boolean;
  notifications?: Notice[] | null;
}

const LIST_LIMIT = 30;
/** 글에 든 채널톡 주소를 '상담 열기' 링크로 바꿔 보이는 알림. */
const CONSULT_LINK_TYPES = ['CS_PROMISE_OVERDUE', 'CS_MORNING_REPORT', 'CS_INBOUND_MISSING'];
/** 주소 앞에 '상담 열기' 나 상담 번호가 적혀 있으면 함께 뺀다. */
const CONSULT_LINK_RE = /(?:상담 (?:열기|[\w-]+) )?(https:\/\/desk\.channel\.io\/#\/channels\/[\w-]+\/user_chats\/[\w-]+)/g;

let listLoading = false;

/** "2026-12-16T14:00:00" 을 "12-16 14:00" 으로 줄인다. */
function formatTime(iso: string | null | undefined): string {
  if (!iso) return '';
  return String(iso).substring(5, 16).replace('T', ' ');
}

function deepHref(noti: Notice): string {
  if (noti.deep_link_url) return noti.deep_link_url;
  if (noti.id) return `/erp/notifications/${encodeURIComponent(noti.id)}/open`;
  return '';
}

function messageHtml(noti: Notice): Html {
  if (!noti.message) return NOTHING;
  if (!CONSULT_LINK_TYPES.includes(noti.notification_type ?? '')) return html`${noti.message}`;
  // 묶음이 하나 있는 식으로 나누면 글과 주소가 번갈아 나온다.
  const pieces = String(noti.message).split(CONSULT_LINK_RE).map((piece, at) => (at % 2
    ? html`<a class="erp-mobile-notif-item__link" href="${piece}" target="_blank" rel="noopener" data-foms-notif-consult>상담 열기</a>`
    : html`${piece}`));
  return html`${pieces}`;
}

/** 누르면 옮겨 가는 부분. 글 안에 상담 링크가 있으면 링크가 겹치지 않게 `div` 로 두지만, 누르면 하는 일은 같다. */
function bodyHtml(noti: Notice): Html {
  const message = messageHtml(noti);
  const href = deepHref(noti);
  const isLink = !!href && !message.text.includes('data-foms-notif-consult');
  const tag = isLink ? 'a' : 'div';
  const link = isLink ? html` href="${href}"` : NOTHING;
  const target = href ? html` data-foms-notif-href="${href}"` : NOTHING;
  return html`
    <${tag} class="erp-mobile-notif-item__body" data-foms-notif-item${link}${target}>
      <div class="erp-mobile-notif-item__head">
        <strong class="erp-mobile-notif-item__title">${noti.is_urgent ? html`<span class="erp-mobile-notif-item__flag">긴급</span> ` : NOTHING}${noti.title}</strong>
        <time class="erp-mobile-notif-item__time">${formatTime(noti.created_at)}</time>
      </div>
      ${message.text ? html`<p class="erp-mobile-notif-item__msg">${message}</p>` : NOTHING}
    </${tag}>`;
}

/** 맨 위에 붙은 급한 알림에는 급한 확인 단추를, 그 밖의 안 읽은 알림에는 옮겨 가지 않고 읽음만 남기는 단추를 단다. */
function checkButton(noti: Notice, isPinned: boolean): Html {
  if (isPinned) {
    return html`
      <button type="button" class="erp-mobile-notif-item__act erp-mobile-notif-item__act--ack" data-foms-notif-ack data-foms-notif-id="${noti.id}">
        <i class="fas fa-check" aria-hidden="true"></i> 확인</button>`;
  }
  if (noti.is_read) return NOTHING;
  return html`
    <button type="button" class="erp-mobile-notif-item__act erp-mobile-notif-item__act--read" data-foms-notif-read-item
      data-foms-notif-id="${noti.id}" aria-label="이 알림 확인(읽음)" title="확인">
      <i class="fas fa-check" aria-hidden="true"></i> 확인</button>`;
}

/** 단추는 본문 링크 안에 넣지 않고 그 옆에 둔다. */
function actionsHtml(noti: Notice, isPinned: boolean): Html {
  if (noti.id == null) return NOTHING;
  return html`
    <div class="erp-mobile-notif-item__actions">
      ${checkButton(noti, isPinned)}
      <button type="button" class="erp-mobile-notif-item__act erp-mobile-notif-item__act--archive" data-foms-notif-archive-item
        data-foms-notif-id="${noti.id}" aria-label="이 알림 삭제" title="삭제">
        <i class="fas fa-trash-can" aria-hidden="true"></i></button>
    </div>`;
}

function itemHtml(noti: Notice, isPinned: boolean): Html {
  const look = `${noti.is_read ? '' : ' is-unread'}${noti.is_urgent ? ' is-urgent' : ''}`;
  const id = noti.id == null ? NOTHING : html` data-foms-notif-id="${noti.id}"`;
  const unread = noti.is_read ? NOTHING : html` data-foms-notif-unread="1"`;
  return html`
    <div class="erp-mobile-notif-item${look}" data-foms-notif-row${id}${unread}>
      ${bodyHtml(noti)}
      ${actionsHtml(noti, isPinned)}
    </div>`;
}

/** 확인하지 않은 급한 알림은 읽었어도 맨 위에 붙여 둔다. */
function isPinned(noti: Notice): boolean {
  return !!noti.is_urgent && !noti.ack_at;
}

function renderListRows(notifications: Notice[]): void {
  const listEl = document.querySelector('[data-foms-notif-list]');
  const urgentEl = document.querySelector<HTMLElement>('[data-foms-notif-urgent]');
  if (!listEl) return;
  if (urgentEl) {
    urgentEl.hidden = true;
    urgentEl.innerHTML = '';
  }
  const items = Array.isArray(notifications) ? notifications : [];
  if (!items.length) {
    setHtml(listEl, html`
      <div class="erp-mobile-notif-empty">
        <i class="far fa-bell-slash" aria-hidden="true"></i>
        <span>알림이 없습니다.</span>
      </div>`);
    return;
  }
  const urgent = items.filter(isPinned);
  if (urgentEl && urgent.length) {
    setHtml(urgentEl, html`
      <div class="erp-mobile-notif-sheet__urgent-label">긴급 · 확인 필요</div>
      ${urgent.map((noti) => itemHtml(noti, true))}`);
    urgentEl.hidden = false;
  }
  setHtml(listEl, html`${items.filter((noti) => !isPinned(noti)).map((noti) => itemHtml(noti, false))}`);
}

function renderList(notifications: Notice[]): void {
  renderListRows(notifications);
  // 알림을 눌러 들어온 화면이 그 줄을 짚을 수 있게, 다 그렸다고 알린다.
  document.dispatchEvent(new CustomEvent('foms:notif-list-rendered'));
}

async function fetchList(): Promise<Notice[]> {
  const res = await fetch(`/erp/api/notifications?limit=${LIST_LIMIT}`, {
    headers: { Accept: 'application/json' },
    credentials: 'same-origin',
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  const data = await res.json() as ListAnswer | null;
  if (!data?.success) throw new Error('notification API error');
  return data.notifications || [];
}

export async function loadList(): Promise<void> {
  const listEl = document.querySelector('[data-foms-notif-list]');
  if (!listEl || listLoading) return;
  listLoading = true;
  setHtml(listEl, html`
    <div class="erp-mobile-notif-sheet__placeholder" data-foms-notif-placeholder>
      <div class="spinner-border spinner-border-sm text-primary" role="status"></div> 로딩 중...</div>`);
  try {
    renderList(await fetchList());
  } catch (err) {
    console.error('mobile notification list error:', err);
    // 기다리는 사이에 화면이 바뀌었을 수 있어 자리를 다시 찾는다.
    const el = document.querySelector('[data-foms-notif-list]');
    if (el) {
      setHtml(el, html`
        <div class="erp-mobile-notif-error">
          <i class="fas fa-exclamation-circle" aria-hidden="true"></i> 알림을 불러오지 못했습니다.</div>`);
    }
  } finally {
    listLoading = false;
  }
}
