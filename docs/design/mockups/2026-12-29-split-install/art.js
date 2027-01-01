/* 지어낸 도면 그림 셋과 공용 조각 */
(function(){
function svg(no,name,body,w){return 'data:image/svg+xml;charset=utf-8,'+encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 450" font-family="sans-serif"><rect width="640" height="450" fill="#fff"/><rect x="10" y="10" width="620" height="430" fill="none" stroke="#333" stroke-width="2"/><rect x="590" y="10" width="40" height="30" fill="none" stroke="#333"/><text x="604" y="33" font-size="20">'+no+'</text><rect x="20" y="20" width="90" height="100" fill="#cfd6d8"/><path d="M20 95l90-12v37H20z" fill="#b5a691"/><g fill="#eef3f7" stroke="#444" stroke-width="2.5">'+body+'</g><text x="320" y="86" text-anchor="middle" font-size="22" fill="#c0395f">'+w+'</text><path d="M10 385H630M10 412H630M150 385V440M430 385V440" stroke="#333"/><text x="290" y="405" text-anchor="middle" font-size="20" font-weight="700">'+name+'</text><text x="80" y="405" text-anchor="middle" font-size="16">제품명</text><text x="530" y="405" text-anchor="middle" font-size="16">'+w+'</text></svg>')}
var ART={
 fridge:svg(1,'몰딩 냉장고장','<path d="M190 120H450V360H436V176H204V360H190Z"/><path d="M204 134H320V170H204ZM322 134H436V170H322Z" fill="#d6e4f2"/>','1791'),
 powder:svg(3,'몰딩 파우더장','<path d="M250 110H390V360H250Z"/><path d="M250 150H390M250 190H390M250 230H390M250 290H390M250 325H390"/>','800'),
 bar:svg(2,'몰딩 홈바장','<path d="M150 110H490V360H150Z"/><path d="M235 110V360M320 110V360M405 110V360M150 230H490"/><path d="M235 160H405V260H235Z" fill="#d9a566"/>','2475')};
window.DW=[{k:'fridge',no:1,name:'몰딩 냉장고장',v:2,src:ART.fridge},{k:'powder',no:2,name:'몰딩 파우더장',v:1,src:ART.powder},{k:'bar',no:3,name:'몰딩 홈바장',v:1,src:ART.bar}];
window.PH=function(t){return 'data:image/svg+xml;charset=utf-8,'+encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 160 120"><rect width="160" height="120" fill="#8fa39a"/><rect x="30" y="25" width="100" height="75" fill="'+t+'" stroke="#5b4a35" stroke-width="3"/><path d="M30 62H130M80 25V62" stroke="#5b4a35" stroke-width="3"/></svg>')};
window.HV=location.hash.slice(1)||'after';
window.STRIP=function(st2,office){return '<div class="spl" aria-label="분할시공"><div class="spl-r is-done"><b>1차 12/28</b><span>홈바장 · 파우더장</span><em>시공 끝</em></div>'+(office?'<div class="spl-r is-ask"><b>1차 12/28</b><span>시스템행거 (외주)</span><em>완료 확인 전</em></div>':'')+'<div class="spl-r is-now"><b>2차 1/6</b><span>몰딩 냉장고장</span><em>'+st2+'</em></div></div>'};
window.$=function(s){return document.querySelector(s)};window.$$=function(s){return [].slice.call(document.querySelectorAll(s))};
})();
