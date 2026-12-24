/**
 * 네이버에서 새로 받아오기를 부탁하고 끝나기를 기다린다.
 * 받아오는 일은 워커가 하므로, 진행을 2초마다 묻고 자료가 바뀌었는지를 10초마다 살핀다.
 */

import { reasonOf, Refused } from '../lib/api';
import type { Envelope } from '../lib/api';
import { getData, postData } from './api';
import { backfillMinutes } from './backfill';
import type { Board } from './board';
import type { Dashboard, SyncRun } from './model';

const PROGRESS_MS = 2000;
const REVISION_MS = 10000;
/** 자료가 바뀌었는지 살피는 횟수. 지난 기간을 받을 때는 오래 걸려 더 기다린다. */
const CHECKS = 15;
const BACKFILL_CHECKS = 60;

function failureText({ status, error }: SyncRun): string {
  if (status === 'ABORTED_QUOTA') {
    return '네이버 호출 한도에 걸려 중간에 멈췄습니다. 받은 구간까지는 반영됐고, 나머지는 다음 실행이 이어서 받아옵니다.';
  }
  return `동기화가 실패했습니다 — ${error || '사유 미상'}`;
}

function refusedText(error: unknown): string {
  if (error instanceof Refused && error.status === 503) return '지금은 동기화할 수 없습니다. 잠시 뒤 다시 시도하세요.';
  return reasonOf(error, '동기화 요청에 실패했습니다. 잠시 후 다시 시도하세요.');
}

export class SyncWatch {
  private progressTimer = 0;
  private revisionTimer = 0;
  /** 도는 것을 본 실행의 번호. 이 실행이 끝났을 때만 끝났다고 알린다. */
  private seenRun: number | null = null;

  constructor(private readonly board: Board, private readonly button: HTMLButtonElement) {}

  /** `from` 이 있으면 그날부터 다시 받는다. */
  async request(from = ''): Promise<void> {
    const { head, root, query } = this.board;
    if (head.syncing) return;
    head.syncing = true;
    head.backfilling = Boolean(from);
    this.button.disabled = true;
    this.board.drawBackfill();
    this.tell(from ? `${from} 부터 받아오기를 요청하는 중입니다…` : '동기화를 요청하는 중입니다…');
    try {
      const url = root.getAttribute('data-settlement-ch-sync-api') ?? '';
      const answer = await postData<{ queued?: boolean }>(url, from ? { backfill_from: from } : {});
      const asked = from
        ? `받아오기를 요청했습니다. 워커가 받아오는 동안 최대 10분간 반영을 확인합니다(예상 약 ${backfillMinutes(from, query.today)}분).`
        : '동기화를 요청했습니다. 보통 1분쯤 걸립니다 — 진행 상황을 아래에 표시합니다.';
      this.tell(answer?.queued ? asked : '이미 대기 중인 동기화가 있습니다. 반영을 확인합니다.');
      this.watch(from ? BACKFILL_CHECKS : CHECKS);
    } catch (error) {
      this.tell(refusedText(error), true);
      this.stop();
    }
  }

  /** 화면이 사라질 때 부른다. */
  readonly clearTimers = (): void => {
    window.clearTimeout(this.progressTimer);
    window.clearTimeout(this.revisionTimer);
  };

  /** 기다리기를 끝내고, 기다리는 동안 바꿔 둔 단추와 글을 되돌린다. */
  private stop(): void {
    const { head } = this.board;
    this.clearTimers();
    head.run = null;
    head.syncing = false;
    head.backfilling = false;
    this.button.disabled = false;
    this.board.drawBackfill();
    this.board.drawHead();
  }

  private tell(text: string, isError = false): void {
    this.board.head.setNotice(text, isError);
    this.board.drawHead();
  }

  private watch(checks: number): void {
    this.clearTimers();
    this.seenRun = null;
    this.board.head.run = null;
    this.progressTimer = window.setTimeout(this.checkProgress, PROGRESS_MS);
    this.waitForRevision(this.board.query.revision, checks, 1);
  }

  private readonly checkProgress = async (): Promise<void> => {
    const { head, root } = this.board;
    if (!root.isConnected) return;
    const run = await this.readRun();
    if (!head.syncing) return;
    if (run?.status === 'RUNNING') {
      this.seenRun = run.run_id;
      head.run = run;
      this.board.drawHead();
    } else if (run && run.run_id === this.seenRun) {
      await this.finish(run);
      return;
    }
    this.progressTimer = window.setTimeout(this.checkProgress, PROGRESS_MS);
  };

  /**
   * 진행을 한 번 묻는다. 못 읽어도 자료가 바뀌었는지는 따로 살피므로 조용히 넘긴다.
   * `getData` 가 이미 `data` 만 꺼내 주는데 여기서 한 번 더 꺼낸다. 그래서 늘 비어 있고, 막대는 시작을 기다리는 모양으로 남는다.
   */
  private async readRun(): Promise<SyncRun | null> {
    const url = this.board.root.getAttribute('data-settlement-ch-progress-api') ?? '';
    const answer = await getData<Envelope<SyncRun>>(url).catch(() => null);
    return (answer?.success && answer.data) || null;
  }

  /** 지켜보던 실행이 끝났다. 실패하면 자료가 바뀌지 않으므로 까닭을 여기에서 알린다. */
  private async finish(run: SyncRun): Promise<void> {
    this.board.head.run = null;
    if (run.status !== 'OK') {
      this.tell(failureText(run), true);
    } else {
      try {
        this.board.show(await getData<Dashboard>(this.board.query.url));
        this.tell('동기화가 끝나 화면을 다시 읽었습니다.');
      } catch {
        this.tell('동기화는 끝났지만 화면을 다시 읽지 못했습니다. 새로고침해 주세요.', true);
      }
    }
    this.stop();
  }

  private waitForRevision(before: string | number | null, checks: number, turn: number): void {
    this.revisionTimer = window.setTimeout(async () => {
      if (!this.board.root.isConnected || await this.isSettled(before)) {
        this.stop();
      } else if (turn >= checks) {
        const minutes = Math.round((checks * REVISION_MS) / 60000);
        this.tell(`${minutes}분 안에 반영되지 않았습니다. 워커가 밀렸을 수 있으니 잠시 뒤 새로고침하세요.`, true);
        this.stop();
      } else {
        this.waitForRevision(before, checks, turn + 1);
      }
    }, REVISION_MS);
  }

  /** 자료가 바뀌었으면 다시 그린다. 바뀌었거나 물어보지 못해 더 기다릴 것이 없으면 true. */
  private async isSettled(before: string | number | null): Promise<boolean> {
    try {
      const data = await getData<Dashboard>(this.board.query.url);
      if ((data.sync.rev ?? null) === before) return false;
      this.board.show(data);
      this.tell('동기화가 반영되어 화면을 다시 읽었습니다.');
    } catch (error) {
      this.tell(reasonOf(error, '반영 확인 중 통신에 실패했습니다.'), true);
    }
    return true;
  }
}
