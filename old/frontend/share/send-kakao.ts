/** 카카오톡으로 공유하기. */
import { buttonOf, modalElement, sending, setNotice } from './send-parts';

interface KakaoLink { mobileWebUrl: string; webUrl: string }

interface Kakao {
  isInitialized(): boolean;
  init(key: string): void;
  Share: {
    sendDefault(message: {
      objectType: 'feed';
      content: { title: string; description: string; imageUrl: string; link: KakaoLink };
      buttons: Array<{ title: string; link: KakaoLink }>;
    }): void;
  };
}

declare global {
  interface Window { Kakao?: Kakao }
}

const KAKAO_SDK_URL = 'https://t1.kakaocdn.net/kakao_js_sdk/2.7.4/kakao.min.js';

function loadKakao(): Promise<void> {
  return new Promise((resolve, reject) => {
    const script = document.createElement('script');
    script.src = KAKAO_SDK_URL;
    script.onload = () => resolve();
    script.onerror = () => reject(new Error('kakao sdk load failed'));
    document.head.appendChild(script);
  });
}

/** 카카오 스크립트는 단추를 누른 뒤에 처음 한 번만 싣는다. */
async function readyKakao(key: string): Promise<Kakao> {
  if (!window.Kakao) await loadKakao();
  if (!window.Kakao) throw new Error('kakao sdk load failed');
  if (!window.Kakao.isInitialized()) window.Kakao.init(key);
  return window.Kakao;
}

export async function shareByKakao(): Promise<void> {
  const { issued } = sending;
  if (!issued?.url) return;
  const modal = modalElement();
  const what = issued.kind === 'estimate' ? { name: '견적서', object: '견적서를' } : { name: '도면', object: '도면을' };
  const link = { mobileWebUrl: issued.url, webUrl: issued.url };
  try {
    const kakao = await readyKakao(modal?.getAttribute('data-kakao-js-key') ?? '');
    kakao.Share.sendDefault({
      objectType: 'feed',
      content: {
        title: `${what.name} 확인`,
        description: `${what.object} 확인해 주세요.`,
        imageUrl: modal?.getAttribute('data-share-logo-url') ?? '',
        link,
      },
      buttons: [{ title: `${what.name} 보기`, link }],
    });
  } catch {
    const button = buttonOf('erp-share-kakao-btn');
    if (button) {
      button.disabled = true;
      button.title = '카카오 공유를 사용할 수 없습니다';
    }
    setNotice('카카오 공유를 사용할 수 없습니다 — 링크 복사로 전달해 주세요.');
  }
}
