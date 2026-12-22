"""
どのページにも共通の小さな JavaScript(Issue #18)。

これまでページの中に直接書いていた次の処理を、assets/head.js という1つのファイルにまとめる。
ページの中に直接書いた JavaScript が無くなるほど、CSP(セキュリティヘッダー)で
'unsafe-inline' を外せるようになり、改ざんされたスクリプトを動かされにくくなる。

- Google アナリティクスの初期設定
- ウェブフォントの CSS(<link data-font media="print">)が届いたら media を all にする。
  ふつうの rel="stylesheet" だと、別のサーバーから CSS が届くまで画面が一切描かれなかった(LCP が遅い)。
  ページの中に onload="..." を書かないのは、CSP で 'unsafe-inline' を外す計画(docs/security-headers.md)のため
- 日本語以外のブラウザの人に、画面の下で英語版を案内する(日本語版のページだけ。<script data-redirect> のとき)。
  前は英語版へ自動で移していたが、日本語のページが検索に出にくくなるおそれがあるのでやめた。×で閉じると次からは出さない(localStorage の langhint)
- テーマ(明るい・暗い)の切り替え。最初は誰にでも黒で出す(サイトの顔を1つにする。運営者の決定 2026-11-10)。
  トップページのボタンで白を選んだ人には、次からも白で出す(localStorage の theme2)
- YouTube のサムネイルが読み込めないときに、別の大きさの画像に替える(<img data-thumb>)
- ヘッダーの言語切り替え(<a class="lang" data-lang>)で、選んだ言語を覚える
- ヘッダーの検索欄(<form class="hsearch">)で、トップページの検索に移る
- スマートフォンで、虫めがねのボタン(<button class="hs-btn">)を押すと検索欄を開く。html に hs を付けて、描く前から検索欄をたたんでおく
- スマートフォンのメニュー(横に動く1段)を、今いるページの項目が見える位置まで動かす。
  左端が項目の途中で切れないよう項目の頭にそろえ、続きがある側の端をぼかす(window.__edge。#330)
- パンくずの右の「共有」ボタン(<button data-share>)。スマートフォンでは共有の画面を開き、パソコンではページのリンクをコピーする
- 長いページで「ページの先頭へ戻る」ボタン(<button class="totop">)を出す
- 画像が読み込めないときに消す(<img data-gone>。書籍の表紙など)
- トップページを開いた最初の1回だけ、ロゴの動き(intro)を出す(<script data-intro>)
- トップページのメニューを特集の写真の上に重ねる html.overlay と、メニューの高さ --hdr-h を、描く前から付ける(<script data-overlay>)。
  top.js(body の最後)が届くまで重ねない形で出ると、届いたときにヒーロー全体が上に動いてしまう(レイアウトのずれ=CLS。#286)。
  ResizeObserver でメニューの高さを見続けるので、ウェブフォントでメニューが高くなってもついていく

assets/site.js(defer で読み込む)には、ページを読み終えてから動けばよい処理をまとめる。

- 開催年の帯(<nav class="rail">)を、表示中の年が見える位置まで動かす(端のそろえ・ぼかしは window.__edge。#330)
- メールアドレスのリンクを組み立てる(<a class="eml" data-u data-d>)
- 選手ページの国際大会の動画を、何本かずつのページに分ける(<section data-per>)
- 写真の拡大表示(<dialog class="plb">)と「写真をもっと見る」ボタン
- アドレスの # が閉じた欄(<details id>。開催回ページの #winners など)を指すときは、その欄を開く
- 選手一覧の検索欄(#pq)と「スタイルと階級で探す」(#pfilter)。結果は #phits に1つの列で並べる。ひらがなはカタカナに、名前の異体字(髙・﨑・德)はふつうの字にしてくらべる

- build_pages.py が assets/head.js に書き出し、すべてのページの <head> から読み込む。
  色の切り替えが画面に出る前に終わるよう、defer や async は付けない
- 中身を変えたときは HEAD_VER・SITE_VER を上げる(ブラウザに古いファイルを使わせないため)
- カレンダーの JavaScript は calendar_page.py が assets/calendar.js に書き出す
- お問い合わせフォームの JavaScript は assets/contact.js。文言・送り先は実行しない JSON としてページに置く
- index.html(トップページ)の JavaScript は、手で書いた assets/top.js にある(ビルドでは作らない)
"""
import os

HEAD_VER = "9"
SITE_VER = "5"
CONTACT_VER = "1"


