/** 보낸 기록 창. 칩을 누르면 이 주문에서 지금까지 보낸 것을 서버에서 받아 보여 준다. */
import '../shell/shared-scripts';
import { orderPage } from './order_page';
import { shownOrderId } from './trace';
import { formatWhen, parseWhen, SHARE_KIND_LABELS, shownReason } from './trace_chip';

/** 이력 API 의 한 건. 종류마다 payload 에 쓰는 칸이 다르다. */
interface SentEvent {
  event_type?: string;
  payload?: Payload | null;
  created_at?: string | null;
  created_by_name?: string | null;
}

interface Payload {
  push_kind?: string;
  is_resend?: boolean;
  status?: string | null;
  kind?: string | null;
  error?: string | null;
}

/** 주문에 남아 있는 마지막 PUSH. */
interface PushRecord {
  sent_at?: string | null;
  is_modified?: boolean;
  change_log?: Array<{ by?: string | null } | null>;
}

interface Summary {
  failed: boolean;
  kind: string;
  error: string;
}

/** 실측 예약 안내, 공유 링크, PUSH. 칩은 마지막 한 건만 보이므로 지난 것은 이 창에서만 볼 수 있다. */
const HISTORY_EVENT_TYPES = 'ALIMTALK_SENT,ALIMTALK_FAILED,SHARE_ALIMTALK,SHARE_SMS,CHANNELTALK_PUSH';

/** PUSH 단추의 이름. foms/services/order_event_display.py 와 같은 글이다. */
const PUSH_KIND_LABELS: Record<string, string> = {
  measurement: '영발 PUSH', measure_room: '실측 PUSH', drawing: '발주 PUSH',
  drawing_room: '도면방 PUSH', estimate: '견적서 PUSH', as: 'AS PUSH',
};

const SHARE_EVENT_TYPES = ['SHARE_ALIMTALK', 'SHARE_SMS'];

/** 공유 링크는 한 건의 status 가 in_flight 에서 sent 나 failed 로 바뀐다. in_flight 에서 멈춘 것은 갔는지 모르므로 보냈다고 하지 않는다. */
function describeShare(eventType: string | undefined, payload: Payload): Summary {
  const status = String(payload.status || '');
  const via = eventType === 'SHARE_SMS' ? '문자' : '알림톡';
  return {
    failed: status !== 'sent',
    kind: (SHARE_KIND_LABELS[payload.kind as string] || '공유 링크') + ' · ' + via,
    error: status === 'in_flight' ? 'in_flight' : String(payload.error || ''),
  };
}

/** 이력 한 건의 제목과 성패를 종류에 맞게 읽는다. */
function describeEvent(event: SentEvent): Summary {
  const payload = event.payload && typeof event.payload === 'object' ? event.payload : {};
  if (event.event_type === 'CHANNELTALK_PUSH') {
    return {
      failed: false,
      kind: (PUSH_KIND_LABELS[payload.push_kind as string] || 'PUSH') + (payload.is_resend ? ' · 다시 보냄' : ''),
      error: '',
    };
  }
  if (SHARE_EVENT_TYPES.indexOf(event.event_type as string) !== -1) {
    return describeShare(event.event_type, payload);
  }
  return {
    failed: event.event_type === 'ALIMTALK_FAILED',
    kind: '실측 예약 안내',
    error: String(payload.error || ''),
  };
}

function buildLogItem(event: SentEvent): HTMLLIElement {
  const info = describeEvent(event);
  const failed = info.failed;
  const item = document.createElement('li');
  item.className = 'erp-alimtalk-trace-log__item';

  const mark = document.createElement('span');
  mark.className = 'erp-alimtalk-trace-log__mark erp-alimtalk-trace-log__mark--'
    + (failed ? 'bad' : 'ok');
  mark.setAttribute('aria-hidden', 'true');
  mark.textContent = failed ? '!' : '✓';
  item.appendChild(mark);

  const body = document.createElement('div');
  body.className = 'erp-alimtalk-trace-log__body';

  const head = document.createElement('div');
  head.className = 'erp-alimtalk-trace-log__head';
  const when = document.createElement('span');
  when.className = 'erp-alimtalk-trace-log__when';
  when.textContent = formatWhen(event.created_at) || String(event.created_at || '');
  head.appendChild(when);
  const kind = document.createElement('span');
  kind.className = 'erp-alimtalk-trace-log__kind';
  kind.textContent = info.kind;
  head.appendChild(kind);
  const who = document.createElement('span');
  who.className = 'erp-alimtalk-trace-log__who';
  who.textContent = event.created_by_name || '자동 발송';
  head.appendChild(who);
  body.appendChild(head);

  if (failed && info.error) {
    const sub = document.createElement('div');
    sub.className = 'erp-alimtalk-trace-log__reason';
    sub.textContent = info.error === 'in_flight'
      ? '발송 진행 중 기록'
      : shownReason(info.error);
    body.appendChild(sub);
  }
  item.appendChild(body);
  return item;
}

