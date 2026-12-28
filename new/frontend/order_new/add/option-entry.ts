/** 옵션을 온라인 글로 적을지 칸마다 직접 적을지 고르고, 직접 적은 것을 지우고 되돌린다. */
import { field, fitTextHeight } from './field';

const FIELDS = [
  'direct_product_name', 'direct_standard', 'direct_internal', 'direct_color',
  'direct_option_detail', 'direct_handle', 'direct_misc', 'direct_quote',
];
const LONG_FIELDS = ['direct_quote', 'notes'];

type Kept = Map<string, string>;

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
  if (LONG_FIELDS.includes(id)) fitTextHeight(input);
}

function fitHeight(type: string): void {
  if (type === 'online') fitTextHeight(field('options_online'));
  else LONG_FIELDS.forEach((id) => fitTextHeight(field(id)));
}

/** 이 화면에는 `hidden` 의 모양이 없고 직접입력 칸은 `d-none` 으로 숨어 있어, 방식을 바꿔도 보이는 칸은 그대로다. */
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
  fitHeight(select.value);
}

export function startOptionEntry(): void {
  const kept: Kept = new Map();
  const restore = field('restore_direct_options_btn');
  startTypeSelect(kept);
  field('clear_direct_options_btn')?.addEventListener('click', () => {
    keepDirect(kept);
    if (!confirm('직접 입력된 모든 옵션 내용을 지우시겠습니까?')) return;
    FIELDS.forEach((id) => fill(id, ''));
    restore?.classList.remove('d-none');
  });
  restore?.addEventListener('click', () => {
    FIELDS.forEach((id) => fill(id, kept.get(id)));
    restore.classList.add('d-none');
  });
}
