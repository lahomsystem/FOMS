// @vitest-environment happy-dom
/** 인감 그림을 불러오지 못했을 때 옛 화면의 onerror 와 같이 감추는지 본다. */
import { expect, it, vi } from 'vitest';
import oldPane from '../../../templates/orders/partials/estimate_pane.html?raw';
import newPane from '../../../templates/order_edit/estimate/estimate_pane.html?raw';
import { startEstimateStamp } from '../../../frontend/order_edit/estimate/stamp';

const stampTag = (pane: string) => /<img id="est-stamp-img"[^>]*>/.exec(pane)![0];
const image = (selector: string) => document.querySelector<HTMLImageElement>(selector)!;
const show = (html: string) => { document.body.innerHTML = `${html}<img id="other" class="erp-est-logo-img">`; };
/** 견적서를 받아 인감을 보인 뒤 그림을 못 불러온다. */
const fail = (selector: string) => {
  image(selector).classList.remove('erp-est-hidden');
  image(selector).dispatchEvent(new Event('error'));
  return image(selector).className;
};

it('옛 화면의 onerror 는 새 화면에 없고, 하는 일은 같다', () => {
  expect(stampTag(oldPane)).toContain(`onerror="this.classList.add('erp-est-hidden')"`);
  expect(stampTag(newPane)).not.toContain('onerror');
  startEstimateStamp();
  show(stampTag(newPane));
  expect(fail('#est-stamp-img')).toBe('erp-est-stamp erp-est-hidden');
  expect(fail('#other')).toBe('erp-est-logo-img');
});

it('묶음이 처음부터 다시 돈 뒤와 그림으로 뜰 복제본에서도 감춘다', async () => {
  startEstimateStamp();
  vi.resetModules();
  const again = await import('../../../frontend/order_edit/estimate/stamp');
  expect(again.startEstimateStamp).not.toBe(startEstimateStamp);
  again.startEstimateStamp();
  show(stampTag(newPane));
  const copy = image('#est-stamp-img').cloneNode(true) as HTMLImageElement;
  copy.id = 'copy';
  document.body.append(copy);
  expect(fail('#copy')).toBe('erp-est-stamp erp-est-hidden');
  expect(fail('#est-stamp-img')).toBe('erp-est-stamp erp-est-hidden');
});
