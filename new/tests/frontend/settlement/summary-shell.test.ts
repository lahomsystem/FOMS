/** 정산 화면의 틀. 탭 열기 · 불러오기 실패 · 권한 없음 · 집중 모드 · 글자 크기. */

import { describe, expect, it, vi } from 'vitest';
import { isShown, need, press, settled, textOf } from '../support/screen';
import { delayed, json, page } from '../support/server';
import type { Server } from '../support/server';
import { AGGREGATES, aggregatesReply, openSummary } from './summary-screen';

const ERROR = '[data-settlement-error-detail]';
const paneShown = (shell: HTMLElement, name: string): boolean => !need(shell, `[data-settlement-pane="${name}"]`).hidden;
const answers = (answer: Parameters<Server['on']>[1]) => ({ prepare: (server: Server) => { server.on(AGGREGATES, answer); } });

it('숫자를 받는 동안 기다리라고 알리고, 받으면 거둔다', async () => {
  const slow = delayed();
  const { shell } = await openSummary(answers(() => slow.reply));
  const parts = () => ['[data-settlement-loading]', '[data-settlement-grid]'].map((part) => isShown(shell, part));
  expect(parts()[0]).toBe(true);
  slow.send(aggregatesReply());
  await settled();
  expect(parts()).toEqual([false, true]);
});

describe('집계를 못 받았을 때', () => {
  it.each([
    { name: '서버가 까닭을 주면', answer: () => json({ success: false, error: '시험 오류' }, 400), message: '시험 오류' },
    { name: '오류 쪽이 오면', answer: () => page(502), message: '서버 응답 오류 (HTTP 502)' },
    { name: '인터넷이 끊기면', answer: () => { throw new TypeError('끊김'); }, message: '집계 서버에 연결하지 못했습니다. 네트워크를 확인한 뒤 다시 시도하세요.' },
  ])('$name "$message" 라고 알리고, 다시 시도를 누르면 화면이 돌아온다', async ({ answer, message }) => {
    const { shell, server } = await openSummary(answers(answer));
    expect([isShown(shell, ERROR), textOf(shell, ERROR), isShown(shell, '[data-settlement-grid]')]).toEqual([true, message, false]);
    server.on(AGGREGATES, () => aggregatesReply());
    await press(shell, '[data-settlement-retry]');
    expect([isShown(shell, ERROR), isShown(shell, '[data-settlement-grid]')]).toEqual([false, true]);
  });

  it('권한이 없으면 숫자와 기간 · 탭을 모두 감추고 안내만 남긴다', async () => {
    const { shell } = await openSummary(answers(() => json({ success: false }, 403)));
    const parts = ['[data-settlement-denied]', '[data-settlement-grid]', '.s-filterbar', '.s-tabs', ERROR];
    expect(parts.map((part) => isShown(shell, part))).toEqual([true, false, false, false, false]);
  });

  it('다른 탭을 보다가 권한이 없다고 하면, 안내가 있는 요약 탭으로 돌아온다', async () => {
    const { shell, server } = await openSummary();
    await press(shell, '[data-settlement-tab="analytics"]');
    server.on(AGGREGATES, () => json({ success: false }, 403));
    await press(shell, '[data-settlement-preset="last_month"]');
    expect([shell.dataset.settlementActiveTab, paneShown(shell, 'summary')]).toEqual(['summary', true]);
  });
});

it('기간을 바꾼 뒤 늦게 온 옛 답은 버린다', async () => {
  const slow = delayed();
  const { shell, server } = await openSummary(answers(() => slow.reply));
  expect(isShown(shell, '[data-settlement-loading]')).toBe(true);
  server.on(AGGREGATES, () => aggregatesReply({ forecast: { expected_revenue: 20_000 } }));
  await press(shell, '[data-settlement-preset="last_month"]');
  slow.send(aggregatesReply({ forecast: { expected_revenue: 990_000 } }));
  await settled();
  expect(textOf(shell, '[data-settlement-kpi="expected"] .s-kpi-value')).toBe('2만원');
});

