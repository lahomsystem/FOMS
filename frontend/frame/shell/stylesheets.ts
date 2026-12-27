/** 화면 조각이 쓰는 CSS 를 미리 받아, 모양이 입혀지지 않은 화면이 잠깐 보이는 일을 막는다. */
import { saveDataRequested } from './idle';

/** CSS 가 이보다 늦으면 기다리지 않고 화면을 바꾼다. */
const STYLE_PRELOAD_TIMEOUT_MS = 1500;

const LINK_TAG = /<link\b[^>]*>/gi;
const REL = /\brel\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))/i;
const HREF = /\bhref\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))/i;

/** 이미 살펴본 CSS 주소. 같은 화면을 또 받아도 다시 살피지 않는다. */
const warmedStyleHrefs = new Set<string>();

function attribute(tag: string, shape: RegExp): string {
  const found = shape.exec(tag);
  return found?.[1] || found?.[2] || found?.[3] || '';
}

/** 태그 하나가 가리키는 CSS 의 전체 주소. CSS 가 아니거나 주소로 읽을 수 없으면 빈 글이다. */
function stylesheetHref(tag: string): string {
  if (!attribute(tag, REL).toLowerCase().split(/\s+/).includes('stylesheet')) return '';
  const href = attribute(tag, HREF);
  if (!href) return '';
  try {
    return new URL(href, window.location.href).href;
  } catch {
    return ''; // 받을 수 없는 주소라 미리 받을 것도 없다.
  }
}

/** 조각은 곧 브라우저가 한 번 읽는다. 큰 글을 두 번 읽히지 않으려고 태그만 글자로 찾는다. */
function extractStylesheetHrefs(html: string): string[] {
  if (!html.includes('<link')) return [];
  return Array.from(new Set((html.match(LINK_TAG) ?? []).map(stylesheetHref).filter(Boolean)));
}

function headHasStylesheetHref(href: string): boolean {
  const links = document.head.querySelectorAll<HTMLLinkElement>('link[rel~="stylesheet"][href]');
  return Array.from(links).some((link) => link.href === href);
}

/** 받지 못해도 끝난 것으로 친다. */
function preloadStylesheetHref(href: string): Promise<void> {
  return new Promise((resolve) => {
    const link = document.createElement('link');
    link.rel = 'stylesheet';
    link.href = href;
    link.addEventListener('load', () => resolve());
    link.addEventListener('error', () => resolve());
    document.head.append(link);
  });
}

/** 조각을 끼우기 전에 부른다. head 에 아직 없는 CSS 를 넣고 다 받을 때까지 기다린다. */
export async function preloadFragmentStylesheets(html: string): Promise<void> {
  const missing = extractStylesheetHrefs(html).filter((href) => !headHasStylesheetHref(href));
  if (!missing.length) return;
  const loaded = Promise.all(missing.map(preloadStylesheetHref));
  const tooLate = new Promise((resolve) => { window.setTimeout(resolve, STYLE_PRELOAD_TIMEOUT_MS); });
  await Promise.race([loaded, tooLate]);
}

function isStyleLink(link: HTMLLinkElement): boolean {
  const kinds = link.rel.toLowerCase().split(' ');
  return kinds.includes('stylesheet')
    || (kinds.includes('preload') && link.getAttribute('as')?.toLowerCase() === 'style');
}

/** 미리 받은 조각의 CSS 를 받아만 둔다. 지금 화면의 모양은 바뀌지 않는다. */
export function warmFragmentStylesheets(html: string): void {
  if (saveDataRequested()) return;
  const fresh = extractStylesheetHrefs(html).filter((href) => !warmedStyleHrefs.has(href));
  if (!fresh.length) return;
  const links = Array.from(document.querySelectorAll<HTMLLinkElement>('link[href]'));
  const present = new Set(links.filter(isStyleLink).map((link) => link.href));
  for (const href of fresh) {
    warmedStyleHrefs.add(href);
    if (present.has(href)) continue;
    const link = document.createElement('link');
    link.rel = 'preload';
    link.setAttribute('as', 'style');
    link.href = href;
    document.head.append(link);
  }
}
