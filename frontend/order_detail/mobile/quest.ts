/** 할 일 자리로 화면을 내린다. */

function scrollToQuestAnchor() {
  if (window.location.hash !== '#foms-detail-quest') {
    return;
  }
  const el = document.getElementById('foms-detail-quest');
  if (!el) {
    return;
  }
  try {
    el.focus({ preventScroll: true });
  } catch (e) {
    /* focus optional */
  }
  el.scrollIntoView({ block: 'start', behavior: 'smooth' });
}

export function startMobileQuest(): void {
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', scrollToQuestAnchor); // perf-ok: DOMContentLoaded 는 문서마다 한 번만 울린다
  } else {
    scrollToQuestAnchor();
  }
}
