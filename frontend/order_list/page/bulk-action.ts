/** 고른 주문을 한꺼번에 바꾼다. 작업에 맞는 칸을 보여 주고, 빠진 것이 있으면 보내지 않는다. */

type Field = HTMLInputElement | HTMLSelectElement;

/** 작업마다 더 적어야 하는 칸과, 비었을 때 띄우는 말. */
const NEEDS: Record<string, { field: string; missing: string }> = {
  change_status: { field: 'status-select', missing: '변경할 상태를 선택해주세요.' },
  change_measurement_date: { field: 'measurement-date-input', missing: '변경할 실측일을 선택해주세요.' },
  change_manager: { field: 'manager-name-input', missing: '변경할 담당자 이름을 입력해주세요.' },
};

const fieldOf = (id: string): Field | null => document.querySelector<Field>(`#${id}`);

function showFieldFor(action: string): void {
  Object.entries(NEEDS).forEach(([name, { field }]) => fieldOf(field)?.classList.toggle('d-none', name !== action));
}

function missingIn(form: HTMLFormElement, action: string): string | null {
  if (!form.querySelector('.order-checkbox:checked')) return '작업할 주문을 선택해주세요.';
  if (!action) return '수행할 작업을 선택해주세요.';
  const need = NEEDS[action];
  return need && fieldOf(need.field)?.value.trim() === '' ? need.missing : null;
}

/** 보내도 되는지 본다. 빠진 것이 있으면 알리고, 휴지통으로 옮길 때는 먼저 묻는다. */
function maySend(form: HTMLFormElement): boolean {
  const action = document.querySelector<HTMLSelectElement>('#bulk-action')?.value ?? ''; // 폼 바깥(위쪽 막대)에 있다
  const missing = missingIn(form, action);
  if (missing) window.alert(missing);
  if (missing) return false;
  return action !== 'delete' || window.confirm('선택한 주문을 휴지통으로 이동하시겠습니까?');
}

export function startBulkAction(): void {
  const form = document.querySelector<HTMLFormElement>('#bulk-action-form');
  form?.addEventListener('submit', (event) => {
    if (!maySend(form)) event.preventDefault();
  });
  const action = document.querySelector<HTMLSelectElement>('#bulk-action');
  action?.addEventListener('change', () => showFieldFor(action.value));
  // 화면에는 보내지 않는 단추로 그린다. 여기까지 와서 지킬 준비가 된 뒤에야 보내는 단추로 바꾼다.
  const apply = document.querySelector<HTMLButtonElement>('#bulk-action-btn');
  if (apply) apply.type = 'submit';
}
