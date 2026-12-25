import { describe, expect, it, vi } from 'vitest';
import { change, fields, LIST, only, onlyNew, onlyOld, same } from './pc-list-screen';
import type { Screen } from './pc-list-screen';

const START = ['mine=1', 'q=', 'stage=', 'team=', 'urgent=false', 'has_alert=false'];
const form = ({ find }: Screen): HTMLFormElement => find<HTMLFormElement>('#erp-filters-form');
const send = (screen: Screen): void => {
  form(screen).dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
  screen.did.push(['칸', fields(form(screen))]);
};
const fill = (screen: Screen): void => {
  screen.find<HTMLInputElement>('[name="q"]').value = '홍길동';
  screen.find<HTMLSelectElement>('[name="stage"]').value = '시공';
  screen.find<HTMLSelectElement>('[name="team"]').value = 'CS';
  screen.find<HTMLInputElement>('[name="urgent"]').checked = true;
  screen.find<HTMLInputElement>('[name="has_alert"]').checked = true;
};

describe('찾기 줄', () => {
  it('단계 · 팀 · 긴급 · 경보를 고르면 바로 보낸다', async () => {
    const did = await same({}, (screen) => {
      change(screen, '[name="stage"]', (box) => { box.value = '실측'; });
      change(screen, '[name="team"]', (box) => { box.value = 'CS'; });
      change(screen, '[name="urgent"]', (box) => { box.checked = true; });
      change(screen, '[name="has_alert"]', (box) => { box.checked = true; });
      change(screen, '[name="q"]', (box) => { box.value = '홍길동'; });
    });
    expect(only(did, 'submit')).toHaveLength(4);
    expect(only(did, 'submit')[3]).toEqual([['mine=1', 'q=', 'stage=실측', 'team=CS', 'urgent=true', 'has_alert=true']]);
  });

  it('글로 찾으면 단계와 팀만 비우고, 빈칸뿐이면 그대로 둔다', async () => {
    const did = await same({}, (screen) => {
      fill(screen);
      send(screen);
      fill(screen);
      screen.find<HTMLInputElement>('[name="q"]').value = '  ';
      send(screen);
    });
    expect(only(did, '칸')).toEqual([
      [['mine=1', 'q=홍길동', 'stage=', 'team=', 'urgent=true', 'has_alert=true']],
      [['mine=1', 'q=  ', 'stage=시공', 'team=CS', 'urgent=true', 'has_alert=true']],
    ]);
  });

  it('주소에 있던 경보 조건을 숨은 칸으로 이어 가고, 칸이 있으면 그 칸에 적는다', async () => {
    const did = await same({ search: '?alert_type=urgent' }, (screen) => { send(screen); send(screen); });
    expect(only(did, '칸')).toEqual([[[...START, 'alert_type=urgent']], [[...START, 'alert_type=urgent']]]);
  });
});

describe('단계와 경보 단추', () => {
  it('누른 조건만 남기고 보낸다. 같은 것을 또 누르면 푼다', async () => {
    const did = await same({}, async (screen) => {
      fill(screen);
      await screen.press('[data-stage="실측"] b');
      await screen.press('[data-stage="시공"]');
      await screen.press('[data-stage="시공"]');
      fill(screen);
      await screen.press('[data-alert-type="urgent"] b');
      await screen.press('[data-alert-type="measurement_d4"]');
      await screen.press('[data-alert-type="measurement_d4"]');
      await screen.press('[data-stage="실측"]');
    });
    const stage = (value: string): string[][] => [START.map((each) => (each === 'stage=' ? `stage=${value}` : each))];
    const alert = (value: string): string[][] => [[...START, `alert_type=${value}`]];
    expect(only(did, 'submit')).toEqual([
      stage('실측'), stage('시공'), stage(''), alert('urgent'), alert('measurement_d4'), alert(''), [[...(stage('실측')[0] ?? []), 'alert_type=']],
    ]);
  });

  it('Enter 와 Space 로도 누르고 다른 키는 그대로 둔다', async () => {
    const did = await same({}, (screen) => {
      for (const name of ['Enter', ' ', 'Tab', 'a']) {
        screen.key('[data-stage="실측"]', name);
        screen.key('[data-alert-type="urgent"]', name);
      }
    });
    expect(only(did, 'submit')).toHaveLength(4);
    expect(only(did, '키').map(([, free]) => free)).toEqual([false, false, false, false, true, true, true, true]);
  });

  it('찾기 줄이 없는 화면에서는 아무 일도 하지 않는다', async () => {
    const did = await same({ html: LIST.replace(/<form[\s\S]*<\/form>/, '') }, async ({ press, key }) => {
      await press('[data-stage="실측"]');
      key('[data-alert-type="urgent"]', 'Enter');
    });
    expect(only(did, 'submit')).toEqual([]);
  });
});

describe('주소에 적힌 주문', () => {
  it('0.5초 뒤 그 줄로 옮기고 2.5초 동안 칠한다', async () => {
    const did = await same({ search: '?focus_order=8' }, async ({ look }) => {
      for (const ms of [499, 1, 2499, 1]) {
        await vi.advanceTimersByTimeAsync(ms);
        look(`${ms}`);
      }
    });
    expect(only(did, '보이게')).toEqual([['8', { behavior: 'smooth', block: 'center' }]]);
    expect(only(did, '모양').map(([, html]) => String(html).includes('erp-main-row table-info'))).toEqual([false, true, true, false, false]);
  });

  it.each(['?focus_order=99', '?focus_order=', ''])('목록에 없으면(%s) 그대로 둔다', async (search) => {
    const did = await same({ search }, async () => { await vi.advanceTimersByTimeAsync(4000); });
    expect(only(did, '보이게')).toEqual([]);
  });
});

describe('종 숫자', () => {
  it.each([[0, '0', false], [1, '1', true], [99, '99', true], [100, '99+', true]])('%i건이면 "%s" 로 적고 보임은 %s 이다', async (count, text, shown) => {
    // 옛 화면의 hidden 은 공용 알림 스크립트가 함께 풀었다. 두 스크립트가 그리는 차례를 바꿔 가며 본다.
    for (const sharedFirst of [true, false]) {
      const did = await same({}, (screen) => {
        const badge = screen.find('#notification-badge');
        const shared = (): void => { badge.textContent = count > 99 ? '99+' : String(count); badge.hidden = count <= 0; };
        if (sharedFirst) shared();
        screen.count(count);
        if (!sharedFirst) shared();
      });
      expect(only(did, '종')).toEqual([[text, shown]]);
    }
  });

  it('셸이 화면을 갈아 끼워도 새 화면의 종에 적고, 다른 화면에서는 조용히 지나간다', async () => {
    const play = async (screen: Screen): Promise<void> => {
      screen.count(3);
      screen.leave();
      screen.count(4);
      await screen.comeBack();
      screen.find('#notification-badge').hidden = false;
      screen.count(5);
    };
    // 옛것은 처음 한 번만 구독했다. 같은 이름으로 다시 구독하면 바꿔 끼우고, 알림 수 읽기는 이미 돌고 있으면 그냥 지나간다.
    const did = [await onlyOld({}, play), await onlyNew({}, play)];
    expect(did.map((each) => only(each, '종'))).toEqual([[['5', true]], [['5', true]]]);
    expect(did.map((each) => only(each, '구독').length)).toEqual([1, 2]);
  });

  it('알림 수를 알려 주는 스크립트가 없어도 화면이 선다', async () => {
    const did = await same({ without: ['badge'] }, () => undefined);
    expect(only(did, '구독')).toEqual([]);
  });
});
