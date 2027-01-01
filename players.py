"""
選手ページの生成(players/)

データは次の2つのCSVファイルから読み込む。どちらもExcelで編集できる。
ファイルが無い・中身が空のときは、選手ページは作られない(サイトには何も出ない)。

  players.csv         … 選手の基本情報(1行 = 1選手)
    選手ID, 氏名, ふりがな, 別表記, 所属, 公開, 未成年, ローマ字, ローマ字確認

  player_results.csv  … 大会成績(1行 = 1大会の成績)
    選手ID, 開催回ID, 大会名, 開催年, スタイル, 階級, 成績, 出典URL, 所属
    「所属」はその大会のときの所属。確かめられないときは空欄のまま(今の所属や推測で埋めない)

  player_video_exclude.csv … 選手ページに出さない動画(1行 = 1選手の1本。無くてもよい)
    選手ID, 動画ID, メモ
    動画IDは YouTube の動画のURL(…watch?v=XXXX)の XXXX。名前がタイトルに入っているだけで、
    その選手の試合ではない動画(ほかの選手のインタビューなど)を外すのに使う

  player_same_as.csv … 同じ人の外部ページ(1行 = 1選手の1ページ。無くてもよい。#362)
    選手ID, URL, 確かめ方
    選手ページの構造化データ(Person)の sameAs に出す。同じ人だと確かめられたページだけを入れ、推測で入れない
    (まずは五輪メダリストの Olympedia の選手ページ。種目・順位が player_results.csv と合い、原名が氏名・別表記と合うもの)

ルール
  - 「公開」が「はい」で、かつ「未成年」が「いいえ」の選手だけページを作る
    (未成年の選手・公開していない選手は、ページも検索対象も作らない)
  - 選手IDは半角の英小文字・数字・ハイフンのみ(例: yamada-taro)。URLに使われる
  - 別表記は「;」区切り(例: 山田太郎;山田 太朗)
  - 動画との結びつけは、動画タイトルに氏名(または別表記)が含まれるかで自動判定する。
    3文字未満の名前は誤判定が多いので自動判定しない
  - 開催回IDを入れると、成績から開催回ページへリンクする。開催回ページには「入賞者」の欄が出る
  - 英語版の選手名は「ローマ字」(例: Kenichiro FUMITA)。「ローマ字確認」が「はい」でなく「ふりがな」も無い人は
    機械で作った綴りなので、英語版で「Name romanized automatically」と添える
  - 掲載の取りやめの連絡が来たら、その人の「公開」を「いいえ」にする
  - オリンピックの成績は大会名を「オリンピック(パリ)」のようにする(下の OLYMPICS)。名前の下に「パリ 2024 オリンピック代表」の印が出る。
    世界選手権・U23世界選手権・アジア大会・アジア選手権は大会名を「世界選手権」「U23世界選手権」「アジア大会」「アジア選手権」にする(下の WORLDS)。
    名前の下に「世界選手権 代表(2022・2023)」のように、種類ごとに1つ印が出る(アジア選手権は印なしで、成績の表にだけ出す。#57)。
    これらの成績は世界レスリング連合(UWW)の結果から _work/players/uww_results.py で足す
"""
import csv
import os
import re
import sys
import unicodedata
from collections import Counter, defaultdict

import i18n
from i18n import L, U, N

# 選手データ(players.csv)が無いときだけ /players/ に出す「準備中」ページの公開予定。空にすると日付なしの「準備中」表示になる
COMING_SOON = ""
COMING_SOON_EN = ""

PLAYERS_CSV = "players.csv"
RESULTS_CSV = "player_results.csv"
VIDEO_EXCLUDE_CSV = "player_video_exclude.csv"
SAME_AS_CSV = "player_same_as.csv"
# 開催回ごとの結果(速報など)。1行 = 1人の成績。選手検索の選手と名前が一致すれば選手ページへリンクする
#   開催回ID, 種別, 階級, 成績, 氏名, 都道府県, 所属, 出典URL
EVENT_RESULTS_CSV = "event_results.csv"
# 種別の英語名(無いものは日本語のまま)
DIVISION_EN = {"成年男子フリースタイル": "Men's freestyle (senior)", "成年男子グレコローマン": "Men's Greco-Roman (senior)",
               "女子": "Women", "少年男子フリースタイル": "Boys' freestyle (high school)",
               "少年男子グレコローマン": "Boys' Greco-Roman (high school)"}
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
YES = {"はい", "yes", "y", "1", "true", "○", "〇"}
NO = {"いいえ", "no", "n", "0", "false", "×"}
# オリンピックの大会名(player_results.csv)→ 名前の下の印(日本語・英語)と英語の大会名。新しい大会を上に足す
OLYMPICS = {
    "オリンピック(パリ)": ("パリ 2024 オリンピック代表", "Paris 2024 Olympian", "Olympic Games Paris 2024"),
    "オリンピック(東京 2020)": ("東京 2020 オリンピック代表", "Tokyo 2020 Olympian", "Olympic Games Tokyo 2020"),
    # 2016年までのメダリストは Olympedia(olympedia.org)の結果から足した(出典URL が https://www.olympedia.org/)
    "オリンピック(リオデジャネイロ)": ("リオデジャネイロ 2016 オリンピック代表", "Rio 2016 Olympian", "Olympic Games Rio 2016"),
    "オリンピック(ロンドン)": ("ロンドン 2012 オリンピック代表", "London 2012 Olympian", "Olympic Games London 2012"),
    "オリンピック(北京)": ("北京 2008 オリンピック代表", "Beijing 2008 Olympian", "Olympic Games Beijing 2008"),
    "オリンピック(アテネ)": ("アテネ 2004 オリンピック代表", "Athens 2004 Olympian", "Olympic Games Athens 2004"),
    "オリンピック(シドニー)": ("シドニー 2000 オリンピック代表", "Sydney 2000 Olympian", "Olympic Games Sydney 2000"),
    "オリンピック(アトランタ)": ("アトランタ 1996 オリンピック代表", "Atlanta 1996 Olympian", "Olympic Games Atlanta 1996"),
    "オリンピック(バルセロナ)": ("バルセロナ 1992 オリンピック代表", "Barcelona 1992 Olympian", "Olympic Games Barcelona 1992"),
    "オリンピック(ソウル)": ("ソウル 1988 オリンピック代表", "Seoul 1988 Olympian", "Olympic Games Seoul 1988"),
    "オリンピック(ロサンゼルス)": ("ロサンゼルス 1984 オリンピック代表", "Los Angeles 1984 Olympian", "Olympic Games Los Angeles 1984"),
    "オリンピック(モントリオール)": ("モントリオール 1976 オリンピック代表", "Montreal 1976 Olympian", "Olympic Games Montreal 1976"),
    "オリンピック(ミュンヘン)": ("ミュンヘン 1972 オリンピック代表", "Munich 1972 Olympian", "Olympic Games Munich 1972"),
    "オリンピック(メキシコシティー)": ("メキシコシティー 1968 オリンピック代表", "Mexico City 1968 Olympian", "Olympic Games Mexico City 1968"),
    "オリンピック(東京 1964)": ("東京 1964 オリンピック代表", "Tokyo 1964 Olympian", "Olympic Games Tokyo 1964"),
    "オリンピック(ローマ)": ("ローマ 1960 オリンピック代表", "Rome 1960 Olympian", "Olympic Games Rome 1960"),
    "オリンピック(メルボルン)": ("メルボルン 1956 オリンピック代表", "Melbourne 1956 Olympian", "Olympic Games Melbourne 1956"),
    "オリンピック(ヘルシンキ)": ("ヘルシンキ 1952 オリンピック代表", "Helsinki 1952 Olympian", "Olympic Games Helsinki 1952"),
    "オリンピック(パリ 1924)": ("パリ 1924 オリンピック代表", "Paris 1924 Olympian", "Olympic Games Paris 1924"),
}
OLYMPEDIA = "https://www.olympedia.org/"
# 選手一覧の「オリンピックに出た選手」で、畳まずに出す人数(新しい大会・良い成績の順で先頭から)
OLY_FIRST = 8
# 1968年までの階級の呼び方(player_results.csv の階級)→ 英語
WEIGHT_EN = {"フライ級": "Flyweight", "バンタム級": "Bantamweight", "フェザー級": "Featherweight",
             "ライト級": "Lightweight", "ウェルター級": "Welterweight"}
# 世界選手権などの大会名 → 印(日本語・英語。後ろに出場した年が付く。空なら印を出さない)と英語の大会名。印はこの順に出る
WORLDS = {
    "世界選手権": ("世界選手権 代表", "World Championships", "World Championships"),
    "U23世界選手権": ("U23世界選手権 代表", "U23 World Championships", "U23 World Championships"),
    "アジア大会": ("アジア大会 代表", "Asian Games", "Asian Games"),
    "アジア選手権": ("", "", "Asian Championships"),
}


def read_csv(path):
    """Excelで保存したCSV(UTF-8 / Shift-JIS どちらでも)を読む"""
    if not os.path.exists(path):
        return []
    for enc in ("utf-8-sig", "cp932"):
        try:
            with open(path, encoding=enc, newline="") as f:
                return [{(k or "").strip(): (v or "").strip() for k, v in row.items()} for row in csv.DictReader(f)]
        except UnicodeDecodeError:
            continue
    return []


def norm(s):
    """全角・半角やスペースの違いを無視して比べるための形にそろえる"""
    s = unicodedata.normalize("NFKC", s or "")
    return re.sub(r"\s+", "", s)


# 所属の書き方のちがい(「(株)」と「株式会社」、「舘」と「館」、部の名前の有る無しなど)を1つにまとめる表。左の書き方を右に置きかえて表示する。
# 同じ団体の書き方のちがいだけを書く(別の会社・大学院・職員などは、別の所属のままにする)。新しく見つけたら1行足す
CLUB_ALIASES = {
    "クリナップ(株)": "クリナップ", "クリナップ株式会社": "クリナップ",
    "国士館大学": "国士舘大学", "国士舘大学レスリング部": "国士舘大学",
    "サントリ―": "サントリー",
    "(株)レスター": "株式会社レスター", "レスターホールディングス": "株式会社レスターホールディングス",
    "KeePer技研(株)": "KeePer技研株式会社",
    "アイシン・エィ・ダブリュ(株)": "アイシン・エィ・ダブリュ",
    "不二精機(株)": "不二精機株式会社",
    "三恵海運": "三恵海運株式会社",
    "東新住建株式会社": "東新住建",
    "株式会社ジェイテクト": "ジェイテクト",
    "(株)クインテット": "クインテット",
    "大阪府警": "大阪府警察",
    "福島県/いわき市レスリング教室": "いわき市レスリング教室", "福島県いわき市レスリング教室": "いわき市レスリング教室",
    "日本大学レスリング部": "日本大学", "東洋大学レスリング部": "東洋大学", "福岡大学レスリング部": "福岡大学",
    "明治大学体育会レスリング部": "明治大学",
}


def club_name(s):
    """所属の表示名。CLUB_ALIASES の書き方のちがいをそろえる(全角・半角のかっこのちがいも同じに扱う)"""
    s = (s or "").strip()
    return CLUB_ALIASES.get(s) or CLUB_ALIASES.get(s.replace("(", "(").replace(")", ")")) or s


def is_yes(v):
    return norm(v).lower() in YES


def is_adult(v):
    """「未成年」の欄が「いいえ」とはっきり書いてあるときだけ大人とみなす(「要確認」や空欄は未成年あつかい)"""
    return norm(v).lower() in NO


def load(root):
    rows = read_csv(os.path.join(root, PLAYERS_CSV))
    results = read_csv(os.path.join(root, RESULTS_CSV))
    report = {"total": len(rows), "published": 0, "hidden_minor": 0, "hidden_private": 0, "errors": []}
    players = []
    seen = set()
    for i, r in enumerate(rows, start=2):  # 2行目からがデータ
        pid, name = r.get("選手ID", ""), r.get("氏名", "")
        if not pid and not name:
            continue
        if not ID_RE.match(pid):
            report["errors"].append(f"players.csv {i}行目: 選手ID「{pid}」は半角英小文字・数字・ハイフンで入力してください")
            continue
        if pid in seen:
            report["errors"].append(f"players.csv {i}行目: 選手ID「{pid}」が重複しています")
            continue
        if not name:
            report["errors"].append(f"players.csv {i}行目: 氏名が空です")
            continue
        seen.add(pid)
        if not is_adult(r.get("未成年")):
            report["hidden_minor"] += 1
            continue
        if not is_yes(r.get("公開")):
            report["hidden_private"] += 1
            continue
        aliases = [a.strip() for a in (r.get("別表記") or "").split(";") if a.strip()]
        names = [name] + aliases
        players.append({"id": pid, "name": name, "kana": r.get("ふりがな", ""), "club": club_name(r.get("所属", "")), "aliases": aliases,
                        "roman": r.get("ローマ字", ""), "roman_ok": is_yes(r.get("ローマ字確認")),
                        "keys": sorted({norm(n) for n in names if len(norm(n)) >= 3}, key=len, reverse=True),
                        "results": [], "videos": []})
    report["published"] = len(players)
    by_id = {p["id"]: p for p in players}
    for r in results:
        p = by_id.get(r.get("選手ID", ""))
        if p:
            p["results"].append(r)
    # 同じ人の外部ページ(#362)。ページの無い選手(未成年・非公開)の行は使わない
    for i, r in enumerate(read_csv(os.path.join(root, SAME_AS_CSV)), start=2):
        pid, url = r.get("選手ID", ""), r.get("URL", "")
        if not url.startswith("https://") or any(c.isspace() for c in url):
            report["errors"].append(f"{SAME_AS_CSV} {i}行目: URL「{url}」は https:// で始まる URL にしてください")
        elif pid not in seen:
            report["errors"].append(f"{SAME_AS_CSV} {i}行目: 選手ID「{pid}」が players.csv にありません")
        elif pid in by_id and url not in by_id[pid].setdefault("same_as", []):
            by_id[pid]["same_as"].append(url)
    return players, report


# 選手名のすぐ後ろにこの言葉が続くときは、大会名の一部(例:「藤波朱理杯」のキッズ大会)なので、その選手の試合動画にしない
NAME_AS_EVENT = ("杯", "記念", "カップ", "cup")


def name_in_title(key, title):
    """タイトルに選手名があるか。「藤波朱理杯」のように大会名の一部になっているところは数えない"""
    i = title.find(key)
    while i >= 0:
        rest = title[i + len(key):].lstrip()
        if not rest.lower().startswith(NAME_AS_EVENT):
            return True
        i = title.find(key, i + 1)
    return False


def attach_videos(players, videos, exclude=frozenset()):
    """動画タイトルに選手名が含まれる動画を結びつける。exclude は外す (選手ID, 動画ID)"""
    n = 0
    titles = [(v, norm(v.get("t"))) for v in videos]
    for p in players:
        if not p["keys"]:
            continue
        hits = {}
        for v, t in titles:
            if any(name_in_title(k, t) for k in p["keys"]) and (p["id"], v["id"]) not in exclude:
                hits[v["id"]] = v
        p["videos"] = sorted(hits.values(), key=lambda v: v.get("p") or "", reverse=True)
        n += len(p["videos"])
    return n


def result_club(r):
    """成績の行(player_results.csv)の「所属」=その大会のときの所属の表示名。空欄(確かめられていない・国際大会)なら ""。
    今の所属(players.csv)で代わりに埋めない。英語版は en_names.csv に英語名があるものだけ(日本語を出さない)"""
    c = club_name(r.get("所属", ""))
    return i18n.names_table().get(c, "") if i18n.en() else c


RANK_EN = {"1": "1st", "2": "2nd", "3": "3rd"}


def rank(v):
    """成績(例: 1位)。英語版は 1st・2nd・3rd・5th"""
    m = re.match(r"^(\d+)位$", v or "")
    if not i18n.en() or not m:
        return v
    return RANK_EN.get(m.group(1), m.group(1) + "th")


def pname(p):
    """選手名。英語版はローマ字(無ければ日本語のまま)"""
    return (p["roman"] or p["name"]) if i18n.en() else p["name"]


def weight_key(w):
    m = re.match(r"(\d+)", w or "")
    return int(m.group(1)) if m else 999


