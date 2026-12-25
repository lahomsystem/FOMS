import { expect, onTestFinished, test, vi } from 'vitest';
import template from '../../../templates/partner_portal/partials/notice_modal.html?raw';
import { offer } from '../../../frontend/shell/hub';
import { need, plainHtml, press, textOf } from '../support/screen';
import { cut, json, page, startServer } from '../support/server';
import type { Server } from '../support/server';

const OK = '[data-pp-notice-ok]';
const STATUS = '[data-pp-notice-status]';
const FIRST = { id: 1, source: 'partner', title: '첫 공지', message: '첫 글', by: '담당', at: '12-24', images: [{ url: '/1.jpg' }] };
const SECOND = { id: 2, source: 'notice', title: '둘째 공지', message: '둘째 글', by: '', at: '12-25', images: [] };
const ACK_FIRST = 'POST /partner/notices/1/ack';
const ACK_SECOND = 'POST /all/notices/2/ack';

async function openNotice(queue: string): Promise<{ root: HTMLElement; box: HTMLElement; server: Server }> {
  const box = document.createElement('div');
  box.innerHTML = `<button id="outside">바깥</button>${plainHtml(template).replace(/<(script|link)\b[^>]*>(<\/script>)?/g, '')}`;
  document.body.append(box);
  onTestFinished(() => { box.remove(); document.body.className = ''; });
  const root = need(box, '[data-pp-notice]');
  root.setAttribute('data-pp-notice-url', '/partner/notices/0/ack');
  root.setAttribute('data-pp-notice-new-url', '/all/notices/0/ack');
  root.setAttribute('data-pp-notice-queue', queue);
  need(root, OK).setAttribute('data-pp-notice-id', '1');
  need(root, OK).setAttribute('data-pp-notice-source', 'partner');
  const server = startServer();
  const { bindNotice } = await import('../../../frontend/partner_portal/shell/notice');
  bindNotice(root);
  // 창이 남은 채 끝나는 시험이 초점을 붙들지 않게 닫아 준다.
  onTestFinished(async () => {
    server.on(ACK_FIRST, () => json({ success: true }));
    server.on(ACK_SECOND, () => json({ success: true }));
    while (box.querySelector(OK)) await press(box, OK);
  });
  return { root, box, server };
}

const both = JSON.stringify([FIRST, SECOND]);

test('확인을 누르면 다음 공지로 바뀌고 마지막에 닫힌다', async () => {
  const { root, box, server } = await openNotice(both);
  server.on(ACK_FIRST, () => json({ success: true }));
  server.on(ACK_SECOND, () => json({ success: true }));
  await press(root, OK);
  expect(textOf(root, '[data-pp-notice-title]')).toBe('둘째 공지');
  expect(textOf(root, '[data-pp-notice-count]')).toBe('2 / 2');
  expect(textOf(root, '[data-pp-notice-meta]')).toBe('');
  await press(root, OK);
  expect(server.sentTo(ACK_SECOND)).toHaveLength(1);
  expect(box.querySelector('[data-pp-notice]')).toBeNull();
  expect(document.body.classList.contains('pp-notice-open')).toBe(false);
});

test('이미 끝난 공지는 거절당해도 다음으로 넘어간다', async () => {
  const { root, server } = await openNotice(both);
  server.on(ACK_FIRST, () => page(404));
  await press(root, OK);
  expect(textOf(root, '[data-pp-notice-title]')).toBe('둘째 공지');
});

test('저장하지 못하면 그대로 두고 까닭을 보인다', async () => {
  const { root, server } = await openNotice(both);
  server.on(ACK_FIRST, () => page(500));
  await press(root, OK);
  expect(textOf(root, STATUS)).toBe('확인을 저장하지 못했습니다. 다시 눌러 주세요.');
  expect(need(root, STATUS).classList.contains('pp-status--error')).toBe(true);
  expect(need<HTMLButtonElement>(root, OK).disabled).toBe(false);
  server.on(ACK_FIRST, () => json({ success: false, error: '점검 중입니다.' }, 503));
  await press(root, OK);
  expect(textOf(root, STATUS)).toBe('점검 중입니다.');
  server.on(ACK_FIRST, () => cut);
  await press(root, OK);
  expect(textOf(root, STATUS)).toBe('Failed to fetch');
});

test('차례를 못 읽어도 화면에 있는 공지는 확인할 수 있다', async () => {
  const { root, box, server } = await openNotice('깨진 글');
  server.on(ACK_FIRST, () => json({ success: true }));
  await press(root, OK);
  expect(box.querySelector('[data-pp-notice]')).toBeNull();
});

test('Esc 로 닫히지 않고 초점이 창 밖으로 나가지 않는다', async () => {
  const { root, box } = await openNotice(both);
  need(root, '[data-foms-notice-images]').innerHTML = '<button data-foms-notice-thumb></button>';
  const key = (name: string, shiftKey = false) => document.activeElement!.dispatchEvent(new KeyboardEvent('keydown', { key: name, shiftKey, bubbles: true, cancelable: true }));
  const ok = need(root, OK);
  const thumb = need(root, '[data-foms-notice-thumb]');
  expect(document.activeElement).toBe(ok);
  key('Tab');
  expect(document.activeElement).toBe(thumb);
  key('Tab', true);
  expect(document.activeElement).toBe(ok);
  expect(key('Escape')).toBe(false);
  expect(root.isConnected).toBe(true);
  need(box, '#outside').focus();
  expect(document.activeElement).toBe(ok);
});

test('사진 창이 열려 있으면 초점을 사진 창에 맡긴다', async () => {
  const { box } = await openNotice(both);
  box.insertAdjacentHTML('beforeend', '<div class="foms-notice-gallery"></div>');
  need(box, '#outside').focus();
  expect(document.activeElement).toBe(need(box, '#outside'));
});

test('공지의 사진은 공용 사진 줄에 그린다', async () => {
  const render = vi.fn();
  offer('FomsNoticeGallery', { render });
  const { root } = await openNotice(both);
  expect(render).toHaveBeenCalledWith(need(root, '[data-foms-notice-images]'), FIRST.images);
});
