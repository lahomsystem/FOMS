/* 서버 대신 답한다. 누르면 목록이 실제처럼 바뀐다. */
(function(){
  var P=window.parent.__parts, B=JSON.parse(JSON.stringify(P.board)), KEYS=['measure','drawing','confirm','production','build'];
  window.__variant=window.parent.__variant||1;
  try{sessionStorage.clear()}catch(e){}
  function files(r){(r.files||[]).forEach(function(f){var n=f.thumb.split('/').pop();if(P.imgs[n]){f.thumb=f.view=f.download=P.imgs[n]}})}
  B.as_drawings.forEach(files);B.confirms.forEach(files);
  function drop(g,id){B[g]=B[g].filter(function(r){return r.id!==id})}
  function row(id){return B.builds.concat(B.unbuilt).filter(function(r){return r.id===id})[0]}
  function step(id,to,note){var r=row(id);if(!r)return;var i=KEYS.indexOf(to);r.act='';r.steps.forEach(function(s,n){
    if(n<i&&s.state!=='done'){s.day='2026-12-24';s.who=s.who||'시험영업'}
    s.state=n<i?'done':n===i?'now':'todo';s.note=n===i?note:'';
    s.late=n===i&&s.by&&s.by<'2026-12-24'?Math.round((Date.parse('2026-12-24')-Date.parse(s.by))/864e5):0})}
  function count(){B.counts={todo:B.as_drawings.length+B.confirms.length+B.payments.length,late:B.confirms.filter(function(c){return c.late}).length,
    risky:B.builds.filter(function(r){return r.steps.some(function(s){return s.late})}).length}}
  function act(u,body){var m=/orders\/(\d+)\//.exec(u);if(!m)return;var id=+m[1],r=row(id);
    if(/quest\/approve/.test(u))step(id,'drawing','방금 도면팀으로 넘어갔습니다.');
    else if(/drawing\/as\/confirm|drawing\/as\/request/.test(u))drop('as_drawings',id);
    else if(/confirm-drawing-receipt/.test(u)){drop('confirms',id);step(id,'production','고객컨펌이 끝나 공장으로 넘어갑니다.')}
    else if(/request-revision/.test(u)){drop('confirms',id);step(id,'drawing','방금 수정을 요청했습니다.');if(r)B.waiting.unshift({id:id,name:r.name,days:0,just_now:true,kind:'construction',due:r.due})}
    else if(/mock-send/.test(u)){B.confirms.forEach(function(c){if(c.id===id){c.state='sent';c.days=0;c.just_now=true;c.late=false;c.sub='12/24 16:00 알림톡 · 링크 아직 안 열림'}});if(r)r.steps[2].note='고객에게 방금 보냈습니다.'}
    else if(/construction-schedule/.test(u)&&r){r.due=body.date;r.can_set=false;r.steps[4].day=body.date;drop('unbuilt',id);B.builds.push(r);B.builds.sort(function(a,b){return a.due<b.due?-1:1});
      B.undated=B.undated.filter(function(x){return !(x.id===id&&x.kind==='construction')});B.confirms.forEach(function(c){if(c.id===id)c.due=body.date})}
    count();
  }
  window.fetch=function(u,o){u=String(u);var data=null;
    if(/\/api\/my-tasks$/.test(u))data=JSON.parse(JSON.stringify(B));
    else if(o&&o.method==='POST')act(u,JSON.parse(o.body||'{}'));
    return new Promise(function(ok){setTimeout(function(){ok({ok:true,status:200,redirected:false,url:u,json:function(){return Promise.resolve({success:true,data:data||{},error:null})}})},120)})};
  document.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a[href]');if(a){e.preventDefault();}},true);
  document.addEventListener('submit',function(e){e.preventDefault()},true);
  /* 도면 크게 보기: 실제 화면은 FOMS 그림 창을 쓴다 */
  document.addEventListener('click',function(e){var z=e.target.closest('[data-mytask-act="zoom"],[data-mytask-act="as-zoom"]');if(!z)return;var o=document.createElement('div');o.className='mock-zoom';o.innerHTML='<img alt="도면">';o.firstChild.src=z.querySelector('img').src;o.onclick=function(){o.remove()};document.body.appendChild(o);e.stopImmediatePropagation()},true);
  window.addEventListener('message',function(e){var v=e.data&&e.data.scene;if(!v)return;
    var root=document.getElementById('mytask-root'),q=function(s){return document.querySelector(s)};
    var open=function(){var b=q('.mytask-fab');if(!q('.mytask-sheet')&&b&&!b.hidden)b.click();var t=q('.mytask-desk .dwrd-tab');if(t&&!t.classList.contains('is-open'))t.click()};
    var tab=function(n){var t=q('[data-mytask-tab="'+n+'"]')||[].slice.call(document.querySelectorAll('.mytask-desk .dwrd-chip')).filter(function(x){return (n==='todo'?/할 일/:/내 일정/).test(x.textContent)})[0];if(t)t.click()};
    setTimeout(function(){open();setTimeout(function(){tab(v==='todo'?'todo':'schedule');
      if(v==='open'||v==='measure')setTimeout(function(){var k=v==='open'?'build:9102':'build:9133',r=q('[data-mytask-key="'+k+'"]');if(r&&!r.classList.contains('is-open')){r.querySelector('[data-mytask-toggle]').click()}
        setTimeout(function(){r=q('[data-mytask-key="'+k+'"]');if(r)r.scrollIntoView({block:'start'})},80)},250)},200)},50);
  });
})();
