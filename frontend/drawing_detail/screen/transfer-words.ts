/** 도면을 전달하기 전에 묻는 글. */
import type { Drawing } from './page';

/** 직원이 고른 전달 모드. '기존 유지'는 서버에 '추가'로 보내고 `keep_current` 를 함께 적는다. */
export type Mode = 'APPEND' | 'REPLACE' | 'REPLACE_ALL' | 'KEEP';

export const HOTFIX_NOTICE = '\n\n생산·시공 단계라 영업 확인 없이 바로 최종 도면이 되고 생산팀에 알림이 갑니다. 전달 취소로 되돌릴 수 없습니다.';

/** 전달 창에서 고른 것 가운데 묻는 글에 드는 것. */
interface Chosen {
  mode: Mode;
  /** 새로 보내는 도면의 수. */
  added: number;
  /** 새 도면이 들어와 바뀌는 지금 도면의 key. */
  targets: string[];
}

function replaceText({ added, targets }: Chosen, drawings: Drawing[]): string {
  const numbers = drawings.flatMap(({ key }, index) => (key && targets.includes(key) ? [`${index + 1}번`] : []));
  const more = added - targets.length;
  if (!numbers.length) return `도면 ${added}장을 새로 더합니다. 진행할까요?`;
  return `${numbers.join(' · ')} 도면을 새 도면으로 교체${more > 0 ? `하고 ${more}장을 새로 더` : ''}합니다. 진행할까요?`;
}

export function confirmText(chosen: Chosen, drawings: Drawing[], drawingStatus: string): string {
  const { mode, added } = chosen;
  if (mode === 'REPLACE') return replaceText(chosen, drawings);
  if (mode === 'KEEP') return `지금 도면 ${drawings.length}장을 그대로 최종 도면으로 올립니다. 진행할까요?`;
  if (mode !== 'REPLACE_ALL') return `도면 ${added}장을 전달합니다. 진행할까요?`;
  return drawingStatus === 'TRANSFERRED'
    ? `이전 도면 ${drawings.length}장은 빠지고 새 도면 ${added}장이 최신 도면으로 교체됩니다. 진행할까요?`
    : `기존 도면 ${drawings.length}개를 전부 삭제하고 새 도면 ${added}장으로 교체합니다. 진행할까요?`;
}

function namesText(names: string[]): string {
  if (!names.length) return '';
  const others = names.length > 2 ? ` 외 ${names.length - 2}장` : '';
  return `(${names.slice(0, 2).join(', ')}${others})`;
}

/**
 * '교체'인데 바뀌지 않고 남는 지금 도면을 알리는 글. 없으면 빈 글이다. `changing` 은 바뀔 도면의 key 다.
 * 마법사에서 그린 도면은 같은 시트로 저절로 바뀔 수 있는데 화면에서는 알 수 없다. 틀리게 겁주지 않으려고 세지 않는다.
 */
export function leftoverText(mode: Mode, changing: string[], drawings: Drawing[]): string {
  if (mode !== 'REPLACE') return '';
  const left = drawings
    .map((drawing, index) => ({ drawing, number: index + 1 }))
    .filter(({ drawing }) => drawing?.key && !changing.includes(drawing.key) && !drawing.sheet_id);
  if (!left.length) return '';
  const numbers = left.map(({ number }) => `${number}번`).join(' · ');
  const names = left.map(({ drawing }) => String(drawing.filename || '').trim()).filter(Boolean);
  return `${numbers} 도면${namesText(names)}은 바뀌지 않고 그대로 남아요. `
    + '이번에 보내는 도면만 남기려면 전달 모드를 \'전체 교체\'로 바꿔 주세요. 그대로 보낼까요?';
}
