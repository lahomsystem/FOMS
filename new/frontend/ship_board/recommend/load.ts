/** 추천을 나눠 받아 창에 보여 준다. */
import { setHtml, html } from '../../shell/html';
import { showModal } from '../../shell/shared-scripts';
import type { Target } from './cards';
import { fillTimelines, linkedRows, targetGroup } from './cards';
import { recommendModal } from './modals';
import { askFor, inChunks, targetOrderIds } from './targets';

interface Answer {
  success?: boolean;
  message?: string;
  targets?: Target[];
  warnings?: string[];
}

const part = (name: string): HTMLElement | null => document.getElementById(`shipment-as-rec-${name}`);

function setStatus(text: string): void {
  const status = part('status');
  if (status) status.textContent = text;
}

/** 얼마나 받았는지 막대로 보인다. */
function showProgress(percent: number): void {
  const progress = part('progress');
  const bar = progress?.querySelector<HTMLElement>('.progress-bar');
  if (!progress || !bar) return;
  progress.classList.remove('d-none');
  bar.style.width = `${percent}%`;
}

function hideProgress(): void {
  part('progress')?.classList.add('d-none');
}

function showEmpty(): void {
  part('empty')?.classList.remove('d-none');
  part('linked')?.classList.add('d-none');
  const groups = part('groups');
  if (groups) groups.innerHTML = '';
}

function showTargets(targets: Target[], warnings: string[]): void {
  const groups = part('groups');
  if (!groups) return;
  if (!targets.length) {
    showEmpty();
    return;
  }
  part('empty')?.classList.add('d-none');
  const linked = linkedRows(targets);
  const linkedBody = part('linked-body');
  if (linkedBody) setHtml(linkedBody, linked.length ? html`${linked}` : html`<span class="text-muted">없음</span>`);
  part('linked')?.classList.toggle('d-none', !linked.length);
  setHtml(groups, html`${targets.map(targetGroup)}`);
  fillTimelines(targets, groups);
  if (warnings.length) setStatus(`참고 알림 ${warnings.length}건 (경로 계산 한도·화면 기준일 불일치 등)`);
}

async function receive(ids: number[]): Promise<Answer> {
  const response = await askFor('', ids);
  const answer = await response.json() as Answer | null;
  if (!response.ok || !answer?.success) throw new Error(answer?.message || `HTTP ${response.status}`);
  return answer;
}

/** 나눠서 차례로 받고, 다 받은 뒤 한꺼번에 그린다. */
async function receiveAll(chunks: number[][]): Promise<void> {
  const targets: Target[] = [];
  const warnings: string[] = [];
  for (const [index, ids] of chunks.entries()) {
    const answer = await receive(ids);
    targets.push(...answer.targets ?? []);
    warnings.push(...answer.warnings ?? []);
    showProgress(((index + 1) / chunks.length) * 100);
  }
  setTimeout(hideProgress, 400);
  setStatus(chunks.length > 1 ? `조회 완료 (${chunks.length}회 분할 요청)` : '');
  showTargets(targets, warnings);
}

export async function openRecommendations(): Promise<void> {
  const modal = recommendModal();
  if (!modal || !window.bootstrap?.Modal) return;
  const ids = targetOrderIds();
  showModal(modal);
  if (!ids.length) {
    setStatus('');
    hideProgress();
    showEmpty();
    return;
  }
  part('empty')?.classList.add('d-none');
  setStatus('추천을 불러오는 중…');
  showProgress(5);
  try {
    await receiveAll(inChunks(ids));
  } catch (error) {
    hideProgress();
    setStatus(`오류: ${error instanceof Error && error.message ? error.message : String(error)}`);
  }
}
