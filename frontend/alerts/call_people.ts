/** 긴급 호출을 받을 사람. 팀으로 묶어 보이고, 여러 팀에서 여러 명을 고른다. */
import { find } from './call_window';

/** 서버가 준 받을 수 있는 사람. `selection_team` 이 있으면 `team` 대신 그 팀에 묶는다. */
interface Target {
  id: number;
  name?: string | null;
  team?: string | null;
  selection_team?: string | null;
}

interface TargetsAnswer {
  success?: boolean;
  message?: string;
  targets?: Array<Target | null>;
}

interface TeamGroup {
  key: string;
  label: string;
  members: Target[];
}

interface CallState {
  /** 지금 펼쳐 보는 팀. */
  team: string;
  selected: Array<{ id: number; name: string }>;
  /** 창을 열 때마다 새로 받는다. 받기 전에는 null 이다. */
  targets: Array<Target | null> | null;
  sending: boolean;
}

const TEAM_SHORT: Record<string, string> = {
  CS: 'CS', SALES: '영업', DRAWING: '도면', PRODUCTION: '생산',
  CONSTRUCTION: '시공', SHIPMENT: '출고', ACCOUNTING: '회계',
};

export const state: CallState = {
  team: '',
  selected: [],
  targets: null,
  sending: false,
};

/** 표에 없는 팀과 팀 없는 사람은 모두 '기타' 하나로 묶는다. 서버도 둘 다 '기타'라고 부른다. */
function teamKey(u: Target): string {
  const code = String((u && (u.selection_team || u.team)) || '');
  return TEAM_SHORT[code] ? code : '_ETC';
}

function teamText(key: string): string { return TEAM_SHORT[key] || '기타'; }

/** '홍길동 외 2명'. 고른 사람이 있을 때만 부른다. */
export function targetLabel(): string {
  return state.selected[0]!.name + (state.selected.length > 1 ? ' 외 ' + (state.selected.length - 1) + '명' : '');
}

export function renderSelected(): void {
  const box = find('[data-foms-urgent-selected]');
  if (!box) return;
  box.textContent = '';
  state.selected.forEach(function (u) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'btn btn-sm foms-urgent-pick is-selected';
    b.setAttribute('data-foms-urgent-remove', String(u.id));
    b.setAttribute('aria-label', u.name + ' 선택 해제');
    b.textContent = u.name + ' ×';
    b.disabled = state.sending;
    box.appendChild(b);
  });
  const count = find('[data-foms-urgent-count]');
  if (count) count.textContent = state.selected.length ? '선택 ' + state.selected.length + '명' : '여러 명을 선택할 수 있어요';
}

/** 서버가 준 차례대로 팀을 묶고, '기타'는 맨 뒤에 둔다. */
function groups(): TeamGroup[] {
  const order: TeamGroup[] = [];
  const byKey: Record<string, TeamGroup> = {};
  (state.targets || []).forEach(function (u) {
    if (!u || !Number.isInteger(Number(u.id))) return;
    const key = teamKey(u);
    if (!byKey[key]) { byKey[key] = { key: key, label: teamText(key), members: [] }; order.push(byKey[key]!); }
    byKey[key]!.members.push(u);
  });
  const etc = byKey._ETC;
  if (etc) { order.splice(order.indexOf(etc), 1); order.push(etc); }
  return order;
}

/** 팀 단추와, 펼쳐 둔 팀의 사람 단추를 다시 그린다. */
export function renderTeams(): void {
  renderSelected();
  const box = find('[data-foms-urgent-teams]');
  const people = find('[data-foms-urgent-people]');
  if (!box || !people) return;
  box.textContent = '';
  people.textContent = '';
  const gs = groups();
  if (!gs.length) {
    people.textContent = state.targets ? '호출할 담당자가 없어요.' : '';
    return;
  }
  if (!gs.some(function (g) { return g.key === state.team; })) state.team = gs[0]!.key;
  gs.forEach(function (g) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'btn btn-sm ' + (g.key === state.team ? 'btn-dark' : 'btn-outline-secondary');
    b.setAttribute('data-foms-urgent-team', g.key);
    b.setAttribute('aria-pressed', g.key === state.team ? 'true' : 'false');
    b.textContent = g.label;
    box.appendChild(b);
  });
  const current = gs.filter(function (g) { return g.key === state.team; })[0]!;
  current.members.forEach(function (u) {
    const on = state.selected.some(function (s) { return s.id === Number(u.id); });
    const p = document.createElement('button');
    p.type = 'button';
    p.className = 'btn btn-sm foms-urgent-pick' + (on ? ' is-selected' : '');
    p.setAttribute('data-foms-urgent-target', String(Number(u.id)));
    p.setAttribute('data-target-name', String(u.name || '').trim());
    p.setAttribute('aria-pressed', on ? 'true' : 'false');
    p.textContent = String(u.name || '').trim();
    people.appendChild(p);
  });
}

export function loadTargets(): void {
  const people = find('[data-foms-urgent-people]');
  state.targets = null;
  if (people) people.textContent = '불러오는 중...';
  fetch('/erp/api/urgent-targets', { headers: { Accept: 'application/json' }, credentials: 'same-origin' })
    .then(function (res) { return res.json().then(function (d: TargetsAnswer | null) { return { ok: res.ok, data: d }; }); })
    .then(function (r) {
      if (!r.ok || !r.data || !r.data.success) throw new Error((r.data && r.data.message) || 'targets error');
      state.targets = Array.isArray(r.data.targets) ? r.data.targets : [];
      renderTeams();
    })
    .catch(function () {
      if (people) people.textContent = '호출할 사람 목록을 불러오지 못했어요.';
    });
}

/** 고른 사람을 다시 누르면 빠진다. 보내는 중에는 바꾸지 않는다. 바뀌었으면 true 다. */
export function togglePerson(person: Element): boolean {
  if (state.sending) return false;
  const remove = person.hasAttribute('data-foms-urgent-remove');
  const id = Number(person.getAttribute(remove ? 'data-foms-urgent-remove' : 'data-foms-urgent-target'));
  const index = state.selected.findIndex(function (u) { return u.id === id; });
  if (index >= 0) state.selected.splice(index, 1);
  else if (!remove && Number.isInteger(id) && id > 0) state.selected.push({ id: id, name: person.getAttribute('data-target-name') || '' });
  renderTeams();
  return true;
}
