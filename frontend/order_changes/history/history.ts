/** 주문의 바뀐 내역 탭. 탭을 처음 열 때 한 번만 내역을 받아 그린다. */
import { appendRestoreControl, readAnswer, type Change, type HistoryView } from './restore';

interface ChangeSet {
  changes: Change[];
  actor?: { name?: string; username?: string } | null;
  at?: string;
  reason?: { label: string; note?: string } | null;
  truncated?: number;
}

interface History {
  change_sets?: ChangeSet[];
  truncated?: boolean;
}

interface Pane extends HistoryView {
  container: HTMLElement;
  endpoint: string | undefined;
  loaded: boolean;
}

/** 안내 문구 1줄로 화면을 비운다. */
function showMessage(view: Pane, text: string) {
  view.container.textContent = '';
  const line = document.createElement('div');
  line.className = 'text-muted small';
  line.textContent = text;
  view.container.appendChild(line);
}

/** 변경 줄 목록(ul)을 만든다. 같은 품목이 연달아 나오면 이름표는 첫 줄에만 붙인다.
 *  한 품목의 여러 칸을 고치면 같은 이름이 되풀이돼 바뀐 값이 눈에 안 들어온다. */
function buildChangeList(view: Pane, changes: Change[]) {
  const list = document.createElement('ul');
  list.className = 'foms-change-set-list';
  let lastItem: string | null = null;
  changes.forEach(function (change) {
    const item = document.createElement('li');
    item.textContent = change.text;
    if (change.item && change.item !== lastItem) {
      const tag = document.createElement('span');
      tag.className = 'foms-change-item-tag';
      tag.textContent = ' — ' + change.item;
      item.appendChild(tag);
    }
    lastItem = change.item || null;
    appendRestoreControl(view, item, change);
    list.appendChild(item);
  });
  return list;
}

/** 저장 묶음의 머리줄: 때 · 고친 사람 · 건수. */
function buildHead(entry: ChangeSet, realCount: number, firstFillCount: number) {
  const head = document.createElement('div');
  head.className = 'foms-change-set-head';
  const actor = entry.actor ? (entry.actor.name || entry.actor.username) : '시스템';
  // 건수는 접지 않은 줄 기준 — 접힌 최초 입력 건수는 접기 버튼이 따로 말한다.
  // 전부 최초 입력인 저장은 "0건"으로 읽히면 안 된다(값이 없는 게 아니라 접힌 것).
  const countText = realCount
    ? realCount + '건'
    : '최초 입력 ' + firstFillCount + '건';
  head.textContent = (entry.at || '') + ' · ' + actor + ' · ' + countText;
  return head;
}

/** 처음 적은 값(빈칸→첫 값)을 접어 둔다. */
function buildFirstFill(view: Pane, firstFill: Change[]) {
  const fold = document.createElement('details');
  fold.className = 'foms-change-set-fold';
  const summary = document.createElement('summary');
  summary.className = 'foms-change-set-fold__summary';
  summary.textContent = '최초 입력 ' + firstFill.length + '건 보기';
  fold.appendChild(summary);
  fold.appendChild(buildChangeList(view, firstFill));
  return fold;
}

/** 저장 묶음 1건을 카드로 그린다. */
function renderChangeSet(view: Pane, entry: ChangeSet) {
  const card = document.createElement('div');
  card.className = 'foms-change-set';

  const real: Change[] = [];
  const firstFill: Change[] = [];
  entry.changes.forEach(function (change) {
    (change.first_fill ? firstFill : real).push(change);
  });

  card.appendChild(buildHead(entry, real.length, firstFill.length));

  // 바꾼 까닭은 바뀐 목록보다 위에 온다. 따질 일이 생기면 먼저 읽는 값이다.
  if (entry.reason) {
    const reason = document.createElement('div');
    reason.className = 'foms-change-set-reason';
    reason.textContent = '사유: ' + entry.reason.label
      + (entry.reason.note ? ' — ' + entry.reason.note : '');
    card.appendChild(reason);
  }

  // 최초 입력은 접어 둔다. 접수 직후 저장 한 번이면 이 줄이 화면을 덮어 진짜 수정이 묻힌다.
  // 펼치면 되돌리기까지 그대로 쓸 수 있다.
  card.appendChild(buildChangeList(view, real));
  if (firstFill.length) card.appendChild(buildFirstFill(view, firstFill));

  if (entry.truncated) {
    const more = document.createElement('div');
    more.className = 'text-muted small';
    more.textContent = '이 저장의 나머지 ' + entry.truncated + '건은 감사 화면에서 볼 수 있습니다.';
    card.appendChild(more);
  }
  return card;
}

/** 응답 전체를 그린다(빈 이력·상한 안내 포함). */
function render(view: Pane, data: History) {
  const sets = (data && data.change_sets) || [];
  if (!sets.length) {
    showMessage(view, '기록된 변경 이력이 없습니다.');
    return;
  }
  view.container.textContent = '';
  sets.forEach(function (entry) {
    view.container.appendChild(renderChangeSet(view, entry));
  });
  if (data.truncated) {
    const note = document.createElement('div');
    note.className = 'text-muted small';
    note.textContent = '최근 저장 ' + sets.length + '건만 표시합니다. 그 이전 이력은 감사 화면에서 조회하세요.';
    view.container.appendChild(note);
  }
}

/** 내역을 한 번만 불러온다. 실패는 화면에 그대로 알려 빈 화면으로 남지 않게 한다. */
function load(view: Pane) {
  if (view.loaded || !view.endpoint) return;
  view.loaded = true;
  showMessage(view, '변경 이력을 불러오는 중...');

  readAnswer<History>(fetch(view.endpoint, { headers: { 'Accept': 'application/json' } }), '불러오지 못했습니다.')
    .then(function (data) {
      render(view, data);
    })
    .catch(function (error: Error) {
      view.loaded = false;  // 다음에 탭을 다시 열면 재시도한다.
      showMessage(view, '변경 이력을 불러오지 못했습니다: ' + error.message);
    });
}

export function startChangeHistory(): void {
  const pane = document.getElementById('change-history');
  if (!pane) return;

  const view: Pane = {
    container: pane.querySelector<HTMLElement>('[data-role="container"]')!, // 탭 틀에 늘 있다
    endpoint: pane.dataset.endpoint,
    orderId: pane.dataset.orderId,
    loaded: false,
    reload: function () {
      view.loaded = false;
      load(view);
    }
  };
  const open = function () { load(view); };

  const trigger = document.getElementById('change-history-tab');
  if (trigger) {
    trigger.addEventListener('shown.bs.tab', open);
    // 딥링크 등으로 이미 열린 채 들어오는 경우.
    if (trigger.classList.contains('active')) open();
  }
}
