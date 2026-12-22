(function(){
'use strict';
var each=function(sel,f){[].forEach.call(document.querySelectorAll(sel),f);};
each('nav.rail',function(r){
  var c=r.querySelector('[aria-current]');
  if(c)r.scrollLeft=Math.max(0,c.offsetLeft-r.clientWidth/2+c.offsetWidth/2);
  if(window.__edge)window.__edge(r,c);
});
each('a.eml[data-u][data-d]',function(a){
  a.href='mailto:'+a.dataset.u+'@'+a.dataset.d;a.textContent=a.dataset.u+'@'+a.dataset.d;
});
each('section[data-per]',function(s){
  var l=s.querySelector('.vlist');if(!l)return;
  var it=[].slice.call(l.children),n=+s.dataset.per,pg=Math.ceil(it.length/n),nav=document.createElement('nav');
  if(pg<2)return;
  nav.className='pager';nav.setAttribute('aria-label',s.dataset.label);
  function show(k,go){
    it.forEach(function(x,i){x.hidden=i<k*n||i>=(k+1)*n;});
    var h='<button type="button" data-k="'+(k-1)+'"'+(k?'':' disabled')+' aria-label="'+s.dataset.prev+'">‹</button>';
    for(var i=0;i<pg;i++)h+='<button type="button" data-k="'+i+'"'+(i==k?' aria-current="page"':'')+'>'+(i+1)+'</button>';
    h+='<button type="button" data-k="'+(k+1)+'"'+(k<pg-1?'':' disabled')+' aria-label="'+s.dataset.next+'">›</button>';
    h+='<span class="pg-n">'+s.dataset.range.replace('{a}',k*n+1).replace('{b}',Math.min((k+1)*n,it.length))+'</span>';
    nav.innerHTML=h;if(go)s.scrollIntoView({block:'start'});
  }
  nav.addEventListener('click',function(ev){var b=ev.target.closest('button');if(b&&!b.disabled)show(+b.dataset.k,1);});
  l.after(nav);show(0);
});
each('dialog.plb',function(d){
  var g=d.previousElementSibling,mb=g.querySelector('.pshow');
  if(mb)mb.addEventListener('click',function(){[].forEach.call(g.querySelectorAll('.pgrid li[hidden]'),function(li){li.hidden=false;});mb.remove();});
  if(!d.showModal)return;
  var as=[].slice.call(g.querySelectorAll('.pgrid a')),im=d.querySelector('img'),fc=d.querySelector('figcaption'),i=0,x0=null;
  function show(k){
    i=(k+as.length)%as.length;var a=as[i],t=a.querySelector('img');
    im.src=a.getAttribute('data-full');im.alt=t.alt;fc.textContent=a.getAttribute('data-cap')||'';
    var cr=a.getAttribute('data-credit');
    if(cr){var sp=document.createElement('span');sp.className='pcredit';sp.textContent=cr;fc.appendChild(sp);}
    d.classList.toggle('one',as.length<2);
  }
  as.forEach(function(a,k){a.addEventListener('click',function(ev){ev.preventDefault();show(k);d.showModal();});});
  d.querySelector('.plb-x').addEventListener('click',function(){d.close();});
  d.querySelector('.plb-p').addEventListener('click',function(){show(i-1);});
  d.querySelector('.plb-n').addEventListener('click',function(){show(i+1);});
  d.addEventListener('click',function(ev){if(ev.target===d||ev.target.tagName==='FIGURE')d.close();});
  d.addEventListener('keydown',function(ev){if(ev.key==='ArrowLeft')show(i-1);if(ev.key==='ArrowRight')show(i+1);});
  d.addEventListener('touchstart',function(ev){x0=ev.touches[0].clientX;},{passive:true});
  d.addEventListener('touchend',function(ev){if(x0===null)return;var dx=ev.changedTouches[0].clientX-x0;x0=null;if(Math.abs(dx)>50)show(dx<0?i+1:i-1);});
  d.addEventListener('close',function(){im.removeAttribute('src');});
});
(function(){
function op(){var d=location.hash.length>1&&document.getElementById(location.hash.slice(1));if(d&&d.tagName==='DETAILS'){for(var x=d;x;x=x.parentElement)if(x.tagName==='DETAILS')x.open=true;d.scrollIntoView({block:'start'});}}
op();window.addEventListener('hashchange',op);
})();
(function(){
var q=document.getElementById('pq'),c=document.getElementById('pcount');
if(!q||!c)return;
var items=[].slice.call(document.querySelectorAll('#plist li')),found=document.getElementById('pfound'),out=document.getElementById('phits'),
  mb=document.getElementById('pmorebtn'),cb=document.getElementById('pclear'),box=document.getElementById('pfilter'),main=document.getElementById('content');
if(!found||!out||!mb||!cb||!main)return;
var btns=box?[].slice.call(box.querySelectorAll('button')):[],cls='',hits=[],shown=0,STEP=50;
function n(s){
  s=(s||'').replace(/\u309b/g,'\u3099').replace(/\u309c/g,'\u309a').normalize('NFKC').toLowerCase();
  s=s.replace(/[\u3041-\u3096]/g,function(c){return String.fromCharCode(c.charCodeAt(0)+0x60);});
  s=s.replace(/[\u9ad9\ufa11\u5fb7]/g,function(c){return {'\u9ad9':'\u9ad8','\ufa11':'\u5d0e','\u5fb7':'\u5fb3'}[c];});
  return s.replace(/[\s\u30fb\uff65]/g,'');
}
items.forEach(function(li,i){li._k=n(li.getAttribute('data-k'));li._i=i;li._y=+li.getAttribute('data-y')||0;li._r=+li.getAttribute('data-r')||0;});
// 絞った結果は、所属ごとでなく1つの列にする。行は #plist から写し、所属の名前を足す
function add(){
  hits.slice(shown,shown+STEP).forEach(function(li){
    var r=li.cloneNode(true),g=li.closest('.pgroup'),b=r.querySelector('.ob');
    if(g&&b){
      var s=document.createElement('span');s.className='ov pc';s.textContent=g.querySelector('.pg-n').textContent;
      b.insertBefore(s,b.children[1]||null);
    }
    out.appendChild(r);
  });
  shown=Math.min(shown+STEP,hits.length);
  mb.hidden=shown>=hits.length;
}
function has(li){return (' '+(li.getAttribute('data-c')||'')+' ').indexOf(' '+cls+(cls.length>1?' ':''))>=0;}
function run(){
  var t=n(q.value),on=!!(t||cls);
  hits=on?items.filter(function(li){return (!t||li._k.indexOf(t)>=0)&&(!cls||has(li));}):[];
  hits.sort(function(a,b){return b._y-a._y||b._r-a._r||a._i-b._i;});
  out.textContent='';shown=0;add();
  found.hidden=!on;main.classList.toggle('px-on',on);
  btns.forEach(function(b){var k=b.getAttribute('data-c');b.setAttribute('aria-pressed',String(k===cls||(k.length===1&&k===cls.charAt(0))));});
  if(box){
    [].forEach.call(box.querySelectorAll('.pf-w'),function(w){w.hidden=w.getAttribute('data-s')!==cls.charAt(0);});
    box.querySelector('.pf-n').hidden=!cls;
  }
  c.textContent=on?(hits.length?c.dataset.hit.replace('{n}',hits.length):c.dataset.none):c.dataset.all.replace('{n}',items.length);
  var a=[];if(t)a.push('q='+encodeURIComponent(q.value));if(cls)a.push('c='+cls);
  try{history.replaceState(null,'',a.length?'#'+a.join('&'):location.pathname);}catch(x){}
}
btns.forEach(function(b){b.addEventListener('click',function(){
  var k=b.getAttribute('data-c');
  cls=k.length===1?(cls.charAt(0)===k?'':k):(cls===k?k.charAt(0):k);run();
});});
mb.addEventListener('click',function(){var i=shown;add();var x=out.children[i];if(x)x.querySelector('a').focus();});
cb.addEventListener('click',function(){q.value='';cls='';run();q.focus();});
// アドレスの #q=(言葉)・#c=(スタイルと階級)。階級はボタンにあるものだけ受け付ける
var h=location.hash,m=/[#&]q=([^&]*)/.exec(h);if(m){try{q.value=decodeURIComponent(m[1]);}catch(x){}}
m=/[#&]c=([FGW]\d*)/.exec(h);if(m&&btns.some(function(b){return b.getAttribute('data-c')===m[1];}))cls=m[1];
q.addEventListener('input',run);run();
})();
})();