def tournament_name(r, ctx, bp):
    """成績の大会名。英語版は開催回ページの英語名"""
    oly = OLYMPICS.get(r.get("大会名", "")) or WORLDS.get(r.get("大会名", ""))
    if oly:
        return L(r["大会名"], oly[2])
    ev = ctx["events_by_id"].get(r.get("開催回ID", ""))
    if i18n.en() and ev:
        return bp.event_name(ev, ctx["S"].get(ev["series"], {"id": ev["series"], "name": ev["name"]}))
    return N(r.get("大会名", ""))


def result_rows(p, ctx, bp):
    e = bp.e
    slugs = ctx["slugs"]
    rows = sorted(p["results"], key=lambda r: (r.get("開催年", ""), (ctx["events_by_id"].get(r.get("開催回ID", "")) or {}).get("start") or ""), reverse=True)
    out = []
    prev_year = None
    for r in rows:
        name = tournament_name(r, ctx, bp)
        eid = r.get("開催回ID", "")
        if eid and eid in slugs:
            name_html = f'<a href="{U("/events/" + slugs[eid] + "/")}">{e(name or eid)}</a>'
        else:
            name_html = e(name)
        src = r.get("出典URL", "")
        src_html = f'<a href="{e(src)}" target="_blank" rel="noopener">{L("出典", "Source")}</a>' if src.startswith("http") else ""
        # 年は Teko の数字。同じ年が続く行は2行目から薄くする(年のまとまりが見えるように。文字は残す)
        year = r.get("開催年", "")
        ycls = "px-y px-same" if year and year == prev_year else "px-y"
        prev_year = year
        # 順位の印:1位は赤の塗り、2・3位は枠、ほかは文字だけ
        place = RANK_RE.fullmatch(r.get("成績", ""))
        rcls = "px-rk1" if place and place.group(1) == "1" else "px-rk3" if place and place.group(1) in ("2", "3") else "px-rkn"
        out.append(f"<tr{' class=' + chr(34) + 'px-w' + chr(34) if rcls == 'px-rk1' else ''}><td class=\"{ycls}\">{e(year)}</td><td>{name_html}</td><td>{e(N(r.get('スタイル', '')))}</td>"
                   f"<td>{e(weight(r))}</td><td><b class=\"px-rk {rcls}\">{e(rank(r.get('成績', '')))}</b></td><td>{src_html}</td></tr>")
    return out


RANK_RE = re.compile(r"(\d+)位")
PODIUM_RE = re.compile(r"[123]位")
# 「主な成績」を出すのは、成績がこの件数以上の選手だけ(少ない人は表そのものが短い)
TOP_RESULTS_MIN = 5


def all_results(p, ctx):
    """この選手の成績の行。player_results.csv(確定した入賞者一覧)と、まだそこに入っていない大会の結果(速報)。
    説明文・頭の「階級」・主な成績・構造化データ・更新日・llms-full.txt・SNS 用画像は、どれもこの行から作る
    (年表の career_items と同じ範囲。片方だけが速報を見て、同じページの中で食い違わないように)"""
    return p["results"] + ctx.get("speed_rows", {}).get(p["id"], [])


def speed_style(division):
    """結果(速報)の「種別」を player_results.csv のスタイルの書き方にそろえる。
    「成年男子フリースタイル」→「フリースタイル」、「新人戦・男子フリースタイルA」→「新人戦 フリースタイル」、女子オープンの「シニア」→「女子」"""
    d = (division or "").strip()
    style = next((x for x in ("フリースタイル", "グレコローマン") if x in d), "女子" if d == "シニア" or "女子" in d else d)
    return "新人戦 " + style if d.startswith("新人戦") else style


def speed_rows(players, ctx):
    """結果(速報)の行を player_results.csv と同じキーの行にして {選手ID: [行]}。
    同じ開催回が player_results.csv にあるときは入れない(確定した入賞者一覧だけを使う)"""
    out = {}
    for p in players:
        done = {r.get("開催回ID") for r in p["results"] if r.get("開催回ID")}
        rows = []
        for r in ctx["speed_by_player"].get(p["id"], []):
            ev = ctx["events_by_id"].get(r["開催回ID"])
            if not ev or r["開催回ID"] in done:
                continue
            rows.append({"選手ID": p["id"], "開催回ID": r["開催回ID"], "大会名": ev.get("official_name") or ev["name"],
                         "開催年": (ev.get("start") or "")[:4], "スタイル": speed_style(r.get("種別")),
                         "階級": (r.get("階級") or "").strip(), "成績": (r.get("成績") or "").strip(),
                         "出典URL": r.get("出典URL", ""), "速報": True})
        if rows:
            out[p["id"]] = rows
    return out


def is_rookie(r):
    """新人戦の部の成績か"""
    return (r.get("スタイル") or "").startswith("新人戦")


def is_top_national(r, ctx):
    """天皇杯・明治杯の成績か。大会名は「令和8年度 明治杯…」のように年度から始まることがあるので、開催回の大会(series)で見る"""
    ev = ctx["events_by_id"].get(r.get("開催回ID", "")) or {}
    return ev.get("series") in TOP_NATIONAL_SERIES or r.get("大会名", "").startswith(TOP_NATIONAL)


def newest_first(r, ctx):
    """並べ替え用:新しい年・新しい大会から(小さいほど新しい)"""
    ev = ctx["events_by_id"].get(r.get("開催回ID", "")) or {}
    day = re.sub(r"\D", "", ev.get("start") or "")[:8]
    return (-int(r.get("開催年") or 0), -int(day or 0))


def latest_results(p, ctx):
    """いちばん新しい大会の成績の行(選手ページの頭の「階級」に使う)。成績が無ければ空。
    同じ大会で2つの階級・スタイルに出た人は成績が良いほう。同じ順位なら両方"""
    rows = all_results(p, ctx)
    if not rows:
        return []
    first = min(rows, key=lambda r: newest_first(r, ctx))
    rows = [r for r in rows if newest_first(r, ctx) == newest_first(first, ctx)
            and (r.get("開催回ID") or r.get("大会名")) == (first.get("開催回ID") or first.get("大会名"))]

    def place(r):
        m = RANK_RE.fullmatch(r.get("成績", ""))
        return (is_rookie(r), int(m.group(1)) if m else 99)
    best = min(place(r) for r in rows)
    return [r for r in rows if place(r) == best]


def player_stats(p, nu):
    """選手ページの頭の数字 [(クラス名, 見出し, 数, 単位)]。player_results.csv に載っている成績と、
    結びついている動画(nu は国際大会の動画の本数)から数えるだけ。0 の項目は出さない"""
    wins = sum(1 for r in p["results"] if r.get("成績") == "1位")
    podium = sum(1 for r in p["results"] if PODIUM_RE.fullmatch(r.get("成績", "")))
    rows = [("px-s1", L("優勝", "Titles"), wins, L("回", "")),
            ("", L("3位以内", "Top 3"), podium, L("回", "")),
            ("", L("大会成績", "Results"), len(p["results"]), L("件", "")),
            ("", L("動画", "Videos"), len(p["videos"]) + nu, L("本", ""))]
    return [x for x in rows if x[2]]


def stats_html(rows, e):
    """数字の帯(選手ページ・選手一覧の頭)"""
    if not rows:
        return ""
    return '<dl class="px-stats">' + "".join(
        f'<div class="{c}"><dt>{e(k)}</dt><dd><b>{n}</b>{e(u)}</dd></div>' for c, k, n, u in rows) + "</dl>"


def top_key(r, ctx):
    """3位以内の成績を重い順に並べるときの値(主な成績と、年ごとの成績の文で同じ順にする)"""
    name = r.get("大会名", "")
    group = 0 if name in OLYMPICS else 1 + list(WORLDS).index(name) if name in WORLDS else 9
    return (is_rookie(r), group, int(r["成績"][0]), 0 if is_top_national(r, ctx) else 1, newest_first(r, ctx))


def top_results(p, ctx, bp, limit=3):
    """選手ページの「主な成績」(3位以内の成績から最大 limit 件)。選び方は best_result と同じ:
    オリンピック → 世界選手権・U23世界選手権・アジア大会・アジア選手権 → 順位 → 天皇杯・明治杯 → 新しい大会。
    新人戦の部の成績は、ほかの成績より後ろ"""
    results = all_results(p, ctx)
    if len(results) < TOP_RESULTS_MIN:
        return ""
    e = bp.e

    rows = sorted((r for r in results if PODIUM_RE.fullmatch(r.get("成績", ""))), key=lambda r: top_key(r, ctx))[:limit]
    out = ""
    for r in rows:
        name = r.get("大会名", "")
        intl = name in OLYMPICS or name in WORLDS
        ev = ctx["events_by_id"].get(r.get("開催回ID", ""))
        if i18n.en():
            label, rk = tournament_name(r, ctx, bp), rank(r["成績"])
        else:
            if not intl and ev and ev["series"] in ctx["S"]:
                name = bp.series_name(ctx["S"][ev["series"]])
            label = re.sub(r"[（(](インカレ)[）)]$", "", N(name))
            rk = ({"1位": "金メダル", "2位": "銀メダル", "3位": "銅メダル"} if name in OLYMPICS else {"1位": "優勝", "2位": "準優勝"}).get(r["成績"], r["成績"])
        eid = r.get("開催回ID", "")
        tag = f'<span class="px-tag">{L("速報", "Live")}</span>' if r.get("速報") else ""
        cls = " ".join(x for x in (N(r.get("スタイル", "")), weight(r)) if x)
        inner = (f'<span class="px-ty">{e(r.get("開催年", ""))}</span><span class="px-tb"><span class="px-tn">{e(label)}{tag}</span>'
                 f'<span class="px-tw">{e(cls)}</span></span>'
                 f'<span class="px-rk {"px-rk1" if r["成績"] == "1位" else "px-rk3"}">{e(rk)}</span>')
        out += (f'<li><a href="{U("/events/" + ctx["slugs"][eid] + "/")}">{inner}</a></li>' if eid and eid in ctx["slugs"]
                else f'<li><div>{inner}</div></li>')
    return f'<ul class="px-top" aria-label="{L("主な成績", "Career highlights")}">{out}</ul>' if out else ""



def weight(r):
    """成績の行の階級(英語版では「フェザー級」などを英語に)"""
    w = r.get("階級", "")
    return L(w, WEIGHT_EN[w]) if w in WEIGHT_EN else w


def is_uww(r):
    """オリンピック・世界選手権・U23世界選手権・アジア大会・アジア選手権の成績(UWW の結果から取ったもの)か"""
    return r.get("大会名", "") in OLYMPICS or r.get("大会名", "") in WORLDS


def badges_html(p):
    """名前の下の印。オリンピックは大会ごと(新しい大会から)、世界選手権・U23 は種類ごとに出場した年を並べる"""
    names = {r.get("大会名", "") for r in p["results"]}
    h = "".join(f'<span class="oly">{L(ja, en)}</span>' for k, (ja, en, _) in OLYMPICS.items() if k in names)
    for k, (ja, en, _) in WORLDS.items():
        years = sorted({r.get("開催年", "") for r in p["results"] if r.get("大会名") == k})
        if years and ja:
            h += f'<span class="oly wc">{L(ja + "(" + "・".join(years) + ")", en + " (" + ", ".join(years) + ")")}</span>'
    return h


def optout_note(listing=False):
    """選手ページ・選手一覧の下の「掲載の取りやめ」の案内"""
    if listing:
        return ('<p class="optout">' + L(
            f'掲載の取りやめをご希望の選手ご本人・関係者の方は、<a href="{U("/contact.html")}">お問い合わせ</a>からご連絡ください。',
            f'If you are a listed player (or represent one) and would like the listing removed, please contact us via the <a href="{U("/contact.html")}">contact page</a>.')
            + "</p>")
    return ('<p class="optout">' + L(
        f'掲載の取りやめをご希望の方は、<a href="{U("/contact.html")}">お問い合わせ</a>からご連絡ください。確認のうえ、ページを削除します。',
        f'If you would like this page removed, please let us know via the <a href="{U("/contact.html")}">contact page</a>. '
        'We will remove it after confirming the request.') + "</p>")


# 説明文の「いちばん良い成績」で先に選ぶ大会(国際大会のあと)
TOP_NATIONAL = ("天皇杯", "明治杯")
TOP_NATIONAL_SERIES = ("tenno-cup", "meiji-cup")


def olympic_medals(p):
    """player_results.csv のオリンピックのメダル [(開催年, 成績, 大会名)](古い順。MEDAL は下の選手一覧のところ)"""
    # 同じ大会・同じ年の行が2つあっても1個に数える(いちばん良い順位を使う)
    best = {}
    for r in p["results"]:
        if r.get("大会名") in OLYMPICS and r.get("成績") in MEDAL:
            k = (r.get("開催年", ""), r["大会名"])
            best[k] = min(best.get(k, "9位"), r["成績"])
    return sorted((y, rk, n) for (y, n), rk in best.items())


def olympic_medals_text(medals):
    """メダルが2つ以上の人の書き方。金・銀・銅の順に、開催年(日本語版は都市名と年)を添える。
    例: オリンピック 金メダル3個(アテネ 2004・北京 2008・ロンドン 2012)・銀メダル1個(リオデジャネイロ 2016)
        Olympic gold (2004, 2008, 2012) and silver (2016) medalist"""
    by = [(k, [m for m in medals if m[1] == k]) for k in ("1位", "2位", "3位")]
    by = [(k, ms) for k, ms in by if ms]
    if i18n.en():
        return "Olympic " + " and ".join(f"{MEDAL[k][1].lower()} ({', '.join(y for y, _, _ in ms)})" for k, ms in by) + " medalist"
    city = lambda n: OLYMPICS[n][0].replace(" オリンピック代表", "")
    return "オリンピック " + "・".join(f"{MEDAL[k][0]}{len(ms)}個({'・'.join(city(n) for _, _, n in ms)})" for k, ms in by)


def best_row(p, ctx):
    """best_result で選ぶ成績の行(順位のある成績が無ければ None)"""
    def key(r):
        name = r.get("大会名", "")
        n = int(RANK_RE.fullmatch(r["成績"]).group(1))
        group = 0 if name in OLYMPICS else 1 + list(WORLDS).index(name) if name in WORLDS and n <= 3 else 9
        return (is_rookie(r), group, n, 0 if is_top_national(r, ctx) else 1, newest_first(r, ctx))
    return min((r for r in all_results(p, ctx) if RANK_RE.fullmatch(r.get("成績", ""))), key=key, default=None)


def best_result(p, ctx, bp, mark_speed=False):
    """説明文に入れる、いちばん良い成績(例: 2025年全日本学生選手権 優勝 / 1st at 2025 All-Japan ...)。
    オリンピック → 世界選手権・U23世界選手権のメダル → 順位 → 天皇杯・明治杯 → 新しい大会 の順に選ぶ。
    新人戦の部の成績は、ほかに順位のある成績が無い人だけに出し、「新人戦」と明記する(ふつうの優勝と読まれないように)。
    mark_speed は、結果(速報)から選んだときに後ろに「(速報)」を付ける(llms-full.txt。1行だけ引用されても分かるように)。
    オリンピックのメダルが2つ以上ある人は、そのメダルをすべて書く(olympic_medals_text)"""
    medals = olympic_medals(p)
    if len(medals) >= 2:
        return olympic_medals_text(medals)
    r = best_row(p, ctx)
    if not r:
        return ""
    live = L("(速報)", " (live result)") if mark_speed and r.get("速報") else ""
    name = r.get("大会名", "")
    ev = ctx["events_by_id"].get(r.get("開催回ID", ""))
    if name not in OLYMPICS and name not in WORLDS and ev and ev["series"] in ctx["S"]:
        name = bp.series_name(ctx["S"][ev["series"]])
    if i18n.en():
        if name in OLYMPICS and r["成績"] in MEDAL:
            return f"Olympic {MEDAL[r['成績']][1].lower()} medalist ({OLYMPICS[name][1].replace(' Olympian', '')})"
        rookie = " (rookie division)" if is_rookie(r) else ""
        return f"{rank(r['成績'])} at {r.get('開催年', '')} {tournament_name(r, ctx, bp)}{rookie}{live}".replace("  ", " ")
    name = re.sub(r"[（(](インカレ)[）)]$", "", N(name))
    if name in OLYMPICS:
        rk = {"1位": "金メダル", "2位": "銀メダル", "3位": "銅メダル"}.get(r["成績"], r["成績"])
        return OLYMPICS[name][0].replace("代表", "") + " " + rk
    rk = {"1位": "優勝", "2位": "準優勝"}.get(r["成績"], r["成績"])
    rookie = " 新人戦" if is_rookie(r) and "新人" not in name else ""
    return f"{r.get('開催年', '')}年{name}{rookie} {rk}{live}"


