/** 자재표 계산에 쓰는 규칙의 숫자를 받고, 고치는 칸을 그리고, 저장한다. 고칠 수 있는 사람은 도면팀과 관리자이고 서버가 다시 본다. */
import { reasonText } from '../../shell/api';
import { el } from '../el';

const ENDPOINT = '/api/orders/drawing-wizard/bom-rules';
const HEIGHTS = 'door_std_heights';
/** [칸, 화면 이름]. 칸은 서버의 `service/bom_rules.py` 에 있는 `DEFAULT_RULES` 와 같다. */
const FIELDS = [
  ['door_gap_phoenix_pair', '문 폭 · 피닉스바 쌍문에서 빼기'],
  ['door_gap_phoenix_single', '문 폭 · 피닉스바 외짝에서 빼기'],
  ['door_gap_other_pair', '문 폭 · 그 밖 손잡이 쌍문에서 빼기'],
  ['door_gap_other_single', '문 폭 · 그 밖 손잡이 외짝에서 빼기'],
  [HEIGHTS, '표준 문 높이(쉼표로 나눔)'],
  ['door_ceiling_margin', '표준 문 · 천장에서 띄울 높이'],
  ['nomold_cut', '무몰딩 문 · 천장에서 빼기'],
  ['nomold_step', '무몰딩 문 · 내림 단위'],
  ['rod_cut', '옷봉 · 모듈에서 빼기'],
  ['maida_w_cut', '마이다 폭 · 모듈에서 빼기'],
  ['maida_h_cut', '마이다 높이 · 나눈 칸에서 빼기'],
  ['drawer_zone', '서랍 칸 높이 기본값'],
  ['sr_small_gap', 'SR 위 · 작은 틈 기준'],
  ['sr_small_value', 'SR 위 · 작은 틈일 때 값'],
  ['sr_minus', 'SR 위 · 틈에서 빼기'],
  ['sr_step', 'SR 위 · 올림 단위'],
  ['sheet_len', 'SR·EP 판 길이'],
  ['ep_plus_hinged', 'EP · 여닫이 깊이에 더하기']
] as const;

type RuleKey = typeof FIELDS[number][0];
/** 계산 규칙의 숫자(mm). 표준 문 높이만 작은 것부터 늘어놓은 목록이다. */
export type BomRules = Record<Exclude<RuleKey, typeof HEIGHTS>, number> & { [HEIGHTS]: number[] };

/** 서버가 주는 규칙. `version` 은 저장할 때 돌려보내 그 사이 남이 저장했는지 가린다. */
export interface BomRulesInfo {
  rules: BomRules;
  defaults?: BomRules;
  /** 판 이름. 처음 규칙은 'd1', 저장한 것은 's2' 꼴이다. */
  label: string;
  version: number;
  can_edit?: boolean;
  changed_by?: string;
  changed_at?: string;
}

/** 저장한 뒤 부른다. 남이 먼저 고쳐 새 값을 불러온 것이면 `conflict` 가 참이다. */
export type OnRulesSaved = (next: BomRulesInfo, conflict: boolean) => void;
export type SayToast = (text: string) => unknown;

interface RulesAnswer { success?: boolean; data?: BomRulesInfo | null; code?: string; message?: unknown; error?: unknown }
/** 칸마다 정수 하나이고, 표준 문 높이만 여럿이다. 읽지 못한 칸이 있으면 저장하지 않는다. */
type RulesForm = Partial<Record<RuleKey, number | number[]>>;

/** 판 이름을 화면 글로 바꾼다. 'd1' 은 '기본 규칙', 's2' 는 '규칙 2판' 이다. */
export function labelName(label: string | undefined): string {
  const m = /^s(\d+)$/.exec(String(label || ''));
  if (m) { return '규칙 ' + m[1] + '판'; }
  return /^d\d+$/.test(String(label || '')) ? '기본 규칙' : String(label || '');
}

