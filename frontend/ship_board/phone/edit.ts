/** 출고 정보 고치기 창. 누른 단추의 값으로 칸을 채우고, 저장하면 화면을 다시 받는다. */
import { reasonText } from '../../shell/api';
import { listenOnDocument } from '../lib/listen';
import { saveInLine } from '../lib/save-line';
import type { Drawer } from './drawer';
import { announceSaved } from './saved';

interface Offcanvas {
  show(): void;
  hide(): void;
}

type WithOffcanvas = Window & { bootstrap?: { Offcanvas: { getOrCreateInstance(element: Element): Offcanvas } } };

interface Fields {
  order_id: HTMLInputElement;
  construction_time: HTMLInputElement;
  drawing_managers: HTMLInputElement;
  construction_workers: HTMLInputElement;
  site_extra: HTMLTextAreaElement;
}

interface Answer {
  success?: boolean;
  message?: string;
  error?: string;
}

const editorElement = (): HTMLElement | null => document.getElementById('erp-shipment-mobile-edit-sheet');
const fieldsOf = (form: HTMLFormElement): Fields => form.elements as unknown as Fields;

function editorWindow(element: Element): Offcanvas | undefined {
  return (window as WithOffcanvas).bootstrap?.Offcanvas.getOrCreateInstance(element);
}

/** 쉼표나 줄바꿈으로 나눠 적은 것을 하나씩 뗀다. */
const splitList = (text: string): string[] => text.split(/[\n,]/).map((item) => item.trim()).filter(Boolean);

function setError(form: HTMLFormElement, text: string): void {
  const box = form.querySelector('[data-shipment-mobile-edit-error]');
  if (!box) return;
  box.textContent = text;
  box.classList.toggle('d-none', !text);
}

function setSaving(form: HTMLFormElement, isSaving: boolean): void {
  const button = form.querySelector<HTMLButtonElement>('[data-shipment-mobile-edit-submit]');
  if (!button) return;
  button.disabled = isSaving;
  button.textContent = isSaving ? '저장 중...' : '저장';
}

function fill(form: HTMLFormElement, { dataset }: HTMLElement): void {
  const fields = fieldsOf(form);
  fields.order_id.value = dataset.orderId ?? '';
  fields.construction_time.value = dataset.constructionTime ?? '';
  fields.drawing_managers.value = dataset.drawingManagers ?? '';
  fields.construction_workers.value = dataset.constructionWorkers ?? '';
  fields.site_extra.value = dataset.siteExtra ?? '';
  // 품목마다 시공자를 다르게 정한 주문은 여기서 시공자를 고치지 못한다.
  const isLocked = dataset.itemSplit === '1';
  fields.construction_workers.readOnly = isLocked;
  const note = form.querySelector<HTMLElement>('[data-shipment-mobile-workers-lock]');
  if (note) note.hidden = !isLocked;
}

/** 칸을 채우고 창을 연다. 창을 못 열면 거짓이다. */
function openEditor(trigger: HTMLElement): boolean {
  const element = editorElement();
  const form = element?.querySelector<HTMLFormElement>('[data-shipment-mobile-edit-form]');
  if (!element || !form || !(window as WithOffcanvas).bootstrap) return false;
  fill(form, trigger);
  setError(form, '');
  editorWindow(element)?.show();
  return true;
}

interface Edit {
  construction_time: string;
  drawing_managers: string[];
  /** 잠긴 주문이면 보내지 않는다. */
  construction_workers?: string[];
  site_extra: string[];
}

function readEdit(form: HTMLFormElement): Edit {
  const { construction_time, drawing_managers, construction_workers, site_extra } = fieldsOf(form);
  return {
    construction_time: construction_time.value.trim(),
    drawing_managers: splitList(drawing_managers.value),
    ...(construction_workers.readOnly ? {} : { construction_workers: splitList(construction_workers.value) }),
    site_extra: splitList(site_extra.value),
  };
}

async function send(orderId: string, edit: Edit): Promise<void> {
  const response = await fetch(`/api/erp/shipment/update/${orderId}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
    credentials: 'same-origin',
    body: JSON.stringify(edit),
  });
  // 로그인 화면처럼 JSON 이 아닌 답은 까닭을 모르는 실패로 본다.
  const answer = (await response.json().catch(() => ({}))) as Answer;
  if (!response.ok || !answer.success) throw new Error(answer.message || reasonText(answer.error) || '저장에 실패했습니다.');
}

/** 세부 창을 다시 받기 전에 또 열어도 고친 값이 보이게 단추에 적어 둔다. */
function remember({ dataset }: HTMLElement, edit: Edit): void {
  dataset.constructionTime = edit.construction_time;
  dataset.drawingManagers = edit.drawing_managers.join(', ');
  if (edit.construction_workers) dataset.constructionWorkers = edit.construction_workers.join(', ');
  dataset.siteExtra = edit.site_extra.join('\n');
}

export function startEditor(root: HTMLElement, drawer: Drawer): void {
  let pressed: HTMLElement | null = null;

  const save = async (form: HTMLFormElement): Promise<void> => {
    const orderId = fieldsOf(form).order_id.value;
    if (!orderId) return;
    const element = editorElement();
    const edit = readEdit(form);
    setSaving(form, true);
    setError(form, '');
    try {
      await saveInLine(orderId, () => send(orderId, edit), true);
      if (pressed) remember(pressed, edit);
      if (element) editorWindow(element)?.hide();
      announceSaved(orderId, drawer);
    } catch (error) {
      setError(form, error instanceof Error && error.message ? error.message : String(error));
    } finally {
      setSaving(form, false);
    }
  };

  listenOnDocument(root, {
    click: ({ target }) => {
      const trigger = target instanceof Element ? target.closest<HTMLElement>('[data-shipment-mobile-edit-trigger]') : null;
      if (trigger && openEditor(trigger)) pressed = trigger;
    },
    submit: (event) => {
      const form = event.target instanceof Element ? event.target.closest<HTMLFormElement>('[data-shipment-mobile-edit-form]') : null;
      if (!form) return;
      event.preventDefault();
      void save(form);
    },
  });
}
