/** 그리기 · 글 · 그림 넣기 시험이 함께 쓰는 것. */
import { vi } from 'vitest';
import { everything, miniBar, type Hands } from './both-wizards';

/** 요소의 모습. 속성을 적은 차례는 화면에 드러나지 않아 가나다순으로 맞춘다. */
export function look(node: Node | null): unknown {
  if (!(node instanceof Element)) return node?.textContent ?? null;
  return [node.tagName, [...node.attributes].map((one) => `${one.name}=${one.value}`).sort(), [...node.childNodes].map(look)];
}

const TOOLS = ['dws-pen-palette', 'dws-mode-hint', 'dws-btn-select', 'dws-btn-add-text', 'dws-btn-pen', 'dws-btn-eraser', 'dws-btn-shape', 'dws-anno'];
const EVENTS = ['render', 'change', 'added', 'removed', 'trimmed', 'batch', 'labels'];

/** 한 걸음마다 도면 · 막대 · 도구 단추 · 고치는 칸 · 커서 · 알린 일을 모두 적는다. 도면을 만드는 요소(#dws-anno)는 클래스만 본다. */
export async function watch(hands: Hands, steps: (() => unknown)[]): Promise<unknown[]> {
  const told: unknown[] = [];
  EVENTS.forEach((name) => { hands.get<Record<string, unknown[]>>('coreHandlers')[name] = [(data: unknown) => { told.push([name, data]); }]; });
  window.getSelection()?.removeAllRanges();   // 앞서 띄운 화면에서 고른 글이 남아 있을 수 있다
  const seen: unknown[] = [];
  for (const step of steps) {
    const answer = await step();
    const cursor = window.getSelection();
    seen.push([
      answer, everything(hands), look(new DOMParser().parseFromString(miniBar(), 'text/html').body), TOOLS.map((id) => document.getElementById(id)!).map((one) => (one.id === 'dws-anno' ? one.className : look(one))),
      [...document.querySelectorAll('.dws-text-overlay')].map(look), document.activeElement?.className,
      [cursor?.rangeCount, cursor?.isCollapsed, cursor?.anchorNode?.nodeName, cursor?.anchorOffset, String(cursor ?? '')],
      ['shapeDrawActive', 'isDrawingPen', 'lastPointerType', 'annoMode', 'editCtx'].map((name) => (name === 'editCtx' ? { ...hands.get<object | null>(name), area: 0 } : hands.get(name))),
      told.slice(), document.querySelector('.dws-dividers-off') !== null, Object.keys(hands.get<object>('nodeById')),
    ]);
  }
  return seen;
}

let clock = 0;
/** 누르거나 끄는 일. 브라우저가 알려 주는 때는 부를 때마다 1초씩 늦춘다. 같은 때로 두려면 `at` 을 준다. */
export function mouse(type: string, x: number, y: number, keys: object = {}, at?: number): MouseEvent {
  clock += 1000;
  const made = new MouseEvent(type, { clientX: x, clientY: y, cancelable: true, bubbles: true, ...keys });
  Object.defineProperty(made, 'timeStamp', { value: at ?? clock });
  return made;
}

export function pen(type: string, x: number, y: number, more: object = {}): PointerEvent {
  return new PointerEvent(type, { clientX: x, clientY: y, cancelable: true, bubbles: true, pointerId: 1, pointerType: 'pen', ...more });
}

/** 그림 판을 누른다. `target` 을 주지 않으면 빈 데다. */
export function press(hands: Hands, evt: MouseEvent, target: unknown = hands.get('konvaStage')): boolean {
  hands.call('onStageMouseDown', { evt, target });
  return evt.defaultPrevented;
}

/** 진짜 브라우저처럼 색을 rgb() 로 주게 한다. */
export function giveColors(): void {
  const real = window.getComputedStyle.bind(window);
  vi.spyOn(window, 'getComputedStyle').mockImplementation((one) => {
    const style = real(one), hex = /^#(..)(..)(..)$/.exec(style.color);
    return hex ? { color: `rgb(${hex.slice(1).map((two) => parseInt(two, 16)).join(', ')})`, fontWeight: style.fontWeight } as CSSStyleDeclaration : style;
  });
}

/** 글을 꾸미라는 말을 적어 둔다. happy-dom 은 모르는 일이다. 값은 브라우저처럼 글로 바꾸고, 굵게에는 값이 쓰이지 않아 적지 않는다. */
export function giveCommands(fails = false): string[] {
  const said: string[] = [];
  Object.assign(document, {
    queryCommandSupported: () => true,
    execCommand: (name: string, _ui: boolean, value: unknown) => {
      if (fails) throw new Error('모르는 말');
      said.push(name === 'bold' ? name : `${name}:${String(value)}:${String(window.getSelection())}`);
      return true;
    },
  });
  return said;
}
