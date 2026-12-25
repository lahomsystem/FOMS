/** 휴대폰 목록에서 주문 한 줄을 찾아 보여 준다. */
import { listen } from '../../shell/listen';
import { readQuery } from './address';
import { nameOf, section, setOpen, syncCtl } from './groups';
import { selectTab } from './tabs';

const FLASH_MS = 1800;
const RESTORE_TTL_MS = 30 * 1000;

interface RevealOptions {
  scroll?: boolean;
  flash?: boolean;
}

/** 실측 완료를 누르고 화면을 새로 읽을 때, 누르던 주문을 erp-quest-approve.js 가 적어 둔 것. */
interface QuestRestore {
  orderId?: string;
  path?: string;
  at?: number;
}

type RestoreWindow = Window & { __fomsQuestApproveRestore?: QuestRestore | null };

function flash(row: HTMLElement): void {
  row.classList.remove('is-glance-flash');
  // 너비를 읽어야 이미 반짝이던 줄도 처음부터 다시 반짝인다.
  void row.offsetWidth;
  row.classList.add('is-glance-flash');
  window.setTimeout(() => row.classList.remove('is-glance-flash'), FLASH_MS);
}

/** 다른 담당자 탭에 있으면 그 탭으로 옮기고, 접힌 묶음이면 펼친다. 줄이 없으면 false. */
export function reveal(orderId: string, { scroll = true, flash: flashing = false }: RevealOptions = {}): boolean {
  const sec = section();
  const row = sec?.querySelector<HTMLElement>(`[data-meas-glance-row="${orderId.replace(/"/g, '')}"]`);
  if (!sec || !row) return false;
  const grp = row.closest<HTMLElement>('[data-meas-glance-grp]');
  if (grp?.hidden) selectTab(sec, nameOf(grp), { noScroll: true });
  if (grp?.classList.contains('is-closed') && !grp.classList.contains('is-solo')) {
    setOpen(grp, true);
    syncCtl(sec);
  }
  if (scroll) row.scrollIntoView({ block: 'center' });
  if (flashing) flash(row);
  return true;
}

function clearQuestRestore(): void {
  (window as RestoreWindow).__fomsQuestApproveRestore = null; // noqa: FOMS1 — erp-quest-approve.js 가 남긴 값을 한 번만 쓰고 비운다
}

function takeQuestRestore(): QuestRestore | null {
  const saved = (window as RestoreWindow).__fomsQuestApproveRestore;
  clearQuestRestore();
  if (!saved?.orderId || Date.now() - (saved.at || 0) > RESTORE_TTL_MS) return null;
  // 다른 화면에서 남긴 값일 수 있다.
  return saved.path === window.location.pathname + window.location.search ? saved : null;
}

/** 주소에 적힌 담당자의 탭을 연다. 오늘 목록에 없는 담당자면 '전체'를 연다. */
function openFirstTab(sec: Element): void {
  if (!sec.querySelector('[data-meas-glance-tabs]')) return;
  if (!selectTab(sec, readQuery('mgr'), { noScroll: true, noUrl: true })) selectTab(sec, '', { noScroll: true });
  syncCtl(sec);
}

/** 실측 완료를 누르던 줄로 돌아왔으면 true. */
export function startReveal(leaving: AbortSignal): boolean {
  // 이 파일이 먼저 돌았으면 적어 둔 값 대신 이 신호로 온다. 처리했다고 알려야 저쪽이 화면을 또 움직이지 않는다.
  listen(leaving, document, 'foms:quest-approve:before-restore', (event) => {
    const id = (event as CustomEvent<QuestRestore | null>).detail?.orderId;
    if (!id || !reveal(String(id), { flash: true })) return;
    clearQuestRestore();
    event.preventDefault();
  });

  const sec = section();
  if (!sec) return false;
  openFirstTab(sec);
  const restore = takeQuestRestore();
  return restore !== null && reveal(String(restore.orderId), { flash: true });
}
