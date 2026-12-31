"""
大会ごとの歴代優勝者のページ(champions/)。日本語版と英語版(/en/champions/)を作る

  /champions/            … 歴代優勝者のまとめ(大会の一覧と、何年分の記録があるか)
  /champions/<大会ID>/   … その大会の歴代優勝者の表(例: /champions/tenno-cup/)

データは3つ。
  - player_results.csv の「成績」が「1位」の行。開催回ID → data.json の events → series で大会にまとめる
    所属は、その行の「所属」(大会のときのもの)。空欄なら出さない(players.csv の今の所属で埋めない)
  - champions.csv … 古い年の優勝者。日本レスリング協会『歴代記録』(レスリング・スピリッツ調べ)の PDF から
    _work/champions/ のスクリプトで作った(大会ID, スタイル, 開催年, 階級, 氏名, 所属, 出典URL)。毎朝の自動更新では変わらない
  同じ大会・スタイル・年・階級に両方あるときは player_results.csv を使う(食い違いは build_report.json に出す)
  - event_results.csv … 結果(速報)の「1位」。上の2つにまだ無い大会・スタイル・年・階級だけに入れ、年の下に「速報」と付ける。
    協会の入賞者一覧(player_results.csv)が入ると、自動でそちらに置き換わる(#513)

決まり(/grill-me で決定)
  - 国内の大会だけ(data.json の series の scope が「海外」の大会は載せない)。新人戦の部は載せない
  - スタイルごと(フリースタイル → グレコローマン → 女子)に表を1つ。縦に年(新しい年が上)、横に階級。
    階級の区分が変わった年で表を分ける
  - 優勝者の名前は選手ページへのリンク(公開している選手だけ)。
    players.csv で「公開」が「はい」でない人・「未成年」が「いいえ」でない人は名前だけ(リンクなし)。「未成年」が「はい」の人は「—」
  - champions.csv の人は、players.csv の氏名(別表記も含む)が1人だけ一致するときだけ、その人として扱う。
    直近6年分(データ更新日の年から数えて)で所属が高校・中学などの人は「—」
  - 出典はページの一番下にまとめて載せる

英語版(#76、運営者の答えは案 A)
  - 名前は、選手ページがある人(ローマ字が確かな人)だけ出す。ほかは「—」(機械で作った綴りは出さない)
  - 所属は en_names.csv に英語名があるものだけ出す(英語版に日本語を出さない)
  - ページの上に、名前は日本語版で見られることと、日本語版へのリンクを出す
"""
import os
import re
import unicodedata
from collections import defaultdict

import i18n
from i18n import L, N, U
import players as P

STYLES = ["フリースタイル", "グレコローマン", "女子"]
# 歴代優勝者のページを作らない大会(選手ページ用に一部の選手の成績しか入れていないもの)
NO_CHAMPIONS = {"kokutai"}
# まとめページでの大会の並び順(ここにない大会は後ろに、名前順で並ぶ)
ORDER = ["tenno-cup", "meiji-cup", "intercollegiate", "university-championship", "university-greco",
         "east-spring", "east-autumn", "shakaijin"]
# 天皇杯・明治杯は、高校生だった優勝者も名前と所属を出す(運営者の決定 2026-12-30。search_index.OPEN_SERIES)。リンクは付けない
HERE_NOTE_OPEN = "高校生の優勝者は名前と所属だけを載せ、選手ページへのリンクは付けていません。中学生以下の選手は名前を載せていません(—)。"
HERE_NOTE_MINOR = "未成年の選手(最近6年の記録で高校・中学などに所属していた選手を含む)は名前を載せていません(—)。"
CHAMPIONS_CSV = "champions.csv"
LIVE_SOURCE = "結果の速報(レスリング・スピリッツの記事)"
LIVE_SOURCE_EN = "live results (from Wrestling Spirits articles)"
HISTORY_SOURCE = "日本レスリング協会『歴代記録』(レスリング・スピリッツ調べ)"
HISTORY_SOURCE_EN = "the Japan Wrestling Federation's historical records (compiled by Wrestling Spirits)"
RECENT_YEARS = 6
# 所属が高校・中学など(未成年とみなす)。「高教」(高校の先生)などは除く
SCHOOL_RE = re.compile(r"(高校|高等学校|中学|中等教育|高専|[^大]高$|[^大]中$|小学校|小$)")
# 昔の階級名の並び順
CLASSIC = ["ペーパー級", "ライトフライ級", "フライ級", "バンタム級", "フェザー級", "ライト級", "ウエルター級", "ミドル級",
           "ライトヘビー級", "ヘビー級"]
CLASSIC_EN = ["Paperweight", "Light flyweight", "Flyweight", "Bantamweight", "Featherweight", "Lightweight", "Welterweight",
              "Middleweight", "Light heavyweight", "Heavyweight"]
STYLE_ANCHOR = ["fs", "gr", "ww"]
STYLE_SHORT_EN = {"フリースタイル": "FS", "グレコローマン": "GR", "女子": "WW"}


def here_note(sid):
    """名前を載せない人についての注記。天皇杯・明治杯だけ、高校生の名前を出すので文が違う"""
    import search_index
    return HERE_NOTE_OPEN if sid in search_index.OPEN_SERIES else HERE_NOTE_MINOR


def wname(w):
    """階級の表示。英語版は「100kg以上」→「100kg+」、昔の階級名は英語にする"""
    if not i18n.en():
        return w
    if w in CLASSIC:
        return CLASSIC_EN[CLASSIC.index(w)]
    return re.sub(r"以上$", "+", w or "")


def roman_by_id(ctx):
    """選手ID → ローマ字(英語版の名前。選手ページがある人だけ)"""
    if "_roman_by_id" not in ctx:
        ctx["_roman_by_id"] = {p["id"]: p.get("roman", "") for p in ctx.get("players") or []}
    return ctx["_roman_by_id"]


