/** 옛 태블릿 실측 양식의 속 함수를 시험에서 부를 수 있게 꺼낸다. */

import { readFileSync } from 'node:fs';
import type { OpenOrder } from '../../../../frontend/measure_form/model';

export const OLD_SOURCE = readFileSync('static/js/foms/tablet-measure-form.js', 'utf8').replace(/\r\n/g, '\n');
const LAST_LINE = OLD_SOURCE.lastIndexOf('})();');

type OldFunction = (...args: unknown[]) => unknown;

export interface OldForm {
  call(name: string, ...args: unknown[]): unknown;
  /** 새 양식의 setState 와 같은 일. */
  open(order: OpenOrder | null): void;
}

/** 옛 파일을 돌리고, 이름을 적은 속 함수를 꺼낸다. */
export function loadOldForm(names: readonly string[]): OldForm {
  const shared = window as unknown as Record<string, unknown>;
  delete shared['__FOMS_TABLET_MEASURE_FORM_BOUND'];
  const handOut = `window.__old = { ${names.join(', ')}, __open: function (order) { state = order; } };\n`;
  (0, eval)(OLD_SOURCE.slice(0, LAST_LINE) + handOut + OLD_SOURCE.slice(LAST_LINE));
  const old = shared['__old'] as Record<string, OldFunction>;
  delete shared['__old'];
  const call = (name: string, ...args: unknown[]): unknown => {
    const found = old[name];
    if (!found) throw new Error(`옛 양식에서 ${name} 을 꺼내지 않았습니다.`);
    return found(...args);
  };
  return { call, open: (order) => void call('__open', order) };
}

/** 옛 코드에 글자로 적혀 있던 이름. 새 화면에서는 템플릿이 회사 설정에서 꺼내 적는다. */
const named = (pattern: RegExp): string => {
  const found = pattern.exec(OLD_SOURCE)?.[1];
  if (!found) throw new Error(`옛 양식에 ${String(pattern)} 이 없습니다.`);
  return found;
};
export const FACTORY2 = named(/factory2: "(.+?) 계약"/);
export const CS_TEAM = named(/"([^"]+)·영업팀·관리자"/);
