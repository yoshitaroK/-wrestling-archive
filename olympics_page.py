"""
オリンピックの日本人メダリスト一覧のページ(/olympics/ と /en/olympics/)。#361・#417 の A。

データは player_results.csv の「大会名」が players.OLYMPICS にあり「成績」が1〜3位の行。数(金・銀・銅、人数)はすべてここから数える。

決まり
  - 住所(URL)は運営者が #415 で決めた /olympics/
  - メダルの数は Olympedia の「Japan in Wrestling」の大会ごとの数(OLYMPEDIA_COUNTS)と突き合わせる。
    合わない大会があれば build_report.json の olympics.mismatch に出し、ページの「照合しました」の文を出さない
  - 名前を出すのは選手ページがある人(公開=はい・未成年=いいえ)だけ。ほかの人は数には入れるが、名前は「—」
  - 更新日(CHECKED)は Olympedia と突き合わせた日。毎朝の更新では変えない。データを足したら突き合わせ直して、両方を直す
  - 五輪のマーク(輪)・大会のエンブレムは使わない。公式のページと間違われないように「非公式」と書く
"""
import os
from collections import Counter, defaultdict

import i18n
from i18n import L, N, U
import players as P

PATH = "/olympics/"
CHECKED = "2026-12-22"
OLYMPEDIA_LIST = "https://www.olympedia.org/countries/JPN/sports/WRE"
OLYMPEDIA_JPN = "https://www.olympedia.org/countries/JPN"  # 1948年・1980年に日本が参加しなかったことの出典
SPIRITS_URL = "https://wrestling-spirits.jp/worldchampions/"
UWW_URL = "https://uww.org/"
RANKS = ("1位", "2位", "3位")
SHORT = {"1位": "金", "2位": "銀", "3位": "銅"}
CLS = {"1位": "g", "2位": "s", "3位": "b"}
# Olympedia の「Japan in Wrestling」にある大会ごとのメダルの数(金, 銀, 銅)。CHECKED の日に数えた(ユースオリンピックは別なので入れない)
OLYMPEDIA_COUNTS = {
    1924: (0, 0, 1), 1928: (0, 0, 0), 1932: (0, 0, 0), 1936: (0, 0, 0), 1952: (1, 1, 0), 1956: (2, 1, 0), 1960: (0, 1, 0),
    1964: (5, 0, 1), 1968: (4, 1, 0), 1972: (2, 2, 0), 1976: (2, 0, 4), 1984: (2, 5, 2), 1988: (2, 2, 0), 1992: (0, 0, 1),
    1996: (0, 0, 1), 2000: (0, 1, 0), 2004: (2, 1, 3), 2008: (2, 3, 1), 2012: (4, 0, 2), 2016: (4, 3, 0), 2020: (5, 1, 1),
    2024: (8, 1, 2),
}
# 出場したがメダルの無かった大会の名前(player_results.csv に行が無いので、ここに書く)
NO_MEDAL_GAMES = {1928: ("アムステルダム 1928", "Amsterdam 1928"), 1932: ("ロサンゼルス 1932", "Los Angeles 1932"),
                  1936: ("ベルリン 1936", "Berlin 1936")}
# いまの氏名と、Olympedia に載っている大会のときの氏名が違う人。前の名前で探す人のために両方を出す
FORMER_NAMES = {"p-1d09f9": ("川井 梨紗子", "Risako Kawai"), "p-332d9e": ("向田 真優", "Mayu Mukaida")}


def games_label(name):
    """大会名(player_results.csv)→「パリ 2024」/ Paris 2024"""
    ja, en, _ = P.OLYMPICS[name]
    return L(ja.replace(" オリンピック代表", ""), en.replace(" Olympian", ""))


