// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 끌거나 크기를 바꾼 노드의 값을 그림에 적기. */
import { markDirty } from './backup';
import { findObj } from './history';
import { positionMiniToolbar } from './mini-toolbar';
import { normalizeRotation } from './rules';
import { konvaLayer } from './stage';

// 텍스트가 리사이즈 핸들로 폭 조정되었는지 표시(scaleX≠1 감지). commitNode 텍스트 브랜치가
// 소비해 auto→fixed 전환 여부를 결정한다(이동/회전만이면 auto 유지). 회전은 scaleX=1 유지.
let _textResizedByHandle = false;

/** 변형 중 scale → 실제 치수로 정규화(폰트/선굵기 왜곡 방지). */
export function applyLiveTransform(node) {
  const t = node.getAttr('annoType');
  if (t === 'text') {
    if (node.getClassName() === 'Group') { return; }   // 런 텍스트: 회전만(리사이즈 앵커 비활성)
    if (Math.abs(node.scaleX() - 1) > 1e-3) { _textResizedByHandle = true; }   // 폭 조정 감지
    node.width(Math.max(30, node.width() * node.scaleX()));
    node.scaleX(1); node.scaleY(1);
  } else if (t === 'ellipse') {
    node.radiusX(Math.max(4, node.radiusX() * node.scaleX()));
    node.radiusY(Math.max(4, node.radiusY() * node.scaleY()));
    node.scaleX(1); node.scaleY(1);
  } else if (t === 'rect' || t === 'image') {
    node.width(Math.max(8, node.width() * node.scaleX()));
    node.height(Math.max(8, node.height() * node.scaleY()));
    node.scaleX(1); node.scaleY(1);
  }
  /* arrow/line: scale/회전은 commit 시 절대 points로 baking */
}

/** 노드 → state 객체 역직렬화(드래그/변형 확정 시). */
export function commitNode(node) {
  const o = findObj(node.getAttr('objId'));
  if (!o) { return; }
  // 그룹 변형은 노드에 residual scale 를 남긴다(단일 경로는 transform 중 이미 folding됨=no-op).
  // 치수 읽기 전에 scale 을 실제 width/height/radius 로 baking 한다.
  applyLiveTransform(node);
  const t = node.getAttr('annoType');
  if (t === 'text') {
    o.x = Math.round(node.x()); o.y = Math.round(node.y());
    o.rotation = normalizeRotation(node.rotation());
    const resizedByHandle = _textResizedByHandle;
    _textResizedByHandle = false;   // 소비(이동/회전/드래그 재사용 방지)
    if (node.getClassName() === 'Group') {
      // 런 텍스트: 렌더 결과 폭(richWidth) 저장(항상 hug, autoWidth 무관).
      o.w = Math.round(node.getAttr('richWidth') || o.w || 220);
    } else if (resizedByHandle) {
      // 리사이즈 핸들로 폭 지정 = fixed 전환(지정 폭 word-wrap, 높이 자동).
      o.autoWidth = false;
      o.w = Math.round(node.width());
      o.h = Math.round(node.height());
    } else {
      // 이동/회전만 = auto 유지(자연폭 동기).
      o.w = Math.round(node.width());
    }
  } else if (t === 'image' || t === 'rect') {
    o.x = Math.round(node.x()); o.y = Math.round(node.y());
    o.w = Math.round(node.width()); o.h = Math.round(node.height());
    o.rotation = normalizeRotation(node.rotation());
  } else if (t === 'ellipse') {
    const rx = node.radiusX(), ry = node.radiusY();
    o.x = Math.round(node.x() - rx); o.y = Math.round(node.y() - ry);
    o.w = Math.round(rx * 2); o.h = Math.round(ry * 2);
    o.rotation = normalizeRotation(node.rotation());
  } else if (t === 'arrow' || t === 'line') {
    const tr = node.getAbsoluteTransform();
    const p = node.points();
    const a = tr.point({ x: p[0], y: p[1] });
    const b = tr.point({ x: p[2], y: p[3] });
    node.points([a.x, a.y, b.x, b.y]);
    node.position({ x: 0, y: 0 }); node.rotation(0); node.scale({ x: 1, y: 1 });
    o.points = [Math.round(a.x), Math.round(a.y), Math.round(b.x), Math.round(b.y)];
    o.rotation = 0;
  } else if (t === 'pen') {
    // 가변 points 전체를 절대 변환으로 baking(드래그/리사이즈/회전 확정) → position/scale/rotation 리셋.
    const trp = node.getAbsoluteTransform();
    const pp = node.points();
    const baked = [];
    for (let i = 0; i + 1 < pp.length; i += 2) {
      const qq = trp.point({ x: pp[i], y: pp[i + 1] });
      baked.push(qq.x, qq.y);
    }
    node.points(baked.slice());
    node.position({ x: 0, y: 0 }); node.rotation(0); node.scale({ x: 1, y: 1 });
    o.points = baked.map(function (v) { return Math.round(v); });
    o.rotation = 0;
  }
  markDirty();
  konvaLayer.batchDraw();
  positionMiniToolbar();
}