def shown_name(name, pid, ctx):
    """表に出す名前。英語版は選手ページがあってローマ字のある人だけ(ほかは空 → 「—」)"""
    if not i18n.en():
        return name
    return roman_by_id(ctx).get(pid, "") if pid else ""


def shown_club(club):
    """所属。英語版は英語名があるものだけ"""
    if not i18n.en():
        return club
    return i18n.names_table().get(club, "")


def wkey(w):
    """階級の並び順(軽い順)。「100kg以上」は「100kg」の後ろ。昔の階級名は CLASSIC の順"""
    if w in CLASSIC:
        return (CLASSIC.index(w), 0)
    m = re.match(r"(\d+)", w or "")
    return (int(m.group(1)), 1 if "以上" in w else 0) if m else (999, 0)


def name_key(s):
    """名前をくらべるときの形(全角半角・空白・中点の違いを無視する)"""
    return re.sub(r"[\s・･]", "", unicodedata.normalize("NFKC", s or ""))


def load(root, data):
    """大会ごとの優勝者を {大会ID: {スタイル: {年: {階級: [(氏名, 所属, 選手ID or None, 隠す), …]}}}} にまとめる"""
    people = {r.get("選手ID", ""): r for r in P.read_csv(os.path.join(root, P.PLAYERS_CSV))}
    results = P.read_csv(os.path.join(root, P.RESULTS_CSV))
    ev_by_id = {ev["id"]: ev for ev in data.get("events", [])}
    S = {s["id"]: s for s in data.get("series", [])}
    table = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: defaultdict(list))))
    sources = defaultdict(lambda: defaultdict(set))  # 大会ID → 年 → {(出典URL, スタイル)}
    report = {"rows": 0, "hidden_minor": 0, "no_link": 0, "skipped_unknown_event": 0}
    for r in results:
        if r.get("成績") != "1位":
            continue
        style = r.get("スタイル", "")
        if style not in STYLES:  # 新人戦の部は載せない
            continue
        ev = ev_by_id.get(r.get("開催回ID", ""))
        if not ev:
            report["skipped_unknown_event"] += 1
            continue
        s = S.get(ev["series"])
        if not s or s.get("scope") == "海外" or s["id"] in NO_CHAMPIONS:
            continue
        p = people.get(r.get("選手ID", ""), {})
        minor = P.is_yes(p.get("未成年"))
        public = P.is_yes(p.get("公開")) and P.is_adult(p.get("未成年")) and not minor
        year = int(r.get("開催年") or ev["year"])
        table[s["id"]][style][year][r.get("階級", "")].append(
            {"name": p.get("氏名", ""), "club": P.club_name(r.get("所属", "")), "id": p.get("選手ID") if public else None, "hidden": minor})
        if r.get("出典URL", "").startswith("http"):
            sources[s["id"]][year].add((r["出典URL"], style))
        report["rows"] += 1
        report["hidden_minor"] += minor
        report["no_link"] += (not public and not minor)
    history = load_history(root, data, people, table, S, report)
    # 速報は最後に足す(先に足すと、確定した記録の champions.csv より速報が勝ってしまう)
    live = load_live(root, data, people, table, ev_by_id, report)
    return table, sources, history, live, report


def load_live(root, data, people, table, ev_by_id, report):
    """event_results.csv(結果の速報)の1位を、まだ記録のないマスにだけ table に足す。返すのは {大会ID: {年: {(出典URL, スタイル)}}}。
    行は検索欄・llms-full.txt と同じ search_index.adult_result_rows で絞る(高校生以下の部・高校/中学の所属・
    大人と確かめられていない人と同じ名前は入れない。天皇杯・明治杯の高校生は入れる)。歴代優勝者の表がすでにある大会だけに足し、新しい大会のページは作らない"""
    import search_index
    live = defaultdict(lambda: defaultdict(set))
    report["live_rows"], report["live_dropped"] = 0, {}
    rows, _ = search_index.adult_result_rows(root, search_index.minor_names(root), search_index.adult_events(data))
    shown = {(r["開催回ID"], r.get("種別"), r.get("階級"), r["氏名"].strip()) for r in rows}
    by_name = defaultdict(set)
    for pid, p in people.items():
        for n in [p.get("氏名", "")] + (p.get("別表記") or "").split(";"):
            if n.strip():
                by_name[P.same_name(n)].add(pid)
    filled = {(sid, st, y, w) for sid, sts in table.items() for st, ys in sts.items() for y, ws in ys.items() for w in ws}
    for r in P.read_csv(os.path.join(root, P.EVENT_RESULTS_CSV)):
        ev = ev_by_id.get(r.get("開催回ID", ""))
        if (r.get("成績") or "").strip() != "1位" or not ev or ev["series"] not in table:
            continue
        name = (r.get("氏名") or "").strip()
        if (r["開催回ID"], r.get("種別"), r.get("階級"), name) not in shown:
            # 載せない1位(新人戦・高校生など)。黙って落とさず、大会ごとの件数を build_report.json に出す
            report["live_dropped"][r["開催回ID"]] = report["live_dropped"].get(r["開催回ID"], 0) + 1
            continue
        div, w, year = (r.get("種別") or "").strip(), (r.get("階級") or "").strip(), int(ev["year"])
        style = next((s for s in STYLES if s in div), "")  # 「男子フリースタイル」→「フリースタイル」
        if not style or not w or (ev["series"], style, year, w) in filled:
            continue
        ids = by_name.get(P.same_name(name), set())
        # 高校生(天皇杯・明治杯だけここに来る)は、同じ名前の大人の選手と結びつけない
        p = people[next(iter(ids))] if len(ids) == 1 and not search_index.is_school(r.get("所属")) else None
        public = bool(p and P.is_yes(p.get("公開")) and P.is_adult(p.get("未成年")))
        table[ev["series"]][style][year][w].append({"name": p["氏名"] if p else name, "club": (r.get("所属") or "").strip(),
                                                    "id": p.get("選手ID") if public else None, "hidden": False, "live": True})
        if (r.get("出典URL") or "").startswith("http"):
            live[ev["series"]][year].add((r["出典URL"], style))
        report["live_rows"] += 1
    return live


