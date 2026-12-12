"""
大会の特設ページ(/special/<名前>/)。日本語版だけ。最初は天皇杯 2026(運営者の依頼 2026-12-12)。

1ページに、その大会についてこのサイトが持っているものをまとめる。
  - 日程・会場・大会の案内(日本レスリング協会の大会ページ)と、開催回ページへのリンク
  - 前回の優勝者(歴代優勝者の表 ctx["champions"] から。名前を載せない人の決まりも同じ)
  - 連覇がかかる選手(前回の優勝者のうち、同じ大会で続けて優勝している人)
  - 世界選手権メダリスト(その年の世界選手権でメダルを取った、選手ページがある人。出場するとは書かない)
  - 試合の配信(日ごと)、結果(速報)とニュース(あれば)、歴代優勝者へのリンク
高校生以下の選手は、選手ページへのリンクも見出しも出さない(名前は歴代優勝者の表と同じく「—」)。
新しい大会の特設ページは SPECIALS に1行足す。PR ムービーは assets/video/ に置き、SPECIALS の video・poster に書く。
"""
from collections import defaultdict

import i18n
from i18n import N, U
import champions as C
import players as P

# 出場人数・シード・日程は special_data/<名前>.json(高校・中学の選手の名前は入れていない)。
# 特設ページ:名前(URL)→ 開催回ID・見出し・世界選手権の年・頭に敷く前回大会の写真(大人の選手が写っているもの)
SPECIALS = {
    "tenno-cup-2026": {"event": "wre-2026-tenno-cup-1224", "title": "天皇杯 2026 特集", "worlds": "2026",
                       "hero": "tenno-cup-2025-16.jpg",
                       # 「注目」の印(サイトの成績データに無いものだけ手で書く。出典を確かめたもの)。名前 → [(印, 出典URL)]
                       "extra_badges": {"小野 正之助": [("世界王者 2024", "https://uww.org/article/world-championships-sadulaev-caps-golden-return-92kg-title")]},
                       # 「注目」に出す成績:世界王者・パリ五輪代表・前回大会の優勝・この大会の前の明治杯の優勝(運営者の指示)
                       "meiji": "meiji-cup",
                       "video": "/assets/video/tenno-cup-2026-pv.mp4", "poster": "/assets/video/tenno-cup-2026-pv.jpg"},
}
WEEK = "月火水木金土日"
SHORT = {"フリースタイル": "フリー", "グレコローマン": "グレコ", "女子": "女子"}


def for_event(event_id):
    """その開催回の特設ページ (URL, 見出し)。無ければ None(開催回ページ・大会ページから特設ページへのリンクに使う)"""
    for key, cfg in SPECIALS.items():
        if cfg["event"] == event_id:
            return f"/special/{key}/", cfg["title"]
    return None


def load_data(ctx, key):
    """special_data/<名前>.json(出場人数・シード・日程。_work/special/ のスクリプトで協会の PDF から作る)。無ければ None"""
    import json
    import os
    path = os.path.join(ctx.get("root") or ".", "special_data", key + ".json")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def day_label(d):
    import datetime
    y, m, dd = map(int, d.split("-"))
    return f"{m}月{dd}日({WEEK[datetime.date(y, m, dd).weekday()]})"


def streaks(ev, ctx):
    """前回の優勝者のうち、この大会で続けて優勝している人。[(スタイル, 階級, 優勝者, 続けて優勝した回数)](2回以上だけ)"""
    t = ctx.get("champions", {}).get(ev["series"])
    prev = C.previous_winners(ev, ctx)
    if not t or not prev:
        return []
    y, groups = prev

    def won(st, year, w):
        """その年に同じ人(選手IDか名前)がそのスタイルで優勝しているか(階級は問わない)"""
        for ws in (t.get(st) or {}).get(year, {}).values():
            for x in ws:
                if (w["id"] and x["id"] == w["id"]) or (not w["id"] and x["name"] == w["name"]):
                    return True
        return False

    out = []
    for st, ws in groups:
        for wcls, winners in ws:
            for w in winners:
                name, _ = C.shown_winner(w, ctx)
                if not name:
                    continue
                n, year = 1, y - 1
                while won(st, year, w):
                    n, year = n + 1, year - 1
                if n >= 2:
                    out.append((st, wcls, w, n))
    return sorted(out, key=lambda x: -x[3])


def world_medalists(year, ctx):
    """その年の世界選手権でメダル(1〜3位)を取った、選手ページがある人。[(選手, 成績の行)]"""
    out = []
    for p in ctx.get("players", []):
        for r in p["results"]:
            if r.get("大会名") == "世界選手権" and r.get("開催年") == year and r.get("成績") in ("1位", "2位", "3位"):
                out.append((p, r))
    return sorted(out, key=lambda x: (x[1]["成績"], P.style_key(x[1].get("スタイル", "")), P.weight_key(x[1].get("階級", ""))))


