/**
 * 완료 탭 — 공동 시공한 집의 시공 사진을 시공자마다 묶어 그린다(사장님 2026-12-29 '가. 사람별로 묶기').
 * 묶음(photo_groups)과 사진 차례는 서버가 정한다. 혼자 시공한 집은 묶음이 없어 지금처럼 그린다.
 */
(function () {
  'use strict';
  var ns = window.FomsCompletion = window.FomsCompletion || {};
  var TONES = 4;

  /** 묶음마다 색과, 크게 보기 창에서 첫 사진의 차례(from)를 단다. 시공자가 아닌 묶음은 보라색 하나로 모은다. */
  ns.photoGroups = function (o) {
    var from = 0;
    return (o.photo_groups || []).map(function (g, i) {
      var row = { name: g.name, people: g.people || [g.name], note: g.note, n: g.photo_ids.length, from: from, worker: g.kind === 'worker', tone: ' is-tone-' + (g.kind === 'worker' ? i % TONES + 1 : 'etc') };
      from += row.n;
      return row;
    });
  };

  /** PC 가운데 칸 — 이름 · 맡은 제품 · 장수 머리줄 아래 그 사람 사진. thumbs(사진들, 첫 차례) 가 사진 단추를 그린다. */
  ns.groupedPhotosHtml = function (o, photos, thumbs) {
    return ns.photoGroups(o).map(function (g) {
      return '<section class="foms-cmp-pgroup' + g.tone + '"><h3 class="foms-cmp-pgroup__head"><b>' + ns.esc(g.name) + '</b><span>' + ns.esc(g.note) + '</span><i>' + (g.n ? '사진 ' + g.n + '장' : '사진 없음') + '</i></h3>' +
        (g.n ? thumbs(photos.slice(g.from, g.from + g.n), g.from) : '<p class="foms-cmp-pgroup__none">올린 사진이 없습니다</p>') + '</section>';
    }).join('');
  };

  function groupAt(o, index) {
    return ns.photoGroups(o).filter(function (g) { return index >= g.from && index < g.from + g.n; })[0];
  }

  /** 폰 사진 창 — 큰 사진 아래 "이름 제품 · 1/5장" 띠. */
  ns.viewerWhoHtml = function (o, index) {
    var g = groupAt(o, index);
    return g ? '<div class="foms-cmp-viewer__who' + g.tone + '"><b>' + ns.esc(g.name) + '</b> ' + ns.esc(g.note ? g.note + ' · ' : '· ') + (index - g.from + 1) + '/' + g.n + '장</div>' : '';
  };

  /** 폰 사진 창 — 작은 사진 줄을 이름마다 나눈다. chips = 사진 순서대로 그린 단추(고객 사인은 맨 뒤). */
  ns.viewerStripHtml = function (o, chips) {
    var groups = ns.photoGroups(o);
    if (!groups.length) return chips.join('');
    var last = groups[groups.length - 1];
    return groups.filter(function (g) { return g.n; }).map(function (g) {
      return '<div class="foms-cmp-viewer__set' + g.tone + '"><span>' + ns.esc(g.name) + ' ' + g.n + '</span><div>' + chips.slice(g.from, g.from + g.n).join('') + '</div></div>';
    }).join('') + chips.slice(last.from + last.n).join('');
  };

  /** 기사마다 맡은 제품 줄에 붙이는 '사진 없음'. */
  ns.noPhotoMark = function (o, name) {
    var mine = ns.photoGroups(o).filter(function (g) { return g.worker && g.people.indexOf(name) >= 0; });
    return mine.length && mine.every(function (g) { return !g.n; }) ? ' <b class="foms-cmp-who__none">사진 없음</b>' : '';
  };
})();
