/** 문서에 하나만 두는 창의 바깥 틀. */

/** 창을 찾아 준다. 없으면 만들어 붙이고 `fill` 로 속을 한 번 채운다. */
export function modalRoot(id: string, titleId: string, fill?: (root: HTMLElement) => void): HTMLElement {
  const found = document.getElementById(id);
  if (found) return found;
  const root = document.createElement('div');
  root.className = 'modal fade';
  root.id = id;
  root.tabIndex = -1;
  root.setAttribute('aria-hidden', 'true');
  root.setAttribute('aria-labelledby', titleId);
  document.body.append(root);
  fill?.(root);
  return root;
}
