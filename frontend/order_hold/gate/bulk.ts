/** 여러 주문을 한꺼번에 넘길 때 보류한 주문만 따로 묻고, 두 번의 답을 하나로 합친다. */
import type { HeldOrder } from '../lib/types';
import type { Values } from './request';

const STAGES: Record<string, string> = {
  RECEIVED: '주문접수', MEASURE: '실측', DRAWING: '도면', CONFIRM: '고객컨펌', PRODUCTION: '생산', CONSTRUCTION: '시공', CS: 'CS', COMPLETED: '완료',
};
/** 서버가 보류한 주문을 빼고 바꾼 뒤 답에 적는 글. 이어서 바꿨으면 틀린 말이 된다. */
const LEFT_OUT = /\s*\d+건은 보류 중이라 바꾸지 않았습니다\./g;

const isValues = (value: unknown): value is Values => !!value && typeof value === 'object' && !Array.isArray(value);

/** 보류해서 뺀 주문. 답의 맨 바깥에 있기도 하고 `data` 안에 있기도 하다. */
export function heldOrders(body: Values): HeldOrder[] {
  const found = body.blocked_hold ?? (isValues(body.data) ? body.data.blocked_hold : null);
  return Array.isArray(found) ? found as HeldOrder[] : [];
}

/** 고른 주문을 옮길 곳. 모르는 값이거나 모두 이미 그 단계에 있으면 빈 글이다. */
export function targetOf(sent: Values, body: Values, orders: readonly HeldOrder[]): { completes: boolean; to: string } {
  const code = String(sent.to_stage ?? sent.status ?? '');
  if (orders.every((order) => order.stage === code)) return { completes: false, to: '' };
  return { completes: code === 'COMPLETED', to: STAGES[code] ?? String(body.status_display ?? '') };
}

/** 보류하지 않아 먼저 바꾼 주문이 몇 건인지. */
export function movedCount(body: Values): number {
  const count = body.updated ?? (isValues(body.data) ? body.data.updated : 0);
  return typeof count === 'number' ? count : 0;
}

/** 나중에 바꾼 주문을 처음 답에 더한다. 수는 더하고 목록은 잇는다. */
function added(first: Values, second: Values): Values {
  const made: Values = { ...first };
  for (const [name, value] of Object.entries(second)) {
    const before = first[name];
    if (typeof before === 'number' && typeof value === 'number' && name !== 'mutation_version') made[name] = before + value;
    else if (Array.isArray(before) && Array.isArray(value)) made[name] = [...before, ...value as unknown[]];
    else if (isValues(before) && isValues(value)) made[name] = added(before, value);
    else if (before === undefined || before === null) made[name] = value;
  }
  delete made.blocked_hold;
  return made;
}

/** 두 번째에 바꾼 것이 있을 때만 부른다. 다른 까닭으로 막힌 주문은 처음 답에 적힌 대로 남는다. */
export function mergeAnswers(first: Values, second: Values): Values {
  const { code: _code, error: _error, ...made } = added(first, second);
  const message = [String(first.message ?? '').replace(LEFT_OUT, '').trim(), second.message].filter(Boolean).join(' ');
  return { ...made, success: true, message };
}
