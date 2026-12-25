/** 불량을 알리고, 알린 것을 작업 시트에 적는다. */

import { uploadPhotos } from '../../shell/bridges/photos';
import { T } from '../lib/words';
import { write, type Written } from '../lib/write';
import { memoOf, type Report, setBusy, showError } from './defect-report-window';
import { isLost, refusedText } from './refused';

/** 이 주문에 마지막으로 적힌 불량. */
interface Defect {
  reason?: string;
  by_name?: string | null;
  at?: string | null;
}

interface Answer {
  error: unknown;
  code: string;
  data: { latest?: Defect | null } | null;
}

/** 앞서 보낸 것이 이미 들어갔는데 고른 것을 바꿔 다시 눌렀다. */
const ALREADY_SENT = 'IDEMPOTENCY_KEY_CONFLICT';

const twoDigits = (value: number): string => String(value).padStart(2, '0');
const hourMinute = (time: Date): string => `${twoDigits(time.getHours())}:${twoDigits(time.getMinutes())}`;

function whenText(iso: string | null | undefined): string {
  const time = new Date(iso || '');
  return Number.isNaN(time.getTime()) ? '' : `${time.getMonth() + 1}/${time.getDate()} ${hourMinute(time)}`;
}

/** 못 올렸으면 null 이다. */
async function upload(report: Report, photo: File): Promise<unknown> {
  if (report.uploaded?.photo === photo) return report.uploaded.id;
  const result = await uploadPhotos({
    orderId: report.orderId, files: [photo], category: 'production',
    folder: `orders/${report.orderId}/production/defect`, useDirectUpload: true,
  }).catch(() => null);
  const saved = result?.results?.[0];
  const id = saved?.success ? (saved.attachment as { id?: unknown } | undefined)?.id : null;
  if (!id) return null;
  report.uploaded = { photo, id };
  return id;
}

function post(report: Report, photoId: unknown): Promise<Written<Answer>> {
  const memo = memoOf(report);
  const body = { reason: report.reason, ...(memo && { memo }), ...(photoId ? { attachment_id: photoId } : {}) };
  return write<Answer>(`/api/orders/${encodeURIComponent(report.orderId)}/production/defect`, body, '', { 'Idempotency-Key': report.key });
}

function showConnection(page: HTMLElement, lost: boolean): void {
  const line = page.querySelector('[data-foms-sheet-net]');
  if (!line) return;
  line.textContent = lost ? T('연결 끊김') : T('연결 좋음');
  line.classList.toggle('is-ok', !lost);
  line.classList.toggle('is-bad', lost);
}

function showLatest({ page, reason }: Report, latest: Defect): void {
  const line = page.querySelector<HTMLElement>('[data-foms-sheet-defect-recent]');
  if (!line) return;
  const who = [(latest.by_name || '').trim(), whenText(latest.at)].filter(Boolean).join(' ');
  line.textContent = [T('최근 불량'), T(latest.reason || reason), who].filter(Boolean).join(' · ');
  line.hidden = false;
}

function showReported(report: Report, answer: Partial<Answer>): void {
  const { page } = report;
  showLatest(report, answer.data?.latest ?? {});
  const status = page.querySelector('[data-foms-sheet-status]');
  if (!status) return;
  // 연결 표시가 있는 전체 화면 시트에서는 저장한 때도 함께 적는다.
  const saved = page.querySelector('[data-foms-sheet-net]') ? `${T('저장됨 {hm}', { hm: hourMinute(new Date()) })} · ` : '';
  status.textContent = saved + T('불량을 알렸어요');
  status.classList.remove('is-bad');
  status.classList.add('is-ok');
}

function failedText(result: Written<Answer>): string {
  if (result.data.code === ALREADY_SENT) return T('이미 알린 불량이에요. 바꾼 내용은 들어가지 않았어요.');
  return refusedText(result, '알리지 못했어요. 잠시 뒤 다시 눌러 주세요.');
}

/** 사진을 못 올렸으면 알리지 않고 창에 남긴다. 사진 없이 알릴지는 직원이 정한다. 돌려주는 것은 창에 적을 까닭이다. */
async function report(current: Report): Promise<string> {
  const photoId = await (current.photo ? upload(current, current.photo) : null);
  // 올리는 사이에 창을 닫았으면 알리지 않는다. 올라간 사진은 주문에 남는다.
  if (current.closed) return '';
  if (current.photo && !photoId) return T('사진을 올리지 못했어요. 다시 누르거나 사진을 빼고 알려 주세요.');
  setBusy(current, T('알리는 중…'));
  const result = await post(current, photoId);
  showConnection(current.page, isLost(result));
  if (!result.ok) return failedText(result);
  showReported(current, result.data);
  return '';
}

export async function submit(current: Report, close: () => void): Promise<void> {
  if (current.busy) return;
  if (!current.reason) {
    showError(current, T('사유를 골라 주세요.'));
    return;
  }
  showError(current, '');
  setBusy(current, current.photo ? T('사진 올리는 중…') : T('알리는 중…'));
  const failure = await report(current);
  // 그사이 창을 닫고 다른 불량을 적고 있을 수 있다.
  if (current.closed) return;
  setBusy(current, '');
  if (failure) showError(current, failure);
  else close();
}
