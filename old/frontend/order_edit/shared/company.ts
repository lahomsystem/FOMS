/** 서버가 주문서 화면에 적어 둔 회사 이름들. 회사마다 달라서 스크립트에 글자로 적지 않는다. */

const page = (): DOMStringMap | undefined => document.querySelector<HTMLElement>('[data-default-orderer]')?.dataset;

/** 발주사를 고르지 않았을 때의 이름. 우리 회사에서 바로 받은 주문이라는 뜻이다. */
export function defaultOrderer(): string {
  return page()?.defaultOrderer ?? '';
}

/** 제2공장 표시의 이름. */
export function factory2Label(): string {
  return page()?.factory2Label ?? '';
}