def load(root, ctx):
    """メダルの行を読む。{"medals": [行], "mismatch": [文]}。行は {year, game(大会名), pid, p(選手。名前を出さない人は None), rank, style, r}"""
    by_id = {p["id"]: p for p in ctx.get("players") or []}
    medals, seen = [], set()
    for r in P.read_csv(os.path.join(root, P.RESULTS_CSV)):
        game, rank = r.get("大会名", ""), r.get("成績", "")
        if game not in P.OLYMPICS or rank not in RANKS:
            continue
        key = (r.get("選手ID"), game, r.get("スタイル"), r.get("階級"))
        if key in seen:  # 同じ行が2つあっても1個に数える
            continue
        seen.add(key)
        # 大会の年は名前から取る(東京 2020 は開催が2021年でも 2020)
        medals.append({"year": int(P.OLYMPICS[game][1].replace(" Olympian", "")[-4:]), "game": game, "pid": r.get("選手ID", ""),
                       "p": by_id.get(r.get("選手ID", "")), "rank": rank, "style": r.get("スタイル", ""), "r": r})
    medals.sort(key=lambda m: (-m["year"], RANKS.index(m["rank"]), P.style_key(m["style"]), P.weight_key(m["r"].get("階級"))))
    got = {y: counts([m for m in medals if m["year"] == y]) for y in {m["year"] for m in medals}}
    mismatch = []
    for y in sorted(set(got) | set(OLYMPEDIA_COUNTS)):
        a, b = got.get(y, (0, 0, 0)), OLYMPEDIA_COUNTS.get(y)
        if a != b:
            mismatch.append(f"{y}年: このサイト {a} / Olympedia {b if b else '数を確かめていません'}(olympics_page.py の OLYMPEDIA_COUNTS)")
    return {"medals": medals, "mismatch": mismatch}


def prepare(root, ctx):
    """ctx["olympics"] に入れて、build_report.json に書く内容を返す"""
    d = ctx["olympics"] = load(root, ctx)
    g, s, b = counts(d["medals"])
    for x in d["mismatch"]:
        print(f"[オリンピック] メダルの数が Olympedia と合いません … {x}")
    return {"gold": g, "silver": s, "bronze": b, "medalists": len({m["pid"] for m in d["medals"]}),
            "hidden": sum(1 for m in d["medals"] if not m["p"]), "checked": CHECKED, "mismatch": d["mismatch"]}


def counts(ms):
    c = Counter(m["rank"] for m in ms)
    return tuple(c[k] for k in RANKS)


def _and(parts):
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


def tally(c):
    """(8, 1, 2) →「金メダル8個・銀メダル1個・銅メダル2個」/ 8 gold, 1 silver and 2 bronze medals。0個の色は書かない"""
    if i18n.en():
        return _and([f"{n} {P.MEDAL[k][1].lower()}" for k, n in zip(RANKS, c) if n]) + (" medal" if sum(c) == 1 else " medals")
    return "・".join(f"{P.MEDAL[k][0]}{n}個" for k, n in zip(RANKS, c) if n)


def person_name(m):
    """文の中に書く名前。日本語は空白を詰める。名前を出さない人は「—」"""
    if not m["p"]:
        return "—"
    n = P.pname(m["p"])
    return n if i18n.en() else n.replace(" ", "").replace("\u3000", "")


def former(m):
    return L(*FORMER_NAMES[m["pid"]]) if m["p"] and m["pid"] in FORMER_NAMES else ""


def years(d):
    ys = [m["year"] for m in d["medals"]]
    return min(ys), max(ys)


def _date(bp):
    return i18n.en_date(CHECKED) if i18n.en() else bp.fmt_date(CHECKED)


def lead(d, bp):
    """ページの最初の文。これだけで答えになるように、期間・数・内訳・出典・日付を入れる(#415 の付録の見本)"""
    g, s, b = counts(d["medals"])
    y0, y1 = years(d)
    n = len({m["pid"] for m in d["medals"]})
    return L(f"日本のレスリングは、{y0}年から{y1}年までのオリンピックで、金メダル{g}個・銀メダル{s}個・銅メダル{b}個、合わせて{g + s + b}個のメダルを獲得しています"
             f"(メダリストは{n}人。男子フリースタイル・男子グレコローマン・女子の合計。{_date(bp)}時点。出典:Olympedia、世界レスリング連合(UWW))。",
             f"Japanese wrestlers have won {g} gold, {s} silver and {b} bronze medals ({g + s + b} in total, by {n} wrestlers) at the Olympic Games from {y0} to {y1} "
             f"(men's freestyle, men's Greco-Roman and women's wrestling combined; as of {_date(bp)}; sources: Olympedia and United World Wrestling).")


