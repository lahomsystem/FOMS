/** 도면을 마우스로 키우고 옮긴다. 화면 크기를 정해 둔 직원도 있어 옮긴 거리는 배율로 나눠서 적는다. */

import { pageZoom } from '../../shell/zoom';

const blueprintZoom = {
  scale: 1,
  minScale: 0.5,
  maxScale: 5,
  translateX: 0,
  translateY: 0,
};

function updateBlueprintTransform(): void {
  const img = document.getElementById('blueprint-viewer-img');
  if (!img) return;
  const uz = pageZoom();
  img.style.transform = `translate(${blueprintZoom.translateX / uz}px, ${blueprintZoom.translateY / uz}px) scale(${blueprintZoom.scale})`;
  img.style.transformOrigin = 'center center';
}

export function resetBlueprintZoom(): void {
  blueprintZoom.scale = 1;
  blueprintZoom.translateX = 0;
  blueprintZoom.translateY = 0;
  updateBlueprintTransform();
}

const isOpen = (modal: Element): boolean => modal.classList.contains('show');

/** 마우스가 가리키는 자리가 그대로 있도록 키운다. */
function zoomAt(body: Element, event: WheelEvent): void {
  const delta = event.deltaY > 0 ? -0.1 : 0.1;
  const newScale = Math.max(blueprintZoom.minScale, Math.min(blueprintZoom.maxScale, blueprintZoom.scale + delta));
  const rect = body.getBoundingClientRect();
  const mouseX = event.clientX - rect.left - rect.width / 2;
  const mouseY = event.clientY - rect.top - rect.height / 2;
  const scaleChange = newScale / blueprintZoom.scale;
  blueprintZoom.translateX = blueprintZoom.translateX * scaleChange + mouseX * (1 - scaleChange);
  blueprintZoom.translateY = blueprintZoom.translateY * scaleChange + mouseY * (1 - scaleChange);
  blueprintZoom.scale = newScale;
  updateBlueprintTransform();
}

export function zoomByWheel(modal: Element, body: HTMLElement): void {
  body.addEventListener('wheel', (event) => {
    if (!isOpen(modal)) return;
    event.preventDefault();
    event.stopPropagation();
    zoomAt(body, event);
  }, { passive: false });
}

export function moveByDrag(modal: Element, img: HTMLElement): void {
  /** 누른 자리와 그때 도면이 옮겨져 있던 만큼. 끌고 있지 않으면 null 이다. */
  let grabbed: { x: number; y: number; left: number; top: number } | null = null;

  img.addEventListener('mousedown', (event) => {
    if (event.button !== 0 || !isOpen(modal)) return;
    grabbed = { x: event.clientX, y: event.clientY, left: blueprintZoom.translateX, top: blueprintZoom.translateY };
    img.style.cursor = 'grabbing';
    event.preventDefault();
  });

  document.addEventListener('mousemove', (event) => {
    if (!grabbed || !isOpen(modal)) return;
    blueprintZoom.translateX = grabbed.left + (event.clientX - grabbed.x);
    blueprintZoom.translateY = grabbed.top + (event.clientY - grabbed.y);
    updateBlueprintTransform();
  });

  document.addEventListener('mouseup', () => {
    if (!grabbed) return;
    grabbed = null;
    img.style.cursor = 'grab';
  });
}
