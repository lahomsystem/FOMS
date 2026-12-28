/** 서랍 CSS 가 감추는 요소. */
import { readFileSync } from 'node:fs';
import { expect, it, onTestFinished } from 'vitest';
import template from '../../../templates/drawing_base/workbench_request_drawer.html?raw';
import { need, plainHtml } from '../support/screen';

const OLD = 'static/css/contexts/drawing/workbench-request-drawer.css';
const NEW = 'frontend/drawing_base/css/workbench-request-drawer.css';

/** 서랍 전체와 그 안의 요소를 하나씩 감춰 보고, 요소마다 감추기 전과 뒤의 display 를 적는다. */
function displays(css: string): [string, string, string][] {
  document.body.innerHTML = `<style>${readFileSync(css, 'utf8')}</style>${plainHtml(template)}`;
  onTestFinished(() => { document.body.innerHTML = ''; });
  const root = need(document, '.dwrd');
  return [root, ...root.querySelectorAll<HTMLElement>('*')].map((element) => {
    element.hidden = false;
    const shown = getComputedStyle(element).display;
    element.hidden = true;
    const hidden = getComputedStyle(element).display;
    element.hidden = false;
    return [element.className || element.tagName, shown, hidden];
  });
}

it('hidden 인 요소는 옛 CSS 와 똑같이 감춘다', () => {
  const old = displays(OLD);
  expect(new Set(old.map(([, shown]) => shown))).toContain('flex');
  expect(new Set(old.map(([, , hidden]) => hidden))).toEqual(new Set(['none']));
  expect(displays(NEW)).toEqual(old);
});
