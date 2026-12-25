/** 공지 쓰기 · 고치기 화면. 칸을 미리 채우고, 받는 쪽과 사진을 모아 저장한다. */
import { Audience, type Options, type Picked } from './audience';
import { Draft } from './draft';
import { Photos, type SavedPhoto } from './images';
import { readNotice, type Notice } from './notice';
import { ask, need, showMessage } from './parts';
import { drawPreview } from './preview';

interface Values {
  title: string;
  body: string;
  audience: Picked;
  display_mode: string;
  pinned: boolean;
  starts_at: string;
  ends_at: string;
  images: SavedPhoto[];
}

/** 목록 화면이 한 번 보이고 지우는 글. */
const SAVED_TEXT = 'foms-notice-flash';

const REFUSED = '저장하지 못했습니다';

const MODE = '[data-notice-field="display_mode"]';

class FormScreen {
  private readonly form: HTMLFormElement;
  private readonly submitButton: HTMLButtonElement;
  private readonly title: HTMLInputElement;
  private readonly body: HTMLTextAreaElement;
  private readonly startsAt: HTMLInputElement;
  private readonly endsAt: HTMLInputElement;
  private readonly pinned: HTMLInputElement;
  private readonly audience: Audience;
  private readonly notice: Notice;
  private isSaving = false;

  constructor(private readonly root: HTMLElement, private readonly photos: Photos, private readonly draft: Draft) {
    this.form = need(root, '[data-notice-form-el]');
    this.submitButton = need(root, '[data-notice-submit]');
    this.title = need(this.form, '[data-notice-field="title"]');
    this.body = need(this.form, '[data-notice-field="body"]');
    this.startsAt = need(this.form, '[data-notice-field="starts_at"]');
    this.endsAt = need(this.form, '[data-notice-field="ends_at"]');
    this.pinned = need(this.form, '[data-notice-field="pinned"]');
    this.audience = new Audience(root);
    this.notice = readNotice(root);
  }

  start(): void {
    this.root.addEventListener('click', (event) => {
      const chip = (event.target as Element).closest('[data-audience-chip]');
      if (!chip) return;
      this.audience.toggle(chip);
      this.refresh();
    });
    this.form.addEventListener('input', () => this.drawPreview());
    this.form.addEventListener('change', () => this.drawPreview());
    this.form.addEventListener('submit', (event) => {
      event.preventDefault();
      void this.submit();
    });
    this.fill();
    this.refresh();
    void this.loadOptions();
  }

  values(): Values {
    return {
      title: this.title.value.trim(),
      body: this.body.value,
      audience: this.audience.picked(),
      display_mode: this.mode(),
      pinned: this.pinned.checked,
      starts_at: this.startsAt.value,
      ends_at: this.endsAt.value,
      images: this.photos.values(),
    };
  }

  private mode(): string {
    return this.form.querySelector<HTMLInputElement>(`${MODE}:checked`)?.value ?? 'POPUP';
  }

  /** 고칠 공지나 되살린 글을 칸에 채운다. */
  private fill(): void {
    const { notice } = this;
    if (!notice.id && !notice.draft) return;
    this.audience.fill(notice.audience || {});
    this.title.value = notice.title || '';
    this.body.value = notice.body || '';
    this.startsAt.value = notice.starts_at || '';
    this.endsAt.value = notice.ends_at || '';
    this.pinned.checked = Boolean(notice.pinned);
    const mode = this.form.querySelector<HTMLInputElement>(`${MODE}[value="${notice.display_mode || 'POPUP'}"]`);
    if (mode) mode.checked = true;
  }

  private refresh(): void {
    this.audience.draw();
    this.drawPreview();
  }

  private drawPreview(): void {
    drawPreview(this.root, {
      title: this.title.value,
      body: this.body.value,
      isPopup: this.mode() === 'POPUP',
      isPinned: this.pinned.checked,
      side: this.audience.side(),
    });
  }

  /** 글을 띄우고, 화면 밖에 있으면 보이는 데까지 올린다. */
  private tell(kind: 'warning' | 'danger', text: string): void {
    showMessage(this.root, kind, text);
    this.root.querySelector('[data-notice-message]')?.scrollIntoView({ block: 'nearest' });
  }

  /** 저장하지 못할 까닭. 없으면 빈 글이다. */
  private problem(values: Values): string {
    if (!values.title) return '제목을 써 주세요.';
    if (values.title.length > 200) return '제목은 200자까지 쓸 수 있어요.';
    if (this.audience.side() === 'none') return '받는 쪽을 하나 이상 골라 주세요.';
    // 'YYYY-MM-DDTHH:MM' 꼴이라 글자로 견주어도 시각 차례와 같다.
    if (values.starts_at && values.ends_at && values.ends_at <= values.starts_at) return '끝 시각은 시작 시각보다 뒤여야 해요.';
    return '';
  }

  private async submit(): Promise<void> {
    if (this.isSaving) return;
    if (this.photos.isBusy()) {
      this.tell('warning', '사진을 올리는 중이에요. 다 올라간 뒤 저장해 주세요.');
      return;
    }
    const values = this.values();
    const why = this.problem(values);
    if (why) {
      this.tell('warning', why);
      return;
    }
    this.setSaving(true);
    const isEdit = this.root.getAttribute('data-mode') === 'edit';
    const apiUrl = this.root.getAttribute('data-api-url') || '/api/admin/notices';
    const answer = isEdit
      ? await ask(`${apiUrl}/${this.notice.id}`, 'PUT', REFUSED, values)
      : await ask(apiUrl, 'POST', REFUSED, values);
    if (!answer.ok) {
      this.setSaving(false);
      this.tell('danger', answer.error);
      return;
    }
    this.leave(isEdit ? '고친 내용을 저장했어요.' : '공지를 올렸어요.');
  }

  private setSaving(isSaving: boolean): void {
    this.isSaving = isSaving;
    this.submitButton.disabled = isSaving;
  }

  /** 맡아 둔 글을 지우고 목록으로 간다. 저장했다는 글은 목록이 보인다. */
  private leave(text: string): void {
    this.draft.clear();
    try {
      window.sessionStorage.setItem(SAVED_TEXT, text);
    } catch {
      // 브라우저가 저장소를 막아 두면 글만 안 보인다.
    }
    window.location.href = this.root.getAttribute('data-page-base') || '/admin/notices';
  }

  private async loadOptions(): Promise<void> {
    const answer = await ask(this.root.getAttribute('data-options-url') ?? '', 'GET', REFUSED);
    if (!answer.ok) {
      this.tell('danger', `받는 쪽 목록을 불러오지 못했어요. ${answer.error}`);
      return;
    }
    this.audience.addOptions((answer.data || {}) as Options);
    this.refresh();
  }
}

export function startForm(root: HTMLElement): void {
  const draft = new Draft(root);
  draft.restore();
  const photos = new Photos(root);
  photos.start();
  const screen = new FormScreen(root, photos, draft);
  // 맡아 둘 때는 사진을 다시 그릴 수 있게 보는 주소까지 담는다.
  draft.watch(() => ({ ...screen.values(), images: photos.saved() }));
  screen.start();
}
