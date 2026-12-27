/** 시공 집과 AS 집 사이의 거리를 지도 창에 보인다. */
import { ask } from '../../shell/hub';
import { mapModal, moveModalsOut } from './modals';

interface Place {
  lat: number;
  lng: number;
  address: string;
  name?: string;
}

/** AS 화면과 함께 쓰는 지도(foms-schedule-map.js). */
interface ScheduleMap {
  open(options: { modalEl: HTMLElement; ref: Place; target: Place; scoreText: string }): void;
}

export function openMap(button: Element): void {
  const map = ask<ScheduleMap>('FOMS_SCHEDULE_MAP');
  if (!map) return;
  moveModalsOut();
  const modalEl = mapModal();
  if (!modalEl) return;
  const read = (name: string): string => button.getAttribute(name) ?? '';
  map.open({
    modalEl,
    ref: { lat: Number(read('data-ref-lat')), lng: Number(read('data-ref-lng')), address: read('data-ref-address') },
    target: { lat: Number(read('data-lat')), lng: Number(read('data-lng')), address: read('data-address'), name: read('data-name') },
    scoreText: read('data-score-text'),
  });
}
