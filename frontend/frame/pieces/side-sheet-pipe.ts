/** 옆 서랍 위쪽의 진행 단계 줄. 단계 이름과 차례는 서버가 `data-foms-stage-catalog` 에 적어 준다. */

import { html, setHtml, type Html } from '../../shell/html';

interface Stage {
  code?: string;
  label?: string;
}

let kept: Stage[] | null = null;

/** 단계 목록은 문서를 연 동안 바뀌지 않아 한 번 읽으면 그대로 쓴다. */
function stageCatalog(): Stage[] | null {
  if (kept) return kept;
  const raw = document.querySelector('[data-foms-stage-catalog]')?.getAttribute('data-foms-stage-catalog');
  if (!raw) return null;
  try {
    const parsed: unknown = JSON.parse(raw);
    if (Array.isArray(parsed) && parsed.length) {
      kept = parsed as Stage[];
      return kept;
    }
  } catch (error) {
    console.warn('[foms-tablet-sheet] 단계 카탈로그 파싱 실패 — 파이프 생략', error);
  }
  return null;
}

function step(index: number, now: number): Html {
  let classes = 'foms-tablet-pipe__step';
  if (index < now) classes += ' is-done';
  else if (index === now) classes += ' is-now';
  const marker = index < now ? '✓' : String(index + 1);
  return html`<li class="${classes}"><span class="foms-tablet-pipe__marker">${marker}</span><span class="foms-tablet-pipe__label"></span></li>`;
}

export function clearPipe(pipe: HTMLElement): void {
  pipe.hidden = true;
  pipe.innerHTML = '';
}

/** 누른 줄의 `data-stage` 까지 칠한다. 단계를 알 수 없는 줄이면 감춘다. */
export function renderPipe(pipe: HTMLElement, row: Element | null): void {
  const code = row?.getAttribute('data-stage');
  const catalog = code ? stageCatalog() : null;
  const now = catalog ? catalog.findIndex((stage) => !!stage && stage.code === code) : -1;
  if (!catalog || now < 0) {
    clearPipe(pipe);
    return;
  }
  setHtml(pipe, html`<ol class="foms-tablet-pipe">${catalog.map((_, index) => step(index, now))}</ol>`);
  pipe.querySelectorAll('.foms-tablet-pipe__label').forEach((label, index) => {
    label.textContent = catalog[index]?.label || '';
  });
  pipe.hidden = false;
}
