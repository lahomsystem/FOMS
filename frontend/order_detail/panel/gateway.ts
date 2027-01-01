/** 도면 파일의 주소를 만들고 크게 연다. */
import { ask, offer } from '../../shell/hub';
import type { DrawingFile, ImageViewer } from './types';

/** 상세를 그린 쪽이 사진 묶음을 넣어 두고, 사진을 누르면 묶음 이름으로 찾는다. */
const __drawingGatewayImageGroups: Record<string, DrawingFile[]> = {};

const PICTURE_ENDINGS = ['jpg', 'jpeg', 'png', 'webp', 'gif', 'bmp'];
const ALREADY_SMALL = /^(thumb_|pthumb720_|pview1920_|sthumb320_|sthumb640_)/;

function gatewayFileName(f: DrawingFile): string {
  return String(f?.filename || '첨부파일');
}

/** 저장된 주소는 쓰지 않는다. 옛 값에는 눌렀을 때 스크립트가 도는 주소가 들어 있을 수 있어 파일 이름표로만 만든다. */
function gatewayViewUrl(f: DrawingFile): string {
  return f?.key ? `/api/files/view/${f.key}` : '';
}

function gatewayDownloadUrl(f: DrawingFile): string {
  return f?.key ? `/api/files/download/${f.key}` : '';
}

/** 점 없이 `도면_png` 처럼 저장된 한글 이름도 그림으로 본다. */
function endingOf(name: string): string {
  const dot = name.lastIndexOf('.');
  return dot >= 0 ? name.slice(dot + 1) : name.slice(name.lastIndexOf('_') + 1);
}

/**
 * 작은 그림의 주소. 640 을 주면 카드에 쓰는 크기이고, 안 주면 320 이다.
 * 서버가 작은 그림을 만들어 주는 파일인지 서버와 같은 기준으로 본다. 만들 수 없으면 빈 글을 주니 부르는 쪽이 원래 그림을 쓴다.
 */
export function gatewaySmallUrl(key: string | null | undefined, size?: number): string {
  const text = String(key || '').trim();
  if (!text) return '';
  const name = text.slice(text.lastIndexOf('/') + 1).toLowerCase();
  if (ALREADY_SMALL.test(name) || !PICTURE_ENDINGS.includes(endingOf(name))) return '';
  return `/api/files/thumb/${text}${size === 640 ? '?w=640' : ''}`;
}

function openDrawingGatewayImageViewer(groupKey: string, index: number): void {
  const files = __drawingGatewayImageGroups[groupKey] || [];
  if (!files.length) return;
  const viewer = ask<ImageViewer>('GlobalImageViewer');
  if (!viewer) {
    console.error('GlobalImageViewer not found');
    alert('이미지 뷰어를 불러올 수 없습니다.');
    return;
  }
  viewer.open(files.map((f) => ({
    view_url: gatewayViewUrl(f),
    download_url: gatewayDownloadUrl(f),
    filename: gatewayFileName(f),
    file_type: 'image',
    key: f?.key || '',
  })), index || 0);
}

let started = false;

/** 처음 한 번만 내놓는다. 화면을 갈아 끼워도 넣어 둔 사진 묶음은 그대로 쓴다. */
export function startDashboardGateway(): void {
  if (started) return;
  started = true;
  offer('openDrawingGatewayImageViewer', openDrawingGatewayImageViewer, { forOldScripts: true });
  offer('__drawingGatewayImageGroups', __drawingGatewayImageGroups, { forOldScripts: true });
}
