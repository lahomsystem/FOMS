/** 주문 화면 옆에 끼워 연 계산기에서 저장된 견적 목록을 여닫는다. 좁은 자리라 목록은 단추를 눌러야 나온다. */
import { loadSidebarEstimates } from '../saved/sidebar';

const OPEN = 'is-saved-estimates-open';
/** 고른 견적이 입력 칸에 옮겨지는 것이 보인 뒤에 목록을 닫는다. */
const CLOSE_AFTER_PICK_MS = 120;

export function startEmbedded(): void {
  const root = document.querySelector<HTMLElement>('.wdcalculator-container--embedded');
  if (!root) return;
  const toggle = document.getElementById('wdEmbeddedSavedToggle');
  const backdrop = document.getElementById('wdEmbeddedSavedBackdrop');

  const setOpen = (open: boolean): void => {
    root.classList.toggle(OPEN, open);
    if (backdrop) backdrop.hidden = !open;
    toggle?.setAttribute('aria-expanded', String(open));
    if (open) void loadSidebarEstimates();
  };
  const close = (): void => setOpen(false);

  toggle?.setAttribute('aria-controls', 'savedEstimatesListContainer');
  toggle?.setAttribute('aria-expanded', 'false');
  toggle?.addEventListener('click', () => setOpen(!root.classList.contains(OPEN)));
  document.getElementById('wdEmbeddedSavedClose')?.addEventListener('click', close);
  backdrop?.addEventListener('click', close);
  root.addEventListener('click', (event) => {
    if ((event.target as Element | null)?.closest('.load-estimate-btn')) setTimeout(close, CLOSE_AFTER_PICK_MS);
  });
  // 초점이 어디에 있든 닫혀야 해서 문서에 단다. 계산기는 늘 문서째 새로 열려 겹쳐 쌓이지 않는다.
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && root.classList.contains(OPEN)) close();
  });
}
