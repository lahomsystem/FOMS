/** 알림 창 아래에 기기 알림을 켜고 끄는 단추와 안내를 그린다. */
import { isIosSafari, isStandalone } from './push_device';

export type Step = 'install' | 'allow' | 'test';

interface Guide {
  title: string;
  items: string[];
}

/** 알림 창 틀의 `data-foms-push-step` 과 같은 이름이고, 적힌 차례가 안내하는 차례다. */
const STEP_ORDER: readonly string[] = ['install', 'allow', 'test'];
const SIDE_BUTTON = 'erp-mobile-push-cta__btn erp-mobile-push-cta__btn--guide';

const IOS_INSTALL: Guide = {
  title: '아이폰: 먼저 홈 화면에 추가하기',
  items: [
    '사파리 아래쪽 공유 버튼(네모에 위쪽 화살표)을 누르세요.',
    "목록에서 '홈 화면에 추가'를 누르세요.",
    '홈 화면에 생긴 FOMS 아이콘으로 다시 열고 알림을 켜세요.',
  ],
};
const IOS_APP: Guide = {
  title: '아이폰 홈 화면 앱에서 알림 켜기',
  items: [
    '설정 앱 → 알림 을 여세요.',
    '목록에서 이 앱(홈 화면에 추가한 이름)을 선택하세요.',
    "'알림 허용'을 켜세요.",
  ],
};
const ANDROID_APP: Guide = {
  title: '설치된 앱에서 알림 켜기',
  items: [
    '방법1: 홈 화면의 앱 아이콘을 길게 누르고 ⓘ(앱 정보) → 알림 → 허용',
    '방법2: 기기 설정 → 애플리케이션 → 이 앱 → 알림',
  ],
};
const ANDROID_TAB: Guide = {
  title: 'Chrome에서 알림 켜기',
  items: [
    '주소창 왼쪽 자물쇠(🔒) 아이콘 → 권한 → 알림 → 허용',
    '또는 Chrome ⋮ → 설정 → 사이트 설정 → 알림',
  ],
};
const OTHER: Guide = {
  title: '브라우저에서 알림 켜기',
  items: ['주소창의 자물쇠 아이콘 → 사이트 설정 → 알림 → 허용'],
};

/** 단추와 안내가 들어갈 자리. 알림 창이 없는 화면에는 없다. */
export function ctaEl(): HTMLElement | null {
  return document.querySelector<HTMLElement>('[data-foms-push-cta]');
}

/** 자리를 비우고 보이게 한다. */
function openCta(): HTMLElement | null {
  const el = ctaEl();
  if (!el) return null;
  el.innerHTML = '';
  el.hidden = false;
  return el;
}

export function hideCta(): void {
  const el = ctaEl();
  if (!el) return;
  el.hidden = true;
  el.innerHTML = '';
}

function addText(el: HTMLElement, tag: 'p' | 'li', className: string, text: string): void {
  const node = document.createElement(tag);
  if (className) node.className = className;
  node.textContent = text;
  el.appendChild(node);
}

function appendMessage(el: HTMLElement, text: string, hintText?: string): void {
  addText(el, 'p', 'erp-mobile-push-cta__msg', text);
  if (hintText) addText(el, 'p', 'erp-mobile-push-cta__hint', hintText);
}

/** 단추를 붙인다. 무엇을 하는 단추인지는 `mark` 속성으로 가린다. */
function addButton(el: HTMLElement, className: string, [mark, value]: [string, string], iconClass: string, label: string): HTMLButtonElement {
  const btn = document.createElement('button');
  btn.type = 'button';
  btn.className = className;
  btn.setAttribute(mark, value);
  const icon = document.createElement('i');
  icon.className = iconClass;
  icon.setAttribute('aria-hidden', 'true');
  btn.appendChild(icon);
  btn.appendChild(document.createTextNode(` ${label}`));
  el.appendChild(btn);
  return btn;
}

function renderToggle(label: string, action: 'enable' | 'disable', iconClass: string): HTMLElement | null {
  const el = openCta();
  if (el) addButton(el, 'erp-mobile-push-cta__btn', ['data-foms-push-toggle', action], iconClass, label);
  return el;
}

export function renderEnable(): void {
  renderToggle('기기 알림 켜기', 'enable', 'fas fa-bell');
}

/** 시험 알림은 켜진 뒤에만 보낼 수 있어서 끄기 단추와 함께만 나온다. */
export function renderDisable(): void {
  const el = renderToggle('기기 알림 끄기', 'disable', 'fas fa-bell-slash');
  if (el) addButton(el, SIDE_BUTTON, ['data-foms-push-test', ''], 'fas fa-paper-plane', '시험 알림 받기');
}