def result_span(p, ctx):
    """成績の年の幅(例: 2024〜2026年)。成績が1年分だけのときは空(説明文で年を2度言わないため)"""
    yrs = sorted({int(r["開催年"]) for r in all_results(p, ctx) if str(r.get("開催年", "")).isdigit()})
    if len(yrs) < 2:
        return ""
    return L(f"{yrs[0]}〜{yrs[-1]}年", f"{yrs[0]}–{yrs[-1]}")


def latest_class(p, ctx):
    """いちばん新しい年の成績の (年, スタイル, 階級)。説明文に「2026年はフリースタイル74kg級に出場」と書くため。
    成績の行(all_results)にある値だけを使い、推測で埋めない:
    - その年の成績の行すべてに、スタイルと「〇kg」の階級が入っているときだけ
    - その年のスタイル・階級が1通りのときだけ(70kg級と74kg級の両方に出た年は、1つに決めつけず書かない)"""
    results = all_results(p, ctx)
    yrs = [int(r["開催年"]) for r in results if str(r.get("開催年", "")).isdigit()]
    if not yrs:
        return None
    rows = [r for r in results if str(r.get("開催年", "")) == str(max(yrs))]
    pairs = set()
    for r in rows:
        style = re.sub(r"^新人戦\s*", "", r.get("スタイル", "") or "")
        w = r.get("階級", "") or ""
        if not style or not re.fullmatch(r"\d+kg", w):
            return None
        pairs.add((style, w))
    if len(pairs) != 1:
        return None
    style, w = next(iter(pairs))
    return (str(max(yrs)), N(style), L(w, w[:-2] + " kg"))


YEAR_TOP_MAX = (5, 3)        # 年ごとの成績の文に入れる件数。1つ目で YEAR_TOP_LEN を超える長さなら2つ目にする
YEAR_TOP_LEN = (120, 280)    # その文の長さの上限(日本語・英語)
# 高校生以下の大会(data.json の series[].groups がこの区分だけの大会)の成績は、年ごとの文に入れない
YOUTH_ONLY = {"高校", "中学", "少年少女", "年代別"}


def year_sentence(p, ctx, bp):
    """「これまでの成績」の見出しの下に出す、いちばん新しい年の3位以内の成績の1文。出さない人は ""。
    例:須﨑 優衣選手の2026年の3位以内の成績は、天皇杯全日本選手権 優勝(速報)、世界選手権 優勝、…です(いずれも女子50kg級)。
    - 年は、全部の成績(all_results)のいちばん新しい年。その年に3位以内が無ければ出さない(前の年へさかのぼらない。
      「2025年の成績は…」とだけ出すと、2026年は成績が無いように読まれるため)。データ更新日の年の前年より古い人にも出さない
    - 新人戦の部・大会名に「新人」がある大会の成績と、高校生以下だけの大会の成績は入れない
    - 1件だけで、それが最初の段落の「いちばん良い成績」と同じ人には出さない(同じことを2度書かない)
    - 5件まで。文が長くなる人(日本語120字・英語280字を超える)は3件まで。入りきらないときは成績の重い順(主な成績と同じ順)に選んで
      「など」を付ける。並べるのは新しい順"""
    results = all_results(p, ctx)
    yrs = [int(r["開催年"]) for r in results if str(r.get("開催年", "")).isdigit()]
    this_year = (ctx.get("as_of") or "")[:4]
    if not yrs or not this_year.isdigit() or max(yrs) < int(this_year) - 1:
        return ""
    year = str(max(yrs))

    def series(r):
        return ctx["S"].get((ctx["events_by_id"].get(r.get("開催回ID", "")) or {}).get("series")) or {}

    def ok(r):
        groups = set(series(r).get("groups") or [])
        return (str(r.get("開催年", "")) == year and PODIUM_RE.fullmatch(r.get("成績", "")) and not is_rookie(r)
                and "新人" not in r.get("大会名", "") and not (groups and groups <= YOUTH_ONLY))
    rows = [r for r in results if ok(r)]
    if not rows or (len(rows) == 1 and len(olympic_medals(p)) < 2 and best_row(p, ctx) is rows[0]):
        return ""

    def name(r):
        if i18n.en() or is_uww(r):
            return tournament_name(r, ctx, bp)
        return re.sub(r"[（(](インカレ)[）)]$", "", N(bp.series_name(series(r)) if series(r) else r.get("大会名", "")))

    def cls(r):
        w = weight(r)
        return L(f"{N(r.get('スタイル', ''))}{w}{'級' if w.endswith('kg') else ''}", f"{N(r.get('スタイル', ''))} {w}".strip())

    def place(r):
        if i18n.en():
            return rank(r["成績"]) + (" (live result)" if r.get("速報") else "")
        medal = {"1位": "金メダル", "2位": "銀メダル", "3位": "銅メダル"} if r.get("大会名") in OLYMPICS else {"1位": "優勝", "2位": "準優勝"}
        return medal.get(r["成績"], r["成績"]) + ("(速報)" if r.get("速報") else "")

    def make(limit):
        more = len(rows) > limit
        sel = sorted(sorted(rows, key=lambda r: top_key(r, ctx))[:limit], key=lambda r: newest_first(r, ctx))
        same = len(sel) > 1 and not more and len({cls(r) for r in sel}) == 1
        if i18n.en():
            items = "; ".join(f"{name(r)}{'' if same else ', ' + cls(r)}: {place(r)}" for r in sel)
            return f"{pname(p)}'s top-three results in {year}{' include' if more else ''}: {items}{f' (all in {cls(sel[0])})' if same else ''}."
        items = "、".join(f"{name(r)} {'' if same else cls(r) + ' '}{place(r)}" for r in sel)
        return f"{pname(p)}選手の{year}年の3位以内の成績は、{items}{'など' if more else ''}です{f'(いずれも{cls(sel[0])})' if same else ''}。"
    out = make(YEAR_TOP_MAX[0])
    if len(out) > L(*YEAR_TOP_LEN):
        out = make(YEAR_TOP_MAX[1])
    return "" if i18n.en() and not out.isascii() else out  # 大会名の英語が無い(日本語のまま)ときは文を出さない


def last_updated(p, ctx, as_of=""):
    """選手のデータのいちばん新しい日(成績の開催回の最終日・試合動画・国際大会の動画の公開日)。
    構造化データの dateModified と sitemap の lastmod に使う。毎日の更新日にしないのは、
    データが変わっていないページの日付まで毎日変わって、更新日の意味が無くなるため。
    データの日付が無い人は ""(sitemap の lastmod も dateModified も書かない。#433)"""
    days = []
    for r in all_results(p, ctx):
        ev = ctx.get("events_by_id", {}).get(r.get("開催回ID", "")) or {}
        d = ev.get("end") or ev.get("start") or ""
        if d:
            days.append(d[:10])
    for v in p["videos"] + ctx.get("uww_by_player", {}).get(p["id"], []):
        if v.get("p"):
            days.append(v["p"][:10])
    days = [d for d in days if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d) and (not as_of or d <= as_of[:10])]
    return max(days) if days else ""


def awards(p, ctx, bp, limit=10):
    """構造化データの award に入れる、3位以内の成績(新しい順に最大 limit 件)。
    例: 2025年 全日本学生選手権 フリースタイル 57kg 優勝"""
    rows = [r for r in all_results(p, ctx) if re.fullmatch(r"[123]位", r.get("成績", ""))]
    rows.sort(key=lambda r: (r.get("開催年", ""), (ctx["events_by_id"].get(r.get("開催回ID", "")) or {}).get("start") or ""), reverse=True)
    out = []
    for r in rows[:limit]:
        if i18n.en():
            rk = rank(r["成績"])
            parts = [r.get("開催年", ""), tournament_name(r, ctx, bp), N(r.get("スタイル", "")), weight(r), rk]
            out.append(" ".join(x for x in parts if x))
        else:
            rk = {"1位": "優勝", "2位": "準優勝"}.get(r["成績"], r["成績"])
            parts = [(r.get("開催年", "") + "年") if r.get("開催年") else "", tournament_name(r, ctx, bp), N(r.get("スタイル", "")), weight(r), rk]
            out.append(" ".join(x for x in parts if x))
    return out


def speed_by_player(root, data, ctx):
    """結果(速報)の行を、結びついた選手ごとに {選手ID: [行]}。選手ページの「最新の成績」と年表に出す。
    大人の大会の回だけ。高校・中学の所属や、未成年と同じ名前の行は入れない(検索欄と同じ search_index の決まり)。
    選手(公開・大人)に結びついた行だけなので、名前を出しても検索欄より広がらない"""
    import search_index
    minors = search_index.minor_names(root)
    adult = search_index.adult_events(data)
    out = defaultdict(list)
    for eid, rows in ctx.get("event_results", {}).items():
        if eid not in adult:
            continue
        for r in rows:
            p, club, div = r.get("player"), norm(r.get("所属") or ""), (r.get("種別") or "").strip()
            # 部は検索欄と同じ ADULT_DIVISIONS に、大学の新人戦の部(「新人戦・男子フリースタイルA」など)を足したもの
            if not p or (div not in search_index.ADULT_DIVISIONS and not div.startswith("新人戦")) \
                    or same_name(r.get("氏名", "")) in minors or search_index.SCHOOL_CLUB_RE.search(club) \
                    or any(w in club for w in search_index.YOUTH_CLUB_WORDS):
                continue
            out[p["id"]].append(r)
    return out


def result_videos(p, r, ctx):
    """この成績の大会の、この選手の動画 [(動画ID, どの試合か)](video_titles.link・link_uww で確かに同じ試合と分かったものだけ)。
    同じ試合(決勝など)が日本の動画と UWW の動画の両方にあるときは、日本の動画だけ"""
    import video_titles as vt
    st, w = r.get("スタイル", ""), r.get("階級", "")
    out = [(v["id"], vt.read(v)["round"]) for v in ctx.get("videos_by_result", {}).get((p["id"], r.get("開催回ID", ""), st, w), [])]
    have = {rnd for _, rnd in out}
    out += [(v["id"], rnd) for v, rnd in ctx.get("uww_by_result", {}).get((p["id"], r.get("大会名", ""), r.get("開催年", ""), st, w), [])
            if rnd not in have]
    return sorted(out, key=lambda x: vt.round_order(x[1]))


def videos_html(it, p, bp):
    """年表・最新の成績の行に付ける動画のボタン"""
    import video_titles as vt
    about = " ".join(x for x in (it["year"], it["name"], it["style"], it["weight"], pname(p)) if x)
    return vt.chips(it["videos"], about, bp)


def career_items(p, ctx, bp):
    """選手ページの成績を新しい順に [dict]。player_results.csv の成績と、まだそこに入っていない大会の結果(速報)。
    同じ開催回が両方にあるときは player_results.csv(確定した入賞者一覧)だけを使う"""
    ev_by = ctx["events_by_id"]
    items = []
    for r in p["results"]:
        ev = ev_by.get(r.get("開催回ID", "")) or {}
        items.append({"year": r.get("開催年", ""), "start": ev.get("start") or "", "eid": r.get("開催回ID", ""),
                      "name": tournament_name(r, ctx, bp), "style": N(r.get("スタイル", "")), "weight": weight(r),
                      "place": r.get("成績", ""), "src": r.get("出典URL", ""), "speed": False, "videos": result_videos(p, r, ctx)})
    done = {r.get("開催回ID") for r in p["results"] if r.get("開催回ID")}
    for r in ctx.get("speed_by_player", {}).get(p["id"], []):
        ev = ev_by.get(r["開催回ID"])
        if not ev or r["開催回ID"] in done:
            continue
        d = (r.get("種別") or "").strip()
        items.append({"year": (ev.get("start") or "")[:4], "start": ev.get("start") or "", "eid": r["開催回ID"],
                      "name": bp.event_name(ev, ctx["S"].get(ev["series"], {"id": ev["series"], "name": ev["name"]})),
                      "style": L(d, division_en(d)), "weight": (r.get("階級") or "").strip(),
                      "place": (r.get("成績") or "").strip(), "src": r.get("出典URL", ""), "speed": True, "videos": []})
    # 新しい大会から。同じ大会の中では良い順位から
    items.sort(key=lambda x: int(m.group(1)) if (m := RANK_RE.fullmatch(x["place"])) else 99)
    items.sort(key=lambda x: (x["year"], x["start"]), reverse=True)
    return items


def division_en(d):
    """結果(速報)の部の英語。「新人戦・男子フリースタイルA」→「Rookie division: Men's freestyle A」"""
    import search_index
    names = {**search_index.DIVISION_EN, **DIVISION_EN}
    rookie = d.startswith("新人戦・")
    rest = d[4:] if rookie else d
    m = re.fullmatch(r"(.*?)([A-Z]?)", rest)
    base, letter = (m.group(1), m.group(2)) if m and m.group(1) in names else (rest, "")
    en = names.get(base, base) + (f" {letter}" if letter else "")
    return f"Rookie division: {en}" if rookie else en


def place_word(v):
    """順位の札の文字。日本語版は1位を「優勝」、英語版は 1st・2nd・3rd"""
    return L("優勝", "1st") if v == "1位" else rank(v)


def place_class(v):
    """順位の印のクラス:1位は赤の塗り、2・3位は赤い枠、ほかは灰色"""
    m = RANK_RE.fullmatch(v or "")
    return "px-rk1" if m and m.group(1) == "1" else "px-rk3" if m and m.group(1) in ("2", "3") else "px-rkn"


def sec_h(en, ja, hid, e):
    """選手ページの欄の見出し。日本語版は大きな英字(Teko)に日本語を添える。英語版は英語だけ"""
    if i18n.en():
        return f'<h2 class="px-h" id="{hid}">{e(ja)}</h2>'
    return f'<h2 class="px-h" id="{hid}"><span class="px-h-en" aria-hidden="true">{e(en)}</span><span class="px-h-ja">{e(ja)}</span></h2>'


def event_link(it, ctx, e):
    eid = it["eid"]
    if eid and eid in ctx["slugs"]:
        return f'<a href="{U("/events/" + ctx["slugs"][eid] + "/")}">{e(it["name"] or eid)}</a>'
    return e(it["name"])


def latest_html(items, ctx, p, bp):
    """「最新の成績」:いちばん新しい大会の成績を、中継の字幕のような帯で(1大会分)"""
    if not items:
        return ""
    e = bp.e
    first = items[0]
    rows = [it for it in items if (it["eid"] or it["name"]) == (first["eid"] or first["name"])]
    speed = any(it["speed"] for it in rows)
    head = (f'<p class="px-lt-ev"><span class="px-lt-y">{e(first["year"])}</span>{event_link(first, ctx, e)}'
            + (f'<span class="px-tag">{L("速報", "Live")}</span>' if speed else "") + "</p>")
    bars = "".join(
        f'<li><span class="px-lt-rk {place_class(it["place"])}">{e(place_word(it["place"]))}</span>'
        f'<span class="px-lt-d">{e(" ".join(x for x in (it["style"], it["weight"]) if x))}{videos_html(it, p, bp)}</span></li>' for it in rows)
    return f'<section class="px-sec" aria-labelledby="p-latest">{sec_h("LATEST", L("最新の成績", "Latest results"), "p-latest", e)}{head}<ul class="px-latest">{bars}</ul></section>'


