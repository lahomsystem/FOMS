/** 언제 받아온 자료인지, 지금 받아오는 중인지를 적는 맨 윗줄. */

import { fill, make, withStyle } from '../lib/dom';
import { isNumber } from '../lib/money';
import type { Dashboard, SyncRun, SyncStatus } from './model';
import { agoText, stampText, UNKNOWN } from './text';

const FINAL_NOTE = '(이 날짜 이전 정정은 [이 구간 받아오기]로만 반영 · 매월 1일 자동 백필)';

function staleText({ stale_after_hours: hours }: SyncStatus): string {
  const over = isNumber(hours) ? `${hours}시간 넘게 ` : '';
  return `${over}갱신되지 않았습니다 — 예정 실행(매일 05:30)을 넘겼습니다. 아래 숫자는 그 시점의 값입니다.`;
}

function failedDetail(sync: SyncStatus): string {
  if (!sync.last_ok_at) return '성공한 실행이 아직 없습니다 — 아래 숫자는 비어 있거나 부분 적재일 수 있습니다.';
  return `마지막 성공 ${stampText(sync.last_ok_at)}${sync.stale ? ` — ${staleText(sync)}` : ' 기준 값입니다.'}`;
}

/** 점 색 · 굵은 글 · 덧붙인 글. 실패가 오래된 것보다 앞선다. 오래됐다는 글이 실패를 가리면 안 된다. */
function headTexts(sync: SyncStatus): [dot: string, title: string, detail: string] {
  if (sync.never) {
    return ['s-ch-dot--never', '아직 한 번도 동기화되지 않았습니다',
      '[지금 동기화]를 눌러 첫 적재를 시작하세요. 아래 숫자는 모두 비어 있는 상태입니다.'];
  }
  if (sync.failed) {
    const when = agoText(sync.last_run_at) || '시각 미상';
    return ['s-ch-dot--failed', `동기화 실패 — ${when} · 오류: ${sync.last_error || '사유 미상'}`, failedDetail(sync)];
  }
  const last = sync.last_ok_at || sync.last_run_at;
  const ago = agoText(last);
  const title = `최종 동기화 ${stampText(last) || '시각 미상'}${ago ? ` (${ago})` : ''}`;
  if (sync.stale) return ['s-ch-dot--stale', title, staleText(sync)];
  return ['s-ch-dot--ok', title, sync.status ? `상태 ${sync.status}` : '정상'];
}

/** 어느 날까지 받아 두었고 어느 날까지 확정됐는지. */
function coverageLines(sync: SyncStatus): HTMLElement {
  const { coverage_from: from, coverage_to: to, rolling_days: days, final_before: final, vat_available_to: vat } = sync;
  const again = isNumber(days) ? ` · 롤링 재조회 ${days}일` : '';
  const lines = make('div', 's-ch-sync-lines', [
    make('span', '', `적재 구간 ${from || UNKNOWN} ~ ${to || UNKNOWN}${again}`),
  ]);
  if (final) lines.append(make('span', '', `확정 구간 ~${final}`), make('span', 's-ch-sync-note', FINAL_NOTE));
  lines.append(make('span', '', vat
    ? `부가세 자료는 ${vat}까지 제공(당월분은 익월 마감 후)` : '부가세 자료 제공 구간 미상'));
  return lines;
}

/** 진행한 비율. 며칠치인지 아직 모르거나 부가세를 받는 중이면 null 이다. */
function percentOf(progress: SyncRun['progress']): number | null {
  if (!progress?.total_days || progress.phase === 'vat') return null;
  return Math.max(0, Math.min(100, progress.percent ?? 0));
}

function progressTexts(progress: SyncRun['progress'], percent: number | null): HTMLElement[] {
  if (percent === null) {
    return [make('span', '', progress?.phase === 'vat'
      ? '부가세 구간을 받아오는 중입니다' : '워커가 시작하기를 기다리는 중입니다')];
  }
  const { done_days: done = 0, total_days: total = 0, current_date: day } = progress ?? {};
  const texts = [make('span', 's-ch-prog-pct', `${percent}%`), make('span', '', `${done} / ${total}일`)];
  return day ? [...texts, make('span', 's-ch-prog-sub', `${day} 처리 중`)] : texts;
}

/** 진행 막대. 비율을 모르면 줄무늬만 흐른다. */
function progressBar(run: SyncRun | null): HTMLElement {
  const percent = percentOf(run?.progress);
  const head = make('div', 's-ch-prog-head', progressTexts(run?.progress, percent));
  if (run?.elapsed_seconds) head.append(make('span', 's-ch-prog-sub', `${run.elapsed_seconds}초 경과`));
  const track = make('div', 's-ch-prog-track', [make('div', 's-ch-prog-fill')]);
  if (percent !== null) withStyle(track, { '--s-ch-prog': String(percent) });
  return make('div', percent === null ? 's-ch-prog s-ch-prog--indeterminate' : 's-ch-prog', [head, track]);
}

export class SyncHead {
  /** 동기화를 부탁해 두고 끝나기를 기다리는 중이다. */
  syncing = false;
  /** 그 가운데 지난 기간을 받아오는 중이다. */
  backfilling = false;
  run: SyncRun | null = null;
  private notice: HTMLElement | null = null;

  constructor(private readonly host: HTMLElement) {}

  /** 다음에 그릴 때 보일 안내를 정한다. */
  setNotice(text: string, isError = false): void {
    this.notice = make('div', isError ? 's-ch-notice s-ch-notice--error' : 's-ch-notice', text);
  }

  clearNotice(): void {
    this.notice = null;
  }

  draw(data: Dashboard | null): void {
    const notice = this.notice ? [this.notice] : [];
    // 답을 한 번도 못 받았으면 언제 받아온 자료인지도 모른다.
    if (!data) {
      fill(this.host, ...notice);
      return;
    }
    const [dot, title, detail] = headTexts(data.sync);
    fill(this.host,
      make('div', 's-ch-sync-head', [
        make('i', `s-ch-dot ${dot}`), make('b', '', title), make('span', 's-ch-sync-sub', detail),
      ]),
      coverageLines(data.sync), ...notice, ...(this.syncing ? [progressBar(this.run)] : []),
    );
  }
}