/** 웹 화면에서는 휴대폰의 알림 설정을 대신 열어 줄 수 없어서, 직접 찾아가는 길을 기기마다 적어 준다. */
function guideSteps(): Guide {
  const ua = navigator.userAgent || '';
  const standalone = isStandalone();
  // 아이폰은 홈 화면에 추가하기 전에는 알림을 켤 수 없다.
  if (/iphone|ipad|ipod/i.test(ua)) return standalone ? IOS_APP : IOS_INSTALL;
  if (/android/i.test(ua)) return standalone ? ANDROID_APP : ANDROID_TAB;
  return OTHER;
}

function buildGuidePanel(guideId: string, open: boolean): HTMLElement {
  const wrap = document.createElement('div');
  wrap.className = 'erp-mobile-push-cta__guide';
  wrap.setAttribute('data-foms-push-guide', '');
  wrap.id = guideId;
  wrap.hidden = !open;

  const guide = guideSteps();
  addText(wrap, 'p', 'erp-mobile-push-cta__guide-title', guide.title);
  const ol = document.createElement('ol');
  ol.className = 'erp-mobile-push-cta__guide-steps';
  guide.items.forEach((text) => addText(ol, 'li', '', text));
  wrap.appendChild(ol);
  addText(wrap, 'p', 'erp-mobile-push-cta__hint', '허용을 켜고 이 화면으로 돌아오면 자동으로 반영됩니다.');
  return wrap;
}

export function renderUnsupported(): void {
  const el = openCta();
  if (!el) return;
  if (!isIosSafari() || isStandalone()) {
    appendMessage(el, '이 브라우저는 기기 알림을 지원하지 않습니다.');
    return;
  }
  // 알림 창 틀에 3단계 목록이 있으면 그 1단계가 설치 안내라서 여기에 또 그리지 않는다.
  const hasStaticSteps = !!document.querySelector('[data-foms-push-steps]');
  appendMessage(
    el,
    '아이폰은 홈 화면에 추가해야 기기 알림을 받을 수 있습니다.',
    hasStaticSteps
      ? '3단계 안내의 1단계대로 추가한 뒤 홈 화면 아이콘으로 여세요.'
      : '아래 순서대로 추가한 뒤 홈 화면 아이콘으로 여세요.',
  );
  if (!hasStaticSteps) el.appendChild(buildGuidePanel('foms-push-install-panel', true));
}

export function renderDenied(): void {
  const el = openCta();
  if (!el) return;
  appendMessage(el, '기기 알림 권한이 차단되어 있습니다.');
  const guideId = 'foms-push-guide-panel';
  const toggle = addButton(el, SIDE_BUTTON, ['data-foms-push-guide-toggle', ''], 'fas fa-circle-question', '허용 방법 보기');
  toggle.setAttribute('aria-expanded', 'false');
  toggle.setAttribute('aria-controls', guideId);
  el.appendChild(buildGuidePanel(guideId, false));
}

/** '허용 방법 보기' 를 누를 때마다 방법을 펴고 접는다. */
export function toggleGuide(toggle: Element): void {
  const panel = document.querySelector<HTMLElement>('[data-foms-push-guide]');
  if (!panel) return;
  const expanded = toggle.getAttribute('aria-expanded') === 'true';
  toggle.setAttribute('aria-expanded', expanded ? 'false' : 'true');
  panel.hidden = expanded;
}

/** 3단계 목록에서 지나간 단계는 흐리게, 지금 단계는 굵게 보인다. `null` 이면 목록을 숨긴다. */
export function applySteps(stage: Step | null): void {
  const box = document.querySelector<HTMLElement>('[data-foms-push-steps]');
  if (!box) return;
  const current = stage ? STEP_ORDER.indexOf(stage) : -1;
  box.hidden = current < 0;
  if (current < 0) return;
  box.querySelectorAll('[data-foms-push-step]').forEach((item) => {
    const idx = STEP_ORDER.indexOf(item.getAttribute('data-foms-push-step') ?? '');
    item.classList.toggle('text-muted', idx >= 0 && idx < current);
    item.classList.toggle('fw-bold', idx === current);
    if (idx === current) item.setAttribute('aria-current', 'step');
    else item.removeAttribute('aria-current');
  });
}

/** 켜거나 끄는 동안 단추를 다시 누르지 못하게 한다. */
export function setBusy(busy: boolean): void {
  const btn = ctaEl()?.querySelector<HTMLButtonElement>('[data-foms-push-toggle]');
  if (btn) btn.disabled = busy;
}
