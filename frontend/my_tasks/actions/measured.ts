/** 실측을 마쳤다고 하고 도면 단계로 넘기는 창. */
import { html } from '../../shell/html';
import type { Build } from '../lib/types';
import { type Fields, send } from './call';
import { makeDialog, onSubmit, openDialog, questionBody, submit } from './dialog';

/** 다른 팀의 승인도 필요한 주문은 내 몫만 적히고 단계는 그대로다. */
function doneText({ all_approved: isAll, missing_team_labels: teams }: Fields): string {
  if (isAll !== false) return '도면 단계로 넘겼습니다.';
  const left = Array.isArray(teams) && teams.length ? teams.join(' · ') : '다른 팀';
  return `실측을 완료했습니다. ${left} 승인까지 끝나면 도면 단계로 넘어갑니다.`;
}

export function askMeasured({ id, name }: Build, pressed: HTMLElement): void {
  const dialog = makeDialog({
    size: 'modal-sm',
    body: questionBody(`${name} 고객 실측을 완료하고 도면 단계로 넘길까요?`),
    submit: html`<button type="button" class="btn btn-primary" data-first data-mytask-submit>실측 완료</button>`,
  });
  onSubmit(dialog, () => void submit(dialog, () => send(`/api/orders/${id}/quest/approve`, {}), doneText));
  openDialog(dialog, pressed);
}