def live_years(t):
    """速報の優勝者が1人でも入っている年(新しい順)"""
    return sorted({y for st in t.values() for y, ws in st.items() if any(x.get("live") for xs in ws.values() for x in xs)}, reverse=True)


def live_text(t):
    """「2026年は結果の速報を含みます」の文(速報が無ければ空)"""
    ys = live_years(t)
    if not ys:
        return ""
    return L("・".join(str(y) for y in ys) + "年は結果の速報を含みます。", " " + ", ".join(str(y) for y in ys) + " includes live results.")


def load_history(root, data, people, table, S, report):
    """champions.csv(古い年の優勝者)を table に足す。返すのは {大会ID: {(出典URL, スタイル): [年, …]}}"""
    import search_index
    path = os.path.join(root, CHAMPIONS_CSV)
    history = defaultdict(lambda: defaultdict(set))
    if not os.path.exists(path):
        return history
    by_name = defaultdict(set)
    for pid, p in people.items():
        for n in [p.get("氏名", "")] + (p.get("別表記") or "").split(";"):
            if name_key(n):
                by_name[name_key(n)].add(pid)
    as_of = str(data.get("as_of") or "")
    this_year = int(as_of[:4]) if as_of[:4].isdigit() else 0
    site_cells = {(sid, st, y, w) for sid, sts in table.items() for st, ys in sts.items() for y, ws in ys.items() for w in ws}
    added = defaultdict(list)
    report.update({"history_rows": 0, "history_linked": 0, "history_hidden": 0, "history_open": 0, "history_site_preferred": 0,
                   "history_mismatch": []})
    for r in P.read_csv(path):
        sid, style, w = r.get("大会ID", ""), r.get("スタイル", ""), r.get("階級", "")
        if sid not in S or style not in STYLES or not (r.get("開催年") or "").isdigit():
            continue
        year = int(r["開催年"])
        key = (sid, style, year, w)
        if key in site_cells:  # player_results.csv を優先する
            report["history_site_preferred"] += 1
            site = sorted(name_key(x["name"]) for x in table[sid][style][year][w])
            if name_key(r.get("氏名")) not in site:
                report["history_mismatch"].append(f"{sid} {style} {year} {w}: サイト「{'・'.join(x['name'] for x in table[sid][style][year][w])}」/ 歴代記録「{r.get('氏名')}」")
            continue
        added[key].append(r)
    for (sid, style, year, w), rows in added.items():
        for r in rows:
            ids = by_name.get(name_key(r.get("氏名")), set())
            p = people.get(next(iter(ids))) if len(ids) == 1 else None
            club = r.get("所属", "")
            minor = bool(p and P.is_yes(p.get("未成年")))
            if this_year and year > this_year - RECENT_YEARS and SCHOOL_RE.search(club):
                minor = True
            school = minor
            if minor and sid in search_index.OPEN_SERIES and search_index.HIGH_SCHOOL_RE.search(P.norm(club)):
                minor = False  # 天皇杯・明治杯の高校生は、名前と所属だけ出す(リンクなし)
                report["history_open"] += 1
            public = bool(p and P.is_yes(p.get("公開")) and P.is_adult(p.get("未成年"))) and not minor and not school
            table[sid][style][year][w].append({"name": p["氏名"] if p else r.get("氏名", ""), "club": club,
                                                "id": p.get("選手ID") if public else None, "hidden": minor})
            if r.get("出典URL", "").startswith("http"):
                history[sid][(r["出典URL"], style)].add(year)
            report["history_rows"] += 1
            report["history_linked"] += public
            report["history_hidden"] += minor
    return history


def eras(by_year):
    """階級の区分が同じ年をまとめる(新しい年から)。[(年のリスト, 階級のリスト), …]
    ある年に記録のない階級があっても(片方の階級がもう片方に全部含まれていれば)同じ区分とみなし、そのマスは「—」にする"""
    out = []
    for y in sorted(by_year, reverse=True):
        ws = set(by_year[y])
        if out and (ws <= out[-1][1] or out[-1][1] <= ws):
            out[-1][0].append(y)
            out[-1][1] |= ws
        else:
            out.append([[y], ws])
    return [(ys, sorted(ws, key=wkey)) for ys, ws in out]


def years_text(years):
    ys = sorted(set(years))
    if len(ys) <= 4:
        return "・".join(str(y) for y in ys) + "年"
    return f"{ys[0]}〜{ys[-1]}年({len(ys)}年分)"


def years_short(years):
    """題名・説明文用の年の書き方。かっこを入れない(例「1934〜2025年」「2024・2025年」)。本文の years_text は変えない"""
    ys = sorted(set(years))
    if len(ys) <= 4:
        return "・".join(str(y) for y in ys) + "年"
    return f"{ys[0]}〜{ys[-1]}年"


def all_years(t):
    return sorted({y for st in t.values() for y in st})


def edition_link(sid, year, ctx):
    """その年の開催回ページ(あれば)"""
    for ev in ctx["events_by_series"].get(sid, []):
        if ev["year"] == year and ev["id"] in ctx["slugs"]:
            return "/events/" + ctx["slugs"][ev["id"]] + "/"
    return ""


def shown_winner(w, ctx):
    """優勝者1人の (名前, 所属)。名前を載せない人(未成年など)は ("", "")。表(cell)と llms-full.txt の両方で使う"""
    name = "" if w["hidden"] else shown_name(w["name"], w["id"], ctx)
    return (name, shown_club(w["club"])) if name else ("", "")


def cell(winners, e, ctx):
    if not winners:
        return '<td class="none">—</td>'
    parts = []
    for w in winners:
        name, club = shown_winner(w, ctx)
        if not name:
            parts.append('<span class="cw">—</span>')
            continue
        nm = f'<a href="{U("/players/" + w["id"] + "/")}">{e(name)}</a>' if w["id"] else e(name)
        club = f'<small>{e(club)}</small>' if club else ""
        parts.append(f'<span class="cw">{nm}{club}</span>')
    return "<td>" + "".join(parts) + "</td>"


