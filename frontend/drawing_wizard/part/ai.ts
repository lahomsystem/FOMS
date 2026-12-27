/**
 * 브라우저 안에서 도는 AI 로 그림 종류를 알아본다.
 * 실행기와 모델은 처음 쓸 때 바깥에서 받아 이 브라우저에 담아 둔다.
 */
import type { PartLabel } from '../core/types';
import { sizeOf, type Picture } from './pixels';

/** 실행기가 주고받는 숫자 묶음. */
interface Tensor { data: Float32Array; dims: number[] }
type Tensors = Record<string, Tensor>;

interface Session { inputNames: string[]; run(feeds: Tensors): Promise<Tensors> }

/** 바깥에서 받은 실행기가 만드는 전역 `ort` 가운데 여기서 쓰는 것. */
interface Runtime {
  env: { wasm: { wasmPaths: string; numThreads: number } };
  InferenceSession: { create(model: ArrayBuffer, options: { executionProviders: string[] }): Promise<Session> };
  Tensor: new (type: 'float32', data: Float32Array, dims: number[]) => Tensor;
}

/** 종류를 가리는 분류기. 종류마다 가중치 한 줄(`W`)과 더하는 값(`b`)이 있다. */
interface Head { labels: PartLabel[]; W: number[][]; b: number[]; threshold?: number; version?: string }

interface Ready { ort: Runtime; sess: Session; head: Head }

type Group = 'big' | 'detail' | 'plan' | 'photo' | 'none';

/** 그림이 들어갈 칸 짐작. */
export interface FamilyGuess { fam: 'front' | 'iso' | Exclude<Group, 'big'>; conf: number }

/** 그림 한 장을 알아본 결과. */
export interface PartGuess {
  /** 확신이 모자라면 '미분류' 다. */
  label: PartLabel;
  /** 확신과 상관없이 모델이 고른 종류. */
  ai: PartLabel;
  conf: number;
  /** 분류기의 판 이름. */
  head: string;
  fam: FamilyGuess['fam'];
  famConf: number;
  /** 그림의 특징. 시트에는 저장하지 않고 그림 종류 기억만 쓴다. */
  feat: Float32Array;
  /** 특징의 판 이름. */
  fv: string;
}

const page: Window & { ort?: Runtime } = window;

const ORT_VERSION = '1.30.0';
const ORT_DIR = 'https://cdn.jsdelivr.net/npm/onnxruntime-web@' + ORT_VERSION + '/dist/';
const ORT_SRC = ORT_DIR + 'ort.wasm.min.js';
// 모델이 바뀌면 분류기와 맞지 않으므로 판을 못박아 둔다.
const MODEL_URL = 'https://huggingface.co/onnx-community/dinov2-small/resolve/' +
  '8b1f705a3a7f6f062f6bdd21986c1583d3ef105d/onnx/model_quantized.onnx';
const CACHE_NAME = 'foms-part-ai-v1';
// 모델이나 특징을 뽑는 법이 바뀌면 올린다. 그림 종류 기억이 판이 다른 특징을 섞지 않는다.
export const FEAT_VERSION = 'f1-dv2s-8b1f';
const SIZE = 224;
const MEAN = [0.485, 0.456, 0.406];
const STD = [0.229, 0.224, 0.225];
export const LABELS: PartLabel[] = ['정면·내부', '정면·도어', '입체·내부', '입체·도어', '평면·상판', '서랍 단면', '부품 상세', '사진', '그림 아님'];
export const UNSURE: PartLabel = '미분류';
/** 숫자키 1~9 는 `LABELS` 차례, 0 은 미분류다. */
export const KEY_LABELS: PartLabel[] = LABELS.concat([UNSURE]);

let readyPromise: Promise<Ready> | null = null;
let warned = false;
let surePoint = 0.5; // 분류기를 받으면 거기 적힌 값으로 바꾼다

/** 확신이 이 값에 못 미치면 '미분류' 로 둔다. */
export function threshold(): number { return surePoint; }

/** 분류기 주소. 파일이 바뀌면 주소도 바뀌게 서버가 화면에 적어 준다. */
function headUrl(): string {
  const from = document.querySelector('[data-head-url]');
  return (from && from.getAttribute('data-head-url')) || '/static/js/drawing/part-head.json';
}

function warnOnce(what: string, err: unknown): void {
  if (warned) { return; }
  warned = true;
  console.warn('[dws-part-ai] ' + what, err);
}

function loadScript(src: string): Promise<void> {
  if (page.ort && page.ort.InferenceSession) { return Promise.resolve(); }
  return new Promise(function (resolve, reject) {
    const s = document.createElement('script');
    s.src = src;
    s.async = true;
    s.crossOrigin = 'anonymous';
    s.onload = function () { resolve(); };
    s.onerror = function () { reject(new Error('ort load failed')); };
    document.head.appendChild(s);
  });
}

