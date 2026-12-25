/** 고객에게 확인받기 전에 도면 한 장을 빼는 창. 창은 처음 열 때 문서에 붙인다. */
import { html, setHtml } from '../../shell/html';
import { showModal } from '../../shell/shared-scripts';
import { attr, q, setDisabled, show, targetOf, typed } from '../customer/dom';
import { changeOrder, lastVersion, reloadWithToast } from './change-order';

const MODAL_ID = 'dwRemoveOneModal';
const REASON = '#dwRemoveOneReason';
const ERROR = '[data-dw-remove-error]';
const SUBMIT = '[data-dw-remove-submit]';

const WINDOW = html`<div class="modal-dialog modal-dialog-centered modal-fullscreen-sm-down"><div class="modal-content"><div class="modal-header">
<h5 class="modal-title" id="dwRemoveOneTitle">도면 빼기</h5>
<button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="닫기"></button>
</div><div class="modal-body">
<p class="mb-1"><strong data-dw-remove-name></strong> 도면을 뺄까요?</p>
<p class="small text-muted">뺀 도면은 지금 도면 목록에서 빠지고 '뺀 도면'에 남습니다. 마법사로 그린 도면이면 그 시트도 함께 지워집니다.</p>
<label class="form-label small fw-semibold text-muted mb-1" for="dwRemoveOneReason">뺀 이유 (꼭 적어 주세요)</label>
<textarea class="form-control form-control-sm" id="dwRemoveOneReason" rows="3" maxlength="300"
 placeholder="예) 4단 서랍장이 취소되어 그 도면을 뺍니다"></textarea>
<div class="alert alert-danger py-2 small mt-2 mb-0 d-none" role="alert" data-dw-remove-error data-foms-no-autodismiss></div>
</div><div class="modal-footer">
<button type="button" class="btn btn-secondary" data-bs-dismiss="modal">취소</button>
<button type="button" class="btn btn-danger" data-dw-remove-submit disabled>빼기</button>
</div></div></div>`;

const target = { orderId: '', key: '', filename: '', version: '' };
let isBusy = false;

function syncSubmit(root: ParentNode): void {
  setDisabled(q<HTMLButtonElement>(root, SUBMIT), isBusy || !typed(root, REASON));
}

function ensureModal(): Element {
  const found = document.getElementById(MODAL_ID);
  if (found) return found;
  const root = document.createElement('div');
  root.className = 'modal fade';
  root.id = MODAL_ID;
  root.tabIndex = -1;
  root.setAttribute('aria-hidden', 'true');
  root.setAttribute('aria-labelledby', 'dwRemoveOneTitle');
  setHtml(root, WINDOW);
  document.body.append(root);
  q(root, REASON)?.addEventListener('input', () => syncSubmit(root));
  return root;
}

async function submit(root: Element): Promise<void> {
  if (isBusy || !target.key) return;
  const reason = typed(root, REASON);
  const error = q(root, ERROR);
  if (!reason) {
    show(error, '뺀 이유를 적어 주세요.');
    return;
  }
  isBusy = true;
  syncSubmit(root);
  show(error, '');
  const url = `/api/orders/${encodeURIComponent(target.orderId)}/drawing/files/remove`;
  const refused = await changeOrder(url, { key: target.key, reason }, target.version || lastVersion(), 'dwro');
  if (!refused) {
    reloadWithToast(`${target.filename || '도면'} 도면을 뺐습니다`);
    return;
  }
  show(error, `도면을 빼지 못했습니다. ${refused}`);
  isBusy = false;
  syncSubmit(root);
}

function open(opener: Element): void {
  const root = ensureModal();
  target.orderId = attr(opener, 'data-order-id');
  target.key = attr(opener, 'data-key');
  target.filename = attr(opener, 'data-filename');
  target.version = attr(opener, 'data-mutation-version');
  isBusy = false;
  const name = q(root, '[data-dw-remove-name]');
  if (name) name.textContent = target.filename || '이';
  const reason = q<HTMLTextAreaElement>(root, REASON);
  if (reason) reason.value = '';
  show(q(root, ERROR), '');
  syncSubmit(root);
  if (window.bootstrap?.Modal) showModal(root);
  else window.alert('창을 열지 못했습니다. 화면을 새로 읽은 뒤 다시 눌러 주세요.');
}

export function startRemoveOne(): void {
  document.addEventListener('click', (event) => {
    const clicked = targetOf(event);
    const opener = clicked?.closest('[data-dw-remove-one]');
    if (opener) {
      event.preventDefault();
      event.stopPropagation();
      open(opener);
      return;
    }
    if (!clicked?.closest(SUBMIT)) return;
    event.preventDefault();
    const root = document.getElementById(MODAL_ID);
    if (root) void submit(root);
  });
}
