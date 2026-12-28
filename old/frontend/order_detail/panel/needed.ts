/** 있어야 할 것이 없으면 그 자리에서 멈춘다. 부른 쪽이 잡아 화면에 실패했다고 알린다. */
import { Html } from '../../shell/html';
import { ask } from '../../shell/hub';

export function needed<T>(found: T | null | undefined, name: string): T {
  if (found === null || found === undefined) throw new Error(`${name} is not defined`);
  return found;
}

/** 주문 고치기 구역이 내놓은 함수를 쓸 때마다 찾는다. */
export const lent = <T>(name: string): T => needed(ask<T>(name), name);

/** 주문 고치기 구역이 값을 글자로만 넣어 만든 조각. 한 번 더 바꾸면 태그가 글자로 보인다. */
export const madeElsewhere = (text: string): Html => new Html(text);

export const lentHtml = (name: string, ...values: unknown[]): Html => madeElsewhere(lent<(...given: unknown[]) => string>(name)(...values));