it('집계 주소에 이미 물음표가 있으면 조건을 이어 붙인다', async () => {
  const { server } = await openSummary({ url: '/api/settlement/aggregates?partner=7' });
  const [sent] = server.sentTo(AGGREGATES);
  expect([sent?.query.partner, sent?.query.date_from]).toEqual(['7', '2026-12-01']);
});

describe('탭', () => {
  it('화살표 · Home · End 로 옮기고, 끝에서는 처음으로 돌아온다', async () => {
    const { shell } = await openSummary({ prepare: (_, root) => {
      for (const name of ['installer-pay', 'commission']) root.querySelector(`[data-settlement-tab="${name}"]`)!.remove();
    } });
    const steps = [['ArrowLeft', 'channel'], ['ArrowRight', 'summary'], ['ArrowRight', 'ops'], ['End', 'channel'], ['Home', 'summary']] as const;
    for (const [key, name] of steps) {
      shell.querySelector('[data-settlement-tab][aria-selected="true"]')!.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true }));
      expect([shell.dataset.settlementActiveTab, document.activeElement?.getAttribute('data-settlement-tab')]).toEqual([name, name]);
    }
    expect([paneShown(shell, 'summary'), paneShown(shell, 'channel')]).toEqual([true, false]);
    const reachable = Array.from(shell.querySelectorAll<HTMLElement>('[data-settlement-tab]')).filter((tab) => tab.tabIndex === 0);
    expect(reachable.map((tab) => tab.dataset.settlementTab)).toEqual(['summary']);
  });

  it('권한이 없어 탭이 없는 이름으로 열면 요약 탭에 머문다', async () => {
    const { shell } = await openSummary({ prepare: (_, root) => {
      root.querySelector('[data-settlement-tab="channel"]')!.remove();
      root.setAttribute('data-settlement-active-tab', 'channel');
    } });
    expect([shell.dataset.settlementActiveTab, paneShown(shell, 'summary')]).toEqual(['summary', true]);
  });

  it('감춰 둔 분석 탭의 차트는 탭을 열 때 그 폭에 맞춰 그린다', async () => {
    const { shell } = await openSummary();
    const chart = shell.querySelector<HTMLElement>('#foms-settle-an-main-chart')!;
    Object.defineProperty(chart, 'clientWidth', { value: 700 });
    await press(shell, '[data-settlement-tab="analytics"]');
    expect(chart.querySelector('svg')?.getAttribute('width')).toBe('700');
  });
});

it('창 폭이 바뀌면 차트를 새 폭으로 다시 그린다', async () => {
  const { shell } = await openSummary();
  const chart = shell.querySelector<HTMLElement>('#foms-settle-main-chart')!;
  Object.defineProperty(chart, 'clientWidth', { value: 900 });
  window.dispatchEvent(new Event('resize'));
  await vi.waitFor(() => expect(chart.querySelector('svg')?.getAttribute('width')).toBe('900'));
});

describe('보기 설정', () => {
  it('집중 모드는 켠 채로 기억하고 Esc 로 끈다', async () => {
    window.localStorage.setItem('foms.settlement.focus', '1');
    const { shell } = await openSummary();
    const isFocused = () => document.body.classList.contains('foms-settle-focus');
    expect(isFocused()).toBe(true);
    document.body.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    expect([isFocused(), window.localStorage.getItem('foms.settlement.focus') === '1']).toEqual([false, false]);
    await press(shell, '[data-settlement-focus]');
    expect(isFocused()).toBe(true);
  });

  it('글자 크기는 네 단계이고, 끝에 닿으면 그 단추를 잠근다', async () => {
    const { shell } = await openSummary();
    const buttons = Array.from(shell.querySelectorAll<HTMLButtonElement>('[data-settlement-fs-step]'));
    const larger = buttons.find((button) => Number(button.dataset.settlementFsStep) > 0)!;
    const sizes = [textOf(shell, '[data-settlement-fs-now]')];
    for (let step = 0; step < 3; step += 1) {
      larger.click();
      sizes.push(textOf(shell, '[data-settlement-fs-now]'));
    }
    expect(sizes).toEqual(['100%', '115%', '130%', '150%']);
    expect([larger.disabled, shell.style.getPropertyValue('--s-fs')]).toEqual([true, '1.5']);
  });
});
