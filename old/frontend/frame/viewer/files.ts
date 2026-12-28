/** 부르는 화면마다 다르게 적어 주는 파일 정보를 한 모양으로 맞춘다. */
import { downloadAddress, isSignedAddress, keyInDownload, keyInView, viewAddress } from './addresses';

export interface GivenFile {
  key?: string;
  storage_key?: string;
  view_url?: string;
  url?: string;
  download_url?: string;
  filename?: string;
  name?: string;
}

export interface ViewerFile {
  url: string;
  filename: string;
  downloadUrl: string;
}

/** 받은 주소를 쓰되, 없거나 서명이 붙은 주소면 앱 주소를 쓴다. */
function lasting(given: string, app: string): string {
  return app && isSignedAddress(given) ? app : given || app;
}

function readFile(file: GivenFile): ViewerFile {
  const view = file.view_url || file.url || '';
  const download = file.download_url || '';
  const key = String(file.key || file.storage_key || keyInDownload(download) || keyInView(view) || '');
  return {
    url: lasting(view, key && viewAddress(key)),
    filename: file.filename || file.name || '이미지',
    downloadUrl: lasting(download, key && downloadAddress(key)),
  };
}

export const readFiles = (files: ArrayLike<GivenFile>): ViewerFile[] => Array.from(files, readFile).filter((file) => file.url);

export function isVideo(file: ViewerFile): boolean {
  return /\.(mp4|webm|ogg)(\?|#|$)/i.test(file.url) || /\.(mp4|webm|ogg)$/i.test(file.filename);
}
