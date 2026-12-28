/** 도면 탭에서 그림을 올리고, 크게 보고, 지우는 단추를 잇는다. 하는 일은 주문 고치기 화면이 내놓은 함수가 한다. */
import { ask } from '../../shell/hub';

const PLAIN = '#f8f9fa';
const DRAGGED_OVER = '#e9ecef';

const wired = new WeakSet<Element>();

function paintOnDrag(color: string): (event: DragEvent) => void {
  return (event) => {
    event.preventDefault();
    (event.currentTarget as HTMLElement).style.backgroundColor = color;
  };
}

function wireDropBox(box: HTMLElement): void {
  const input = document.getElementById('blueprint-file-input');
  box.addEventListener('click', () => input?.click());
  box.addEventListener('drop', (event) => ask<(event: DragEvent) => void>('handleBlueprintDrop')?.(event));
  box.addEventListener('dragover', paintOnDrag(DRAGGED_OVER));
  box.addEventListener('dragleave', paintOnDrag(PLAIN));
  input?.addEventListener('change', (event) => ask<(event: Event) => void>('handleBlueprintSelect')?.(event));
}

function view(orderId: string): void {
  const open = ask<(orderId: string) => void>('openBlueprintViewer');
  if (typeof open === 'function') open(orderId);
  else alert('도면 뷰어를 불러올 수 없습니다.');
}

function onPress(event: Event): void {
  const { blueprintView, blueprintDelete } = (event.currentTarget as HTMLElement).dataset;
  if (blueprintView !== undefined) view(blueprintView);
  else ask<(orderId: string) => void>('deleteBlueprint')?.(blueprintDelete ?? '');
}

function wireTab(): void {
  const box = document.querySelector<HTMLElement>('[data-blueprint-drop]');
  if (!box || wired.has(box)) return;
  wired.add(box);
  wireDropBox(box);
  document.querySelectorAll('[data-blueprint-view], [data-blueprint-delete]').forEach((button) => button.addEventListener('click', onPress));
}

/** 주문을 갈아 끼우면 탭도 새로 오니 그때마다 새 탭에 잇는다. 묶음이 다시 돌아도 한 번만 부른다. */
export function startBlueprintTab(): void {
  wireTab();
  document.addEventListener('foms:main-content-swapped', wireTab); // perf-ok: main.ts 가 처음 돌 때 한 번만 부른다
}
