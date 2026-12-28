/** AS 날짜가 일정과 어긋나면 알려 준다. */

declare global {
  interface Window {
    __FOMS_AS_DRIFT_BANNER_BOUND?: boolean;
  }
}

/** 서버가 준 답. 본문을 못 읽어도 실패 답으로 만든다. */
interface Reply {
  ok: boolean;
  status: number;
  data: { success?: boolean; message?: string; error?: string };
}

const HOOKS = '.js-as-banner-drift-relink, .js-as-banner-drift-ack, .js-as-banner-drift-unlink';

/**
 * 답 본문을 글로 받아 조심해서 읽는다. 로그인이 끝나면 서버가 로그인 화면을 200 으로 돌려주는데,
 * 곧바로 res.json() 을 쓰면 단추가 아무 말 없이 멈춘다. 못 읽으면 상태 번호를 담은 실패 답으로 만든다.
 */
function parseJsonResponse(r: Response): Promise<Reply> {
  return r.text().then((text) => {
    let data: Reply['data'] | null = null;
    try {
      data = text ? JSON.parse(text) : null;
    } catch (e) {
      data = null;
    }
    if (!data || typeof data !== 'object') {
      data = { success: false, message: '서버 응답 오류 (' + r.status + ')' };
    }
    return { ok: r.ok, status: r.status, data: data };
  });
}

function postJson(url: string, body: unknown): Promise<Reply> {
  return fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
    credentials: 'same-origin',
    body: JSON.stringify(body),
  }).then(parseJsonResponse);
}

/** 실패 사유를 사람이 읽을 문장으로. 없으면 fallback. */
function errorText(res: Reply, fallback: string): string {
  const d: Reply['data'] = (res && res.data) || {};
  return String(d.message || d.error || fallback);
}

function showMessage(banner: Element | null, text: string): void {
  const slot = banner ? banner.querySelector('[data-as-drift-banner-msg]') : null;
  if (slot) {
    slot.textContent = text;
    return;
  }
  window.alert(text);
}

/** 다시 맞출 때 먼저 하는 일. 방문일은 늘 쓰는 길(update_order_field)로만 적는다. */
function writeAsVisitDate(orderId: string, refCurrentDate: string): Promise<Reply> {
  return postJson('/api/update_order_field', {
    order_id: Number(orderId),
    field_name: 'as_visit_date',
    value: refCurrentDate,
  }).then((res) => {
    if (!res.ok || res.data.success !== true) {
      throw new Error(errorText(res, 'AS 방문일 저장에 실패했습니다.'));
    }
    return res;
  });
}

function postScheduleLink(orderId: string, action: string): Promise<Reply> {
  return postJson(
    '/api/orders/' + encodeURIComponent(orderId) + '/as/schedule-link',
    { action: action }
  ).then((res) => {
    if (!res.ok || res.data.success !== true) {
      throw new Error(errorText(res, '기준 일정 처리에 실패했습니다.'));
    }
    return res;
  });
}

/** 되돌릴 수 없거나 따로 바뀐 값을 덮는 일은 먼저 묻는다. */
function confirmed(banner: HTMLElement, isRelink: boolean, isUnlink: boolean): boolean {
  if (isUnlink && !window.confirm('기준 일정 연결을 해제할까요? AS 방문일은 그대로 둡니다.')) return false;
  // both_moved 는 방문일도 따로 바뀐 상태다. 다시 맞추면 그 값을 덮어쓴다.
  if (isRelink && banner.dataset.driftState === 'both_moved'
    && !window.confirm('AS 방문일이 따로 변경돼 있습니다. 기준 주문의 새 일정('
      + (banner.dataset.refCurrentDate || '') + ')으로 덮어쓸까요?')) return false;
  return true;
}

function rewriteVisitDate(orderId: string, refCurrentDate: string): Promise<unknown> {
  return refCurrentDate
    ? writeAsVisitDate(orderId, refCurrentDate)
    : Promise.reject(new Error('기준 주문의 새 일정을 알 수 없습니다.'));
}

function send(btn: HTMLButtonElement, banner: HTMLElement, orderId: string, action: string): void {
  showMessage(banner, '');
  btn.disabled = true;
  const first = action === 'relink'
    ? rewriteVisitDate(orderId, banner.dataset.refCurrentDate || '')
    : Promise.resolve();
  first
    .then(() => postScheduleLink(orderId, action))
    .then(() => {
      // 띠의 글과 AS 탭 표시는 서버가 만든다. 여기서 다시 짜지 않고 화면을 다시 그린다.
      window.location.reload();
    })
    .catch((err: unknown) => {
      btn.disabled = false;
      const message = err instanceof Error ? err.message : '';
      showMessage(banner, String(message || err || '기준 일정 처리 중 오류가 발생했습니다.'));
    });
}

function onClick(e: MouseEvent): void {
  const btn = e.target instanceof Element ? e.target.closest<HTMLButtonElement>(HOOKS) : null;
  if (!btn) return;
  e.preventDefault();
  e.stopPropagation();
  const banner = btn.closest<HTMLElement>('.foms-as-drift-banner');
  if (!banner) return;
  const orderId = banner.dataset.asOrderId;
  if (!orderId) return;
  const isRelink = btn.classList.contains('js-as-banner-drift-relink');
  const isUnlink = btn.classList.contains('js-as-banner-drift-unlink');
  if (!confirmed(banner, isRelink, isUnlink)) return;
  send(btn, banner, orderId, isRelink ? 'relink' : (isUnlink ? 'unlink' : 'ack'));
}

export function startAsDrift(): void {
  if (window.__FOMS_AS_DRIFT_BANNER_BOUND) return; // noqa: FOMS1 — 옛 스크립트와 함께 보는 '한 번만 묶기' 표시
  window.__FOMS_AS_DRIFT_BANNER_BOUND = true; // noqa: FOMS1 — 옛 스크립트와 함께 보는 '한 번만 묶기' 표시
  document.addEventListener('click', onClick); // perf-ok: 창에 남긴 표시로 탭마다 한 번만 묶는다
}