STYLE_FULL = {"フリースタイル": ("男子フリースタイル", "men's freestyle"), "グレコローマン": ("男子グレコローマン", "men's Greco-Roman"),
              "女子": ("女子", "women's wrestling")}


def style_name(st):
    return L(*STYLE_FULL[st]) if st in STYLE_FULL else N(st)


def styles_of(ms):
    """メダルのあるスタイルを、フリースタイル → グレコローマン → 女子 の順に [(スタイル, 数)]"""
    c = Counter(m["style"] for m in ms)
    return [(st, c[st]) for st in sorted(c, key=P.style_key)]


def multi(d):
    """メダルを2個以上取った人。金の数 → 銀 → 銅 → 最初の年 の順。[その人のメダル(古い順)]"""
    by = defaultdict(list)
    for m in d["medals"]:
        by[m["pid"]].append(m)
    rows = [sorted(ms, key=lambda m: m["year"]) for ms in by.values() if len(ms) >= 2 and ms[0]["p"]]
    return sorted(rows, key=lambda ms: (tuple(-n for n in counts(ms)), ms[0]["year"]))


def faq(d):
    """[(質問, 答え)]。答えの数と名前はすべてデータから。冒頭の文に無いこと(内訳・いちばん多い人・最初の人)を答える"""
    ms = d["medals"]
    golds = [m for m in ms if m["rank"] == "1位"]
    if not golds:
        return []
    out = []
    y1 = years(d)[1]
    people = len({m["pid"] for m in golds})
    split = styles_of(golds)
    out.append((L("日本のレスリングのオリンピック金メダルは全部で何個ですか?", "How many Olympic gold medals has Japan won in wrestling?"),
                L(f"{y1}年大会までで{len(golds)}個です。内訳は" + "、".join(f"{style_name(st)}{n}個" for st, n in split) + f"で、金メダルを取った選手は{people}人です。",
                  f"{len(golds)}, up to the {y1} Games: " + _and([f"{n} in {style_name(st)}" for st, n in split]) + f". They were won by {people} different wrestlers.")))
    by = defaultdict(list)
    for m in sorted(golds, key=lambda m: m["year"]):
        if m["p"]:
            by[m["pid"]].append(m)
    top = max((len(v) for v in by.values()), default=0)
    if top >= 2:
        ans = [L(f"{person_name(v[0])}選手({'・'.join(games_label(m['game']) for m in v)})",
                 f"{person_name(v[0])} ({', '.join(games_label(m['game']) for m in v)})") for v in by.values() if len(v) == top]
        out.append((L("オリンピックの金メダルがいちばん多い日本のレスリング選手は誰ですか?", "Which Japanese wrestler has won the most Olympic gold medals?"),
                    L(f"{'と'.join(ans)}の{top}個です。", f"{_and(ans)}, with {top} gold medals.")))

    def one(m):
        wc = P.weight(m["r"])
        return L(f"{games_label(m['game'])}の{person_name(m)}選手({style_name(m['style'])} {wc}・{P.MEDAL[m['rank']][0]})",
                 f"{person_name(m)} at {games_label(m['game'])} ({style_name(m['style'])}, {wc}, {P.MEDAL[m['rank']][1].lower()})")
    f_all, f_gold = min(m["year"] for m in ms), min(m["year"] for m in golds)
    a, g = [m for m in ms if m["year"] == f_all], [m for m in golds if m["year"] == f_gold]
    if len(a) == len(g) == 1 and a[0]["p"] and g[0]["p"]:  # 最初の大会に2人いるときは「最初の人」と言えないので出さない
        out.append((L("日本人で最初にレスリングのオリンピックメダルを取ったのは誰ですか?", "Who was the first Japanese wrestler to win an Olympic medal?"),
                    L(f"最初のメダルは{one(a[0])}です。最初の金メダルは{one(g[0])}です。",
                      f"The first medal was won by {one(a[0])}. The first gold medal was won by {one(g[0])}.")))
    return out


def medal_badge(rank):
    return f'<span class="om om-{CLS[rank]}">{L(SHORT[rank], P.MEDAL[rank][1])}</span>'


