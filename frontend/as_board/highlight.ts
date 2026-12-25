/** 기록 글에서 찾는 말을 띄어쓰기와 상관없이 찾아 칠한다. */
import { getSearchQueryCompact } from './config';

/** 칠할 곳. [처음, 끝) 글자 자리다. */
type Range = [number, number];

interface TextPart {
  node: Node;
  text: string;
  start: number;
  end: number;
}

function collectHighlightTextNodes(root: Node): TextPart[] {
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  const nodes: TextPart[] = [];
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

function findCompactMatchesInWholeText(text: string, compactNeedle: string): Range[] {
  const source = String(text || '');
  if (!source || !compactNeedle) return [];
  const compactChars: string[] = [];
  const indexMap: number[] = [];
  for (let i = 0; i < source.length; i += 1) {
    const ch = source.charAt(i);
    if (/\s/.test(ch)) continue;
    compactChars.push(ch.toLowerCase());
    indexMap.push(i);
  }
  const compactSource = compactChars.join('');
  if (!compactSource) return [];
  const matches: Range[] = [];
  let startAt = 0;
  while (startAt < compactSource.length) {
    const hit = compactSource.indexOf(compactNeedle, startAt);
    if (hit === -1) break;
    const start = indexMap[hit] ?? 0;
    const end = (indexMap[hit + compactNeedle.length - 1] ?? 0) + 1;
    matches.push([start, end]);
    startAt = hit + compactNeedle.length;
  }
  return matches;
}

function mergeHighlightRanges(ranges: Range[]): Range[] {
  const merged: Range[] = [];
  let last: Range | null = null;
  for (const [start, end] of [...ranges].sort((a, b) => a[0] - b[0])) {
    if (last && start <= last[1]) {
      last[1] = Math.max(last[1], end);
    } else {
      last = [start, end];
      merged.push(last);
    }
  }
  return merged;
}

function replaceNodeWithHighlightRanges(textNode: Node, text: string, ranges: Range[]): boolean {
  if (!ranges.length) return false;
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
  textNode.parentNode?.replaceChild(frag, textNode);
  return true;
}

/** 찾는 말을 <mark> 로 감싼다. 한 번 칠한 곳은 다시 칠하지 않는다. 숨은 곳도 칠해 둔다. */
function applyStaticHighlight(el: HTMLElement): void {
  if (el.dataset.highlightApplied === '1') return;
  const needle = getSearchQueryCompact();
  if (!needle) return;
  const matchRanges = findCompactMatchesInWholeText(el.textContent || '', needle);
  if (!matchRanges.length) return;
  let applied = false;
  collectHighlightTextNodes(el).forEach((item) => {
    if (!item.text) return;
    const localRanges: Range[] = [];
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

/** `root` 안의 기록 글에 찾는 말을 칠한다. 기록을 새로 그려 넣은 뒤에도 부른다. */
export function highlightTimelineStatic(root: ParentNode): void {
  if (!getSearchQueryCompact()) return;
  root
    .querySelectorAll<HTMLElement>('.as-tl-item__body, .as-tl-cell__anchor, .as-tl-cell__recent')
    .forEach(applyStaticHighlight);
}
