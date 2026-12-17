(function(){
  function data(id){ try{ return JSON.parse(document.getElementById(id).textContent); }catch(x){ return null; } }
  var EV = data("cal-ev") || [], T = data("cal-t"), MON = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
  function t(k, o){ return T[k].replace(/\{(\w)\}/g, function(_, x){ return x === "M" ? MON[o.m - 1] : o[x]; }); }
  var grid = document.getElementById("cal-grid"), title = document.getElementById("cal-title"),
      list = document.getElementById("cal-list"), ltitle = document.getElementById("cal-listtitle"),
      allBtn = document.getElementById("cal-all");
  function pad(n){ return (n < 10 ? "0" : "") + n; }
  function ymd(d){ return d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate()); }
  function esc(s){ return String(s).replace(/[&<>"]/g, function(c){ return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]; }); }
  var now = new Date(Date.now() + (9 * 60 + new Date().getTimezoneOffset()) * 60000); // 日本時間
  var today = ymd(now), cur, sel = null;
  function kind(x){ return x.fc ? (x.fc === "intl" ? "intl" : "fc") : x.st === "cancelled" ? "can" : x.vid ? "vid" : x.st === "held" ? "held" : "sch"; }
  function md(s, e, mo){
    if (mo) return t("mo", {m: +s.slice(5,7)});
    var a = (+s.slice(5,7)) + "/" + (+s.slice(8,10));
    if (e && e !== s) a += T.dash + (e.slice(0,7) !== s.slice(0,7) ? (+e.slice(5,7)) + "/" : "") + (+e.slice(8,10));
    return a;
  }
  function link(x, inner){
    if (!x.u) return inner;
    return '<a href="' + esc(x.u) + '"' + (x.x ? ' target="_blank" rel="noopener"' : '') + '>' + inner + (x.x ? ' ↗' : '') + '</a>';
  }
  // 日にちが未定(○月中)の大会はマスには出さず、月の一覧にだけ出す
  function onDay(d){ return EV.filter(function(x){ return !x.m && x.s <= d && d <= x.e; }); }
  function render(){
    var y = cur.getFullYear(), m = cur.getMonth();
    title.textContent = t("ym", {y: y, m: m + 1});
    history.replaceState(null, "", "#" + y + "-" + pad(m + 1));
    var html = "", wd = T.wd;
    // 曜日の見出しと1週ごとに role="row" で囲む(読み上げで表として読めるように。見た目は CSS の display:contents で今の7列のまま)
    html += '<div class="cal-row" role="row">';
    for (var i = 0; i < 7; i++) html += '<div class="wd' + (i === 0 ? " sun" : i === 6 ? " sat" : "") + '" role="columnheader">' + wd[i] + '</div>';
    html += '</div>';
    var first = new Date(y, m, 1), start = new Date(y, m, 1 - first.getDay());
    var weeks = Math.ceil((first.getDay() + new Date(y, m + 1, 0).getDate()) / 7);
    for (var k = 0; k < weeks * 7; k++){
      if (k % 7 === 0) html += '<div class="cal-row" role="row">';
      var d = new Date(start.getFullYear(), start.getMonth(), start.getDate() + k), ds = ymd(d), out = d.getMonth() !== m;
      var evs = out ? [] : onDay(ds);
      var cls = "day" + (out ? " out" : "") + (ds === today ? " today" : "") + (ds === sel ? " sel" : "") +
                (d.getDay() === 0 ? " sun" : d.getDay() === 6 ? " sat" : "");
      var chips = evs.slice(0, 3).map(function(x){
        return x.u ? '<a class="chip ' + kind(x) + '" href="' + esc(x.u) + '"' + (x.x ? ' target="_blank" rel="noopener"' : '') + ' title="' + esc(x.n) + '">' + esc(x.n) + '</a>'
                   : '<span class="chip ' + kind(x) + '" title="' + esc(x.n) + '">' + esc(x.n) + '</span>';
      }).join("");
      if (evs.length > 3) chips += '<span class="cal-more">' + t("more", {n: evs.length - 3}) + '</span>';
      var dots = '<span class="dots">' + evs.slice(0, 4).map(function(x){ return '<i class="' + kind(x) + '"></i>'; }).join("") + '</span>';
      html += '<div class="' + cls + '" data-d="' + ds + '"' + ' role="gridcell"' + (out ? "" : ' tabindex="0" aria-label="' + t("cell", {m: d.getMonth() + 1, d: d.getDate(), n: evs.length}) + '"') + '><span class="dn">' + d.getDate() + '</span>' + chips + dots + '</div>';
      if (k % 7 === 6) html += '</div>';
    }
    grid.innerHTML = html;
    renderList();
  }
  function renderList(){
    var y = cur.getFullYear(), m = cur.getMonth(), from = y + "-" + pad(m + 1) + "-01", to = y + "-" + pad(m + 1) + "-31";
    var evs = sel ? onDay(sel) : EV.filter(function(x){ return x.s <= to && x.e >= from; });
    ltitle.textContent = sel ? t("day", {m: +sel.slice(5,7), d: +sel.slice(8,10)}) : t("month", {n: evs.length});
    allBtn.hidden = !sel;
    list.innerHTML = evs.length ? evs.map(function(x){
      var k = kind(x), badge = T[k === "sch" && x.up ? "up" : k];
      return '<li class="' + k + '"><span class="cd">' + md(x.s, x.e, x.m) + (x.d ? '<small>' + T.derived + '</small>' : "") + '</span><span class="cn">' +
             link(x, esc(x.n)) + '<small>' + esc(x.v) + '</small>' + (x.nt ? '<small class="fcn">' + esc(x.nt) + '</small>' : '') +
             (x.gc ? '<span class="addc"><a href="' + esc(x.gc) + '" target="_blank" rel="noopener">' + T.gc + '</a><a href="' + esc(x.ic) + '" download>' + T.ic + '</a></span>' : '') +
             '</span><span class="cb">' + badge + '</span></li>';
    }).join("") : '<li class="cal-empty">' + (sel ? T.noday : T.nomonth) + '</li>';
  }
  // 今週・来週の大会(calendar_page.py の soon_rows・soon_item と同じ形)。書き込んだ日と今日が違っても、今日の日付で描き直す
  function soonItem(x){
    var live = x.s <= today && today <= x.e, k = kind(x), badge = live ? T.live : T[k === "sch" && x.up ? "up" : k];
    var d = new Date(+x.s.slice(0,4), +x.s.slice(5,7) - 1, +x.s.slice(8,10));
    var inner = '<span class="cs-d"><b>' + (+x.s.slice(5,7)) + '/' + (+x.s.slice(8,10)) + '</b><i>' + T.wd[d.getDay()] + '</i>' +
      (x.e !== x.s ? '<small>' + T.dash + (+x.e.slice(5,7)) + '/' + (+x.e.slice(8,10)) + '</small>' : '') + '</span>' +
      '<span class="cs-n">' + esc(x.n) + (x.x ? ' ↗' : '') + '<small>' + esc(x.v) + '</small></span><span class="cs-b">' + badge + '</span>';
    var cls = "cs " + (live ? "live" : k);
    return x.u ? '<li><a class="' + cls + '" href="' + esc(x.u) + '"' + (x.x ? ' target="_blank" rel="noopener"' : '') + '>' + inner + '</a></li>'
               : '<li><div class="' + cls + '">' + inner + '</div></li>';
  }
  function renderSoon(){
    var box = document.getElementById("cal-soon"); if (!box) return;
    var sun = new Date(now.getFullYear(), now.getMonth(), now.getDate() - now.getDay()), h = '<h2 id="cal-soon-h">' + T.soonh + '</h2>';
    [0, 1].forEach(function(i){
      var a = ymd(new Date(sun.getFullYear(), sun.getMonth(), sun.getDate() + 7 * i)), b = ymd(new Date(sun.getFullYear(), sun.getMonth(), sun.getDate() + 7 * i + 6));
      var evs = EV.filter(function(x){ return !x.m && x.st !== "cancelled" && x.e >= today && x.s <= b && x.e >= a && !(i === 1 && x.s < a); });
      h += '<h3>' + (i ? T.next : T["this"]) + '<small>' + md(a, b) + '</small></h3>' +
           (evs.length ? '<ul class="cs-list">' + evs.map(soonItem).join("") + '</ul>' : '<p class="cs-empty">' + T.soonnone + '</p>');
    });
    box.innerHTML = h;
  }
  renderSoon();
  grid.addEventListener("click", function(ev){
    if (ev.target.closest("a")) return;
    var c = ev.target.closest(".day"); if (!c || c.classList.contains("out")) return;
    sel = (sel === c.dataset.d) ? null : c.dataset.d; render();
  });
  grid.addEventListener("keydown", function(ev){
    if (ev.key === "Enter" || ev.key === " "){ var c = ev.target.closest(".day"); if (c){ ev.preventDefault(); c.click(); } }
  });
  function move(n){ cur = new Date(cur.getFullYear(), cur.getMonth() + n, 1); sel = null; render(); }
  document.getElementById("cal-prev").onclick = function(){ move(-1); };
  document.getElementById("cal-next").onclick = function(){ move(1); };
  document.getElementById("cal-today").onclick = function(){ cur = new Date(now.getFullYear(), now.getMonth(), 1); sel = null; render(); };
  allBtn.onclick = function(){ sel = null; render(); };
  var h = /^#(\d{4})-(\d{2})$/.exec(location.hash);
  cur = h ? new Date(+h[1], +h[2] - 1, 1) : new Date(now.getFullYear(), now.getMonth(), 1);
  render();
})();