function fetchModel(): Promise<ArrayBuffer> {
  const useCache = typeof window.caches !== 'undefined';
  const fromNet = function () {
    return fetch(MODEL_URL, { mode: 'cors', credentials: 'omit' }).then(function (resp) {
      if (!resp.ok) { throw new Error('model ' + resp.status); }
      if (useCache) {
        const copy = resp.clone();
        window.caches.open(CACHE_NAME).then(function (c) { return c.put(MODEL_URL, copy); }).catch(function () { /* 담아 두지 못하면 다음에 다시 받는다 */ });
      }
      return resp.arrayBuffer();
    });
  };
  if (!useCache) { return fromNet(); }
  return window.caches.open(CACHE_NAME)
    .then(function (c) { return c.match(MODEL_URL); })
    .then(function (hit) { return hit ? hit.arrayBuffer() : fromNet(); })
    .catch(fromNet);
}

function fetchHead(): Promise<Head> {
  return fetch(headUrl(), { credentials: 'same-origin' }).then(function (resp) {
    if (!resp.ok) { throw new Error('head ' + resp.status); }
    return resp.json() as Promise<Partial<Head> | null>;
  }).then(function (h) {
    if (!h || !Array.isArray(h.labels) || !Array.isArray(h.W) || !Array.isArray(h.b)) { throw new Error('head shape'); }
    return h as Head;
  });
}

/** 모델 · 실행기 · 분류기를 한 번만 준비한다. 실패하면 다음에 부를 때 다시 해 본다. */
export function warm(): Promise<Ready> {
  if (readyPromise) { return readyPromise; }
  readyPromise = Promise.all([loadScript(ORT_SRC), fetchModel(), fetchHead()]).then(function (r) {
    const ort = page.ort!;
    ort.env.wasm.wasmPaths = ORT_DIR;
    ort.env.wasm.numThreads = 1;   // 이 화면에서는 브라우저가 여러 갈래로 돌리는 것을 막는다
    if (typeof r[2].threshold === 'number') { surePoint = r[2].threshold; }
    return ort.InferenceSession.create(r[1], { executionProviders: ['wasm'] }).then(function (sess) {
      return { ort: ort, sess: sess, head: r[2] };
    });
  }).catch(function (err) {
    readyPromise = null;
    throw err;
  });
  return readyPromise;
}

/** 흰 정사각형 가운데에 그림을 맞춰 넣고, 모델이 배운 대로 색마다 값을 고르게 맞춘다. */
function toTensor(ort: Runtime, img: Picture): Tensor {
  const { w: nw, h: nh } = sizeOf(img);
  if (!nw || !nh) { throw new Error('empty image'); }
  const canvas = document.createElement('canvas');
  canvas.width = SIZE; canvas.height = SIZE;
  const ctx = canvas.getContext('2d', { willReadFrequently: true })!;
  ctx.fillStyle = '#ffffff';
  ctx.fillRect(0, 0, SIZE, SIZE);
  ctx.imageSmoothingEnabled = true;
  ctx.imageSmoothingQuality = 'high';
  const sc = SIZE / Math.max(nw, nh);
  const dw = nw * sc, dh = nh * sc;
  ctx.drawImage(img, (SIZE - dw) / 2, (SIZE - dh) / 2, dw, dh);
  const px = ctx.getImageData(0, 0, SIZE, SIZE).data;
  const plane = SIZE * SIZE;
  const data = new Float32Array(3 * plane);
  for (let i = 0; i < plane; i++) {
    for (let c = 0; c < 3; c++) {
      data[c * plane + i] = (px[i * 4 + c]! / 255 - MEAN[c]!) / STD[c]!;
    }
  }
  return new ort.Tensor('float32', data, [1, 3, SIZE, SIZE]);
}

/** 모델이 내놓은 값에서 그림 전체를 나타내는 줄과 조각들의 평균을 이어 붙이고 길이를 1 로 맞춘다. */
function pool(out: Tensors): Float32Array {
  const t = out.last_hidden_state || out[Object.keys(out)[0]!]!;
  const dims = t.dims, tokens = dims[1]!, d = dims[2]!, v = t.data;
  const feat = new Float32Array(2 * d);
  for (let k = 0; k < d; k++) { feat[k] = v[k]!; }
  for (let j = 1; j < tokens; j++) {
    for (let m = 0; m < d; m++) { feat[d + m]! += v[j * d + m]!; }
  }
  let norm = 0;
  for (let n = 0; n < d; n++) { feat[d + n]! /= (tokens - 1); }
  for (let q = 0; q < feat.length; q++) { norm += feat[q]! * feat[q]!; }
  norm = Math.sqrt(norm) + 1e-9;
  for (let r = 0; r < feat.length; r++) { feat[r]! /= norm; }
  return feat;
}

