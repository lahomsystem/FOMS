/**
 * 생산 화면의 자재 칸을 누르면 자재 입력 창을 연다.
 * 태블릿 날짜 줄은 줄 전체가 링크라, 문서에서 먼저 받아(capture) 링크로 넘어가지 않게 막는다.
 */
import { SheetWindow } from './window';

type SharedWindow = Window & {
  /** 주문마다 창 머리에 쓸 글. 화면을 갈아 끼워도 남는다. */
  __fomsMatHeads?: Record<string, string>;
  /** 참이면 이미 누군가 칸을 묶었다. 또 묶으면 창이 두 번 열린다. */
  __fomsMatBound?: boolean;
  /** 화면을 새로 그리기 전에 저장하지 않은 것이 있는지 묻는 곳. */
  fomsUnsaved?: Record<string, () => boolean>;
};

const shared = window as SharedWindow;

function rememberHeads(): Record<string, string> {
  // noqa: FOMS1 — 옛 생산 홈의 스크립트와 머리 글을 함께 쓴다
  const heads = shared.__fomsMatHeads ??= {};
  document.querySelectorAll('[data-foms-mat-head]').forEach((cell) => {
    heads[cell.getAttribute('data-foms-mat') ?? ''] = cell.getAttribute('data-foms-mat-head') ?? '';
  });
  return heads;
}

function bindCells(heads: Record<string, string>): void {
  const sheet = new SheetWindow();
  // noqa: FOMS1 — 생산 화면의 다른 스크립트가 함께 쓰는 자리
  (shared.fomsUnsaved ??= {}).materials = () => sheet.hasUnsaved();
  const onHit = (ev: Event): void => {
    const cell = (ev.target as Element | null)?.closest?.('[data-foms-mat]');
    if (!cell) return;
    ev.preventDefault();
    ev.stopPropagation();
    const oid = cell.getAttribute('data-foms-mat') ?? '';
    const head = cell.getAttribute('data-foms-mat-head');
    if (head) heads[oid] = head;
    void sheet.open(oid, head || heads[oid] || undefined, cell.getAttribute('data-foms-mat-day'));
  };
  document.addEventListener('click', onHit, true); // perf-ok: 문서마다 한 번만 부른다
  document.addEventListener('keydown', (ev) => { // perf-ok: 문서마다 한 번만 부른다
    if (ev.key === 'Enter' || ev.key === ' ') onHit(ev);
  }, true);
}

const heads = rememberHeads();
if (!shared.__fomsMatBound) {
  // noqa: FOMS1 — 옛 스크립트와 새 스크립트가 함께 실려도 한쪽만 묶이게 하는 표시
  shared.__fomsMatBound = true;
  bindCells(heads);
}
