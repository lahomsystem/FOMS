/** 완결 · 미결을 정하는 창. 저장하면 상세를 닫고 목록을 다시 읽는다. */
import { prepPhotoInput } from '../shell/bridges/photos';
import { shell } from '../shell/bridges/shell';
import { html, setHtml } from '../shell/html';
import { reloadBoard } from './board';
import { closeDetail } from './detail';
import { toast } from './toast';
import { live, sendVerdict, uploadLeft } from './verdict-save';
import type { Job, Kind } from './verdict-save';

interface Words {
  name: string;
  title: string;
  save: string;
  label: string;
  example: string;
  about: (round: number) => string;
}

const WORDS: Record<Kind, Words> = {
  ok: {
    name: '완결', title: '완결로 정할까요?', save: '완결 저장', label: '한 줄 메모 (비워도 됩니다)',
    example: '예: 경첩 교체, 문 수평 맞춤',
    about: () => '이번 AS 를 끝냅니다.',
  },
  ng: {
    name: '미결', title: '미결로 정할까요?', save: '미결 저장', label: '다시 가야 하는 까닭 (비워도 됩니다)',
    example: '예: 문짝 교체 필요, 새 문짝 주문',
    about: (round) => `다시 가야 하는 AS 입니다. ${round + 1}회차가 열리고, 사무실이 방문 날짜를 잡습니다.`,
  },
};

function part<T extends HTMLElement>(sheet: HTMLElement, name: string): T {
  return sheet.querySelector(`[data-v-${name}]`) as T;
}

function dropUrls(job: Job): void {
  job.urls.forEach((url) => { if (url) URL.revokeObjectURL(url); });
}

function drawThumbs(sheet: HTMLElement, job: Job): void {
  dropUrls(job);
  job.urls = job.files.map((file) => (/^image\//.test(file.type) ? URL.createObjectURL(file) : ''));
  setHtml(part(sheet, 'thumbs'), html`${job.urls.map((url, i) => html`<div class="vthumb">
    ${url ? html`<img src="${url}" alt="">` : `영상 ${i + 1}`}
    <button type="button" aria-label="사진 빼기" data-v-drop="${i}">×</button>
  </div>`)}`);
}

function openVerdict(sheet: HTMLElement, kind: string, pane: HTMLElement): void {
  if (kind !== 'ok' && kind !== 'ng') return;
  const words = WORDS[kind];
  const round = Number(pane.dataset.asiRound) || 1;
  const job: Job = {
    kind, orderId: pane.dataset.asiOrder || '', round, files: [], urls: [], busy: false, key: '', keyText: '', logId: '', saved: false,
  };
  live().job = job;
  const title = part(sheet, 'title');
  title.textContent = `${pane.dataset.asiName || ''} 님 ${round}회차 AS 를 ${words.title}`;
  title.className = kind;
  part(sheet, 'sub').textContent = words.about(round);
  part(sheet, 'label').textContent = words.label;
  const memo = part<HTMLTextAreaElement>(sheet, 'text');
  memo.value = '';
  memo.disabled = false;
  memo.placeholder = words.example;
  const save = part<HTMLButtonElement>(sheet, 'save');
  save.textContent = words.save;
  save.className = `vsave ${kind}`;
  save.disabled = false;
  drawThumbs(sheet, job);
  sheet.hidden = false;
}

/** 셸이 받아 둔 옛 목록도 버린다. 그대로 두면 다시 들어왔을 때 끝낸 AS 가 진행 중으로 보인다. */
function refreshBoard(): void {
  try {
    shell()?.invalidateFragmentCache(`${window.location.origin}/erp/as`);
  } catch (error) {
    console.error('받아 둔 AS 목록을 버리지 못했습니다.', error);
  }
  reloadBoard();
}

/** 지금 화면의 창을 닫는다. 저장하는 사이 화면이 바뀌기도 해서 그때 찾는다. */
function closeSheet(): void {
  const sheet = document.querySelector<HTMLElement>('[data-asi-root] [data-asi-vsheet]');
  const shared = live();
  const { job } = shared;
  if (sheet) sheet.hidden = true;
  if (job) dropUrls(job);
  shared.job = null;
  if (!job?.saved) return;
  closeDetail();
  refreshBoard();
}

/** 남은 사진을 올리고 마친다. 못 올린 사진이 있으면 창에 남겨 다시 올리게 한다. */
async function finish(sheet: HTMLElement, job: Job, button: HTMLButtonElement): Promise<void> {
  const failed = await uploadLeft(job);
  const { name } = WORDS[job.kind];
  job.busy = false;
  button.disabled = false;
  job.files = failed;
  if (failed.length) {
    drawThumbs(sheet, live().job ?? job);
    button.textContent = '사진 다시 올리기';
    part<HTMLTextAreaElement>(sheet, 'text').disabled = true;
    toast(`${name}로 저장했습니다. 사진 ${failed.length}장은 올리지 못했습니다. [사진 다시 올리기]를 눌러 주세요.`, 'error');
    return;
  }
  closeSheet();
  toast(`${name}로 저장했습니다.`, 'success');
}

async function save(sheet: HTMLElement): Promise<void> {
  const { job } = live();
  if (!job || job.busy) return;
  const button = part<HTMLButtonElement>(sheet, 'save');
  job.busy = true;
  button.disabled = true;
  const refused = job.saved ? null : await sendVerdict(job, part<HTMLTextAreaElement>(sheet, 'text').value.trim());
  if (!refused) {
    await finish(sheet, job, button);
    return;
  }
  job.busy = false;
  button.disabled = false;
  toast(refused.message, 'error');
  if (refused.status !== 409) return;
  // 다른 사람이 먼저 정했거나 회차가 바뀌었다. 목록을 다시 읽어 지금 모습을 보인다.
  closeSheet();
  closeDetail();
  refreshBoard();
}

function pickPhotos(sheet: HTMLElement): void {
  const input = part<HTMLInputElement>(sheet, 'file');
  input.removeAttribute('capture');
  prepPhotoInput(input);
  input.click();
}

function onSheetClick(sheet: HTMLElement, target: Element): void {
  const { job } = live();
  const drop = target.closest<HTMLElement>('[data-v-drop]');
  if (target === sheet || target.closest('[data-v-cancel]')) {
    if (!job?.busy) closeSheet();
  } else if (target.closest('[data-v-save]')) {
    void save(sheet);
  } else if (drop && job) {
    job.files.splice(Number(drop.dataset.vDrop), 1);
    drawThumbs(sheet, job);
  } else if (target.closest('[data-v-photo]')) {
    pickPhotos(sheet);
  }
}

export function bindVerdict(root: HTMLElement): void {
  const sheet = root.querySelector('[data-asi-vsheet]') as HTMLElement;
  const detail = root.querySelector('[data-asi-detail]') as HTMLElement;
  detail.addEventListener('click', (event) => {
    const button = (event.target as Element).closest<HTMLElement>('[data-asi-verdict]');
    const pane = detail.querySelector<HTMLElement>('.asi-dpane');
    if (button && pane) openVerdict(sheet, button.dataset.asiVerdict || '', pane);
  });
  sheet.addEventListener('click', (event) => onSheetClick(sheet, event.target as Element));
  const input = part<HTMLInputElement>(sheet, 'file');
  input.addEventListener('change', () => {
    const { job } = live();
    if (!job) return;
    job.files = job.files.concat(Array.from(input.files ?? []));
    input.value = '';
    drawThumbs(sheet, job);
  });
}