/** PUSH 종류마다 주문에 마지막 기록이 남는 칸. */
const PUSH_HISTORY_KEYS: Record<string, string> = {
  measurement: 'channeltalk_push', measure_room: 'channeltalk_push_measure_room',
  drawing: 'channeltalk_push_drawing', drawing_room: 'channeltalk_push_drawing_room',
  estimate: 'channeltalk_push_estimate', as: 'channeltalk_push_as',
};

/**
 * 이력에 없는 PUSH 를 주문에 남은 마지막 기록으로 채우고 새것부터 늘어놓는다.
 * 옛날 PUSH 는 이력이 따로 남지 않아, 채우지 않으면 칩에는 있는데 이 창에는 없다.
 */
function withSnapshotPushes(events: SentEvent[]): SentEvent[] {
  const sd = orderPage.__erpLastStructuredData;
  if (!sd || typeof sd !== 'object') return events;
  const seen: Record<string, boolean> = {};
  events.forEach(function (ev) {
    if (ev.event_type === 'CHANNELTALK_PUSH' && ev.payload) seen[ev.payload.push_kind as string] = true;
  });
  const out = events.slice();
  Object.keys(PUSH_HISTORY_KEYS).forEach(function (kind) {
    const record = sd[PUSH_HISTORY_KEYS[kind]!] as PushRecord | null | undefined;
    if (seen[kind] || !record || typeof record !== 'object' || !record.sent_at) return;
    const log = Array.isArray(record.change_log) ? record.change_log : [];
    const last = log.length ? log[log.length - 1] : null;
    out.push({
      event_type: 'CHANNELTALK_PUSH',
      payload: { push_kind: kind, is_resend: !!record.is_modified },
      created_at: record.sent_at,
      created_by_name: (last && last.by) || '보낸 사람 기록 없음',
    });
  });
  return out.sort(function (a, b) {
    const tb = parseWhen(b.created_at);
    const ta = parseWhen(a.created_at);
    return (isNaN(tb) ? -Infinity : tb) - (isNaN(ta) ? -Infinity : ta);
  });
}

/** 보여 줄 기록이 없을 때 목록 자리에 까닭을 쓴다. */
function appendNote(list: HTMLElement, text: string): void {
  const note = document.createElement('li');
  note.className = 'erp-alimtalk-trace-log__empty';
  note.textContent = text;
  list.appendChild(note);
}

/** 이력을 서버에서 받아 창을 채운다. */
function loadHistory(): void {
  const list = document.getElementById('erp-alimtalk-trace-log');
  const count = document.getElementById('erp-alimtalk-trace-count');
  const orderId = shownOrderId();
  if (!list) return;
  list.textContent = '';
  if (count) count.textContent = '';
  if (!orderId) {
    appendNote(list, '아직 저장되지 않은 주문입니다.');
    return;
  }
  fetch('/api/orders/' + orderId + '/events?limit=50&event_type=' + HISTORY_EVENT_TYPES, {
    credentials: 'same-origin',
  })
    .then(function (res) { return res.json(); })
    .then(function (body: { success?: boolean; events?: SentEvent[] } | null) {
      if (!body || body.success !== true) throw new Error('load failed');
      const events = withSnapshotPushes(Array.isArray(body.events) ? body.events : []);
      if (!events.length) {
        appendNote(list, '아직 보낸 기록이 없습니다.');
        return;
      }
      for (let i = 0; i < events.length; i += 1) {
        list.appendChild(buildLogItem(events[i]!));
      }
      if (count) count.textContent = events.length + '건';
    })
    .catch(function () {
      appendNote(list, '이력을 불러오지 못했습니다. 잠시 후 다시 시도해주세요.');
    });
}

/** 창을 연다. 창이나 bootstrap 이 없는 화면에서는 아무 일도 하지 않는다. */
export function openHistory(): void {
  const modalEl = document.getElementById('erpAlimtalkTraceModal');
  if (!modalEl || !window.bootstrap || !window.bootstrap.Modal) return;
  loadHistory();
  window.bootstrap.Modal.getOrCreateInstance!(modalEl).show();
}

/** 칩과 고르는 창의 단추, 주문 화면의 발송 기록 줄(erp-send-trace.js)이 함께 쓰는 표시를 받는다. */
export function onOpenClick(ev: Event): void {
  const target = ev.target as Element | null;
  if (!target || typeof target.closest !== 'function') return;
  if (!target.closest('[data-erp-alimtalk-trace-open]')) return;
  ev.preventDefault();
  openHistory();
}
