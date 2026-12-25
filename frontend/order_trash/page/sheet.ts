/** 휴대폰 삭제에 쓰는 아래 창을 띄우고 닫는다. */

export function qs<T extends Element = HTMLElement>(sel: string, root?: ParentNode | null): T | null {
  return (root || document).querySelector<T>(sel);
}

export function mount(tplId: string): HTMLDivElement | null {
  const tpl = document.getElementById(tplId) as HTMLTemplateElement | null;
  if (!tpl) { return null; }
  const host = document.createElement('div');
  host.className = 'foms-mdel-layer';
  host.appendChild(tpl.content.cloneNode(true));
  document.body.appendChild(host);
  document.body.classList.add('foms-mdel-lock');
  host.querySelectorAll('[data-mdel-close]').forEach(function (b) {
    b.addEventListener('click', function () { unmount(host); });
  });
  return host;
}

export function unmount(host: Element | null): void {
  if (host && host.parentNode) { host.parentNode.removeChild(host); }
  if (!qs('.foms-mdel-layer')) { document.body.classList.remove('foms-mdel-lock'); }
  const more = qs('[data-foms-more-open]');
  if (more) { more.setAttribute('aria-expanded', 'false'); }
}
