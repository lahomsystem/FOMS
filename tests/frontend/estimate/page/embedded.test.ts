import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { startEmbedded } from '../../../../frontend/estimate/page/embedded';
import { click, openNewPage, openOldPage, type Page } from '../twin/page';

const loads = vi.hoisted(() => ({ fresh: 0, old: 0 }));
vi.mock('../../../../frontend/estimate/saved/sidebar', () => ({
  loadSidebarEstimates: () => {
    loads.fresh += 1;
    return Promise.resolve();
  },
}));

beforeEach(() => Object.assign(loads, { fresh: 0, old: 0 }));
afterEach(() => vi.useRealTimers());

function look(page: Page) {
  const root = page.document.querySelector('.wdcalculator-container')!;
  const toggle = page.document.querySelector('#wdEmbeddedSavedToggle');
  const backdrop = page.document.querySelector<HTMLElement>('#wdEmbeddedSavedBackdrop');
  return [root.className, toggle?.outerHTML, backdrop?.hidden];
}

function press(page: Page, key: string): void {
  const event = new (page.window as unknown as typeof globalThis).KeyboardEvent('keydown', { key, bubbles: true });
  page.document.dispatchEvent(event);
}

async function both(embedded: boolean): Promise<[Page, Page]> {
  const old = await openOldPage({ embedded, still: true, after: ['embedded-shell'] });
  old.names.loadSidebarEstimates = () => {
    loads.old += 1;
  };
  const fresh = openNewPage({ embedded });
  startEmbedded();
  return [old, fresh];
}

it('목록을 여닫는 단추 · 닫기 · 어두운 바탕 · Esc 가 옛것과 같게 움직인다', async () => {
  const [old, fresh] = await both(true);
  expect(look(fresh)).toEqual(look(old));
  const [toggle, close, backdrop] = ['#wdEmbeddedSavedToggle', '#wdEmbeddedSavedClose', '#wdEmbeddedSavedBackdrop'];
  for (const step of [toggle, toggle, 'Escape', toggle, close, toggle, backdrop, toggle, 'Enter', 'Escape', 'Escape'] as string[]) {
    for (const page of [old, fresh]) {
      if (step.startsWith('#')) click(page, step);
      else press(page, step);
    }
    expect(look(fresh), step).toEqual(look(old));
    expect(loads.fresh, step).toBe(loads.old);
  }
  expect(loads.fresh).toBe(4);
});

it('목록에서 견적을 불러와도 목록은 열린 채로 있다', async () => {
  const [old, fresh] = await both(true);
  vi.useFakeTimers();
  for (const page of [old, fresh]) {
    page.document.querySelector('#savedEstimatesList')!.innerHTML = '<button class="load-estimate-btn"><i class="pick"></i></button>';
    // 불러오기 단추는 누른 일을 위로 올려 보내지 않는다.
    page.document.querySelector('.load-estimate-btn')!.addEventListener('click', (event) => event.stopPropagation());
    click(page, '#wdEmbeddedSavedToggle');
    click(page, '.pick');
  }
  vi.advanceTimersByTime(1000);
  expect(look(fresh)[0]).toContain('is-saved-estimates-open');
  expect(look(fresh)).toEqual(look(old));
});

it('따로 연 계산기에서는 아무것도 하지 않는다', async () => {
  const [old, fresh] = await both(false);
  press(fresh, 'Escape');
  expect(look(fresh)).toEqual(look(old));
});
