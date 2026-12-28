/** 로고 칸과 로고 창이 옛것과 같은지 본다. */
import { expect, test } from 'vitest';
import { drawing, everything, sameInBoth, shown } from './both-wizards';

const LOGOS = [undefined, null, '', 'haud', 'lahom', 'benissimo', 'none', 'partner', 'orderer:3', 'orderer:9 가', 'etc', 3];
const OPTIONS = [{ key: 'orderer:3', name: '<b>가구</b>', src: '/made/3.png' }, { key: 'orderer:4', name: '나무', src: '/made/4.png' }];

test.each([undefined, 'haud', 'partner', 'none'])('서버의 처음 로고가 %s 일 때 보이는 그림이 옛것과 같다', async (logo) => {
  const seen = await sameInBoth({ loaded: { ...drawing([]).loaded, defaults: logo ? { logo } : {}, logo_options: OPTIONS } }, (hands) => {
    const img = document.getElementById('dws-logo-img') as HTMLImageElement;
    return [hands.call('isPartnerLogoOrder'), shown('dws-logo-popup'), ...LOGOS.map((one) => {
      hands.call('renderLogo', one);
      const before = [img.getAttribute('src'), img.hidden];
      img.onerror?.(new Event('error'));
      return [hands.call('isOrdererLogo', one), ...before, img.hidden];
    })];
  });
  expect(new Set(seen).size).toBeGreaterThan(2);
});

test.each([true, false])('로고 창을 열고 고르는 일이 옛것과 같다(고칠 수 있는지: %s)', async (canSave) => {
  await sameInBoth({ loaded: { ...drawing([]).loaded, logo_options: OPTIONS, can_save: canSave } }, (hands) => {
    const cell = document.getElementById('dws-logo-cell')!;
    const seen = [[300, 200], [-50, -50], [9000, 9000]].map(([left, top]) => {
      cell.getBoundingClientRect = () => ({ left, top }) as DOMRect;
      hands.call('openLogoPopup');
      return shown('dws-logo-popup');
    });
    hands.call('hideLogoPopup');
    hands.call('setLogo', 'orderer:4');
    return [...seen, shown('dws-logo-popup'), everything(hands)];
  });
});

test('협력사 주문은 옛것처럼 로고 창이 열리지 않는다', async () => {
  const seen = await sameInBoth({ loaded: { ...drawing([]).loaded, defaults: { logo: 'partner' } } }, (hands) => {
    hands.call('openLogoPopup');
    return [(document.getElementById('dws-logo-popup') as HTMLElement).hidden];
  });
  expect(seen).toEqual(['true']);
});

test('로고 단추를 다시 그려도 늘지 않고, 붙일 자리가 없으면 넘어간다', async () => {
  await sameInBoth({ loaded: { ...drawing([]).loaded, logo_options: OPTIONS } }, (hands) => {
    hands.call('renderLogoPopupOrderers');
    const seen = shown('dws-logo-popup');
    document.getElementById('dws-logo-popup-orderers')!.remove();
    hands.call('renderLogoPopupOrderers');
    return [seen];
  });
});