def timeline_html(items, ctx, p, bp):
    """「これまでの成績」:年ごとの縦の年表。点は 1位=赤丸、2・3位=赤い輪、ほか=灰色。
    その大会の動画があれば、成績のすぐ下に「▶ 決勝」などのボタンを並べる(#364)"""
    e = bp.e
    out, year = "", None
    for it in items:
        if it["year"] != year:
            out += ("</ol></li>" if year is not None else "") + f'<li class="px-tl-g"><h3 class="px-tl-y">{e(it["year"])}</h3><ol>'
            year = it["year"]
        src = (f' <a class="px-tl-src" href="{e(it["src"])}" target="_blank" rel="noopener">{L("出典", "Source")}</a>'
               if it["src"].startswith("http") else "")
        tag = f'<span class="px-tag">{L("速報", "Live")}</span>' if it["speed"] else ""
        cls = " ".join(x for x in (it["style"], it["weight"]) if x)
        out += (f'<li class="px-tl-i {place_class(it["place"])}"><span class="px-tl-n">{event_link(it, ctx, e)}{tag}</span>'
                f'<span class="px-tl-d">{e(cls)}{"・" if cls else ""}<b>{e(place_word(it["place"]))}</b>{src}</span>{videos_html(it, p, bp)}</li>')
    return f'<ol class="px-tl">{out}</ol></li></ol>' if out else ""


def player_page(p, ctx, bp, card=""):
    e, SITE = bp.e, bp.SITE
    path = f"/players/{p['id']}/"
    name = pname(p)
    club = N(p["club"])
    crumbs = [(L("トップ", "Home"), "/"), (L("選手", "Players"), "/players/"), (name, None)]
    nv, nr = len(p["videos"]), len(all_results(p, ctx))
    uww = ctx.get("uww_by_player", {}).get(p["id"], [])
    nu = len(uww)
    span, latest = result_span(p, ctx), latest_class(p, ctx)
    best = best_result(p, ctx, bp)
    if i18n.en() and not best.isascii():
        best = ""   # 大会名の英語が無い(日本語のまま)ときは、成績を書かない

    def make(use_span, use_latest, use_counts):
        """説明文(meta description・og:description・JSON-LD・本文の最初の段落で同じ文)。
        名前といちばん良い成績(五輪のメダルなど)を先頭に置き、0件・0本の数は書かない"""
        sp = span if use_span else ""
        if i18n.en():
            counts = " and ".join(x for x in (
                f"{i18n.plural(nr, 'tournament result')}{f' ({sp})' if sp else ''}" if nr else "",
                i18n.plural(nv, "match video") if nv else "") if x)
            if nu:
                intl = f"{i18n.plural(nu, 'video')} from international events"
                counts = f"{counts}, plus {intl}" if counts else intl
            counts = counts[:1].upper() + counts[1:] if use_counts else ""
            d = f"{name}{(' (' + club + ')') if club else ''}: " + ". ".join(x for x in (best, counts) if x) + "."
            if latest and use_latest:
                d += f" Competed in {latest[1]} {latest[2]} in {latest[0]}."
            return d
        counts = "と".join(x for x in (f"大会成績{nr}件{f'({sp})' if sp else ''}" if nr else "", f"試合動画{nv}本" if nv else "") if x)
        if nu:
            counts = f"{counts}、国際大会の動画{nu}本" if counts else f"国際大会の動画{nu}本"
        counts = counts if use_counts else ""
        d = f"{name}選手" + (f"({club})" if club else "")
        if best:
            d += f"のレスリングの成績。{best}" + (f"など{counts}。" if counts else "。")
        else:
            d += f"の{counts}。" if counts else "のレスリングの成績。"
        if latest and use_latest:
            d += f"{latest[0]}年は{latest[1]}{latest[2]}級に出場。"
        return d

    # 長いときは「年の幅 → 『〇年は〜級に出場』 → 件数の文」の順に省く(日本語120字・英語160字)
    limit = 160 if i18n.en() else 120
    for opts in ((1, 1, 1), (0, 1, 1), (0, 0, 1), (0, 0, 0)):
        desc = make(*opts)
        if len(desc) <= limit:
            break
    person = {"@type": "Person", "@id": SITE + U(path) + "#person", "name": name, "url": SITE + U(path)}
    # 別名:ふりがな(日本語版)と players.csv の別表記(旧姓・異体字など)。英語版は日本語の氏名も別名にする。
    # 別表記には動画タイトルの誤字を拾うためのものも混ざるので、ページの文には出さず構造化データだけに入れる
    alt = ([p["kana"]] if p["kana"] and not i18n.en() else []) + ([p["name"]] if i18n.en() and name != p["name"] else []) + p.get("aliases", [])
    alt = list(dict.fromkeys(a for a in alt if a and a != name))
    if alt:
        person["alternateName"] = alt[0] if len(alt) == 1 else alt
    if club:
        person["affiliation"] = {"@type": "SportsOrganization", "name": club}
    if p.get("same_as"):
        # 同じ人の外部ページ(player_same_as.csv。#362)。AI・検索が同姓同名の人と取り違えないように
        person["sameAs"] = p["same_as"][0] if len(p["same_as"]) == 1 else p["same_as"]
    aw = awards(p, ctx, bp)
    if aw:
        person["award"] = aw
    profile = {"@type": "ProfilePage", "url": SITE + U(path), "mainEntity": person}
    upd = last_updated(p, ctx, ctx.get("as_of", ""))
    if upd:
        # Google の ProfilePage は日時(時刻と時差つき)を求める。日付だけだと Search Console で
        # 「dateModified の日時の値が無効」になるので、日本時間の0時として書く
        profile["dateModified"] = upd + "T00:00:00+09:00"
    jsonld = {"@context": "https://schema.org", "@graph": [bp.breadcrumb_ld(crumbs), profile]}
    # SNS 用画像(og_cards.py で作ったもの)。作れなかったときは試合動画のサムネイル
    first = (p["videos"] or uww)[:1]
    og = card or (f"https://i.ytimg.com/vi/{first[0]['id']}/hqdefault.jpg" if first else "")
    title_ja = name.replace(" ", "").replace("\u3000", "") + (f"({club})" if club else "") + "レスリング 大会成績・試合動画"
    h = bp.head(L(f"{title_ja}|{bp.SITE_NAME}", f"{name}" + (f" ({club})" if club and club.isascii() and p["id"] in ctx.get("same_name_players", ()) else "") + f" – Results & Match Videos | {bp.site_name()}"), desc, path, og, jsonld, ctx["css"])
    h += '<main id="content" class="wrap page">' + bp.breadcrumb_html(crumbs)
    if i18n.en():
        # 読みがな(大会のエントリーリスト)が分かっている人は、その読みからローマ字にしているので注記を出さない
        sub = "" if p["roman_ok"] or p["kana"] or not p["roman"] else ' <small class="kana">Name romanized automatically</small>'
    else:
        jsub = p["kana"] or (p["roman"] if p["roman_ok"] else "")
        sub = f' <small class="kana">{e(jsub)}</small>' if jsub else ""
    # 頭:斜めの赤い帯+後ろに大きな名字のローマ字+ローマ字の名前+大きな名前+所属・階級の札+代表の印
    # ローマ字は、読みがなから作った人・確かめた人だけ(漢字から自動で作ったものは読みが違うことがある)。英語版は名前そのもの
    roman = (p["roman"] or "").strip() if i18n.en() or p["roman_ok"] or p["kana"] else ""
    ghost = roman.split()[-1].upper() if roman else ""
    h += (f'<header class="px-hero px-hero3"><span class="px-band" aria-hidden="true"></span>'
          + (f'<span class="px-ghost" aria-hidden="true">{e(ghost)}</span>' if ghost else "")
          + f'<p class="px-k" aria-hidden="true">{e(roman.upper() if roman else "ATHLETE")}</p><h1>{e(name)}{sub}</h1>')
    facts = f'<div class="px-f-club"><dt>{L("所属", "Club / school")}</dt><dd>{e(club)}</dd></div>' if club else ""
    lasts = [r for r in latest_results(p, ctx) if r.get("階級")]
    if lasts:
        # 階級はいちばん新しい成績のもの。いつの成績かを添える(今の階級とは限らないため)
        last = lasts[0]
        wcls = L("・", " / ").join(dict.fromkeys(
            " ".join(x for x in (N(r.get("スタイル", "").replace("新人戦", "").strip()), weight(r)) if x) for r in lasts))
        when = L(f"{last.get('開催年', '')}年の成績", f"as of {last.get('開催年', '')}") if last.get("開催年") else ""
        facts += f'<div class="px-f-cls"><dt>{L("階級", "Class")}</dt><dd>{e(wcls)}{(" <small>" + e(when) + "</small>") if when else ""}</dd></div>'
    if facts:
        h += f'<dl class="px-facts">{facts}</dl>'
    badges = badges_html(p)
    if badges:
        h += f'<p class="olys">{badges}</p>'
    # 数字の帯(優勝・入賞の回数)はやめた:大きな数字だけが目立つと、生涯の成績のように読まれるため
    h += "</header>"
    h += f'<p class="lead">{e(desc)}</p>'
    arts = ctx.get("news_by_player", {}).get(p["id"], []) if not i18n.en() else []
    items = career_items(p, ctx, bp)
    # ページ内の移動(欄が2つ以上あるときだけ)
    jump = ([(L("最新の成績", "Latest"), "p-latest"), (L("これまでの成績", "Career"), "p-results")] if items else []) + ([(L("試合動画", "Match videos"), "p-videos")] if p["videos"] else []) \
        + ([(L("国際大会の動画", "International videos"), "uww")] if uww else []) + ([("ニュース", "p-news")] if arts else [])
    if len(jump) > 1:
        h += (f'<nav class="px-jump" aria-label="{L("ページ内の移動", "On this page")}">'
              + "".join(f'<a href="#{i}">{e(t)}</a>' for t, i in jump) + "</nav>")
    if items:
        h += latest_html(items, ctx, p, bp)
        h += (f'<section class="px-sec" aria-labelledby="p-results">{sec_h("CAREER", L("これまでの成績", "Career results"), "p-results", e)}'
              + (f'<p class="lead">{e(ysent)}</p>' if (ysent := year_sentence(p, ctx, bp)) else "")
              + top_results(p, ctx, bp) + timeline_html(items, ctx, p, bp) + "</section>")
        h += '<p class="hint">'
        if not all(is_uww(r) for r in p["results"]):  # 国際大会の成績だけの人(昔のオリンピックのメダリストなど)には出さない
            h += L("成績は日本レスリング協会が公開している入賞者一覧から作っています。",
                   "Results are compiled from the medalist lists published by the Japan Wrestling Federation.")
            if club:  # ページの上の所属(players.csv)は1人に1つで、成績ごとの当時の所属ではない
                h += L("ページの上の所属は、それぞれの大会のときのものとは限りません。", " The club at the top may differ from the club at each tournament.")
        if any(is_uww(r) and not r.get("出典URL", "").startswith(OLYMPEDIA) for r in p["results"]):
            h += L("オリンピック・世界選手権・U23世界選手権・アジア大会・アジア選手権の成績は世界レスリング連合(UWW)の公式結果によります。",
                   " Olympic Games, World Championships, U23 World Championships, Asian Games and Asian Championships results"
                   " are from the official results of United World Wrestling (UWW).")
        if any(r.get("出典URL", "").startswith(OLYMPEDIA) for r in p["results"]):
            h += L("2016年までのオリンピックの成績は Olympedia(オリンピックの記録のデータベース)によります。",
                   " Olympic results up to 2016 are from Olympedia, the database of Olympic history.")
        if olympic_medals(p):  # オリンピックのメダリストだけ、メダリスト一覧への入口(#361)
            import olympics_page
            h += " " + olympics_page.link_html(ctx, cls="")
        if any(it["speed"] for it in items):
            h += L("「速報」の印は、このサイトの大会速報から載せた成績です(協会の入賞者一覧に入ると、そちらに置き換わります)。",
                   " Results marked Live come from this site's live tournament results and are replaced once the federation's list is out.")
        h += "</p>"
    if p["videos"]:
        h += bp.vgroup(L("試合動画", "Match videos"), L(f"{nv}本・タイトルに選手名を含む動画", f"{i18n.plural(nv, 'video')} whose title contains the player's name"), p["videos"], gid="p-videos")
    if uww:
        h += uww_videos_html(p, uww, bp)
    if arts:
        import news
        h += (sec_h("NEWS", "この選手が出てくるニュース", "p-news", e) + '<ul class="pl-news">' + "".join(
            f'<li><a href="{U("/news/" + a["slug"] + "/")}">{e(a["title"])}</a><small>{e(news.fmt_day(a["date"]))}</small></li>' for a in arts) + "</ul>")
    import books
    h += books.player_section(p, ctx, bp)
    h += optout_note()
    h += "</main>" + bp.footer(ctx["as_of"])
    return path, h


UWW_PER_PAGE = 10
# 国際大会の動画を UWW_PER_PAGE 本ずつのページに分ける(assets/site.js)。JavaScript が動かないときは全部出したまま


def uww_videos_html(p, vids, bp):
    """選手ページの「国際大会の動画」(UWW の公式 YouTube。新しい順に UWW_PER_PAGE 本ずつのページ)"""
    import uww_page
    e, n = bp.e, len(vids)
    rng = L(f"{{a}}〜{{b}}本目/{n}本", f"{{a}}–{{b}} of {n}")
    # f 文字列の中に同じ引用符の f 文字列を入れると Python 3.11 で動かないので、先に作っておく(#108)
    sub = L(f"{n}本・世界レスリング連合(UWW)の公式 YouTube",
            f"{i18n.plural(n, 'video')} from the official YouTube channel of United World Wrestling (UWW)")
    return (f'<section class="vgroup uww-pl" id="uww" data-per="{UWW_PER_PAGE}" data-label="{L("国際大会の動画のページ", "International video pages")}"'
            f' data-prev="{L("前のページ", "Previous page")}" data-next="{L("次のページ", "Next page")}" data-range="{e(rng)}">'
            f'<h3>{L("国際大会の動画", "International videos")}<small>{e(sub)}</small></h3>'
            f'<ul class="vlist">{"".join(uww_page.row(v, bp, p["id"]) for v in vids)}</ul>'
            f'<p class="hint">{L("動画のタイトルは UWW が公開しているもの(英語)をそのまま表示しています。", "Titles are shown as published by UWW.")}'
            f' <a href="{U("/uww/")}">{L("国際大会の動画をすべて見る", "See all international videos")}</a></p>'
            f'</section>')


# 選手一覧の「所属から探す」で、最初から1行ずつ出す所属の数(人数の多い所属から)。
# 残りは「CLUB_MID 人以上」と「それより少ない所属」の2つにたたむ(リンクは HTML に全員分残る)
CLUB_TOP = 12
CLUB_MID = 3
# 選手一覧の「スタイルと階級で探す」。記号は assets/site.js の検索と、アドレスの #c=F65 で使う
STYLE_KEYS = [("F", "フリースタイル", "フリー", "Freestyle"), ("G", "グレコローマン", "グレコ", "Greco-Roman"), ("W", "女子", "女子", "Women's")]
CLASS_YEARS = 2   # 階級のボタンに出すのは、いちばん新しい年から数えてこの年数のあいだに成績がある階級だけ(今は無い昔の階級を出さない)
MEDAL = {"1位": ("金メダル", "Gold"), "2位": ("銀メダル", "Silver"), "3位": ("銅メダル", "Bronze")}