def style_tables(sid, by_year, ctx, e):
    h = ""
    for years, ws in eras(by_year):
        if i18n.en():
            cap = "Weight classes, " + (f"{years[-1]}–{years[0]}" if len(years) > 1 else str(years[0]))
        else:
            cap = (f"{years[-1]}〜{years[0]}年" if len(years) > 1 else f"{years[0]}年") + "の階級"
        head = "".join(f'<th scope="col">{e(wname(w))}</th>' for w in ws)
        rows = ""
        for y in years:
            link = edition_link(sid, y, ctx)
            yh = f'<a href="{U(link)}">{y}</a>' if link else str(y)
            if any(x.get("live") for xs in by_year[y].values() for x in xs):
                yh += f'<small class="ch-live">{L("速報", "Live")}</small>'
            rows += f'<tr><th scope="row">{yh}</th>' + "".join(cell(by_year[y].get(w), e, ctx) for w in ws) + "</tr>"
        h += (f'<div class="ctable"><table class="champs"><caption>{e(cap)}</caption>'
              f'<thead><tr><th scope="col">{L("年", "Year")}</th>{head}</tr></thead><tbody>{rows}</tbody></table></div>')
    return h


RANK_MIN = 3     # ランキングに載せるのは優勝この回数以上の選手
RANK_TOP = 120   # 上位この順位まで(同じ回数の人は全員)。天皇杯の4回優勝の人(101位)が全員入る線
RANK_SERIES = {"tenno-cup", "meiji-cup"}  # ランキングを出す大会(天皇杯・明治杯だけ)
# ランキングで同じ字として数える旧字・異体字(players.VARIANTS に足りないもの。成國と成国、金澤と金沢など)
RANK_VARIANTS = str.maketrans("國澤嶋龍實廣瀨櫻惠榮", "国沢島竜実広瀬桜恵栄")


def ranking(t):
    """優勝回数のランキング。表の1マス(スタイル・年・階級)を1回と数え、名前が同じ人をまとめる。
    異体字(須崎と須﨑、高橋と髙橋など)は同じ名前として数え、表示は一番新しい年の書き方にする。
    名前を載せていない人(未成年など)は数えない。[(順位, 名前, 選手ID, 回数, {スタイル: 回数}, 最初の年, 最後の年), …]"""
    people = {}
    for st, by_year in t.items():
        for y, ws in by_year.items():
            for w, winners in ws.items():
                for x in winners:
                    if x["hidden"] or not name_key(x["name"]):
                        continue
                    p = people.setdefault(name_key(x["name"]).translate(P.VARIANTS).translate(RANK_VARIANTS),
                                          {"name": x["name"], "id": None, "n": 0, "st": defaultdict(int), "ys": set()})
                    if not p["ys"] or y > max(p["ys"]):
                        p["name"] = x["name"]
                    p["id"] = p["id"] or x["id"]
                    p["n"] += 1
                    p["st"][st] += 1
                    p["ys"].add(y)
    rows = sorted((p for p in people.values() if p["n"] >= RANK_MIN), key=lambda p: (-p["n"], min(p["ys"]), p["name"]))
    out, rank = [], 0
    for i, p in enumerate(rows):
        if i == 0 or p["n"] != rows[i - 1]["n"]:
            rank = i + 1
            if rank > RANK_TOP:
                break
        out.append((rank, p["name"], p["id"], p["n"], dict(p["st"]), min(p["ys"]), max(p["ys"])))
    return out


def ranking_html(s, t, e, ctx):
    if s["id"] not in RANK_SERIES:
        return ""
    rows = ranking(t)
    if len(rows) < 3:
        return ""
    en = i18n.en()
    body = ""
    for rank, name, pid, n, sts, y0, y1 in rows:
        name = shown_name(name, pid, ctx) or "—"
        nm = f'<a href="{U("/players/" + pid + "/")}">{e(name)}</a>' if pid else e(name)
        short = STYLE_SHORT_EN if en else {"フリースタイル": "フリー", "グレコローマン": "グレコ", "女子": "女子"}  # スマホで1行に収まるよう短く
        style = L("・", " · ").join(f"{short[st]}{L('', ' ')}{c}" if len(sts) > 1 else short[st]
                                   for st, c in sorted(sts.items(), key=lambda x: STYLES.index(x[0])))
        years = (str(y0) if y0 == y1 else f"{y0}–{y1}") if en else (f"{y0}年" if y0 == y1 else f"{y0}〜{y1}年")
        body += (f'<tr><th scope="row">{rank}</th><td class="rn">{nm}</td><td class="rc"><b>{n}</b>{L("回", "")}</td>'
                 f'<td class="rs">{e(style)}</td><td class="ry">{years}</td></tr>')
    sname = N(s["name"])
    hint = L(f'{e(sname)}で{RANK_MIN}回以上優勝した選手(上位{RANK_TOP}位まで)。'
             '1つの大会で1つの階級に優勝したら1回と数えています。名前の表記が同じ人を同じ選手として数えています。',
             f'Wrestlers who have won the {e(sname)} at least {RANK_MIN} times (top {RANK_TOP}). '
             'Each title in one weight class at one edition counts as one. Wrestlers without a player page are shown as "—".')
    hint += live_text(t)
    return (f'<section class="section" id="rank"><h2>{L("優勝回数ランキング", "Most titles")}</h2>'
            f'<p class="hint">{hint}</p>'
            f'<div class="ctable"><table class="champs rank"><thead><tr><th scope="col">{L("順位", "Rank")}</th><th scope="col">{L("選手", "Wrestler")}</th>'
            f'<th scope="col">{L("優勝回数", "Titles")}</th><th scope="col">{L("スタイル", "Style")}</th><th scope="col">{L("優勝した年", "Years")}</th></tr></thead>'
            f'<tbody>{body}</tbody></table></div></section>')


