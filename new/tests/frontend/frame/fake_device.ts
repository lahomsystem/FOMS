/** 시험용 기기 저장소(IndexedDB)와 브라우저 잠금(Web Locks). 옛 코드와 새 코드가 쓰는 만큼만 흉내 낸다. */
import { nextTurn } from '../support/turn';

type Row = Record<string, any>;
interface Ask { result?: unknown; error?: unknown; onsuccess?: ((event: { target: Ask }) => void) | null }

/** 브라우저처럼 받은 것을 베껴 둔다. 넘겨준 뒤 고친 것이 저장소에 스며들지 않는다. */
const copy = <T>(value: T): T => JSON.parse(JSON.stringify(value)) as T;

export class FakeDevice {
  /** 저장소를 연 이름 · 판 · 칸. */
  readonly opened = new Set<string>();
  rows = new Map<number, Row>();
  openCount = 0;
  /** 켜면 저장소를 열지 못한다. */
  broken = false;
  /** 켜면 저장소가 끝내 답하지 않는다. */
  silent = false;
  private made = false;
  private readonly databases: Row[] = [];
  private nextId = 1;
  private busy: Promise<unknown> = Promise.resolve();

  all(): Row[] {
    return copy([...this.rows.keys()].sort((a, b) => a - b).map((id) => this.rows.get(id) as Row));
  }

  put(row: Row): number {
    const id = Number(row.id ?? this.nextId);
    this.nextId = Math.max(this.nextId, id + 1);
    this.rows.set(id, copy({ ...row, id }));
    return id;
  }

  open(name: string, version: number): Row {
    const request: Row = {};
    if (this.silent) return request;
    this.openCount += 1;
    queueMicrotask(() => {
      if (this.broken) {
        request.error = new Error('cannot open');
        request.onerror?.();
        return;
      }
      request.result = this.database(name, version);
      if (!this.made) request.onupgradeneeded?.();
      this.made = true;
      request.onsuccess?.();
    });
    return request;
  }

  /** 브라우저가 연 저장소를 모두 끊은 것처럼 만든다. */
  closeAll(): void {
    this.databases.forEach((database) => database.close());
  }

  /** 열려 있는 저장소에 신호를 보낸다. */
  tell(signal: string): void {
    this.databases.forEach((database) => database[signal]?.());
  }

  private database(name: string, version: number): Row {
    let closed = false;
    const database: Row = {
      objectStoreNames: { contains: () => this.made },
      createObjectStore: (store: string, options: unknown) => this.opened.add(JSON.stringify([name, version, store, options])),
      close: () => { closed = true; },
      transaction: (_store: string, mode: string) => {
        if (closed) throw new Error('closed');
        return this.transaction(mode);
      },
    };
    this.databases.push(database);
    return database;
  }

  /** 앞 일이 다 끝난 뒤에 다음 일을 한다. */
  private transaction(mode: string): Row {
    const waiting: (() => void)[] = [];
    const ask = (work: () => unknown): Ask => {
      const request: Ask = {};
      waiting.push(() => {
        request.result = work();
        request.onsuccess?.({ target: request });
      });
      return request;
    };
    const write = (work: () => unknown): Ask => {
      if (mode !== 'readwrite') throw new Error('read only');
      return ask(work);
    };
    const transaction: Row = {
      objectStore: () => ({
        add: (row: Row) => write(() => this.put(row)),
        put: (row: Row) => write(() => this.put(row)),
        delete: (id: number) => write(() => { this.rows.delete(id); }),
        get: (id: number) => ask(() => (this.rows.has(id) ? copy(this.rows.get(id)) : undefined)),
        getAll: () => ask(() => this.all()),
        openCursor: () => this.cursor(waiting),
      }),
    };
    this.busy = this.busy.then(async () => {
      // 브라우저도 지금 하던 일을 마친 뒤에 시작한다. 그사이 맡긴 요청까지 한 묶음이다.
      await nextTurn();
      for (let next = waiting.shift(); next; next = waiting.shift()) {
        next();
        await Promise.resolve();
      }
      transaction.oncomplete?.();
    });
    return transaction;
  }

  private cursor(waiting: (() => void)[]): Ask {
    const ids = [...this.rows.keys()].sort((a, b) => a - b);
    const request: Ask = {};
    let at = 0;
    const step = (): void => {
      // 시작한 뒤 넣은 것도 훑는다.
      const id = [...new Set([...ids, ...this.rows.keys()])].sort((a, b) => a - b)[at];
      request.result = id === undefined ? null : {
        value: copy(this.rows.get(id) ?? {}),
        delete: () => { waiting.push(() => { this.rows.delete(id); }); },
        continue: () => { at += 1; waiting.push(step); },
      };
      request.onsuccess?.({ target: request });
    };
    waiting.push(step);
    return request;
  }
}

interface Held { name: string; mode: string }
interface Waiting extends Held { start: () => void }

export class FakeLocks {
  held: Held[] = [];
  private line: Waiting[] = [];

  request(name: string, options: { mode?: string; ifAvailable?: boolean }, work: (lock: unknown) => unknown): Promise<unknown> {
    const lock = { name, mode: options.mode ?? 'exclusive' };
    if (options.ifAvailable && !this.isFree(lock)) return Promise.resolve().then(() => work(null));
    return new Promise((resolve, reject) => {
      const start = (): void => {
        this.held.push(lock);
        Promise.resolve().then(() => work(lock)).then(resolve, reject).finally(() => {
          this.held = this.held.filter((other) => other !== lock);
          this.startNext();
        });
      };
      this.line.push({ ...lock, start });
      this.startNext();
    });
  }

  query(): Promise<{ held: Held[] }> {
    return Promise.resolve({ held: [...this.held] });
  }

  private isFree({ name, mode }: Held): boolean {
    return this.held.every((other) => other.name !== name || (other.mode === 'shared' && mode === 'shared'));
  }

  private startNext(): void {
    const next = this.line.find((waiting) => this.isFree(waiting));
    if (!next) return;
    this.line.splice(this.line.indexOf(next), 1);
    next.start();
    this.startNext();
  }
}