def title_h1():
    return L("オリンピックの日本人メダリスト一覧(レスリング)", "Japan's Olympic Wrestling Medalists")


def link_text(d):
    y0, y1 = years(d)
    return L(f"オリンピックの日本人メダリスト一覧({y0}〜{y1}年)", f"Japan's Olympic wrestling medalists ({y0}–{y1})")


def link_html(ctx, cls="elink", short=False):
    """ほかのページからの入口。データが無ければ空。short=True はボタン用(スマートフォンで1行に収まるように年を書かない)"""
    d = ctx.get("olympics")
    return f'<a{f" class={chr(34)}{cls}{chr(34)}" if cls else ""} href="{U(PATH)}">{L("オリンピックの日本人メダリスト一覧", "Japan's Olympic medalists") if short else link_text(d)}</a>' if d and d["medals"] else ""


def medal_row(m, e):
    p = m["p"]
    if p:
        fm = former(m)
        name = (f'<a class="om-n" href="{U("/players/" + p["id"] + "/")}">{e(P.pname(p))}</a>'
                + (f'<small class="om-f">{L(f"大会のときの名前:{e(fm)}", f"competed as {e(fm)}")}</small>' if fm else ""))
    else:
        name = '<span class="om-n">—</span>'
    src = m["r"].get("出典URL", "")
    host = "Olympedia" if src.startswith(P.OLYMPEDIA) else "UWW"
    who = f'{person_name(m)} {games_label(m["game"])}'
    label = e(L(f"出典:{host}({who})", f"Source: {host} ({who})"))
    source = (f'<a class="om-src" href="{e(src)}" target="_blank" rel="noopener" aria-label="{label}">{L("出典", "Source")}</a>'
              if src.startswith("http") else "")
    return (f'<li>{medal_badge(m["rank"])}<span class="om-w">{name}<span class="om-c">{e(N(m["style"]))} {e(P.weight(m["r"]))}</span></span>{source}</li>')


def event_links(ms, ctx, bp):
    """その大会の、このサイトの中のページ(開催回ページと、国際大会の動画)"""
    import uww_page
    out = []
    for eid in dict.fromkeys(m["r"].get("開催回ID", "") for m in ms):
        if eid and eid in ctx["slugs"]:
            out.append(f'<a class="elink" href="{U("/events/" + ctx["slugs"][eid] + "/")}">{L("日本代表の全成績", "All Team Japan results")}</a>')
    got = uww_page.year_link(ctx.get("root") or ".", ctx, ms[0]["r"].get("開催年", ""), ev="オリンピック")
    if got:
        out.append(f'<a class="elink" href="{bp.e(got[0])}">{L(f"この大会の動画(UWW){got[1]}本", f"Videos from these Games (UWW): {got[1]}")}</a>')
    return f'<p class="elinks">{"".join(out)}</p>' if out else ""


def num_table(cap, head, rows, foot):
    """金・銀・銅・合計の表。rows は [(見出しの HTML, (金, 銀, 銅))]"""
    th = "".join(f'<th scope="col">{x}</th>' for x in [head, L("金", "Gold"), L("銀", "Silver"), L("銅", "Bronze"), L("計", "Total")])

    def cells(c):
        return "".join(f"<td>{n}</td>" if n else '<td class="z">0</td>' for n in (*c, sum(c)))
    body = "".join(f'<tr><th scope="row">{h}</th>{cells(c)}</tr>' for h, c in rows)
    return (f'<table class="om-t"><caption class="sr">{cap}</caption><thead><tr>{th}</tr></thead><tbody>{body}</tbody>'
            f'<tfoot><tr><th scope="row">{L("合計", "Total")}</th>{cells(foot)}</tr></tfoot></table>')