def years_text_en(years):
    ys = sorted(set(years))
    if len(ys) <= 4:
        return ", ".join(str(y) for y in ys)
    return f"{ys[0]}–{ys[-1]}, {len(ys)} years"


def span_text(years):
    return years_text_en(years) if i18n.en() else years_text(years)


def en_note(path, e):
    """英語版のページの上に出す、日本語版への案内(#76 案 A)"""
    return ('<p class="hint champ-ja">Names are shown only for wrestlers who have a player page on this site, '
            'so that we never show a guessed spelling. Other names (mostly from earlier years) are shown as "—"; '
            f'you can see them on the <a href="{e(path)}" hreflang="ja">Japanese version of this page</a> (<span lang="ja">日本語版</span>).</p>')


def article_day(url):
    """速報の出典の記事の日付「(12月25日の記事)」。同じ大会の記事が日ごとに並ぶので、見分けられるように添える。日付が読めない URL は空"""
    m = P.SOURCE_DATE_RE.search(url)
    if not m:
        return ""
    return L(f"({int(m.group(2))}月{int(m.group(3))}日の記事)", f" ({P.MONTHS_EN[int(m.group(2)) - 1][:3]} {int(m.group(3))})")


def dataset_ld(name, years, src, hist, path, bp, t, live):
    """歴代優勝者の表を Dataset として書く(#281)。値はデータから出せるものだけにする。
    - temporalCoverage はページに出す年の範囲(いちばん古い年/いちばん新しい年)
    - isBasedOn はページ下の「出典」と同じ URL だけ
    - creator は運営者(協会を作者にしない)
    - dateModified は書かない(data["as_of"] は毎朝変わるが、この表は毎朝の更新では変わらないため)
    - license は出典に無いので書かない(Search Console の「推奨項目なし」の警告は許容する)"""
    if not years:
        return None
    urls = sorted({u for y in src for u, _ in src[y]} | {u for u, _ in hist} | {u for y in live for u, _ in live[y]})
    cover = f"{years[0]}/{years[-1]}" if years[0] != years[-1] else str(years[0])
    if i18n.en():
        based = " and ".join(x for x in ["the lists of medalists published by the Japan Wrestling Federation" if src else "",
                                         HISTORY_SOURCE_EN if hist else ""] if x)
        dname = f"{name}: past champions by style, weight class and year"
        ddesc = (f"Champions of the {name} (Japan) by wrestling style, weight class and year. It covers {years_text_en(years)}. "
                 + (f"Compiled by Japan Wrestling Channel from {based}." if based else "Compiled by Japan Wrestling Channel."))
        ddesc += f"{live_text(t)[:-1]} from Wrestling Spirits articles." if live else ""
    else:
        based = "と".join(x for x in ["日本レスリング協会が公開している入賞者一覧" if src else "", HISTORY_SOURCE if hist else ""] if x)
        dname = f"{name} 歴代優勝者(スタイル・階級・年別)"
        ddesc = (f"{name}の歴代優勝者を、スタイル・階級・年ごとにまとめた表です。対象は{years_text(years)}の記録です。"
                 + (f"{based}をもとに、Japan Wrestling Channel がまとめました。" if based else "Japan Wrestling Channel がまとめました。"))
        ddesc += f"{'・'.join(str(y) for y in live_years(t))}年は{LIVE_SOURCE}を含みます。" if live else ""
    if len(ddesc) < 50:  # Google の決まり(Dataset の description は50字以上)
        return None
    d = {"@type": "Dataset", "name": dname, "description": ddesc, "url": bp.SITE + U(path),
         "temporalCoverage": cover, "creator": {"@id": bp.ORG_ID}, "inLanguage": L("ja", "en")}
    if urls:
        d["isBasedOn"] = urls
    return d