def featured_html(players, e):
    """選手一覧の「オリンピック・世界選手権の代表選手」。成績データ(世界レスリング連合 UWW の公式結果から足したもの)に
    その大会の成績がある人だけを出す。players は公開している大人の選手だけ(load で is_adult() を通った人)なので、
    高校生以下の選手はここにも出ない"""
    def place(r):
        m = RANK_RE.fullmatch(r.get("成績", ""))
        return int(m.group(1)) if m else 99

    def item(p, label):
        club = N(p["club"])
        return (f'<li><a href="{U("/players/" + p["id"] + "/")}"><span class="px-fn">{e(pname(p))}</span>'
                f'<span class="px-fc">{e(club)}</span><span class="px-fe">{label}</span></a></li>')

    def result(r, word):
        """「パリ 2024 金メダル」「2023 5位」のような1つ分。3位以内は太字"""
        if r.get("大会名") in OLYMPICS and r.get("成績") in MEDAL:
            rk = L(*MEDAL[r["成績"]])
        else:
            rk = rank(r.get("成績", ""))
        rk = f"<b>{e(rk)}</b>" if place(r) <= 3 else e(rk)
        return f"{e(word)} {rk}".strip()

    oly, wc = [], []
    names = list(OLYMPICS)
    for p in players:
        o = sorted((r for r in p["results"] if r.get("大会名") in OLYMPICS), key=lambda r: (names.index(r["大会名"]), place(r)))
        w = sorted((r for r in p["results"] if r.get("大会名") == "世界選手権"), key=lambda r: (r.get("開催年", ""), -place(r)), reverse=True)
        if o:
            label = L("・", ", ").join(result(r, L(OLYMPICS[r["大会名"]][0].replace(" オリンピック代表", ""),
                                                    OLYMPICS[r["大会名"]][1].replace(" Olympian", ""))) for r in o)
            oly.append(((names.index(o[0]["大会名"]), place(o[0]), norm(p["roman"] or p["name"])), item(p, label)))
        elif w:
            label = L("・", ", ").join(result(r, r.get("開催年", "")) for r in w)
            wc.append(((-int(w[0].get("開催年") or 0), place(w[0]), norm(p["roman"] or p["name"])), item(p, label)))
    if not oly and not wc:
        return ""
    oly.sort(key=lambda x: x[0])
    wc.sort(key=lambda x: x[0])
    years = sorted({r.get("開催年", "") for p in players for r in p["results"] if r.get("大会名") == "世界選手権" and r.get("開催年")})
    span = (years[0] + L("〜", "–") + years[-1]) if len(years) > 1 else "".join(years)
    games = [k for k in reversed(names) if any(r.get("大会名") == k for p in players for r in p["results"])]
    games_ja = "・".join(OLYMPICS[k][0].replace(" オリンピック代表", "") for k in games)
    games_en = ", ".join(OLYMPICS[k][1].replace(" Olympian", "") for k in games)
    if len(games) > 3:  # 大会が多いときは最初と最後の年だけ(2016年までは Olympedia のメダリストだけ)
        first, last = (re.search(r"\d{4}", OLYMPICS[games[i]][1]).group() for i in (0, -1))
        games_ja, games_en = f"{first}〜{last}年。2016年まではメダリストだけ", f"{first}–{last}; medalists only up to 2016"
    h = (f'<section class="px-feat" aria-labelledby="px-feat-h"><h2 id="px-feat-h">{L("オリンピック・世界選手権の代表選手", "Olympic and World Championships wrestlers")}</h2>'
         '<p class="hint">' + L(
             f"このサイトに成績を載せている大会(オリンピック:{games_ja}、世界選手権:{span}年)に出た選手です。世界レスリング連合(UWW)の公式結果と、2016年までのオリンピックのメダリストは Olympedia によります。掲載していない選手もいます。",
             f"Wrestlers who competed at the events listed on this site (Olympic Games: {games_en}; World Championships: {span}), from the official results of United World Wrestling (UWW) and, for Olympic medalists up to 2016, Olympedia. Some wrestlers are not listed.") + "</p>")
    if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "olympics_page.py")):  # メダリストのページ(#417)ができてから
        medal_t = L("オリンピックの日本人メダリスト一覧(1924〜2024年)", "Japan's Olympic wrestling medalists (1924–2024)")
        h += f'<p class="elinks"><a class="elink" href="{U("/olympics/")}">{e(medal_t)}</a></p>'
    if oly:
        h += (f'<h3>{L("オリンピック", "Olympic Games")}<small>{L(f"{len(oly)}人", i18n.plural(len(oly), "wrestler"))}</small></h3>'
              f'<ul class="px-fl">{"".join(x[1] for x in oly[:OLY_FIRST])}</ul>')
        if len(oly) > OLY_FIRST:  # 人数が多いので、残りは畳んでおく(押すと開く)
            rest = oly[OLY_FIRST:]
            more = L(f"オリンピックに出たほかの選手({len(rest)}人)", f"More Olympians ({i18n.plural(len(rest), 'wrestler')})")
            h += f'<details class="px-more"><summary>{more}</summary><ul class="px-fl">{"".join(x[1] for x in rest)}</ul></details>'
    if wc:
        more = L(f"世界選手権に出た選手({len(wc)}人)", f"World Championships ({i18n.plural(len(wc), 'wrestler')})")
        note = L("上のオリンピックに出た選手は除いています。", "Excluding the Olympians above.") if oly else ""
        h += (f'<details class="px-more"><summary>{more}</summary>'
              + (f'<p class="hint">{note}</p>' if note else "") + f'<ul class="px-fl">{"".join(x[1] for x in wc)}</ul></details>')
    return h + "</section>"


def class_keys(p):
    """選手一覧で階級から探すための (年, ["F65", …])。いちばん新しい年の成績にある階級だけ。
    「〇kg」の階級とスタイルが両方ある行だけを使い、推測で埋めない。同じ年に2つの階級で出た人は両方に入る。
    その年の行に kg の階級が無い人(昔の「フェザー級」など)は空"""
    yrs = [int(r["開催年"]) for r in p["results"] if str(r.get("開催年", "")).isdigit()]
    if not yrs:
        return "", []
    year, out = str(max(yrs)), set()
    for r in p["results"]:
        w = re.fullmatch(r"(\d+)kg", r.get("階級", "") or "")
        style = re.sub(r"^新人戦\s*", "", r.get("スタイル", "") or "")
        k = next((k for k, ja, *_ in STYLE_KEYS if ja == style), "")
        if str(r.get("開催年", "")) == year and w and k:
            out.add(k + w.group(1))
    return year, sorted(out, key=lambda c: (c[0], int(c[1:])))


def class_filter_html(players, e):
    """選手一覧の「スタイルと階級で探す」。押したあとの動きは assets/site.js(JavaScript が無いときは CSS で隠す)。
    階級はスタイルとの組で絞る(男子の65kgと女子の65kgを混ぜない)"""
    keys = [class_keys(p) for p in players]
    years = [int(y) for y, _ in keys if y]
    if not years:
        return ""
    recent = {c for y, cls in keys if y and int(y) > max(years) - CLASS_YEARS for c in cls}
    count = Counter(c for _, cls in keys for c in cls if c in recent)
    who = Counter(k for _, cls in keys for k in {c[0] for c in cls})
    h = (f'<div class="pfilter" id="pfilter"><p class="pf-h" id="pf-h">{L("スタイルと階級で探す", "Browse by style and weight class")}</p>'
         '<div class="pf-row" role="group" aria-labelledby="pf-h">')
    h += "".join(f'<button type="button" data-c="{k}" aria-pressed="false">{L(short, en)}<span>{who[k]}</span></button>'
                 for k, _, short, en in STYLE_KEYS if who[k]) + "</div>"
    for k, ja, _, en in STYLE_KEYS:
        ws = sorted((c for c in count if c[0] == k), key=lambda c: int(c[1:]))
        if ws:
            h += (f'<div class="pf-row pf-w" data-s="{k}" role="group" aria-label="{e(L(ja + "の階級", en + " weight classes"))}" hidden>'
                  + "".join(f'<button type="button" data-c="{c}" aria-pressed="false">{c[1:]}{L("kg", " kg")}<span>{count[c]}</span></button>' for c in ws) + "</div>")
    return h + ('<p class="hint pf-n" hidden>' + L("階級は、このサイトにある成績のうち、いちばん新しい年のものです(今の階級とちがうことがあります)。",
                                                  "Weight classes are from each wrestler's most recent year of results on this site and may differ from their current class.") + "</p></div>")


def index_page(players, ctx, bp):
    e, SITE = bp.e, bp.SITE
    path = "/players/"
    crumbs = [(L("トップ", "Home"), "/"), (L("選手", "Players"), None)]
    # 所属ごとにまとめ、人数の多い所属から。所属の中は入賞の多い順
    groups = defaultdict(list)
    for p in players:
        groups[p["club"]].append(p)
    order = sorted(groups, key=lambda c: (-len(groups[c]), c == "", norm(c)))
    desc = L(f"掲載している選手{len(players)}人の一覧。名前・所属・階級で探せて、選手ごとの大会成績と試合動画を見られます。",
             f"{i18n.plural(len(players), 'player')} listed. Search by name, club or weight class to see each player's tournament results and match videos.")
    # description はページに見えている説明の文と同じ。dateModified は書かない(sitemap.xml の lastmod は毎朝の更新日で、
    # 一覧の中身が変わった日ではないため。champions.py の Dataset と同じ考え方。#346)
    jsonld = {"@context": "https://schema.org", "@graph": [bp.breadcrumb_ld(crumbs), {
        "@type": "CollectionPage", "name": L("選手一覧", "Players"), "url": SITE + U(path), "inLanguage": L("ja", "en"),
        "description": desc, "publisher": {"@id": bp.ORG_ID}}]}
    h = bp.head(L(f"選手検索・選手一覧({len(players)}人)|{bp.SITE_NAME}", f"Player search ({len(players)} players) | {bp.site_name()}"), desc, path, "", jsonld, ctx["css"])
    # 頭:細い英字+大きな見出し+数字の帯(#320)。数字は players.csv・player_results.csv から数えたものだけ
    nclubs = sum(1 for c in groups if c)
    h += ('<main id="content" class="wrap page">' + bp.breadcrumb_html(crumbs)
          + f'<header class="px-hero"><p class="px-k" aria-hidden="true">ATHLETES</p><h1>{L("選手検索", "Player search")}</h1>'
          + f'<p class="lead">{e(desc)}</p>'
          + stats_html([("px-s1", L("掲載選手", "Players"), len(players), L("人", "")),
                        ("", L("所属", "Clubs / schools"), nclubs, ""),
                        ("", L("大会成績", "Results"), sum(len(p["results"]) for p in players), L("件", ""))], e)
          + "</header>")
    h += (f'<div class="psearch"><input type="search" id="pq" placeholder="{L("選手名・所属で検索", "Search by name or club")}" '
          f'aria-label="{L("選手名・所属で検索", "Search by name or club")}" autocomplete="off"><p class="pcount" id="pcount" aria-live="polite" '
          f'data-all="{L("全{n}人", "{n} players")}" data-hit="{L("{n}人が見つかりました", "{n} found")}" data-none="{L("見つかりませんでした", "No players found")}"></p></div>')
    h += class_filter_html(players, e)
    # 検索・階級で絞った結果を並べる場所(assets/site.js が #plist の行をここに写す。JavaScript が無いときは空のまま)
    h += (f'<div class="pfound" id="pfound" hidden><p class="elinks"><button type="button" class="elink" id="pclear">{L("絞り込みを消す", "Clear filters")} ×</button></p>'
          f'<ol class="occ slist-static" id="phits"></ol>'
          f'<p class="elinks"><button type="button" class="elink primary" id="pmorebtn">{L("もっと見る", "Show more")}</button></p></div>')
    h += featured_html(players, e)
    # 所属ごとの一覧。人数の多い所属は1行ずつ、残りは2つにたたむ。検索・階級で絞っているあいだは、この欄ごと隠す
    names = {k: L(ja, en) for k, ja, _, en in STYLE_KEYS}

    def row(p, club=False):
        key = " ".join(norm(x).lower() for x in [p["name"], p["roman"], p["kana"], p["club"], N(p["club"]) if i18n.en() else ""] if x)
        year, cls = class_keys(p)
        nr, nv = len(p["results"]), len(p["videos"])
        # 階級には必ず年を添える(昔の階級を今の階級と読まれないように)
        text = L("・", ", ").join(f"{names[k]} " + L("・", "/").join(c[1:] for c in cls if c[0] == k) + L("kg", " kg")
                                  for k in names if any(c[0] == k for c in cls))
        # 日本語版では、確かめていないローマ字は出さない(英語版は名前そのものがローマ字)
        kana = (p["kana"] or (p["roman"] if p["roman_ok"] else "")) if not i18n.en() else ""
        lines = ([("ov pc", N(p["club"]))] if club else []) + [("ov", kana), ("ov", text + L(f"({year}年)", f" ({year})") if text else "")]
        stat = L(f"大会成績{nr}件", i18n.plural(nr, "result")) + (L(f"・動画{nv}本", f" · {i18n.plural(nv, 'video')}") if nv else "")
        # 一覧ではオリンピックの印だけ、1つ出す(世界選手権・U23 は選手ページだけ)
        oly = (f' <span class="olym">{L("オリンピック代表", "Olympian")}</span>'
               if any(r.get("大会名", "") in OLYMPICS for r in p["results"]) else "")
        return (f'<li data-k="{e(key)}" data-y="{year}" data-r="{nr}" data-c="{" ".join(cls)}"><a href="{U("/players/" + p["id"] + "/")}">'
                f'<span class="ob"><span class="od sname">{e(pname(p))}{oly}</span>'
                + "".join(f'<span class="{c}">{e(t)}</span>' for c, t in lines if t) + f'</span><span class="on">{e(stat)}</span></a></li>')

    def group(c):
        ps = sorted(groups[c], key=lambda p: (-len(p["results"]), norm(p["roman"] or p["name"])))
        cname = N(c) or L("所属なし", "No club listed")
        return (f'<details class="pgroup" id="pg-{order.index(c) + 1}"><summary><span class="pg-n">{e(cname)}</span>'
                f'<span class="pg-c">{L(f"{len(ps)}人", i18n.plural(len(ps), "player"))}</span></summary><ol class="occ slist-static">'
                + "".join(row(p) for p in ps) + "</ol></details>")

    named = [c for c in order if c]
    top, rest = named[:CLUB_TOP], named[CLUB_TOP:]
    mid = [c for c in rest if len(groups[c]) >= CLUB_MID] + ([""] if groups.get("") else [])
    small = [c for c in rest if len(groups[c]) < CLUB_MID]
    h += (f'<section class="px-clubs" id="plist"><h2>{L("所属から探す", "Browse by club / school")}</h2>'
          + "".join(group(c) for c in top))
    if mid:
        n = sum(len(groups[c]) for c in mid)
        h += (f'<details class="pmore"><summary>{L("ほかの大学・チーム", "More clubs and schools")}'
              f'<small>{L(f"{len(mid)}か所・{n}人", f"{len(mid)} clubs, {n} players")}</small></summary>'
              + "".join(group(c) for c in mid) + "</details>")
    if small:
        ps = [p for c in sorted(small, key=norm) for p in sorted(groups[c], key=lambda p: norm(p["roman"] or p["name"]))]
        h += (f'<details class="pmore"><summary>{L(f"掲載が{CLUB_MID - 1}人までの所属", f"Clubs with 1–{CLUB_MID - 1} players")}'
              f'<small>{L(f"{len(small)}か所・{len(ps)}人", f"{len(small)} clubs, {len(ps)} players")}</small></summary>'
              f'<ol class="occ slist-static">{"".join(row(p, club=True) for p in ps)}</ol></details>')
    h += "</section>"
    h += '<p class="hint">' + L("日本レスリング協会が公開している、大人の大会(天皇杯・明治杯・全日本社会人・大学の大会など)の入賞者一覧から作っています。",
                                "Compiled from the medalist lists the Japan Wrestling Federation publishes for senior tournaments (Emperor's Cup, Meiji Cup, university championships and more).")
    h += L("英語版の選手名は、大会のエントリーリストの読みがなからローマ字にしています。読みがなが分からない人は、漢字から機械で読みを推測しています。",
           " Player names are romanized from the readings in official entry lists; where no reading is available, they are romanized automatically.") + "</p>"
    h += optout_note(listing=True)
    h += "</main>" + bp.footer(ctx["as_of"])
    return path, h




def winners_summary(ev, ctx):
    """開催回ページの「入賞者」の欄に出す人数と、UWW の結果か(欄を出さない回は None)。
    開催回ページの最初の段落(build_pages.event_page)でも同じ数・同じ出典を使う"""
    lst = ctx.get("winners", {}).get(ev["id"])
    # 「結果(速報)」の欄(event_results.csv)がある開催回は、同じ選手が二重に出ないように出さない
    if not lst or ctx.get("event_results", {}).get(ev["id"]):
        return None
    return len({p["id"] for p, _ in lst}), any(is_uww(r) for _, r in lst)


STYLE_ORDER = ["フリースタイル", "グレコローマン", "女子"]


