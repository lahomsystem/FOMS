/** 새 주문 화면의 주문서 탭: 주문서 스크립트가 읽는 값을 두고, 탭을 열면 접수 시각을 채운다. */
import { ask } from '../../shell/hub';
import { field } from './field';
import { timeNow, today } from './now';

type Tabs = { Tab?: new (button: Element) => { show(): void } };

/** 적힌 값이 비었거나 읽을 수 없으면 `other` 를 쓴다. */
function readFlag(name: string, other: boolean): boolean {
  try {
    const value: unknown = JSON.parse(document.getElementById('erp-order-config')?.getAttribute(name) ?? '');
    return typeof value === 'boolean' ? value : other;
  } catch {
    return other;
  }
}

/** 주문 번호는 아직 없다. 주문서 탭을 열 때 초안을 만들며 받는다. */
export function setSheetValues(): void {
  window.ORDER_ID = 0; // noqa: FOMS1 — 주문서 묶음과 옛 스크립트가 이 값을 읽고 고친다
  window.ERP_ORDER_ENABLED = readFlag('data-erp-order-enabled', false); // noqa: FOMS1 — 주문서 묶음과 옛 스크립트가 읽는다
  window.USE_DIRECT_UPLOAD = readFlag('data-use-direct-upload', true); // noqa: FOMS1 — 주문서 묶음과 옛 스크립트가 읽는다
  window.__ERP_ORDER_DRAFT_MODE = true; // noqa: FOMS1 — 주문서 묶음과 옛 스크립트가 읽고 고친다
  window.__ERP_DRAFT_ENDPOINT = '/api/orders/erp/draft'; // noqa: FOMS1 — 주문서 묶음이 읽는다
}

/** 주소에 ?open=erp-order 가 있으면 주문서 탭을 연 채로 시작한다. */
export function openAskedTab(): void {
  if (new URLSearchParams(window.location.search).get('open') !== 'erp-order') return;
  const button = document.getElementById('erp-order-tab');
  const Tab = ask<Tabs>('bootstrap')?.Tab;
  if (button && Tab) new Tab(button).show();
}

function fillWhenEmpty(): void {
  const date = field('erp-received-date');
  const time = field('erp-received-time');
  const now = new Date();
  if (date && !date.value) date.value = today(now);
  if (time && !time.value) time.value = timeNow(now);
}

/** 탭이 넘어갈 때까지 조금 기다렸다가 빈칸만 채운다. */
export function startReceivedTime(): void {
  document.getElementById('erp-order-tab')?.addEventListener('click', () => { setTimeout(fillWhenEmpty, 100); });
}
