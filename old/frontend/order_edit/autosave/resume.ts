/** 이어쓸지 묻는 안내 띠의 [이어쓰기]와 [버리기]가 하는 일. */
import { erpSetOrderId } from '../shared/order-id';
import { type LoadedPage, erpLoadStructured } from '../shared/load';
import { freeStartHidden } from '../shared/start-hidden';
import type { OrderDocument } from '../shared/types';
import { isEditPayloadDirty } from './baseline';
import { collectPayload, draftToken, hasMeaningfulContent } from './collect';
import { setLoading, setSuspended } from './hold';
import {
  type KeptWork,
  isAddDraftMode,
  isEditMode,
  isMine,
  readJson,
  removeKey,
  saveEditLocal,
  saveLocal,
  workStorageKey,
} from './kept';
import { applyLocalSnapshot, offerAddDraft, offerNext, showIndicator } from './restore';
import { forgetSent, saveServer, stopTimers, unsent } from './save';
import { addWaiting, dropWaiting, offerWaiting } from './waiting';

const DISCARD_URL = '/api/orders/erp/draft/discard';

/** 이어쓸 서버 초안. newer 는 연결이 끊긴 동안 이 기기에만 더 적힌 글이다. */
interface ServerDraft {
  order_id: number;
  newer?: KeptWork;
  timeText?: string;
}

/** 이어쓸 이 기기의 작업본. */
interface LocalWork {
  snap: KeptWork;
  timeText?: string;
}

interface PageDraft {
  id: number;
  token: string;
  version: number | null | undefined;
}

/** 쓰던 내용이 남아 있다고 안내한다. source 는 서버 초안 · 새 주문의 작업본 · 저장된 주문의 작업본이다. */
export function showRestoreBanner(source: 'server' | 'local' | 'local-edit', info: ServerDraft | LocalWork): void {
  const banner = document.getElementById('erp-restore-banner');
  if (!banner) return;
  const timeEl = document.getElementById('erp-restore-time');
  if (timeEl && info.timeText) timeEl.textContent = info.timeText;
  freeStartHidden(banner);
  banner.style.display = '';

  const resumeBtn = document.getElementById('erp-restore-resume');
  const discardBtn = document.getElementById('erp-restore-discard');
  if (resumeBtn) {
    resumeBtn.onclick = () => {
      banner.style.display = 'none';
      setTypedAside().then((setAside) => resume(source, info, banner, setAside));
    };
  }
  if (discardBtn) {
    discardBtn.onclick = () => {
      if (!confirm('저장하지 않은 수정 내용을 버리시겠습니까?')) return;
      banner.style.display = 'none';
      discard(info);
    };
  }
}

/** 안내한 글을 폼에 불러온다. setAside 는 방금 쓰던 글을 따로 두었을 때 그 글의 초안이다. */
function resume(source: string, info: ServerDraft | LocalWork, banner: HTMLElement, setAside: PageDraft | false): void {
  const done = setAside
    ? '먼저 쓰던 내용을 불러왔습니다. 방금 쓴 내용은 다음에 열 때 다시 묻습니다.'
    : '작성 내용을 불러왔습니다';
  const ms = setAside ? 6000 : undefined;
  const fromServer = (draft: ServerDraft): void => {
    resumeServerDraft(draft, setAside || pageDraft()).then((loaded) => {
      if (!loaded) banner.style.display = '';
      showIndicator(loaded ? done : '먼저 쓰던 내용을 불러오지 못했습니다. 잠시 뒤 다시 눌러 주세요.', loaded ? ms : 6000);
    });
  };
  if (!('snap' in info)) {
    fromServer(info);
    return;
  }
  const { snap } = info;
  if (source === 'local') {
    // 서버에 이 글의 초안이 있으면 거기에 이어 적는다. 새로 만들면 같은 손님 초안이 둘이 된다.
    findOpenDraft(snap).then((id) => {
      if (id) {
        fromServer({ order_id: id, newer: snap });
        return;
      }
      takeWork(snap);
      saveLocal();
      showIndicator(done, ms);
    });
    return;
  }
  takeWork(snap);
  // 고칠 때 본 버전 번호로 저장해야, 그사이 다른 직원이 고쳤을 때 서버가 알아채고 덮어쓸지 묻는다.
  // 번호를 모르는 옛 작업본은 비워 둔다 — 그러면 저장할 때 늘 묻는다.
  window.__erpLastMutationVersion = typeof snap.base_version === 'number' ? snap.base_version : null; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
  saveEditLocal();
  showIndicator(done, ms);
}

