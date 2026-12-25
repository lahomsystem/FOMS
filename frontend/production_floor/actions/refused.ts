/** 저장하지 못했을 때 직원에게 보일 글. */

import { T } from '../lib/words';
import { OFFLINE, type Written } from '../lib/write';

/** 답이 아예 오지 않았다. 끊겼거나 너무 오래 걸린 것이다. */
export const isLost = ({ status }: Written<unknown>): boolean => status === 0;

/** 서버가 적어 준 까닭을 먼저 쓴다. 영어 계정에는 서버가 영어로 적어 보낸다. */
export function refusedText(result: Written<{ error: unknown }>, otherwise: string): string {
  if (isLost(result)) return T(OFFLINE);
  const { error } = result.data;
  return typeof error === 'string' && error ? error : T(otherwise);
}
