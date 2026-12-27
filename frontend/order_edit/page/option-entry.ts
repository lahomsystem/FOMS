/** 옵션을 온라인 글로 적을지 칸마다 직접 적을지 고르고, 직접 적은 것을 지우고 되돌린다. */
import { adjustTextareaHeight } from '../shared/orderer';

const FIELDS = [
  'direct_product_name', 'direct_standard', 'direct_internal', 'direct_color',
  'direct_option_detail', 'direct_handle', 'direct_misc', 'direct_quote',
];
const LONG_FIELDS = ['direct_quote', 'notes'];

type Kept = Map<string, string>;

const field = (id: string): HTMLInputElement | null => document.querySelector<HTMLInputElement>(`#${id}`);

function keepDirect(kept: Kept): void {
  for (const id of FIELDS) {
    const input = field(id);
    if (input) kept.set(id, input.value);
  }
}

function fill(id: string, value: string | undefined): void {
  const input = field(id);
  if (!input || value === undefined) return;
  input.value = value;
  if (LONG_FIELDS.includes(id)) adjustTextareaHeight(input);
}

function fitHeight(type: string): void {
  if (type === 'online') adjustTextareaHeight(field('options_online'));
  else LONG_FIELDS.forEach((id) => adjustTextareaHeight(field(id)));
}

function startTypeSelect(kept: Kept): void {
  const select = document.querySelector<HTMLSelectElement>('#option_type');
  if (!select) return;
  select.addEventListener('change', () => {
    const online = select.value === 'online';
    document.getElementById('options_online_group')?.classList.toggle('hidden', !online);
    document.getElementById('options_direct_group')?.classList.toggle('hidden', online);
    if (online) keepDirect(kept);
    fitHeight(select.value);
  });
  if (select.value) fitHeight(select.value);
}

export function startOptionEntry(): void {
  const kept: Kept = new Map();
  const restore = document.getElementById('restore_direct_options_btn');
  startTypeSelect(kept);
  document.getElementById('clear_direct_options_btn')?.addEventListener('click', () => {
    keepDirect(kept);
    if (!confirm('직접 입력된 모든 옵션 내용을 지우시겠습니까?')) return;
    FIELDS.forEach((id) => fill(id, ''));
    if (restore) restore.style.display = 'inline-block';
  });
  restore?.addEventListener('click', () => {
    FIELDS.forEach((id) => fill(id, kept.get(id)));
    restore.style.display = 'none';
  });
}