/** 저장 확인 글 — '도면팀 전체 계산에 바로 적용됩니다(규칙 2판 → 3판). 저장할까요?' */
function confirmText(info: BomRulesInfo, lead: string): string {
  const from = labelName(info.label), to = (Number(info.version) || 0) + 1 + '판';
  return lead + '도면팀 전체 계산에 바로 적용됩니다(' + from + ' → ' + (/^규칙 /.test(from) ? to : '규칙 ' + to) + '). 저장할까요?';
}

function request(opts: RequestInit): Promise<{ status: number; data: RulesAnswer }> {
  return fetch(ENDPOINT, { ...opts, credentials: 'same-origin' }).then(function (resp) {
    return (resp.json() as Promise<RulesAnswer | null>).then(
      function (data) { return { status: resp.status, data: data || {} }; },
      function () { return { status: resp.status, data: {} }; }
    );
  });
}

/** 현재 규칙. 못 받으면 null(계산 칸이 안내 글을 보여 준다). */
export function load(): Promise<BomRulesInfo | null> {
  return request({ headers: { 'Accept': 'application/json' } }).then(function (r) {
    return (r.status === 200 && r.data.success && r.data.data) ? r.data.data : null;
  }).catch(function () { return null; });
}

function show(v: number | number[] | undefined): string { return Array.isArray(v) ? v.join(', ') : String(v); }

function tidy(text: string): string { return String(text).split(/[,\s]+/).filter(Boolean).join(', '); }

/** 적은 숫자를 읽는다. 정수가 아닌 칸이 있으면 `bad` 에 그 칸의 이름이 든다. */
function readForm(inputs: RuleInputs): { rules: RulesForm; bad: string | null } {
  const rules: RulesForm = {};
  let bad: string | null = null;
  FIELDS.forEach(function (f) {
    const raw = inputs[f[0]].value.trim();
    const nums = raw.split(/[,\s]+/).filter(Boolean).map(Number);
    let ok = nums.length > 0 && nums.every(function (n) { return isFinite(n) && Math.floor(n) === n; });
    if (f[0] !== HEIGHTS && nums.length !== 1) { ok = false; }
    if (!ok && !bad) { bad = f[1]; }
    rules[f[0]] = f[0] === HEIGHTS ? nums : nums[0];
  });
  return { rules: rules, bad: bad };
}

type RuleInputs = Record<RuleKey, HTMLInputElement>;

/** 규칙 칸 하나를 그린다. 기본값과 다르면 테두리를 달리하고 기본값을 함께 보인다. */
function field(grid: HTMLElement, f: typeof FIELDS[number], info: BomRulesInfo): HTMLInputElement {
  const label = el('label', 'dws-calc-field dws-calc-rule' + (f[0] === HEIGHTS ? ' dws-calc-rule-wide' : ''));
  label.appendChild(el('span', 'dws-calc-rule-name', f[1]));
  const line = label.appendChild(el('span', 'dws-calc-rule-input'));
  const inp = line.appendChild(el('input'));
  inp.type = 'text';
  inp.inputMode = 'numeric';
  inp.value = show(info.rules[f[0]]);
  inp.disabled = !info.can_edit;
  line.appendChild(el('span', 'dws-calc-unit', 'mm'));
  const def = show(info.defaults && info.defaults[f[0]]);
  const base = label.appendChild(el('span', 'dws-calc-rule-base', '기본 ' + def));
  function mark(): void {
    const changed = tidy(inp.value) !== def;
    label.classList.toggle('dws-calc-changed', changed);
    base.hidden = !changed;
  }
  inp.addEventListener('input', mark);
  mark();
  grid.appendChild(label);
  return inp;
}

/** 마지막으로 누가 언제 고쳤는지. 아직 아무도 고치지 않았으면 빈 글이다. */
export function lastChange(info: Partial<BomRulesInfo> | null): string {
  if (!info || !info.changed_at) { return ''; }
  return '마지막 고침: ' + (info.changed_by ? info.changed_by + ' · ' : '') + info.changed_at;
}