def badges(p, prev_id, meiji_id, e, weight=""):
    """選手の「注目」の印。[(文字, 出典URL or "")]。世界王者(年)・パリ五輪代表(メダル)・前回大会の優勝・明治杯の優勝"""
    out = []
    worlds = sorted({r.get("開催年", "") for r in p["results"] if r.get("大会名") == "世界選手権" and r.get("成績") == "1位"})
    if worlds:
        out.append(("世界王者 " + "・".join(worlds), ""))
    paris = [r for r in p["results"] if r.get("大会名") == "オリンピック(パリ)"]
    if paris:
        md = {"1位": "金", "2位": "銀", "3位": "銅"}.get(paris[0].get("成績", ""))
        out.append(("パリ五輪 " + md if md else "パリ五輪代表", ""))
    for eid, word in ((prev_id, "前回"), (meiji_id, "明治杯")):
        won = [r for r in p["results"] if eid and r.get("開催回ID") == eid and r.get("成績") == "1位"]
        if won:
            w = won[0].get("階級", "")
            out.append((f"{word} {w} 優勝" if w and w != weight else f"{word} 優勝", ""))
    return out


def more_badges(p, ids, weight, year):
    """シードがいない階級だけで使う、もう一段広い「注目」の印。[(文字, 出典URL or "", 段)]。段 2 が先、3 が後。
    ids = {"prev": 前回の開催回ID, "prev2": 前々回の開催回ID, "meiji": この大会の前の明治杯の開催回ID, "prev2_year": 前々回の年}"""
    out = []

    def wl(r):
        w = r.get("階級", "")
        return f" {w}" if w and w != weight else ""
    for r in p["results"]:
        eid, rank, comp, y = r.get("開催回ID"), r.get("成績"), r.get("大会名"), r.get("開催年", "")
        if eid and eid == ids.get("prev2") and rank == "1位":
            out.append((f'{ids["prev2_year"]}年{wl(r)} 優勝', "", 2))
        for key, word in (("prev", "前回"), ("meiji", "明治杯")):
            if eid and eid == ids.get(key) and rank in ("2位", "3位"):
                out.append((f"{word}{wl(r)} {rank}", "", 2 if rank == "2位" else 3))
        if comp == "世界選手権" and y == str(year) and rank in ("2位", "3位"):
            out.append((f"世界選手権 {'銀' if rank == '2位' else '銅'} {y}", "", 2))
        if comp in ("アジア選手権", "U23世界選手権") and rank == "1位" and y >= str(year - 1):
            out.append((f"{'アジア王者' if comp == 'アジア選手権' else 'U23世界王者'} {y}", "", 2))
    return out


def badge_html(bs, e):
    return "".join(f'<i class="sp-bd">{e(t)}</i>' if not u else
                   f'<a class="sp-bd" href="{e(u)}" target="_blank" rel="noopener">{e(t)}</a>' for t, u in bs)


