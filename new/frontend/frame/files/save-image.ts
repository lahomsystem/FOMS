/**
 * 화면에서 만든 그림을 PNG 파일로 저장한다. 출고 · 실측 · 지방 상차의 [이미지 저장]이 함께 쓴다.
 * - 안드로이드 크롬은 2MB 가 넘는 data: 주소를 내려받지 못해 blob 주소를 쓴다.
 * - 아이폰 · 아이패드는 앱 안 화면에서 blob 내려받기가 안 될 때가 있어 data: 주소를 쓴다.
 * - 공장 태블릿 옛 앱(0.4.3 앞)은 https 주소만 받아, 서버에 10분 맡기고 그 주소로 받는다.
 */
import { ask, offer } from '../../shell/hub';

const BLOB_SAVE_SINCE = [0, 4, 3];
const OFFLINE = '서버에 연결하지 못했습니다. 잠시 뒤 다시 눌러 주세요.';

interface Handed {
  success?: boolean;
  data?: { url: string };
  error?: string;
}

type WithApp = Window & { FomsTabletApp?: { app?: unknown } };

function inTabletApp(): boolean {
  return !!(window as WithApp).FomsTabletApp;
}

function needsServer(): boolean {
  if (!inTabletApp()) return false;
  const version = String((window as WithApp).FomsTabletApp?.app || '');
  const have = version.split('.').map((part) => parseInt(part, 10) || 0);
  for (let i = 0; i < BLOB_SAVE_SINCE.length; i += 1) {
    const mine = have[i] || 0;
    const since = BLOB_SAVE_SINCE[i] as number;
    if (mine !== since) return mine < since;
  }
  return false;
}

function clickLink(url: string, filename: string): void {
  const link = document.createElement('a');
  link.download = filename;
  link.href = url;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
}

async function handOff(blob: Blob, filename: string): Promise<string> {
  let answer: Handed | null = null;
  try {
    const response = await fetch(`/api/files/image-handoff?name=${encodeURIComponent(filename)}`, {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'image/png' },
      body: blob,
    });
    answer = await response.json() as Handed | null;
  } catch (error) {
    console.error('이미지 맡기기 실패:', error);
  }
  if (!answer || !answer.success) throw new Error((answer && answer.error) || OFFLINE);
  return (answer.data as { url: string }).url;
}

async function fromBlob(blob: Blob, filename: string): Promise<void> {
  if (needsServer()) {
    clickLink(await handOff(blob, filename), filename);
    return;
  }
  const url = URL.createObjectURL(blob);
  clickLink(url, filename);
  // 내려받기는 뒤에서 파일을 읽는다. 바로 지우면 저장이 깨진다.
  setTimeout(() => URL.revokeObjectURL(url), 60000);
}

async function fromCanvas(canvas: HTMLCanvasElement, filename: string): Promise<void> {
  const isIos = /iPhone|iPad|iPod/i.test(navigator.userAgent || '')
    || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  if (isIos) {
    clickLink(canvas.toDataURL('image/png'), filename);
    return;
  }
  const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, 'image/png'));
  if (!blob) throw new Error('기기 메모리가 부족해 이미지를 만들지 못했습니다.');
  await fromBlob(blob, filename);
}

if (!ask('FomsSaveImage')) offer('FomsSaveImage', { fromCanvas, fromBlob, inTabletApp }, { forOldScripts: true });