def style_key(s):
    """スタイルの並び順(フリースタイル → グレコローマン → 女子。新人戦はそのあと)。入賞者の欄と優勝者の欄で同じ順にする"""
    base = s.replace("新人戦", "").strip()
    return ("新人戦" in s, STYLE_ORDER.index(base) if base in STYLE_ORDER else 9, s)


def winners_source(uww):
    """入賞者の欄・優勝者の欄に出す出典の文(同じ文を2つの欄で使う。国際大会の回は UWW の公式結果)"""
    if uww:
        return L("世界レスリング連合(UWW)の公式結果から作っています。", "From the official results of United World Wrestling (UWW).")
    return L("日本レスリング協会の入賞者一覧から作っています。", "From the Japan Wrestling Federation medalist list.")


def CLUB_NOTE():
    """国内の大会の所属についての文。当時の所属を確かめられていない人には所属を出さないので、そのことも書く"""
    return L("所属は大会のときのものです(確かめられていない選手には出していません)。",
             " Clubs are as of the tournament and are left out where not confirmed.")


def champions(ev, ctx):
    """開催回ページの頭に出す「掲載している優勝者」。[(スタイル, [(階級, [(選手, 成績の行)])])]。出さない回は []。
    入賞者の欄(winners_html)と同じ一覧 ctx["winners"](players.load が「未成年=いいえ」「公開=はい」で選んだ人だけ)から
    「1位」の行を取るだけで、高校生以下かどうかの判定をここで別に作らない。
    1位の人が一覧にいない階級(高校生以下・掲載していない選手)は載せない。ほかの選手で埋めない(#314)"""
    if not winners_summary(ev, ctx):
        return []
    by_style = defaultdict(lambda: defaultdict(list))
    for p, r in ctx["winners"][ev["id"]]:
        if (r.get("成績") or "").strip() == "1位":
            by_style[r.get("スタイル", "")][r.get("階級", "")].append((p, r))
    return [(st, [(w, sorted(by_style[st][w], key=lambda x: pname(x[0]))) for w in sorted(by_style[st], key=weight_key)])
            for st in sorted(by_style, key=style_key)]


def champions_count(ev, ctx):
    return len({p["id"] for _, ws in champions(ev, ctx) for _, lst in ws for p, _ in lst})


def champions_text(ev, ctx):
    """優勝者の一覧を1つの文にしたもの(構造化データの説明文に入れる)。無ければ空文字。
    例:「フリースタイル 57kg 小川 大和、61kg 長谷川 敏裕/グレコローマン 55kg …」"""
    parts = []
    for st, ws in champions(ev, ctx):
        names = L("、", ", ").join(f"{w} {L('・', ' & ').join(pname(p) for p, _ in lst)}" for w, lst in ws)
        parts.append(f"{N(st)} {names}".strip())
    return L("/", "; ").join(parts)


def class_videos(ev, st, w, ps, ctx):
    """優勝者の行に付ける動画 [(動画ID, どの試合か)]。1位が1人だけの階級で、同じ開催回・スタイル・階級の動画だけ。
    世界選手権などの回は、優勝した選手の UWW の決勝の動画も使う。行の人が優勝者なので「優勝インタビュー」は短く「インタビュー」と出す"""
    import video_titles as vt
    if len(ps) != 1:
        return []
    out = [(v["id"], vt.read(v)["round"].replace("win_", "")) for v in ctx.get("videos_by_class", {}).get((ev["id"], st, w), [])]
    if not any(rnd == "final" for _, rnd in out):
        out = [x for x in result_videos(*ps[0], ctx) if x[1] == "final"] + out
    return out


def champions_html(ev, ctx, bp):
    """開催回ページの頭の「掲載している優勝者」の欄。すぐ下に入賞者の欄(winners_html)を続ける。
    パソコンはスタイルを横に並べ、スマートフォンはスタイルの切り替え(ラジオボタンと CSS だけ。JS なし)で1つずつ見せる。
    どのスタイルの名前も HTML にはいつも入っている(見せ方だけを CSS で変える)"""
    summ = winners_summary(ev, ctx)
    if not summ:
        return ""
    e = bp.e
    groups = champions(ev, ctx)
    full = winners_html(ev, ctx, bp)
    if not groups:
        # 1位の人が1人も載っていない回は、入賞者の欄だけを同じ場所に出す
        return f'<section class="ev-champs" id="champions">{full}</section>'
    lst = ctx["winners"][ev["id"]]
    n, uww = summ
    m = champions_count(ev, ctx)
    # 出典:成績の行(player_results.csv)の「出典URL」。同じ URL は1回だけ、多いときは最初の6つ
    urls = list(dict.fromkeys(r.get("出典URL", "") for _, r in lst if (r.get("出典URL") or "").startswith("http")))[:6]
    src = ""
    if len(urls) == 1:
        src = f' <a href="{e(urls[0])}" target="_blank" rel="noopener">{L("出典", "Source")} ↗</a>'
    elif urls:
        src = " " + L("出典:", "Sources: ") + " ".join(
            f'<a href="{e(u)}" target="_blank" rel="noopener">{i} ↗</a>' for i, u in enumerate(urls, start=1))
    note = winners_source(uww) + ("" if uww else CLUB_NOTE()) + L("掲載していない階級・選手もあります。", " Some weight classes and players are not listed.")
    title = L("掲載している優勝者", "Champions listed here") if not uww else L("掲載している優勝者(日本代表)", "Team Japan champions listed here")
    tabs = 1 < len(groups) <= 8  # CSS の切り替えは8つまで用意している。それより多い回は全部を縦に並べる
    h = (f'<section class="ev-champs" id="champions" aria-labelledby="champions-h"><div class="wc-head">'
         f'<h2 id="champions-h">{title} <small>{L(f"{m}人", i18n.plural(m, "player"))}</small></h2>'
         f'<p class="hint">{note}{src}</p></div>')
    if tabs:
        # 切り替えのラジオボタン(スマートフォンの幅だけで使う。ラベルは下の .wc-tabs)
        h += "".join(f'<input class="wc-r" type="radio" name="wc-style" id="wc-{i}"{" checked" if i == 1 else ""}>'
                     for i in range(1, len(groups) + 1))
        h += '<div class="wc-tabs">' + "".join(
            f'<label for="wc-{i}">{e(N(st))}<small>{len(ws)}</small></label>' for i, (st, ws) in enumerate(groups, start=1)) + "</div>"
    import video_titles as vt
    ev_name = bp.event_name(ev, ctx["S"].get(ev["series"], {"id": ev["series"], "name": ev["name"]}))
    cols, has_vids = "", False
    for st, ws in groups:
        rows = ""
        for w, ps in ws:
            names = "".join(
                f'<span class="wc-n"><a href="{U("/players/" + p["id"] + "/")}">{e(pname(p))}</a>'
                f'{(" <small>" + e(c) + "</small>") if (c := result_club(r)) else ""}</span>' for p, r in ps)
            vids = class_videos(ev, st, w, ps, ctx)
            has_vids |= bool(vids)
            rows += (f'<li><span class="wc-w">{e(w)}</span><span class="wc-p"><span>{names}</span>'
                     + vt.chips(vids, f"{ev_name} {ev['year']} {N(st)} {w}", bp) + "</span></li>")
        cols += f'<div class="wc-col"><h3>{e(N(st))}</h3><ul>{rows}</ul></div>'
    # wc-v:動画のボタンがある回。スマートフォンでは階級を1列に並べて、ボタンの場所を空ける
    h += f'<div class="wc-cols{" one" if len(groups) == 1 else ""}{" wc-v" if has_vids else ""}">{cols}</div>' + full + "</section>"
    return h


def winners_html(ev, ctx, bp):
    """開催回ページの「入賞者」の欄(公開している選手だけ)"""
    summ = winners_summary(ev, ctx)
    if not summ:
        return ""
    lst = ctx["winners"][ev["id"]]
    e = bp.e
    by_style = defaultdict(lambda: defaultdict(list))
    for p, r in lst:
        by_style[r.get("スタイル", "")][r.get("階級", "")].append((p, r))
    body = ""
    for st in sorted(by_style, key=style_key):
        rows = ""
        for w in sorted(by_style[st], key=weight_key):
            cells = []
            for p, r in sorted(by_style[st][w], key=lambda x: (weight_key(x[1].get("成績", "").replace("位", "")), pname(x[0]))):
                cells.append(f'<span class="wr"><b>{e(rank(r.get("成績", "")))}</b> <a href="{U("/players/" + p["id"] + "/")}">{e(pname(p))}</a>'
                             f'{(" <small>" + e(c) + "</small>") if (c := result_club(r)) else ""}</span>')
            rows += f"<tr><th>{e(w)}</th><td>{''.join(cells)}</td></tr>"
        body += f'<h3>{e(N(st))}</h3><div class="rtable"><table class="winners"><tbody>{rows}</tbody></table></div>'
    n, uww = summ
    if uww:
        # オリンピック・世界選手権は入賞していない人も載せるので「日本代表」とする
        summary = L(f"日本代表の成績({n}人)", "Team Japan results (" + i18n.plural(n, "player") + ")")
    else:
        summary = L(f"入賞者({n}人)", "Medalists (" + i18n.plural(n, "player") + ")")
    hint = winners_source(uww) + ("" if uww else CLUB_NOTE()) + L("選手名から選手ページへ移れます。掲載していない選手もいます。",
                                   " Select a name to open the player page. Some players are not listed.")
    return (f'<details class="more-box winners-box" id="winners"><summary>{summary}</summary><p class="hint">{hint}</p>' + body + "</details>")


# 結果の名前と選手の名前を比べるときに同じ字として扱う異体字(髙橋と高橋、德原と徳原など)
VARIANTS = str.maketrans("髙德﨑嵜𠮷濵濱邊邉齋齊斎冨", "高徳崎崎吉浜浜辺辺斉斉斉富")


def same_name(s):
    return norm(s).translate(VARIANTS)


def load_event_results(root, players, report):
    """event_results.csv を読む。{開催回ID: [行]}。名前が1人の選手とだけ一致すれば、その行に "player" を付ける"""
    import search_index
    by_key = defaultdict(list)
    for p in players:
        for k in p["keys"]:
            by_key[same_name(k)].append(p)
    out = defaultdict(list)
    linked = 0
    for r in read_csv(os.path.join(root, EVENT_RESULTS_CSV)):
        if not r.get("開催回ID") or not r.get("氏名"):
            continue
        hits = {p["id"]: p for p in by_key.get(same_name(r["氏名"]), [])}
        # 高校・中学の選手は、同じ名前の大人の選手ページへ誤ってつながないように、リンクしない
        r = dict(r, player=next(iter(hits.values())) if len(hits) == 1 and not search_index.is_school(r.get("所属")) else None)
        linked += bool(r["player"])
        out[r["開催回ID"]].append(r)
    report["event_results"] = sum(len(v) for v in out.values())
    report["event_results_linked"] = linked
    return out


def event_results_html(ev, ctx, bp):
    """開催回ページの「結果(速報)」の欄。種別ごと・階級の軽い順に、1位から"""
    rows = ctx.get("event_results", {}).get(ev["id"])
    if not rows:
        return ""
    e = bp.e
    divs = defaultdict(lambda: defaultdict(list))
    for r in rows:
        divs[r.get("種別", "")][r.get("階級", "")].append(r)
    body = ""
    # 部ごとの要約の文(大人の部・名前を出してよい人だけ。表は今のまま全部の行を残す)
    sents = result_sentences(ev, ctx)
    for d in divs:  # CSV に書いた順
        trs = ""
        for w in sorted(divs[d], key=weight_key):
            cells = []
            for r in sorted(divs[d][w], key=lambda r: weight_key(r.get("成績", ""))):
                p = r["player"]
                name = (f'<a href="{U("/players/" + p["id"] + "/")}">{e(pname(p))}</a>' if p
                        else f'<span lang="ja">{e(r["氏名"])}</span>')
                where = "・".join(x for x in (r.get("都道府県"), r.get("所属")) if x)
                cells.append(f'<span class="wr"><b>{e(rank(r.get("成績", "")))}</b> {name}'
                             + (f' <small lang="ja">{e(where)}</small>' if where else "") + "</span>")
            trs += f"<tr><th>{e(w)}</th><td>{''.join(cells)}</td></tr>"
        sent = sents.get(d.strip())
        body += (f'<h3>{e(L(d, DIVISION_EN.get(d, d)))}</h3>' + (f'<p class="rs-sum">{e(sent)}</p>' if sent else "")
                 + f'<div class="rtable"><table class="winners"><tbody>{trs}</tbody></table></div>')
    hint = L("決勝・準決勝に進んだ選手と5位の選手です(3位・5位は複数)。選手名にリンクがある人は選手ページへ移れます。",
             "Finalists, semifinalists and 5th-place finishers (3rd and 5th are shared). Linked names open the player page.")
    return (f'<section class="section event-results"><h2>{L("結果(速報)", "Results (live)")}</h2>'
            f'{results_source_html(ev, ctx, e)}<p class="hint">{hint}</p>{body}</section>')


# 結果(速報)の出典の記事の日付(レスリング・スピリッツの記事の URL は /年/月/日/ の形)
SOURCE_DATE_RE = re.compile(r"wrestling-spirits\.jp/(\d{4})/(\d{2})/(\d{2})/")
MONTHS_EN = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
SOURCE_NAMES = {"wrestling-spirits.jp": ("レスリング・スピリッツ", "Wrestling Spirits"),
                "www.japan-wrestling.jp": ("日本レスリング協会", "Japan Wrestling Federation")}


def results_sources(ev, ctx):
    """結果(速報)の出典 [(URL, 日付 YYYY-MM-DD か "")](CSV に書いた順、同じ URL は1回)"""
    urls = dict.fromkeys(r.get("出典URL") for r in ctx.get("event_results", {}).get(ev["id"], []) if r.get("出典URL"))
    out = []
    for u in urls:
        m = SOURCE_DATE_RE.search(u)
        out.append((u, "-".join(m.groups()) if m else ""))
    return out


def results_date(ev, ctx):
    """結果(速報)の出典の記事のいちばん新しい日付(無ければ "")。sitemap の lastmod に使う"""
    return max((d for _, d in results_sources(ev, ctx) if d), default="")


def results_source_html(ev, ctx, e):
    """結果の欄の頭の「出典」の行。出典のサイト名と記事の日付を読める文で出す(日付は URL から読めるときだけ)"""
    srcs = results_sources(ev, ctx)
    if not srcs:
        return ""
    import urllib.parse
    links = []
    for u, d in srcs:
        host = urllib.parse.urlparse(u).netloc
        nm = L(*SOURCE_NAMES[host]) if host in SOURCE_NAMES else host
        if d:
            y, m, dd = (int(x) for x in d.split("-"))
            when = L(f"{y}年{m}月{dd}日の記事", f"article of {MONTHS_EN[m - 1]} {dd}, {y}")
            t = L(f"{nm}({when})", f"{nm} ({when})")
        else:
            t = nm
        links.append(f'<a href="{e(u)}" target="_blank" rel="noopener">{e(t)} ↗</a>')
    return (f'<p class="rs-src">{L("速報の出典:", "Source of these live results: ")}{L("、", ", ").join(links)}'
            f'{L("。公式の結果と違う場合は、公式の結果が正しいものです。", ". If they differ from the official results, the official results prevail.")}</p>')


def result_firsts(ev, ctx):
    """結果(速報)の1位のうち、名前を文に出してよい人だけ。[(種別, [(階級, 氏名, 所属, 選手 or None)]), 絞り込みで落ちた1位があるか]
    行は ctx["adult_results"](search_index.adult_result_rows。検索欄・llms-full.txt と同じ絞り込み)から取る。
    高校生以下の部・高校/中学の所属・未成年と同じ名前の人はここに来ない(天皇杯・明治杯の高校生は来る)。部は CSV に書いた順、階級は軽い順"""
    rows = [r for r in ctx.get("adult_results", {}).get(ev["id"], []) if (r.get("成績") or "").strip() == "1位"]
    if not rows:
        return []
    linked = {(r.get("種別", ""), r.get("階級", ""), r.get("氏名", "")): r.get("player")
              for r in ctx.get("event_results", {}).get(ev["id"], [])}
    all_first = Counter(r.get("種別", "").strip() for r in ctx.get("event_results", {}).get(ev["id"], [])
                        if (r.get("成績") or "").strip() == "1位")
    divs = defaultdict(list)
    for r in rows:
        divs[r["種別"].strip()].append((r["階級"].strip(), r["氏名"].strip(), (r.get("所属") or "").strip(),
                                       linked.get((r.get("種別", ""), r.get("階級", ""), r.get("氏名", "")))))
    return [(d, sorted(xs, key=lambda x: weight_key(x[0])), all_first[d] > len(xs)) for d, xs in divs.items()]


