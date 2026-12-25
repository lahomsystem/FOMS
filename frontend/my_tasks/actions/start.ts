/** 줄의 단추와 날짜 칸을 받아 맞는 창을 띄운다. */
import { openBigPhotos } from '../../shell/shared-scripts';
import { asDrawingOf, buildOf, confirmOf, refreshBoard } from '../lib/board';
import type { DrawingFile } from '../lib/types';
import { askAsConfirm, askAsRevision } from './as-drawing';
import { type CustomerAct, followCustomerDone, isCustomerLoading, openCustomer } from './customer';
import { askDay } from './date';
import { watchDays } from './day-input';
import { closeIfMoved, isDialogOpen } from './dialog';
import { askMeasured } from './measured';
import { askRevision } from './revision';
import { onSwap } from '../lib/place';

type Open = (id: number, pressed: HTMLElement) => void;

/** 그 줄이 목록에 아직 있으면 이어서 하고, 없으면 목록만 다시 받는다. */
function withRow<Row>(find: (id: number) => Row | undefined, open: (row: Row, pressed: HTMLElement) => void): Open {
  return (id, pressed) => {
    const row = find(id);
    if (row) open(row, pressed);
    else void refreshBoard();
  };
}

function zoom({ files }: { files: DrawingFile[] }): void {
  openBigPhotos(files.map(({ view, name, key }) => ({ view_url: view, filename: name, key })), 0);
}

export function startActions(root: HTMLElement): void {
  const customer = (act: CustomerAct): Open => withRow(confirmOf, (row, pressed) => void openCustomer(root, row, act, pressed));
  const acts: Record<string, Open> = {
    'as-confirm': withRow(asDrawingOf, askAsConfirm),
    'as-revise': withRow(asDrawingOf, askAsRevision),
    'as-zoom': withRow(asDrawingOf, zoom),
    send: customer('send'),
    resend: customer('resend'),
    confirm: customer('confirm'),
    revise: withRow(confirmOf, askRevision),
    zoom: withRow(confirmOf, zoom),
    measured: withRow(buildOf, askMeasured),
  };
  const isBusy = (): boolean => isDialogOpen() || isCustomerLoading();

  document.addEventListener('click', ({ target }) => {
    const button = target instanceof Element ? target.closest<HTMLElement>('[data-mytask-act]') : null;
    if (button && !isBusy()) acts[button.dataset.mytaskAct ?? '']?.(Number(button.dataset.mytaskId), button);
  });
  watchDays((input) => {
    if (!isBusy()) askDay(input);
  });
  onSwap(closeIfMoved);
  followCustomerDone();
}
