/** 협력사 거래명세서 목록 화면을 시작한다. */
import { part } from '../lib/dom';
import { startOnce } from '../lib/start';
import { issueComplete, load } from './load';
import { applySearch } from './search';

function start(root: HTMLElement): void {
  const bulk = part<HTMLButtonElement>(root, '[data-ps-bulk]');
  part(root, '[data-ps-search]').addEventListener('input', function () { applySearch(root); });
  bulk.addEventListener('click', function () { issueComplete(root, bulk); });
  load(root);
}

startOnce('[data-ps-root]', start, 'psReady');
