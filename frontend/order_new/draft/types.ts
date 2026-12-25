/** 초안 저장 스크립트가 함께 쓰는 형. */
import type { SubmitReply } from '../send/server';
import type { DraftPayload, SavedPayload } from '../wizard/types';

/** 서버에 있는 초안이나 이 기기에 남은 사본. kept 는 기기 사본이라는 표시다. */
export interface RemoteDraft {
  payload?: SavedPayload;
  updated_at?: string | null;
  kept?: boolean;
}

/** 마법사가 초안 손잡이를 만들 때 넘기는 것. */
export interface DraftClientOptions {
  getPayload: () => DraftPayload;
  getStep: () => number;
  onConflict?: (current: RemoteDraft | undefined) => void;
  onRecovered?: (remote: RemoteDraft) => void;
}

/** 저장 요청의 답 가운데 여기서 읽는 칸. */
export interface SaveReply {
  success?: boolean;
  updated_at?: string;
  saved?: boolean;
  current?: RemoteDraft;
}

export type Answer =
  | { kind: 'saved' | 'conflict'; data: SaveReply }
  | { kind: 'loggedOut' | 'trouble' | 'refused' | 'offline' };

export interface FlushOptions {
  quiet?: boolean;
  keepalive?: boolean;
}

export interface SubmitResult {
  status: number;
  data: SubmitReply | null;
}

/** 기기에 남겨 둔 사본 한 건 가운데 여기서 읽는 칸. */
export interface KeptCopy {
  body: string;
  state?: string;
  createdAt: number;
  headers: Record<string, string>;
  earlier?: string[];
}