def full_result_classes(ev, ctx):
    """結果(速報)の全階級の優勝者がそろい、その全員が名前を出してよい人(ctx["adult_results"] の絞り込みを通った人)の回だけ、その階級の数。
    1つでも欠ける回は 0。高校生以下の部がある回・高校生が優勝した階級がある回(天皇杯・明治杯を除く)も 0 になる(#514)"""
    def classes(rows):
        return {(r.get("種別", "").strip(), r.get("階級", "").strip()) for r in rows}

    def firsts(rows):
        return [r for r in rows if (r.get("成績") or "").strip() == "1位"]
    rows = ctx.get("event_results", {}).get(ev["id"], [])
    shown = firsts(ctx.get("adult_results", {}).get(ev["id"], []))
    every = classes(rows)
    return len(every) if every and classes(shown) == every and len(shown) == len(firsts(rows)) else 0


def result_sentences(ev, ctx):
    """結果(速報)の部ごとの要約の文 {種別: 文}。名前は result_firsts の人だけ(高校生以下の部は文にしない)。
    ページの結果の欄と、構造化データ(SportsEvent の description)で同じ文を使う"""
    out = {}
    for d, xs, partial in result_firsts(ev, ctx):
        if i18n.en():
            items = ", ".join(f"{w} {(p['roman'] if p and p.get('roman') else nm)}" for w, nm, club, p in xs)
            out[d] = f"{DIVISION_EN.get(d, d)}: winners were {items}." + (" Other weight classes are in the table." if partial else "")
        else:
            items = "、".join(f"{w}{'級' if w.endswith('kg') else ''} {nm}" + (f"({club})" if club else "") for w, nm, club, p in xs)
            out[d] = f"{d}の優勝は、{items}です。" + ("ほかの階級は表をご覧ください。" if partial else "")
    return out


def coming_soon_page(ctx, bp):
    e, SITE = bp.e, bp.SITE
    path = "/players/"
    title = L("選手検索", "Player search")
    crumbs = [(L("トップ", "Home"), "/"), (title, None)]
    if i18n.en():
        when = f"Coming {COMING_SOON_EN}" if COMING_SOON_EN else "In preparation"
        desc = f"Player search — find a wrestler's tournament results and match videos by name — is in preparation ({when})."
    else:
        when = f"{COMING_SOON}公開予定" if COMING_SOON else "準備中"
        desc = f"選手名から大会成績と試合動画を探せる「選手検索」を準備しています({when})。"
    jsonld = {"@context": "https://schema.org", "@graph": [bp.breadcrumb_ld(crumbs), {
        "@type": "WebPage", "name": L("選手検索(準備中)", "Player search (coming soon)"), "url": SITE + U(path)}]}
    h = bp.head(L(f"選手検索({when})|{bp.SITE_NAME}", f"Player search ({when}) | {bp.site_name()}"), desc, path, "", jsonld, ctx["css"])
    h += '<main id="content" class="wrap page soon">' + bp.breadcrumb_html(crumbs)
    h += f'<p class="soon-badge">COMING SOON</p><h1>{title}</h1><p class="soon-when">{e(when)}</p>'
    if i18n.en():
        h += ('<p class="lead">You will be able to search for a wrestler by name and see their tournament results and match videos in one place.</p>'
              '<ul class="soon-list">'
              '<li><b>Search by name</b><span>Full names and alternative spellings</span></li>'
              '<li><b>Tournament results</b><span>Tournaments, weight classes and results by year</span></li>'
              '<li><b>Match videos together</b><span>All streams featuring the wrestler in one place</span></li>'
              '</ul>'
              '<p class="soon-note">Until then, browse videos by tournament on the <a href="/en/events/">tournament list</a> '
              'or see the <a href="/en/technique/">technique videos</a>.</p>')
    else:
        h += ('<p class="lead">選手の名前から、その選手の大会成績と試合動画をまとめて探せるようになります。</p>'
              '<ul class="soon-list">'
              '<li><b>選手名で検索</b><span>フルネームや別の表記からでも探せます</span></li>'
              '<li><b>大会成績の一覧</b><span>出場した大会・階級・成績を年ごとに</span></li>'
              '<li><b>試合動画をまとめて</b><span>その選手が出ている配信動画を一か所に</span></li>'
              '</ul>'
              '<p class="soon-note">公開まで、大会ごとの動画は<a href="/events/">大会一覧</a>から、'
              '技術動画は<a href="/technique/">技術動画</a>からご覧いただけます。</p>')
    h += "</main>" + bp.footer(ctx["as_of"])
    return path, h


PLAYER_CSS = """
.soon{padding-bottom:48px}
.soon .soon-badge{display:inline-block;margin:10px 0 4px;padding:3px 12px;border-radius:999px;font-size:12px;font-weight:700;
  letter-spacing:.12em;color:#fff;background:linear-gradient(90deg,var(--grad-a),var(--grad-b))}
.soon h1{margin-top:4px}
.soon .soon-when{font-size:22px;font-weight:700;color:var(--pink);margin:0 0 10px}
.soon .soon-list{list-style:none;padding:0;margin:18px 0;display:grid;gap:10px;max-width:640px}
.soon .soon-list li{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:12px 16px}
.soon .soon-list b{display:block;font-size:16px}
.soon .soon-list span{font-size:13px;color:var(--ink3)}
.soon .soon-note{font-size:14px;color:var(--ink2)}
.pl-news{list-style:none;padding:0;margin:10px 0 18px;display:grid;gap:8px;max-width:760px}
.pl-news li{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:12px 16px}
.pl-news a{display:block;font-weight:700;color:var(--ink);text-decoration:none;line-height:1.5}
.pl-news a:hover{color:var(--pink)}
.pl-news small{display:block;margin-top:2px;font-size:12px;color:var(--ink3)}
.page h1 .kana{font-size:.5em;font-weight:500;color:var(--ink3);margin-left:10px}
.olys{display:flex;flex-wrap:wrap;gap:8px;margin:-4px 0 12px}
.olys .oly{display:inline-flex;align-items:center;gap:7px;padding:4px 14px 4px 10px;border-radius:999px;font-size:13px;font-weight:700;
  color:#fff;background:linear-gradient(90deg,var(--grad-a),var(--grad-b));border:1px solid var(--pink)}
.olys .oly::before{content:"";width:8px;height:8px;border-radius:50%;background:var(--pink);flex:0 0 auto}
/* 世界選手権・U23 は白抜き(オリンピックを目立たせる)。紺の枠は黒テーマで見えにくいので、テーマごとに色が変わる --st-plan を使う */
.olys .oly.wc{color:var(--ink);background:transparent;border:1.5px solid var(--st-plan)}
.olys .oly.wc::before{background:var(--st-plan)}
#plist .olym,#phits .olym{display:inline-block;vertical-align:2px;margin-left:6px;padding:0 8px;border-radius:999px;font-size:11px;font-weight:700;line-height:18px;
  color:#fff;background:linear-gradient(90deg,var(--grad-a),var(--grad-b));border:1px solid var(--pink);white-space:nowrap}
.psearch{margin:8px 0 6px}
.psearch input{width:100%;box-sizing:border-box;font-size:16px;padding:12px 14px;border-radius:10px;border:1px solid var(--line);background:var(--surface);color:var(--ink)}
.psearch input:focus{outline:2px solid var(--pink);outline-offset:1px}
.psearch .pcount{margin:6px 2px 0;font-size:13px;color:var(--ink3)}
.pgroup{margin:0;border-bottom:1px solid var(--line)}
.pgroup:first-child{border-top:1px solid var(--line)}
.pgroup summary{display:flex;align-items:baseline;gap:10px;padding:14px 4px;cursor:pointer;list-style:none;font-size:16px;font-weight:700}
.pgroup summary::-webkit-details-marker{display:none}
.pgroup summary::after{content:"+";margin-left:auto;align-self:center;display:grid;place-items:center;width:28px;height:28px;border:1px solid var(--line-hi);border-radius:999px;color:var(--ink2);font-size:20px;font-weight:400;line-height:1}
.pgroup[open] summary::after{content:"−";color:var(--pink);border-color:var(--pink)}
.pgroup summary:hover .pg-n{color:var(--pink)}
.pgroup .pg-c{font-size:13px;font-weight:500;color:var(--ink3)}
.pgroup ol{margin:0 0 14px}
#plist .occ a,#phits a{grid-template-columns:1fr auto}
.optout{margin-top:28px;padding-top:14px;border-top:1px solid var(--line);font-size:13px;color:var(--ink3)}
table.winners{border-collapse:collapse;width:100%;font-size:14px}
table.winners th{width:64px;padding:8px 10px 8px 0;text-align:left;vertical-align:top;color:var(--ink3);font-weight:500;white-space:nowrap;border-bottom:1px solid var(--line)}
table.winners td{padding:6px 0;border-bottom:1px solid var(--line)}
table.winners .wr{display:inline-block;margin:2px 14px 2px 0}
table.winners .wr a{padding:5px 0}
table.winners .wr b{color:var(--pink);font-weight:700;margin-right:2px}
table.winners .wr small{color:var(--ink3);font-size:12px}
.winners-box h3{font-size:15px;margin:14px 0 4px}
.rtable{overflow-x:auto;margin:8px 0 22px}
table.results{border-collapse:collapse;width:100%;min-width:560px;font-size:14px}
table.results th,table.results td{padding:9px 10px;border-bottom:1px solid var(--line);text-align:left;white-space:nowrap}
table.results th{color:var(--ink3);font-weight:500;font-size:12px}
table.results td b{color:var(--pink)}
/* スマートフォンでは表をやめて、1大会を1つのかたまりにする(1行目=大会名、2行目=年・スタイル・階級・成績・出典)。細い列で大会名が何行にも折れないように */
@media(max-width:600px){
  table.results{min-width:0;font-size:13.5px;display:block}
  table.results thead{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}
  table.results tbody{display:block}
  table.results tr{display:grid;grid-template-columns:auto auto auto 1fr auto;align-items:baseline;gap:4px 12px;padding:11px 0;border-bottom:1px solid var(--line)}
  table.results td{display:block;padding:0;border:0;color:var(--ink2)}
  table.results td:nth-child(2){grid-column:1/-1;grid-row:1;white-space:normal;line-height:1.55;font-size:14.5px;color:var(--ink)}
  table.results td:nth-child(5){font-size:15px}
  table.results td:nth-child(6){justify-self:end}
}
table.results td a{padding:5px 0}
.pager{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin:12px 0 4px}
.pager button{min-width:38px;height:38px;padding:0 10px;border:1px solid var(--line);border-radius:999px;background:var(--surface);color:var(--ink);font:inherit;font-weight:700;font-size:14px;cursor:pointer}
.pager button[aria-current]{background:var(--pink-fill);border-color:var(--pink-fill);color:#fff}
.pager button:disabled{opacity:.35;cursor:default}
.pager .pg-n{font-size:12px;color:var(--ink3);margin-left:4px}
.uww-pl{scroll-margin-top:84px}
.uww-pl .v[hidden]{display:none}
/* ── ここから下は #320(選手ページ・選手一覧の作り替え)で足した分 ── */
/* 頭:細い英字+大きな名前+数字の帯 */
.px-hero{position:relative;margin:4px 0 18px;padding:26px 30px 22px;border:1px solid var(--line);border-radius:14px;background:linear-gradient(135deg,var(--surface),var(--bg2));overflow:hidden}
.px-hero::before{content:"";position:absolute;left:0;top:0;bottom:0;width:4px;background:var(--pink-fill)}
.px-k{margin:0 0 2px;font-family:var(--num);font-weight:600;font-size:14px;letter-spacing:.18em;line-height:1.3;color:var(--pink)}
.page .px-hero h1{font-size:clamp(28px,4.2vw,46px);font-weight:900;line-height:1.25;letter-spacing:.02em;margin:0 0 10px}
.page .px-hero h1 .kana{display:block;margin:6px 0 0;font-size:13px;font-weight:500;letter-spacing:.14em;color:var(--ink3)}
.px-hero .lead{margin:0}
.px-facts{display:flex;flex-wrap:wrap;gap:4px 28px;margin:0 0 12px;font-size:15px}
.px-facts div{display:flex;align-items:baseline;gap:10px;min-width:0}
.px-facts dt{flex:0 0 auto;font-size:12px;color:var(--ink3)}
.px-facts dd{margin:0;font-weight:700}
.px-facts small{margin-left:4px;font-weight:400;font-size:12px;color:var(--ink3)}
.px-hero .olys{margin:0}
.px-stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(96px,1fr));max-width:620px;margin:18px 0 0;padding:16px 0 0;border-top:1px solid var(--line)}
.px-stats div{display:flex;flex-direction:column-reverse;gap:6px;min-width:0;padding:0 18px;border-left:1px solid var(--line)}
.px-stats div:first-child{padding-left:0;border-left:0}
.px-stats dt{font-size:12px;line-height:1.4;color:var(--ink3)}
.px-stats dd{margin:0;font-size:13px;line-height:1;color:var(--ink2);white-space:nowrap}
.px-stats b{margin-right:2px;font-family:var(--num);font-weight:600;font-size:46px;line-height:.9;letter-spacing:.01em;color:var(--ink)}
.px-stats .px-s1 b{color:var(--pink)}
.px-note{margin:12px 0 0;font-size:12px;line-height:1.6;color:var(--ink3)}
/* ページ内の移動 */
.px-jump{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 24px}
.px-jump a{display:inline-flex;align-items:center;min-height:40px;padding:6px 16px;border:1px solid var(--line-hi);border-radius:999px;color:var(--ink);text-decoration:none;font-size:13.5px;font-weight:700}
.px-jump a::after{content:"↓";margin-left:6px;font-weight:400;color:var(--pink)}
.px-jump a:hover{border-color:var(--pink);color:var(--pink)}
#p-latest,#p-results,#p-videos,#p-news{scroll-margin-top:84px}
/* 順位の印:1位は赤の塗り、2・3位は枠、ほかは文字だけ */
.px-rk{display:inline-block;min-width:46px;padding:0 10px;border:1px solid transparent;border-radius:999px;font-size:13px;font-weight:700;line-height:22px;text-align:center;white-space:nowrap}
.px-rk.px-rk1,table.results td b.px-rk1{background:var(--pink-fill);border-color:var(--pink-fill);color:#fff}
.px-rk.px-rk3,table.results td b.px-rk3{border-color:var(--pink-line);color:var(--pink)}
table.results td b.px-rkn{font-weight:500;color:var(--ink2)}
table.results td.px-y{font-family:var(--num);font-weight:600;font-size:21px;line-height:1;color:var(--ink)}
table.results td.px-same{color:var(--ink3)}
table.results tr.px-w td:nth-child(2){font-weight:700}
/* 主な成績(3位以内から最大3件) */
.px-top{list-style:none;margin:10px 0 4px;padding:0;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}
.px-top a,.px-top div{display:grid;grid-template-columns:auto minmax(0,1fr) auto;gap:14px;align-items:center;height:100%;padding:14px 16px;border:1px solid var(--line);border-radius:var(--card-r);background:var(--surface);color:var(--ink);text-decoration:none;transition:background .15s,border-color .15s}
.px-top a:hover{border-color:var(--line-hi);background:var(--surface-2)}
.px-ty{font-family:var(--num);font-weight:600;font-size:28px;line-height:1;color:var(--pink)}
.px-tb{display:flex;flex-direction:column;min-width:0}
.px-tn{font-size:14.5px;font-weight:700;line-height:1.45}
.px-tw{font-size:12px;color:var(--ink3)}
/* 選手一覧:オリンピック・世界選手権の代表選手、所属のチップ */
.psearch input{padding:15px 18px;border-color:var(--line-hi);border-radius:12px}
.px-feat{margin:22px 0 0}
.px-feat h2,.px-clubs h2{margin:0 0 4px}
.px-feat .hint{margin:0 0 4px}
.px-feat h3{display:flex;align-items:baseline;gap:8px;margin:14px 0 8px;font-size:15px}
.px-feat h3 small{font-weight:400;font-size:12px;color:var(--ink3)}
.px-fl{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
@media(min-width:760px){.px-fl{grid-template-columns:repeat(4,minmax(0,1fr))}}
.px-fl a{display:flex;flex-direction:column;height:100%;padding:11px 14px;border:1px solid var(--line);border-radius:var(--card-r);background:var(--surface);color:var(--ink);text-decoration:none;transition:background .15s,border-color .15s}
.px-fl a:hover{border-color:var(--line-hi);background:var(--surface-2)}
.px-fn{font-size:16px;font-weight:700;line-height:1.45}
.px-fc{font-size:12px;line-height:1.5;color:var(--ink3)}
.px-fe{margin-top:6px;font-size:12.5px;line-height:1.5;color:var(--ink2)}
.px-fe b{font-weight:700;color:var(--pink)}
.px-more{margin:12px 0 0;border:1px solid var(--line);border-radius:var(--card-r)}
.px-more summary{display:flex;align-items:center;gap:10px;min-height:48px;padding:8px 14px;cursor:pointer;list-style:none;font-size:14.5px;font-weight:700}
.px-more summary::-webkit-details-marker{display:none}
.px-more summary::after{content:"+";margin-left:auto;display:grid;place-items:center;width:28px;height:28px;border:1px solid var(--line-hi);border-radius:999px;color:var(--ink2);font-size:20px;font-weight:400;line-height:1}
.px-more[open] summary::after{content:"−";color:var(--pink);border-color:var(--pink)}
.px-more .hint{margin:0 14px 8px}
.px-more .px-fl{padding:0 12px 12px}
.px-clubs{margin:30px 0 0}
/* 人数の少ない所属をまとめてたたむ欄 */
.pmore{border-bottom:1px solid var(--line)}
.pmore>summary{display:flex;align-items:center;gap:10px;min-height:56px;padding:8px 4px;box-sizing:border-box;cursor:pointer;list-style:none;font-size:16px;font-weight:700}
.pmore>summary::-webkit-details-marker{display:none}
.pmore>summary::after{content:"+";margin-left:auto;flex:none;display:grid;place-items:center;width:28px;height:28px;border:1px solid var(--line-hi);border-radius:999px;color:var(--ink2);font-size:20px;font-weight:400;line-height:1}
.pmore[open]>summary::after{content:"−";color:var(--pink);border-color:var(--pink)}
.pmore>summary small{font-size:13px;font-weight:500;color:var(--ink3)}
.pmore .pgroup{margin-left:14px}
.pmore .pgroup:last-child{border-bottom:0}
/* 選手一覧:スタイルと階級で探す。JavaScript が無いと動かないので、そのときは出さない */
.pfilter{margin:14px 0 0}
.pf-h{margin:0 0 8px;font-size:14px;font-weight:700;color:var(--ink)}
.pf-row{display:flex;flex-wrap:wrap;gap:8px}
.pf-row[hidden]{display:none}
.pf-w{margin-top:10px;padding-top:10px;border-top:1px solid var(--line)}
.pf-row button{display:inline-flex;align-items:center;gap:7px;min-height:44px;padding:5px 14px;border:1px solid var(--line-hi);border-radius:999px;background:transparent;color:var(--ink);font:inherit;font-size:14px;font-weight:700;cursor:pointer}
.pf-row button span{padding-top:2px;font-family:var(--num);font-weight:600;font-size:17px;line-height:1;color:var(--pink)}
.pf-row button:hover{border-color:var(--pink)}
.pf-row button[aria-pressed="true"]{background:var(--pink-fill);border-color:var(--pink-fill);color:#fff}
.pf-row button[aria-pressed="true"]::before{content:"✓"}
.pf-row button[aria-pressed="true"] span{color:#fff}
.page .pf-n{margin:10px 0 0}
.pfound{margin-top:14px}
.pfound[hidden],.pfound button[hidden]{display:none}
.pfound button{font:inherit;font-size:14px;font-weight:700;cursor:pointer}
.pfound button:not(.primary){background:transparent}
#phits{margin-top:10px}
.pmore>.occ{margin-bottom:14px}
@media(scripting:none){.pfilter{display:none}}
/* スマートフォンでは階級の人数を省いて、結果が早く見えるようにする(選んだあとの人数は検索欄の下に出る) */
@media(max-width:600px){.pf-w button{padding:5px 12px}.pf-w button span{display:none}}
.pgroup{scroll-margin-top:84px}
/* 検索・階級で絞っているあいだは、下の欄を隠して結果だけを出す(px-on は assets/site.js が付ける) */
.px-on .px-feat,.px-on .px-clubs{display:none}
@media(max-width:600px){
  .px-hero{padding:20px 18px 18px 20px;border-radius:12px}
  .px-facts{font-size:14.5px}
  .px-stats{grid-template-columns:repeat(auto-fit,minmax(62px,1fr));margin-top:16px;padding-top:14px}
  .px-stats div{padding:0 10px}
  .px-stats b{font-size:36px}
  .px-stats dd{font-size:12px}
  .px-top{grid-template-columns:1fr;gap:8px}
  .px-top a,.px-top div{padding:12px 14px;gap:12px}
  .px-fl{grid-template-columns:repeat(2,minmax(0,1fr))}
  .px-fl a{padding:10px 12px}
  .px-fn{font-size:15px}
  table.results td.px-y{font-size:19px}
  table.results td.px-same{color:var(--ink)}
}
/* 選手ページの頭(案3):いつも黒地。斜めの赤い帯、後ろに大きな名字のローマ字(線だけ)、所属と階級は札。
   一覧ページの .px-hero は変えない。明るいテーマでも黒地のままなので、文字の色は白で決め打ち */
.px-hero.px-hero3{padding:76px 30px 26px;border:0;border-radius:14px;background:var(--navy);color:var(--on-navy)}
.px-hero.px-hero3::before{content:none}
.px-band{position:absolute;left:0;right:0;top:30px;height:104px;background:var(--pink-fill);clip-path:polygon(0 38px,100% 0,100% 66px,0 104px)}
.px-ghost{position:absolute;right:-6px;top:-6px;font-family:var(--num);font-weight:600;font-size:clamp(104px,17vw,180px);line-height:1;letter-spacing:.02em;
  color:transparent;-webkit-text-stroke:1px rgba(255,255,255,.16);white-space:nowrap;pointer-events:none;user-select:none}
.px-hero3>:not(.px-band):not(.px-ghost){position:relative}
.px-hero3 .px-k{font-size:20px;letter-spacing:.2em;color:#fff}
.page .px-hero3 h1{font-size:clamp(36px,6vw,56px);line-height:1.2;margin:0 0 24px;color:#fff}
.page .px-hero3 h1 .kana{color:rgba(255,255,255,.72)}
.px-hero3 .px-facts{gap:8px;margin:0 0 14px}
.px-hero3 .px-facts dt{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}
.px-hero3 .px-facts div{padding:6px 16px;border:1.5px solid rgba(255,255,255,.75);border-radius:999px;color:#fff}
.px-hero3 .px-facts .px-f-cls{background:#fff;border-color:#fff;color:#0b0b0e}
.px-hero3 .px-facts small{color:inherit;opacity:.72}
.px-hero3 .olys .oly.wc{color:#fff;border-color:rgba(255,255,255,.6)}
.px-hero3 .olys .oly.wc::before{background:#fff}
/* 欄の見出し:大きな英字(Teko)に日本語を添える */
.page h2.px-h{display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 14px;margin:36px 0 12px}
.px-h-en{font-family:var(--num);font-weight:600;font-size:34px;line-height:1;letter-spacing:.06em;color:var(--ink)}
.px-h-ja{font-size:14px;font-weight:700;color:var(--ink3)}
.px-tag{display:inline-block;margin-left:8px;padding:0 7px;border:1px solid var(--pink-line);border-radius:4px;font-size:12px;font-weight:700;line-height:20px;color:var(--pink);vertical-align:2px}
/* 最新の成績:中継の字幕のような帯 */
.px-lt-ev{margin:0 0 10px;font-size:16px;font-weight:700;line-height:1.5}
.px-lt-ev a{color:var(--ink)}
.px-lt-y{margin-right:10px;font-family:var(--num);font-weight:600;font-size:24px;line-height:1;color:var(--pink)}
.px-latest{list-style:none;margin:0;padding:0;display:grid;gap:8px;max-width:640px}
.px-latest li{display:grid;grid-template-columns:96px minmax(0,1fr);min-height:52px}
.px-lt-rk{display:flex;align-items:center;justify-content:center;font-size:18px;font-weight:900;letter-spacing:.04em}
.px-lt-rk.px-rk1{background:var(--pink-fill);color:#fff}
.px-lt-rk.px-rk3{border:2px solid var(--pink-fill);color:var(--pink)}
.px-lt-rk.px-rkn{background:var(--surface-2);color:var(--ink2)}
.px-lt-d{display:flex;align-items:center;padding:10px 16px;background:var(--surface-2);font-size:15px;font-weight:700;color:var(--ink)}
/* これまでの成績:年ごとの縦の年表 */
.px-tl{list-style:none;margin:16px 0 0;padding:0;max-width:760px}
.px-tl-g{display:grid;grid-template-columns:76px minmax(0,1fr);gap:0 18px}
.page .px-tl-y{margin:0;font-family:var(--num);font-weight:600;font-size:30px;line-height:1.1;color:var(--line-hi)}
.page .px-tl-g:first-child .px-tl-y{color:var(--pink)}
.px-tl-g ol{list-style:none;margin:0;padding:0 0 10px 22px;border-left:2px solid var(--line)}
.px-tl-i{position:relative;padding:4px 0 14px}
.px-tl-i::before{content:"";position:absolute;left:-30px;top:10px;width:14px;height:14px;box-sizing:border-box;border-radius:50%;background:var(--line-hi);border:3px solid var(--bg)}
.px-tl-i.px-rk1::before{background:var(--pink-fill)}
.px-tl-i.px-rk3::before{background:var(--bg);border:3px solid var(--pink-fill)}
.px-tl-n{display:block;font-size:15px;font-weight:700;line-height:1.5}
.px-tl-n a{color:var(--ink)}
.px-tl-d{display:block;margin-top:2px;font-size:14px;color:var(--ink2)}
.px-tl-d b{color:var(--ink)}
.px-tl-i.px-rk1 .px-tl-d b{color:var(--pink)}
.px-tl-i .vgos{margin-top:7px}
.px-lt-d{flex-wrap:wrap;gap:6px 14px}
.px-tl-src{margin-left:10px;font-size:13px;color:var(--ink3)}
@media(max-width:600px){
  .px-hero.px-hero3{padding:68px 20px 20px;border-radius:12px}
  .px-band{top:26px;height:92px;clip-path:polygon(0 30px,100% 0,100% 62px,0 92px)}
  .px-hero3 .px-k{font-size:17px}
  .px-h-en{font-size:30px}
  .px-latest li{grid-template-columns:80px minmax(0,1fr)}
  .px-tl-g{grid-template-columns:1fr}
  .page .px-tl-y{margin:0 0 6px}
}
"""


