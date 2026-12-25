/** 휴대폰의 바로 찍기 줄. 촬영 단추로 창을 열고 닫으며, 사진 고르기는 공용 도구에 맡긴다. */
import { ask } from '../shell/hub';

interface PhotoCapture {
  initPhotoCapture?: (root: Element) => void;
}

/** 창마다 한 번만 단다. 표시는 옛 스크립트와 같이 써서 둘이 함께 실려도 하나만 단다. */
export function wireCameraBar(): void {
  const openButton = document.querySelector('[data-foms-as-camera-open]');
  const modal = document.querySelector<HTMLElement>('#foms-as-camera-modal');
  if (!openButton || !modal || modal.dataset.fomsAsCameraBound === '1') return;
  modal.dataset.fomsAsCameraBound = '1';

  openButton.addEventListener('click', () => {
    modal.hidden = false;
    document.body.classList.add('foms-as-camera-open');
  });
  modal.querySelectorAll('[data-foms-as-camera-close]').forEach((button) => {
    button.addEventListener('click', () => {
      modal.hidden = true;
      document.body.classList.remove('foms-as-camera-open');
    });
  });

  const capture = ask<PhotoCapture>('FOMSPhotoCapture');
  if (typeof capture?.initPhotoCapture === 'function') capture.initPhotoCapture(modal);
}
