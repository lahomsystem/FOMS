/** 카드나 관리 시트의 그림을 눌러 도면을 크게 띄우는 일. */
import { describe, expect, it, vi } from 'vitest';
import { cardOf } from './tablet-gallery-page';
import { act, BAR, type CardSpec, chip, filesText, imageOf, note, openStrip, press, sameReview, shown, thumb } from './tablet-review-page';

const ALL = ['고객컨펌 완료', '수정 요청', '다음 ▸'];
const LINE = ['CLAUDE-TEST-1', '#1', 'D-3', '12/28 · 12/29'];

describe('카드의 그림', () => {
  it('누르면 첫 도면을 띄우고 주문 줄과 판정 막대를 붙인다. 상세 화면으로는 가지 않는다', async () => {
    const { log } = await sameReview(async () => {
      await press(thumb(1));
      expect(shown()).toEqual({ image: imageOf(1), line: LINE, counter: '이 목록 확정 대기 1 / 3', buttons: ALL, status: '' });
    });
    expect(log).toEqual([]);
  });

  it('그림 안쪽을 눌러도 뜨고, 누름은 창까지 올라가지 않는다', async () => {
    await sameReview(() => {
      const heard = vi.fn();
      window.addEventListener('click', heard);
      const event = new MouseEvent('click', { bubbles: true, cancelable: true });
      document.querySelector(`${thumb(1)} img`)!.dispatchEvent(event);
      window.removeEventListener('click', heard);
      expect([event.defaultPrevented, heard.mock.calls.length, shown()?.image]).toEqual([true, 0, imageOf(1)]);
    });
  });

  it('그림이 아닌 곳을 누르면 상세 화면으로 가는 링크가 눌린다', async () => {
    const { log } = await sameReview(async () => {
      await press(`${cardOf(1)} .foms-drawing-gallery-card__name`);
      document.dispatchEvent(new MouseEvent('click', { bubbles: true }));
      expect(shown()).toBeNull();
    });
    expect(log).toEqual(['링크 /erp/drawing-workbench/1']);
  });

  it('태블릿이 아니면 링크가 눌리고, 가로로 돌리면 그때부터 뜬다', async () => {
    const { log } = await sameReview(async (_, tablet) => {
      await press(thumb(1));
      expect(shown()).toBeNull();
      tablet.turn(true);
      await press(thumb(1));
      expect(shown()?.image).toBe(imageOf(1));
    }, { isTablet: false });
    expect(log).toEqual(['링크 /erp/drawing-workbench/1']);
  });

  it('주문이 바뀐 카드는 알리고, 빈 칸은 건너뛰고, 손님 이름은 글자 그대로 보인다', async () => {
    await sameReview(async () => {
      await press(thumb(1));
      expect(shown()?.line).toEqual(['<b>홍길동</b> & "김철수"', '#1', '⚠ 주문변경 미확인']);
    }, { cards: { 1: { change: true, dday: '', install: '', customer: '<b>홍길동</b> & "김철수"' } } });
  });

  it('주문 번호가 빈 카드에는 번호를 적지 않는다', async () => {
    await sameReview(async () => {
      document.querySelector(cardOf(1))!.setAttribute('data-order-id', '');
      await press('.foms-drawing-gallery-card__thumb');
      expect(shown()?.line).toEqual(['CLAUDE-TEST-1', 'D-3', '12/28 · 12/29']);
    });
  });

  it.each([
    ['깨진 글', '[{', '오류 경고 [foms-drawing-review] 도면 파일 목록 파싱 실패 — 뷰어 생략 SyntaxError'],
    ['묶음', '{"key":"a"}', null], ['빈 목록', '[]', null], ['빈 글', '', null], ['null', 'null', null],
  ])('도면 글이 %s 이면 띄우지 않고 링크도 막는다', async (_, files, told) => {
    const { log } = await sameReview(async () => {
      await press(thumb(1));
      expect(shown()).toBeNull();
      await press(thumb(2));
      await press(thumb(1));
      expect(shown()?.image).toBe(imageOf(2));
    }, { cards: { 1: { files } } });
    expect(log).toEqual(told ? [told, told] : []);
  });

  it('다른 카드를 열면 앞의 줄과 막대를 새것으로 바꾼다', async () => {
    await sameReview(async () => {
      await press(thumb(1));
      const bar = document.querySelector(BAR);
      await press(thumb(3));
      expect(shown()).toMatchObject({ image: imageOf(3), counter: '이 목록 확정 대기 3 / 3' });
      expect(document.querySelectorAll('[data-viewer-extra]')).toHaveLength(2);
      expect(document.querySelector(BAR)).not.toBe(bar);
    });
  });
});

