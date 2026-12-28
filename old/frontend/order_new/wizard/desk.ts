/** 켜져 있는 마법사 하나가 들고 있는 것. 화면을 새로 그리면 새로 만든다. */
import { setStep } from './steps';
import type { SaveDraft, SavedPayload } from './types';

/** 서버나 이 기기에 남아 있던 초안. `kept` 는 이 기기에만 있어 아직 서버에 없는 것이다. */
export interface RemoteDraft {
  payload?: SavedPayload | null;
  updated_at?: string | null;
  kept?: unknown;
}

export interface SubmitResult {
  data?: { success?: boolean; error?: string } | null;
}

/** 초안을 저장하고 등록하는 것 가운데 마법사가 쓰는 것. */
export interface DraftClient {
  updatedAt: string | null;
  bindAutosave: () => void;
  scheduleSave: () => void;
  flush: () => Promise<boolean>;
  load: () => Promise<RemoteDraft | null>;
  markBaseline: () => void;
  applyRemote: (remote: RemoteDraft) => void;
  submitOrder: () => Promise<SubmitResult>;
}

export interface Desk {
  root: HTMLElement;
  draftKey: string;
  /** 지금 보고 있는 단계. */
  step: number;
  client: DraftClient;
  save: SaveDraft;
}

export function moveTo(desk: Desk, step: number): void {
  desk.step = step;
  setStep(desk.root, step);
}
