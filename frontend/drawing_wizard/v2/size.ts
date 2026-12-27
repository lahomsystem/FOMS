// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 도면 마법사 새 틀 — v2-size. */

function el(tag, cls, text) {
  const n = document.createElement(tag);
  if (cls) { n.className = cls; }
  if (text != null) { n.textContent = text; }
  return n;
}

function apply(api, value) {   // value = % · 0 = 자동
  const sh = api.core.sheet();
  if (!sh) { return; }
  const form = sh.form, cur = parseInt(form.v2_hero_size, 10) || 0;
  if (value === cur && !(value && form.v2_style === 'even')) { return; }
  api.core.recordUndo();
  if (value) { form.v2_hero_size = String(value); } else { delete form.v2_hero_size; }
  if (value && form.v2_style === 'even') { form.v2_style = 'hero'; }
  if (api.core.markDirty) { api.core.markDirty(); }   // 배치가 그대로여도 막대 값은 저장한다
  api.arrange('size', {});
}

function render(box, res, api, style) {
  if (!box) { return; }
  const s = res && res.size, even = style === 'even', can = api.core.canSave();
  box.textContent = '';
  box.hidden = !s;
  if (!s) { return; }
  const head = el('div', 'dws-v2-size-head'), val = el('span', 'dws-v2-size-val', s.pct + '%'), range = el('input', 'dws-v2-size-range');
  head.appendChild(el('span', 'dws-v2-size-name', '주 그림 크기'));
  head.appendChild(val);
  if (s.manual && !even) {
    const auto = el('button', 'dws-v2-size-auto', '자동으로');
    auto.type = 'button';
    auto.title = '막대 값을 지우고 자동으로 정한 크기로 돌아가요';
    auto.disabled = !can;
    auto.addEventListener('click', function () { apply(api, 0); });
    head.appendChild(auto);
  }
  range.type = 'range';
  range.min = String(s.min);
  range.max = String(s.max);
  range.step = '1';
  range.value = String(Math.min(s.max, Math.max(s.min, s.pct)));
  range.disabled = !can;
  range.setAttribute('aria-label', '주 그림 크기(고르게 때 크기 대비 %)');
  range.addEventListener('input', function () { val.textContent = range.value + '%'; });
  range.addEventListener('change', function () { apply(api, parseInt(range.value, 10) || 0); });
  const ends = el('div', 'dws-v2-size-ends');
  ends.appendChild(el('span', null, '고르게 때 크기'));
  ends.appendChild(el('span', null, '칸 가득'));
  box.appendChild(head);
  box.appendChild(range);
  box.appendChild(ends);
  box.appendChild(el('p', 'dws-v2-size-note', even ? '지금은 고르게예요 · 끌면 주 그림 크게로 바뀌어요'
    : (s.manual ? '직접 정한 크기예요 · 나머지는 남은 자리에 맞춰 줄어요' : '자동으로 정한 크기예요 · 끌어서 바꿔요')));
}

export {};