def ld(d, desc, crumbs, qa, bp):
    """CollectionPage(大会ごとの ItemList)と FAQPage。名前を出さない人は入れない。人の @id は選手ページと同じ"""
    parts = []
    for y in sorted({m["year"] for m in d["medals"]}, reverse=True):
        ms = [m for m in d["medals"] if m["year"] == y and m["p"]]
        if not ms:
            continue
        g = games_label(ms[0]["game"])
        items = []
        for i, m in enumerate(ms, 1):
            url = bp.SITE + U("/players/" + m["pid"] + "/")
            wc = P.weight(m["r"])
            who = {"@type": "Person", "@id": url + "#person", "name": P.pname(m["p"]), "url": url,
                   "award": L(f"{g} オリンピック レスリング {style_name(m['style'])} {wc} {P.MEDAL[m['rank']][0]}",
                              f"{P.MEDAL[m['rank']][1]} medal, {style_name(m['style'])} {wc}, {g} Olympic Games")}
            if former(m):
                who["alternateName"] = former(m)
            items.append({"@type": "ListItem", "position": i, "item": who})
        parts.append({"@type": "ItemList", "name": L(f"{g} オリンピック レスリングの日本人メダリスト", f"Japanese wrestling medalists at {g}"),
                      "url": f"{bp.SITE}{U(PATH)}#y{y}", "numberOfItems": len(items), "itemListElement": items})
    books = sorted({m["r"]["出典URL"] for m in d["medals"] if m["r"].get("出典URL", "").startswith("http") and not m["r"]["出典URL"].startswith(P.OLYMPEDIA)})
    page = {"@type": "CollectionPage", "name": title_h1(), "url": bp.SITE + U(PATH), "description": desc, "inLanguage": L("ja", "en"),
            "dateModified": CHECKED, "publisher": {"@id": bp.ORG_ID}, "isBasedOn": [OLYMPEDIA_LIST] + books, "hasPart": parts}
    graph = [bp.breadcrumb_ld(crumbs), page]
    if qa:
        graph.append({"@type": "FAQPage", "url": bp.SITE + U(PATH) + "#faq", "inLanguage": L("ja", "en"),
                      "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa]})
    return {"@context": "https://schema.org", "@graph": graph}


def build(ctx, bp):
    """[(path, doc, 更新日)]。メダルの行が1つも無いのはデータの故障なので、止めて知らせる(update.yml の git add が olympics/ を前提にしている)"""
    d = ctx["olympics"]
    if not d["medals"]:
        raise SystemExit("olympics_page.py: player_results.csv にオリンピックのメダルの行がありません")
    e = bp.e
    ms = d["medals"]
    y0, y1 = years(d)
    g, s, b = total = counts(ms)
    n_people = len({m["pid"] for m in ms})
    crumbs = [(L("トップ", "Home"), "/"), (L("オリンピックの日本人メダリスト", "Olympic medalists"), None)]
    title = L(f"レスリングのオリンピックメダリスト一覧|日本の金{g}・銀{s}・銅{b}({y0}〜{y1}年)", f"Japan's Olympic Wrestling Medalists ({y0}–{y1}): {g} Gold, {s} Silver, {b} Bronze")
    desc = L(f"日本のレスリングのオリンピックメダリスト{n_people}人の一覧。{y0}〜{y1}年の金{g}・銀{s}・銅{b}、合わせて{sum(total)}個のメダルを、大会・スタイル・階級ごとにまとめました(出典:Olympedia・UWW)。",
             f"All {n_people} Japanese wrestlers who won Olympic medals from {y0} to {y1}: {g} gold, {s} silver and {b} bronze, by Games, style and weight class.")
    qa = faq(d)
    h = bp.head(title, desc, PATH, "", ld(d, desc, crumbs, qa, bp), ctx["css"])
    h += '<main id="content" class="wrap page oly-page">' + bp.breadcrumb_html(crumbs)
    h += f'<p class="uww-eyebrow" aria-hidden="true">JAPAN {y0}–{y1}</p><h1>{title_h1()}</h1>'
    h += f'<p class="lead">{e(lead(d, bp))}</p>'
    # 大きな数字
    h += '<ul class="om-sum">' + "".join(
        f'<li class="om-{CLS[k]}"><span>{L(*P.MEDAL[k])}</span><b class="num">{n}</b></li>' for k, n in zip(RANKS, total)
    ) + f'<li><span>{L("合計", "Total")}</span><b class="num">{sum(total)}</b></li></ul>'
    h += L('<p class="hint">このページは Japan Wrestling Channel が公開資料をもとにまとめた非公式の記録で、IOC・JOC・日本レスリング協会の公式ページではありません。</p>',
           '<p class="hint">This is an unofficial record compiled by Japan Wrestling Channel from public sources, not an official page of the IOC, the JOC or the Japan Wrestling Federation.</p>')
    # 大会ごと・スタイルごとの表
    by_year = defaultdict(list)
    for m in ms:
        by_year[m["year"]].append(m)
    rows = [((f'<a href="#y{y}">{e(games_label(by_year[y][0]["game"]))}</a>' if y in by_year else e(L(*NO_MEDAL_GAMES[y]))),
             counts(by_year.get(y, []))) for y in sorted(set(by_year) | set(NO_MEDAL_GAMES), reverse=True)]
    h += f'<div class="om-cols"><section class="section" id="games"><h2>{L("大会ごとのメダルの数", "Medals by Games")}</h2>'
    h += num_table(L("大会ごとの金・銀・銅メダルの数", "Gold, silver and bronze medals by Games"), L("大会", "Games"), rows, total)
    none = L("・".join(str(y) for y in sorted(NO_MEDAL_GAMES)), _and([str(y) for y in sorted(NO_MEDAL_GAMES)]))
    o = f'<a href="{OLYMPEDIA_JPN}" target="_blank" rel="noopener">Olympedia</a>'
    h += '<p class="hint">' + L(
        f"大会名を押すと、その大会のメダリストへ移ります。{none}年は日本の選手が出場しましたが、メダルはありませんでした。日本は1948年は招待されず、1980年は大会をボイコットしたため、出場していません(出典:{o})。",
        f"Choose a Games to see its medalists. Japan competed in {none} but won no medals. Japan did not take part in 1948 (not invited) or 1980 (boycott) (source: {o}).") + "</p></section>"
    h += f'<div><section class="section" id="styles"><h2>{L("スタイルごとのメダルの数", "Medals by style")}</h2>'
    h += num_table(L("スタイルごとの金・銀・銅メダルの数", "Gold, silver and bronze medals by style"), L("スタイル", "Style"),
                   [(e(style_name(st)[:1].upper() + style_name(st)[1:]), counts([m for m in ms if m["style"] == st])) for st, _ in styles_of(ms)], total) + "</section>"
    # メダルが2個以上の人
    rows2 = multi(d)
    if rows2:
        h += (f'<section class="section" id="multi"><h2>{L("メダルを2個以上取った選手", "Wrestlers with two or more medals")}'
              f'<small>{L(f"{len(rows2)}人", i18n.plural(len(rows2), "wrestler"))}</small></h2><ul class="om-multi">')
        for pm in rows2:
            det = "".join(f'<span>{medal_badge(m["rank"])}{e(games_label(m["game"]))}</span>' for m in pm)
            h += f'<li><a class="om-n" href="{U("/players/" + pm[0]["pid"] + "/")}">{e(P.pname(pm[0]["p"]))}</a><span class="om-m">{det}</span></li>'
        h += "</ul></section>"
    h += "</div></div>"
    # 大会ごとのメダリスト
    h += f'<h2 class="om-h" id="medalists">{L("大会ごとのメダリスト", "Medalists by Games")}</h2>'
    for y in sorted(by_year, reverse=True):
        yms = by_year[y]
        gl = games_label(yms[0]["game"])
        fact = L(f"{gl} オリンピックで、日本のレスリングは{tally(counts(yms))}を獲得しました。", f"Japan won {tally(counts(yms))} in wrestling at {gl}.")
        h += (f'<section class="section om-y" id="y{y}"><h3>{e(gl)}</h3><p class="om-fact">{e(fact)}</p>'
              f'<ul class="om-list">{"".join(medal_row(m, e) for m in yms)}</ul>{event_links(yms, ctx, bp)}</section>')
    # 質問と答え
    if qa:
        h += (f'<section class="section om-qa" id="faq"><h2>{L("よくある質問", "Common questions")}</h2>'
              + "".join(f"<h3>{e(q)}</h3><p>{e(a)}</p>" for q, a in qa) + "</section>")

    # 出典
    def a(u, t):
        return f'<a href="{u}" target="_blank" rel="noopener">{t}</a>'
    h += f'<section class="section csrc" id="sources"><h2>{L("出典", "Sources")}</h2><ul>'
    h += L(f'<li>{a(OLYMPEDIA_LIST, "Olympedia「Japan in Wrestling」")}(オリンピックの記録のデータベース。英語):2016年大会までの成績</li>'
           f'<li>{a(UWW_URL, "世界レスリング連合(UWW)")}の公式結果:東京 2020・パリ 2024 の成績</li>',
           f'<li>{a(OLYMPEDIA_LIST, "Olympedia, Japan in Wrestling")}: results up to the 2016 Games</li>'
           f'<li>Official results of {a(UWW_URL, "United World Wrestling (UWW)")}: Tokyo 2020 and Paris 2024</li>') + "</ul>"
    if not d["mismatch"]:
        h += L(f'<p class="hint">{_date(bp)}に、すべての大会のメダルの数を Olympedia の一覧と照らし合わせ、一致することを確かめました。</p>',
               f'<p class="hint">On {_date(bp)} we checked the medal count of every Games against Olympedia, and they match.</p>')
    h += L(f'<p class="hint">関連する記録:レスリング・スピリッツの{a(SPIRITS_URL, "「オリンピック/世界チャンピオン」")}でも、オリンピックと世界選手権で優勝した選手が紹介されています。</p>',
           f'<p class="hint">Related: Wrestling Spirits also introduces {a(SPIRITS_URL, "Olympic and world champions")} (in Japanese).</p>')
    h += "</section>"
    h += (f'<p class="tosearch-line"><a href="{U("/champions/")}">{L("国内大会の歴代優勝者", "Past champions of Japanese tournaments")}</a> / '
          f'<a href="{U("/players/")}">{L("選手一覧", "All players")}</a> / <a href="{U("/uww/")}">{L("国際大会の動画", "International videos")}</a></p>')
    h += P.optout_note(listing=True)
    h += "</main>" + bp.footer(ctx["as_of"])
    return [(PATH, h, CHECKED)]


def llms_line(ctx, bp):
    """llms.txt の「主なページ」の1行"""
    d = ctx.get("olympics")
    if not d or not d["medals"]:
        return []
    g, s, b = counts(d["medals"])
    y0, y1 = years(d)
    return [f"- [オリンピックの日本人メダリスト一覧]({bp.SITE}{PATH}): レスリングで{y0}〜{y1}年に日本が取ったメダル(金{g}・銀{s}・銅{b})を、"
            f"大会・スタイル・階級・選手ごとに整理した非公式の記録(出典: Olympedia・UWW。{bp.fmt_date(CHECKED)}時点)"]


def llms_lines(ctx, bp):
    """llms-full.txt の節。大会ごとに1行。名前はページと同じ決まり(選手ページへのリンクは付けない)"""
    d = ctx.get("olympics")
    if not d or not d["medals"]:
        return []
    out = ["## オリンピックの日本人メダリスト(レスリング)", lead(d, bp), f"- ページ: {bp.SITE}{PATH}"]
    for y in sorted({m["year"] for m in d["medals"]}, reverse=True):
        ms = [m for m in d["medals"] if m["year"] == y]
        g, s, b = counts(ms)
        out.append(f"- {games_label(ms[0]['game'])}(金{g}・銀{s}・銅{b}): " + "、".join(
            f"{P.MEDAL[m['rank']][0]} {person_name(m)}({style_name(m['style'])} {P.weight(m['r'])}"
            + (f"。大会のときの名前は{former(m).replace(' ', '')}" if former(m) else "") + ")" for m in ms))
    return out + [""]


OLY_CSS = """
.champ-link.om-enter{margin:4px 0 14px}
.oly-page .section h2 small{margin-left:8px;font-size:12px;font-weight:400;color:var(--ink3)}
.om-sum{list-style:none;margin:0 0 10px;padding:0;display:grid;grid-template-columns:repeat(4,1fr);gap:10px}
.om-sum li{display:flex;flex-direction:column;padding:12px 16px 6px;background:var(--surface);border:1px solid var(--line);border-top:3px solid var(--line-hi);border-radius:var(--card-r)}
.om-sum span{font-size:13px;font-weight:700;color:var(--ink2)}
.om-sum b{font-size:52px;font-weight:600;line-height:1}
.om-sum .om-g{border-top-color:var(--st-post)}.om-sum .om-s{border-top-color:var(--st-unk)}.om-sum .om-b{border-top-color:var(--st-cancel)}
.om-cols{display:grid;grid-template-columns:1fr 1fr;gap:0 32px;align-items:start}
.om-t{width:100%;border-collapse:collapse;font-size:15px;background:var(--surface);border:1px solid var(--line)}
.om-t th,.om-t td{padding:5px 10px;line-height:1.3;border-top:1px solid var(--line);text-align:right}
.om-t th:first-child{text-align:left;font-weight:700}
.om-t thead th{border-top:0;font-size:12px;color:var(--ink2);font-weight:700}
.om-t td{font-family:var(--num);font-size:20px;line-height:1.1;width:13%}
.om-t td.z{color:var(--ink3)}
.om-t tbody th a{display:inline-block;padding:4px 0;color:var(--ink);text-decoration:underline;text-decoration-color:var(--pink-line);text-underline-offset:3px}
.om-t tbody th a:hover{color:var(--pink)}
.om-t tfoot th,.om-t tfoot td{border-top:2px solid var(--line-hi);background:var(--surface-2)}
.om{display:inline-flex;align-items:center;justify-content:center;flex:none;min-width:28px;height:26px;padding:0 7px;box-sizing:border-box;border-radius:999px;font-size:13px;font-weight:700;line-height:1}
.om.om-g{background:var(--st-post-bg);color:var(--st-post)}.om.om-s{background:var(--st-unk-bg);color:var(--st-unk)}.om.om-b{background:var(--st-cancel-bg);color:var(--st-cancel)}
html[lang=en] .om{min-width:58px;font-size:12px}
.om-n{font-weight:700;color:var(--ink)}
a.om-n{text-decoration:underline;text-decoration-color:var(--pink-line);text-underline-offset:3px}
a.om-n:hover{color:var(--pink)}
.om-multi{list-style:none;margin:0;padding:0}
.om-multi li{display:flex;flex-wrap:wrap;align-items:center;gap:2px 12px;padding:8px 0;border-top:1px solid var(--line)}
.om-multi li:first-child{border-top:0}
.om-multi a.om-n{padding:5px 0}
.om-m{display:flex;flex-wrap:wrap;gap:4px 12px;font-size:13px;color:var(--ink2)}
.om-m span{display:inline-flex;align-items:center;gap:5px}
.om-m .om{height:22px;min-width:24px;font-size:12px}
.om-h{margin:30px 0 0;font-size:19px}
.om-y{scroll-margin-top:70px}
.om-y h3{margin:0;font-size:19px}
.om-fact{margin:2px 0 8px;font-size:14px;color:var(--ink2)}
.om-list{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:8px}
.om-list li{display:flex;align-items:center;gap:10px;padding:8px 12px;background:var(--surface);border:1px solid var(--line);border-radius:var(--card-r)}
.om-w{flex:1;min-width:0;display:flex;flex-direction:column}
.om-w .om-n{align-self:flex-start;padding:3px 0}
.om-c,.om-f{font-size:12.5px;color:var(--ink2)}
.om-src{flex:none;padding:10px 0;font-size:12px;color:var(--ink2)}
.om-y .elinks{margin:10px 0 0}
.om-qa h3{margin:16px 0 2px;font-size:16px}
.om-qa p{margin:0;max-width:70ch}
@media (max-width:760px){.om-cols{grid-template-columns:1fr}.om-sum{gap:6px}.om-sum li{padding:9px 10px 3px}.om-sum span{font-size:12px}.om-sum b{font-size:38px}
.om-list{grid-template-columns:1fr;gap:0;border-top:1px solid var(--line)}.om-list li{padding:0;border:0;border-bottom:1px solid var(--line);border-radius:0;background:none}
.om-w{flex-direction:row;flex-wrap:wrap;align-items:baseline;gap:0 10px;padding:6px 0}.om-w .om-n{align-self:auto;padding:5px 0}.om-src{padding:12px 0 12px 8px}}
"""
