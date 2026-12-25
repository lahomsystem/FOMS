/** 출고 설정 시험이 함께 쓰는 화면과, 옛것 · 새것에 같은 일을 시키는 도구. */
import { mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { startSetup } from '../../../frontend/ship_setup/setup';
import type { Seen, Watch } from '../ship_board/watched';
import { sameAsOld } from '../ship_board/watched';
import { need, plainHtml } from '../support/screen';
import type { Reply, Server } from '../support/server';
import { json } from '../support/server';

export const SAVE = 'POST /api/erp/shipment-settings';
export const LOGOS = '/api/erp/orderer-logos';

const OLD_SCREEN = 'templates/shipment/partials/settings_body.html';

/** 옛 화면은 스크립트를 템플릿 안에 적어 두었다. 꺼내어 파일로 만들어야 다시 돌릴 수 있다. */
function oldScreenScript(): string {
  const [, code] = /<script>([\s\S]*?)<\/script>/.exec(readFileSync(OLD_SCREEN, 'utf8')) ?? [];
  if (!code) throw new Error('옛 화면에 스크립트가 없습니다.');
  const path = join(mkdtempSync(join(tmpdir(), 'ship-setup-')), 'settings.js');
  writeFileSync(path, code);
  return path;
}

const OLD_SCRIPTS = [oldScreenScript(), 'static/js/shipment/orderer-logos.js'];

function template(name: string): string {
  return readFileSync(`templates/ship_setup/${name}.html`, 'utf8').replace(/\r\n/g, '\n');
}

/** 진짜 템플릿으로 만든 화면. 목록마다 줄이 하나씩 있다. `fill` 로 값을 채우거나 자리를 뺀다. */
export function screenWith(fill: (screen: HTMLElement) => void = () => undefined): string {
  const whole = template('body').replace(/\{% include 'ship_setup\/(\w+)\.html' %\}/g, (_, name: string) => template(name));
  const holder = document.createElement('div');
  holder.innerHTML = plainHtml(whole);
  holder.querySelectorAll('script, link').forEach((node) => node.remove());
  const screen = need(holder, '[data-settings-version]');
  screen.setAttribute('data-settings-version', '7');
  need(screen, '#orderer-logos-root').setAttribute('data-can-edit', '1');
  fill(screen);
  return screen.outerHTML;
}

export function write(screen: ParentNode, selector: string, value: string): void {
  need(screen, selector).setAttribute('value', value);
}

/** 직원이 칸에 글을 적는다. */
export function type(watch: Watch, selector: string, value: string): void {
  watch.find<HTMLInputElement>(selector).value = value;
}

interface SetupScene {
  markup?: string;
  answers?: (server: Server) => void;
  confirms?: boolean;
  act: (watch: Watch) => Promise<void>;
}

/** 그림 파일은 그대로 견줄 수 없어, 보낸 칸의 이름과 값을 글자로 적는다. */
function writeDownForms(watch: Watch): void {
  for (const call of [...watch.calls]) {
    const form = call.find((part) => part instanceof FormData);
    if (!(form instanceof FormData)) continue;
    watch.note('form', ...[...form.entries()].map(([name, value]) => (
      value instanceof File ? [name, value.name, value.type, value.size] : [name, value]
    )));
    call[call.indexOf(form)] = 'FormData';
  }
}

/** 옛것과 같은지 보고, 새것이 한 일을 돌려준다. 로고 목록은 따로 정하지 않으면 비어 있다. */
export function setupScene({ markup = screenWith(), answers, confirms, act }: SetupScene): Promise<Seen> {
  return sameAsOld({
    markup,
    oldScripts: OLD_SCRIPTS,
    start: startSetup,
    confirms,
    answers: (server) => {
      server.on(`GET ${LOGOS}`, () => json({ success: true, data: { items: [] } }));
      answers?.(server);
    },
    act: async (watch) => {
      await act(watch);
      writeDownForms(watch);
    },
  });
}

/** 부를 때마다 다음 답을 준다. 마지막 답은 되풀이한다. */
export function inTurn(...replies: Reply[]): Reply {
  let turn = 0;
  return (sent) => {
    const reply = replies[Math.min(turn, replies.length - 1)];
    turn += 1;
    if (!reply) throw new Error('답이 하나도 없습니다.');
    return reply(sent);
  };
}

export function last<T>(items: T[]): T | undefined {
  return items[items.length - 1];
}
