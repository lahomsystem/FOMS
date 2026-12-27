// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 도면 마법사 그림 조각 — part-pair. */

const VIEWS = ['정면', '입체'];
const DOORIN = ['정면·내부', '정면·도어', '입체·내부', '입체·도어'];
const UNSURE = '미분류';
const MIN_GAP = 0.05;
const MAX_SIDE = 1600; // 큰 그림은 줄여서 센다(두 장을 같은 식으로 세므로 순서는 거의 그대로)

export function isKitchen(text) {
  const t = String(text || '');
  if (/냉장고/.test(t)) { return false; }
  return /부엌|주방|싱크|아일랜드|하부장|상부장|홈카페|홈바/.test(t);
}

function viewOf(label) {
  const v = String(label || '').split('·')[0];
  return VIEWS.indexOf(v) >= 0 && DOORIN.indexOf(label) >= 0 ? v : null;
}

/** 모델 짐작 그대로의 이름표(확신이 문턱 아래면 미분류). */
function baseLabel(it, threshold) {
  return (typeof it.conf === 'number' && it.conf >= threshold) ? it.ai : UNSURE;
}

export function pairLabels(items, threshold) {
  const th = typeof threshold === 'number' ? threshold : 0.5;
  const groups = {};
  const out = (items || []).map(function (it) {
    const view = viewOf(it.ai);
    if (!view) { return { id: it.id, label: it.label }; }
    (groups[view] = groups[view] || []).push(it);
    return { id: it.id, label: baseLabel(it, th) };
  });
  const byId = {};
  out.forEach(function (o) { byId[o.id] = o; });
  Object.keys(groups).forEach(function (view) {
    const g = groups[view];
    if (g.length !== 2 || typeof g[0].hatch !== 'number' || typeof g[1].hatch !== 'number') { return; }
    if (Math.abs(g[0].hatch - g[1].hatch) < MIN_GAP) { return; }
    const hi = g[0].hatch > g[1].hatch ? g[0] : g[1];
    const lo = hi === g[0] ? g[1] : g[0];
    byId[hi.id].label = view + '·내부';
    byId[lo.id].label = view + '·도어';
  });
  return out;
}

/** 짝 규칙이 정한 이름인가 — AI 이름표인데 모델 짐작 그대로(확신이 문턱 아래면 미분류)와 다르다. */
export function pairChanged(part, threshold) {
  if (!part || part.src !== 'ai' || !viewOf(part.ai)) { return false; }
  return part.label !== baseLabel(part, typeof threshold === 'number' ? threshold : 0.5);
}

/** 짝이 풀려 규칙이 붙였던 이름이 모델 짐작으로 되돌아간 그림이 있으면 안내 글, 없으면 ''.
    items = pairLabels 에 넣은 것(label = 바꾸기 전 이름), next = pairLabels 결과. */
export function releaseNote(items, next, threshold) {
  const th = typeof threshold === 'number' ? threshold : 0.5;
  let after = {}, counts = {}, hit = null;
  (next || []).forEach(function (n) { after[n.id] = n.label; });
  (items || []).forEach(function (it) {
    const v = viewOf(it.ai);
    if (v) { counts[v] = (counts[v] || 0) + 1; }
  });
  (items || []).some(function (it) {
    const v = viewOf(it.ai), base = baseLabel(it, th);
    if (v && it.label !== base && after[it.id] === base) { hit = v; }
    return !!hit;
  });
  if (!hit) { return ''; }
  const n = counts[hit];
  if (n >= 3) {
    return '주방 ' + (hit === '정면' ? '앞모습' : '입체 그림') + '이 ' + (n === 3 ? '세 장' : n + '장') +
      '이 되어 짝 규칙을 풀었어요 — 종류를 확인해 주세요';
  }
  return '주방 짝이 맞지 않아 짝 규칙을 풀었어요 — 종류를 확인해 주세요';
}

export function hatchFromPixels(rgba, w, h) {
  let ink = 0, mid = 0, n = w * h;
  for (let i = 0; i < n; i++) {
    const k = i * 4;
    const g = (rgba[k] * 299 + rgba[k + 1] * 587 + rgba[k + 2] * 114) / 1000;
    if (g < 230) { ink += 1; }
    if (g >= 150 && g <= 215) { mid += 1; }
  }
  return mid / Math.max(1, ink);
}

/** 불러온 그림(같은 출처) → 빗금 세기. 흰 바탕에 그려 투명 부분은 흰색으로 센다. 실패하면 null. */
export function hatchFromImage(img) {
  try {
    const nw = img.naturalWidth || img.width, nh = img.naturalHeight || img.height;
    if (!nw || !nh) { return null; }
    const sc = Math.min(1, MAX_SIDE / Math.max(nw, nh));
    const w = Math.max(1, Math.round(nw * sc)), h = Math.max(1, Math.round(nh * sc));
    const canvas = document.createElement('canvas');
    canvas.width = w; canvas.height = h;
    const ctx = canvas.getContext('2d', { willReadFrequently: true });
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(0, 0, w, h);
    ctx.drawImage(img, 0, 0, w, h);
    return Math.round(hatchFromPixels(ctx.getImageData(0, 0, w, h).data, w, h) * 1000) / 1000;
  } catch (e) {
    return null;
  }
}
