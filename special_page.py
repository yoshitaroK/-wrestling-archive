"""
大会の特設ページ(/special/<名前>/)。日本語版だけ。最初は天皇杯 2026(運営者の依頼 2026-12-12)。

1ページに、その大会についてこのサイトが持っているものをまとめる。
  - 日程・会場・大会の案内(日本レスリング協会の大会ページ)と、開催回ページへのリンク
  - 前回の優勝者(歴代優勝者の表 ctx["champions"] から。名前を載せない人の決まりも同じ)
  - 連覇がかかる選手(前回の優勝者のうち、同じ大会で続けて優勝している人)
  - 世界選手権メダリスト(その年の世界選手権でメダルを取った、選手ページがある人。出場するとは書かない)
  - 試合の配信(日ごと)、結果(速報)とニュース(あれば)、歴代優勝者へのリンク
高校生以下の選手は、選手ページへのリンクも見出しも出さない。天皇杯・明治杯の高校生は名前と所属を出してよい(運営者の決定 2026-12-30)。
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
    "tenno-cup-2026": {"event": "wre-2026-tenno-cup-1224", "title": "天皇杯 2026 特集",
                       # 大会が終わり、全階級の勝ち上がり表がそろったあとの <title>({n} は階級の数)。「結果」は入れない
                       # (開催回ページの題名「2026年 結果」と競わないように。#514)。見出し・パンくず・llms.txt は title のまま
                       "ended_title": "天皇杯 2026 トーナメント表(全{n}階級)特集",
                       "worlds": "2026",
                       "hero": "tenno-cup-2025-16.jpg",
                       # 頭に敷く写真を写真ページ以外から使うとき(運営者が送った写真。2026-12-15)。hero より優先する
                       "hero_file": {"full": "/assets/special/tenno-cup-2026-hero.jpg", "fw": 1600, "fh": 1201,
                                     "credit": "撮影:Kotone Narikuni"},
                       # 「注目」の印(サイトの成績データに無いものだけ手で書く。出典を確かめたもの)。名前 → [(印, 出典URL)]
                       "extra_badges": {"小野 正之助": [("世界王者 2024", "https://uww.org/article/world-championships-sadulaev-caps-golden-return-92kg-title")]},
                       # 「注目」に出す成績:世界王者・パリ五輪代表・前回大会の優勝・この大会の前の明治杯の優勝(運営者の指示)
                       "meiji": "meiji-cup",
                       "video": "/assets/video/tenno-cup-2026-pv.mp4", "poster": "/assets/video/tenno-cup-2026-pv.jpg",
                       # この回は Japan Wrestling Channel の試合の配信がない(運営者の連絡。2026-12-23)。
                       # 特設ページ・開催回ページで「配信」と書かず、この一文を出す
                       "no_stream": ("今大会は、Japan Wrestling Channel での試合の配信はありません。",
                                     "Japan Wrestling Channel will not stream this edition.")},
}
WEEK = "月火水木金土日"
SHORT = {"フリースタイル": "フリー", "グレコローマン": "グレコ", "女子": "女子"}


def for_event(event_id):
    """その開催回の特設ページ (URL, 見出し)。無ければ None(開催回ページ・大会ページから特設ページへのリンクに使う)"""
    for key, cfg in SPECIALS.items():
        if cfg["event"] == event_id:
            return f"/special/{key}/", cfg["title"]
    return None


def bracket_link(event_id, root):
    """その開催回の「トーナメント」の欄(特設ページの中)のURL。データが無ければ None"""
    import brackets
    key = next((k for k, c in SPECIALS.items() if c["event"] == event_id), None)
    return f"/special/{key}/#sp-bracket" if key and (brackets.load(root, key) or {}).get("classes") else None


def no_stream(event_id, en=False):
    """その開催回に試合の配信がないときの一文(SPECIALS の no_stream)。配信がある回・特設ページが無い回は "" """
    for cfg in SPECIALS.values():
        if cfg["event"] == event_id and cfg.get("no_stream"):
            return cfg["no_stream"][1 if en else 0]
    return ""


def hero_photo(cfg, ev, ctx):
    """頭に敷く前回大会の写真(写真ページに載せているもの)と前回の年。写真が無ければ (None, 年)"""
    prev = C.previous_winners(ev, ctx)
    prev_year = prev[0] if prev else ev["year"] - 1
    prev_ev = next((x for x in ctx["events_by_series"].get(ev["series"], []) if x.get("year") == prev_year), None)
    prev_path = f"/events/{ctx['slugs'][prev_ev['id']]}/" if prev_ev and prev_ev["id"] in ctx["slugs"] else ""
    if cfg.get("hero_file"):
        return cfg["hero_file"], prev_year
    photos = ctx.get("photos_by_page", {}).get(prev_path) or []
    return next((p for p in photos if p["file"] == cfg.get("hero")), photos[0] if photos else None), prev_year


def hero_credit(cfg, ph, year):
    """頭の写真の出典の文。前回大会の写真なら「写真:2025年の大会 撮影:…」、送ってもらった写真なら撮影者だけ"""
    import photo_gallery
    if not ph:
        return ""
    c = photo_gallery.credit_text(ph["credit"])
    return c if cfg.get("hero_file") else f"写真:{year}年の大会 {c}"


def event_theme(event_id, ctx):
    """特設ページがある開催回のページを、特設ページと同じ紺と金の作りにするための情報(写真の img と出典)。無ければ None"""
    cfg = next((c for c in SPECIALS.values() if c["event"] == event_id), None)
    ev = ctx["events_by_id"].get(event_id) if cfg else None
    if not ev:
        return None
    ph, year = hero_photo(cfg, ev, ctx)
    import html
    img = (f'<img class="sp-bg" src="{html.escape(ph["full"])}" alt="" decoding="async" fetchpriority="high"'
           + (f' width="{ph["fw"]}" height="{ph["fh"]}"' if ph.get("fw") else "") + ">") if ph else ""
    credit = hero_credit(cfg, ph, year)
    return {"img": img, "credit": credit}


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
    hero_ph, _ = hero_photo(cfg, ev, ctx)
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
    # 本文の最初の一文(リード)。誰が・いつ・どこで・何人を、この文だけで読めるように書く(#487)。
    # 開催前・開催中・終了後の言い方はビルドした日(as_of)で決める。人数は協会の発表と確かめた日を添え、古くなっても誤りにならないようにする
    n_entry = sum(w.get("entries") or 0 for w in ws)
    today = (ctx.get("as_of") or "")[:10]
    lead = ""
    if days:
        ename = N(ev.get("official_name") or ev.get("name") or s["name"])
        span = f"{days[0][:4]}年{day_label(days[0])}〜{day_label(days[-1])}"
        where = f"に{venue}で" if venue else "に"
        if today and today > days[-1]:
            lead = f"{ename}は、{span}{where}行われました。"
        elif today and today >= days[0]:
            lead = f"{ename}は、{span}{where}行われています。"
        else:
            lead = f"{ename}は、{span}{where}行われます。"
        if n_entry:
            chk = ""
            if data.get("checked_on"):
                cm, cd = map(int, data["checked_on"][5:10].split("-"))
                chk = f"、{cm}月{cd}日確認"
            lead += f"エントリーは{len(ws)}階級・{n_entry}人です(日本レスリング協会の発表{chk})。"
        if today and today >= days[0] and ctx.get("event_results", {}).get(ev["id"]) and ev_href:
            lead += "結果は開催回ページの「結果(速報)」に載せています。"
    # 大会が終わったあと(ビルドした日 as_of が最終日より後)は、「連覇がかかる」「出場するかどうかは」を過去の言い方にする
    ended = bool(days) and today > days[-1]
    # 勝ち上がり表が、決勝の勝者まで全階級そろっているときだけ、その階級の数(題名・説明文に使う。#514)
    import brackets
    classes = (brackets.load(ctx.get("root") or ".", key) or {}).get("classes") or []
    n_br = len(classes) if ended and classes and len(classes) == len(ws) and all(brackets.decided(c) for c in classes) else 0
    page_title = cfg["ended_title"].format(n=n_br) if n_br and cfg.get("ended_title") else title
    ename_d = N(ev.get("name") or s["name"])
    if n_br:
        desc = (f"{ename_d}({when}・{venue})の全{n_br}階級のトーナメント表と優勝者。連覇に挑んだ選手、世界選手権メダリスト、前回大会の写真もまとめています。")
    else:
        desc = (f"{ename_d}({when}・{venue})の特集。前回の優勝者、{'連覇に挑んだ選手' if ended else '連覇がかかる選手'}、世界選手権メダリスト、"
                "前回大会の写真" + ("、試合の結果" if cfg.get("no_stream") else "、試合の配信と結果") + "を Japan Wrestling Channel がまとめています。")
    crumbs = [("トップ", "/"), ("大会一覧", "/events/"), (N(s["name"]), f"/events/{s['id']}/"), (title, None)]
    # 大会そのものは開催回ページの SportsEvent と同じもの(@id・url・name をそろえる)。
    # このページは WebPage として、about でその大会を指す(mainEntityOfPage は使わない。開催回ページと競わないように。#487)
    sev = {"@type": "SportsEvent", "name": N(ev.get("name") or s["name"]), "sport": "Wrestling",
           "startDate": ev.get("start"), "endDate": ev.get("end") or ev.get("start"), "url": bp.SITE + U(path),
           # 中止・延期のときは開催回ページと同じく EventCancelled・EventPostponed(同じ @id で食い違わないように)
           "eventStatus": "https://schema.org/" + bp.SCHEMA_STATUS.get(bp.view_status(ev), "EventScheduled"),
           "location": {"@type": "Place", "name": venue, "address": {"@type": "PostalAddress", "addressCountry": "JP"}}}
    if slug:
        ev_url = bp.SITE + U(f"/events/{slug}/")
        sev.update({"@id": ev_url + "#event", "url": ev_url, "name": f"{bp.event_name(ev, s)} {ev['year']}"})
    if lead:
        sev["description"] = lead
    graph = [bp.breadcrumb_ld(crumbs)]
    if slug:
        graph.append({"@type": "WebPage", "@id": bp.SITE + U(path), "url": bp.SITE + U(path), "name": f"{page_title}|{bp.SITE_NAME}",
                      "inLanguage": "ja", "about": {"@id": sev["@id"]}})
    jsonld = {"@context": "https://schema.org", "@graph": graph + [sev]}
    og = (bp.SITE + hero_ph["full"]) if hero_ph else ""
    h = bp.head(f"{page_title}|{bp.SITE_NAME}", desc, path, og, jsonld, ctx["css"], alternates=False)
    # 頭:前回大会の写真を全面に敷き、大会名・日程・開幕までの日数を大きく出す(ワールドカップの特設サイトのような入口)
    bg = (f'<img class="sp-bg" src="{e(hero_ph["full"])}" alt="" decoding="async" fetchpriority="high"'
          f'{(" width=" + chr(34) + str(hero_ph["fw"]) + chr(34) + " height=" + chr(34) + str(hero_ph["fh"]) + chr(34)) if hero_ph.get("fw") else ""}>'
          if hero_ph else "")
    big = (f'{e(days[0][5:].replace("-", "."))}<i>—</i>{e(days[-1][5:].replace("-", "."))}') if days else ""
    st_label = "連覇に挑んだ選手" if ended else "連覇がかかる選手"
    # 数字の帯(頭の写真の下の段に入れる)
    # フリースタイルとグレコローマンの両方に出る選手の数(高校生も数える。データに数が無ければ大人の選手だけで数える)
    n_both = data.get("both_styles") if data and data.get("both_styles") is not None else sum(
        1 for xs in styles_of.values() if {"フリースタイル", "グレコローマン"} <= {st for st, _ in xs})
    stats = [(len(days), "日間", "大会の日数")] + ([(n_entry, "人", f"出場({len(ws)}階級)")] if n_entry else []) + (
             [(n_both, "人", "両スタイルに出場")] if n_entry else [(n_prev, "人", f"前回({prev_year}年)の王者")]) + [
             (len(st_list), "人", st_label)] + ([] if n_entry else [(len(wm), "人", f"{cfg['worlds']}年 世界のメダリスト")])
    h += (f'<section class="sp-hero sp-theme" aria-labelledby="sp-h1">{bg}<div class="sp-shade"></div><div class="wrap sp-hin">'
          + bp.breadcrumb_html(crumbs)
          # 見出しのテロップ(SPECIAL FEATURE・金の大会名・「特集」の札)は運営者が気に入っている形(2026-12-13)
          + f'<p class="sp-k">SPECIAL FEATURE</p><h1 id="sp-h1">{e(title.replace(" 特集", ""))}<span>特集</span></h1>'
          f'<p class="sp-n">{e(N(ev.get("name") or ""))}</p>'
          f'<p class="sp-date"><span class="num">{big}</span></p>'
          f'<p class="sp-where">{e(when)}{(" ・ " + e(venue)) if venue else ""}</p>'
          f'<p class="sp-cd" data-start="{e(ev.get("start") or "")}" data-end="{e(ev.get("end") or "")}" hidden></p>'
          '<div class="sp-ctas">'
          + (f'<a class="cta" href="{ev_href}">{"試合の結果を見る" if cfg.get("no_stream") else "試合の配信・結果を見る"}</a>' if ev_href else "")
          + (f'<a class="cta2" href="{e(srcs[0])}" target="_blank" rel="noopener">日本レスリング協会の大会案内 ↗</a>' if srcs else "")
          + "</div>"
          + '<ul class="sp-stats">' + "".join(
              f'<li><b class="num">{n}</b><small>{u}</small><span>{e(t)}</span></li>' for n, u, t in stats) + "</ul>"
          + (f'<p class="sp-cr">{e(hero_credit(cfg, hero_ph, prev_year))}</p>' if hero_ph else "")
          + "</div></section>")
    # 開幕までの日数(JavaScript がある時だけ。日本時間で数える)
    h += ("<script>(function(){var p=document.querySelector('.sp-cd');if(!p)return;"
          "var t=new Date(Date.now()+9*3600e3).toISOString().slice(0,10),s=p.dataset.start,en=p.dataset.end;"
          "var d=Math.round((Date.parse(s)-Date.parse(t))/864e5);"
          "p.innerHTML=d>0?'開幕まで あと<b class=\"num\">'+d+'</b>日':(t<=en?'<b>開催中</b>':'大会は終わりました');p.hidden=false;})();</script>")
    h += '<div class="sp-zone sp-theme"><main id="content" class="wrap page sp">'
    if lead:
        h += f'<p class="sp-lead">{e(lead)}</p>'
    if cfg.get("no_stream"):
        h += f'<p class="sp-lead sp-nostream"><b>{e(cfg["no_stream"][0])}</b></p>'
    # PR ムービー(Japan Wrestling Channel が作った告知映像。写真は自分たちで撮ったもの・音はオリジナル)
    if cfg.get("video"):
        h += ('<section class="sp-sec sp-pv sp-alt" aria-labelledby="sp-pv-h"><h2 id="sp-pv-h">PR ムービー</h2>'
              f'<video controls playsinline preload="none" poster="{e(cfg.get("poster", ""))}" width="1920" height="1080">'
              f'<source src="{e(cfg["video"])}" type="video/mp4"></video>'
              '<p class="hint">Japan Wrestling Channel が作った告知映像です(写真は Japan Wrestling Channel 撮影・音はオリジナル)。</p></section>')
    live_h = "日程" if cfg.get("no_stream") else "日程・配信"
    nav = [(live_h, "sp-live")] + ([("階級ガイド", "sp-weights")] if ws else []) + [(st_label, "sp-streak"), ("世界選手権メダリスト", "sp-world"),
           ("前回の優勝者", "champions"), ("前回大会の写真", "sp-photos")]
    # トーナメント(階級ごとの勝ち上がり。special_data/<名前>-results.json がある大会だけ。brackets.py)
    import brackets
    bracket_html = brackets.section(key, ctx, bp, {(w["style"], w["weight"]): w["final"] for w in ws if w.get("final")})
    if bracket_html:
        nav.insert(1, ("トーナメント", "sp-bracket"))
    h += '<nav class="px-jump sp-nav" aria-label="ページ内の移動">' + "".join(f'<a href="#{i}">{t}</a>' for t, i in nav) + "</nav>"
    # 日程・配信
    vids = ctx["by_event"].get(ev["id"], [])
    # 日程に出す本数は試合の配信だけ(インタビューの日付は公開日で、試合の日とずれるため)。
    # 見られる動画と配信前の枠は、開催回ページと同じ決まり(n_shown)で分けて数える(#500)
    def counts(lst):
        return (sum(1 for v in lst if v.get("vs") not in ("upcoming", "unavailable")), sum(1 for v in lst if v.get("vs") == "upcoming"))

    by_day = defaultdict(list)
    for v in vids:
        if v.get("k") == "match":
            by_day[v.get("dh") or bp.jst_date(v.get("p"))].append(v)

    def day_count(d):
        n, up = counts(by_day.get(d, []))
        return f'<span class="sp-dv">{"配信 " if n else ""}{bp.n_shown(n, up)}</span>' if n or up else ""
    h += f'<section class="sp-sec" id="sp-live" aria-labelledby="sp-live-h"><h2 id="sp-live-h">{live_h}</h2>'
    if days:
        h += '<ol class="sp-days">'
        for i, d in enumerate(days):
            y, m, dd = d.split("-")
            h += (f'<li data-d="{d}"><div class="sp-dl"><b class="num">{int(m)}.{int(dd)}</b>'
                  f'<span class="sp-wd">{WEEK[datetime.date.fromisoformat(d).weekday()]}曜日・{i + 1}日目</span></div><div class="sp-dr">'
                  + (('<span class="sp-fin sp-semi"><em>準決勝まで</em>' + " ".join(
                      f'<i>{e(SHORT[w["style"]])}{e(w["weight"][:-2])}</i>' for w in semis[d]) + "</span>") if semis.get(d) else "")
                  + (('<span class="sp-fin"><em>決勝</em>' + " ".join(
                      f'<i>{e(SHORT[w["style"]])}{e(w["weight"][:-2])}</i>' for w in finals[d]) + "</span>") if finals.get(d) else "")
                  + day_count(d) + "</div></li>")
        h += "</ol>"
        # 今日(日本時間)の日に「今日」の札を付ける(JavaScript がある時だけ。大会の日でなければ何も出ない)
        h += ("<script>(function(){var t=new Date(Date.now()+9*3600e3).toISOString().slice(0,10),"
              "w=document.querySelector('.sp-days li[data-d=\"'+t+'\"] .sp-wd');if(!w)return;"
              "var s=document.createElement('span');s.className='sp-td';s.textContent='今日';w.appendChild(s);})();</script>")
        if tbd and finals:
            h += ('<p class="sp-fin sp-tbd"><em>決勝の日がまだ分からない階級</em>' + " ".join(
                f'<i>{e(SHORT[w["style"]])}{e(w["weight"][:-2])}</i>' for w in tbd) + "</p>"
                '<p class="hint">組み合わせ表がまだ出ていないか、表から日付を確かめられない階級です。'
                '分かりしだい載せます。それまでは日本レスリング協会の組み合わせ表を見てください。</p>')
    if vids:
        n_ok, n_up = counts(vids)
        h += bp.vgroup("動画", bp.n_shown(n_ok, n_up), vids, gid="sp-v") + bp.early_note(n_up)
    h += ('<p class="hint">' + ("多くの階級は2日間で行い、1日目に準決勝まで、2日目に敗者復活戦と決勝を行います。準決勝と決勝の日は協会の組み合わせ表から。"
          if finals else "") + "日程の変更など正式な情報は、日本レスリング協会の発表を見てください。</p></section>")
    # 結果(速報)とニュース
    if ctx.get("event_results", {}).get(ev["id"]) and ev_href:
        h += (f'<section class="sp-sec"><h2>結果(速報)</h2>'
              f'<p><a class="sp-more" href="{ev_href}#results">大会ページの「結果(速報)」を見る →</a></p></section>')
    arts = ctx.get("news_by_event", {}).get(ev["id"])
    if arts:
        import news
        h += news.event_section(arts, e)
    h += bracket_html
    # 階級ガイド(出場人数・決勝の日とマット・シード)
    if ws:
        h += ('<section class="sp-sec sp-alt" id="sp-weights" aria-labelledby="sp-weights-h">'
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
                      + (f'<p class="sp-wn">{e(w["note"])}</p>' if w.get("note") else "")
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
    h += f'<section class="sp-sec" id="sp-streak" aria-labelledby="sp-streak-h"><h2 id="sp-streak-h">{st_label}</h2>'
    if st_list:
        h += '<ul class="sp-cards">'
        for st, wcls, w, n in st_list:
            name, club = C.shown_winner(w, ctx)
            nm = f'<a href="{U("/players/" + w["id"] + "/")}">{e(name)}</a>' if w["id"] else e(name)
            h += (f'<li><span class="sp-big"><b class="num">{n + 1}</b>{"連覇に挑戦" if ended else "連覇へ"}</span><span class="sp-nm">{nm}</span>'
                  f'<span class="sp-sub">{e(N(st))} {e(C.wname(wcls))}・{"大会前まで" if ended else "いま"}{n}連覇{"" if ended else "中"}{("・" + e(club)) if club else ""}</span></li>')
        h += "</ul>"
    else:
        h += '<p class="hint">前回の優勝者で、続けて優勝している選手はいません。</p>'
    h += ('<p class="hint">前回の優勝者のうち、同じスタイルで続けて優勝している選手です(階級は変わっていることがあります)。'
          + ('出場したかどうかと結果は、開催回ページや日本レスリング協会の発表を見てください。' if ended
             else '出場するかどうかは、日本レスリング協会の発表を見てください。') + '</p></section>')
    # 世界選手権メダリスト
    if wm:
        rk = {"1位": "金", "2位": "銀", "3位": "銅"}
        h += (f'<section class="sp-sec sp-alt" id="sp-world" aria-labelledby="sp-world-h"><h2 id="sp-world-h">世界選手権メダリスト <small>{cfg["worlds"]}年</small></h2>'
              f'<p class="hint">{cfg["worlds"]}年の世界選手権でメダルを取った日本の選手です(世界レスリング連合の公式結果から)。'
              + ('この大会に出場したかどうかと結果は、開催回ページや日本レスリング協会の発表を見てください。' if ended
                 else 'この大会に出場するかどうかは、日本レスリング協会の発表を見てください。') + '</p><ul class="sp-cards">')
        for p, r in wm:
            h += (f'<li><span class="sp-big"><b class="sp-m{r["成績"][0]}">{rk[r["成績"]]}</b>世界選手権</span>'
                  f'<span class="sp-nm"><a href="{U("/players/" + p["id"] + "/")}">{e(P.pname(p))}</a></span>'
                  f'<span class="sp-sub">{e(N(r.get("スタイル", "")))} {e(r.get("階級", ""))}{("・" + e(N(p["club"]))) if p.get("club") else ""}</span></li>')
        h += "</ul></section>"
    # 前回の優勝者(開催回ページと同じ欄)
    h += C.previous_html(ev, ctx, bp)
    # 前回大会の写真
    if photos or prev_path in photo_gallery.ALBUMS:
        h += (f'<section class="sp-sec sp-alt" id="sp-photos" aria-labelledby="sp-photos-h">'
              f'<h2 id="sp-photos-h">前回大会の写真 <small>{prev_year}年</small></h2>'
              + photo_gallery.gallery_html(photos, e, f"{N(s['name'])} {prev_year}年", prev_path,
                                           U(photo_gallery.photo_path(prev_path)) if photos else None)
              + "</section>")
    # 歴代優勝者
    if ev["series"] in ctx.get("champions", {}):
        h += (f'<section class="sp-sec"><h2>歴代優勝者</h2><p><a class="sp-more" href="{U("/champions/" + ev["series"] + "/")}">'
              f'{e(N(s["name"]))}の歴代優勝者を見る →</a></p></section>')
    h += ('<p class="hint sp-note">このページは Japan Wrestling Channel が独自にまとめた特集で、大会の公式ページではありません。'
          '日程・出場選手などの正式な情報は、日本レスリング協会の発表を見てください。</p>')
    h += "</main></div>" + bp.footer(ctx["as_of"])
    return path, h


def llms_lines(ctx, bp):
    """llms.txt の「特集」の節(特設ページ1つにつき1行)。無ければ空のリスト。
    書くのは大会の正式名・日程・会場・開催回ページの URL と、special_data の出場人数(協会の発表と確かめた日)だけ。選手名は書かない"""
    rows = []
    for key, cfg in SPECIALS.items():
        ev = ctx["events_by_id"].get(cfg["event"])
        if not ev:
            continue
        parts = [N(ev.get("official_name") or ev.get("name") or "")]
        if ev.get("start"):
            parts.append(bp.fmt_range(ev.get("start"), ev.get("end")) + ("(予定)" if ev.get("status") == "scheduled" else ""))
        if ev.get("venue"):
            parts.append(N(ev["venue"]))
        data = load_data(ctx, key)
        ws = data["weights"] if data else []
        n_entry = sum(w.get("entries") or 0 for w in ws)
        if n_entry:
            when = f"、{data['checked_on']} 確認" if data.get("checked_on") else ""
            parts.append(f"{len(ws)}階級に{n_entry}人がエントリー(日本レスリング協会の発表{when})")
        slug = ctx["slugs"].get(ev["id"])
        if slug:
            parts.append(f"開催回ページ: {bp.SITE}{U(f'/events/{slug}/')}")
        rows.append(f"- [{cfg['title']}]({bp.SITE}{U(f'/special/{key}/')}): " + "・".join(x for x in parts if x))
    if not rows:
        return []
    return ["## 特集(大きな大会の特設ページ。日程・会場・出場人数・前回の優勝者などをまとめています)"] + rows + [""]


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
   前回の優勝者の表・写真などの共通の部品も同じ色になる。白テーマでも、このページの中は藍のまま。
   作り(2026-12-13 運営者の依頼):四角い箱や丸いボタンを使わず、スポーツ中継のような大きな文字・線・帯で見せる */
.sp-theme{--sp-bg:#0b1030;--sp-bg2:#070a20;--sp-gold:#d9b45b;--sp-gold-hi:#f2dc9b;
  --bg:var(--sp-bg);--bg2:var(--sp-bg2);--surface:#121a42;--surface-2:#18214f;--ink:#f3efe3;--ink2:#cdd2ea;--ink3:#97a0c8;
  --line:#28316a;--line-hi:#3b4688;--pink:var(--sp-gold);--pink-fill:var(--sp-gold);--pink-deep:#b8913a;--pink-tint:rgba(217,180,91,.12);--pink-line:#6b5a2e;
  color-scheme:dark}
.sp-zone{background:var(--sp-bg);color:var(--ink);overflow-x:clip}
.sp-zone a{color:var(--sp-gold-hi)}

/* 頭:前回大会の写真を画面いっぱいに敷き、大会名と年を大きく */
.sp-hero{position:relative;overflow:hidden;background:var(--sp-bg2);color:#fff;min-height:min(88vh,860px);display:flex;align-items:flex-end}
.sp-bg{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:center 30%}
.sp-shade{position:absolute;inset:0;background:linear-gradient(0deg,var(--sp-bg) 0%,rgba(11,16,48,.88) 30%,rgba(11,16,48,.3) 66%,rgba(7,10,32,.55) 100%),linear-gradient(90deg,rgba(7,10,32,.7) 0%,rgba(7,10,32,0) 62%)}
.sp-hin{position:relative;width:100%;padding-top:12px;padding-bottom:0}
.sp-hero .crumbs,.sp-hero .crumbs a{color:rgba(255,255,255,.75)}
.sp-k{margin:min(20vh,170px) 0 8px;font-family:var(--num);font-weight:600;font-size:clamp(15px,1.6vw,20px);letter-spacing:.32em;color:var(--sp-gold)}
.sp-hero h1{margin:0;font-size:clamp(46px,8vw,104px);line-height:1.05;font-weight:900;letter-spacing:.02em;text-shadow:none;
  background:linear-gradient(180deg,#fff 0%,var(--sp-gold-hi) 55%,var(--sp-gold) 100%);-webkit-background-clip:text;background-clip:text;color:transparent}
.sp-hero h1 span{display:inline-block;margin-left:.3em;padding:.06em .5em;font-size:.34em;line-height:1.3;vertical-align:middle;letter-spacing:.1em;
  border-radius:4px;background:var(--sp-gold);color:var(--sp-bg2);-webkit-text-fill-color:var(--sp-bg2)}
.sp-n{margin:12px 0 0;font-size:15px;font-weight:700;color:rgba(255,255,255,.88)}
.sp-date{margin:22px 0 0;font-family:var(--num);font-size:clamp(40px,5.4vw,66px);line-height:1;letter-spacing:.02em}
.sp-date i{font-style:normal;color:var(--sp-gold);margin:0 .14em}
.sp-where{margin:8px 0 0;font-size:15px;color:rgba(255,255,255,.85)}
.sp-cd{margin:14px 0 0;font-size:15px;font-weight:700}
.sp-cd b{font-family:var(--num);font-size:38px;color:var(--sp-gold);margin:0 4px}
.sp-ctas{display:flex;flex-wrap:wrap;align-items:center;gap:16px 28px;margin-top:28px}
.sp-ctas .cta{display:inline-flex;align-items:center;min-height:58px;padding:0 48px 0 28px;background:var(--sp-gold);color:var(--sp-bg2);font-weight:900;font-size:16px;letter-spacing:.04em;text-decoration:none;clip-path:polygon(0 0,100% 0,calc(100% - 20px) 100%,0 100%);transition:background .15s}
.sp-ctas .cta:hover,.sp-ctas .cta:focus-visible{background:var(--sp-gold-hi)}
.sp-ctas .cta2{padding:10px 0 2px;color:#fff;font-weight:700;font-size:14.5px;text-decoration:none;border-bottom:1px solid rgba(255,255,255,.45)}
.sp-ctas .cta2:hover{border-color:var(--sp-gold);color:var(--sp-gold-hi)}
.sp-stats{list-style:none;margin:44px 0 0;padding:0;display:grid;grid-template-columns:repeat(4,minmax(0,1fr));border-top:2px solid var(--sp-gold)}
.sp-stats li{padding:18px 18px 20px}
.sp-stats li:first-child{padding-left:0}
.sp-stats li+li{border-left:1px solid rgba(255,255,255,.12)}
.sp-stats b{font-size:clamp(44px,5vw,70px);line-height:1;color:#fff}
.sp-stats small{margin-left:4px;font-size:15px;font-weight:700;color:var(--sp-gold)}
.sp-stats span{display:block;margin-top:6px;font-size:12.5px;color:var(--ink2)}
.sp-cr{margin:0;padding:0 0 18px;font-size:11px;color:var(--ink3)}

/* 帯:セクションごとに藍の濃さを変える(画面の端まで) */
.sp-sec,.sp #ev-news,.sp .ev-champs{position:relative;margin:0;padding:72px 0}
.sp-alt{background:var(--sp-bg2);box-shadow:0 0 0 100vmax var(--sp-bg2);clip-path:inset(0 -100vmax)}
.sp-sec h2,.sp #ev-news h2,.page.sp .wc-head h2{margin:0 0 22px;padding:0;border:0;font-size:clamp(34px,5.4vw,68px);line-height:1.04;font-weight:900;letter-spacing:-.01em}
.sp-sec h2 small,.page.sp .wc-head h2 small{margin-left:10px;font-family:var(--num);font-size:.42em;font-weight:600;letter-spacing:.02em;color:var(--sp-gold)}
.sp-lead{margin:24px 0 8px;max-width:40em;font-size:16px;line-height:1.8;color:var(--ink2)}
.sp .hint{color:var(--ink3)}

/* ページ内の移動:文字だけの帯 */
.sp-nav{position:relative;display:flex;flex-wrap:nowrap;gap:0 28px;margin:0;padding:0;overflow-x:auto;scrollbar-width:none;border-bottom:1px solid var(--line)}
.sp-nav::-webkit-scrollbar{display:none}
.page .sp-nav a,.sp-nav a{flex:none;min-height:54px;padding:0;border:0;border-bottom:2px solid transparent;border-radius:0;background:none;color:var(--ink2);font-size:14px;font-weight:700;white-space:nowrap}
.sp-nav a::after{content:none}
.sp-nav a:hover,.sp-nav a:focus-visible{border-color:var(--sp-gold);color:#fff}

/* PR ムービー */
.sp-pv video{display:block;width:100%;height:auto;background:#000;box-shadow:0 30px 80px rgba(0,0,0,.55)}
.sp-pv .hint{margin-top:14px}

/* 日程:日付を大きく、1日ずつ線で区切る */
.sp-days{list-style:none;margin:0 0 18px;padding:0}
.sp-days li{display:grid;grid-template-columns:minmax(160px,240px) minmax(0,1fr);gap:28px;padding:28px 0;border-top:1px solid var(--line)}
.sp-days li:first-child{border-top:2px solid var(--sp-gold)}
.sp-dl b{display:block;font-size:clamp(60px,7vw,92px);line-height:.85;color:var(--sp-gold)}
.sp-wd{display:block;margin-top:8px;font-size:13px;font-weight:700;color:var(--ink2)}
.sp-td{display:inline-block;margin-left:10px;padding:2px 9px;border-radius:4px;background:var(--sp-gold);color:var(--sp-bg2);font-size:12px;line-height:1.5}
.sp-dr{display:flex;flex-direction:column;justify-content:center;gap:10px}
.sp-fin{display:block;margin:0}
.sp-fin em{display:inline-block;min-width:5.5em;margin-right:6px;font-style:normal;font-size:12px;font-weight:700;letter-spacing:.08em;color:var(--sp-gold)}
.sp-fin i{display:inline-block;margin-right:16px;font-style:normal;font-family:var(--num);font-weight:600;font-size:26px;line-height:1.2;color:#fff}
.sp-semi em{color:var(--ink3)}
.sp-semi i{font-family:inherit;font-size:13px;font-weight:700;color:var(--ink2);margin-right:12px}
.sp-dv{font-size:13px;font-weight:700;color:var(--ink3)}
.sp-tbd{margin:0 0 6px;padding-top:18px;border-top:1px solid var(--line)}
.sp-tbd i{font-size:20px}

/* 階級ガイド:箱をやめて、線で区切った2列 */
.sp-st{display:table;margin:40px 0 0;padding-bottom:8px;font-size:22px;font-weight:900;border-bottom:2px solid var(--sp-gold)}
.sp-wg{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));column-gap:56px}
.sp-w{display:block;padding:26px 0;border-top:1px solid var(--line)}
.sp-st+.sp-wg .sp-w:nth-child(-n+2){border-top:0}
.sp-wh{display:flex;align-items:baseline;justify-content:space-between;gap:12px;margin-bottom:4px}
.sp-wh b{font-size:64px;line-height:.85;color:var(--sp-gold)}
.sp-wh b small{font-size:18px;margin-left:3px}
.sp-wh span{font-size:12.5px;color:var(--ink3);text-align:right}
.sp-wn{margin:10px 0 0;padding:8px 10px;border-left:3px solid var(--sp-gold);font-size:13px;line-height:1.6;color:var(--ink2)}
.sp-sl{margin:14px 0 6px;font-size:11.5px;font-weight:700;color:var(--ink3);letter-spacing:.16em}
.sp-seeds{list-style:none;margin:0;padding:0;display:grid;gap:8px}
.sp-seeds li{display:flex;gap:12px;align-items:baseline}
.sp-seeds b{flex:none;min-width:16px;font-family:var(--num);font-weight:600;font-size:24px;line-height:1;color:var(--sp-gold)}
.sp-seeds span{font-weight:900;font-size:16px;line-height:1.5}
.sp-seeds a{color:var(--ink);text-decoration:none}
.sp-seeds a:hover{color:var(--sp-gold-hi)}
.sp-seeds small{margin-left:8px;font-weight:400;font-size:12px;color:var(--ink3)}
.sp-notes b{font-family:inherit;font-size:15px}
.sp-bd{display:inline-block;margin:0 0 0 10px;padding:0 0 0 6px;border-left:2px solid var(--sp-gold);font-style:normal;font-size:11.5px;font-weight:700;line-height:1.3;color:var(--sp-gold-hi);text-decoration:none;vertical-align:1px}
a.sp-bd{color:var(--sp-gold-hi) !important}
a.sp-bd:hover{text-decoration:underline}
.sp-pdf{display:inline-block;margin:auto 18px 0 0;padding-top:12px;font-size:13px;font-weight:700;color:var(--sp-gold);text-decoration:none}
.sp-pdf:hover{text-decoration:underline}

/* 連覇・世界のメダル:大きな数字の順位表 */
.sp-cards{list-style:none;margin:0 0 18px;padding:0;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));column-gap:56px}
.sp-cards li{display:grid;grid-template-columns:auto minmax(0,1fr);grid-template-rows:auto auto;column-gap:22px;align-items:end;padding:22px 0;border-top:1px solid var(--line)}
.sp-big{grid-row:1 / 3;display:flex;flex-direction:column;align-items:flex-start;font-size:12px;font-weight:700;color:var(--sp-gold)}
.sp-big b{font-family:var(--num);font-weight:600;font-size:88px;line-height:.8;color:var(--sp-gold)}
#sp-world .sp-big{flex-direction:column-reverse;gap:6px;color:var(--ink3)}
#sp-world .sp-big b{font-family:inherit;font-weight:900;font-size:54px;line-height:1}
.sp-m1{color:#e8c766 !important}
.sp-m2{color:#c9ced8 !important}
.sp-m3{color:#c98d5a !important}
.sp-nm{font-size:24px;font-weight:900;line-height:1.25}
.sp-nm a{color:var(--ink);text-decoration:none}
.sp-nm a:hover{color:var(--sp-gold-hi)}
.sp-sub{font-size:13px;color:var(--ink3)}
.sp-more{font-weight:700;color:var(--sp-gold);text-decoration:none;border-bottom:1px solid var(--sp-gold)}

/* ニュース・前回の優勝者・写真(共通の部品)をこのページの作りに合わせる */
.sp .pl-news{max-width:none;grid-template-columns:repeat(3,minmax(0,1fr));gap:0 40px}
.sp .pl-news li{background:none;border:0;border-top:1px solid var(--line);border-radius:0;padding:16px 0}
.sp .pl-news a{font-size:17px;font-weight:900}
.sp .wc-col{padding:0;background:none;border:0;border-radius:0}
.sp .wc-col h3{padding-bottom:8px;border-bottom:2px solid var(--sp-gold);font-size:16px;color:#fff}
.sp .wc-w{font-size:22px}
.sp .pgrid a{border:0;border-radius:0}
.sp-sec .photos{margin-top:0}
.sp-note{margin:0;padding:40px 0 56px}

@media (max-width:900px){
  .sp-wg,.sp-cards{grid-template-columns:minmax(0,1fr)}
  .sp-st+.sp-wg .sp-w:nth-child(2){border-top:1px solid var(--line)}
  .sp .pl-news{grid-template-columns:minmax(0,1fr)}
}
@media (max-width:640px){
  .sp-hero{min-height:max(640px,92vh)}
  /* スマホでは頭の写真を全面に敷くと2人が大きく切れるので、上に幅いっぱいで敷き(高さは幅の1.15倍)、下は紺に溶かす(2026-12-15 運営者の依頼「もう少し引き気味に」) */
  .sp-bg{bottom:auto;height:115vw;-webkit-mask-image:linear-gradient(#000 68%,transparent);mask-image:linear-gradient(#000 68%,transparent)}
  .sp-k{margin-top:90px}
  .sp-hero h1 span{font-size:.4em;margin-left:.25em}
  .sp-n{font-size:13.5px}
  .sp-stats{grid-template-columns:repeat(2,minmax(0,1fr))}
  .sp-stats li:nth-child(odd){padding-left:0;border-left:0}
  .sp-stats li:nth-child(n+3){border-top:1px solid rgba(255,255,255,.12)}
  .sp-ctas .cta{width:100%;justify-content:center;padding:0 36px 0 24px}
  .sp-sec,.sp #ev-news,.sp .ev-champs{padding:52px 0}
  .sp-days li{grid-template-columns:minmax(0,1fr);gap:12px;padding:24px 0}
  .sp-dl{display:flex;align-items:baseline;gap:14px}
  .sp-wd{margin:0}
  .sp-fin:not(.sp-semi) i{font-size:22px;margin-right:12px}
  .sp-wh b{font-size:54px}
  .sp-big b{font-size:72px}
  .sp .pgrid{grid-template-columns:none;grid-auto-flow:column;grid-auto-columns:78%;overflow-x:auto;scroll-snap-type:x mandatory}
  .sp .pgrid li{scroll-snap-align:start}
}
/* 特設ページがある開催回のページ(天皇杯 2026 など)は、作りはそのまま色だけ紺と金(build_pages の event_page。2026-12-14) */
.evsp{--grad-a:var(--sp-gold-hi);--grad-b:var(--sp-gold)}
"""
SPECIAL_CSS += __import__("brackets").CSS
