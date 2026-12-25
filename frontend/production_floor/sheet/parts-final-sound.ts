/** 이름의 끝소리에 맞는 조사를 붙인다. */

const RIEUL = 8;

/** 받침의 차례. 받침이 없으면 0, 한글이 아니면 -1 이다. */
function finalOf(text: string): number {
  const code = text.charCodeAt(text.length - 1) - 0xAC00;
  return code >= 0 && code < 11172 ? code % 28 : -1;
}

/** 로나 으로를 붙인다. 받침이 ㄹ 이면 로다. */
export const toward = (name: string): string => name + ([0, RIEUL].includes(finalOf(name)) ? '로' : '으로');

/** 을이나 를을 붙인다. */
export const asObject = (text: string): string => text + (finalOf(text) === 0 ? '를' : '을');
