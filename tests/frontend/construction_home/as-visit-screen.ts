/** AS 방문 현장의 '완료' 탭. 템플릿 mobile_as_done.html 이 그리는 자리만 옮겨 적었다. */
import { vi } from 'vitest';
import type { UploadOptions } from '../../../frontend/shell/bridges/photos';
import type { Did, Screen } from './phone-screen';

export const DONE = 'POST /api/orders/7/as/installer-done';
export const EDIT = 'PATCH /api/orders/7/as/installer-done';
export const CANCEL = 'POST /api/orders/7/as/installer-done/cancel';
export const REGISTER = 'POST /api/orders/7/as/register';
export const PHOTO = 'DELETE /api/orders/7/attachments/51';

export const NEW = '[data-asdone-form="new"]';
export const LEFT = '[data-asdone-form="left"]';
export const FORM_EDIT = '[data-asdone-form="edit"]';

const old = (id: number): string => `<span class="fld-asdone__photo" data-asdone-existing="${id}"><a class="fld-asdone__thumb"><img alt="완결 사진"></a><button type="button" class="fld-asdone__x" data-asdone-act="photo-remove" aria-label="사진 지우기">×</button></span>`;

const strip = (ids: number[]): string => `<b data-asdone-count>${ids.length}장</b><div class="fld-asdone__strip" data-asdone-strip>${ids.map(old).join('')}<label class="fld-asdone__add"><input type="file" multiple hidden capture="environment" data-asdone-file></label></div>`;

const form = (kind: string, ids: number[], text: string, ready: string): string => `<section data-asdone-form="${kind}" data-asdone-hint-ready="${ready}">
  <span data-asdone-phototitle>완결 사진</span>${strip(ids)}<textarea data-asdone-text>${text}</textarea><small class="fld-asdone__hint" data-asdone-hint>처리 내용을 적으면 완료할 수 있습니다.</small></section>`;

const detail = (inside: string, bar: string, log = ''): string => `<article data-fld-detail data-fld-tab="info">
  <nav role="tablist"><a role="tab" data-fld-tab-key="info">정보</a><a role="tab" data-fld-tab-key="done">완료</a></nav>
  <section data-fld-panel="info">홍길동</section>
  <section data-fld-panel="done" hidden><div data-asdone data-order-id="7"${log}>${inside}<p role="alert" data-asdone-msg hidden></p></div></section>
  <div class="bar"><a href="/erp/construction/dashboard?focus_order=7&tab=done" data-asdone-act="go">완료</a>${bar}</div></article>`;

/** 아직 처리하지 않은 AS. */
export const openVisit = detail(`<fieldset><input type="radio" name="asleft-7" value="done" data-asleft-pick checked><input type="radio" name="asleft-7" value="left" data-asleft-pick></fieldset>
  ${form('new', [], '', '완료할 준비가 끝났습니다.')}
  <section data-asdone-form="left" hidden><textarea data-asdone-text></textarea>${strip([])}<small class="fld-asdone__hint" data-asleft-hint></small></section>`,
`<button type="button" data-asdone-act="submit" disabled>AS 처리 완료</button><button type="button" data-asleft-submit data-back="/erp/construction/dashboard?date=2026-05-06" hidden disabled>올리고 다시 접수</button>`);

/** 오늘 처리해서 아직 고치거나 취소할 수 있는 AS. */
export const doneVisit = detail(`<section data-asdone-view>처리 내용<button type="button" data-asdone-act="edit">고치기</button><button type="button" id="ask" data-asdone-act="cancel-ask">완료 취소</button></section>
  <div data-asdone-edit hidden>${form('edit', [51, 52], '경첩을 갈았습니다.', '오늘 안에는 고칠 수 있습니다.')}</div>
  <div data-asdone-dialog hidden><div id="card"><button type="button" data-asdone-act="keep">그대로 두기</button><button type="button" data-asdone-act="cancel-do">완료 취소</button></div></div>`,
'<button type="button" data-asdone-act="save" hidden>저장</button>', ' data-asdone-log="30"');

export const photo = (name: string): File => new File(['x'], `${name}.jpg`, { type: 'image/jpeg' });
export const film = (name: string): File => new File(['x'], `${name}.mp4`, { type: 'video/mp4' });

type Upload = (options: UploadOptions) => unknown;

/** 사진 올리는 공용 스크립트를 흉내 내고, 받은 부탁을 적는다. 답은 차례대로 하나씩 쓴다. */
export function uploads({ did }: Screen, ...answers: Upload[]): void {
  vi.stubGlobal('fomsUploadOrderAttachmentsBatch', async (options: UploadOptions) => {
    did.push(['upload', { ...options, files: options.files.map((file) => file.name) }]);
    return answers.shift()?.(options);
  });
}

/** 파일마다 번호를 매겨 올라갔다고 답한다. `failed` 에 적힌 차례는 못 올린 것이다. */
export const uploaded = (first: number, ...failed: number[]): Upload => ({ files }) => ({
  ok: files.length - failed.length,
  total: files.length,
  results: files.map((_file, i) => (failed.includes(i) ? null : { success: true, attachment: { id: first + i } })),
});

export const broken: Upload = () => { throw new Error('올리다 멈춤'); };

export const messages = (did: readonly Did[]): unknown[] => did.filter(([what]) => what === '글').map(([, text]) => text);

/** 화면 아래의 알림 글을 적어 둔다. */
export function noteMessage({ did, find }: Screen): void {
  did.push(['글', find('[data-asdone-msg]').textContent]);
}
