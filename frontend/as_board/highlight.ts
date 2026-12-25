/** 기록 글에서 찾는 말을 띄어쓰기와 상관없이 찾아 칠한다. */
import { getSearchQueryCompact } from './config';

function collectHighlightTextNodes(root) {
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  const nodes = [];
  let absoluteStart = 0;
  let currentNode = walker.nextNode();
  while (currentNode) {
    const text = currentNode.nodeValue || '';
    const length = text.length;
    nodes.push({
      node: currentNode,
      text: text,
      start: absoluteStart,
      end: absoluteStart + length,
    });
    absoluteStart += length;
    currentNode = walker.nextNode();
  }
  return nodes;
}

function findCompactMatchesInWholeText(text, compactNeedle) {
  const source = String(text || '');
  if (!source || !compactNeedle) return [];
  const compactChars = [];
  const indexMap = [];
  for (let i = 0; i < source.length; i += 1) {
    const ch = source[i];
    if (/\s/.test(ch)) continue;
    compactChars.push(ch.toLowerCase());
    indexMap.push(i);
  }
  const compactSource = compactChars.join('');
  if (!compactSource) return [];
  const matches = [];
  let startAt = 0;
  while (startAt < compactSource.length) {
    const hit = compactSource.indexOf(compactNeedle, startAt);
    if (hit === -1) break;
    const start = indexMap[hit];
    const end = indexMap[hit + compactNeedle.length - 1] + 1;
    matches.push([start, end]);
    startAt = hit + compactNeedle.length;
  }
  return matches;
}

function mergeHighlightRanges(ranges) {
  if (!ranges.length) return [];
  const sorted = ranges
    .map(([start, end]) => [start, end])
    .sort((a, b) => a[0] - b[0]);
  const merged = [sorted[0]];
  for (let i = 1; i < sorted.length; i += 1) {
    const current = sorted[i];
    const prev = merged[merged.length - 1];
    if (current[0] <= prev[1]) {
      prev[1] = Math.max(prev[1], current[1]);
    } else {
      merged.push(current);
    }
  }
  return merged;
}

function replaceNodeWithHighlightRanges(textNode, text, ranges) {
  if (!textNode || !ranges.length) return false;
  const mergedRanges = mergeHighlightRanges(ranges);
  const frag = document.createDocumentFragment();
  let cursor = 0;
  mergedRanges.forEach(([start, end]) => {
    if (start > cursor) {
      frag.appendChild(document.createTextNode(text.slice(cursor, start)));
    }
    const mark = document.createElement('mark');
    mark.className = 'as-search-highlight';
    mark.textContent = text.slice(start, end);
    frag.appendChild(mark);
    cursor = end;
  });
  if (cursor < text.length) {
    frag.appendChild(document.createTextNode(text.slice(cursor)));
  }
  textNode.parentNode.replaceChild(frag, textNode);
  return true;
}

/**
 * 정적 텍스트 요소(타임라인 본문·셀 요약) 안의 검색어를 <mark>로 감싼다.
 *
 * 구 리치에디터 전용 하이라이트에서 편집 가능 전제만 뺀 축약판이다. 정적 DOM은
 * 편집으로 바뀌지 않으므로 "지우고 다시 칠하기"가 필요 없고, 재적용은 dataset 가드로 막는다
 * (중첩 <mark> 방지). 표시 여부(offsetParent) 검사도 뺐다 — PC 표/모바일 카드가 코호트에
 * 따라 CSS로 숨겨질 뿐이라, 숨은 채 칠해 두는 편이 resize 재계산보다 싸다.
 */
function applyStaticHighlight(el) {
  if (!el || el.dataset.highlightApplied === '1') return;
  const needle = getSearchQueryCompact();
  if (!needle) return;
  const matchRanges = findCompactMatchesInWholeText(el.textContent || '', needle);
  if (!matchRanges.length) return;
  let applied = false;
  collectHighlightTextNodes(el).forEach((item) => {
    if (!item.text) return;
    const localRanges = [];
    matchRanges.forEach(([start, end]) => {
      const overlapStart = Math.max(start, item.start);
      const overlapEnd = Math.min(end, item.end);
      if (overlapStart < overlapEnd) {
        localRanges.push([overlapStart - item.start, overlapEnd - item.start]);
      }
    });
    if (replaceNodeWithHighlightRanges(item.node, item.text, localRanges)) {
      applied = true;
    }
  });
  el.dataset.highlightApplied = applied ? '1' : '0';
}

/** 타임라인 정적 텍스트에 검색어 하이라이트 적용(fragment/optimistic 주입 후 재호출). */
export function highlightTimelineStatic(root) {
  if (!getSearchQueryCompact()) return;
  (root || document)
    .querySelectorAll('.as-tl-item__body, .as-tl-cell__anchor, .as-tl-cell__recent')
    .forEach(applyStaticHighlight);
}