def series_page(s, t, src, hist, ctx, bp, live):
    import search_index
    e = bp.e
    en = i18n.en()
    path = f"/champions/{s['id']}/"
    name = N(s["name"])
    years = all_years(t)
    span = span_text(years)
    crumbs = [(L("トップ", "Home"), "/"), (L("歴代優勝者", "Past champions"), "/champions/"), (name, None)]
    # 日本語版の題名・説明文は、かっこが二重にならないように(「(1934〜2025年(89年分))」にしない)。年数は説明文に一度だけ書く
    short = years_short(years)
    cover = short + (f"の{len(set(years))}年分" if len(set(years)) > 4 else "")
    title = L(f"{name} 歴代優勝者 {short}|{bp.SITE_NAME}", f"{name} – Past Champions ({span}) | {bp.site_name()}")
    desc = L(f"{name}のレスリング歴代優勝者を、スタイル・階級ごとに年別にまとめた表({cover})。選手名から選手ページへ移れます。",
             f"Past champions of the {name} by style, weight class and year ({span}). Names link to player pages.")
    page = {"@type": "WebPage", "name": L(f"{name} 歴代優勝者", f"{name} – Past Champions"), "url": bp.SITE + U(path),
            "inLanguage": L("ja", "en"), "description": desc, "publisher": {"@id": bp.ORG_ID}}
    ds = dataset_ld(name, years, src, hist, path, bp, t, live)
    if ds:
        page["mainEntity"] = ds
    jsonld = {"@context": "https://schema.org", "@graph": [bp.breadcrumb_ld(crumbs), page]}
    h = bp.head(title, desc, path, "", jsonld, ctx["css"])
    h += '<main id="content" class="wrap page champ">' + bp.breadcrumb_html(crumbs)
    h += f"<h1>{e(L(f'{name} 歴代優勝者', f'{name}: Past Champions'))}</h1>"
    if en:
        h += (f'<p class="lead">Champions of the {e(name)} by style and weight class, year by year. '
              f'This page covers {e(span)}. Click a name to open the wrestler\'s page.</p>')
        h += en_note(path, e)
    else:
        h += (f'<p class="lead">{e(name)}の優勝者を、スタイル・階級ごとに年別にまとめています。いま載せているのは{e(span)}の記録です。'
              f'選手名を押すと、その選手のページへ移れます。</p>')
    rank = ranking_html(s, t, e, ctx)
    nav = "".join(f'<a href="#{STYLE_ANCHOR[STYLES.index(st)]}">{e(N(st))}</a>' for st in STYLES if st in t) + (
        f'<a href="#rank">{L("優勝回数ランキング", "Most titles")}</a>' if rank else "")
    if len([st for st in STYLES if st in t]) > 1 or rank:
        h += f'<nav class="catnav" aria-label="{L("スタイル", "Style")}">{nav}</nav>'
    for st in STYLES:
        if st not in t:
            continue
        h += f'<section class="section" id="{STYLE_ANCHOR[STYLES.index(st)]}"><h2>{e(N(st))}</h2>'
        h += style_tables(s["id"], t[st], ctx, e) + "</section>"
    h += L('<p class="hint">「—」はその年にその階級の記録がないか、名前を載せていないことを表します。'
           '所属は大会のときのものです。所属が書かれていない選手は、当時の所属を確かめられていません。リンクのない名前は、選手ページを作っていない選手です。' + here_note(s["id"]) + "</p>",
           '<p class="hint">"—" means there is no record for that weight class in that year, or that the name is not shown. '
           'Teams are as of the tournament and are shown only when we have an English name for them. '
           'Names of minors (including wrestlers listed with a high school or junior high school in the last '
           f'{RECENT_YEARS} years) are not shown.</p>' if s["id"] not in search_index.OPEN_SERIES else
           '<p class="hint">"—" means there is no record for that weight class in that year, or that the name is not shown '
           '(for example, when we have no confirmed romanization). '
           'Teams are as of the tournament and are shown only when we have an English name for them.</p>')
    # 優勝回数ランキングは表の下(出典の前)に置く
    h += rank
    # 出典(年ごと)
    def year_items(by_y):
        out = ""
        for y in sorted(by_y, reverse=True):
            by_url = defaultdict(list)
            for u, st in by_y[y]:
                by_url[u].append(st)
            links = L("・", " · ").join(
                f'<a href="{e(u)}" target="_blank" rel="noopener">{e(L("・", " / ").join(N(x) for x in sorted(sts, key=STYLES.index)))}{e(article_day(u))}</a>'
                for u, sts in sorted(by_url.items(), key=lambda x: (min(STYLES.index(s) for s in x[1]), x[0])))
            out += f"<li><b>{y}{L('年', '')}</b> {links}</li>"
        return out
    items, litems = year_items(src), year_items(live)
    hitems = ""
    for (u, st), ys in sorted(hist.items(), key=lambda x: STYLES.index(x[0][1])):
        hitems += (f'<li><a href="{e(u)}" target="_blank" rel="noopener">{e(N(st))}{L("(PDF)", " (PDF)")}</a> … '
                   f'{e(L(years_text(ys) + "の記録", "records for " + years_text_en(ys)))}</li>')
    if items or hitems or litems:
        h += f'<section class="section csrc"><h2>{L("出典", "Sources")}</h2>'
        if items:
            h += L('<p class="hint">日本レスリング協会が公開している入賞者一覧(PDF)から作っています。</p>',
                   '<p class="hint">From the lists of medalists published by the Japan Wrestling Federation (PDF, in Japanese).</p>') + f'<ul>{items}</ul>'
        if hitems:
            h += L(f'<p class="hint">{"それより前の年は、" if items else ""}{e(HISTORY_SOURCE)}から作っています。</p>',
                   f'<p class="hint">{"Earlier years are from " if items else "From "}{e(HISTORY_SOURCE_EN)} (PDF, in Japanese).</p>') + f'<ul>{hitems}</ul>'
        if litems:  # 協会の入賞者一覧とは分けて出す
            h += L(f'<p class="hint">「速報」の年は、{e(LIVE_SOURCE)}から載せた優勝者を含みます。協会の入賞者一覧が入ると、そちらに置き換わります。</p>',
                   f'<p class="hint">Years marked Live include champions from {e(LIVE_SOURCE_EN)}. They are replaced once the federation\'s list is out.</p>') + f'<ul>{litems}</ul>'
        h += "</section>"
    h += (f'<p class="tosearch-line"><a href="{U("/events/" + s["id"] + "/")}">{e(L(f"{name}の配信動画を見る", f"Watch {name} videos"))}</a> / '
          f'<a href="{U("/champions/")}">{L("ほかの大会の歴代優勝者", "Past champions of other tournaments")}</a></p>')
    h += P.optout_note(listing=True)
    h += "</main>" + bp.footer(ctx["as_of"])
    return path, h


