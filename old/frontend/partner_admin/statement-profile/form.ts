/** 거래명세서 양식 화면의 칸을 그리고, 적은 값을 모아 저장한다. */
import { el } from '../lib/dom';

/** [이름, 화면 이름, 글자 수, 여러 줄인지] */
type Field = [string, string, number, boolean];
type Values = Record<string, string>;

interface Profile {
  version: number;
  fields: { supplier: Field[]; receiver: Field[] };
  supplier: Values;
  receiver: Values;
  org: { name: string; biz_reg_no: string };
}

interface Draft {
  supplier: Values;
  receiver: Values;
  version: number;
}

type Reply = { ok: true; data: Profile } | { ok: false; error: string };

let root: HTMLElement;
let url = '';
/** 받아 온 판 번호. 그사이 다른 사람이 고쳤는지 서버가 이 번호로 안다. */
let version = 0;

function status(text: string): void { root.querySelector('[data-sp-status]')!.textContent = text || ''; }

/** 보낼 값이 있으면 저장하고, 없으면 받아 온다. */
async function call(body?: Draft): Promise<Reply> {
  let res;
  try {
    res = await fetch(url, { method: body ? 'POST' : 'GET', credentials: 'same-origin',
      headers: { Accept: 'application/json', 'Content-Type': 'application/json' }, body: body ? JSON.stringify(body) : undefined });
  } catch (_) {
    return { ok: false, error: '서버에 닿지 못했습니다. 인터넷 연결을 확인해 주세요.' };
  }
  let data = null;
  try { data = await res.json(); } catch (_) { data = null; }
  if (!data || !data.success) return { ok: false, error: (data && data.error) || '저장하지 못했습니다. 잠시 뒤 다시 해 주세요.' };
  return { ok: true, data: data.data || {} };
}

function fields(box: HTMLElement, group: string, list: Field[], values: Values): void {
  box.textContent = '';
  list.forEach(function (f) {
    const id = 'sp-' + group + '-' + f[0];
    const wrap = box.appendChild(el('div', 'foms-sp__field'));
    const label = wrap.appendChild(el('label', 'form-label small mb-1', f[1]));
    label.htmlFor = id;
    const input = wrap.appendChild(el(f[3] ? 'textarea' : 'input', 'form-control form-control-sm'));
    input.id = id;
    input.name = group + '.' + f[0];
    input.maxLength = f[2];
    if (f[3]) (input as HTMLTextAreaElement).rows = 3;
    input.value = values[f[0]] || '';
  });
}

function collect(group: string): Values {
  const out: Values = {};
  root.querySelectorAll<HTMLInputElement>('[name^="' + group + '."]').forEach(function (n) { out[n.name.slice(group.length + 1)] = n.value; });
  return out;
}

function draw(data: Profile): void {
  version = data.version;
  fields(root.querySelector<HTMLElement>('[data-sp-supplier]')!, 'supplier', data.fields.supplier, data.supplier);
  fields(root.querySelector<HTMLElement>('[data-sp-receiver]')!, 'receiver', data.fields.receiver, data.receiver);
  root.querySelector('[data-sp-org]')!.textContent = '상호 · 등록번호는 협력사 정보를 씁니다: ' + data.org.name +
    (data.org.biz_reg_no ? ' · ' + data.org.biz_reg_no : ' · 등록번호 없음(협력사 관리에서 넣어 주세요)');
}

async function save(ev: Event): Promise<void> {
  ev.preventDefault();
  status('저장하는 중…');
  const res = await call({ supplier: collect('supplier'), receiver: collect('receiver'), version: version });
  if (!res.ok) { status(res.error); return; }
  draw(res.data);
  status('✓ 저장했습니다.');
}

/** 화면을 켤 때 한 번 부른다. */
export function openForm(found: HTMLElement): void {
  root = found;
  url = root.getAttribute('data-api-url') ?? '';
  root.querySelector('[data-sp-form]')!.addEventListener('submit', save);
  void call().then(function (res) { if (res.ok) draw(res.data); else status(res.error); });
}
