/** 보관함 파일의 앱 주소. 서명이 붙은 보관함 주소는 시간이 지나면 끊기므로 화면에는 앱 주소를 쓴다. */

const VIEW = '/api/files/view/';
const DOWNLOAD = '/api/files/download/';

const encodePath = (key: string): string => key.split('/').map(encodeURIComponent).join('/');

function decodePart(part: string): string {
  try {
    return decodeURIComponent(part);
  } catch {
    return part; // 파일 이름에 % 가 그대로 든 주소
  }
}

const decodePath = (path: string): string => path.split('/').map(decodePart).join('/');

export const viewAddress = (key: string): string => VIEW + encodePath(key);
export const downloadAddress = (key: string): string => DOWNLOAD + encodePath(key);

export function isSignedAddress(address: string): boolean {
  return /(?:^|\/\/|[.])r2\.cloudflarestorage\.com/i.test(address) || /(?:[?&](?:X-Amz-Signature|Signature)=)/i.test(address);
}

function pathOf(address: string): string {
  try {
    return new URL(address, window.location.origin).pathname;
  } catch {
    return address.split(/[?#]/, 1)[0] ?? ''; // 주소로 읽을 수 없는 글
  }
}

function keyAfter(prefix: string, address: string | undefined): string | null {
  const path = pathOf(address ? String(address) : '');
  return path.startsWith(prefix) ? decodePath(path.slice(prefix.length)) : null;
}

export const keyInView = (address: string | undefined): string | null => keyAfter(VIEW, address);
export const keyInDownload = (address: string | undefined): string | null => keyAfter(DOWNLOAD, address);
