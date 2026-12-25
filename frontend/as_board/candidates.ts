/** 가까운 일정을 찾은 답의 모양. */
import type { AnswerBody } from './json-answer';

export interface Candidate {
  id: number | string;
  type?: string;
  date?: string;
  time?: string;
  customer_name?: string;
  manager?: string;
  address?: string;
  lat?: number | string | null;
  lng?: number | string | null;
  dist_km?: number | null;
  distance_km?: number | null;
  duration_min?: number | null;
  score_text?: string;
}

/** 줄 세운 갈래마다 서버가 따로 셈해 준 목록. */
export interface CandidateLists {
  distance: Candidate[];
  date: Candidate[];
  combined: Candidate[];
}

export interface NearbyAnswer extends AnswerBody {
  by_distance?: Candidate[];
  by_date?: Candidate[];
  by_combined?: Candidate[];
  ref_lat?: number | null;
  ref_lng?: number | null;
  search_radius_km?: number | null;
}

export const noCandidates = (): CandidateLists => ({ distance: [], date: [], combined: [] });

export const listsOf = (data: NearbyAnswer): CandidateLists => ({
  distance: data.by_distance || [], date: data.by_date || [], combined: data.by_combined || [],
});

export const hasCandidates = (lists: CandidateLists): boolean =>
  lists.distance.length > 0 || lists.date.length > 0 || lists.combined.length > 0;

/** 단추에 적힌 갈래의 목록. 모르는 갈래면 빈 목록이다. */
export const listFor = (lists: CandidateLists, sort: string | undefined): Candidate[] =>
  (lists as unknown as Record<string, Candidate[] | undefined>)[sort ?? ''] ?? [];

/** 갈래 단추 가운데 하나만 켠다. */
export function lightTab(tabs: Element, chosen: Element | null): void {
  tabs.querySelectorAll('.nav-link').forEach((tab) => tab.classList.remove('active'));
  chosen?.classList.add('active');
}