/** 작업본을 폼에 되살린다. 이제 이 화면이 고치는 내용이라 기다리는 자리에서 뺀다. */
function takeWork(snap: KeptWork): void {
  applyLocalSnapshot(snap);
  dropWaiting(snap);
  setSuspended(false);
}

/** 안내한 것만 버린다. 저장된 주문과 지금 쓰는 내용은 건드리지 않는다. */
function discard(info: ServerDraft | LocalWork): void {
  if ('snap' in info) {
    dropWaiting(info.snap);
    offerNext(offerWaiting());
    return;
  }
  if (info.newer) dropWaiting(info.newer);
  fetch(DISCARD_URL, {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ draft_token: draftToken(), order_id: info.order_id }),
  })
    .then(offerAddDraft)
    .then(offerNext)
    .catch(() => {
      // 서버가 못 지웠으면 초안이 남아 다음에 열 때 다시 묻는다.
    });
}

/**
 * [이어쓰기] 앞에, 안내를 둔 채 이 화면에 새로 쓴 글을 따로 둔다. 다음에 열 때 다시 묻는다.
 * 새 주문은 서버 초안에 마저 적어 두고, 저장된 주문은 브라우저의 기다리는 자리로 옮긴다. 그 뒤로 이 화면이 적는 것이
 * 따로 둔 글을 덮지 않게 표식도 새로 짓는다. 따로 둔 글이 있으면 그 글의 초안(pageDraft)으로 끝나는 약속을 돌려준다.
 */
function setTypedAside(): Promise<PageDraft | false> {
  const payload = collectPayload();
  const typed = isEditMode() ? isEditPayloadDirty(payload) : hasMeaningfulContent(payload);
  if (!typed) return Promise.resolve(false);
  stopTimers();
  if (isEditMode()) saveEditLocal();
  else saveLocal();
  const snap = readJson<KeptWork>(workStorageKey());
  return saveServer().then(() => {
    // 새 주문이 서버에 갔으면 서버 초안이 기다린다. 못 갔으면 브라우저에 적은 것을 기다리게 둔다.
    if (snap && isMine(snap) && (isEditMode() || unsent)) addWaiting(snap);
    const draft = pageDraft();
    removeKey(workStorageKey());
    window.__ERP_DRAFT_REQUEST_TOKEN = ''; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
    forgetSent();
    if (isAddDraftMode()) {
      erpSetOrderId(0);
      window.__erpLastMutationVersion = null; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
    }
    return draft;
  });
}

/** 이 화면이 지금 쓰는 초안의 번호 · 표식 · 버전. */
function pageDraft(): PageDraft {
  return { id: window.ORDER_ID || 0, token: draftToken(), version: window.__erpLastMutationVersion };
}

/** 이 작업본의 서버 초안이 아직 열려 있으면 그 번호로, 아니면 0 으로 끝나는 약속. 이미 저장된 주문이면 옛 글로 덮으면 안 된다. */
function findOpenDraft(snap: KeptWork): Promise<number> {
  if (!snap.order_id) return Promise.resolve(0);
  setLoading('server');
  return fetch('/api/orders/' + snap.order_id + '/structured', { credentials: 'same-origin' })
    .then((res): Promise<{ structured_data: OrderDocument }> => res.json())
    .then((data) => (data.structured_data.meta?.draft ? snap.order_id : 0))
    .catch(() => 0)
    .then((id) => {
      setLoading('');
      return id;
    });
}

/**
 * 서버 초안을 불러와 이어 쓴다. 불러왔으면 true 로 끝나는 약속을 돌려준다. 못 불러오면 화면에 남은 글이 그 초안을
 * 덮지 않게, 쓰던 초안(before)으로 되돌린다.
 */
function resumeServerDraft(info: ServerDraft, before: PageDraft): Promise<boolean> {
  setLoading(info.newer ? 'newer' : 'server');
  erpSetOrderId(info.order_id);
  return erpLoadStructured()
    .catch(() => {
      // 못 불러온 것은 바로 아래에서 가려낸다.
    })
    .then(() => {
      setLoading('');
      if (!(window as LoadedPage).__erpStructuredLoadSucceeded) {
        erpSetOrderId(before.id);
        window.__ERP_DRAFT_REQUEST_TOKEN = before.token; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
        window.__erpLastMutationVersion = before.version; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
        return false;
      }
      if (info.newer) {
        takeWork(info.newer);
        saveLocal();
        saveServer();
      }
      return true;
    });
}
