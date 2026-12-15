/**
 * 생산 넘어간 주문의 도면 수정 — 파일로 올린 도면의 '바꿀 도면' 고르기(설계서 docs/specs/2026-11-25-production-stage-drawing-revision_SPEC.md
 * §2-3 · §3-5, D2). 작업실 전달 창(workbench-transfer-fix.js)과 ERP 대시보드 [도면 전달] 창(erp-dashboard-drawing-fix.js)이 같이 쓴다.
 *
 * - 고름은 차례가 아니라 **파일마다** 묶는다(이름 · 크기 · 고친 때 · 같은 파일 차례) — 파일을 빼면 그 파일 고름만 사라진다.
 * - 다른 파일이 이미 고른 도면 · 막힌 시트(고른 전달 대기 시트의 새 판이 바꾸는 도면)는 단추를 끈다 — 서버는 400 PICK_TARGET.
 * - 단, 같은 시트 자리의 전달 대기 마법사 도면이 차지한 도면은 누를 수 있다 — 누르면 그 마법사 도면을 이번 전달에서 빼고
 *   (opts.releaseSheet) 이 파일로 바꾼다(2026-12-15 사장님 "최종도면 수동으로 올려 > 기존 도면 교체가 안 되고 중복으로 등록", 주문 6385).
 * - 부르는 쪽이 창을 열 때 · 주문이 바뀔 때 reset() 한다.
 */
