/** 기기에 모아 두는 저장의 꼴과, 스크립트 셋이 window 를 거쳐 함께 쓰는 이름. */

/** 보내지 않기로 한 까닭. `conflict` 는 서버에 다른 내용이 있는 것, `refused` 는 서버가 받지 않은 것이다. */
export type NotSentState = 'conflict' | 'refused';

export interface NewWrite {
  url: string;
  method?: string;
  headers?: HeadersInit;
  body?: string | null;
  /** 같은 key 로 넣은 옛것은 새것으로 갈아 끼운다. */
  key?: string | null;
  /** 보냈지만 답을 받지 못한 앞 본문들. */
  earlier?: string[];
  /** 이 시각보다 먼저 넣은 것은 갈아 끼우지 않고 남긴다. */
  since?: number;
}

export interface SavedWrite extends Omit<NewWrite, 'headers'> {
  id: number;
  createdAt: number;
  /** 넣은 사람. 옛 화면이 넣은 것에는 없다. */
  subject?: string;
  headers?: Record<string, string>;
  state?: NotSentState;
  /** 저장하지 못했다고 직원에게 알렸는지. */
  told?: boolean;
}

/** 저장소를 한 번 열어 일을 시키고 결과를 받는다. */
export type InStore = <T>(mode: IDBTransactionMode, work: (store: IDBObjectStore) => IDBRequest<T> | void) => Promise<T>;

/** `fomsOfflineStore`. 주문 마법사의 옛 스크립트도 함께 쓴다. */
export interface DeviceStore {
  run: InStore;
  within: <T>(promise: Promise<T>, ms: number) => Promise<T>;
  keepOpen: () => Promise<void>;
  subject: () => string;
  plainHeaders: (headers?: HeadersInit) => Record<string, string>;
  notify: (failed: boolean) => void;
  all: () => Promise<SavedWrite[]>;
  remove: (id: number) => Promise<unknown>;
  mark: (id: number, changes: Partial<SavedWrite>) => Promise<unknown>;
  newest: (key: string) => Promise<SavedWrite | null>;
  isHeld: (key?: string | null) => Promise<boolean>;
  /** 새로 넣은 뒤 부른다. 보내는 쪽이 채운다. */
  onAdded?: () => void;
}

/**
 * window 에 있는 이름들. 주문 마법사가 옛 스크립트를 한 번 더 실으면 함수가 옛것으로 갈린다.
 * 그때도 서로 짝이 맞는 것을 쓰도록 `ask` 로 찾지 않고 부를 때마다 여기서 읽는다.
 */
export const page = window as Window & {
  FOMS_OFFLINE_SW_ENABLED?: boolean;
  FOMS_MUTATION_TIMEOUT_MS?: number;
  __FOMS_WRITE_BOUND?: boolean;
  __FOMS_SYNC_BOUND?: boolean;
  __FOMS_OFFLINE_QUEUE_BOUND?: boolean;
  __fomsSwRegistrationPromise?: Promise<ServiceWorkerRegistration | null> | null;
  fomsOfflineStore?: DeviceStore;
  fomsOfflineEnabled?: () => boolean;
  fomsOfflineEnqueueRequest?: (url: string, options: Partial<NewWrite>) => Promise<number>;
  fomsOfflineHold?: (key: string) => void;
  fomsShowToast?: (text: string) => void;
};
