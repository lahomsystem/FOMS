/** 품목마다 시공이 끝난 표시를 붙인다. */
import { offer } from '../../shell/hub';

const HOST_SEL = '#erp-items[data-item-construction-done]';
const LINE_CLASS = 'erp-item-done-line';
const UNDO_SEL = '[data-erp-item-done-undo]';
const REASON_MAX = 200;

function safeJsonParse(val, fb) {
  try {
    const s = String(val || '').trim();
    if (!s) return fb;
    const o = JSON.parse(s);
    return (o && typeof o === 'object') ? o : fb;
  } catch (_) {
    return fb;
  }
}

function readConfig(host) {
  const cfg = safeJsonParse(host.getAttribute('data-item-construction-done'), null);
  if (!cfg || !Array.isArray(cfg.records) || !cfg.records.length) return null;
  return cfg;
}

function lineFor(record, canUndo) {
  const line = document.createElement('div');
  line.className = LINE_CLASS;
  const text = document.createElement('span');
  text.textContent = String(record.label || '시공 끝');
  line.appendChild(text);
  if (canUndo) {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'erp-item-done-line__undo';
    btn.setAttribute('data-erp-item-done-undo', '');
    btn.setAttribute('data-uid', String(record.uid || ''));
    btn.setAttribute('data-name', String(record.name || ''));
    btn.textContent = '되돌리기';
    line.appendChild(btn);
  }
  return line;
}

function decorate(host) {
  const cfg = readConfig(host);
  if (!cfg) return;
  cfg.records.forEach(function (record) {
    if (!record || !record.uid) return;
    const row = host.querySelector('.erp-item-row[data-item-uid="' + String(record.uid) + '"]');
    if (!row || row.querySelector('.' + LINE_CLASS)) return;
    const head = row.firstElementChild;
    const line = lineFor(record, !!cfg.can_undo);
    if (head && head.nextSibling) {
      row.insertBefore(line, head.nextSibling);
    } else {
      row.appendChild(line);
    }
  });
}

/**
 * 사유를 묻는다. 200자(REASON_MAX)를 넘기면 알린 뒤 적은 글을 채워 다시 묻는다(공용 사유 창은 손대지 않는다).
 * @param {string} name 제품 이름
 * @param {function(string): void} onReason
 * @param {string} [prefill] 다시 열 때 채울 글
 */
function askReason(name, onReason, prefill) {
  const tooLong = function (reason) {
    if (reason.length <= REASON_MAX) return false;
    window.alert('사유는 ' + REASON_MAX + '자까지 적을 수 있어요. 지금 ' + reason.length + '자예요.');
    askReason(name, onReason, reason);
    return true;
  };
  const sheet = window.FomsReasonSheet;
  const sheetEl = document.querySelector('[data-foms-reason-sheet]');
  if (sheet && typeof sheet.open === 'function' && sheetEl) {
    sheet.open({
      title: '시공 끝 되돌리기',
      actionLabel: '되돌리기',
      reasons: null,
      detailLabel: (name ? name + ' — ' : '') + '되돌리는 사유 (' + REASON_MAX + '자까지)',
      requireDetail: true,
      onSubmit: function (_code, detail) {
        const reason = String(detail || '').trim();
        if (!tooLong(reason)) onReason(reason);
      }
    });
    const box = sheetEl.querySelector('[data-foms-reason-detail]');
    if (box && prefill) box.value = prefill;
    return;
  }
  const typed = window.prompt((name ? name + ' ' : '') + '시공 끝 표시를 지웁니다. 사유를 적어 주세요(' + REASON_MAX + '자까지).',
    prefill || '');
  if (typed === null) return;
  const reason = String(typed).trim();
  if (!reason) {
    window.alert('사유를 적어 주세요.');
    return;
  }
  if (!tooLong(reason)) onReason(reason);
}

async function sendUndo(btn, orderId, uid, reason) {
  if (btn.getAttribute('data-busy') === '1') return;
  if (reason.length > REASON_MAX) {
    window.alert('사유는 ' + REASON_MAX + '자까지 적을 수 있어요.');
    return;
  }
  btn.setAttribute('data-busy', '1');
  btn.disabled = true;
  try {
    const res = await fetch('/api/orders/' + encodeURIComponent(orderId) + '/items/' + encodeURIComponent(uid)
      + '/construction-done/undo', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
      credentials: 'same-origin',
      body: JSON.stringify({ reason: reason })
    });
    let data = null;
    try {
      data = await res.json();
    } catch (_) {
      data = null;
    }
    if (!data || !data.success) {
      throw new Error((data && (data.error || data.message)) || '시공 끝 표시를 되돌리지 못했습니다.');
    }
    window.location.reload();
  } catch (err) {
    window.alert(String((err && err.message) || err || '시공 끝 표시를 되돌리지 못했습니다.'));
    btn.removeAttribute('data-busy');
    btn.disabled = false;
  }
}

function onClick(event) {
  const target = event.target;
  const btn = target && target.closest ? target.closest(UNDO_SEL) : null;
  if (!btn) return;
  event.preventDefault();
  const host = btn.closest(HOST_SEL);
  const cfg = host ? readConfig(host) : null;
  const uid = btn.getAttribute('data-uid') || '';
  if (!cfg || !cfg.can_undo || !cfg.order_id || !uid) return;
  askReason(btn.getAttribute('data-name') || '', function (reason) {
    sendUndo(btn, cfg.order_id, uid, reason);
  });
}

/**
 * 지금 문서의 #erp-items 를 찾아 글을 달고 지켜본다. 옛 지켜보기는 끊는다(조각 교체마다 다시 부른다).
 * 지켜보기는 window 에 하나만 둔다 — 파일이 두 번 실려도 앞 실행의 지켜보기까지 끊긴다.
 */
function start() {
  if (window.__fomsItemDoneObserver) {
    window.__fomsItemDoneObserver.disconnect();
    window.__fomsItemDoneObserver = null;
  }
  const host = document.querySelector(HOST_SEL);
  if (!host) return;
  decorate(host);
  if (typeof MutationObserver === 'function') {
    const observer = new MutationObserver(function () { decorate(host); });
    observer.observe(host, { childList: true, subtree: true });
    window.__fomsItemDoneObserver = observer;
  }
}

export function startConstructionDone(): void {
  offer('FomsItemConstructionDone', { start: start }, { forOldScripts: true });

  if (!window.__FOMS_ITEM_DONE_BOUND) {
    window.__FOMS_ITEM_DONE_BOUND = true;
    document.addEventListener('click', onClick);
    document.addEventListener('foms:main-content-swapped', function () { window.FomsItemConstructionDone.start(); });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', start);
  } else {
    start();
  }
}
