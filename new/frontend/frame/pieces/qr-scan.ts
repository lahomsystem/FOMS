/**
 * 통합 검색의 QR 스캔. 브라우저에 내장된 인식기만 쓰고, 카메라는 단추를 눌렀을 때만 켠다.
 * 인식기가 없는 브라우저에서는 단추를 숨긴 채 둔다.
 */

import { html, setHtml } from '../../shell/html';
import { once } from './once';

interface Detector {
  detect(source: HTMLVideoElement): Promise<{ rawValue?: string }[]>;
}

type DetectorClass = new (options?: { formats: string[] }) => Detector;

const OVERLAY_ID = 'foms-qr-scan-overlay';
const DEFAULT_HINT = 'QR 코드를 사각형 안에 맞춰 주세요.';
const MARKUP = html`
  <div class="foms-qr-scan__frame">
    <video class="foms-qr-scan__video" playsinline muted></video>
    <div class="foms-qr-scan__reticle" aria-hidden="true"></div>
    <p class="foms-qr-scan__hint" data-foms-qr-scan-hint></p>
    <button type="button" class="foms-qr-scan__close" data-foms-qr-scan-close aria-label="닫기">닫기</button>
  </div>`;

let stream: MediaStream | null = null;
let rafId = 0;
let detector: Detector | null = null;
let scanning = false;

function revealTriggers(): void {
  document.querySelectorAll<HTMLElement>('[data-foms-qr-scan-open]').forEach((button) => { button.hidden = false; });
}

function buildOverlay(): HTMLElement {
  const found = document.getElementById(OVERLAY_ID);
  if (found) return found;
  const overlay = document.createElement('div');
  overlay.id = OVERLAY_ID;
  overlay.className = 'foms-qr-scan';
  overlay.setAttribute('role', 'dialog');
  overlay.setAttribute('aria-label', 'QR 스캔');
  overlay.hidden = true;
  setHtml(overlay, MARKUP);
  document.body.appendChild(overlay);
  return overlay;
}

function setHint(text: string): void {
  const hint = document.querySelector(`#${OVERLAY_ID} [data-foms-qr-scan-hint]`);
  if (hint) hint.textContent = text;
}

function stopScan(): void {
  scanning = false;
  if (rafId) {
    window.cancelAnimationFrame(rafId);
    rafId = 0;
  }
  if (stream) {
    stream.getTracks().forEach((track) => { track.stop(); });
    stream = null;
  }
  const overlay = document.getElementById(OVERLAY_ID);
  if (!overlay) return;
  overlay.hidden = true;
  const video = overlay.querySelector('video');
  if (video) video.srcObject = null;
}

/** 이 시스템의 주문 코드면 열 주소. 번호만 있거나 같은 사이트의 /erp/ 주소다. */
function orderPath(value: string): string | null {
  if (/^\d+$/.test(value)) return `/erp/orders/${value}/mobile`;
  try {
    const url = new URL(value, window.location.origin);
    const ours = url.origin === window.location.origin && url.pathname.indexOf('/erp/') === 0;
    return ours ? url.pathname + url.search + url.hash : null;
  } catch {
    return null;
  }
}

function handleResult(raw: string | undefined): boolean {
  const value = (raw || '').trim();
  if (!value) return false;
  const path = orderPath(value);
  if (path === null) {
    setHint('이 시스템의 주문 코드가 아닙니다. 다른 QR 을 비춰 주세요.');
    return false;
  }
  stopScan();
  window.location.assign(path);
  return true;
}

function detectLoop(reader: Detector, video: HTMLVideoElement): void {
  if (!scanning) return;
  const again = (): void => { rafId = window.requestAnimationFrame(() => { detectLoop(reader, video); }); };
  reader.detect(video).then((codes) => {
    if (codes && codes.length && handleResult(codes[0]!.rawValue)) return;
    again();
  }).catch(again);
}

function makeDetector(): Detector {
  const Make = (window as unknown as { BarcodeDetector: DetectorClass }).BarcodeDetector;
  try {
    return new Make({ formats: ['qr_code'] });
  } catch {
    return new Make();
  }
}

function startScan(): void {
  const overlay = buildOverlay();
  overlay.hidden = false;
  setHint(DEFAULT_HINT);
  const reader = detector ?? (detector = makeDetector());
  const video = overlay.querySelector('video')!;
  navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' } })
    .then((mediaStream) => {
      stream = mediaStream;
      video.srcObject = mediaStream;
      return video.play();
    })
    .then(() => {
      scanning = true;
      detectLoop(reader, video);
    })
    .catch(() => { setHint('카메라를 열 수 없습니다. 브라우저 카메라 권한을 확인해 주세요.'); });
}

function onClick(event: Event): void {
  const target = event.target as Element;
  if (target.closest('[data-foms-qr-scan-open]')) {
    event.preventDefault();
    startScan();
    return;
  }
  if (target.closest('[data-foms-qr-scan-close]')) {
    event.preventDefault();
    stopScan();
  }
}

function bind(): void {
  document.addEventListener('click', onClick);
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && scanning) stopScan();
  });
  revealTriggers();
  // 단추는 검색 창 조각에 들어 있어 화면을 갈아 끼울 때마다 숨겨진 채 새로 온다.
  document.addEventListener('foms:main-content-swapped', revealTriggers);
}

if ('BarcodeDetector' in window && navigator.mediaDevices) once('__FOMS_QR_SCAN_BOUND', bind);
