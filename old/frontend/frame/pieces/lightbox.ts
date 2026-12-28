/** 화면에 놓인 사진 묶음을 누르면 넘겨 보기 창으로 연다. 옛 이름을 부르는 화면이 많아 그대로 내놓는다. */
import { ask, offer } from '../../shell/hub';
import { openBigPhotos } from '../../shell/shared-scripts';
import { whenRead } from '../head/ready';
import { usesBigViewer, type Photo } from './big-viewer';
import { makeWindow, type PhotoWindow } from './lightbox-window';

const BOUND = '__FOMS_LIGHTBOX_BOUND';
const NO_NAME = '이미지';
const forOldScripts = { forOldScripts: true };

type Gallery = HTMLElement & { _fomsLightboxBound?: boolean };

const addressOf = (node: Element): string => node.getAttribute('data-foms-lightbox-src') || node.getAttribute('src') || '';

function photoOf(node: Element): Photo {
  const address = addressOf(node);
  return {
    view_url: address,
    download_url: node.getAttribute('data-foms-lightbox-download') || address,
    filename: node.getAttribute('alt') || node.getAttribute('data-foms-lightbox-name') || NO_NAME,
  };
}

/** 묶음 안의 사진들. 끝에서 더 넘기면 처음으로 돌아간다. */
class PhotoRow {
  private index = 0;
  private window: PhotoWindow | null = null;

  constructor(private readonly nodes: Element[]) {
    nodes.forEach((node, index) => node.addEventListener('click', (event) => {
      event.preventDefault();
      this.open(index);
    }));
  }

  open(wanted: number): PhotoWindow | null {
    const count = this.nodes.length;
    this.index = (wanted + count) % count;
    if (usesBigViewer()) {
      const photos = this.nodes.map(photoOf).filter((photo) => photo.view_url);
      if (photos.length) {
        openBigPhotos(photos, this.index);
        return null;
      }
    }
    this.window ??= makeWindow((step) => this.open(this.index + step));
    this.window.show(addressOf(this.nodes[this.index]!));
    return this.window;
  }
}

function mountAll(): void {
  document.querySelectorAll<Gallery>('[data-foms-lightbox-gallery]').forEach((gallery) => {
    if (gallery._fomsLightboxBound) return;
    gallery._fomsLightboxBound = true;
    new PhotoRow(Array.from(gallery.querySelectorAll('[data-foms-lightbox-src]')));
  });
}

/** 화면에 없는 사진 한 장을 주소로 연다. */
function openLightboxUrl(url: string, { downloadUrl, filename }: { downloadUrl?: string; filename?: string } = {}): void {
  if (!url) return;
  if (usesBigViewer()) {
    openBigPhotos([{ view_url: url, download_url: downloadUrl || url, filename: filename || NO_NAME } as Photo], 0);
    return;
  }
  const holder = document.createElement('div');
  holder.hidden = true;
  holder.setAttribute('data-foms-lightbox-gallery', '');
  const photo = document.createElement('img');
  photo.setAttribute('data-foms-lightbox-src', url);
  photo.setAttribute('alt', '');
  holder.appendChild(photo);
  document.body.appendChild(holder);
  const opened = new PhotoRow([photo]).open(0);
  if (downloadUrl) opened?.downloadFrom(downloadUrl);
}

offer('fomsMountLightboxes', mountAll, forOldScripts);
offer('fomsOpenLightboxUrl', openLightboxUrl, forOldScripts);

// 옛 스크립트가 이미 듣고 있으면 다시 달지 않는다.
if (!ask(BOUND)) {
  offer(BOUND, true, forOldScripts);
  whenRead(mountAll);
  document.body.addEventListener('htmx:afterSwap', mountAll);
}