def script_tag(redirect=False, intro=False):
    """index.html(手で書いたトップページ)には script_tag(redirect=True, intro=True) と同じタグを書いておく。
    HEAD_VER を上げたら index.html の番号も直す(合っていないと en_index.py がビルドを止める)"""
    return (f'<script src="/assets/head.js?v={HEAD_VER}"{" data-redirect" if redirect else ""}'
            f'{" data-intro data-overlay" if intro else ""}></script>')


# ページを読み終えてから動けばよい処理は assets/site.js にまとめ、defer で読み込む
SITE_TAG = f'<script defer src="/assets/site.js?v={SITE_VER}"></script>'


HEAD_JS = r"""(function(){
'use strict';
var d=document.documentElement,me=document.currentScript;
window.dataLayer=window.dataLayer||[];
window.gtag=function(){dataLayer.push(arguments);};
gtag('js',new Date());gtag('config','__GA_ID__');
document.addEventListener('load',function(e){var l=e.target;if(l&&l.tagName==='LINK'&&l.hasAttribute('data-font'))l.media='all';},true);
if(me&&me.hasAttribute('data-redirect'))(function(){
  // 前は英語版へ自動で移していたが、日本語のページが検索に出にくくなるおそれがあるので、画面の下に英語版の案内を出すだけにした
  try{if(localStorage.getItem('lang')||localStorage.getItem('langhint'))return;}catch(x){return;}
  var u=navigator.userAgent||'';
  if(/bot|crawl|spider|slurp|lighthouse|headless|preview|facebookexternalhit|embedly/i.test(u))return;
  var l=(navigator.languages&&navigator.languages.length?navigator.languages:[navigator.language||'']).join(',').toLowerCase();
  if(!l||/(^|,)ja/.test(l))return;
  document.addEventListener('DOMContentLoaded',function(){
    var b=document.createElement('div'),a=document.createElement('a'),x=document.createElement('button'),t=document.createElement('span');
    b.className='langhint';b.setAttribute('role','region');b.setAttribute('aria-label','Language');b.lang='en';
    b.style.cssText='position:fixed;left:12px;right:12px;bottom:12px;z-index:30;max-width:560px;margin:0 auto;display:flex;align-items:center;gap:12px;padding:10px 12px 10px 16px;border:1px solid var(--line-hi);border-radius:12px;background:var(--navy);color:var(--on-navy);font-size:14px;line-height:1.5;box-shadow:var(--shadow-hi)';
    t.textContent='This page is in Japanese.';t.style.flex='1';
    a.href='/en'+location.pathname+location.search+location.hash;a.hreflang='en';a.textContent='English version \u2192';
    a.style.cssText='color:var(--on-navy);font-weight:700;white-space:nowrap';
    a.addEventListener('click',function(){try{localStorage.setItem('lang','en');}catch(e){}});
    x.type='button';x.setAttribute('aria-label','Close');x.textContent='\u00d7';
    x.style.cssText='flex:none;width:36px;height:36px;border:0;border-radius:999px;background:transparent;color:var(--on-navy-2);font-size:22px;line-height:1;cursor:pointer';
    x.addEventListener('click',function(){try{localStorage.setItem('langhint','1');}catch(e){}b.remove();});
    b.appendChild(t);b.appendChild(a);b.appendChild(x);document.body.appendChild(b);
  });
})();
var t;
try{t=localStorage.getItem('theme2');localStorage.removeItem('theme');sessionStorage.removeItem('theme');}catch(e){}
function set(v){d.setAttribute('data-theme',v);var c=document.querySelector('meta[name="theme-color"]');if(c)c.content=v==='light'?'#0b0b0e':'#08080a';}
set(t==='light'?'light':'dark');
window.__setTheme=function(v){set(v);try{localStorage.setItem('theme2',v);}catch(e){}};
if(me&&me.hasAttribute('data-intro'))(function(){
  try{if(location.hash||location.search||sessionStorage.getItem('intro'))return;sessionStorage.setItem('intro','1');}catch(e){return;}
  if(window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches)return;
  d.classList.add('intro');
})();
if(me&&me.hasAttribute('data-overlay'))(function(){
  d.classList.add('overlay');
  var t=null,mo=null;
  function size(){d.style.setProperty('--hdr-h',t.offsetHeight+'px');}
  function grab(){
    if(t)return true;
    t=document.querySelector('.top');if(!t)return false;
    if(window.ResizeObserver)new ResizeObserver(size).observe(t);else size();
    return true;
  }
  if(window.MutationObserver){mo=new MutationObserver(function(){if(grab())mo.disconnect();});mo.observe(d,{childList:true,subtree:true});}
  document.addEventListener('DOMContentLoaded',function(){if(mo)mo.disconnect();grab();});
})();
window.thumbFail=function(i){
  var o=['mqdefault','hqdefault','default'],r=/\/vi\/([^/]+)\/([a-z]+)\.jpg/.exec(i.src);
  if(r){var n=o[o.indexOf(r[2])+1];if(n){i.src='https://i.ytimg.com/vi/'+r[1]+'/'+n+'.jpg';return;}}
  i.remove();
};
document.addEventListener('error',function(ev){
  var i=ev.target;
  if(!i||i.tagName!=='IMG')return;
  if(i.hasAttribute('data-thumb'))thumbFail(i);
  else if(i.hasAttribute('data-gone'))i.remove();
},true);
d.classList.add('hs');
document.addEventListener('click',function(ev){
  var b=ev.target.closest&&ev.target.closest('.hs-btn');
  if(!b)return;
  var f=document.getElementById('hsearch');if(!f)return;
  var o=f.classList.toggle('open');b.setAttribute('aria-expanded',o?'true':'false');
  if(o)f.q.focus();
});
document.addEventListener('click',function(ev){
  var b=ev.target.closest&&ev.target.closest('[data-share]');
  if(!b)return;
  var c=document.querySelector('link[rel="canonical"]'),u=c&&c.href||location.href.split('#')[0],en=d.lang==='en',s=b.querySelector('span');
  if(navigator.share){navigator.share({title:document.title,url:u}).catch(function(){});return;}
  function say(t){s.textContent=t;b.classList.add('ok');setTimeout(function(){s.textContent=en?'Share':'共有';b.classList.remove('ok');},2400);}
  if(navigator.clipboard&&navigator.clipboard.writeText)navigator.clipboard.writeText(u).then(function(){say(en?'Link copied':'リンクをコピーしました');},function(){window.prompt(en?'Copy this link':'このリンクをコピーしてください',u);});
  else window.prompt(en?'Copy this link':'このリンクをコピーしてください',u);
});
// 横に動く帯(メニュー・開催年の帯)。左端が項目の途中で切れるときは、その項目の頭が見える位置まで戻す
// (今の項目が右端からはみ出すときは戻さない)。続きがある側に fade-l・fade-r を付け、CSS で端をぼかす。#330
window.__edge=function(n,c){
  if(!n||n.scrollWidth<=n.clientWidth+1)return;
  var F=24,nr=n.getBoundingClientRect(),k=n.children;
  if(n.scrollLeft>1)for(var i=0;i<k.length;i++){
    var r=k[i].getBoundingClientRect(),x=r.left-nr.left;
    if(r.right-nr.left<=F)continue;
    if(x<F){var dx=F-x,cr=c&&c.getBoundingClientRect();if(!cr||cr.right+dx<=nr.right-F)n.scrollLeft=Math.max(0,n.scrollLeft-dx);}
    break;
  }
  var f=function(){n.classList.toggle('fade-l',n.scrollLeft>2);n.classList.toggle('fade-r',n.scrollLeft+n.clientWidth<n.scrollWidth-2);};
  f();n.addEventListener('scroll',f,{passive:true});window.addEventListener('resize',f);
};
document.addEventListener('DOMContentLoaded',function(){
  var n=document.querySelector('.topnav'),c=n&&n.querySelector('[aria-current]');
  if(c&&n.scrollWidth>n.clientWidth){var nr=n.getBoundingClientRect(),cr=c.getBoundingClientRect();if(cr.right>nr.right-40)n.scrollLeft=cr.left-nr.left-(nr.width-cr.width)/2;}
  if(n&&c)window.__edge(n,c);
  var b=document.createElement('button'),on=false;
  b.type='button';b.className='totop';b.setAttribute('aria-label',d.lang==='en'?'Back to top':'ページの先頭へ戻る');
  b.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 14.5l6-6 6 6"/></svg>';
  document.body.appendChild(b);
  function chk(){var v=window.scrollY>window.innerHeight*1.5;if(v!==on){on=v;b.classList.toggle('on',v);}}
  window.addEventListener('scroll',chk,{passive:true});chk();
  b.addEventListener('click',function(){
    var calm=window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches;
    window.scrollTo({top:0,behavior:calm?'auto':'smooth'});
  });
});
document.addEventListener('click',function(ev){
  var a=ev.target.closest&&ev.target.closest('a.lang[data-lang]');
  if(!a)return;
  try{localStorage.setItem('lang',a.getAttribute('data-lang'));}catch(x){}
  a.href=a.getAttribute('href').split('#')[0]+location.hash;
});
document.addEventListener('submit',function(ev){
  var f=ev.target;
  if(!f.classList||!f.classList.contains('hsearch'))return;
  ev.preventDefault();
  var v=f.q.value.trim();
  if(!v){f.q.focus();return;}
  location.href=f.action+'#q='+encodeURIComponent(v);
});
})();
"""


