/** 최근 검색어. 이 브라우저에만 남긴다. */
import { getRecentList } from './elements';

const RECENT_KEY = 'foms.search.recent.v1';
const RECENT_MAX = 5;

function readRecent(): string[] {
  try {
    const raw = localStorage.getItem(RECENT_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed.slice(0, RECENT_MAX) : [];
  } catch (e) {
    return [];
  }
}

function writeRecent(items: string[]) {
  try {
    localStorage.setItem(RECENT_KEY, JSON.stringify(items.slice(0, RECENT_MAX)));
  } catch (e) {
    /* ignore quota */
  }
}

export function pushRecent(term: string) {
  const value = (term || '').trim();
  if (!value) {
    return;
  }
  const next = [value].concat(readRecent().filter(function (x) { return x !== value; }));
  writeRecent(next);
  renderRecent();
}

export function renderRecent() {
  const recentList = getRecentList();
  if (!recentList) {
    return;
  }
  const items = readRecent();
  recentList.innerHTML = '';
  items.forEach(function (term) {
    const li = document.createElement('li');
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'foms-search-overlay__recent-chip';
    btn.textContent = term;
    btn.title = term;
    btn.setAttribute('data-foms-search-recent-term', term);
    li.appendChild(btn);
    recentList.appendChild(li);
  });
}
