/** AS 한 건의 상세. 옛 스크립트와 똑같이 열고 닫는지 본다. */
import { describe, expect, it } from 'vitest';
import { need } from '../support/screen';
import { cut, delayed, page } from '../support/server';
import { boardOf, both, DETAIL, detailHtml, htmlPage, quiet, row } from './as-screen';

const TODAY = boardOf([row()]);
const FAILED = '알림 error AS 내용을 불러오지 못했습니다. 잠시 뒤 다시 눌러 주세요.';

describe('상세', () => {
  it('줄을 누르면 받아 와 덮고, 뒤로를 누르면 닫는다', async () => {
    const { root, did } = await both(TODAY, async (screen) => {
      await screen.press('[data-asi-open]');
      expect(need(screen.root, '[data-asi-detail]').hidden).toBe(false);
      expect(document.body.classList.contains('asi-lock')).toBe(true);
      await screen.press('[data-asi-close]');
    });
    expect(did).toEqual(['GET /erp/as/installer-detail/7 same-origin {"Accept":"text/html"}']);
    expect(need(root, '[data-asi-detail]').hidden).toBe(true);
    expect(need(root, '[data-asi-detail]').innerHTML).toBe('');
    expect(document.body.classList.contains('asi-lock')).toBe(false);
  });

  it('받는 사이 기다린다고 알리고, 그때 닫으면 늦은 답은 버린다', async () => {
    const { root } = await both(TODAY, async (screen) => {
      const late = delayed();
      screen.server.on(DETAIL, () => late.reply);
      await screen.press('[data-asi-open]');
      expect(need(screen.root, '.asi-loading').textContent).toBe('불러오는 중입니다.');
      await screen.press('[data-asi-close]');
      late.send(htmlPage(detailHtml()));
      await quiet();
      screen.note();
    });
    expect(need(root, '[data-asi-detail]').innerHTML).toBe('');
  });

  it('받지 못하면 닫고 알린다', async () => {
    for (const answer of [page(403), page(404), page(500), cut]) {
      const { root, did } = await both(TODAY, async (screen) => {
        screen.server.on(DETAIL, () => answer);
        await screen.press('[data-asi-open]');
      });
      expect(did[1]).toBe(FAILED);
      expect(need(root, '[data-asi-detail]').hidden).toBe(true);
      expect(document.body.classList.contains('asi-lock')).toBe(false);
    }
  });

  it('사진과 도면 탭을 누르면 그 칸만 보인다', async () => {
    const { root } = await both(TODAY, async (screen) => {
      await screen.press('[data-asi-open]');
      await screen.press('.asi-ptab:last-of-type');
      await screen.press('.asi-ptab:last-of-type .n');
    });
    const shown = Array.from(root.querySelectorAll<HTMLElement>('.asi-ppanel')).filter(({ hidden }) => !hidden);
    expect(shown).toHaveLength(1);
    expect(shown[0]?.dataset.asiP).toBe(need(root, '.asi-ptab[aria-selected="true"]').dataset.asiP);
    expect(root.querySelectorAll('.asi-ptab[aria-selected="true"]')).toHaveLength(1);
    expect(need(root, '.asi-ptab:last-of-type').getAttribute('aria-selected')).toBe('true');
  });

  it('Esc 로 닫는다. 판정 창이 떠 있으면 닫지 않는다', async () => {
    const { root } = await both(TODAY, async (screen) => {
      await screen.key('Escape');
      await screen.press('[data-asi-open]');
      await screen.key('Enter');
      await screen.press('[data-asi-verdict="ok"]');
      await screen.key('Escape');
      expect(need(screen.root, '[data-asi-detail]').hidden).toBe(false);
      await screen.press('[data-v-cancel]');
      await screen.key('Escape');
    });
    expect(need(root, '[data-asi-detail]').hidden).toBe(true);
  });

  it('덮은 채로 화면을 나갔다 오면 목록이 다시 밀리고, 상세도 새로 열린다', async () => {
    const { did } = await both(TODAY, async (screen) => {
      await screen.press('[data-asi-open]');
      await screen.reopen();
      expect(document.body.classList.contains('asi-lock')).toBe(false);
      await screen.press('[data-asi-open]');
      await screen.key('Escape');
      expect(need(screen.root, '[data-asi-detail]').hidden).toBe(true);
    });
    expect(did).toHaveLength(2);
  });

  it('받는 사이 화면을 나갔다 오면 새 화면에는 뜨지 않는다. 늦게 실패하면 알리기는 한다', async () => {
    for (const answer of [htmlPage(detailHtml()), page(500)]) {
      const { root, did } = await both(TODAY, async (screen) => {
        const late = delayed();
        screen.server.on(DETAIL, () => late.reply);
        await screen.press('[data-asi-open]');
        await screen.reopen();
        late.send(answer);
        await quiet();
        screen.note();
      });
      expect(need(root, '[data-asi-detail]').innerHTML).toBe('');
      expect(did.slice(1)).toEqual(answer().ok ? [] : [FAILED]);
    }
  });
});