describe('판정 막대', () => {
  it.each<[string, CardSpec, string[]]>([
    ['확정 대기', {}, ALL], ['확정만 되는 사람', { revise: false }, ['고객컨펌 완료', '다음 ▸']], ['돌려보내기만 되는 사람', { confirm: false }, ['수정 요청', '다음 ▸']],
    ['볼 수만 있는 사람', { confirm: false, revise: false }, []], ['이미 확정한 도면', { status: 'CONFIRMED' }, ['수정 요청', '다음 ▸']],
    ['확정한 도면을 확정만 되는 사람', { status: 'CONFIRMED', revise: false }, []], ['돌려보낸 도면', { status: 'RETURNED' }, []], ['상태를 모르는 도면', { status: '' }, []],
  ])('%s: 할 수 있는 단추만 보인다', async (_, spec, buttons) => {
    await sameReview(async () => {
      await press(thumb(1));
      expect([shown()?.buttons, document.querySelectorAll(BAR).length]).toEqual([buttons, buttons.length ? 1 : 0]);
      expect(shown()?.line).toEqual(LINE);
    }, { cards: { 1: spec } });
  });

  it('확정 대기가 아닌 카드에서는 남은 수만 적는다. 그림이 없는 카드는 세지 않는다', async () => {
    await sameReview(async () => {
      await press(thumb(1));
      expect(shown()?.counter).toBe('이 목록 확정 대기 1건');
    }, { cards: { 1: { status: 'CONFIRMED' }, 2: { files: null } } });
  });

  it('돌려보내는 칸을 열고 닫아도 적은 글은 남는다', async () => {
    await sameReview(async () => {
      await press(thumb(1));
      const row = (): boolean => Boolean(document.querySelector<HTMLElement>(`${BAR} > .foms-viewer-actions__row`)!.hidden);
      expect(row()).toBe(false);
      await press(act('revise'));
      expect([row(), shown()?.buttons]).toEqual([true, ['치수 확인', '재실측 필요', '마감/색상 확인', '설치 간섭', '보내기', '취소']]);
      note().value = '적던 글';
      await press(act('cancel'));
      expect([row(), shown()?.buttons]).toEqual([false, ALL]);
      await press(act('revise'));
      expect(note().value).toBe('적던 글');
    });
  });

  it('까닭 단추를 누르면 적던 글 뒤에 잇고, 같은 까닭은 한 번만 넣는다', async () => {
    await sameReview(async () => {
      await press(thumb(1));
      await press(act('revise'));
      await press(chip('설치 간섭'));
      expect([note().value, document.activeElement === note()]).toEqual(['설치 간섭', true]);
      await press(chip('치수 확인'));
      note().blur();
      await press(chip('설치 간섭'));
      expect([note().value, document.activeElement === note()]).toEqual(['설치 간섭, 치수 확인', false]);
      note().value = '  문 폭  ';
      await press(chip('재실측 필요'));
      expect(note().value).toBe('문 폭, 재실측 필요');
    });
  });

  it('단추가 아닌 곳을 누르면 아무 일도 없다', async () => {
    const { log } = await sameReview(async () => {
      await press(thumb(1));
      const pressed = (selector: string): boolean => !document.querySelector(selector)!.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
      expect([pressed('.foms-viewer-actions__counter'), pressed(act('revise'))]).toEqual([false, true]);
    });
    expect(log).toEqual([]);
  });
});

describe('관리 시트의 그림', () => {
  const STRIP = [{ url: '/v/1.png', name: '첫 장' }, { url: '', name: '빈 장' }, { name: '없는 장' }, { url: '/v/2.png' }];
  const images = '.foms-drawing-sheet__sheet-thumb';

  it('누른 그림부터 띄우고, 판정 막대는 붙이지 않는다', async () => {
    await sameReview(async () => {
      await press(thumb(1));
      openStrip(STRIP);
      const viewerOpen = vi.spyOn(window.GlobalImageViewer!, 'open');
      await press(`figure:last-child ${images}`);
      expect(viewerOpen.mock.calls).toEqual([[[
        { view_url: '/v/1.png', download_url: '/v/1.png', filename: '첫 장' }, { view_url: '/v/2.png', download_url: '/v/2.png', filename: '도면' },
      ], 1]]);
      expect(shown()).toEqual({ image: '/v/2.png', line: [], counter: null, buttons: [], status: null });
    });
  });

  it('주소가 빈 그림을 누르면 첫 그림부터 띄운다', async () => {
    await sameReview(async () => {
      openStrip(STRIP);
      await press(`figure:nth-child(2) ${images}`);
      expect(shown()?.image).toBe('/v/1.png');
    });
  });

  it('띄울 그림이 없으면 막대만 떼고 보던 것을 둔다', async () => {
    await sameReview(async () => {
      await press(thumb(1));
      openStrip([{ url: '' }]);
      await press(images);
      expect(shown()).toMatchObject({ image: imageOf(1), line: [], buttons: [] });
    });
  });

  it('줄 밖에 홀로 있는 그림은 그것만 띄운다', async () => {
    await sameReview(async () => {
      const sheet = openStrip(STRIP);
      const alone = sheet.querySelector(images)!;
      sheet.replaceChildren(alone);
      await press(images);
      expect([shown()?.image, document.getElementById('global-viewer-counter')!.textContent]).toEqual(['/v/1.png', '']);
    });
  });
});

const NO_VIEWER = '오류 경고 [foms-drawing-review] GlobalImageViewer 미로드 — 도면 뷰어 열기 중단';

it('큰 그림 창의 스크립트가 없으면 까닭을 남기고, 끝까지 넘겨도 멈추지 않는다', async () => {
  const { log } = await sameReview(async () => {
    await press(thumb(3));
    await press(act('skip'));
    await press(act('skip'));
  }, { hasViewer: false, ids: [3], cards: { 3: { files: filesText(3) } } });
  const done = '알림 토스트 이 목록의 확정 대기 도면을 모두 검토했습니다 — 다음 페이지에서 계속하세요';
  expect(log).toEqual([NO_VIEWER, done, done]);
});

it.each(['global-image-viewer', 'global-viewer-footer'])('창의 %s 자리가 없으면 막대를 붙이지 않는다', async (id) => {
  await sameReview(async () => {
    document.getElementById(id)!.removeAttribute('id');
    await press(thumb(1));
    expect(document.querySelectorAll('[data-viewer-extra]')).toHaveLength(0);
  }, { hasViewer: false });
});