def page(key, cfg, ctx, bp):
    import datetime
    import photo_gallery
    e = bp.e
    ev = ctx["events_by_id"].get(cfg["event"])
    if not ev:
        return None
    s = ctx["S"][ev["series"]]
    path = f"/special/{key}/"
    title = cfg["title"]
    days = []
    if ev.get("start") and ev.get("end"):
        d0, d1 = (datetime.date.fromisoformat(ev[k][:10]) for k in ("start", "end"))
        days = [(d0 + datetime.timedelta(days=i)).isoformat() for i in range((d1 - d0).days + 1)]
    when = (day_label(days[0]) + "〜" + day_label(days[-1])) if days else ""
    venue = N(ev.get("venue") or "")
    slug = ctx["slugs"].get(ev["id"])
    ev_href = U(f"/events/{slug}/") if slug else ""
    srcs = [x["url"] for x in ev.get("sources", []) if x.get("url")]
    # 前回大会の写真(写真ページに載せているもの)
    prev = C.previous_winners(ev, ctx)
    prev_year = prev[0] if prev else ev["year"] - 1
    prev_ev = next((x for x in ctx["events_by_series"].get(ev["series"], []) if x.get("year") == prev_year), None)
    prev_path = f"/events/{ctx['slugs'][prev_ev['id']]}/" if prev_ev and prev_ev["id"] in ctx["slugs"] else ""
    photos = ctx.get("photos_by_page", {}).get(prev_path) or []
    hero_ph = next((p for p in photos if p["file"] == cfg.get("hero")), photos[0] if photos else None)
    data = load_data(ctx, key)
    ws = data["weights"] if data else []
    finals, semis = defaultdict(list), defaultdict(list)
    for w in ws:
        if w.get("final"):
            finals[w["final"]].append(w)
        if w.get("semi"):
            semis[w["semi"]].append(w)
    # 決勝の日が分からない階級(組み合わせ表がまだ無い・表の日付が大会の期間から外れている・総当たりの表で日付を読み取っていない)
    tbd = [w for w in ws if not w.get("final")]
    # 両方のスタイルに出る選手(出場選手の一覧で、2つ以上のスタイルに名前がある大人の選手)。名前(空白なし)→ [(スタイル, 階級)]
    styles_of = defaultdict(list)
    for w in ws:
        for x in w.get("entrants", []):
            styles_of[x["name"].replace(" ", "")].append((w["style"], w["weight"]))

    def also(name, w):
        """ほかのスタイルにも出る選手の印。[("グレコ72kgにも出場", "")]"""
        return [(f"{SHORT[st]}{wt}にも出場", "") for st, wt in styles_of.get(name.replace(" ", ""), []) if st != w["style"]]
    by_name = {P.pname(p).replace(" ", "").replace("\u3000", ""): p for p in ctx.get("players", [])}
    meiji_ev = next((x for x in ctx["events_by_series"].get(cfg.get("meiji", ""), []) if x.get("year") == ev["year"]
                     and (x.get("start") or "") < (ev.get("start") or "")), None)
    prev_id, meiji_id = (prev_ev or {}).get("id"), (meiji_ev or {}).get("id")
    prev2_ev = next((x for x in ctx["events_by_series"].get(ev["series"], []) if x.get("year") == prev_year - 1), None)
    more_ids = {"prev": prev_id, "prev2": (prev2_ev or {}).get("id"), "meiji": meiji_id, "prev2_year": prev_year - 1}

    def player_badges(name, weight=""):
        p = by_name.get(name.replace(" ", ""))
        bs = badges(p, prev_id, meiji_id, e, weight) if p else []
        return p, bs + cfg.get("extra_badges", {}).get(name, [])
    st_list = streaks(ev, ctx)
    wm = world_medalists(cfg["worlds"], ctx)
    n_prev = sum(1 for _, ws in (prev[1] if prev else []) for _, xs in ws for x in xs if C.shown_winner(x, ctx)[0])
    desc = (f"{N(ev.get('name') or s['name'])}({when}・{venue})の特集。前回の優勝者、連覇がかかる選手、世界選手権メダリスト、"
            "前回大会の写真、試合の配信と結果を Japan Wrestling Channel がまとめています。")
    crumbs = [("トップ", "/"), ("大会一覧", "/events/"), (N(s["name"]), f"/events/{s['id']}/"), (title, None)]
    jsonld = {"@context": "https://schema.org", "@graph": [bp.breadcrumb_ld(crumbs), {
        "@type": "SportsEvent", "name": N(ev.get("name") or s["name"]), "sport": "Wrestling",
        "startDate": ev.get("start"), "endDate": ev.get("end"), "url": bp.SITE + U(path),
        "eventStatus": "https://schema.org/EventScheduled",
        "location": {"@type": "Place", "name": venue, "address": {"@type": "PostalAddress", "addressCountry": "JP"}}}]}
    og = (bp.SITE + hero_ph["full"]) if hero_ph else ""
    h = bp.head(f"{title}|{bp.SITE_NAME}", desc, path, og, jsonld, ctx["css"], alternates=False)
    # 頭:前回大会の写真を全面に敷き、大会名・日程・開幕までの日数を大きく出す(ワールドカップの特設サイトのような入口)
    bg = (f'<img class="sp-bg" src="{e(hero_ph["full"])}" alt="" decoding="async" fetchpriority="high"'
          f'{(" width=" + chr(34) + str(hero_ph["fw"]) + chr(34) + " height=" + chr(34) + str(hero_ph["fh"]) + chr(34)) if hero_ph.get("fw") else ""}>'
          if hero_ph else "")
    big = days[0].replace("-", ".") + " – " + days[-1][5:].replace("-", ".") if days else ""
    h += (f'<section class="sp-hero sp-theme" aria-labelledby="sp-h1">{bg}<div class="sp-shade"></div><div class="wrap sp-hin">'
          + bp.breadcrumb_html(crumbs)
          + f'<p class="sp-k">SPECIAL FEATURE</p><h1 id="sp-h1">{e(title.replace(" 特集", ""))}<span>特集</span></h1>'
          f'<p class="sp-n">{e(N(ev.get("name") or ""))}</p>'
          f'<p class="sp-date"><span class="num">{e(big)}</span></p>'
          f'<p class="sp-where">{e(when)}{(" ・ " + e(venue)) if venue else ""}</p>'
          f'<p class="sp-cd" data-start="{e(ev.get("start") or "")}" data-end="{e(ev.get("end") or "")}" hidden></p>'
          '<div class="sp-ctas">'
          + (f'<a class="cta" href="{ev_href}">試合の配信・結果を見る</a>' if ev_href else "")
          + (f'<a class="cta2" href="{e(srcs[0])}" target="_blank" rel="noopener">大会の案内(日本レスリング協会) ↗</a>' if srcs else "")
          + "</div>"
          + (f'<p class="sp-cr">写真:{prev_year}年の大会 {e(photo_gallery.credit_text(hero_ph["credit"]))}</p>' if hero_ph else "")
          + "</div></section>")
    # 開幕までの日数(JavaScript がある時だけ。日本時間で数える)
    h += ("<script>(function(){var p=document.querySelector('.sp-cd');if(!p)return;"
          "var t=new Date(Date.now()+9*3600e3).toISOString().slice(0,10),s=p.dataset.start,en=p.dataset.end;"
          "var d=Math.round((Date.parse(s)-Date.parse(t))/864e5);"
          "p.innerHTML=d>0?'開幕まで あと<b class=\"num\">'+d+'</b>日':(t<=en?'<b>開催中</b>':'大会は終わりました');p.hidden=false;})();</script>")
    h += '<div class="sp-zone sp-theme"><main id="content" class="wrap page sp">'
    # 数字の帯
    n_entry = sum(w.get("entries") or 0 for w in ws)
    stats = [(len(days), "日間", "大会の日数")] + ([(n_entry, "人", f"出場({len(ws)}階級)")] if n_entry else []) + [(n_prev, "人", f"前回({prev_year}年)の王者"),
             (len(st_list), "人", "連覇がかかる選手")] + ([] if n_entry else [(len(wm), "人", f"{cfg['worlds']}年 世界のメダリスト")])
    h += '<ul class="sp-stats">' + "".join(
        f'<li><b class="num">{n}</b><small>{u}</small><span>{e(t)}</span></li>' for n, u, t in stats) + "</ul>"
    # PR ムービー(Japan Wrestling Channel が作った告知映像。写真は自分たちで撮ったもの・音はオリジナル)
    if cfg.get("video"):
        h += ('<section class="sp-sec sp-pv" aria-labelledby="sp-pv-h"><p class="sp-sk">TRAILER</p><h2 id="sp-pv-h">PR ムービー</h2>'
              f'<video controls playsinline preload="none" poster="{e(cfg.get("poster", ""))}" width="1920" height="1080">'
              f'<source src="{e(cfg["video"])}" type="video/mp4"></video>'
              '<p class="hint">Japan Wrestling Channel が作った告知映像です(写真は Japan Wrestling Channel 撮影・音はオリジナル)。</p></section>')
    nav = [("日程・配信", "sp-live")] + ([("階級ガイド", "sp-weights")] if ws else []) + [("連覇がかかる選手", "sp-streak"), ("世界選手権メダリスト", "sp-world"),
           ("前回の優勝者", "champions"), ("前回大会の写真", "sp-photos")]
    h += '<nav class="px-jump sp-nav" aria-label="ページ内の移動">' + "".join(f'<a href="#{i}">{t}</a>' for t, i in nav) + "</nav>"
    # 日程・配信
    vids = ctx["by_event"].get(ev["id"], [])
    by_day = defaultdict(list)
    for v in vids:
        by_day[(v.get("dh") or (v.get("p") or "")[:10])].append(v)
    h += '<section class="sp-sec" id="sp-live" aria-labelledby="sp-live-h"><p class="sp-sk">SCHEDULE</p><h2 id="sp-live-h">日程・配信</h2>'
    if days:
        h += '<ol class="sp-days">'
        for i, d in enumerate(days):
            y, m, dd = d.split("-")
            h += (f'<li><span class="sp-dn">DAY {i + 1}</span><b class="num">{int(m)}.{int(dd)}</b>'
                  f'<span class="sp-wd">{WEEK[datetime.date.fromisoformat(d).weekday()]}曜日</span>'
                  + (('<span class="sp-fin sp-semi"><em>準決勝まで</em>' + " ".join(
                      f'<i>{e(SHORT[w["style"]])}{e(w["weight"][:-2])}</i>' for w in semis[d]) + "</span>") if semis.get(d) else "")
                  + (('<span class="sp-fin"><em>決勝</em>' + " ".join(
                      f'<i>{e(SHORT[w["style"]])}{e(w["weight"][:-2])}</i>' for w in finals[d]) + "</span>") if finals.get(d) else "")
                  + f'<span class="sp-dv">{(f"配信 {len(by_day[d])}本") if by_day.get(d) else "配信の予定は決まりしだい"}</span></li>')
        h += "</ol>"
        if tbd and finals:
            h += ('<p class="sp-fin sp-tbd"><em>決勝の日がまだ分からない階級</em>' + " ".join(
                f'<i>{e(SHORT[w["style"]])}{e(w["weight"][:-2])}</i>' for w in tbd) + "</p>"
                '<p class="hint">組み合わせ表がまだ出ていないか、表から日付を確かめられない階級です。'
                '分かりしだい載せます。それまでは日本レスリング協会の組み合わせ表を見てください。</p>')
    if vids:
        h += bp.vgroup("配信", f"{len(vids)}本", vids, gid="sp-v")
    h += ('<p class="hint">' + ("多くの階級は2日間で行い、1日目に準決勝まで、2日目に敗者復活戦と決勝を行います。準決勝と決勝の日は協会の組み合わせ表から。"
          if finals else "") + "日程の変更など正式な情報は、日本レスリング協会の発表を見てください。</p></section>")
    # 結果(速報)とニュース
    if ctx.get("event_results", {}).get(ev["id"]) and ev_href:
        h += (f'<section class="sp-sec"><p class="sp-sk">RESULTS</p><h2>結果(速報)</h2>'
              f'<p><a class="sp-more" href="{ev_href}#results">大会ページの「結果(速報)」を見る →</a></p></section>')
    arts = ctx.get("news_by_event", {}).get(ev["id"])
    if arts:
        import news
        h += news.event_section(arts, e)
    # 階級ガイド(出場人数・決勝の日とマット・シード)
    if ws:
        h += ('<section class="sp-sec" id="sp-weights" aria-labelledby="sp-weights-h"><p class="sp-sk">WEIGHT CLASSES</p>'
              f'<h2 id="sp-weights-h">階級ガイド <small>{len(ws)}階級・{n_entry}人</small></h2>')
        for st in ("フリースタイル", "グレコローマン", "女子"):
            sw = [w for w in ws if w["style"] == st]
            if not sw:
                continue
            h += f'<h3 class="sp-st">{e(N(st))}</h3><ul class="sp-wg">'
            for w in sw:
                seeds = ""
                for x in w.get("seeds", []):
                    if x.get("minor") or not x.get("name"):
                        seeds += f'<li><b class="num">{x["seed"]}</b><span>—</span></li>'
                        continue
                    p, bs = player_badges(x["name"], w["weight"])
                    bs = bs + also(x["name"], w)
                    nm = f'<a href="{U("/players/" + p["id"] + "/")}">{e(x["name"])}</a>' if p else e(x["name"])
                    seeds += f'<li><b class="num">{x["seed"]}</b><span>{nm}<small>{e(x.get("club", ""))}</small>{badge_html(bs, e)}</span></li>'
                meta = []
                if w.get("entries"):
                    meta.append(f'{w["entries"]}人')
                if w.get("final"):
                    meta.append("決勝 " + day_label(w["final"]))
                elif w.get("bracket_url"):
                    meta.append("決勝の日は組み合わせ表で")
                else:
                    meta.append("組み合わせ表はまだ")
                if w.get("mat"):
                    meta.append(f'{w["mat"]}マット')
                # 注目:シードではない選手のうち、印(世界王者・パリ五輪・前回優勝・明治杯優勝)がある人。
                # シードがいない階級は、もう一段広い印(more_badges)の人も足して、4人まで並べる(運営者の依頼 2026-12-13)
                no_seed = not w.get("seeds")
                picks = []
                seeded = {x.get("name", "").replace(" ", "") for x in w.get("seeds", [])}
                for x in w.get("entrants", []):
                    if x["name"].replace(" ", "") in seeded:
                        continue
                    p, bs = player_badges(x["name"], w["weight"])
                    tier = 1 if bs else 9
                    if no_seed and p:
                        mb = more_badges(p, more_ids, w["weight"], ev["year"])
                        if mb and not bs:
                            tier = min(t for _, _, t in mb)
                        bs = bs + [(t, u) for t, u, _ in mb]
                    if not bs:
                        continue
                    picks.append((tier, x, p, bs + also(x["name"], w)))
                picks.sort(key=lambda t: t[0])
                if no_seed:
                    picks = [t for i, t in enumerate(picks) if t[0] == 1 or i < 4]
                notes = ""
                for _, x, p, bs in picks:
                    nm = f'<a href="{U("/players/" + p["id"] + "/")}">{e(x["name"])}</a>' if p else e(x["name"])
                    notes += f'<li><b>★</b><span>{nm}<small>{e(x.get("club", ""))}</small>{badge_html(bs, e)}</span></li>'
                h += (f'<li class="sp-w"><div class="sp-wh"><b class="num">{e(w["weight"][:-2])}<small>kg</small></b>'
                      f'<span>{e("・".join(meta))}</span></div>'
                      + (f'<p class="sp-sl">シード</p><ol class="sp-seeds">{seeds}</ol>' if seeds else
                         '<p class="sp-sl">シードなし</p>' if w.get("bracket_url") else '<p class="sp-sl">シードは組み合わせ表が出てから</p>')
                      + (f'<p class="sp-sl">注目</p><ul class="sp-seeds sp-notes">{notes}</ul>' if notes else "")
                      + "".join(f'<a class="sp-pdf" href="{e(w[k])}" target="_blank" rel="noopener">{t} ↗</a>'
                                for k, t in (("bracket_url", "組み合わせ表"), ("entry_url", "出場選手")) if w.get(k))
                      + "</li>")
            h += "</ul>"
        h += (f'<p class="hint">出場人数・シード・決勝の日とマットは、日本レスリング協会の大会ページ(<a href="{e(data["source"])}" target="_blank" rel="noopener">組み合わせ表・出場選手の一覧</a>)から'
              f'{e(data.get("checked_on", ""))}に作りました。「注目」は、出場する選手のうち世界王者・パリ五輪代表・前回の優勝者・明治杯の優勝者です(このサイトの成績データから。シードの選手は名前の横に印)。シードがいない階級は、前回・明治杯の2位と3位、前々回の優勝、その年の世界選手権のメダル、最近のアジア王者・U23世界王者も「注目」に入れて、4人まで並べています。「グレコ72kgにも出場」のような印は、出場選手の一覧で2つのスタイルに名前がある選手です。高校生以下の選手は名前を載せていません(—)。変更があれば協会の発表が正しいものです。</p></section>')
    # 連覇がかかる選手
    h += '<section class="sp-sec" id="sp-streak" aria-labelledby="sp-streak-h"><p class="sp-sk">DEFENDING CHAMPIONS</p><h2 id="sp-streak-h">連覇がかかる選手</h2>'
    if st_list:
        h += '<ul class="sp-cards">'
        for st, wcls, w, n in st_list:
            name, club = C.shown_winner(w, ctx)
            nm = f'<a href="{U("/players/" + w["id"] + "/")}">{e(name)}</a>' if w["id"] else e(name)
            h += (f'<li><span class="sp-big"><b class="num">{n + 1}</b>連覇へ</span><span class="sp-nm">{nm}</span>'
                  f'<span class="sp-sub">{e(N(st))} {e(C.wname(wcls))}・いま{n}連覇中{("・" + e(club)) if club else ""}</span></li>')
        h += "</ul>"
    else:
        h += '<p class="hint">前回の優勝者で、続けて優勝している選手はいません。</p>'
    h += ('<p class="hint">前回の優勝者のうち、同じスタイルで続けて優勝している選手です(階級は変わっていることがあります)。'
          '出場するかどうかは、日本レスリング協会の発表を見てください。</p></section>')
    # 世界選手権メダリスト
    if wm:
        rk = {"1位": "金", "2位": "銀", "3位": "銅"}
        h += (f'<section class="sp-sec" id="sp-world" aria-labelledby="sp-world-h"><p class="sp-sk">WORLD MEDALISTS</p><h2 id="sp-world-h">世界選手権メダリスト <small>{cfg["worlds"]}年</small></h2>'
              f'<p class="hint">{cfg["worlds"]}年の世界選手権でメダルを取った日本の選手です(世界レスリング連合の公式結果から)。'
              'この大会に出場するかどうかは、日本レスリング協会の発表を見てください。</p><ul class="sp-cards">')
        for p, r in wm:
            h += (f'<li><span class="sp-big">世界選手権 <b>{rk[r["成績"]]}</b></span>'
                  f'<span class="sp-nm"><a href="{U("/players/" + p["id"] + "/")}">{e(P.pname(p))}</a></span>'
                  f'<span class="sp-sub">{e(N(r.get("スタイル", "")))} {e(r.get("階級", ""))}{("・" + e(N(p["club"]))) if p.get("club") else ""}</span></li>')
        h += "</ul></section>"
    # 前回の優勝者(開催回ページと同じ欄)
    h += C.previous_html(ev, ctx, bp)
    # 前回大会の写真
    if photos or prev_path in photo_gallery.ALBUMS:
        h += (f'<section class="sp-sec" id="sp-photos" aria-labelledby="sp-photos-h"><p class="sp-sk">GALLERY</p>'
              f'<h2 id="sp-photos-h">前回大会の写真 <small>{prev_year}年</small></h2>'
              + photo_gallery.gallery_html(photos, e, f"{N(s['name'])} {prev_year}年", prev_path,
                                           U(photo_gallery.photo_path(prev_path)) if photos else None)
              + "</section>")
    # 歴代優勝者
    if ev["series"] in ctx.get("champions", {}):
        h += (f'<section class="sp-sec"><p class="sp-sk">HISTORY</p><h2>歴代優勝者</h2><p><a class="sp-more" href="{U("/champions/" + ev["series"] + "/")}">'
              f'{e(N(s["name"]))}の歴代優勝者を見る →</a></p></section>')
    h += ('<p class="hint sp-note">このページは Japan Wrestling Channel が独自にまとめた特集で、大会の公式ページではありません。'
          '日程・出場選手などの正式な情報は、日本レスリング協会の発表を見てください。</p>')
    h += "</main></div>" + bp.footer(ctx["as_of"])
    return path, h


