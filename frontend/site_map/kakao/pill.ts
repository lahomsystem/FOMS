/** 지도에 찍는 핀 하나 만들기와, 눌렀을 때 열 창 고르기. */
import { NOTHING, html, setHtml } from '../../shell/html';
import { isAsPoint, markerTheme } from './marker-theme';
import { findScreenCluster, groupMarkersOf, isExpandedView } from './overlaps';
import { openGroupPopup, openPopup } from './popup';
import { kakaoMaps } from './sdk';
import { NAME_MAX_LEN } from './state';
import type { MapPin } from './state';

function pinName(m: MapPin): string {
  return String((m.pin_prefix ? m.pin_name : m.customer_name) || '정보없음');
}

/** 핀에 적을 글. 이름만 줄이고, 출고 지도의 번호는 글자 수에 넣지 않는다. */
function pinText(m: MapPin): string {
  const name = pinName(m);
  const display = name.length > NAME_MAX_LEN ? name.slice(0, NAME_MAX_LEN) + '…' : name;
  return m.pin_prefix ? m.pin_prefix + ' ' + display : display;
}

/** 묶은 핀은 주변 주문을, 접은 핀은 같은 자리의 주문을 늘어놓는다. 나머지는 그 주문의 창을 연다. */
function openPinPopup(m: MapPin): void {
  const pos = new (kakaoMaps().LatLng)(m.latitude, m.longitude);
  const cluster = findScreenCluster(m);
  if (cluster) {
    openGroupPopup(cluster.markers, pos, {
      title: '주변 ' + cluster.markers.length + '건',
      fitBounds: true
    });
    return;
  }
  const group = groupMarkersOf(m);
  if (group.length > 1 && !isExpandedView()) openGroupPopup(group, pos);
  else openPopup(m, pos);
}

/** 핀을 만든다. 자리를 옮기고 숨기는 일은 overlaps.ts 가 한다. */
export function buildPill(m: MapPin): HTMLElement {
  const theme = markerTheme(m);
  const undecided = isAsPoint(m) && !m.as_visit_date;
  const stacked = m.__dupSize > 1;
  const pill = document.createElement('div');
  pill.className = 'foms-kmap-pill' + (undecided ? ' foms-kmap-pill--as-undecided' : '');
  // 담당자 색은 서버가 주는 값이라 CSS 에 미리 적어 둘 수 없다.
  pill.style.background = theme.bg;
  pill.style.borderColor = theme.border;
  pill.style.color = theme.text;
  pill.title = pinName(m) + (stacked ? ' · 중복 위치 x' + m.__dupSize : '') + ' · ' + String(m.status || '')
    + (undecided ? ' · 방문일 미정' : '');
  const weekend = m.as_availability?.days === 'weekend'
    ? html`<span class="foms-kmap-pill__wknd" title="주말 가능">주</span>` : NOTHING;
  const count = stacked ? html`<span class="foms-kmap-pill__dup">x${m.__dupSize}</span>` : NOTHING;
  setHtml(pill, html`<span class="foms-kmap-pill__name">${pinText(m)}</span>${weekend}${count}`);
  pill.addEventListener('click', function (e) {
    e.stopPropagation();
    openPinPopup(m);
  });
  return pill;
}
