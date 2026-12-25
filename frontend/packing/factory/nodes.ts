/** 태그 만들기, 공장 이름 칩, 시각 글. */

export function el<K extends keyof HTMLElementTagNameMap>(tag: K, cls: string | null, text?: string | null): HTMLElementTagNameMap[K] {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text != null) n.textContent = text;
  return n;
}

export function attr<E extends Element>(n: E, name: string, value?: string | number | null): E {
  n.setAttribute(name, value == null ? '' : String(value));
  return n;
}

/** 글 안의 "1공장" · "2공장"을 색 칩으로 바꿔 넣는다. 서버가 그리는 칩과 같은 꼴이다. */
export function facText<E extends Element>(n: E, text: string | null): E {
  n.textContent = '';
  String(text).split(/([12]공장)/).forEach((part, i) => {
    if (part) n.appendChild(i % 2 ? el('em', 'foms-fac foms-fac--' + part.charAt(0), part) : document.createTextNode(part));
  });
  return n;
}

/** 서울 시각 "09:10". 비었거나 읽을 수 없으면 빈 글이다. */
export function hm(iso: string | null | undefined): string {
  if (!iso) return '';
  const d = new Date(iso);
  if (isNaN(d.getTime())) return '';
  // hour12: false 로 적으면 브라우저에 따라 자정이 24시로 나온다.
  return d.toLocaleTimeString('ko-KR', { timeZone: 'Asia/Seoul', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' });
}