/** 종류마다 점수를 매겨 확률로 바꾸고 가장 큰 것을 고른다. */
function predict(head: Head, feat: Float32Array): { label: PartLabel; conf: number; probs: number[] } {
  let best = -1, bestP = -Infinity, logits: number[] = [], maxL = -Infinity;
  for (let c = 0; c < head.labels.length; c++) {
    let w = head.W[c]!, s = head.b[c]!;
    for (let i = 0; i < feat.length; i++) { s += w[i]! * feat[i]!; }
    logits.push(s);
    if (s > maxL) { maxL = s; }
  }
  let sum = 0;
  const exps = logits.map(function (l) { const e = Math.exp(l - maxL); sum += e; return e; });
  exps.forEach(function (e, idx) { if (e > bestP) { bestP = e; best = idx; } });
  return { label: head.labels[best]!, conf: bestP / sum, probs: exps.map(function (e) { return e / sum; }) };
}

const GROUP: { [label in PartLabel]?: Group } = { '정면·내부': 'big', '정면·도어': 'big', '입체·내부': 'big', '입체·도어': 'big', '서랍 단면': 'detail', '부품 상세': 'detail',
  '평면·상판': 'plan', '탑뷰': 'plan', '사이드뷰': 'big', '사진': 'photo', '그림 아님': 'none' };

/** 칸 짐작 — 묶음 확률 합이 가장 큰 묶음과 그 합. 큰 그림 묶음은 정면 · 입체 중 큰 쪽으로 돌려준다. */
export function family(labels: PartLabel[], probs: number[]): FamilyGuess {
  let sum: Record<Group, number> = { big: 0, detail: 0, plan: 0, photo: 0, none: 0 }, front = 0, iso = 0, best = 'none' as Group;
  labels.forEach(function (l, i) {
    const p = probs[i] || 0, k = GROUP[l] || 'none';
    sum[k] += p;
    if (/^정면/.test(l)) { front += p; } else if (/^입체/.test(l)) { iso += p; }
  });
  (Object.keys(sum) as Group[]).forEach(function (k) { if (sum[k] > sum[best]) { best = k; } });
  return { fam: best === 'big' ? (front >= iso ? 'front' : 'iso') : best, conf: Math.round(sum[best] * 1000) / 1000 };
}

/** 모델이 이 브라우저에 이미 있나. 진행 칩이 '모델 받는 중' 을 띄울지 고른다. */
export function cached(): Promise<boolean> {
  if (typeof window.caches === 'undefined') { return Promise.resolve(false); }
  return window.caches.open(CACHE_NAME)
    .then(function (c) { return c.match(MODEL_URL); })
    .then(function (hit) { return !!hit; }, function () { return false; });
}

/* 실행기는 도는 동안 화면을 붙잡는다. 여러 장을 쉬지 않고 돌리면 진행 칩도 못 그리고 화면이 굳으므로,
   앞 장이 끝나고 화면이 한 번 그려진 뒤에 다음 장을 돌린다. */
let turn: Promise<PartGuess | void | null> = Promise.resolve();

/** 다음 그림 틀이 그려진 뒤로 미룬다. 창이 가려져 있으면 바로(그릴 화면이 없다), 그림 틀이 안 오면 0.12초 뒤. */
function breathe(): Promise<void> {
  return new Promise(function (resolve) {
    if (document.hidden || typeof window.requestAnimationFrame !== 'function') { resolve(); return; }
    let done = false;
    const go = function () { if (!done) { done = true; setTimeout(resolve, 0); } };
    window.requestAnimationFrame(go);
    setTimeout(go, 120);
  });
}

/** 불러온 <img>(같은 출처) 한 장의 종류. 실패하면 null. 앞서 맡긴 그림이 다 끝난 뒤 차례로 돈다. */
export function classify(img: Picture): Promise<PartGuess | null> {
  // 모델 준비는 함께 맡긴 그림들이 같이 기다린다 — 실패하면 같이 null(장마다 다시 받으려 하지 않고, 다음에 올린 그림 때 다시)
  const ready = warm();
  ready.catch(function () { /* 아래 차례에서 받는다 */ });
  const job: Promise<PartGuess | null> = turn.then(function () { return ready; }).then(function (ctx) {
    return breathe().then(function () {
      const feeds: Tensors = {};
      feeds[ctx.sess.inputNames[0]!] = toTensor(ctx.ort, img);
      return ctx.sess.run(feeds);
    }).then(function (out) {
      const feat = pool(out);
      const p = predict(ctx.head, feat);
      const th = typeof ctx.head.threshold === 'number' ? ctx.head.threshold : 0.5;
      const conf = Math.round(p.conf * 1000) / 1000, fam = family(ctx.head.labels, p.probs);
      return { label: conf >= th ? p.label : UNSURE, ai: p.label, conf: conf, head: String(ctx.head.version || 'h0'),
        fam: fam.fam, famConf: fam.conf, feat: feat, fv: FEAT_VERSION };
    });
  }).catch(function (err) {
    warnOnce('분류를 건너뜁니다(손으로 고르세요)', err);
    return null;
  });
  turn = job;   // 실패해도 null 로 끝나므로 다음 장이 막히지 않는다
  return job;
}
