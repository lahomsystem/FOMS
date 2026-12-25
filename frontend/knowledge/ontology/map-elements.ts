/** 유형 지도 자료를 그림 도구(Cytoscape)가 읽는 점과 선으로 바꾼다. */

import type { Display } from '../lib/types';
import { linkInfo, typeInfo } from '../shell/view';

export interface MapType {
  type: string;
  count?: number;
  /** 회사 지식 바깥(주문 따위)의 것이면 true. 눌러도 지식 목록이 열리지 않는다. */
  external?: boolean;
}

export interface MapGroup {
  key: string;
  label: string;
  types?: MapType[];
}

export interface TypeMap {
  groups?: MapGroup[];
  /** `pairs` 는 [시작 유형, 끝 유형]. */
  links?: { kind: string; pairs?: [string, string][] }[];
}

export interface MapElement {
  group: 'nodes' | 'edges';
  classes: string;
  data: Record<string, unknown> & { id: string };
}

/** 끝이 똑같은 시작 유형을 모은 것. */
interface EndSet {
  starts: string[];
  ends: string[];
}

interface MergedLink {
  source: string;
  target: string;
  kinds: string[];
}

/** 유형 목록을 줄인다 — 묶음을 통째로 덮으면 묶음 노드 id 하나('g:키'), 나머지는 유형 노드 id('t:유형'). */
function compressEnds(types: string[], groups: MapGroup[]): string[] {
  const wanted: Record<string, boolean> = {};
  types.forEach(function (t) { wanted[t] = true; });
  const out: string[] = [];
  (groups || []).forEach(function (g) {
    const members = (g.types || []).map(function (t) { return t.type; });
    const all = members.length > 1 && members.every(function (t) { return wanted[t]; });
    if (!all) return;
    out.push('g:' + g.key);
    members.forEach(function (t) { delete wanted[t]; });
  });
  types.forEach(function (t) { if (wanted[t]) out.push('t:' + t); });
  return out;
}

function uniq(list: string[]): string[] {
  const seen: Record<string, boolean> = {};
  return list.filter(function (x) { if (seen[x]) return false; seen[x] = true; return true; });
}

function groupElements(group: MapGroup, display: Display): MapElement[] {
  const types = (group.types || []).map((t): MapElement => {
    const info = typeInfo(display, t.type);
    return {
      group: 'nodes', classes: 'brain-map-type' + (t.external ? ' is-external' : '') + (t.count ? '' : ' is-empty'),
      data: { id: 't:' + t.type, parent: 'g:' + group.key, type: t.type, color: info.color, count: t.count || 0,
              label: t.external ? info.label : info.label + '\n' + (t.count || 0) + '개', external: !!t.external, kind: 'type' },
    };
  });
  return [{ group: 'nodes', data: { id: 'g:' + group.key, label: group.label, kind: 'group' }, classes: 'brain-map-group' }, ...types];
}

/** 끝이 똑같은 시작끼리 모은다. 그래야 묶음으로 줄여 그려도 실제로 없는 짝에 선이 생기지 않는다. */
function endSets(pairs: [string, string][]): EndSet[] {
  const sets = new Map<string, EndSet>();
  for (const start of uniq(pairs.map(([from]) => from))) {
    const ends = uniq(pairs.filter(([from]) => from === start).map(([, to]) => to));
    const id = ends.join('|');
    const set = sets.get(id) ?? { starts: [], ends };
    set.starts.push(start);
    sets.set(id, set);
  }
  return [...sets.values()];
}

/** 두 끝이 같은 연결은 종류가 달라도 선 하나로 합친다. */
function mergedLinks(map: TypeMap): MergedLink[] {
  const merged = new Map<string, MergedLink>();
  const add = (source: string, target: string, kind: string): void => {
    const key = source + '>' + target;
    const link = merged.get(key) ?? { source, target, kinds: [] };
    if (!link.kinds.includes(kind)) link.kinds.push(kind);
    merged.set(key, link);
  };
  for (const { kind, pairs = [] } of map.links || []) {
    for (const { starts, ends } of endSets(pairs)) {
      const targets = compressEnds(ends, map.groups || []);
      for (const source of compressEnds(starts, map.groups || [])) targets.forEach((target) => add(source, target, kind));
    }
  }
  return [...merged.values()];
}

export function mapElements(map: TypeMap | null, display: Display): MapElement[] {
  const links = map ? mergedLinks(map) : [];
  return [
    ...(map?.groups || []).flatMap((group) => groupElements(group, display)),
    ...links.map(({ source, target, kinds }): MapElement => ({
      group: 'edges', classes: 'brain-map-edge',
      data: { id: 'e:' + source + '>' + target, source, target, kinds, color: linkInfo(display, kinds[0] ?? '').color,
              label: kinds.map((kind) => linkInfo(display, kind).label).join(' · ') },
    })),
  ];
}

/** 유형 지도 그림 모양(Cytoscape stylesheet — 자료만). 글꼴은 화면 본문 글꼴을 받아 한글이 비지 않게. */
export function mapStyle(fontFamily: string) {
  const font = fontFamily || "'Malgun Gothic', 'Apple SD Gothic Neo', 'Noto Sans KR', sans-serif";
  return [
    { selector: 'node.brain-map-type', style: {
      shape: 'round-rectangle', width: 118, height: 48, 'background-color': 'data(color)', label: 'data(label)',
      color: '#ffffff', 'font-family': font, 'font-size': 13, 'font-weight': 600, 'text-wrap': 'wrap',
      'text-max-width': 110, 'text-valign': 'center', 'text-halign': 'center', 'line-height': 1.25 } },
    { selector: 'node.is-empty', style: { 'background-opacity': 0.55 } },
    { selector: 'node.is-external', style: { shape: 'cut-rectangle' } },
    { selector: 'node.brain-map-group', style: {
      shape: 'round-rectangle', 'background-color': '#f8fafc', 'border-color': '#cbd5e1', 'border-width': 1,
      label: 'data(label)', 'text-valign': 'top', 'text-halign': 'center', color: '#334155', 'font-family': font,
      'font-size': 14, 'font-weight': 700, padding: 16, 'text-margin-y': -4 } },
    { selector: 'edge', style: {
      width: 1.6, 'line-color': 'data(color)', 'target-arrow-color': 'data(color)', 'target-arrow-shape': 'triangle',
      'curve-style': 'bezier', 'arrow-scale': 0.9, opacity: 0.7, 'font-family': font } },
    { selector: 'edge:loop', style: {  // 제품 → 제품 같은 같은 유형 짝(필요 · 제외)
      'curve-style': 'unbundled-bezier', 'loop-direction': '0deg', 'loop-sweep': '-70deg',
      'control-point-step-size': 46 } },
    { selector: 'edge.is-lit', style: {
      label: 'data(label)', width: 3, opacity: 1, 'z-index': 10, 'font-size': 12, color: '#111827',
      'text-background-color': '#ffffff', 'text-background-opacity': 1, 'text-background-padding': 2 } },
    { selector: 'node.is-lit', style: { 'border-width': 3, 'border-color': '#111827' } },
    { selector: '.is-dim', style: { opacity: 0.2 } }
  ];
}