(function () {
  'use strict';

  if (window.FomsFixPicks) { return; }   // ERP 셸 조각이 다시 읽어도 한 번만(G4)

  var NEW = 'NEW';
  var IMAGE = /\.(jpe?g|png|gif|webp)$/i;

  /** 파일마다 열쇠 — 같은 파일이 두 번 올라오면 차례(#n)로 가른다. */
  function fileKeys(files) {
    var seen = {};
    return files.map(function (f) {
      var base = [f.name, f.size, f.lastModified].join('|');
      seen[base] = (seen[base] || 0) + 1;
      return base + '#' + seen[base];
    });
  }

  /**
   * 고르기 하나 — opts: {rows(): 줄 칸, wrap(): 감싼 칸(파일이 없으면 숨김), files(): File[], currents(): [{key, sheet_id}],
   * blockedSheets(): 막힌 시트 id[], blockedKeys(): 이번 시트가 바꾸거나 빼는 도면 key[](R1 sheet_taken), onChange(): 고름이 바뀐 뒤,
   * releaseSheet(sheetId, key): 그 전달 대기 시트를 이번 전달에서 뺀다(없으면 그 도면 단추는 꺼진 채),
   * mode(): 전달 방식 글(없으면 ''). 'REPLACE_ALL' 이면 안내 · 까닭 글을 '모두 빠지고 올린 것만 남는다' 로 바꾼다}.
   */
  function create(opts) {
    var picks = {};

    function list() { return fileKeys(opts.files()).map(function (k) { return picks[k] || ''; }); }

    /** 못 고르는 도면 key → 까닭('own' = 같은 시트 자리의 마법사 도면 몫 — 누르면 그 시트를 뺀다 · 'sheet' = 함께 보내는 마법사
        도면 몫 · 'file' = 다른 파일이 고름). */
    function takenFor(fileKey) {
      var sheets = opts.blockedSheets ? opts.blockedSheets() : [];
      var taken = {};
      (opts.blockedKeys ? opts.blockedKeys() : []).forEach(function (k) { taken[k] = 'sheet'; });   // 지운 시트의 옛 판 등(셋째 판 4)
      opts.currents().forEach(function (f) {
        if (f.sheet_id && sheets.indexOf(f.sheet_id) >= 0) { taken[f.key] = opts.releaseSheet ? 'own' : 'sheet'; }
      });
      Object.keys(picks).forEach(function (k) { if (k !== fileKey && picks[k] !== NEW && !taken[picks[k]]) { taken[picks[k]] = 'file'; } });
      return taken;
    }

    /** 숫자 끝소리 조사(1 · 3 · 6 · 7 · 8 · 0 → 은, 2 · 4 · 5 · 9 → 는 — 설계서 §2-3). */
    function topic(n) { return '도면 ' + n.join(', ') + ('013678'.indexOf(String(n[n.length - 1]).slice(-1)) >= 0 ? '은' : '는'); }

    /** 꺼진 단추 까닭 한 줄(2026-12-15 사장님 "도면 1 버튼은 눌리지 않아") — 없으면 빈 글. */
    function whyOff(taken) { return replaceAll() ? whyAll(taken) : whyOffBase(taken); }

    function whyOffBase(taken) {
      var byOwn = [];
      var bySheet = [];
      var byFile = [];
      opts.currents().forEach(function (f, n) {
        var why = taken[f.key];
        (why === 'own' ? byOwn : why === 'sheet' ? bySheet : why === 'file' ? byFile : []).push(n + 1);
      });
      var parts = [];
      if (byOwn.length) { parts.push(topic(byOwn) + ' 전달 대기 마법사 도면이 바꿀 자리예요. 누르면 그 마법사 도면은 이번에 빼고 이 파일로 바꿔요.'); }
      if (bySheet.length) { parts.push(topic(bySheet) + ' 함께 보내는 마법사 도면으로 바뀌어서 고를 수 없어요.'); }
      if (byFile.length) { parts.push(topic(byFile) + ' 다른 파일이 이미 골랐어요.'); }
      return parts.join(' ');
    }

    function replaceAll() { return String(opts.mode ? opts.mode() : '').toUpperCase() === 'REPLACE_ALL'; }

    /** 전체 교체 — 그 도면을 이어받는 파일 이름(없으면 ''). */
    function takerOf(deviceKey) {
      var files = opts.files();
      var keys = fileKeys(files);
      for (var i = 0; i < keys.length; i++) { if (picks[keys[i]] === deviceKey) { return files[i].name; } }
      return '';
    }

    /** 전체 교체에서 '다른 파일이 이미 골랐어요' 대신 — 어느 파일이 이어받는지(2026-12-15 운영 주문 6480). 시트 글은 그대로. */
    function whyAll(taken) {
      var parts = [];
      var rest = Object.assign({}, taken);
      opts.currents().forEach(function (f, n) {
        if (taken[f.key] !== 'file') { return; }
        parts.push(topic([n + 1]) + ' ' + takerOf(f.key) + ' 파일이 이어받아요.');
        delete rest[f.key];
      });
      var others = whyOffBase(rest);
      return (others ? others + ' ' : '') + parts.join(' ');
    }

    /** 안내 머리 글 — 전체 교체면 '모두 빠지고 올린 M장만 남아요' + 이어받기 안내, 아니면 원래 글. */
    var headOrig = null;
    function renderHead(wrap, count) {
      var head = wrap.querySelector ? wrap.querySelector('.dfx-pick-head') : null;
      if (!head) { return; }
      if (headOrig === null) { headOrig = head.textContent; }
      head.textContent = !replaceAll() ? headOrig
        : '전체 교체라 보내면 지금 도면 ' + opts.currents().length + '장은 모두 빠지고 이번에 올린 ' + count + '장만 남아요. '
          + '올린 파일마다 어느 옛 도면을 이어받는지 골라 주세요. 그래야 생산 진행 기록이 이어져요. 이어받을 도면이 없으면 \'새 도면\'을 골라요.';
    }

    var fileUrls = {};   // 올린 파일 열쇠 → 미리 보기 주소(createObjectURL) — 빠진 파일 주소는 돌려준다
    function dropUrls(keep) {
      Object.keys(fileUrls).forEach(function (k) { if (!keep[k]) { URL.revokeObjectURL(fileUrls[k]); delete fileUrls[k]; } });
    }

    /** 작은 그림 칸(2026-12-15 사장님 "도면 미리보기를 보여줘") — 그림 파일이 아니면 확장자 글자. */
    function thumbBox(src, name) {
      var box = document.createElement('span');
      box.className = 'dfx-thumb';
      box.title = name || '';
      if (src && IMAGE.test(name || '')) {
        var img = document.createElement('img');
        img.src = src;
        img.alt = name || '';
        img.loading = 'lazy';
        img.decoding = 'async';
        box.appendChild(img);
      } else {
        box.textContent = (/\.([a-z0-9]+)$/i.exec(name || '') || [0, '파일'])[1].toUpperCase();
      }
      return box;
    }
    /** 지금 도면 그림 — 주소는 화면 다른 곳과 같은 /api/files/view/<key>, 이름이 없으면 key 로 그림인지 본다. */
    function currentThumb(f) { return thumbBox('/api/files/view/' + f.key, f.filename || String(f.key).split('/').pop()); }
    function fileThumb(file, key) {
      if (!fileUrls[key] && file && IMAGE.test(file.name || '') && window.URL && URL.createObjectURL) {
        try { fileUrls[key] = URL.createObjectURL(file); } catch (e) { fileUrls[key] = ''; }
      }
      return thumbBox(fileUrls[key] || '', file && file.name);
    }

    function chip(label, value, fileKey, taken, thumb, sheetId, dropped) {
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'dfx-chip' + (picks[fileKey] === value ? ' is-on' : '') + (thumb ? ' has-thumb' : '') + (dropped ? ' is-dropped' : '');
      if (thumb) { btn.appendChild(thumb); }
      btn.appendChild(document.createTextNode(label));
      if (dropped) {   // 전체 교체에서 어느 파일도 이어받지 않는 옛 도면 — 빠진다(2026-12-15)
        var mark = document.createElement('span');
        mark.className = 'dfx-chip-drop';
        mark.textContent = ' 빠짐';
        btn.appendChild(mark);
      }
      btn.disabled = value !== NEW && !!taken[value] && taken[value] !== 'own';
      btn.setAttribute('aria-pressed', picks[fileKey] === value ? 'true' : 'false');
      btn.addEventListener('click', function () {
        if (taken[value] === 'own') { opts.releaseSheet(sheetId, value); }   // 같은 자리 마법사 도면을 빼고 이 파일로
        picks[fileKey] = value;
        render();
        if (opts.onChange) { opts.onChange(); }
      });
      return btn;
    }

    /** 파일마다 줄(파일 이름 + 도면 1 … n + 새 도면). 빠진 파일의 고름 · 이제 못 고르는 고름은 지운다. */
    function render() {
      var rows = opts.rows();
      var wrap = opts.wrap();
      if (!rows || !wrap) { return; }
      var files = opts.files();
      var keys = fileKeys(files);
      Object.keys(picks).forEach(function (k) { if (keys.indexOf(k) < 0) { delete picks[k]; } });
      var keep = {};
      keys.forEach(function (k) { keep[k] = true; });
      dropUrls(keep);
      keys.forEach(function (k) { if (picks[k] && picks[k] !== NEW && takenFor(k)[picks[k]]) { delete picks[k]; } });
      rows.textContent = '';
      renderHead(wrap, files.length);
      var all = replaceAll();
      var inherited = {};
      keys.forEach(function (k) { if (picks[k]) { inherited[picks[k]] = true; } });
      files.forEach(function (file, i) {
        var taken = takenFor(keys[i]);
        var row = document.createElement('div');
        row.className = 'dfx-pick-row';
        var name = document.createElement('div');
        name.className = 'dfx-pick-name';
        name.appendChild(fileThumb(file, keys[i]));
        name.appendChild(document.createTextNode(file.name));
        var chips = document.createElement('div');
        chips.className = 'dfx-pick-chips';
        opts.currents().forEach(function (f, n) { chips.appendChild(chip('도면 ' + (n + 1), f.key, keys[i], taken, currentThumb(f), f.sheet_id, all && !inherited[f.key])); });
        chips.appendChild(chip('새 도면', NEW, keys[i], taken));
        row.appendChild(name);
        row.appendChild(chips);
        var why = whyOff(taken);
        if (why) {
          var note = document.createElement('div');
          note.className = 'dfx-pick-why';
          note.textContent = why;
          row.appendChild(note);
        }
        rows.appendChild(row);
      });
      wrap.hidden = !files.length;
    }

    /** 올린 파일마다 고른 도면(replace_of) — 모두 올라갔으면 차례로, 실패한 파일이 빠졌으면 이름으로 짝을 짓는다. */
    function attach(created, originals) {
      var orig = Array.prototype.slice.call(originals || []);
      var keys = fileKeys(orig);
      var used = {};
      return (created || []).map(function (f, i) {
        var index = (created.length === orig.length) ? i : orig.findIndex(function (o, j) {
          return !used[j] && o && f && o.name === f.filename;
        });
        if (index < 0) { return f; }
        used[index] = true;
        return Object.assign({}, f, { replace_of: picks[keys[index]] || '' });
      });
    }

    return {
      render: render,
      reset: function () { picks = {}; dropUrls({}); },
      list: list,
      missing: function () { return list().some(function (p) { return !p; }); },
      attach: attach
    };
  }

  window.FomsFixPicks = { create: create, fileKeys: fileKeys, NEW: NEW };
})();