def build(ctx, bp):
    """特設ページを作って (path, doc) のリストを返す。日本語版だけ"""
    if i18n.en():
        return []
    out = []
    for key, cfg in SPECIALS.items():
        pg = page(key, cfg, ctx, bp)
        if pg:
            out.append(pg)
    return out


SPECIAL_CSS = """
/* 特設ページだけの色(天皇杯=深い藍と金)。サイトの色の名前(トークン)をこのページの中だけ置きかえるので、
   前回の優勝者の表・写真などの共通の部品も同じ色になる。白テーマでも、このページの中は藍のまま */
.sp-theme{--sp-bg:#0b1030;--sp-bg2:#070a20;--sp-gold:#d9b45b;--sp-gold-hi:#f2dc9b;
  --bg:var(--sp-bg);--bg2:var(--sp-bg2);--surface:#121a42;--surface-2:#18214f;--ink:#f3efe3;--ink2:#cdd2ea;--ink3:#97a0c8;
  --line:#28316a;--line-hi:#3b4688;--pink:var(--sp-gold);--pink-fill:var(--sp-gold);--pink-deep:#b8913a;--pink-tint:rgba(217,180,91,.12);--pink-line:#6b5a2e;
  color-scheme:dark}
.sp-zone{background:radial-gradient(1200px 500px at 50% 0,#16205a 0%,var(--sp-bg) 60%) no-repeat,var(--sp-bg);color:var(--ink);padding-bottom:48px;border-top:1px solid var(--sp-gold)}
.sp-zone a{color:var(--sp-gold-hi)}
.sp-hero h1{background:linear-gradient(180deg,#fff 0%,var(--sp-gold-hi) 55%,var(--sp-gold) 100%);-webkit-background-clip:text;background-clip:text;color:transparent;text-shadow:none}
.sp-hero h1 span{background:var(--sp-gold) !important;color:var(--sp-bg2) !important;-webkit-text-fill-color:var(--sp-bg2)}
.sp-ctas .cta{background:var(--sp-gold) !important;color:var(--sp-bg2) !important}
.sp-seeds b{color:var(--sp-bg2) !important}
.sp-days li,.sp-cards li,.sp-w,.sp-stats li{box-shadow:inset 0 1px 0 rgba(242,220,155,.06)}
.sp-stats{border-color:var(--sp-gold) !important;background:var(--line) !important}

.sp-hero{position:relative;overflow:hidden;background:var(--navy);color:var(--on-navy);min-height:560px;display:flex;align-items:flex-end}
.sp-bg{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:center 30%}
.sp-shade{position:absolute;inset:0;background:linear-gradient(180deg,rgba(7,10,32,.35) 0%,rgba(7,10,32,.2) 35%,rgba(11,16,48,.92) 88%,var(--sp-bg) 100%)}
.sp-hin{position:relative;width:100%;padding-top:12px;padding-bottom:36px;text-shadow:0 1px 8px rgba(0,0,0,.6)}
.sp-hero .crumbs,.sp-hero .crumbs a{color:var(--on-navy-2)}
.sp-k{margin:120px 0 6px;font-family:var(--num);font-weight:600;font-size:15px;letter-spacing:.32em;color:var(--pink)}
.sp-hero h1{margin:0;font-size:68px;line-height:1.05;font-weight:900;letter-spacing:.02em}
.sp-hero h1 span{display:inline-block;margin-left:14px;padding:2px 12px;font-size:24px;vertical-align:middle;background:var(--pink-fill);color:#fff;border-radius:4px;letter-spacing:.1em}
.sp-n{margin:10px 0 0;font-size:15px;color:var(--on-navy-2)}
.sp-date{margin:14px 0 0;font-family:var(--num);font-size:46px;line-height:1;letter-spacing:.04em}
.sp-where{margin:6px 0 0;font-size:15px;color:var(--on-navy-2)}
.sp-cd{margin:14px 0 0;font-size:16px;font-weight:700}
.sp-cd b{font-family:var(--num);font-size:40px;color:var(--pink);margin:0 4px}
.sp-ctas{display:flex;flex-wrap:wrap;gap:10px;margin-top:18px}
.sp-ctas a{display:inline-flex;align-items:center;min-height:48px;padding:0 20px;border-radius:999px;font-weight:700;font-size:14.5px;text-decoration:none}
.sp-ctas .cta{background:var(--pink-fill);color:#fff}
.sp-ctas .cta2{border:1px solid rgba(255,255,255,.55);color:var(--on-navy)}
.sp-cr{margin:16px 0 0;font-size:11.5px;color:var(--on-navy-2)}
.sp-stats{list-style:none;margin:-28px 0 0;padding:0;position:relative;display:grid;grid-template-columns:repeat(4,1fr);gap:1px;background:var(--line);border:1px solid var(--line);border-radius:var(--card-r);overflow:hidden}
.sp-stats li{background:var(--surface);padding:16px 18px}
.sp-stats b{font-size:44px;line-height:1;color:var(--pink)}
.sp-stats small{margin-left:3px;font-size:14px;font-weight:700}
.sp-stats span{display:block;margin-top:4px;font-size:12.5px;color:var(--ink3)}
.sp-nav{margin-top:18px}
.sp-sec{margin:44px 0 0}
.sp-sk{margin:0;font-family:var(--num);font-weight:600;font-size:14px;letter-spacing:.24em;color:var(--pink)}
.sp-sec h2{font-size:26px;margin:0 0 12px;font-weight:900}
.sp-sec h2 small{font-size:14px;font-weight:400;color:var(--ink3)}
.sp-days{list-style:none;margin:0 0 14px;padding:0;display:grid;grid-template-columns:repeat(4,1fr);gap:10px}
.sp-days li{display:flex;flex-direction:column;gap:2px;padding:16px;border:1px solid var(--line);border-top:3px solid var(--pink);border-radius:var(--card-r);background:var(--surface)}
.sp-dn{font-family:var(--num);font-size:14px;letter-spacing:.14em;color:var(--pink)}
.sp-days b{font-size:44px;line-height:1}
.sp-wd{font-size:13px;color:var(--ink2)}
.sp-dv{margin-top:6px;font-size:12.5px;color:var(--ink3)}
.sp-fin{display:flex;flex-wrap:wrap;gap:4px;margin-top:8px}
.sp-fin em{font-style:normal;font-size:11px;font-weight:700;color:var(--pink);margin-right:2px;align-self:center}
.sp-semi em{color:var(--ink3)}
.sp-tbd{margin:0 0 6px}
.sp-fin i{font-style:normal;font-size:12px;font-weight:700;padding:2px 7px;border:1px solid var(--line-hi);border-radius:999px}
.sp-st{margin:18px 0 8px;font-size:17px}
.sp-wg{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:10px}
.sp-w{display:flex;flex-direction:column;padding:14px 16px;border:1px solid var(--line);border-radius:var(--card-r);background:var(--surface)}
.sp-wh{display:flex;align-items:baseline;justify-content:space-between;gap:8px;padding-bottom:8px;border-bottom:1px solid var(--line)}
.sp-wh b{font-size:38px;line-height:1;color:var(--pink)}
.sp-wh b small{font-size:15px;margin-left:2px}
.sp-wh span{font-size:12px;color:var(--ink3);text-align:right}
.sp-sl{margin:8px 0 4px;font-size:11.5px;font-weight:700;color:var(--ink3);letter-spacing:.1em}
.sp-seeds{list-style:none;margin:0 0 8px;padding:0;display:grid;gap:4px}
.sp-seeds li{display:flex;gap:8px;align-items:baseline}
.sp-seeds b{display:inline-grid;place-items:center;min-width:22px;height:22px;border-radius:999px;background:var(--pink-fill);color:#fff;font-size:15px}
.sp-seeds span{font-weight:700;font-size:14.5px}
.sp-seeds a{color:var(--ink);text-decoration:none}
.sp-seeds a:hover{color:var(--pink)}
.sp-seeds small{margin-left:6px;font-weight:400;font-size:11.5px;color:var(--ink3)}
.sp-notes b{background:transparent !important;color:var(--pink) !important;font-size:16px}
.sp-bd{display:inline-block;margin:2px 0 0 6px;padding:1px 7px;border-radius:999px;font-style:normal;font-size:11px;font-weight:700;line-height:1.6;color:var(--sp-bg2,#000);background:var(--pink);text-decoration:none;vertical-align:1px}
a.sp-bd{color:var(--sp-bg2,#000) !important}
.sp-pdf{margin-top:auto;padding-top:4px;font-size:12.5px;font-weight:700;color:var(--pink);margin-right:12px;display:inline-block}
.sp-cards{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:10px}
.sp-cards li{display:flex;flex-direction:column;gap:4px;padding:16px;border:1px solid var(--line);border-radius:var(--card-r);background:var(--surface)}
.sp-big{font-size:13px;font-weight:700;color:var(--pink)}
.sp-big b{font-family:var(--num);font-size:30px;line-height:1;margin-right:2px}
.sp-nm{font-size:19px;font-weight:900}
.sp-nm a{color:var(--ink);text-decoration:none}
.sp-nm a:hover{color:var(--pink)}
.sp-sub{font-size:12.5px;color:var(--ink3)}
.sp-more{font-weight:700;color:var(--pink)}
.sp-sec .photos{margin-top:0}
.sp-note{margin-top:36px}
.sp-pv video{display:block;width:100%;height:auto;border:1px solid var(--line);border-radius:var(--card-r);background:#000}
@media (max-width:760px){.sp-stats{grid-template-columns:repeat(2,1fr)}.sp-days{grid-template-columns:repeat(2,1fr)}}
@media (max-width:520px){.sp-hero{min-height:520px}.sp-k{margin-top:80px}.sp-hero h1{font-size:44px}.sp-hero h1 span{font-size:17px;margin-left:8px}
  .sp-date{font-size:34px}.sp-stats b,.sp-days b{font-size:36px}.sp-sec h2{font-size:22px}}
"""
