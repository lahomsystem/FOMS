/** 상세 안의 단추를 누르면 할 일을 한다. 상세는 나중에 그려지므로 문서에 한 번만 듣는다. */
import { openAttachmentsPreview } from './attachment-list';
import { selectDrawingTargetByCard } from './drawing-targets';
import { approveQuestAssignee, approveQuestTeam } from './quest';

/** 옛 스크립트와 함께 보는 표시. 문서 듣기를 이미 걸었으면 참이다. */
type PageWithMark = Window & { __fomsErpDashboardBodyClickBound?: boolean };

function chooseDrawing(card: Element): void {
  const key = card.getAttribute('data-key') || '';
  selectDrawingTargetByCard(card.getAttribute('data-role') || '', key ? decodeURIComponent(key) : '');
}

/** 생산 · 시공 화면은 이 단추를 스스로 처리하므로 거기서는 비켜 준다. */
function openAttachments(button: HTMLElement): void {
  if (document.querySelector('.erp-dashboard-production, .erp-construction-dashboard')) return;
  void openAttachmentsPreview(Number(button.dataset.orderId));
}

function onBodyClick({ target }: MouseEvent): void {
  if (!(target instanceof Element)) return;
  const card = target.closest('.drawing-target-card');
  if (card) {
    chooseDrawing(card);
    return;
  }
  const byTeam = target.closest<HTMLButtonElement>('.erp-btn-approve-team');
  if (byTeam) void approveQuestTeam(Number(byTeam.dataset.orderId), byTeam.dataset.team, byTeam);
  const byAssignee = target.closest<HTMLButtonElement>('.erp-btn-approve-assignee');
  if (byAssignee) void approveQuestAssignee(Number(byAssignee.dataset.orderId), byAssignee);
  const attachments = target.closest<HTMLElement>('.erp-btn-attachments-preview');
  if (attachments) openAttachments(attachments);
}

export function wireBodyClicks(): void {
  const page: PageWithMark = window;
  if (page.__fomsErpDashboardBodyClickBound) return;
  page.__fomsErpDashboardBodyClickBound = true;
  document.body.addEventListener('click', onBodyClick); // perf-ok: 위 창 표시로 탭마다 한 번만 묶는다
}