SITE_JS = r"""(function(){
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
"""


def contact_tags(formspree_id, email_user, email_domain, text):
    """お問い合わせフォームの設定(実行しない JSON)と、動かす処理(assets/contact.js)を読み込むタグ"""
    import json
    conf = {"formspree": formspree_id, "u": email_user, "d": email_domain, "t": text}
    return ('<script type="application/json" id="c-conf">' + json.dumps(conf, ensure_ascii=False).replace("</", "<\\/") + "</script>"
            f'<script src="/assets/contact.js?v={CONTACT_VER}"></script>')


CONTACT_JS = r"""(function(){
  var conf; try{ conf = JSON.parse(document.getElementById("c-conf").textContent); }catch(x){ return; }
  var T = conf.t, FORMSPREE_ID = conf.formspree, TO = [conf.u, conf.d].join("@");
  function f(k, o){ return T[k].replace(/\{(\w+)\}/g, function(_, x){ return o && x in o ? o[x] : ""; }); }
  var form = document.getElementById("contact-form"), result = document.getElementById("c-result"),
      btn = document.getElementById("c-send"), em = document.getElementById("c-email"), composing = false;
  if (!form) return;
  function half(s){
    return s.replace(/[\uFF01-\uFF5E]/g, function(c){ return String.fromCharCode(c.charCodeAt(0) - 0xFEE0); })
            .replace(/[\u3000\s]/g, "").replace(/[\u30fc\uff0d\u2015\u2010]/g, "-");
  }
  em.addEventListener("compositionstart", function(){ composing = true; });
  em.addEventListener("compositionend", function(){ composing = false; em.value = half(em.value); });
  em.addEventListener("input", function(){ if (!composing) em.value = half(em.value); });
  em.addEventListener("blur", function(){ em.value = half(em.value); });
  try{ var q = new URLSearchParams(location.search), o = form.kind.querySelector('option[data-k="' + q.get("kind") + '"]');
    if (o) { o.selected = true; var pg = q.get("page"); if (pg && /^\/[\w\-\/%.\u3040-\u30ff\u4e00-\u9fff]*$/.test(pg) && !form.message.value) form.message.value = T.page + location.origin + pg + "\n"; } }catch(x){}
  function show(t, msg){ result.className = "cresult " + t; result.textContent = msg; }
  form.addEventListener("submit", function(ev){
    ev.preventDefault();
    var name = form.name.value.trim(), email = half(form.email.value.trim()),
        kind = form.kind.value, msg = form.message.value.trim(), o = {name: name, email: email, kind: kind, msg: msg, to: TO};
    form.email.value = email;
    if (!name || !email || !msg){ show("ng", f("required", o)); return; }
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)){ show("ng", f("format", o)); return; }
    if (!FORMSPREE_ID){
      location.href = "mailto:" + TO + "?subject=" + encodeURIComponent(f("subject", o)) + "&body=" + encodeURIComponent(f("body", o));
      show("ok", f("mailapp", o));
      return;
    }
    btn.disabled = true; btn.textContent = f("sending", o);
    fetch("https://formspree.io/f/" + encodeURIComponent(FORMSPREE_ID), {method: "POST", headers: {"Accept": "application/json"}, body: new FormData(form)})
      .then(function(r){
        if (r.ok){ form.reset(); show("ok", f("sent", o)); }
        else { show("ng", f("failed", o)); }
      })
      .catch(function(){ show("ng", f("network", o)); })
      .then(function(){ btn.disabled = false; btn.textContent = f("send", o); });
  });
})();
"""


def write_asset(root, ga_id):
    with open(os.path.join(root, "assets", "head.js"), "w", encoding="utf-8") as f:
        f.write(HEAD_JS.replace("__GA_ID__", ga_id))
    with open(os.path.join(root, "assets", "site.js"), "w", encoding="utf-8") as f:
        f.write(SITE_JS)
    with open(os.path.join(root, "assets", "contact.js"), "w", encoding="utf-8") as f:
        f.write(CONTACT_JS)
