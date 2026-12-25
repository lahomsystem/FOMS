/** 화면 요소를 찾고 만드는 도우미. 글은 늘 글자로만 넣어 HTML 로 읽히지 않게 한다. */

type Text = string | number | null | undefined;
/** 넣을 것이 없으면 null 이나 false 를 준다. */
export type Child = Node | string | number | null | undefined | false;
export type ChipTone = 'ok' | 'warn' | 'bad' | 'info' | 'vio' | 'org' | 'asv' | 'manual' | 'rose' | 'teal' | 'remake' | 'edit';

/** 탭의 자리 이름표. `slot('rows')` 는 표의 몸통이다. */
export function slot(name: string): string {
  return `[data-settlement-ip-${name}]`;
}

/** 템플릿이 늘 그려 두는 자리를 찾는다. 없으면 템플릿과 스크립트가 어긋난 것이라 멈춘다. */
export function need<T extends HTMLElement = HTMLElement>(root: ParentNode, name: string): T {
  const node = root.querySelector<T>(slot(name));
  if (!node) throw new Error(`화면에 ${slot(name)} 이(가) 없습니다.`);
  return node;
}

export function make<K extends keyof HTMLElementTagNameMap>(tag: K, className = '', text?: Text): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = String(text);
  return node;
}

/** 자식을 차례로 붙이고 부모를 돌려준다. */
export function add<T extends Node>(parent: T, ...children: readonly Child[]): T {
  for (const child of children) {
    if (child === null || child === undefined || child === false) continue;
    parent.appendChild(typeof child === 'object' ? child : document.createTextNode(String(child)));
  }
  return parent;
}

/** 주문 화면으로 가는 링크. 저장하면 이 정산 화면으로 돌아온다. */
export function orderLink(orderId: number | string, className = '', text = ''): HTMLAnchorElement {
  const link = make('a', `${className ? `${className} ` : ''}s-ip-oidlink`, text || `#${orderId}`);
  link.href = `/edit/${encodeURIComponent(orderId)}?open=erp-order`;
  link.title = '주문 화면 열기';
  return link;
}

/** 알약 모양 표시. */
export function chip(text: Text, tone: ChipTone = 'info', title = ''): HTMLSpanElement {
  const node = make('span', `s-ip-chip s-ip-chip--${tone}`, text);
  if (title) node.title = title;
  return node;
}