/** 설명 글과 규칙 칸들을 그린다. */
function renderFields(host: HTMLElement, info: BomRulesInfo): RuleInputs {
  host.textContent = '';
  const last = lastChange(info);   // 도면팀 모두의 계산에 바로 쓰이는 숫자라 누가 언제 바꿨는지 보인다
  if (last) { host.appendChild(el('p', 'dws-calc-rules-meta', last)); }
  host.appendChild(el('p', 'dws-calc-hint dws-calc-rules-intro', '자재표 계산 칸이 쓰는 숫자입니다(단위 mm). 기본값과 다른 칸은 주황 테두리와 기본값을 함께 보여 줍니다.'));
  const grid = el('div', 'dws-calc-rules-grid');
  const inputs = {} as RuleInputs;
  FIELDS.forEach(function (f) { inputs[f[0]] = field(grid, f, info); });
  host.appendChild(grid);
  return inputs;
}

interface SaveDesk { info: BomRulesInfo; onSaved: OnRulesSaved; toast: SayToast; busy(on: boolean): void }

/** 규칙을 저장한다. 그 사이 남이 먼저 고쳤으면 저장하지 않고 새 값을 불러와 다시 보인다. */
function submit(desk: SaveDesk, rules: RulesForm): void {
  const { info, onSaved, toast, busy } = desk;
  busy(true);
  request({
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
    body: JSON.stringify({ rules: rules, settings_version: info.version })
  }).then(function (r) {
    if (r.status === 200 && r.data.success && r.data.data) {
      const next = r.data.data;
      next.can_edit = info.can_edit;
      toast('계산 규칙을 저장했습니다(' + labelName(next.label) + ').');
      onSaved(next, false);
      return;
    }
    if (r.data.code === 'REVISION_CONFLICT') {
      toast('다른 사람이 먼저 규칙을 고쳤습니다. 새 값을 불러왔으니 다시 확인해 주세요.');
      load().then(function (fresh) { if (fresh) { onSaved(fresh, true); } else { busy(false); } });
      return;
    }
    toast(reasonText(r.data.message) || reasonText(r.data.error) || '계산 규칙을 저장하지 못했습니다.');
    busy(false);
  }).catch(function () {
    toast('계산 규칙을 저장하지 못했습니다. 잠시 뒤 다시 눌러 주세요.');
    busy(false);
  });
}

/** 규칙을 고치는 칸을 `host` 에 그리고 단추 줄을 돌려준다. 규칙 창이 여기에 [닫기]를 덧붙인다. */
export function renderEditor(host: HTMLElement, info: BomRulesInfo, onSaved: OnRulesSaved, toast: SayToast): HTMLElement {
  const inputs = renderFields(host, info);
  const row = el('div', 'dws-dialog-actions dws-calc-rules-actions');
  if (!info.can_edit) {
    host.appendChild(el('p', 'dws-calc-hint', '규칙 숫자는 도면팀·관리자만 고칠 수 있습니다.'));
    host.appendChild(row);
    return row;
  }
  const resetBtn = el('button', 'dws-btn', '기본값으로');
  const saveBtn = el('button', 'dws-btn dws-btn-primary', '규칙 저장');
  saveBtn.type = 'button';
  resetBtn.type = 'button';
  row.appendChild(resetBtn);
  row.appendChild(saveBtn);
  host.appendChild(row);

  const desk: SaveDesk = { info, onSaved, toast, busy: function (on) { saveBtn.disabled = on; resetBtn.disabled = on; } };
  saveBtn.addEventListener('click', function () {
    const form = readForm(inputs);
    if (form.bad) { toast('\'' + form.bad + '\' 칸에 정수를 넣어 주세요.'); return; }
    if (window.confirm(confirmText(info, ''))) { submit(desk, form.rules); }
  });
  resetBtn.addEventListener('click', function () {
    if (window.confirm(confirmText(info, '계산 규칙 숫자를 모두 기본값으로 되돌립니다. '))) { submit(desk, {}); }
  });
  return row;
}
