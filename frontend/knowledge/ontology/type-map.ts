/**
 * 유형 지도를 그린다. 그림 라이브러리는 지도를 처음 열 때 읽는다.
 *
 * 목록의 줄에 마우스를 올리면 그림에서 그 유형과 이어진 선을 밝히고, 그림의 유형을 누르면 그 유형의 목록 열기를 알린다.
 */

import type { Display } from '../lib/types';
import { getJson, setStatus } from '../shell/dom';
import { mapElements, mapStyle } from './map-elements';
import type { TypeMap } from './map-elements';

/** 지도를 여는 화면이 넘겨주는 것. */
export interface MapContext {
  root: HTMLElement;
  display: Display;
  urls: { typeMap: string; cytoscape: string; dagre: string };
  fire: (name: string, detail?: object) => void;
}

/** 그림 라이브러리에서 쓰는 것만 적은 모양. */
interface CySet {
  removeClass(name: string): CySet;
  addClass(name: string): CySet;
  union(other: CySet): CySet;
  difference(other: CySet): CySet;
  ancestors(): CySet;
  connectedNodes(): CySet;
  connectedEdges(): CySet;
  parent(): CySet;
  empty(): boolean;
  data(): { external?: boolean; label: string; type: string };
  data(key: string): unknown;
  filter(keep: (node: CySet) => boolean): { length: number };
}

interface Cy {
  elements(): CySet;
  getElementById(id: string): CySet;
  nodes(selector: string): CySet;
  on(events: string, selector: string, handler: (event: { target: CySet }) => void): void;
  resize(): void;
  fit(elements: undefined, padding: number): void;
}

interface Library {
  (options: object): Cy;
  use(plugin: unknown): void;
}

interface MapState {
  ctx: MapContext;
  canvas: Element;
  status: Element | null;
  cy: Cy | null;
  started: boolean;
}

let dagreUsed = false;

/** 라이브러리 둘을 한 번만 읽어 dagre 배치를 등록한다. */
async function loadLibraries(ctx: MapContext): Promise<Library> {
  const mods = await Promise.all([import(/* @vite-ignore */ ctx.urls.cytoscape), import(/* @vite-ignore */ ctx.urls.dagre)]) as
    { default: unknown }[];
  const cytoscape = mods[0]!.default as Library;
  const dagre = mods[1]!.default;
  if (typeof cytoscape !== 'function' || typeof dagre !== 'function') throw new Error('library shape');
  if (!dagreUsed) {
    cytoscape.use(dagre);
    dagreUsed = true;
  }
  return cytoscape;
}

function listRow(root: HTMLElement, type: string): Element | null {
  return root.querySelector('[data-brain-map-type="' + type + '"]');
}

/** 한 유형과 그 선을 밝히고 나머지를 흐리게(이름표는 밝힌 선에만). */
function light(st: MapState, type: string | null): void {
  const cy = st.cy;
  if (!cy) return;
  cy.elements().removeClass('is-lit is-dim');
  st.ctx.root.querySelectorAll('.brain-map__type.is-lit').forEach(function (row) { row.classList.remove('is-lit'); });
  if (!type) return;
  const node = cy.getElementById('t:' + type);
  if (node.empty()) return;
  const parent = node.parent();
  const edges = node.connectedEdges().union(parent.connectedEdges());
  const keep = node.union(edges).union(edges.connectedNodes()).union(parent);
  cy.elements().difference(keep).difference(keep.ancestors()).addClass('is-dim');
  node.addClass('is-lit');
  edges.addClass('is-lit');
  const row = listRow(st.ctx.root, type);
  if (row) row.classList.add('is-lit');
}

function bindCanvas(st: MapState, cy: Cy): void {
  cy.on('tap', 'node.brain-map-type', function (event) {
    const data = event.target.data();
    if (data.external) {
      setStatus(st.status, "값은 '" + data.label + "'에 있습니다. 여기서는 위치만 보여 줍니다.");
      return;
    }
    st.ctx.fire('brain:open-table', { type: data.type });
  });
  cy.on('mouseover', 'node.brain-map-type', function (event) { light(st, event.target.data('type') as string); });
  cy.on('mouseout', 'node.brain-map-type', function () { light(st, null); });
  cy.on('mouseover', 'edge', function (event) { event.target.addClass('is-lit'); });
  cy.on('mouseout', 'edge', function (event) { event.target.removeClass('is-lit'); });
}

function bindList(st: MapState): void {
  st.ctx.root.querySelectorAll('[data-brain-map-type]').forEach(function (row) {
    const type = row.getAttribute('data-brain-map-type');
    row.addEventListener('mouseenter', function () { light(st, type); });
    row.addEventListener('mouseleave', function () { light(st, null); });
    row.addEventListener('focusin', function () { light(st, type); });
    row.addEventListener('focusout', function () { light(st, null); });
  });
}

function drawCanvas(st: MapState, cytoscape: Library, map: TypeMap, display: Display): Cy {
  const font = window.getComputedStyle(document.body).fontFamily;
  return cytoscape({
    container: st.canvas,
    elements: mapElements(map, display),
    style: mapStyle(font),
    layout: { name: 'dagre', rankDir: 'TB', nodeSep: 18, rankSep: 70, edgeSep: 8, padding: 16, fit: true },
    minZoom: 0.3, maxZoom: 3, boxSelectionEnabled: false, autoungrabify: true
  });
}

async function draw(st: MapState): Promise<void> {
  setStatus(st.status, '그림을 그리는 중입니다…');
  let results;
  try {
    results = await Promise.all([loadLibraries(st.ctx), getJson<TypeMap & { display?: Display }>(st.ctx.urls.typeMap)]);
  } catch {
    st.started = false;  // 다음에 탭을 열 때 다시 해 본다
    setStatus(st.status, '그림을 그리지 못했습니다. 아래 목록을 봐 주세요.', 'error');
    return;
  }
  const cytoscape = results[0];
  const res = results[1];
  if (!res.ok) {
    st.started = false;
    setStatus(st.status, res.error + ' 아래 목록을 봐 주세요.', 'error');
    return;
  }
  const cy = drawCanvas(st, cytoscape, res.data, res.data.display || st.ctx.display);
  st.cy = cy;
  bindCanvas(st, cy);
  // 지식 유형만 센다 — 묶음 마디(.brain-map-group)와 원본이 바깥에 있는 마디(.is-external)는 빼서 표 · 칩의 수와 같게
  const kinds = cy.nodes('.brain-map-type').filter(function (node) { return !node.data('external'); }).length;
  setStatus(st.status, '지식 유형 ' + kinds + '가지입니다. 마우스를 올리면 연결 이름이 보입니다.');
}

/** 목록의 밝히기를 묶고, 지도 탭이 열리면('brain:tab') 그린다. 그림 자리가 없으면 아무것도 하지 않는다. */
export function startTypeMap(ctx: MapContext): void {
  const canvas = ctx.root.querySelector('[data-brain-map-canvas]');
  if (!canvas) return;
  const st: MapState = { ctx: ctx, canvas: canvas, status: ctx.root.querySelector('[data-brain-map-status]'),
                         cy: null, started: false };
  bindList(st);
  ctx.root.addEventListener('brain:tab', function (event) {
    if ((event as CustomEvent<{ tab?: string }>).detail.tab !== 'map') return;
    if (st.cy) { st.cy.resize(); st.cy.fit(undefined, 16); return; }
    if (st.started) return;
    st.started = true;
    draw(st);
  });
}