def index_page(listed, ctx, bp):
    e = bp.e
    en = i18n.en()
    path = "/champions/"
    crumbs = [(L("トップ", "Home"), "/"), (L("歴代優勝者", "Past champions"), None)]
    desc = L(f"天皇杯・明治杯・インカレなど国内{len(listed)}大会の歴代優勝者を、大会ごと・スタイル・階級ごとにまとめています。",
             f"Past champions of {len(listed)} Japanese national tournaments, including the Emperor's Cup and the Meiji Cup, "
             "by tournament, style and weight class.")
    jsonld = {"@context": "https://schema.org", "@graph": [bp.breadcrumb_ld(crumbs), {
        "@type": "CollectionPage", "name": L("歴代優勝者", "Past champions"), "url": bp.SITE + U(path), "inLanguage": L("ja", "en"),
        "hasPart": [{"@type": "WebPage", "name": L(f"{N(s['name'])} 歴代優勝者", f"{N(s['name'])} – Past Champions"),
                     "url": bp.SITE + U(f"/champions/{s['id']}/")} for s, _ in listed]}]}
    h = bp.head(L(f"歴代優勝者({len(listed)}大会)|{bp.SITE_NAME}", f"Past Champions ({len(listed)} tournaments) | {bp.site_name()}"),
                desc, path, "", jsonld, ctx["css"])
    h += '<main id="content" class="wrap page">' + bp.breadcrumb_html(crumbs) + f'<h1>{L("歴代優勝者", "Past champions")}</h1>'
    h += f'<p class="lead">{e(desc)}{L("大会名を押すと、その大会の歴代優勝者の表が開きます。", " Choose a tournament to open its table of champions.")}</p>'
    # 国内の大会だけのページなので、オリンピックのメダリストは別のページ(olympics_page.py。#361)へ案内する
    import olympics_page
    oly = olympics_page.link_html(ctx, cls="", short=True)
    if oly:
        h += f'<p class="champ-link om-enter">{oly}</p>'
    if en:
        h += en_note(path, e)
    h += '<ol class="occ slist-static champ-list">'
    for s, t in listed:
        ys = all_years(t)
        span = L(years_text(ys) + "の記録", "Records for " + years_text_en(ys))
        h += (f'<li><a href="{U("/champions/" + s["id"] + "/")}"><span class="ob"><span class="od sname">{e(N(s["name"]))}</span>'
              f'<span class="ov">{e(span)}</span></span><span class="on"><b class="num">{len(ys)}</b>{L("年分", " years")}</span></a></li>')
    h += "</ol>"
    h += L('<p class="hint">日本レスリング協会が公開している入賞者一覧と、' + e(HISTORY_SOURCE) + 'から作っています。'
           '同じ年・階級の記録が両方にあるときは、入賞者一覧のほうを載せています。出典は各大会のページの一番下にあります。</p>',
           '<p class="hint">Compiled from the lists of medalists published by the Japan Wrestling Federation and from '
           + e(HISTORY_SOURCE_EN) + '. Where both cover the same year and weight class, we use the list of medalists. '
           'Sources are listed at the bottom of each tournament page.</p>')
    if ctx.get("champion_live"):
        h += L(f'<p class="hint">入賞者一覧がまだ出ていない大会は、{e(LIVE_SOURCE)}の優勝者を載せ、「速報」と付けています。</p>',
               f'<p class="hint">Where the list of medalists is not out yet, champions come from {e(LIVE_SOURCE_EN)} and are marked Live.</p>')
    h += "</main>" + bp.footer(ctx["as_of"])
    return path, h


def prepare(root, data, ctx):
    """優勝者の表を読み、ctx["champions"] に {大会ID: 表} を入れる(大会ページのリンクでも使う)"""
    table, sources, history, live, report = load(root, data)
    ctx["champions"], ctx["champion_sources"], ctx["champion_history"], ctx["champion_live"] = table, sources, history, live
    report["series"] = len(table)
    return report


def previous_winners(ev, ctx):
    """開催前(予定・開催中)の開催回ページに出す「前回の優勝者」。(年, [(スタイル, [(階級, [優勝者])])])。出さない回は None。
    表は歴代優勝者のページ・llms-full.txt と同じ ctx["champions"](名前を載せない人の決まりも同じ。shown_winner で「—」)。
    その開催回より前で、記録があるいちばん新しい年を1つ選ぶ"""
    t = ctx.get("champions", {}).get(ev.get("series"))
    if not t or not isinstance(ev.get("year"), int):
        return None
    years = [y for st in STYLES for y in (t.get(st) or {}) if y < ev["year"]]
    if not years:
        return None
    y = max(years)
    groups = [(st, [(w, t[st][y][w]) for w in sorted(t[st][y], key=wkey)]) for st in STYLES if t.get(st, {}).get(y)]
    return (y, groups) if groups else None


def previous_html(ev, ctx, bp):
    """開催前の開催回ページの「前回の優勝者」の欄。見た目は「掲載している優勝者」の欄(.ev-champs)と同じ部品を使う"""
    prev = previous_winners(ev, ctx)
    if not prev:
        return ""
    e = bp.e
    y, groups = prev
    sid = ev["series"]
    link = edition_link(sid, y, ctx)
    ytxt = f'<a href="{U(link)}">{L(f"{y}年", str(y))}</a>' if link else L(f"{y}年", str(y))
    cols = ""
    for st, ws in groups:
        rows = ""
        for w, winners in ws:
            names = ""
            for x in winners:
                name, club = shown_winner(x, ctx)
                if not name:
                    names += '<span class="wc-n">—</span>'
                    continue
                nm = f'<a href="{U("/players/" + x["id"] + "/")}">{e(name)}</a>' if x["id"] else e(name)
                names += f'<span class="wc-n">{nm}{(" <small>" + e(club) + "</small>") if club else ""}</span>'
            rows += f'<li><span class="wc-w">{e(wname(w))}</span><span class="wc-p">{names}</span></li>'
        cols += f'<div class="wc-col"><h3>{e(N(st))}</h3><ul>{rows}</ul></div>'
    note = L(f"大会の前に、前回({ytxt})の各階級の優勝者を載せています。所属は前回の大会のときのものです。" + e(here_note(sid)),
             f"Before the tournament, here are the champions of the previous edition ({ytxt}). Clubs are as of that tournament. "
             "Names are not shown (—) for minors or for wrestlers without a confirmed romanization.")
    if any(x.get("live") for _, ws in groups for _, xs in ws for x in xs):
        note += L("結果の速報を含みます。", " Includes live results.")
    more = (f' <a href="{U("/champions/" + sid + "/")}">{L("歴代優勝者を見る", "All past champions")}</a>')
    return (f'<section class="ev-champs" id="champions" aria-labelledby="champions-h"><div class="wc-head">'
            f'<h2 id="champions-h">{L("前回の優勝者", "Previous champions")} <small>{L(f"{y}年", str(y))}</small></h2>'
            f'<p class="hint">{note}{more}</p></div>'
            f'<div class="wc-cols{" one" if len(groups) == 1 else ""}">{cols}</div></section>')


