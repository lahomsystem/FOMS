/** 기사님마다 명세서 그림을 한 장씩 만들어 내려받는다. */

import { saveFile } from '../download';
import type { Tab } from '../state';
import type { Person } from '../types';
import { drawStatement } from './canvas';
import { notify } from './notice';
import { sheetOf } from './sheet';
import type { Sheet } from './sheet';

/** 연달아 받으면 브라우저가 막을 수 있어 한 장마다 쉬는 시간. */
const GAP_MS = 400;
const SPARE_FONTS = 'Pretendard, "Malgun Gothic", sans-serif';
const WEIGHTS = [400, 700, 800];

/** 지금 내려받고 있는 탭. */
const busy = new WeakSet<Tab>();

const wait = (ms: number): Promise<void> => new Promise((resolve) => { window.setTimeout(resolve, ms); });

/** 글꼴을 받기 전에 그리면 다른 글꼴로 나온다. 받지 못하면 기본 글꼴로 그린다. */
async function waitForFonts(family: string): Promise<void> {
  const fonts = document.fonts as FontFaceSet | undefined;
  if (!fonts) return;
  try {
    await Promise.all(WEIGHTS.map((weight) => fonts.load(`${weight} 16px ${family}`, '가나다 0')));
    await fonts.ready;
  } catch {
    // 기본 글꼴로 그린다.
  }
}

/** 시공자 칸에서 고른 기사님만 받는다. 고르지 않았으면 모두 받는다. */
function peopleToSave({ state }: Tab): Person[] {
  const people = state.data?.people ?? [];
  const { picked } = state;
  return picked?.length ? people.filter(({ worker, worker_key: key }) => picked.includes(worker) || picked.includes(key)) : people;
}

/** 파일 이름에 쓸 수 없는 글자와 빈칸은 밑줄로 바꾼다. */
function fileName({ worker, month }: Sheet): string {
  return `시공비명세서_${worker.replace(/[\\/:*?"<>|\s]+/g, '_')}_${month}.png`;
}

function pngOf(board: HTMLCanvasElement): Promise<Blob> {
  return new Promise((resolve, reject) => {
    board.toBlob((picture) => {
      if (picture) resolve(picture);
      else reject(new Error('그림을 만들지 못했습니다.'));
    }, 'image/png');
  });
}

async function saveAll({ root, state }: Tab, people: readonly Person[]): Promise<void> {
  notify(`${people.length}장을 내려받습니다.`);
  const family = window.getComputedStyle(root).fontFamily || SPARE_FONTS;
  await waitForFonts(family);
  for (const [index, person] of people.entries()) {
    if (index) await wait(GAP_MS);
    const sheet = sheetOf(person, state.data ?? {}, state.month);
    saveFile(await pngOf(drawStatement(sheet, family)), fileName(sheet));
  }
}

export async function saveStatements(tab: Tab, button: HTMLButtonElement): Promise<void> {
  if (busy.has(tab)) return;
  const people = peopleToSave(tab);
  if (!people.length) {
    notify('내려받을 기사님 명세서가 없습니다.');
    return;
  }
  busy.add(tab);
  button.disabled = true;
  try {
    await saveAll(tab, people);
  } catch (error) {
    notify((error as Error).message || '명세서 그림을 만들지 못했습니다.');
  } finally {
    busy.delete(tab);
    button.disabled = false;
  }
}
