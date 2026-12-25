/** 화면 아래에 잠깐 뜨는 알림 띠. */
import { qs } from './sheet';

export type Toast = HTMLDivElement & { __timer?: ReturnType<typeof setTimeout> };

interface ToastOptions {
  actionLabel?: string;
  onAction?: (el: Toast, btn: HTMLButtonElement) => void;
  duration?: number;
  onExpire?: () => void;
}

export function showToast(text: string, opts?: ToastOptions): Toast {
  opts = opts || {};
  const old = qs('.foms-mdel-toast');
  if (old) { old.remove(); }
  const el: Toast = document.createElement('div');
  el.className = 'foms-mdel-toast';
  el.setAttribute('role', 'status');
  el.setAttribute('aria-live', 'polite');
  const msg = document.createElement('span');
  msg.className = 'foms-mdel-toast__msg';
  msg.textContent = text;
  el.appendChild(msg);
  if (opts.actionLabel && typeof opts.onAction === 'function') {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'foms-mdel-toast__action';
    btn.textContent = opts.actionLabel;
    btn.addEventListener('click', function () { opts.onAction!(el, btn); });
    el.appendChild(btn);
  }
  if (opts.duration) {
    const bar = document.createElement('span');
    bar.className = 'foms-mdel-toast__bar';
    el.appendChild(bar);
    requestAnimationFrame(function () {
      bar.style.setProperty('--foms-mdel-toast-ms', opts.duration + 'ms');
      el.classList.add('is-counting');
    });
    el.__timer = setTimeout(function () {
      el.classList.add('is-leaving');
      setTimeout(function () { el.remove(); }, 250);
      if (typeof opts.onExpire === 'function') { opts.onExpire(); }
    }, opts.duration);
  }
  document.body.appendChild(el);
  return el;
}
