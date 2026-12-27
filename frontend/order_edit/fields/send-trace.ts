/** 손님에게 보낸 안내가 갔는지 보여 준다. */
import { html, type Html, NOTHING, setHtml } from '../../shell/html';
import { offer } from '../../shell/hub';
import '../shared/types';
import { type Chip, type SendModel, buildModel, shortWhen } from './send-trace-model';

/** 칩 하나를 그릴 때 읽는 칸. '아직 안 보냄' 칩은 시각이 없다. */
interface ChipFace {
    kind: Chip['kind'] | 'none';
    label: string;
    meta: string;
    resent: boolean;
}

/** 줄 그림 하나. `look` 은 그림에 붙일 class 다. */
const icon = (lines: Html, look = NOTHING): Html => html`<svg ${look}viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"
    stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">${lines}</svg>`;
const ICONS: Record<'alim' | 'push' | 'sms' | 'fail' | 'resend' | 'up' | 'down', Html> & { none?: undefined } = {
    alim: html`<path d="M21 11.5a8.4 8.4 0 0 1-9 8.4 9.6 9.6 0 0 1-3.6-.7L3 21l1.6-4.4A8 8 0 0 1 3 11.5 8.6 8.6 0 0 1 12 3a8.6 8.6 0 0 1 9 8.5z"></path>`,
    push: html`<path d="M22 2 11 13"></path><path d="M22 2 15 22l-4-9-9-4 20-7z"></path>`,
    sms: html`<rect x="6" y="2" width="12" height="20" rx="2"></rect><path d="M11 18h2"></path>`,
    fail: html`<circle cx="12" cy="12" r="10"></circle><path d="M12 7v6"></path><path d="M12 17h.01"></path>`,
    resend: html`<path d="M21 12a9 9 0 1 1-3-6.7"></path><path d="M21 3v6h-6"></path>`,
    up: html`<path d="m6 15 6-6 6 6"></path>`,
    down: html`<path d="m6 9 6 6 6-6"></path>`,
};

/** 그림을 맨 뒤에 붙인다. */
function addIcon(node: Element, lines: Html, look = NOTHING): void {
    const made = document.createElement('template');
    setHtml(made, icon(lines, look));
    node.append(made.content);
}

// 모바일에서 펼쳤는지. 다시 그려도(발송 직후 등) 펼친 채로 둔다.
let _foldOpen = false;

/** 칩 하나. 이력 창이 있으면 누르면 열리는 단추다. */
function _chip(chip: ChipFace, clickable: boolean): HTMLElement {
    const node = document.createElement(clickable ? 'button' : 'span') as HTMLButtonElement;
    if (clickable) {
        node.type = 'button';
        node.setAttribute('data-erp-alimtalk-trace-open', '1');
        node.title = '눌러서 발송 이력을 봅니다.';
    }
    node.className = 'erp-send-chip erp-send-chip--' + chip.kind;
    node.setAttribute('data-foms-no-autodismiss', '1');
    const lines = ICONS[chip.kind];
    if (lines) addIcon(node, lines);
    const label = document.createElement('span');
    label.className = 'erp-send-chip__label';
    label.textContent = chip.label;
    node.appendChild(label);
    if (chip.resent) {
        addIcon(node, ICONS.resend, html`class="erp-send-chip__re" `);
        node.setAttribute('aria-label', chip.label + ' 다시 보냄 ' + chip.meta);
    }
    if (chip.meta) {
        const meta = document.createElement('span');
        meta.className = 'erp-send-chip__meta';
        meta.textContent = chip.meta;
        node.appendChild(meta);
    }
    return node;
}

/** 예약 안내를 아직 안 보냈다는 점선 칩(PC 전용). */
function _noneChip(clickable: boolean): HTMLElement {
    const node = _chip({ kind: 'none', label: '예약 안내', meta: '아직 안 보냄', resent: false }, clickable);
    if (clickable) node.title = '아직 실측 예약 안내를 보내지 않았습니다. 눌러서 발송 이력을 봅니다.';
    return node;
}

function _renderWide(slot: HTMLElement, model: SendModel, clickable: boolean): void {
    slot.textContent = '';
    model.chips.forEach(function (chip) {
        slot.appendChild(_chip(chip, clickable));
    });
    if (!model.measurementSent) slot.appendChild(_noneChip(clickable));
}

/** 접힌 줄에 붙는 '실패 N' 표시. */
function _failBadge(count: number): HTMLSpanElement {
    const bad = document.createElement('span');
    bad.className = 'erp-send-chip erp-send-chip--fail erp-send-trace__fail';
    addIcon(bad, ICONS.fail);
    const text = document.createElement('span');
    text.className = 'erp-send-chip__label';
    text.textContent = '실패 ' + count;
    bad.appendChild(text);
    return bad;
}