def link_html(s, ctx):
    """大会ページに出す「歴代優勝者」へのリンク(表がある大会だけ)"""
    if s["id"] not in ctx.get("champions", {}):
        return ""
    return (f'<p class="champ-link"><a href="{U("/champions/" + s["id"] + "/")}">'
            f'{L(s["name"] + "の歴代優勝者を見る", "Past champions of the " + N(s["name"]))}</a></p>')


def llms_lines(ctx, site):
    """llms-full.txt の「歴代優勝者」の節。大会ごとに、ページの URL・記録の年・出典と、スタイルごとにいちばん新しい年の優勝者。
    名前はページと同じ決まり(hidden の人は「—」)。選手ページへのリンクは付けない"""
    table = ctx.get("champions", {})
    if not table:
        return []
    S = ctx["S"]
    sids = sorted(table, key=lambda x: (ORDER.index(x) if x in ORDER else len(ORDER), S[x]["name"]))
    lines = ["## 歴代優勝者(大会ごと。スタイルごとに、いちばん新しい年の階級別の優勝者)",
             f"日本レスリング協会が公開している入賞者一覧と、{HISTORY_SOURCE}から作っています。所属は大会のときのものです。"
             + (f"「(速報)」の年は{LIVE_SOURCE}によります。" if ctx.get("champion_live") else "")
             + HERE_NOTE_MINOR + "ただし天皇杯と明治杯は、高校生の優勝者も名前と所属を載せています。ほかの年は各大会の歴代優勝者のページにあります。", ""]
    for sid in sids:
        t = table[sid]
        name = N(S[sid]["name"])
        lines.append(f"### {name}")
        lines.append(f"- 歴代優勝者のページ: {site}/champions/{sid}/")
        lines.append(f"- 載せている記録: {years_text(all_years(t))}")
        for st in STYLES:
            if st not in t or not t[st]:
                continue
            y = max(t[st])
            cells = []
            for w in sorted(t[st][y], key=wkey):
                people = "・".join((nm + (f"({club})" if club else "")) if nm else "—"
                                   for nm, club in (shown_winner(x, ctx) for x in t[st][y][w]))
                cells.append(f"{w} {people}")
            # 1行だけ引用されても分かるように、速報の印は行の中に入れる
            flags = [bool(x.get("live")) for xs in t[st][y].values() for x in xs]
            mark = "(速報)" if all(flags) else "(一部は速報)" if any(flags) else ""
            lines.append(f"- {y}年{mark} {N(st)}: " + "、".join(cells))
        lines.append("")
    return lines


def build(ctx, bp):
    """歴代優勝者のページを作って (path, doc) のリストを返す。日本語版・英語版とも同じ処理"""
    table, sources = ctx.get("champions", {}), ctx.get("champion_sources", {})
    if not table:
        return []
    S = ctx["S"]
    sids = sorted(table, key=lambda x: (ORDER.index(x) if x in ORDER else len(ORDER), S[x]["name"]))
    listed = [(S[x], table[x]) for x in sids]
    history = ctx.get("champion_history", {})
    pages = [series_page(s, t, sources[s["id"]], history.get(s["id"], {}), ctx, bp,
                         ctx.get("champion_live", {}).get(s["id"], {})) for s, t in listed]
    pages.append(index_page(listed, ctx, bp))
    return pages


CHAMP_CSS = """
.champ .section h2{font-size:19px;margin:0 0 6px}
.ctable{overflow-x:auto;margin:6px 0 20px;border:1px solid var(--line);border-radius:10px;background:var(--surface)}
table.champs{border-collapse:separate;border-spacing:0;font-size:13px;min-width:100%}
table.champs caption{caption-side:top;text-align:left;padding:8px 12px 6px;font-size:12px;color:var(--ink3)}
table.champs th,table.champs td{padding:8px 10px;border-top:1px solid var(--line);text-align:left;vertical-align:top;white-space:nowrap}
table.champs thead th{color:var(--ink2);font-weight:600;font-size:15px;font-family:var(--num);letter-spacing:.03em}
table.champs tbody th{position:sticky;left:0;z-index:1;background:var(--surface);font-family:var(--num);font-weight:600;font-size:18px;color:var(--pink);border-right:1px solid var(--line)}
table.champs thead th:first-child{position:sticky;left:0;z-index:2;background:var(--surface);border-right:1px solid var(--line)}
table.champs tbody th a{color:var(--pink);text-decoration:none}
table.champs tbody th a:hover{text-decoration:underline}
table.champs tbody th .ch-live{display:block;font-family:var(--sans,inherit);font-size:11px;font-weight:700;line-height:1.3;letter-spacing:0;color:var(--ink2)}
table.champs td .cw{display:block;font-weight:700}
table.champs td .cw+.cw{margin-top:6px}
table.champs td .cw a,table.rank td.rn a,table.champs th a{padding:5px 0}
table.rank tbody th{text-align:center;min-width:3em}
table.rank td.rn{font-weight:700;font-size:15px}
table.rank td.rc b{font-family:var(--num);font-size:20px;color:var(--pink);margin-right:2px}
table.rank td.rs,table.rank td.ry{color:var(--ink2)}
table.champs td a{color:var(--ink);text-decoration:underline;text-decoration-color:var(--pink-line);text-underline-offset:3px}
table.champs td a:hover{color:var(--pink)}
table.champs td small{display:block;font-weight:400;font-size:11px;color:var(--ink3)}
table.champs td.none{color:var(--ink3)}
.csrc ul{margin:6px 0 0;padding-left:1.2em;font-size:13px}
.csrc li+li{margin-top:4px}
.csrc b{font-family:var(--num);font-weight:600;font-size:15px;margin-right:6px}
.champ-link{margin:4px 0 0}
.champ-link a{display:inline-block;padding:8px 18px;border:1px solid var(--pink-line);border-radius:999px;color:var(--pink);text-decoration:none;font-size:14px;font-weight:700}
.champ-link a:hover{border-color:var(--pink)}
.champ-list a{grid-template-columns:1fr auto}
.champ-ja{margin:-4px 0 14px}
"""