def prepare(root, data, ctx):
    """選手データを読み、動画と開催回に結びつけて ctx に入れる(日本語版・英語版の前に1回だけ)"""
    players, report = load(root)
    path = os.path.join(root, VIDEO_EXCLUDE_CSV)
    exclude = {(norm(r.get("選手ID")), norm(r.get("動画ID"))) for r in read_csv(path)} if os.path.exists(path) else set()
    report["video_excluded"] = len(exclude)
    report["video_links"] = attach_videos(players, data.get("videos", []), exclude) if players else 0
    winners = defaultdict(list)
    for p in players:
        for r in p["results"]:
            if r.get("開催回ID"):
                winners[r["開催回ID"]].append((p, r))
    ctx["players"], ctx["winners"] = players, winners
    ctx["event_results"] = load_event_results(root, players, report)
    # 国際大会(UWW)の動画を選手ごとに(/uww/ のページに出しているものと同じ。新しい順)
    import uww_page
    uww = defaultdict(list)
    for lst in uww_page.load(root, ctx).values():
        for v in lst:
            for q in v["players"]:
                uww[q["id"]].append(v)
    for lst in uww.values():
        lst.sort(key=lambda v: (v["p"], v["id"]), reverse=True)
    ctx["uww_by_player"] = uww
    report["uww_video_links"] = sum(len(x) for x in uww.values())
    ctx["events_by_id"] = {ev["id"]: ev for ev in data.get("events", [])}
    ctx["speed_by_player"] = speed_by_player(root, data, ctx)
    ctx["speed_rows"] = speed_rows(players, ctx)
    # 動画の題名を読んで、成績・優勝者の行と結びつける(#364。つなぐ条件は video_titles.py)
    import video_titles
    ctx["videos_by_class"], ctx["videos_by_result"], report["result_videos"] = video_titles.link(players, data.get("videos", []), exclude)
    ctx["uww_by_result"] = video_titles.link_uww(players, uww, exclude)
    report["result_videos"]["uww_rows"] = len(ctx["uww_by_result"])
    write_search_index(root, players)
    return report


def write_search_index(root, players):
    """トップページの検索欄で選手も探せるように、公開している選手の一覧を assets/players.json に書く。
    n=氏名 k=日本語版で名前の下に出す読み r=ローマ字 c=所属 ce=所属の英語名(無ければ空。英語版に日本語を出さないため)
    o=オリンピック代表 m=大会成績の件数(多い人から並べる)"""
    import json
    rows = []
    for p in sorted(players, key=lambda p: (-len(p["results"]), norm(p["roman"] or p["name"]))):
        rows.append({"id": p["id"], "n": p["name"], "k": p["kana"] or (p["roman"] if p["roman_ok"] else ""), "r": p["roman"],
                     "c": p["club"], "ce": i18n._names.get(p["club"], ""),
                     "o": 1 if any(r.get("大会名", "") in OLYMPICS for r in p["results"]) else 0, "m": len(p["results"])})
    os.makedirs(os.path.join(root, "assets"), exist_ok=True)
    with open(os.path.join(root, "assets", "players.json"), "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, separators=(",", ":"))


def build(root, data, ctx, bp):
    """選手ページを作って (path, doc, lastmod) のリストを返す(prepare のあとで呼ぶ)"""
    players = ctx.get("players") or []
    if not players:
        return [(*coming_soon_page(ctx, bp), data.get("as_of"))]
    if not i18n.en():
        import news
        ctx["news_by_player"] = news.by_player(root, ctx)
    import og_cards
    year = int((data.get("as_of") or "")[:4] or 0) or __import__("datetime").date.today().year
    cards = og_cards.Cards(root, year)
    # 英語版で、ローマ字が同じになる選手(例:小林冴祐と小林康介がどちらも Kosuke KOBAYASHI)。タイトルに所属を入れて見分ける
    by_name = Counter(pname(p) for p in players)
    ctx["same_name_players"] = {p["id"] for p in players if by_name[pname(p)] > 1} if i18n.en() else set()
    pages = [(*player_page(p, ctx, bp, cards.url(p, ctx, bp, sys.modules[__name__])), last_updated(p, ctx, data.get("as_of") or "") or None)
             for p in players]
    ctx.setdefault("og_cards", {})["en" if i18n.en() else "ja"] = cards.finish()
    pages.append((*index_page(players, ctx, bp), data.get("as_of")))
    remove_old_pages(root, players)
    return pages


def remove_old_pages(root, players):
    """公開をやめた選手(players.csv で消えた・「公開」がいいえ・未成年)の前のページを消す。
    消さないと、選手一覧からは消えても、前のアドレスでページが開けてしまう"""
    import shutil
    keep = {p["id"] for p in players}
    base = os.path.join(root, U("/players/").strip("/"))
    if not keep or not os.path.isdir(base):
        return
    for name in os.listdir(base):
        if ID_RE.match(name) and name.startswith("p-") and name not in keep and os.path.isdir(os.path.join(base, name)):
            shutil.rmtree(os.path.join(base, name), ignore_errors=True)