/** 누르면 펼치거나 접는 요약 한 줄. */
function _summary(chips: Chip[]): HTMLButtonElement {
    const fails = chips.filter(function (c) { return c.kind === 'fail'; });
    const latest = chips.find(function (c) { return c.kind !== 'fail'; }) || null;
    const summary = document.createElement('button');
    summary.type = 'button';
    summary.className = 'erp-send-trace__summary';
    summary.setAttribute('data-erp-send-trace-toggle', '1');
    summary.setAttribute('data-foms-no-autodismiss', '1');
    summary.setAttribute('aria-expanded', _foldOpen ? 'true' : 'false');
    summary.setAttribute('aria-controls', 'erp-send-trace-grid');
    if (fails.length) summary.appendChild(_failBadge(fails.length));
    const title = document.createElement('span');
    title.className = 'erp-send-trace__title';
    title.textContent = '발송 기록 ' + chips.length;
    summary.appendChild(title);
    const recent = document.createElement('span');
    recent.className = 'erp-send-trace__recent';
    recent.textContent = latest ? '최근 ' + latest.label + ' · ' + latest.meta : '';
    summary.appendChild(recent);
    addIcon(summary, _foldOpen ? ICONS.down : ICONS.up, html`class="erp-send-trace__chev" `);
    return summary;
}

function _renderFold(slot: HTMLElement, model: SendModel, clickable: boolean): void {
    slot.textContent = '';
    const chips = model.chips;
    if (!chips.length) return;

    if (_foldOpen) {
        const grid = document.createElement('div');
        grid.className = 'erp-send-trace__grid';
        grid.id = 'erp-send-trace-grid';
        chips.forEach(function (chip) { grid.appendChild(_chip(chip, clickable)); });
        slot.appendChild(grid);
    }

    slot.appendChild(_summary(chips));
}

/** 모든 발송 기록 자리를 현재 구조화 데이터로 다시 그린다. */
function erpSendTraceRender(): void {
    const slots = document.querySelectorAll<HTMLElement>('[data-erp-send-trace]');
    if (!slots.length) return;
    const model = buildModel(window.__erpLastStructuredData, Date.now());
    const clickable = !!document.getElementById('erpAlimtalkTraceModal');
    slots.forEach(function (slot) {
        if (slot.getAttribute('data-erp-send-trace') === 'fold') {
            _renderFold(slot, model, clickable);
        } else {
            _renderWide(slot, model, clickable);
        }
    });
}

// 다른 스크립트가 이력 사본을 고친 뒤(발송 직후 · 채널 확정 · 주문 문서 도착) 다시 그린다.
// 사본을 고치는 쪽 듣기가 먼저 돌도록 한 박자 미룬다.
function _later(): void { setTimeout(erpSendTraceRender, 0); }

export function startSendTrace(): void {
  const page = window as Window & { __FOMS_SEND_TRACE_BOUND?: boolean };
  if (page.__FOMS_SEND_TRACE_BOUND) return;
  page.__FOMS_SEND_TRACE_BOUND = true; // noqa: FOMS1 — 옛 스크립트와 두 번 걸지 않으려고 함께 보는 표시

  document.addEventListener('click', function (ev) { // perf-ok: 창에 남긴 표시로 탭마다 한 번만 묶는다
      const target = ev.target as Element | null;
      if (!target || typeof target.closest !== 'function') return;
      if (!target.closest('[data-erp-send-trace-toggle]')) return;
      ev.preventDefault();
      _foldOpen = !_foldOpen;
      erpSendTraceRender();
  });

  ['foms:erp-structured-loaded', 'foms:alimtalk-trace-update', 'foms:share-trace-update',
      'foms:channel-push-trace-update', 'foms:send-trace-refresh'].forEach(function (name) {
      document.addEventListener(name, _later); // perf-ok: 창에 남긴 표시로 탭마다 한 번만 묶는다
  });

  if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', erpSendTraceRender); // perf-ok: 문서를 읽는 중일 때만 걸고, 문서마다 한 번만 울린다
  } else {
      erpSendTraceRender();
  }

  offer('erpSendTraceRender', erpSendTraceRender, { forOldScripts: true });
  // 다른 화면이 같은 규칙을 쓰도록 계산 함수 둘도 내놓는다.
  offer('erpSendTraceModel', buildModel, { forOldScripts: true });
  offer('erpSendTraceShortWhen', shortWhen, { forOldScripts: true });
}
