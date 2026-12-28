/** 체크리스트 칸을 펴고 접어 도면 자리가 바뀌면 도면도 그 폭에 다시 맞춘다. 직원이 직접 키우거나 줄여 둔 도면은 그대로 둔다. */
import { PAPER_W } from '../paper';
import type { Wizard } from './board';

/** 마법사가 도면을 폭에 맞출 때 양옆에 남기는 빈자리. */
const MARGIN_PX = 48;

let lastFit: number | null = null;

export function keepFitted(wizard: Wizard, canvas: HTMLElement, draw: () => void): void {
  const before = canvas.clientWidth, zoom = wizard.zoom();
  const isFitted = zoom === lastFit || Math.abs(zoom - Math.min(1, (before - MARGIN_PX) / PAPER_W)) < 0.01;
  draw();
  if (!isFitted || canvas.clientWidth === before) return;
  wizard.fitZoom();
  lastFit = wizard.zoom();
}
