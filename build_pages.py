"""
大会ページ・開催回ページ(静的HTML)と sitemap.xml / robots.txt を data.json から自動生成する。

- 大会ページ:   /events/<大会ID>/            (例: /events/tenno-cup/)
- 開催回ページ: /events/<大会ID>/<年>/       (例: /events/tenno-cup/2022/)
  同じ年に同じ大会が2回ある場合は /events/<大会ID>/<開始日>/ (例: 2023-07-17)
- 一度決めたURLは page_slugs.json に記録し、あとから変えない(共有されたリンクが切れないように)。
- 動画の元タイトル・URL・公開日時は加工せずに表示する。

使い方: python build_pages.py   (update_site.py の最後から自動で呼ばれる)
"""
import html
import json
import os
import re
import urllib.parse
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

import i18n
import site_frame
import site_js
import video_player
import video_titles
from i18n import L, U, N, T

SITE = "https://japanwrestlingchannel.com"
SITE_NAME = "レスリング配信アーカイブ"
SITE_NAME_EN = "Japan Wrestling Archive"
GA_ID = "G-KWLY01JCWV"
HERE = os.path.dirname(os.path.abspath(__file__))
JST = timezone(timedelta(hours=9))

KIND_ORDER = ["match", "interview", "announcement", "highlight", "other"]
_KIND = {"match": ("試合配信", "Match streams"), "interview": ("インタビュー", "Interviews"),
         "announcement": ("告知・抽選会", "Announcements & draws"), "highlight": ("ダイジェスト", "Highlights"),
         "other": ("その他", "Other")}
_STATUS = {"cancelled": ("中止", "Cancelled"), "postponed": ("延期", "Postponed"), "scheduled": ("開催予定", "Upcoming"), "live": ("開催中", "In progress"),
           "unverified": ("開催日は動画の公開日からの推定", "Date estimated from video publish dates")}
_LINK = {"manual": ("手動で確認済み", "Manually verified"), "livedate": ("配信日で照合", "Matched by stream date"),
         "candidate": ("確認待ち", "Pending review"), "series_only": ("開催回を確認中", "Edition unconfirmed"),
         "unmatched": ("大会を確認中", "Tournament unconfirmed")}
SCHEMA_STATUS = {"cancelled": "EventCancelled", "postponed": "EventPostponed"}


def _pick(table):
    return {k: L(*v) for k, v in table.items()}


def kind_label(k):
    return L(*_KIND[k])


def status_label():
    return _pick(_STATUS)


def link_label():
    return _pick(_LINK)


# 日本語版で使っていた名前(players.py などから参照される)
KIND_LABEL = {k: v[0] for k, v in _KIND.items()}
STATUS_LABEL = {k: v[0] for k, v in _STATUS.items()}
LINK_LABEL = {k: v[0] for k, v in _LINK.items()}


def site_name():
    return L(SITE_NAME, SITE_NAME_EN)


def e(s):
    return html.escape("" if s is None else str(s), quote=True)


def fmt_date(iso):
    if not iso:
        return L("日付未確認", "Date TBC")
    if i18n.en():
        return i18n.en_date(iso)
    y, m, d = iso[:10].split("-")
    return f"{int(y)}年{int(m)}月{int(d)}日"


# 都道府県(会場名の「千葉・」「茨城県水戸市・」から、SportsEvent の住所を作る。#299)
PREFS = ("北海道 青森 岩手 宮城 秋田 山形 福島 茨城 栃木 群馬 埼玉 千葉 東京 神奈川 新潟 富山 石川 福井 山梨 長野 岐阜 静岡 愛知 三重 "
         "滋賀 京都 大阪 兵庫 奈良 和歌山 鳥取 島根 岡山 広島 山口 徳島 香川 愛媛 高知 福岡 佐賀 長崎 熊本 大分 宮崎 鹿児島 沖縄").split()
# 英語版の住所に入れる都道府県名(英語のページに日本語の県名を入れない)
PREFS_EN = ("Hokkaido Aomori Iwate Miyagi Akita Yamagata Fukushima Ibaraki Tochigi Gunma Saitama Chiba Tokyo Kanagawa Niigata Toyama "
            "Ishikawa Fukui Yamanashi Nagano Gifu Shizuoka Aichi Mie Shiga Kyoto Osaka Hyogo Nara Wakayama Tottori Shimane Okayama "
            "Hiroshima Yamaguchi Tokushima Kagawa Ehime Kochi Fukuoka Saga Nagasaki Kumamoto Oita Miyazaki Kagoshima Okinawa").split()
# 海外の会場は「パリ(フランス)」の形。対応表にある国だけ ISO の国コードを入れる
COUNTRY_CODES = {"フランス": "FR", "セルビア": "RS", "ノルウェー": "NO", "アメリカ": "US", "ハンガリー": "HU", "トルコ": "TR",
                 "クロアチア": "HR", "カザフスタン": "KZ", "中国": "CN", "韓国": "KR", "モンゴル": "MN", "イタリア": "IT",
                 "スペイン": "ES", "ポーランド": "PL", "アルバニア": "AL", "キルギス": "KG", "ウズベキスタン": "UZ", "タイ": "TH",
                 "ヨルダン": "JO", "インド": "IN", "ブルガリア": "BG", "ルーマニア": "RO", "エジプト": "EG", "カナダ": "CA"}


def venue_address(venue, hall="", en=False):
    """会場名から schema.org の PostalAddress を作る。会場名に書いてあることだけを使う(分からなければ None)。
    英語版(en=True)は都道府県をローマ字にし、日本語の市の名前・地名は入れない(国コードは入れる)。
    例:「千葉・佐倉市民体育館」→ 千葉県 / 「茨城県水戸市・青柳公園水戸市民体育館」→ 茨城県・水戸市 / 「パリ(フランス)」→ パリ・FR"""
    venue = (venue or "").strip()
    addr = {}
    if "/" in venue or "/" in venue:
        venue = ""  # 会場が2つある回(「山口・…/東京・駒沢体育館」)は、片方の県だけ書くと間違いになるので住所を作らない
    m = re.match(r"^([^・()()]+?)(?:・|$)", venue)
    head_ = m.group(1) if m and "・" in venue else venue
    for p in PREFS:
        if head_.startswith(p):
            rest = head_[len(p):]
            rest = rest[1:] if rest[:1] in ("都", "道", "府", "県") else rest
            if rest and not re.fullmatch(r"[^\s]+?[市区町村]", rest):
                break  # 「大阪」「東京」のあとに市町村ではない文字が続く(会場名そのもの)ときは使わない
            addr["addressRegion"] = PREFS_EN[PREFS.index(p)] if en else p + ("" if p == "北海道" else "都" if p == "東京" else "府" if p in ("京都", "大阪") else "県")
            if rest and not en:
                addr["addressLocality"] = rest
            addr["addressCountry"] = "JP"
            break
    else:
        m = re.fullmatch(r"([^()()]+)[((]([^()()]+)[))]", venue)
        if m and m.group(2) in COUNTRY_CODES:
            addr = dict({} if en else {"addressLocality": m.group(1).strip()}, addressCountry=COUNTRY_CODES[m.group(2)])
    if hall:
        addr["streetAddress"] = hall
    return dict({"@type": "PostalAddress"}, **addr) if addr else None


def fmt_range(a, b):
    if not a:
        return L("日付未確認", "Date TBC")
    if not b or a == b:
        return fmt_date(a)
    if i18n.en():
        return i18n.en_range(a, b)
    pa, pb = a.split("-"), b.split("-")
    if pa[0] == pb[0]:
        tail = f"{int(pb[2])}日" if pa[1] == pb[1] else f"{int(pb[1])}月{int(pb[2])}日"
        return f"{fmt_date(a)}〜{tail}"
    return f"{fmt_date(a)}〜{fmt_date(b)}"


def year_label(y):
    return L(f"{y}年", str(y))


def year_span(yrs, empty=""):
    if not yrs:
        return empty
    a, b = min(yrs), max(yrs)
    if a == b:
        return year_label(a)
    return L(f"{a}〜{b}年", f"{a}–{b}")


def n_videos(n):
    return L(f"{n}本", i18n.plural(n, "video"))


def event_has_results(ev, ctx):
    """開催回ページに結果の欄(入賞者の欄 または 結果(速報)の欄)があるか"""
    import players
    return bool(players.winners_summary(ev, ctx)) or bool(ctx.get("event_results", {}).get(ev["id"]))


def n_shown(n, n_up):
    """表示用の本数。見られる動画の本数(n)と、配信前の枠(n_up)を分けて書く(#469)。
    例:「12本」「12本・配信予定4本」「配信予定4本」(見られる動画が0本で配信予定だけのとき)"""
    parts = ([n_videos(n)] if n or not n_up else []) + ([L(f"配信予定{n_up}本", f"{n_up} scheduled")] if n_up else [])
    return L("・", ", ").join(parts)


def jst_date(iso):
    if not iso:
        return ""
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(JST).strftime("%Y-%m-%d")


def dur(iso):
    m = re.fullmatch(r"P(?:\d+D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    if not m:
        return ""
    h, mi, se = (int(x or 0) for x in m.groups())
    if not (h or mi or se):
        return ""  # 配信前・配信中の動画は長さが P0D で届く。「0秒」とは出さない(#500)
    if i18n.en():
        if h:
            return f"{h} h {mi} min" if mi else f"{h} h"
        return f"{mi} min" if mi else f"{se} sec"
    if h:
        return f"{h}時間{mi}分" if mi else f"{h}時間"
    return f"{mi}分" if mi else f"{se}秒"


def stream_time(v):
    """配信前・配信中の動画の (日本時間の日付, 表示する文)。どちらでもない動画は ("", "")(#500)。
    配信中でも実際の開始時刻(as)が無ければ、予定の時刻(ss)を「開始予定」と書く。始まったと言い切らない"""
    if v.get("vs") not in ("upcoming", "live"):
        return "", ""
    started = v["vs"] == "live" and bool(v.get("as"))
    iso = v.get("as") if started else v.get("ss")
    if not iso:
        return "", (L("ライブ配信", "Live stream") if v["vs"] == "live" else L("配信予定", "Scheduled stream"))
    t = datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(JST)
    day, hm = t.strftime("%Y-%m-%d"), f"{t.hour}:{t.minute:02d}"
    if i18n.en():
        return day, f"{'Live stream started' if started else 'Scheduled to start'} {fmt_date(day).rsplit(',', 1)[0]}, {hm} JST"
    return day, f"{t.month}月{t.day}日 {hm} {'ライブ配信開始' if started else '配信開始予定'}"


def early_note(n_up):
    """配信予定の動画がある欄に1回だけ添える(2026年は、予定より早く始まった配信が多かった。#500)"""
    return f'<p class="hint">{L("配信は、予定の時刻より早く始まることがあります。", "Streams may start earlier than scheduled.")}</p>' if n_up else ""


def yt(vid):
    return f"https://www.youtube.com/watch?v={vid}"


# ---------------------------------------------------------------- URL(スラッグ)

def assign_slugs(data, slug_path):
    try:
        with open(slug_path, encoding="utf-8") as f:
            saved = json.load(f)
    except FileNotFoundError:
        saved = {}
    ev_slugs = dict(saved.get("events", {}))
    used = set(ev_slugs.values())
    per_year = defaultdict(list)
    for ev in data["events"]:
        per_year[(ev["series"], ev["year"])].append(ev)
    for ev in sorted(data["events"], key=lambda x: (x.get("start") or f"{x['year']}-99", x["id"])):
        if ev["id"] in ev_slugs or not page_worthy(ev):
            continue
        base = f"{ev['series']}/{ev['year']}"
        siblings = [x for x in per_year[(ev["series"], ev["year"])] if x["id"] != ev["id"]]
        if base in used or any(page_worthy(x) for x in siblings):
            base = f"{ev['series']}/{ev.get('start') or ev['id']}"
        slug, i = base, 2
        while slug in used:
            slug, i = f"{base}-{i}", i + 1
        ev_slugs[ev["id"]] = slug
        used.add(slug)
    with open(slug_path, "w", encoding="utf-8") as f:
        json.dump({"about": "開催回ページのURL対応表(自動生成)。一度決めたURLは変えないために記録しています。手で編集しないでください。",
                   "events": dict(sorted(ev_slugs.items()))}, f, ensure_ascii=False, indent=1)
    return ev_slugs


# これから開催される大会は、開始のこの日数前から開催回ページを作る(配信が始まる前に、検索やトップの NEXT から来た人の行き先を用意する)
UPCOMING_PAGE_DAYS = 30


def upcoming_soon(ev, today=None):
    """大会データ(master_events.json)で開催予定の回のうち、開始まで UPCOMING_PAGE_DAYS 日以内で、まだ終わっていない回"""
    if ev.get("derived") or ev.get("status") != "scheduled" or not re.match(r"\d{4}-\d{2}-\d{2}", ev.get("start") or ""):
        return False
    if today is None:
        import calendar_page
        today = calendar_page.today_jst()
    limit = (datetime.strptime(today, "%Y-%m-%d") + timedelta(days=UPCOMING_PAGE_DAYS)).strftime("%Y-%m-%d")
    return ev["start"][:10] <= limit and (ev.get("end") or ev["start"])[:10] >= today


def page_worthy(ev):
    # 配信動画がある開催回のほか、写真・アルバム(photos.json)や、結果・公式サイトのリンク(overrides.json の event_links)がある開催回もページを作る。
    # もうすぐ開催される回(upcoming_soon)も、配信の前にページを作る。一度作ったページは page_slugs.json に残るので、あとから消えない
    return ev.get("n", 0) > 0 or bool(ev.get("_photo_page")) or bool(ev.get("links")) or upcoming_soon(ev)


# ---------------------------------------------------------------- 共通パーツ

OG_DEFAULT = SITE + "/ogp.png?v=2"
OG_DEFAULT_EN = SITE + "/ogp-en.png?v=1"

def lang_switch(path):
    """ヘッダーの言語切り替え。押した言語を覚えて、次からは自動で移動しない"""
    if i18n.en():
        href, code, label, title = path, "ja", "日本語", "日本語版を表示"
    else:
        href, code, label, title = "/en" + path, "en", "English", "English version"
    return (f'<a class="lang" href="{e(href)}" hreflang="{code}" lang="{code}" title="{title}" '
            f'data-lang="{code}">{label}</a>')


def official_bar(lang_link=""):
    """ヘッダーの上の細い帯(公式サイトであることと、言語の切り替え)"""
    return (f'<div class="official"><div class="wrap">{site_frame.official_text(i18n.en())}'
            f'<span class="official-r">{TOP_SNS}{lang_link}</span></div></div>')


NAV = [("/", "大会を検索", "Search"), ("/news/", "ニュース", None), ("/players/", "選手", "Players"), ("/photos/", "写真", "Photos"), ("/events/calendar/", "カレンダー", "Calendar"), ("/technique/", "技術動画", "Technique"), ("/books/", "書籍", None), ("/uww/", "国際大会", "International")]


def nav_links(path):
    """上のメニュー。今いるページの項目に下線を引く(aria-current)"""
    cur = "/events/calendar/" if path.startswith("/events/calendar/") else next((p for p, _, _ in NAV[1:] if path.startswith(p)), "")
    here = ' aria-current="page"'
    # 英語名が None の項目(ニュース)は日本語版だけ
    return "".join(f'<a href="{U(p)}"{here if p == cur else ""}>{L(ja, en)}</a>' for p, ja, en in NAV if en or not i18n.en())


def header_search():
    """どのページにもある検索欄。送るとトップページ(大会の検索)に移り、入れた言葉で検索する"""
    label = L("大会名・選手名で検索", "Search tournaments & players")
    return (f'<form class="hsearch" id="hsearch" role="search" action="{U("/")}" method="get">'
            f'<label class="sr" for="hq">{label}</label><input id="hq" name="q" type="search" autocomplete="off" placeholder="{label}">'
            f'<button type="submit" aria-label="{L("検索", "Search")}"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5 21 21"/></svg></button></form>')


ORG_ID = SITE + "/#organization"
# 公式アカウント(YouTube・Instagram・X など)の URL。運営者が Issue #22 に書いたら、ここに足す
ORG_SAME_AS = ["https://www.instagram.com/japan_wrestlingchannel/"]
# 一番上の帯に出す Instagram のボタン
TOP_SNS = '<a class="ig" href="https://www.instagram.com/japan_wrestlingchannel/" target="_blank" rel="noopener me"><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><rect x="3" y="3" width="18" height="18" rx="5" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="12" cy="12" r="4" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="17.5" cy="6.5" r="1.3" fill="currentColor"/></svg>Instagram</a>'
# フッターに出す SNS(アイコンと名前)。増やすときは ORG_SAME_AS にも足す


def org_ld():
    """運営者(Organization)の構造化データ。どのページにも入れる(Issue #22)。
    Google や AI が「誰が運営している公式のサイトか」を知る材料になる"""
    o = {"@type": "Organization", "@id": ORG_ID, "name": "Japan Wrestling Channel", "url": SITE + "/",
         "logo": SITE + "/assets/logo.png",
         "contactPoint": {"@type": "ContactPoint", "contactType": "customer support", "url": SITE + U("/contact.html")}}
    if ORG_SAME_AS:
        o["sameAs"] = ORG_SAME_AS
    return o


def with_org(jsonld):
    """構造化データに運営者(Organization)を足す。すでに入っているページ(運営者情報)はそのまま"""
    if not isinstance(jsonld, dict):
        return jsonld
    if isinstance(jsonld.get("@graph"), list):
        graph = jsonld["@graph"]
        if any(isinstance(x, dict) and x.get("@id") == ORG_ID for x in graph):
            return jsonld
        return {**jsonld, "@graph": graph + [org_ld()]}
    rest = {k: v for k, v in jsonld.items() if k != "@context"}
    return {"@context": jsonld.get("@context", "https://schema.org"), "@graph": ([rest] if rest else []) + [org_ld()]}


def og_size(og_image):
    """og_cards.py で作った画像(1200×630)は大きさも書く(SNS が画像を読む前に枠を決められる)"""
    import og_cards
    if "/assets/og/" not in (og_image or ""):
        return ""
    return f'\n<meta property="og:image:width" content="{og_cards.W}">\n<meta property="og:image:height" content="{og_cards.H}">'


def head(title, desc, path, og_image, jsonld, css, alternates=True):
    """path は日本語版のパス(/events/…/)。英語版では /en を付けたURLにする"""
    url = SITE + U(path)
    og_image = og_image or L(OG_DEFAULT, OG_DEFAULT_EN)
    alt = (f'<link rel="alternate" hreflang="ja" href="{e(SITE + path)}">\n'
           f'<link rel="alternate" hreflang="en" href="{e(SITE + "/en" + path)}">\n'
           f'<link rel="alternate" hreflang="x-default" href="{e(SITE + path)}">\n') if alternates else ""
    return f"""<!DOCTYPE html>
<html lang="{L('ja', 'en')}">
<head>
<script async src="https://www.googletagmanager.com/gtag/js?id={GA_ID}"></script>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{e(url)}">
{alt}<meta property="og:type" content="website">
<meta property="og:site_name" content="{e(site_name())}">
<meta property="og:locale" content="{L('ja_JP', 'en_US')}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{e(url)}">
{f'<meta property="og:image" content="{e(og_image)}">' if og_image else ''}{og_size(og_image)}
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/favicon.ico?v=2" sizes="any">
<link rel="icon" href="/favicon.svg?v=2" type="image/svg+xml">
<link rel="apple-touch-icon" href="/apple-touch-icon.png?v=2">
<link rel="manifest" href="/site.webmanifest">
<meta name="theme-color" content="#08080a">
{site_js.script_tag(redirect=not i18n.en() and alternates)}
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<!-- フォントの CSS は表示を止めないように media="print" で読み、届いたら head.js が all にする(#293。読み込み後の見た目は同じ) -->
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+JP:wght@400;500;700;900&family=Teko:wght@500;600&display=swap" rel="stylesheet" media="print" data-font><noscript><link href="https://fonts.googleapis.com/css2?family=Noto+Sans+JP:wght@400;500;700;900&family=Teko:wght@500;600&display=swap" rel="stylesheet"></noscript>
{css}
<script type="application/ld+json">{json.dumps(with_org(jsonld), ensure_ascii=False)}</script>
{video_player.SCRIPT_TAG}
{site_js.SITE_TAG}
</head>
<body>
<a class="skip" href="#content">{L("本文へ移動", "Skip to main content")}</a>
{official_bar(lang_switch(path) if alternates else '')}
<header class="top"><div class="wrap"><div class="brand">
<a class="home" href="{U('/')}" aria-label="{e(site_name())}{L('(トップへ)', ' (home)')}"><img class="logo-img" src="/assets/logo.png" alt="JAPAN WRESTLING CHANNEL" width="145" height="54"><span class="logo-type"><span class="ac">ARCHIVE</span></span></a>
<button type="button" class="hs-btn" aria-controls="hsearch" aria-expanded="false" aria-label="{L('検索欄を開く', 'Open search')}"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5 21 21"/></svg></button>
<nav class="topnav" aria-label="{L('メニュー', 'Menu')}">{nav_links(path)}</nav>
{header_search()}
</div></div></header>
"""


def footer(as_of):
    """どのページにも共通のフッター。上の段(ロゴ・リンクの列)は site_frame.py、下の段はデータの注意書き"""
    if i18n.en():
        notes = ('<p>Videos play right on this site in the YouTube player. Video titles are shown as originally published, in Japanese.</p>\n'
                 '<p>Dates, venues and sources come from our tournament reference data. Videos not yet confirmed to belong to a specific edition are marked "Pending review". English names of tournaments and venues are our own translations.</p>\n'
                 f'<p>Data updated: {e(fmt_date(as_of))}</p>')
    else:
        notes = ('<p>動画はこのサイトの中(YouTube のプレーヤー)で再生できます。</p>\n'
                 '<p>開催日・会場・出典は照合用の大会データに基づきます。動画と開催回の対応が確定していないものは「確認待ち」として区別しています。</p>\n'
                 f'<p>データ更新:{e(fmt_date(as_of))}</p>')
    return f"""<footer class="site-foot"><div class="wrap">
{site_frame.foot_grid(i18n.en())}
<div class="foot-notes">
{notes}
</div>
</div></footer>
</body>
</html>
"""


def breadcrumb_html(items):
    lis = []
    for i, (name, path) in enumerate(items):
        last = i == len(items) - 1
        lis.append(f'<li><span aria-current="page">{e(name)}</span></li>' if last or not path
                   else f'<li><a href="{e(U(path))}">{e(name)}</a></li>')
    # 右端の「共有」ボタンは head.js が動かす(スマートフォンでは共有の画面を開き、パソコンではページのリンクをコピーする)
    share = ('<button type="button" class="share-btn" data-share><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 15V4M8 7.5 12 3.5l4 4M5 12v7h14v-7"/></svg>'
             f'<span aria-live="polite">{L("共有", "Share")}</span></button>')
    return f'<div class="crumbs-row"><nav class="crumbs" aria-label="{L("現在の位置", "Breadcrumb")}"><ol>{"".join(lis)}</ol></nav>{share}</div>'


def breadcrumb_ld(items):
    return {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, **({"item": SITE + U(p)} if p else {})}
        for i, (n, p) in enumerate(items)]}


def thumb(vid, w=320, h=180):
    return (f'<div class="thumb"><img src="https://i.ytimg.com/vi/{e(vid)}/mqdefault.jpg" alt="" width="{w}" height="{h}" '
            f'loading="lazy" decoding="async" referrerpolicy="no-referrer" data-thumb></div>')


def styles_text(st):
    return L("・".join(st), " / ".join(N(x) for x in st))


def video_row(v, show_basis=False):
    # 題名から階級と「決勝」「優勝インタビュー」などが読めた動画は、題名の上に短い札を出す(#364)
    tag = video_titles.label(v)
    tag_html = f'<p class="vk">{e(tag)}</p>' if tag else ""
    meta = []
    if v.get("ch"):
        meta.append(f'<span class="chlabel">{e(N(v["ch"]))}</span>')
    # 配信前・配信中の動画は、長さ(まだ無い)と公開日(配信の枠を作った日)の代わりに、開始の日時を出す(#500)
    s_day, s_text = stream_time(v)
    # 開催日(配信の日)は、公開日(配信前・配信中は開始の日)と同じ日なら出さない(同じ日付が2回並ばないように)
    if v.get("dh") and v["dh"] != (s_day if s_text else jst_date(v.get("p"))):
        meta.append(f'<span class="d">{e(fmt_date(v["dh"]))}</span>')
    if v.get("m"):
        meta.append(f'<span>{e(L(v["m"] + "マット", "Mat " + v["m"]))}</span>')
    if v.get("st") and not (tag and video_titles.read(v)["style"]):
        meta.append(f'<span>{e(styles_text(v["st"]))}</span>')
    if not s_text and dur(v.get("du")):
        meta.append(f'<span class="tabnum">{e(dur(v["du"]))}</span>')
    if s_text:
        meta.append(f'<span class="lk">{e(s_text)}</span>')
    else:
        meta.append(f'<span>{L("公開日", "Published")} {e(fmt_date(jst_date(v.get("p"))))}</span>')
    if v.get("vs") == "unavailable":
        meta.append(f'<span class="lk unmatched">{L("現在YouTubeで見られません", "Currently unavailable on YouTube")}</span>')
    ll = link_label()
    if v.get("l") in ll:
        meta.append(f'<span class="lk {e(v["l"])}">{e(ll[v["l"]])}</span>')
    basis = ""
    if show_basis and v.get("b"):
        tb = T(v["b"])
        basis = (f'<div class="basis">{L("根拠:", "Basis: ")}' + (f'{e(tb)} <span class="mt">auto-translated</span>' if tb
                 else f'<span{L("", " lang=" + chr(34) + "ja" + chr(34))}>{e(v["b"])}</span>') + '</div>')
    return (f'<li class="v"><a href="{e(yt(v["id"]))}" target="_blank" rel="noopener" tabindex="-1" aria-hidden="true">{thumb(v["id"])}</a>'
            f'<div>{tag_html}<div class="vt"><a href="{e(yt(v["id"]))}" target="_blank" rel="noopener"{L("", " lang=" + chr(34) + "ja" + chr(34))}>{e(v["t"])}</a></div>'
            f'{tr_line(v["t"])}<div class="vm">{"".join(meta)}</div>{basis}</div></li>')


def tr_line(ja):
    """英語版:元の日本語タイトルの下に機械翻訳を添える"""
    t = T(ja)
    return f'<div class="vtr" lang="en">{e(t)} <span class="mt">auto-translated</span></div>' if t else ""


def vgroup(title, sub, vids, show_basis=False, gid=""):
    if not vids:
        return ""
    return (f'<section class="vgroup"{f" id={chr(34)}{gid}{chr(34)}" if gid else ""}><h3>{e(title)}<small>{e(sub)}</small></h3>'
            f'<ul class="vlist">{"".join(video_row(v, show_basis) for v in vids)}</ul></section>')


def kind_counts(vids):
    c = defaultdict(int)
    for v in vids:
        c[v.get("k") or "other"] += 1
    return [(k, c[k]) for k in KIND_ORDER if c[k]]


def counts_text(vids):
    if i18n.en():
        return ", ".join(f"{kind_label(k)}: {n}" for k, n in kind_counts(vids))
    return "・".join(f"{KIND_LABEL[k]}{n}本" for k, n in kind_counts(vids))


def counts_links(vids, matches):
    """開催回ページの「収録」の行。区分ごとの本数を、下の動画の欄(vgroup の id)へのリンクにする。
    試合配信は、ページで最初に出る試合配信の欄へ(競技日を確認中の欄があればそこ)。欄が1つだけのときは空を返す(今までどおり文字だけ)"""
    first_day = min((v.get("dh") or "" for v in matches), default=None)
    ids = {"match": (f"d-{first_day}" if first_day else "d-x") if first_day is not None else ""}
    n_groups = len({v.get("dh") or "" for v in matches}) + sum(1 for k, _ in kind_counts(vids) if k != "match")
    if n_groups < 2:
        return ""
    parts = []
    for k, n in kind_counts(vids):
        text = f"{kind_label(k)}: {n}" if i18n.en() else f"{KIND_LABEL[k]}{n}本"
        gid = ids.get(k, k)
        parts.append(f'<a href="#{e(gid)}">{e(text)}</a>' if gid else e(text))
    return (", " if i18n.en() else "・").join(parts)


# ---------------------------------------------------------------- 開催回ページ

def photo_mark():
    t = L("写真あり", "Has photos")
    return f'<span class="pmark" role="img" aria-label="{t}" title="{t}">📷</span>'


def series_name(s):
    return N(s["name"])


def event_name(ev, s):
    # 英語版は開催回ごとの正式名ではなく、大会名の英語を使う
    return L(ev.get("official_name") or ev["name"], series_name(s))


# overrides.json の event_links の label の英語。ここにない label は en_names.csv の英語名を使う
LINK_LABELS_EN = {"大会公式サイト": "Official tournament website", "結果": "Results", "大会結果": "Results",
                  "結果(速報)": "Live results", "組み合わせ": "Brackets", "要項": "Entry guidelines"}
JWF_COMPETITION = re.compile(r"^https://www\.japan-wrestling\.jp/competition/\d{4}/\d+")


def video_ld(vids, limit=10):
    """開催回ページの動画を VideoObject として Google に伝える(検索結果に動画として出やすくする)。
    配信前・配信中のものは除き、試合配信を先にして最大 limit 本"""
    out = []
    for v in sorted(vids, key=lambda v: (v.get("k") != "match", v.get("dh") or "", v.get("m") or "")):
        if v.get("vs") in ("upcoming", "live", "unavailable") or not v.get("p"):
            continue
        o = {"@type": "VideoObject", "name": v.get("t") or "", "uploadDate": v["p"],
             "thumbnailUrl": f"https://i.ytimg.com/vi/{v['id']}/hqdefault.jpg",
             "contentUrl": f"https://www.youtube.com/watch?v={v['id']}", "embedUrl": f"https://www.youtube.com/embed/{v['id']}",
             "description": v.get("t") or ""}
        if v.get("du") and v["du"] not in ("P0D", "PT0S"):
            o["duration"] = v["du"]
        out.append(o)
        if len(out) >= limit:
            break
    return out


def view_status(ev):
    """ページに出す開催の状態。「開催予定」の大会は、開催期間に入ったら「開催中」と出す(毎日の自動更新で切り替わる)"""
    st = ev.get("status")
    if st == "scheduled" and ev.get("start") and not ev.get("derived"):
        import calendar_page
        today = calendar_page.today_jst()
        if ev["start"] <= today <= (ev.get("end") or ev["start"]):
            return "live"
    return st


def same_name_events(events, S):
    """今の言語で、同じ年に同じ名前になる開催回の ID(タイトルの重複を避けるため)"""
    groups = defaultdict(list)
    for ev in events:
        s = S.get(ev["series"], {"id": ev["series"], "name": ev["name"], "master": False})
        groups[(event_name(ev, s), ev["year"])].append(ev["id"])
    return {i for ids in groups.values() if len(ids) > 1 for i in ids}


def title_name(ev, s):
    """開催回ページの <title>・説明文の頭に置く大会名(#358)。
    日本語版は、まとめている大会(シリーズ)の名前(例:天皇杯全日本選手権)。「令和7年度」「第〇回」で始まる正式名より、
    検索で打たれる言葉に近いため。見出し(h1)と SportsEvent の name は今までどおり正式名(event_name)。
    シリーズとしてまとめていない地方大会など・英語版は event_name のまま。
    オリンピックの回は、検索で打たれる「パリ五輪」の形にする(都市は開催回の会場から取る。会場が無ければ今のまま。#432)"""
    city = olympic_city(ev, s)
    if not i18n.en() and city:
        return f"{city}五輪"
    if not i18n.en() and s.get("master"):
        return series_name(s)
    return event_name(ev, s)


def olympic_city(ev, s):
    """オリンピックの開催回の開催都市(会場「パリ(フランス)」の「(」より前。英語版は「Paris, France」の「,」より前)。
    オリンピック以外・会場が無い回・日付が推定の回は ""(#432)"""
    if s.get("id") != "x-olympics" or ev.get("derived"):
        return ""
    v = (ev.get("venue") or "").strip()
    # 会場が2つある回・区切りが読み取りにくい回(「/」「・」を含む)は都市名を付けない(venue_address と同じ考え方)
    if not v or re.search(r"[//・]", v):
        return ""
    if i18n.en():
        return N(v).split(",")[0].strip()
    return re.split(r"[((]", v, maxsplit=1)[0].strip()


def same_title_events(events, S):
    """今の言語で、同じ年に <title> の大会名(title_name)が同じになる開催回の ID(タイトルの重複を避けるため。#358)"""
    groups = defaultdict(list)
    for ev in events:
        s = S.get(ev["series"], {"id": ev["series"], "name": ev["name"], "master": False})
        groups[(title_name(ev, s), ev["year"])].append(ev["id"])
    return {i for ids in groups.values() if len(ids) > 1 for i in ids}


def jwf_link(ev, status):
    """日本レスリング協会の大会ページ(結果が載る)の (URL, 終わった回か)。開催回ページと llms-full.txt の両方で使う(#280)"""
    jwf = next((x["url"] for x in ev.get("sources") or [] if JWF_COMPETITION.match(x.get("url") or "")), "")
    if not jwf:
        return "", False
    import calendar_page
    return jwf, (ev.get("end") or ev.get("start") or "9999") < calendar_page.today_jst() and status != "cancelled"


def event_page(ev, ctx):
    S, slugs, by_event, cand_by_event = ctx["S"], ctx["slugs"], ctx["by_event"], ctx["cand"]
    s = S.get(ev["series"], {"id": ev["series"], "name": ev["name"], "master": False})
    path = f"/events/{slugs[ev['id']]}/"
    spath = f"/events/{s['id']}/"
    name = event_name(ev, s)
    vids = by_event.get(ev["id"], [])
    uniq = {v["id"]: v for v in vids}
    vids = list(uniq.values())
    matches = [v for v in vids if v.get("k") == "match"]
    first = (matches or vids or [None])[0]
    # 表示する本数は、いま見られる動画だけ(配信前の枠と見られなくなった動画は入れない。llms.txt の watchable_counts と同じ区別。#469)。
    # ページに並べる動画(vids)は今までどおり全部(配信前の枠には「配信予定」の札が付く)
    ok_vids = [v for v in vids if v.get("vs") not in ("upcoming", "unavailable")]
    n_ok, n_up = len(ok_vids), sum(1 for v in vids if v.get("vs") == "upcoming")
    counts = counts_text(ok_vids)
    status = view_status(ev)
    venue = N(ev.get("venue"))
    others = sorted({N(v["ch"]) for v in vids if v.get("ch")})
    # 配信動画がない開催回は、写真があれば写真へ、なければ結果・公式サイトのボタンへ案内する
    has_ph = path in ctx["photo_paths"]
    n_main = sum(1 for v in vids if not v.get("ch"))
    rng = fmt_range(ev.get("start"), ev.get("end")) if ev.get("start") else ""

    # 入賞者の欄(players.winners_html)がある回は、最初の段落でも人数と出典を知らせ、その欄へのリンクにする。
    # [[W]]…[[/W]] は、文字をエスケープしたあとで <a href="#winners"> に置き換える
    import players
    summ = players.winners_summary(ev, ctx)
    lead_parts = []
    if i18n.en():
        if status == "cancelled":
            lead_parts.append(f"The {ev['year']} {series_name(s)} is recorded as cancelled.")
        elif ev.get("start"):
            lead_parts.append(f"The {ev['year']} {name}: video publish dates {rng} (official dates not yet confirmed)." if ev.get("derived")
                              else f"The {ev['year']} {name} {'is scheduled for' if status == 'scheduled' else 'is being held on' if status == 'live' else 'was held on'} {rng}{(' at ' + venue) if venue else ''}.")
        else:
            lead_parts.append(f"The {ev['year']} {name}.")
        src = "Japan Wrestling Channel streams" if not others else "YouTube streams and videos"
        win = ""
        if summ:
            n_w, uww = summ
            win = (f"[[W]]results of {i18n.plural(n_w, 'Team Japan wrestler')} with player pages[[/W]] (official results of United World Wrestling)" if uww
                   else f"[[W]]{i18n.plural(n_w, 'medalist')} with player pages[[/W]] (Japan Wrestling Federation medalist list)")
        if n_ok:
            lead_parts.append(f" Includes {win + ' and ' if win else ''}{i18n.plural(n_ok, 'video')} from {src} ({counts}){', organized by day' if matches else ''}."
                              + (f" {i18n.plural(n_up, 'scheduled stream')} will be watchable here once they start." if n_up else ""))
        elif vids:
            lead_parts.append(f" Includes {win + ' and ' if win else ''}" + (f"{i18n.plural(n_up, 'scheduled stream')}; they will be watchable here once they start." if n_up
                              else f"{i18n.plural(len(vids), 'video')} that are currently unavailable on YouTube."))
        else:
            import special_page
            ns = special_page.no_stream(ev["id"], en=True)
            lead_parts.append((f" Includes {win}." if win else "") + (
                f" {ns} Use the buttons below for results and tournament information." if ns else
                " Streams will be added to this page once they are published. Use the buttons below for tournament information." if status == "scheduled" and not has_ph
                else " No videos for this edition yet. " + ("See the photos below." if has_ph else "Use the buttons below for results and tournament information.")))
        if others:
            lead_parts.append(f" Includes {n_main} Japan Wrestling Channel streams plus videos from {', '.join(others)}." if n_main
                              else f" All videos are published by {', '.join(others)}.")
    else:
        if status == "cancelled":
            lead_parts.append(f"{ev['year']}年の{s['name']}は中止の記録があります。")
        elif ev.get("start"):
            verb = "開催予定です" if status == "scheduled" else "開催中です" if status == "live" else "開催されました"
            lead_parts.append(f"{name}は、{rng}に{(ev['venue'] + 'で') if ev.get('venue') else ''}{verb}。"
                              if not ev.get("derived") else f"{name}の動画の配信日は{rng}です(公式の開催日は確認中)。")
        else:
            lead_parts.append(f"{name}({ev['year']}年)。")
        src = "Japan Wrestling Channel の配信" if not others else "YouTubeの配信・動画"
        win = ""
        if summ:
            n_w, uww = summ
            win = (f"[[W]]日本代表のうち選手ページがある{n_w}人の成績[[/W]](世界レスリング連合(UWW)の公式結果より)" if uww
                   else f"[[W]]入賞者のうち選手ページがある{n_w}人[[/W]](日本レスリング協会の入賞者一覧より)")
        if n_ok:
            lead_parts.append(f"{win + 'と、' if win else ''}{src}{n_ok}本({counts})を{'日程ごとに' if matches else ''}掲載しています。"
                              + (f"このほか、配信予定の枠が{n_up}本あります(配信が始まると、このページで見られます)。" if n_up else ""))
        elif vids:
            lead_parts.append(f"{win + 'と、' if win else ''}" + (f"配信予定の枠{n_up}本を掲載しています。配信が始まると、このページで見られます。" if n_up
                              else f"現在YouTubeで見られない動画{len(vids)}本を掲載しています。"))
        else:
            import special_page
            ns = special_page.no_stream(ev["id"])
            lead_parts.append((f"{win}を掲載しています。" if win else "") + (
                f"{ns}結果や大会の情報は、下のボタンから見られます。" if ns else
                "配信の動画が公開されたら、このページに載せます。大会の情報は、下のボタンから見られます。" if status == "scheduled" and not has_ph
                else "この開催回の配信動画はまだありません。" + ("下の「写真」から写真を見られます。" if has_ph else "結果や大会の情報は、下のボタンから見られます。")))
        if others:
            lead_parts.append(f"Japan Wrestling Channel の配信{n_main}本のほか、{'、'.join(others)}の動画を含みます。" if n_main
                              else f"いずれも{'、'.join(others)}が公開している動画です。")
    # 結果(速報)で全階級の優勝者がそろった回は、階級の数を最初の文のすぐ後ろに書く(説明文にも同じ中身を足す。#514)
    n_cls = players.full_result_classes(ev, ctx) if status == "held" else 0
    if n_cls:
        lead_parts.insert(1, L(f"{n_cls}階級の優勝者と入賞者を掲載しています。", f" Winners and medalists in {n_cls} weight classes are listed below."))
    lead = "".join(lead_parts).strip()

    # 同じ年に同じ名前の開催回がほかにもあるときは、タイトルと SportsEvent の名前に日付を入れて見分ける
    # (例:U15 と U23 の JOC カップ、年に2回ある東日本学生女子リーグ。説明文にはもともと日付がある)
    day = ""
    if ev["id"] in ctx.get("same_name", ()) and ev.get("start") and not ev.get("derived"):
        day = fmt_date(ev["start"])[5:] if not i18n.en() else fmt_date(ev["start"]).rsplit(",", 1)[0]
    yr = f"{ev['year']}" + (L(f"年({day})", f" ({day})") if day else L("年", ""))
    # <title>・説明文の頭の大会名と年(#358)。大会名が同じ年にほかの開催回とかぶるときは、日付を足して見分ける
    tname = title_name(ev, s)
    tday = day
    if not tday and ev["id"] in ctx.get("same_title", ()) and ev.get("start"):
        tday = fmt_date(ev["start"])[5:] if not i18n.en() else fmt_date(ev["start"]).rsplit(",", 1)[0]
    tyr = f"{ev['year']}" + (L(f"年({tday})", f" ({tday})") if tday else L("年", ""))
    # このページに結果の欄(入賞者の欄 または 結果(速報)の欄)がある年だけ、題名・説明文に「結果」と書く(#358)
    has_results = event_has_results(ev, ctx)
    # 結果の欄が UWW の公式結果の日本代表の成績だけの回(日本の選手の行が1件以上)は、題名に「日本代表の結果」と書く(#432)
    team_jp = bool(summ) and summ[0] > 0 and all(players.is_uww(r) for _, r in ctx.get("winners", {}).get(ev["id"], []))
    # 説明文の後ろの「いつ・どこで」。日付が推定(derived)の回は「開催」と書かず、本文と同じく動画の配信日を書く。
    # 文の終わりの「。」/「.」は1つだけにする(#300。前は推定の回が「…本。。」になっていた)
    if i18n.en():
        when = (f" Video publish dates: {rng} (official dates not yet confirmed)." if ev.get("derived") else
                f" Held {rng}" + (f" at {venue}." if venue else ".")) if ev.get("start") else (f" Venue: {venue}." if venue and not ev.get("derived") else "")
        # オリンピックの回は題名に開催都市を、日本代表の成績(UWW の公式結果)の欄がある回は「Team Japan results」を入れる(#432)
        city = olympic_city(ev, s)
        tn = f"{name} {yr}" + (f" ({city})" if city else "")
        jp = "Team Japan results, " if team_jp else ""
        title = f"{tn} – {jp}{i18n.plural(n_ok, 'video')} | {site_name()}"
        desc = f"{name} ({ev['year']}): {i18n.plural(n_ok, 'stream/video', 'streams/videos')}. {counts}." + (f" {i18n.plural(n_up, 'scheduled stream')}." if n_up else "") + when
        if not n_ok and n_up:
            # 見られる動画が0本で、配信前の枠だけの回(#469)
            title = f"{tn} – {jp}{i18n.plural(n_up, 'scheduled stream')} | {site_name()}"
            desc = f"{name} ({ev['year']}): {i18n.plural(n_up, 'scheduled stream')}." + when
        elif not n_ok:
            # 動画が無い回は、写真があれば「写真」、無ければ「結果」(結果の欄がある回)と書く。写真の無い回に「写真」と書かない(#416)
            what = "Photos" if has_ph else ("Results" if has_results else "Tournament info")
            title = f"{tn} – {'Team Japan results' if jp and not has_ph else what} | {site_name()}"
            desc = f"{name} ({ev['year']}): {what.lower()}." + when
        if summ:
            n_w, uww = summ
            n_c = players.champions_count(ev, ctx)
            adds = ([f" Team Japan results: {i18n.plural(n_w, 'wrestler')}."] if uww else
                    ([f" Lists {i18n.plural(n_w, 'medalist')} ({i18n.plural(n_c, 'champion')})."] if n_c else []) + [f" Lists {i18n.plural(n_w, 'medalist')}."])
            desc += next((a for a in adds if len(desc) + len(a) <= 200), "")
    else:
        jv = ev.get("venue") if not ev.get("derived") else ""
        when = (f"動画の配信日は{rng}(公式の開催日は確認中)。" if ev.get("derived") else
                f"{rng}開催" + (f"、会場は{jv}。" if jv else "。")) if ev.get("start") else (f"会場は{jv}。" if jv else "")
        # 題名は「大会名 西暦 配信・動画(本数)」の順(検索で打たれる言葉を前に。#358)。
        # 「レスリング」は題名の終わりのサイト名(レスリング配信アーカイブ)に入っているので重ねず、説明文の頭に入れる。
        # 結果の欄がある年だけ「結果」を入れる
        # 日本代表の成績(UWW の公式結果)の欄がある回は「日本代表の結果」と書く(検索で打たれる言葉。#432)
        jp = "日本代表の" if team_jp else ""
        res_t, res_d = (f"・{jp}結果", "の結果と") if has_results else ("", "の")
        title = f"{tname} {tyr} 配信・動画{res_t}({n_ok}本)|{SITE_NAME}"
        desc = f"{tname} {ev['year']}年のレスリング{res_d}配信・動画{n_ok}本。{counts}。" + (f"配信予定{n_up}本。" if n_up else "") + when
        if not n_ok and n_up:
            # 見られる動画が0本で、配信前の枠だけの回は「配信予定(N本)」と書く(「動画0本」とは書かない。#469)
            title = f"{tname} {tyr} 配信予定{res_t}({n_up}本)|{SITE_NAME}"
            desc = f"{tname} {ev['year']}年のレスリング{res_d}配信予定{n_up}本。" + when
        elif not n_ok:
            if has_ph:
                title = f"{tname} {tyr} 写真{res_t}|{SITE_NAME}"
                desc = f"{tname} {ev['year']}年のレスリング{res_d}写真。" + when
            else:
                title = f"{tname} {tyr} {jp + '結果' if has_results else '大会情報'}|{SITE_NAME}"
                desc = f"{tname} {ev['year']}年のレスリング{'の結果' if has_results else 'の大会情報'}。" + when
        # 入賞者の欄がある回は、説明文の終わりに人数を足す(日付・会場より後ろ。全体で120字ほどに収まるときだけ。#314)
        if summ:
            n_w, uww = summ
            n_c = players.champions_count(ev, ctx)
            adds = ([f"日本代表{n_w}人の成績を掲載。"] if uww else
                    ([f"入賞者{n_w}人(うち優勝者{n_c}人)を掲載。"] if n_c else []) + [f"入賞者{n_w}人を掲載。"])
            desc += next((a for a in adds if len(desc) + len(a) <= 120), "")
    if n_cls:
        add = L(f"{n_cls}階級の優勝者と入賞者を掲載。", f" Winners and medalists in {n_cls} weight classes.")
        if len(desc) + len(add) <= L(120, 200):
            desc += add
    dated = re.fullmatch(r"\d{4}-\d{2}-\d{2}.*", slugs[ev['id']].split('/')[-1])
    crumbs = [(L("トップ", "Home"), "/"), (L("大会一覧", "Tournaments"), "/events/"), (series_name(s), spath),
              (year_label(ev["year"]) + ((L("(", " (") + (fmt_date(ev['start'])[5:] if not i18n.en() else fmt_date(ev['start']).rsplit(',', 1)[0]) + ")") if dated else ""), None)]

    ld = [breadcrumb_ld(crumbs)]
    if not ev.get("derived") and ev.get("start"):
        # @id は「開催回ページの URL + #event」。大会(シリーズ)ページの subEvent から同じ @id で指せるようにする
        se = {"@type": "SportsEvent", "@id": SITE + U(path) + "#event",
              "name": f"{name} {ev['year']}" + (L(f"({day})", f" ({day})") if day else ""), "sport": "Wrestling", "url": SITE + U(path),
              "startDate": ev["start"], "endDate": ev.get("end") or ev["start"],
              "eventStatus": "https://schema.org/" + SCHEMA_STATUS.get(status, "EventScheduled")}
        # 説明文:ページの最初の段落と同じ文。入賞者の欄がある回は、掲載している優勝者(入賞者の欄と同じ範囲の人だけ)も続ける(#314)
        se["description"] = lead.replace("[[W]]", "").replace("[[/W]]", "")
        champs = players.champions_text(ev, ctx)
        if champs:
            se["description"] += L(f"掲載している優勝者:{champs}。", f" Champions listed here: {champs}.")
        # 結果(速報)がある回は、ページの結果の欄の要約と同じ文(大人の部・名前を出してよい人だけ。#359)
        rsents = players.result_sentences(ev, ctx)
        if rsents:
            se["description"] += L("結果(速報):", " Live results: ") + L("", " ").join(rsents.values())
        if venue:
            se["location"] = {"@type": "Place", "name": venue}
            # 住所:会場名の都道府県・市(英語版はローマ字の都道府県と国コードだけ)と、overrides の「会場」の文字
            # (例:「駒沢オリンピック公園総合運動場体育館 〒154-0013 世田谷区駒沢公園1-1」)。#299
            hall = (ev.get("organizers") or {}).get("会場", "") if not i18n.en() else ""
            addr = venue_address(ev.get("venue") or "", hall, en=i18n.en())
            if addr:
                se["location"]["address"] = addr
        org = (ev.get("organizers") or {}).get("主催", "")
        if org and not i18n.en():
            se["organizer"] = [{"@type": "Organization", "name": o.strip()} for o in re.split(r"[、,]", org) if o.strip()]
        if first:
            se["image"] = f"https://i.ytimg.com/vi/{first['id']}/hqdefault.jpg"
        ld.append(se)
    ld.extend(video_ld(vids))
    jsonld = {"@context": "https://schema.org", "@graph": ld}

    # SNS 用画像:動画がある回は最初の動画のサムネイル。動画がまだ無い回は、大会名・日程入りの画像(og_cards.py。#25)
    og = f"https://i.ytimg.com/vi/{first['id']}/hqdefault.jpg" if first else ""
    if not og and ctx.get("event_cards"):
        import og_cards
        import sys
        og = ctx["event_cards"].event_url(ev["id"], og_cards.event_spec(
            sys.modules[__name__], name, year_label(ev["year"]),
            (fmt_range(ev.get("start"), ev.get("end")) if ev.get("start") and not ev.get("derived") else ""),
            venue if not ev.get("derived") else "", status_label().get(status, "")), sys.modules[__name__])
    h = head(title, desc, path, og, jsonld, ctx["css"])
    # 特設ページがある回(日本語版だけ)は、作りはほかの回と同じまま、色だけ特設ページと同じ紺と金にする(2026-12-14 運営者の依頼)
    spt = None
    if not i18n.en():
        import special_page
        spt = special_page.event_theme(ev["id"], ctx)
    if spt:
        h += '<div class="sp-zone sp-theme"><main id="content" class="wrap page evsp">' + breadcrumb_html(crumbs)
    else:
        h += '<main id="content" class="wrap page">' + breadcrumb_html(crumbs)
    sl = status_label()
    badge = f'<span class="badge {e(status)}">{e(sl[status])}</span>' if status in sl else ""
    # ページの頭(#314):細い英字と大会(シリーズ)へのリンク → 大きい題 → 最初の段落 → 要点の箱 → ボタン → ページ内の移動
    h += ('<header class="ev-hero">'
          + f'<p class="ev-eyebrow"><span class="ev-en" aria-hidden="true">TOURNAMENT</span><a href="{U(spath)}">{e(series_name(s))}</a></p>')
    h += f'<h1>{e(name)} <span class="yr-h">{e(year_label(ev["year"]))}</span>{badge}</h1>'
    h += '<p class="lead">' + e(lead).replace("[[W]]", '<a href="#winners">').replace("[[/W]]", "</a>") + "</p>"

    # 要点の箱:開催日・会場・年度・収録など(値は前の表と同じ。<div> で1項目ずつ囲んでタイルにする)
    def key(dt, dd, cls=""):
        return f'<div class="ev-k{(" " + cls) if cls else ""}"><dt>{dt}</dt><dd>{dd}</dd></div>'
    h += '<dl class="ev-key">'
    if ev.get("sessions"):
        ss = sorted(ev["sessions"], key=lambda x: x.get("start_date", ""))
        h += key(L('日程', 'Schedule'), '<ul class="sessions">' + "".join(
            f"<li>{e(fmt_range(x.get('start_date'), x.get('end_date')))} {e(N(x.get('label', '')))}"
            f"{(L('(', ' (') + e(N(x['venue'])) + ')') if x.get('venue') else ''}</li>" for x in ss) + "</ul>", "full")
    else:
        when = L("配信日", "Stream dates") if ev.get("derived") else L("開催日", "Dates")
        import calendar_page
        cal = calendar_page.month_url(ev.get("start"))
        h += key(when, f"{e(fmt_range(ev.get('start'), ev.get('end')))}{L('(予定)', ' (scheduled)') if status == 'scheduled' else ''}"
                 + (f' <a class="calm" href="{e(cal)}">{L("この月のカレンダー", "See this month on the calendar")}</a>' if cal else ""), "w")
        if venue:
            h += key(L('会場', 'Venue'), e(venue), "w")
    if ev.get("fy_label"):
        h += key(L('年度', 'Fiscal year'), e(N(ev['fy_label'])))
    # 区分ごとの本数は見られる動画だけ。配信前の枠は「配信予定N本」を後ろに足す(#469)
    h += key(L('収録', 'Videos'), (counts_links(ok_vids, [v for v in ok_vids if v.get("k") == "match"]) or e(counts or ("" if n_up else L('配信動画なし', 'No videos yet'))))
             + (e(L("・" if counts else "", ", " if counts else "") + L(f"配信予定{n_up}本", f"{n_up} scheduled")) if n_up else ""))
    if ev.get("group"):
        sib = [x for x in ctx["all_events"] if x.get("group") == ev["group"] and x["id"] != ev["id"]]
        if sib:
            def sib_name(x):
                return N(S.get(x["series"], {}).get("name") or x["name"])
            h += key(L('同時開催', 'Held together with'), L("、", ", ").join(
                (f'<a href="{U("/events/" + slugs[x["id"]] + "/")}">{e(sib_name(x))}</a>' if x["id"] in slugs
                 else e(sib_name(x))) for x in sib), "full")
    h += "</dl>"
    # 大会の公式サイト・結果など(overrides.json の event_links)と、日本レスリング協会の大会ページ(結果が載る)
    links = [(x["url"], (LINK_LABELS_EN[x["label"]] if x["label"] in LINK_LABELS_EN else N(x["label"])) if i18n.en() else x["label"])
             for x in ev.get("links") or []]
    jwf, done = jwf_link(ev, status)
    if jwf and jwf not in {u for u, _ in links}:
        links.append((jwf, L("結果を見る(日本レスリング協会)", "Results (Japan Wrestling Federation)") if done
                      else L("大会情報(日本レスリング協会)", "Tournament info (Japan Wrestling Federation)")))
    if links:
        h += '<p class="elinks">' + "".join(
            f'<a class="elink{" primary" if ("結果" in t or "Results" in t or "results" in t) and i < len(ev.get("links") or []) else ""}" href="{e(u)}" target="_blank" rel="noopener">{e(t)} ↗</a>'
            for i, (u, t) in enumerate(links)) + "</p>"
    # 特設ページがある回は、特設ページへのリンク(特設ページは日本語版だけ。special_page.py)
    if not i18n.en():
        import special_page
        sp = special_page.for_event(ev["id"])
        if sp:
            bk = special_page.bracket_link(ev["id"], ctx.get("root"))
            h += (f'<p class="elinks"><a class="elink primary" href="{U(sp[0])}">{e(sp[1])}を見る →</a>'
                  + (f'<a class="elink" href="{U(bk)}">トーナメント(勝ち上がり)を見る →</a>' if bk else "") + "</p>")
    # これから開催される大会は「カレンダーに追加」
    import calendar_page
    if (ev.get("start") and not ev.get("derived") and status not in ("cancelled", "postponed")
            and (ev.get("end") or ev["start"]) >= calendar_page.today_jst()):
        gc, ic = calendar_page.add_to_calendar(ev["id"], f"{name} {year_label(ev['year'])}" if i18n.en() else name,
                                               ev["start"][:10], (ev.get("end") or ev["start"])[:10], venue or "", U(path), ctx)
        h += '<p class="elinks">' + calendar_page.add_buttons_html(gc, ic, e) + "</p>"

    # 先に下の欄を作っておく(ページ内の移動チップに、ある欄だけを出すため)
    import sys
    bp = sys.modules[__name__]
    champs_html = players.champions_html(ev, ctx, bp)
    results_html = players.event_results_html(ev, ctx, bp)
    # 開催前(予定・開催中)で、結果も入賞者の欄もまだ無い回は「前回の優勝者」(歴代優勝者の表がある大会だけ。#359)
    prev_html = ""
    if not champs_html and not results_html and status in ("scheduled", "live"):
        import champions
        prev_html = champions.previous_html(ev, ctx, bp)
    news_html = ""
    # この大会のニュース(news.json の event_id が一致する記事。ニュースは日本語だけ)
    if not i18n.en():
        import news
        news_html = news.event_section(ctx.get("news_by_event", {}).get(ev["id"]), e)
    gallery = ctx["gallery"](path, f"{name} {year_label(ev['year'])}")
    rel_html = related_html(ev, ctx)
    info_html = info_details(ev)

    # ページ内の移動(動画は本題なので、結果のすぐ後ろ・最初の画面に置く)
    jump = []
    if champs_html:
        jump.append(("#champions", L("日本代表の成績", "Team Japan results") if summ[1] else L("優勝者・入賞者", "Champions & medalists"), ""))
    if prev_html:
        jump.append(("#champions", L("前回の優勝者", "Previous champions"), ""))
    if results_html:
        jump.append(("#results", L("結果(速報)", "Results (live)"), ""))
    if vids:
        jump.append(("#videos", L("動画", "Videos"), n_shown(n_ok, n_up) if n_up else L(f"{n_ok}本", str(n_ok))))
    if gallery:
        jump.append(("#photos", L("写真", "Photos"), ""))
    if news_html:
        jump.append(("#ev-news", L("ニュース", "News"), ""))
    if rel_html:
        jump.append(("#related", L("関連する大会", "Related tournaments"), ""))
    if info_html:
        jump.append(("#sources", L("出典", "Sources"), ""))
    if len(jump) > 1:
        h += (f'<nav class="ev-jump" aria-label="{L("このページの内容", "On this page")}">' + "".join(
            f'<a href="{a}">{t}{(" <b>" + n + "</b>") if n else ""}</a>' for a, t, n in jump) + "</nav>")
    h += "</header>"

    # 掲載している優勝者と入賞者の欄(頭のすぐ下。#314)。開催前の回は前回の優勝者
    h += champs_html or prev_html
    # 結果(速報)の欄は、ニュース・動画より上(大会の当日〜翌日に結果を探して来た人が、すぐ見られるように。#359)
    if results_html:
        h += f'<div class="ev-anchor" id="results">{results_html}</div>'
    h += news_html

    # 開催年の年表(ほかの年へのリンク)
    h += year_rail(s, ev["id"], ctx)

    # 動画(試合配信は日付→マット順)
    by_day = defaultdict(list)
    for v in matches:
        by_day[v.get("dh") or ""].append(v)
    if vids:
        # 動画の欄の見出し(#340)。下の小見出し(h3)をまとめる h2。欄が1つだけのときは、すぐ下の小見出しに同じ本数が出るので、ここには本数を出さない
        n_groups = len(by_day) + sum(1 for k in KIND_ORDER[1:] if any((v.get("k") or "other") == k for v in vids))
        h += ('<div class="ev-anchor" id="videos"><h2 class="vh">' + L("配信動画", "Videos")
              + (f' <small>{n_shown(n_ok, n_up) if n_up else L(f"{n_ok}本", str(n_ok))}</small>' if n_groups > 1 else "") + '</h2>' + early_note(n_up))
        h += video_titles.class_index(vids, f"{name} {ev['year']}", bp)

    def class_last(lst):
        """階級の分からない動画(マットごとの配信など)を今までの順で先に、階級の分かる動画(決勝の1試合ずつなど)をスタイル・階級の順で後ろに"""
        return [v for v in lst if not video_titles.sortable(v)] + sorted((v for v in lst if video_titles.sortable(v)), key=video_titles.sort_key)
    for day in sorted(by_day):
        lst = class_last(sorted(by_day[day], key=lambda v: (v.get("m") or "~", v.get("p") or "")))
        sess = next((x for x in ev.get("sessions") or [] if x.get("start_date", "") <= day <= x.get("end_date", "")), None) if day else None
        h += vgroup(L(f"試合配信 {fmt_date(day)}", f"Match streams – {fmt_date(day)}") if day else L("試合配信(競技日を確認中)", "Match streams (day unconfirmed)"),
                    f"{(N(sess['label']) + L('、', ', ')) if sess else ''}{n_videos(len(lst))}", lst, gid=f"d-{day}" if day else "d-x")
    for k in KIND_ORDER[1:]:
        lst = class_last(sorted([v for v in vids if (v.get("k") or "other") == k], key=lambda v: v.get("p") or "", reverse=True))
        h += vgroup(kind_label(k), n_videos(len(lst)), lst, gid=k)
    if vids:
        h += "</div>"
    # オリンピック・世界選手権の回は、その年の国際大会の動画(UWW の公式 YouTube。/uww/senior/)への案内(#470)。
    # リンク先と本数は llms-full.txt と同じ uww_page.year_link(シニア・同じ年・大会名が完全一致)。動画が無い年は出さない。選手名は書かない
    h += uww_year_box(ev, s, ctx, has_vids=bool(vids))
    # 写真は動画の後ろ(多くの人は試合を見に来るので、スクロールせずに動画にたどり着けるように。動画が無い回は、ここが最初の欄になる)
    if gallery:
        h += f'<div class="ev-anchor" id="photos">{gallery}</div>'
    cands = [v for v in cand_by_event.get(ev["id"], []) if v["id"] not in uniq]
    if cands:
        h += ('<details class="more-box"><summary>' + L(f"この開催回の可能性がある動画(確認待ち {len(cands)}本)",
                                                        f"Videos that may belong to this edition (pending review: {len(cands)})") + '</summary>'
              '<p class="hint">' + L("大会名や年が曖昧なため、まだこの開催回と確定していない動画です。根拠を表示しています。",
                                     "The tournament name or year in these titles is ambiguous, so they are not yet confirmed for this edition. The basis is shown.") + '</p>'
              + vgroup(L("確認待ち", "Pending review"), n_videos(len(cands)), cands, show_basis=True) + '</details>')

    h += rel_html
    h += info_html
    h += f'<p class="tosearch-line"><a href="{U("/")}#s={e(s["id"])}&amp;e={e(ev["id"])}">{L("スタイルなどで絞り込む(検索ページで開く)", "Filter by style and more (open in search)")}</a></p>'
    h += "</main>" + ("</div>" if spt else "") + footer(ctx["as_of"])
    return path, h


RELATED_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}")
RELATED_DAYS = 10  # 「同じ時期の大会」は、開始日の前後この日数に始まった大会
RELATED_MAX = 5
# 回や大会名の整理がまだできていない大会(build_data.py の DERIVED_RULES)。「同じ時期の大会」に出さない
UNTIDY_SERIES = {"x-hyogo-junior", "x-hino-junior", "x-sakai-junior", "x-oshitate"}


def related_html(ev, ctx):
    """開催回ページの「同じ時期の大会」「同じ会場の大会」(Issue #25)。ほかの大会のページがあるものだけ、近い順に最大5つ"""
    slugs, S = ctx["slugs"], ctx["S"]
    start = ev.get("start") or ""
    if not RELATED_DATE.match(start):
        return ""
    day = datetime.strptime(start[:10], "%Y-%m-%d")

    def gap(x):
        return abs((datetime.strptime(x["start"][:10], "%Y-%m-%d") - day).days)
    # 回や大会名の整理がまだできていない大会(UNTIDY_SERIES)は出さない
    def tidy(x):
        return x.get("series") not in UNTIDY_SERIES
    others = [x for x in ctx["all_events"] if x["id"] != ev["id"] and x["id"] in slugs and x.get("series") != ev.get("series") and tidy(x)
              and RELATED_DATE.match(x.get("start") or "") and x.get("status") != "cancelled"]
    near = sorted((x for x in others if gap(x) <= RELATED_DAYS), key=lambda x: (gap(x), x["start"]))[:RELATED_MAX]
    venue = ev.get("venue") or ""
    same = sorted((x for x in others if venue and x.get("venue") == venue and x not in near), key=lambda x: (gap(x), x["start"]))[:RELATED_MAX]
    if not near and not same:
        return ""

    def items(lst):
        out = ""
        for x in lst:
            sx = S.get(x["series"], {"id": x["series"], "name": x["name"]})
            name = L(event_name(x, sx), f"{series_name(sx)} {year_label(x['year'])}")
            out += (f'<li><a href="{U("/events/" + slugs[x["id"]] + "/")}">{e(name)}</a>'
                    f'<small>{e(fmt_range(x.get("start"), x.get("end")))}</small></li>')
        return out
    h = f'<section class="related" id="related"><h2>{L("関連する大会", "Related tournaments")}</h2><div class="rel-grid">'
    if near:
        h += f'<div><h3>{L("同じ時期の大会", "Around the same time")}</h3><ul>{items(near)}</ul></div>'
    if same:
        h += f'<div><h3>{L("同じ会場の大会", "At the same venue")}</h3><p class="rel-v">{e(N(venue))}</p><ul>{items(same)}</ul></div>'
    return h + "</div></section>"


def source_label(src):
    t = src.get("type") or "出典"
    u = src.get("url", "")
    if "japan-wrestling.jp" in u and "報告書" not in t and "報告" not in t:
        t = "日本協会の大会ページ"
    return N(t) if t != "出典" else L("出典", "Source")


def source_url_text(url):
    """出典のリンクの横に出すアドレス。英語版はドメインだけにする(日本語のファイル名を英語版に出さないため。#74)"""
    if i18n.en():
        return urllib.parse.urlsplit(url).netloc or re.sub("^https?://", "", url)
    return re.sub("^https?://", "", url)


def info_details(ev):
    rows = []
    if ev.get("evidence"):
        rows.append(f"<dt>{L('記録の種類', 'Record type')}</dt><dd>{e(N(ev['evidence']))}{(L('(', ' (') + e(N(ev['jwf_relationship'])) + ')') if ev.get('jwf_relationship') else ''}</dd>")
    if ev.get("sources"):
        rows.append(f"<dt>{L('出典', 'Sources')}</dt><dd><ul class=\"sources\">" + "".join(
            f'<li><a href="{e(x["url"])}" target="_blank" rel="noopener">{e(source_label(x))}</a> <span class="url">{e(source_url_text(x["url"]))}</span></li>'
            for x in ev["sources"]) + "</ul></dd>")
    notes = list(ev.get("notes") or [])
    for x in ev.get("schedule_history") or []:
        if x.get("source_text"):
            notes.append("日程の経緯:" + x["source_text"])
    if notes:
        def note_html(n):
            # 英語版は機械翻訳を出し、元の日本語を小さく添える(訳が無ければ日本語だけ)
            if not i18n.en():
                return f"<p>{e(n)}</p>"
            body = n[len("日程の経緯:"):] if n.startswith("日程の経緯:") else n
            t = T(body)
            head_ = "Schedule history: " if body is not n else ""
            if t:
                return f'<p>{head_}{e(t)} <span class="mt">auto-translated</span></p><p class="orig" lang="ja">{e(n)}</p>'
            return f'<p lang="ja">{e(n)}</p>'
        rows.append(f"<dt>{L('メモ', 'Notes')}</dt><dd>" + "".join(note_html(n) for n in notes) + "</dd>")
    if ev.get("derived"):
        rows.append(f"<dt>{L('開催情報', 'Event details')}</dt><dd>" + L("公式の開催日・会場を確認中です。表示している日付は動画の配信日です。",
                    "Official dates and venue are being confirmed. The dates shown are the video stream dates.") + "</dd>")
    if not rows:
        return ""
    return f'<details class="more-box info" id="sources"><summary>{L("大会情報・出典を詳しく見る", "Event details and sources")}</summary><dl class="facts">' + "".join(rows) + "</dl></details>"


def uww_year_box(ev, s, ctx, has_vids=False):
    """開催回ページの「国際大会の動画」の案内(オリンピック・世界選手権の回だけ。#470)。無ければ空文字。
    has_vids:このページに配信動画の欄があるか(あるときだけ「上の配信動画とは別に数えています」と書く)"""
    names = {"x-olympics": ("オリンピック", "Olympic Games"), "x-world-championships": ("世界選手権", "World Championships")}
    if s.get("id") not in names:
        return ""
    import uww_page
    ja, en = names[s["id"]]
    got = uww_page.year_link(ctx.get("root") or ".", ctx, str(ev["year"]), ev=ja)
    if not got:
        return ""
    href, n = got
    text = L(f"{ev['year']}年 {ja}の動画(UWW){n}本", f"{ev['year']} {en} videos (UWW): {n}")
    return (f'<section class="section" id="uww-videos"><h2 class="vh">{L("国際大会の動画", "International videos")}</h2>'
            f'<p class="hint">{L("世界レスリング連合(UWW)の公式 YouTube にある、日本人選手が出ている動画です" + ("(上の配信動画とは別に数えています)。" if has_vids else "。"), "Videos featuring Japanese wrestlers from the official YouTube channel of United World Wrestling (UWW)" + (", counted separately from the videos above." if has_vids else "."))}</p>'
            f'<p class="elinks"><a class="elink" href="{e(href)}">{e(text)} →</a></p></section>')


def year_rail(s, current_id, ctx):
    evs = ctx["events_by_series"].get(s["id"], [])
    if len(evs) < 2:
        return ""
    same = defaultdict(int)
    for x in evs:
        same[x["year"]] += 1
    items = []
    for x in evs:
        # 本数は見られる動画だけ(#469)。見られる動画が0本で配信前の枠だけの回は「予定N」
        na, nu = x.get("n_avail", 0), x.get("n_up", 0)
        cls = "cancelled" if x.get("status") == "cancelled" else "scheduled" if x.get("status") == "scheduled" else "unverified" if x.get("derived") else ("" if na else "none")
        label = f"{x['year']}.{int(x['start'][5:7])}" if same[x["year"]] > 1 and x.get("start") else str(x["year"])
        n = L("中止", "Cancelled") if x.get("status") == "cancelled" else (L(f"予定{nu}", f"{nu} sched.") if not na and nu else L(f"{na}本", str(na)))
        inner = f'<span class="dot" aria-hidden="true"></span><span class="y">{label}</span><span class="n">{n}</span>'
        sr = L(f"{x['year']}年、{n if x.get('status') == 'cancelled' else n_shown(na, nu)}", f"{x['year']}, {n if x.get('status') == 'cancelled' else n_shown(na, nu)}")
        if x["id"] == current_id:
            items.append(f'<span class="yr {cls}" aria-current="page" aria-label="{e(sr)}{L("(表示中)", " (current)")}">{inner}</span>')
        elif x["id"] in ctx["slugs"]:
            items.append(f'<a class="yr {cls}" href="{U("/events/" + ctx["slugs"][x["id"]] + "/")}" aria-label="{e(sr)}">{inner}</a>')
        else:
            items.append(f'<span class="yr {cls} off" aria-label="{e(sr)}{L("(動画なし)", " (no videos)")}">{inner}</span>')
    return (f'<nav class="rail" aria-label="{L("開催年", "Years")}">{"".join(items)}</nav>')


# ---------------------------------------------------------------- 大会ページ

AUDIENCE = [("大学", "大学生", "university students"), ("高校", "高校生", "high school students"), ("中学", "中学生", "junior high school students"),
            ("少年少女", "小学生などの子ども", "children"), ("社会人", "社会人", "working adults"), ("マスターズ", "マスターズ(ベテラン)の選手", "masters (veteran) wrestlers"),
            ("年代別", "", "")]
MONTHS_EN = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def series_audience(s):
    """大会の対象(日本語, 英語)。大会データの区分が1つのときだけ。分からなければ None"""
    if s.get("scope") == "海外":
        return ("海外で開かれる国際大会", "International tournament held outside Japan")
    groups = s.get("groups") or []
    aud = next((a for g, *a in AUDIENCE if groups == [g]), None)
    if aud and groups == ["年代別"]:
        ages = sorted({u for c in s.get("categories") or [] for u in re.findall(r"U\d+", c)}, key=lambda u: -int(u[1:]))
        aud = (f"年代別({'・'.join(ages)})の選手", f"{', '.join(ages)} age-group wrestlers") if ages else None
    return tuple(aud) if aud else None


def series_month(evs):
    """例年の開催月(3回以上・6割以上が同じ月のときだけ)。分からなければ None"""
    months = [int(x["start"][5:7]) for x in evs if x.get("start") and not x.get("derived") and x.get("status") in ("held", "scheduled")]
    if len(months) >= 3:
        m, c = Counter(months).most_common(1)[0]
        if c / len(months) >= 0.6:
            return m
    return None


def series_about(s, evs, ctx):
    """大会ページの「大会について」(Issue #25)。大会データにあることだけを項目で出す:対象・例年の開催時期・主催。
    主催は、要項の「主催」が分かっているいちばん新しい開催回から取り、その回のページ(出典がある)へリンクする。
    英語版は主催を出さない(固有名の英語名が無いため。開催回の JSON-LD の organizer も日本語版だけ)"""
    if not s.get("master"):
        return ""
    rows = []
    aud = series_audience(s)
    if aud:
        rows.append((L("対象", "Who competes"), e(L(aud[0], aud[1][:1].upper() + aud[1][1:]))))
    m = series_month(evs)
    if m:
        rows.append((L("例年の開催時期", "Usually held"), e(L(f"{m}月ごろ", MONTHS_EN[m - 1]))))
    if not i18n.en():
        x = next((x for x in reversed(evs) if (x.get("organizers") or {}).get("主催")), None)
        if x:
            ref = f"{x['year']}年大会の要項より"
            if x["id"] in ctx["slugs"]:
                ref = f'<a href="{U("/events/" + ctx["slugs"][x["id"]] + "/")}">{e(ref)}</a>'
            rows.append(("主催", f'{e(x["organizers"]["主催"])} <span class="calm">({ref})</span>'))
    if not rows:
        return ""
    return (f'<section class="section about-series"><h2>{L("大会について", "About this tournament")}</h2><dl class="facts">'
            + "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in rows) + "</dl></section>")


def series_summary(s, evs, name):
    """大会ページの最初に置く1〜2文の要約(Google や AI が引用しやすい形)。
    大会データで確かめられることだけを書く:対象(大会の区分)と、例年の開催月(3回以上・6割以上が同じ月のときだけ)"""
    if not s.get("master"):
        return ""
    aud = series_audience(s)
    if not aud:
        return ""  # 区分が複数(例:一般・高校生)や対象外のときは書かない
    if s.get("scope") == "海外":
        first = L(f"{name}は、海外で開かれる国際大会です。", f"The {name} is an international tournament held outside Japan.")
    else:
        first = L(f"{name}は、{aud[0]}が出場する国内のレスリング大会です。", f"The {name} is a Japanese wrestling tournament for {aud[1]}.")
    m = series_month(evs)
    if m:
        first += L(f"例年{m}月ごろに開かれています。", f" It is usually held in {MONTHS_EN[m - 1]}.")
    return first


# 大会(シリーズ)ページの「最新の開催回」に、試合動画の絵を大きく出してよい区分。
# 高校生以下が出る大会(高校・中学・少年少女・年代別など)は、一人を大きく取り上げないように、絵を出さず年の数字の板にする
SERIES_COVER_GROUPS = {"一般", "大学", "社会人", "マスターズ"}


def sx_h2(ja, en, eye):
    """大会ページ・大会一覧の欄の見出し。日本語版は上に細い英字(Teko)を添える(英語版は見出しが英語なので添えない)"""
    eye_attr = "" if i18n.en() else f' data-en="{e(eye)}"'
    return f'<h2 class="sx-h"{eye_attr}>{e(L(ja, en))}</h2>'


def series_event_ld(x, s, ctx, series_id=None):
    """大会ページの構造化データに入れる、各回の SportsEvent。名前・URL・@id は開催回ページ(event_page)と同じにする。
    日付が推定の回・開催日が分からない回・ページが無い回は入れない(None)"""
    if x.get("derived") or not x.get("start") or x["id"] not in ctx["slugs"]:
        return None
    url = SITE + U(f"/events/{ctx['slugs'][x['id']]}/")
    day = ""
    if x["id"] in ctx.get("same_name", ()):
        day = fmt_date(x["start"])[5:] if not i18n.en() else fmt_date(x["start"]).rsplit(",", 1)[0]
    se = {"@type": "SportsEvent", "@id": url + "#event", "name": f"{event_name(x, s)} {x['year']}" + (L(f"({day})", f" ({day})") if day else ""),
          "sport": "Wrestling", "url": url, "startDate": x["start"], "endDate": x.get("end") or x["start"],
          "eventStatus": "https://schema.org/" + SCHEMA_STATUS.get(view_status(x), "EventScheduled")}
    venue = N(x.get("venue"))
    if venue:
        se["location"] = {"@type": "Place", "name": venue}
        addr = venue_address(x.get("venue") or "", "", en=i18n.en())
        if addr:
            se["location"]["address"] = addr
    if series_id:
        se["superEvent"] = {"@id": series_id}
    return se


def series_ld(s, evs, name, path, alias, ctx):
    """大会ページの構造化データ:大会そのもの(EventSeries)と、各回(SportsEvent)。大会データにあることだけを書く。
    EventSeries の startDate・endDate は、日付が分かっているいちばん古い回の初日・いちばん新しい回の最終日。location は各回の会場(新しい順に5つまで)"""
    url = SITE + U(path)
    sid = url + "#series"
    subs = [se for se in (series_event_ld(x, s, ctx, sid) for x in evs) if se]
    if not subs:
        return None
    ser = {"@type": "EventSeries", "@id": sid, "name": name, "url": url, "about": {"@type": "Thing", "name": L("レスリング", "Wrestling")},
           "startDate": min(se["startDate"] for se in subs), "endDate": max(se["endDate"] for se in subs)}
    names = ([s["name"]] if name != s["name"] else []) + alias
    if names:
        ser["alternateName"] = names
    places, seen = [], set()
    for se in sorted(subs, key=lambda se: se["startDate"], reverse=True):
        loc = se.get("location")
        if loc and loc["name"] not in seen:
            seen.add(loc["name"])
            places.append(loc)
    if places:
        ser["location"] = places[:5]
    if not i18n.en():
        org = next(((x.get("organizers") or {}).get("主催") for x in reversed(evs) if (x.get("organizers") or {}).get("主催")), "")
        if org:
            ser["organizer"] = [{"@type": "Organization", "name": o.strip()} for o in re.split(r"[、,]", org) if o.strip()]
    ser["subEvent"] = subs
    return ser


def up_sentence(ev, name):
    """配信予定の枠だけがある大会の「いつ・どこで」の1文(開催予定・開催中の回。無ければ空)"""
    if not ev or not ev.get("start"):
        return ""
    live, rng, venue = view_status(ev) == "live", fmt_range(ev["start"], ev.get("end")), ev.get("venue")
    if i18n.en():
        return f"{name} {'is being held' if live else 'is scheduled for'} {rng}" + (f" at {N(venue)}" if venue else "") + ". "
    return f"{name}は、{rng}{'に' + venue + 'で' if venue else 'に'}{'開催中' if live else '開催予定'}です。"


def series_page(s, ctx):
    """大会(シリーズ)ページ(#319)。頭(英字+大きい題+数字の帯)→ 最新の開催回を大きく → 入口のボタン → 年表 → 大会について → ニュース → 写真。
    選手の名前は出さない。出すのは大会データにあること(開催日・会場・本数)と、記事の見出しだけ"""
    path = f"/events/{s['id']}/"
    evs = ctx["events_by_series"].get(s["id"], [])
    # 本数と「動画がある回」は、いま見られる動画だけで数える(配信前の枠・見られなくなった動画は入れない。#469)
    with_v = [x for x in evs if x.get("n_avail")]
    years = [x["year"] for x in with_v]
    span = year_span(years)
    span_all = year_span([x["year"] for x in evs])
    loose = sorted(ctx["loose_by_series"].get(s["id"], []), key=lambda v: v.get("p") or "", reverse=True)
    total = s.get("n_avail", 0)
    name = series_name(s)
    slugs = ctx["slugs"]
    sl = status_label()
    import champions
    has_champ = s["id"] in ctx.get("champions", {})

    def cover_of(x):
        vs = ctx["by_event"].get(x["id"], [])
        return next((v for v in vs if v.get("k") == "match"), vs[0] if vs else None)

    def ev_url(x):
        return U("/events/" + slugs[x["id"]] + "/")

    def has_photo(x):
        return x["id"] in slugs and f'/events/{slugs[x["id"]]}/' in ctx["photo_paths"]

    first_v = None
    for x in reversed(with_v):
        first_v = cover_of(x)
        if first_v:
            break

    # いちばん新しい開催回(ページがある回のうち、開催済み・開催中のいちばん新しい回)と、これから開く回
    order = sorted(evs, key=lambda x: (x.get("start") or f"{x['year']}-00-00"))
    paged = [x for x in order if x["id"] in slugs]
    done = [x for x in paged if view_status(x) not in ("scheduled", "cancelled", "postponed")]
    feat = done[-1] if done else None
    nxt = next((x for x in order if view_status(x) == "scheduled"), None)
    # 動画(ページ)の無い回が、ページのある最新の回より新しく開かれているとき(少年少女・西日本学生リーグなど)。
    # その回を「最新の開催回」と言わず、実際の最新の開催を1行で添える。説明文の「最新は」も実際の最新に合わせる
    newest = next((x for x in reversed(order) if view_status(x) in ("held", "live")), None)
    newer = newest if (feat and newest and newest["id"] not in slugs
                       and (newest.get("start") or str(newest["year"])) > (feat.get("start") or str(feat["year"]))) else None
    last = newer or feat
    feat_dated = bool(last and last.get("start") and not last.get("derived"))

    alias = [a for a in (s.get("aliases") or []) if a != s["name"]]
    summary = series_summary(s, evs, name)
    # 見られる動画が0本の大会の文に使うもの:配信予定(これから・開催中の回)、写真、前に動画があったか
    n_up = s.get("n_up", 0)
    up_ev = next((x for x in order if x.get("n_up") and view_status(x) in ("scheduled", "live")), None) if n_up else None
    any_photo = f"/events/{s['id']}/" in ctx["photo_paths"] or any(has_photo(x) for x in evs)
    gone = not total and not n_up and bool(s.get("n"))  # 動画はあったが、いまは YouTube で見られない
    # title:大会名を先頭に、検索される言葉(レスリング・動画・歴代優勝者・日程)を続ける。
    # 「歴代優勝者」は /champions/ のページがある大会だけ、「日程」は公式の開催日が分かっている大会(master)だけに入れる
    if i18n.en():
        words = [w for w, ok in (("Videos", total), ("Champions", has_champ), ("Dates", s.get("master")),
                                 ("Scheduled Streams", not total and n_up), ("Photos", not total and any_photo)) if ok] or ["Tournament Info"]
        tail = (", ".join(words[:-1]) + " & " + words[-1]) if len(words) > 1 else "".join(words)
        title = f"{name} – {'' if 'wrestling' in name.lower() else 'Wrestling '}{tail} | {site_name()}"
        if total and s.get("master"):
            desc = (summary + " " if summary else "") + (
                f"Dates, venues and {i18n.plural(total, 'video')} for {i18n.plural(len(evs), 'edition')} of the {name} ({span_all}), organized by year.")
            if feat_dated:
                desc += f" Latest: {fmt_range(last.get('start'), last.get('end'))}" + (f", {N(last.get('venue'))}." if last.get("venue") else ".")
        elif total:
            desc = f"{i18n.plural(total, 'stream/video', 'streams/videos')} from the {name}, organized by year. {span + ', ' if span else ''}{i18n.plural(len(with_v), 'edition')}."
            if not s.get("master") and len(with_v) > 1:
                lv = max(with_v, key=lambda x: (x["year"], x.get("start") or ""))
                desc += f" Latest: the {lv['year']} edition ({i18n.plural(lv['n'], 'video')})."
        elif n_up:
            desc = (summary + " " if summary else "") + up_sentence(up_ev, name) + f"{i18n.plural(n_up, 'scheduled stream')}."
        else:
            desc = f"Editions{', photos' if any_photo else ''} and links for the {name}. " + ("No videos are currently available." if gone else "No videos yet.")
        if name != s["name"] and len(desc) < 150:
            desc += f" Japanese name: {s['name']}."
    else:
        words = [w for w, ok in (("動画", total), ("歴代優勝者", has_champ), ("日程", s.get("master")),
                                 ("配信予定", not total and n_up), ("写真", not total and any_photo)) if ok] or ["大会情報"]
        title = f"{s['name']}{' ' if 'レスリング' in s['name'] else '(レスリング)'}{'・'.join(words)}|{SITE_NAME}"
        if total and s.get("master"):
            desc = summary or f"{s['name']}{'' if 'レスリング' in s['name'] else '(レスリング)'}の開催日・会場と配信動画。"
            desc += f"{span_all}の{len(evs)}開催回と、配信動画{total}本を年ごとに掲載。"
            if feat_dated:
                desc += f"最新は{fmt_range(last.get('start'), last.get('end'))}" + (f"、{last['venue']}。" if last.get("venue") else "。")
        elif total:
            # マスター未収録の大会(動画から作った大会)。日付は推定なので入れず、区分・国内/海外・最新の回の年と本数を足す
            kind = "・".join(g for g in (s.get("groups") or []) if g not in ("未確認", "一般"))
            where = {"国内": "国内", "海外": "海外"}.get(s.get("scope") or "", "")
            desc = (f"{s['name']}{'' if 'レスリング' in s['name'] else '(レスリング)'}の配信動画{total}本を開催年ごとに掲載。"
                    f"{span + '、' if span else ''}{len(with_v)}開催回。")
            if kind or where:
                desc += f"{where}の" * bool(where) + f"{kind}の" * bool(kind) + "大会。"
            if len(with_v) > 1:
                lv = max(with_v, key=lambda x: (x["year"], x.get("start") or ""))
                desc += f"最新は{year_label(lv['year'])}の回(動画{lv['n_avail']}本)。"
        elif n_up:
            desc = summary + up_sentence(up_ev, s["name"] + ("" if "レスリング" in s["name"] else "(レスリング)")) + f"配信予定{n_up}本。"
        else:
            # 見られる動画がない大会(写真・アルバムや結果のリンクだけの開催回がある大会と、昔の動画が見られなくなった大会)
            desc = f"{s['name']}の開催年ごとの情報{'・写真' if any_photo else ''}。" + ("いま見られる動画はありません。" if gone else "配信動画はまだありません。")
        if alias and len(desc) < 100:
            desc += f"別名:{'、'.join(alias[:3])}。"
    crumbs = [(L("トップ", "Home"), "/"), (L("大会一覧", "Tournaments"), "/events/"), (name, None)]
    page_ld = {"@type": "CollectionPage", "name": L(f"{s['name']} 配信動画アーカイブ", f"{name} video archive"), "url": SITE + U(path),
               "hasPart": [{"@type": "WebPage", "name": f"{name} {year_label(x['year'])}", "url": SITE + U(f"/events/{slugs[x['id']]}/")}
                           for x in with_v if x["id"] in slugs]}
    graph = [breadcrumb_ld(crumbs), page_ld]
    ser_ld = series_ld(s, evs, name, path, alias, ctx)
    if ser_ld:
        page_ld["mainEntity"] = {"@id": ser_ld["@id"]}
        graph.append(ser_ld)
    jsonld = {"@context": "https://schema.org", "@graph": graph}

    h = head(title, desc, path, f"https://i.ytimg.com/vi/{first_v['id']}/hqdefault.jpg" if first_v else "", jsonld, ctx["css"])
    h += '<main id="content" class="wrap page sx">' + breadcrumb_html(crumbs)

    # ---- 頭:細い英字+大きい題+要約+数字の帯
    tags = "".join(f'<span class="tag">{e(N(g))}</span>' for g in s.get("groups") or [] if g != "未確認")
    if s.get("scope") == "海外":
        tags += f'<span class="tag">{L("海外", "Overseas")}</span>'
    h += f'<header class="sx-hero"><p class="sx-eye"><span class="sx-en">TOURNAMENT</span>{tags}</p><h1>{e(name)}</h1>'
    if i18n.en():
        lead = f"{i18n.plural(total, 'stream/video', 'streams/videos')} published on YouTube, organized by year." + (
            f" Videos are available for {i18n.plural(len(with_v), 'edition')} ({span})." if with_v else "")
        if not total:
            lead = ((up_sentence(up_ev, f"The {name}") + f"{i18n.plural(n_up, 'scheduled stream')}, watchable on this site once live.") if n_up else
                    ("No videos of this tournament are currently available." if gone else "No videos for this tournament yet.")
                    + (" Choose a year to see its details and photos." if any_photo else " Choose a year to see its details."))
        if not s.get("master"):
            lead += " Official dates and venues for this tournament are being confirmed."
    else:
        lead = f"YouTubeで公開されている配信・動画{total}本を開催年ごとに整理しています。" + (f"動画があるのは{span}の{len(with_v)}開催回です。" if with_v else "")
        if not total:
            lead = ((up_sentence(up_ev, name) + f"配信予定の枠が{n_up}本あります。配信が始まると、このサイトで見られます。") if n_up else
                    ("この大会には、いま見られる動画はありません。" if gone else "この大会の配信動画はまだありません。")
                    + ("開催年を選ぶと、大会の情報と写真を見られます。" if any_photo else "開催年を選ぶと、大会の情報を見られます。"))
        if not s.get("master"):
            lead += "この大会の公式の開催日・会場は確認中です。"
    if summary:
        lead = summary + L("", " ") + lead
    h += f'<p class="lead">{e(lead)}</p>'
    if i18n.en():
        if name != s["name"]:
            h += f'<p class="aliases">Japanese name: <span lang="ja">{e(s["name"])}</span></p>'
    elif alias:
        h += f'<p class="aliases">この名前でも探せます:{e("、".join(alias))}</p>'
    stats = []
    if total:
        stats.append((L("動画", "Videos"), f'<b class="num">{total}</b>{L("本", "")}'))
    if evs:
        ys = [x["year"] for x in evs]
        stats.append((L("掲載している開催回", "Editions listed"), f'<b class="num">{len(evs)}</b>{L("回", "")}'))
        stats.append((L("掲載している年", "Years listed"),
                      f'<b class="num">{min(ys)}</b>' + (f'<span class="sx-to">–</span><b class="num">{max(ys)}</b>' if min(ys) != max(ys) else "") + L("年", "")))
    month = series_month(evs) if s.get("master") else None
    if month:
        stats.append((L("例年の開催", "Usually held"), L(f'<b class="num">{month}</b>月ごろ', f'<b class="num">{MONTHS_EN[month - 1]}</b>')))
    if stats:
        h += '<dl class="sx-stats">' + "".join(f"<div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in stats) + "</dl>"
    h += "</header>"

    # ---- 最新の開催回を大きく
    def when_of(x):
        return fmt_range(x.get("start"), x.get("end")) if x.get("start") else L("日付未確認", "Date TBC")

    if feat or nxt:
        h += ('<section class="section sx-sec sx-latest">'
              + (sx_h2("動画のある最新の開催回", "Latest edition with videos", "LATEST") if newer else sx_h2("最新の開催回", "Latest edition", "LATEST")))
    if newer:
        # 日付が推定の回は日付を書かず年だけ。会場は大会データにあるときだけ
        nd = None if newer.get("derived") or not newer.get("start") else when_of(newer)
        nv = N(newer["venue"]) if newer.get("venue") else ""
        h += ('<p class="sx-newer">' + e(L(f"最新の開催は{nd or str(newer['year']) + '年'}{'(' + nv + ')' if nv else ''}です。この回の配信動画はありません。",
                                          f"The most recent edition was held {'on ' + nd if nd else 'in ' + str(newer['year'])}{' (' + nv + ')' if nv else ''}. "
                                          "There are no streamed videos of it.")) + '</p>')
    if feat:
        fs = view_status(feat)
        badge = f'<span class="badge {e(fs)}">{e(sl[fs])}</span>' if fs in ("live", "postponed", "cancelled") else ""
        cv = cover_of(feat) if set(s.get("groups") or []) <= SERIES_COVER_GROUPS and s.get("groups") else None
        # 最初の画面に出る1枚なので lazy にしない。絵が読めないとき・絵を出さない大会は、下に敷いた年の数字が見える
        img = (f'<img src="https://i.ytimg.com/vi/{e(cv["id"])}/hqdefault.jpg" alt="" width="480" height="270" decoding="async" '
               f'fetchpriority="high" referrerpolicy="no-referrer" data-thumb>') if cv else ""
        h += (f'<div class="sx-feat"><a class="sx-cover" href="{ev_url(feat)}" tabindex="-1" aria-hidden="true">'
              f'<span class="sx-cy">{feat["year"]}</span>{img}</a><div class="sx-fb">'
              f'<p class="sx-fy"><b class="num">{feat["year"]}</b>{L("年", "")}{badge}</p>'
              f'<h3>{e(name)} {e(year_label(feat["year"]))}</h3><dl class="facts">')
        if feat.get("derived"):
            h += f'<dt>{L("動画の配信日", "Video dates")}</dt><dd>{e(when_of(feat))} <span class="calm">({L("公式の開催日は確認中", "official dates not yet confirmed")})</span></dd>'
        else:
            h += f'<dt>{L("開催日", "Dates")}</dt><dd>{e(when_of(feat))}</dd>'
            if feat.get("venue"):
                h += f'<dt>{L("会場", "Venue")}</dt><dd>{e(N(feat.get("venue")))}</dd>'
        have = []
        if feat.get("n_avail") or feat.get("n_up"):
            have.append(L("動画 ", "") + n_shown(feat.get("n_avail", 0), feat.get("n_up", 0)))
        if has_photo(feat):
            have.append(L("写真", "Photos"))
        n_news = len(ctx.get("news_by_event", {}).get(feat["id"], [])) if not i18n.en() else 0
        if n_news:
            have.append(f"ニュース {n_news}本")
        if have:
            h += f'<dt>{L("このサイトにあるもの", "On this site")}</dt><dd>{e("・".join(have) if not i18n.en() else ", ".join(have))}</dd>'
        h += (f'</dl><p class="elinks"><a class="elink primary" href="{ev_url(feat)}">'
              f'{e(L(str(feat["year"]) + "年の大会を見る", "See the " + str(feat["year"]) + " edition"))}</a>')
        lastv = next((x for x in reversed(paged) if x.get("n_avail")), None)
        if lastv and lastv is not feat and not feat.get("n_avail"):
            h += (f'<a class="elink" href="{ev_url(lastv)}">'
                  f'{e(L(f"動画がある最新の回:{lastv["year"]}年({lastv["n_avail"]}本)", f"Latest with videos: {lastv["year"]} ({lastv["n_avail"]})"))}</a>')
        h += "</p></div></div>"
    if nxt:
        inner = (f'<span class="badge scheduled">{e(sl["scheduled"])}</span><b>{L("次の開催", "Next edition")}</b>'
                 f'<span>{e(when_of(nxt))}{e(L("・", ", ") + N(nxt.get("venue"))) if nxt.get("venue") else ""}</span>')
        if nxt["id"] in slugs:
            h += f'<a class="sx-next" href="{ev_url(nxt)}">{inner}<span class="sx-go">{L("くわしく見る", "Details")} →</span></a>'
        else:
            h += f'<p class="sx-next">{inner}</p>'
        # 次の開催に特設ページがあれば、そのリンク(日本語版だけ)
        if not i18n.en():
            import special_page
            sp = special_page.for_event(nxt["id"])
            if sp:
                h += f'<p class="elinks"><a class="elink primary" href="{U(sp[0])}">{e(sp[1])}を見る →</a></p>'
    if feat or nxt:
        import calendar_page
        h += calendar_page.series_feed_html(s, ctx, e) + "</section>"

    # ---- ほかの欄(年表・ニュース・写真)を先に作り、あるものだけ入口のボタンにする
    arts = []
    if not i18n.en():
        seen = set()
        for x in evs:
            for a in ctx.get("news_by_event", {}).get(x["id"], []):
                if a["slug"] not in seen:
                    seen.add(a["slug"])
                    arts.append(a)
        arts.sort(key=lambda a: a.get("date") or "", reverse=True)
    gallery = ctx["gallery"](path, name)
    photo_ev = next((x for x in reversed(paged) if has_photo(x)), None)

    doors = []
    if has_champ:
        doors.append(f'<a class="main" href="{U("/champions/" + s["id"] + "/")}">{e(L(s["name"] + "の歴代優勝者を見る", "Past champions of the " + name))}</a>')
    if s["id"] == "x-olympics":  # 1924年からのメダリスト(olympics_page.py。#361)
        import olympics_page
        doors.append(olympics_page.link_html(ctx, cls="main", short=True))
    if len(evs) > 1:
        doors.append(f'<a href="#sx-years">{L("開催年の一覧", "All years")}<b class="num">{len(evs)}</b></a>')
    if arts:
        doors.append(f'<a href="#sx-news">ニュース<b class="num">{len(arts)}</b></a>')
    if gallery:
        doors.append(f'<a href="#sx-photos">{L("写真", "Photos")}</a>')
    elif photo_ev:
        doors.append(f'<a href="{ev_url(photo_ev)}">{e(L(f"写真({photo_ev["year"]}年)", f"Photos ({photo_ev["year"]})"))}</a>')
    doors.append(f'<a href="{U("/")}#s={e(s["id"])}">{L("スタイルなどで絞り込む", "Filter by style")}</a>')
    h += f'<nav class="sx-doors" aria-label="{L("この大会のページ内の入口", "Shortcuts for this tournament")}">{"".join(doors)}</nav>'

    # ---- 年表(すべての開催回。新しい順)
    h += (f'<section class="section sx-sec" id="sx-years">'
          f'{sx_h2(f"{s["name"]}の開催年({len(evs)}回)", f"{name}: all years ({len(evs)})", "HISTORY")}<ol class="sx-tl">')
    for x in reversed(order):
        xs = view_status(x)
        badge = f'<span class="badge {e(xs)}">{e(sl[xs])}</span>' if xs in sl else ""
        na, nu = x.get("n_avail", 0), x.get("n_up", 0)
        cnt = (L("<b class=num>" + str(na) + "</b>本", "<b class=num>" + str(na) + "</b> " + ("video" if na == 1 else "videos"))
               if na else L(f"配信予定<b class=num>{nu}</b>本", f"<b class=num>{nu}</b> scheduled") if nu else L("動画なし", "No videos"))
        if has_photo(x):
            badge += photo_mark()
        body = (f'<span class="oy">{x["year"]}</span><span class="ob"><span class="od">{e(when_of(x))}{badge}</span>'
                f'<span class="ov">{e(N(x.get("venue")) or "")}</span></span><span class="on">{cnt}</span>')
        if x["id"] in slugs:
            h += f'<li><a href="{ev_url(x)}">{body}</a></li>'
        else:
            h += f'<li class="off"><div>{body}</div></li>'
    h += "</ol></section>"

    h += series_about(s, evs, ctx)

    if arts:
        h += f'<section class="section sx-sec" id="sx-news">{sx_h2(f"{s["name"]}のニュース", "", "NEWS")}<ul class="sx-nl">'
        for a in arts[:8]:
            d = (a.get("date") or "")[:10]
            h += (f'<li><a href="{U("/news/" + a["slug"] + "/")}"><time datetime="{e(d)}">{e(d.replace("-", "."))}</time>'
                  f'<span>{e(a["title"])}</span></a></li>')
        h += f'</ul><p class="elinks"><a class="elink" href="{U("/news/")}">ニュースの一覧へ</a></p></section>'

    if gallery:
        h += f'<div id="sx-photos" class="sx-anchor">{gallery}</div>'
    if loose:
        h += vgroup(L("開催回を確認中の動画", "Videos with unconfirmed edition"),
                    L(f"この大会の動画ですが、どの年の開催回か特定できていません({len(loose)}本)",
                      f"Videos from this tournament whose year is not yet identified ({len(loose)})"), loose, show_basis=True)
    h += "</main>" + footer(ctx["as_of"])
    return path, h


# ---------------------------------------------------------------- 技術動画

def norm_kw(t):
    import unicodedata
    t = unicodedata.normalize("NFKC", str(t or "")).lower()
    t = "".join(chr(ord(c) + 0x60) if "\u3041" <= c <= "\u3096" else c for c in t)
    return re.sub(r"\s+", "", t)


def load_json(root, name, default):
    try:
        with open(os.path.join(root, name), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def classify_tech(tech, root):
    """技術動画ページに載せる動画(区分付き)と、どこにも載らない動画を分ける。
    大会と判定された動画は大会ページ側(update_site.py で照合)に出るので、ここでは除く。"""
    from channel_sort import Sorter
    sorter = Sorter(root)
    shown, unclassified, to_tournament = [], [], 0
    for ch in tech.get("channels", []):
        for v in ch.get("videos", []):
            if v.get("unavailable"):
                continue
            use, cat, basis = sorter.judge(v["id"], v.get("t", ""))
            item = dict(v, _ch=ch["name"], _chslug=ch["slug"], cat=cat, cat_basis=basis)
            if use == "technique":
                shown.append(item)
            elif use == "tournament":
                to_tournament += 1
            elif use == "other":
                unclassified.append(item)
    shown.sort(key=lambda v: v.get("p") or "", reverse=True)
    unclassified.sort(key=lambda v: v.get("p") or "", reverse=True)
    return shown, unclassified, to_tournament


def tech_video_row(v, cat_names, show_channel=True):
    meta = []
    if v.get("cat"):
        meta.append(f'<a class="catlink" href="{U("/technique/" + v["cat"] + "/")}">{e(N(cat_names.get(v["cat"], "")))}</a>')
    if show_channel:
        meta.append(f'<a class="ch" href="{U("/technique/" + v["_chslug"] + "/")}">{e(N(v["_ch"]))}</a>')
    if dur(v.get("du")):
        meta.append(f'<span class="tabnum">{e(dur(v["du"]))}</span>')
    meta.append(f'<span>{L("公開日", "Published")} {e(fmt_date(jst_date(v.get("p"))))}</span>')
    return (f'<li class="v"><a href="{e(yt(v["id"]))}" target="_blank" rel="noopener" tabindex="-1" aria-hidden="true">{thumb(v["id"])}</a>'
            f'<div><div class="vt"><a href="{e(yt(v["id"]))}" target="_blank" rel="noopener"{L("", " lang=" + chr(34) + "ja" + chr(34))}>{e(v["t"])}</a></div>'
            f'{tr_line(v["t"])}<div class="vm">{"".join(meta)}</div></div></li>')


def tech_list(title, sub, vids, cat_names, show_channel=True, gid="", per=0):
    """per を付けると、per 本ずつのページに分けて、下にページ送りを出す(assets/site.js の section[data-per])"""
    if not vids:
        return ""
    pager = ""
    if per and len(vids) > per:
        rng = L(f"{{a}}〜{{b}}本目/{len(vids)}本", f"{{a}}–{{b}} of {len(vids)}")
        pager = (f' data-per="{per}" data-label="{L("動画のページ", "Video pages")}" data-prev="{L("前のページ", "Previous page")}"'
                 f' data-next="{L("次のページ", "Next page")}" data-range="{e(rng)}"')
    return (f'<section class="vgroup"{f" id={chr(34)}{gid}{chr(34)}" if gid else ""}{pager}><h2 class="vh">{e(title)}<small>{e(sub)}</small></h2>'
            f'<ul class="vlist">{"".join(tech_video_row(v, cat_names, show_channel) for v in vids)}</ul></section>')


def cat_nav(cats, counts, current=None, base="/technique/"):
    items = [f'<a href="{U("/technique/")}"{" aria-current=" + chr(34) + "page" + chr(34) if current is None and base == "/technique/" else ""}>{L("すべて", "All")}<b>{sum(counts.values())}</b></a>']
    for c in cats:
        n = counts.get(c["slug"], 0)
        if not n:
            continue
        cur = ' aria-current="page"' if current == c["slug"] else ""
        items.append(f'<a href="{U("/technique/" + c["slug"] + "/")}"{cur}>{e(N(c["name"]))}<b>{n}</b></a>')
    return f'<nav class="catnav" aria-label="{L("区分", "Categories")}">{"".join(items)}</nav>'


def tech_ld(name, path, lead, vids):
    """技術動画のページの CollectionPage(#346)。description はページに見えている説明の文、
    dateModified は sitemap.xml の lastmod と同じ元(載せている動画の公開日のいちばん新しい日)。動画が0本なら dateModified は出さない"""
    cp = {"@type": "CollectionPage", "name": name, "url": SITE + U(path), "inLanguage": L("ja", "en")}
    if lead:
        cp["description"] = lead
    mod = max((jst_date(v.get("p")) for v in vids if v.get("p")), default="")
    if mod:
        cp["dateModified"] = mod
    cp["publisher"] = {"@id": ORG_ID}
    return cp


def tech_pages(tech, cats, shown, ctx):
    cat_names = {c["slug"]: c["name"] for c in cats}
    counts = defaultdict(int)
    for v in shown:
        counts[v["cat"]] += 1
    channels = tech.get("channels", [])
    pages = []
    home, tech_t = L("トップ", "Home"), L("技術動画", "Technique videos")

    # 技術動画トップ
    path = "/technique/"
    crumbs = [(home, "/"), (tech_t, None)]
    title = L(f"レスリングの技術動画({len(shown)}本)|{SITE_NAME}", f"{tech_t} | {site_name()}")
    cat_list = [N(c["name"]) for c in cats if counts.get(c["slug"])]
    desc = L("レスリングクラブが公開している技術・トレーニング動画を、" + "・".join(cat_list) + f"などの区分で探せます。{len(shown)}本掲載。",
             f"Wrestling technique and training videos published by clubs, organized by category ({', '.join(cat_list)}). {i18n.plural(len(shown), 'video')}.")
    lead = L(f"レスリングクラブが公開している、技術やトレーニング方法を紹介する動画です。区分を選ぶと、その技術の動画だけを見られます。現在{len(shown)}本を掲載しています。",
             f"Videos from wrestling clubs that teach techniques and training methods. Choose a category to see only those videos. {i18n.plural(len(shown), 'video')} listed. Titles are in Japanese.")
    jsonld = {"@context": "https://schema.org", "@graph": [breadcrumb_ld(crumbs), {
        **tech_ld(tech_t, path, lead, shown),
        "hasPart": [{"@type": "WebPage", "name": N(c["name"]), "url": SITE + U(f"/technique/{c['slug']}/")} for c in cats if counts.get(c["slug"])]}]}
    h = head(title, desc, path, f"https://i.ytimg.com/vi/{shown[0]['id']}/hqdefault.jpg" if shown else "", jsonld, ctx["css"])
    h += '<main id="content" class="wrap page">' + breadcrumb_html(crumbs) + f"<h1>{e(tech_t)}</h1>"
    h += '<p class="lead">' + e(lead) + '</p>'
    h += cat_nav(cats, counts)
    h += '<ul class="catcards">' + "".join(
        f'<li><a href="{U("/technique/" + c["slug"] + "/")}"><span class="cn">{e(N(c["name"]))}</span><span class="cd">{e(N(c.get("description", "")))}</span>'
        f'<span class="cc"><b class="num">{counts[c["slug"]]}</b>{L("本", " videos")}</span></a></li>'
        for c in cats if counts.get(c["slug"])) + "</ul>"
    # 全部の動画を新しい順に。30本ずつのページに分ける(前は新着30本だけで、残りを見る方法がなかった)
    h += tech_list(L("すべての動画", "All videos"), L(f"公開日の新しい順・{len(shown)}本", f"Newest first · {i18n.plural(len(shown), 'video')}"), shown, cat_names, gid="new", per=30)
    if channels:
        h += f'<section class="section"><h2>{L("チャンネル", "Channels")}</h2><ul class="chlist">' + "".join(
            f'<li><a href="{U("/technique/" + c["slug"] + "/")}"><span class="cn">{e(N(c["name"]))}</span>'
            f'<span class="cm">{e(N(c.get("note", "")))}<b class="num">{sum(1 for v in shown if v["_chslug"] == c["slug"])}</b>{L("本", " videos")}</span></a></li>'
            for c in channels) + "</ul></section>"
    h += "</main>" + footer(ctx["as_of"])
    pages.append((path, h, shown))

    # 区分ごとのページ
    for c in cats:
        vids = [v for v in shown if v["cat"] == c["slug"]]
        if not vids:
            continue
        path = f"/technique/{c['slug']}/"
        cn, cd = N(c["name"]), N(c.get("description", ""))
        crumbs = [(home, "/"), (tech_t, "/technique/"), (cn, None)]
        # 題名・見出しは「レスリングの〇〇」から始める(「レスリング タックル」のように検索されるため)。説明文に動画を出しているクラブ名を足す
        h1_t = L(f"レスリングの{cn}", cn)
        clubs = [N(ch["name"]) for ch in channels if any(v["_chslug"] == ch["slug"] for v in vids)]
        title = L(f"レスリングの{cn} 技術・練習動画({len(vids)}本)|{SITE_NAME}", f"{cn} – Wrestling Technique Videos ({len(vids)}) | {site_name()}")
        desc = L(f"レスリングの{cn}の技術・練習動画{len(vids)}本。{cd}。" + (f"{'・'.join(clubs)}が公開している動画を、公開日の新しい順に並べています。" if clubs else ""),
                 f"{i18n.plural(len(vids), 'wrestling technique video')}: {cn}. {cd}." + (f" Published by {', '.join(clubs)}, newest first." if clubs else ""))
        lead = L(f"{cd}。レスリングクラブが公開している動画{len(vids)}本を、公開日の新しい順に並べています。",
                 f"{cd}. {i18n.plural(len(vids), 'video')} published by wrestling clubs, newest first.")
        jsonld = {"@context": "https://schema.org", "@graph": [breadcrumb_ld(crumbs),
                  tech_ld(L(f"レスリングの{cn}の技術動画", f"{cn} wrestling technique videos"), path, lead, vids)]}
        h = head(title, desc, path, f"https://i.ytimg.com/vi/{vids[0]['id']}/hqdefault.jpg", jsonld, ctx["css"])
        h += '<main id="content" class="wrap page">' + breadcrumb_html(crumbs) + f"<h1>{e(h1_t)}</h1>"
        h += '<p class="lead">' + e(lead) + '</p>'
        h += cat_nav(cats, counts, current=c["slug"])
        h += tech_list(cn, n_videos(len(vids)), vids, cat_names, gid="list")
        h += "</main>" + footer(ctx["as_of"])
        pages.append((path, h, vids))

    # チャンネルごとのページ(区分ごとに見出しを分ける)
    for ch in channels:
        vids = [v for v in shown if v["_chslug"] == ch["slug"]]
        path = f"/technique/{ch['slug']}/"
        chn, note = N(ch["name"]), N(ch.get("note", ""))
        crumbs = [(home, "/"), (tech_t, "/technique/"), (chn, None)]
        title = L(f"{chn} 技術動画一覧({len(vids)}本)|{SITE_NAME}", f"{chn} – Technique Videos ({len(vids)}) | {site_name()}")
        desc = L(f"{chn}が公開している技術・トレーニング動画{len(vids)}本を区分ごとに掲載。" + (f"{note}。" if note else ""),
                 f"{i18n.plural(len(vids), 'technique and training video')} published by {chn}, by category." + (f" {note}." if note else ""))
        lead = L(f"{note}。技術・トレーニング動画{len(vids)}本を区分ごとに並べています。",
                 f"{note}. {i18n.plural(len(vids), 'technique and training video')}, by category.") if note else ""
        jsonld = {"@context": "https://schema.org", "@graph": [breadcrumb_ld(crumbs),
                  tech_ld(L(f"{chn}の技術動画", f"{chn} technique videos"), path, lead, vids)]}
        h = head(title, desc, path, f"https://i.ytimg.com/vi/{vids[0]['id']}/hqdefault.jpg" if vids else "", jsonld, ctx["css"])
        h += '<main id="content" class="wrap page">' + breadcrumb_html(crumbs) + f"<h1>{e(chn)}</h1>"
        if lead:
            h += '<p class="lead">' + e(lead) + '</p>'
        ch_counts = defaultdict(int)
        for v in vids:
            ch_counts[v["cat"]] += 1
        jump = [f'<a href="#{e(c["slug"])}">{e(N(c["name"]))}<b>{ch_counts[c["slug"]]}</b></a>' for c in cats if ch_counts.get(c["slug"])]
        if jump:
            h += f'<nav class="catnav" aria-label="{L("このページ内の区分", "Categories on this page")}">{"".join(jump)}</nav>'
        for c in cats:
            lst = [v for v in vids if v["cat"] == c["slug"]]
            h += tech_list(N(c["name"]), n_videos(len(lst)), lst, cat_names, show_channel=False, gid=c["slug"])
        if not vids:
            h += f'<p class="empty">{L("このチャンネルの動画はまだ区分けされていません。", "Videos from this channel have not been categorized yet.")}</p>'
        h += "</main>" + footer(ctx["as_of"])
        pages.append((path, h, vids))

    slugs_seen = [p for p, _, _ in pages]
    assert len(slugs_seen) == len(set(slugs_seen)), "技術動画の区分とチャンネルのURLが重なっています(tech_categories.json と tech_channels.json の slug を確認してください)"
    return [(p, h, max((jst_date(v.get("p")) for v in vs), default=ctx["as_of"])) for p, h, vs in pages]


# ---------------------------------------------------------------- 大会一覧・404

# 大会一覧で、大会を分ける種別の順。大会データの groups のうち、この順でいちばん先に出てくるものの欄に入れる
INDEX_GROUPS = [("一般", "OPEN"), ("大学", "UNIVERSITY"), ("社会人", "WORKING ADULTS"), ("高校", "HIGH SCHOOL"), ("中学", "JUNIOR HIGH"),
                ("少年少女", "KIDS"), ("年代別", "AGE GROUP"), ("女子", "WOMEN"), ("マスターズ", "MASTERS"), ("ビーチ", "BEACH")]


def index_page(ctx, series_list):
    """大会一覧(/events/)。#319 で作り替え:頭(英字+大きい題+数字の帯)→ 種別の入口 → 最近開催された大会(絵つき)→ 種別ごとの一覧(全大会)。
    高校生以下が出る大会は、大会ページと同じく試合の絵を出さず、年の数字の板にする"""
    path = "/events/"
    crumbs = [(L("トップ", "Home"), "/"), (L("大会一覧", "Tournaments"), None)]
    # 本数は、いま見られる動画だけ(#469)
    total = sum(x.get("n_avail", 0) for x in series_list)
    n_ed = sum(len([v for v in ctx["events_by_series"].get(x["id"], []) if v.get("n_avail")]) for x in series_list)
    title = L(f"レスリング大会一覧({len(series_list)}大会・動画{total}本)|{SITE_NAME}",
              f"Japanese Wrestling Tournaments ({len(series_list)}, {total} videos) | {site_name()}")
    desc = L(f"日本のレスリング大会{len(series_list)}大会の一覧。天皇杯・明治杯・インカレ・インターハイから少年少女の大会まで、種別ごとに開催日・会場と配信動画{total}本を探せます。",
             f"{len(series_list)} Japanese wrestling tournaments, from the Emperor's Cup, Meiji Cup, Inter-College and Inter-High to kids' events. "
             f"Browse dates, venues and {total} videos by category.")

    # いま見られる動画がある大会の数(一覧には、配信前の大会・動画が見られなくなった大会も載せる)
    n_watch = watchable_series(series_list)
    import calendar_page
    today = calendar_page.today_jst()

    def started(v):
        return (v.get("start") or f"{v['year']}-00-00")[:10] <= today

    def cat_of(x):
        gs = x.get("groups") or []
        return next((g for g, _ in INDEX_GROUPS if g in gs), "その他")

    cats = {}
    for x in series_list:
        cats.setdefault(cat_of(x), []).append(x)
    order = [(g, en) for g, en in INDEX_GROUPS if g in cats] + ([("その他", "OTHER")] if "その他" in cats else [])

    def cat_id(g):
        return "g-" + str([c for c, _ in INDEX_GROUPS + [("その他", "")]].index(g) + 1)

    def count_html(na, nu):
        """本数。見られる動画と配信予定を分けて書く。どちらも無ければ「いま見られる動画なし」"""
        parts = ([f'<b class="num">{na}</b>{L("本", " video" if na == 1 else " videos")}'] if na else []) + (
            [L(f'配信予定<b class="num">{nu}</b>本', f'<b class="num">{nu}</b> scheduled')] if nu else [])
        return L("・", ", ").join(parts) or L("いま見られる動画なし", "No videos available")

    def info(x, only=None):
        evs = [v for v in ctx["events_by_series"].get(x["id"], []) if v.get("n") and (only is None or only(v))]
        span = year_span([v["year"] for v in evs], L("開催年を確認中", "Years TBC"))
        has_photo = f'/events/{x["id"]}/' in ctx["photo_paths"] or any(
            f'/events/{ctx["slugs"][v["id"]]}/' in ctx["photo_paths"] for v in ctx["events_by_series"].get(x["id"], []) if v["id"] in ctx["slugs"])
        return evs, span, has_photo

    items = [{"@type": "ListItem", "position": i + 1, "url": SITE + U(f"/events/{x['id']}/"), "name": N(x["name"])} for i, x in enumerate(series_list)]
    jsonld = {"@context": "https://schema.org", "@graph": [breadcrumb_ld(crumbs), {
        "@type": "CollectionPage", "name": L("レスリング大会一覧", "Japanese wrestling tournaments"), "url": SITE + U(path),
        "mainEntity": {"@type": "ItemList", "name": L("大会一覧", "Tournaments"), "numberOfItems": len(items), "itemListElement": items}}]}
    h = head(title, desc, path, "", jsonld, ctx["css"])
    h += '<main id="content" class="wrap page sx">' + breadcrumb_html(crumbs)

    # これから開催される回(ページがあるもの。近い順)
    listed = {x["id"] for x in series_list}
    soon = sorted((v for v in ctx["events_by_id"].values() if v["series"] in listed and v["id"] in ctx["slugs"] and view_status(v) == "scheduled" and not started(v)),
                  key=lambda v: v["start"])[:8]

    # ---- 頭
    h += (f'<header class="sx-hero"><p class="sx-eye"><span class="sx-en">TOURNAMENTS</span></p>'
          f'<h1>{L("レスリング大会一覧", "Wrestling Tournaments in Japan")}</h1>')
    h += '<p class="lead">' + e(L(f"{len(series_list)}大会の一覧です。いま動画を見られるのは{n_watch}大会です。上は{'これから開催される大会と' if soon else ''}最近開催された大会、下は種別(一般・大学・高校・少年少女など)ごとの一覧です。大会を選ぶと、開催年ごとの日程・会場・動画を見られます。",
                                  f"{len(series_list)} tournaments, {n_watch} of them with videos you can watch now. {'Upcoming and recently' if soon else 'Recently'} held tournaments come first, then every tournament by category. "
                                  f"Pick one to see dates, venues and videos for each year.")) + "</p>"
    stats = [(L("大会", "Tournaments"), f'<b class="num">{len(series_list)}</b>{L("大会", "")}'),
             (L("動画のある開催回", "Editions with videos"), f'<b class="num">{n_ed}</b>{L("回", "")}'),
             (L("大会ページの動画", "Videos on tournament pages"), f'<b class="num">{total}</b>{L("本", "")}')]
    h += '<dl class="sx-stats">' + "".join(f"<div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in stats) + "</dl>"
    h += f'<p class="hint">{L("📷 のついた大会は、写真も見られます。", "Tournaments marked 📷 also have photos.")}</p></header>'

    # ---- 種別の入口
    doors = [f'<a href="#ix-recent">{L("最近の大会", "Recent")}</a>']
    for g, _ in order:
        doors.append(f'<a href="#{cat_id(g)}">{e(N(g) if g != "その他" else L("その他", "Other"))}<b class="num">{len(cats[g])}</b></a>')
    doors.append(f'<a href="{U("/events/calendar/")}">{L("大会カレンダー", "Calendar")}</a>')
    h += f'<nav class="sx-doors" aria-label="{L("種別から探す", "Browse by category")}">{"".join(doors)}</nav>'

    # ---- これから開催される大会(あるときだけ)
    if soon:
        h += f'<section class="section sx-sec" id="ix-soon">{sx_h2("これから開催される大会", "Upcoming", "UPCOMING")}<ul class="egrid">'
        for v in soon:
            x = ctx["S"][v["series"]]
            tags = "".join(f'<span class="tag">{e(N(g))}</span>' for g in x.get("groups") or [] if g != "未確認")
            cnt = f'<span>{count_html(v.get("n_avail", 0), v.get("n_up", 0))}</span>' if v.get("n_avail") or v.get("n_up") else ""
            h += (f'<li><a class="tile" href="{U("/events/" + ctx["slugs"][v["id"]] + "/")}"><div class="thumb ix-plate"><span class="num">{v["year"]}</span></div>'
                  f'<span class="tt">{e(N(x["name"]))}</span><span class="tm"><span>{e(fmt_range(v["start"], v.get("end")))}</span>{cnt}{tags}</span></a></li>')
        h += "</ul></section>"

    # ---- 最近開催された大会(絵つき。新しい順に8つ)。始まった回だけで並べる(まだ始まっていない回は上の欄に出す)
    def held(v):
        return started(v) and (v.get("n_avail") or v.get("n_up"))

    def last_held(x):
        return max(((v.get("start") or "") for v in ctx["events_by_series"].get(x["id"], []) if held(v)), default="")
    recent = sorted((x for x in series_list if any(held(v) for v in ctx["events_by_series"].get(x["id"], []))), key=last_held, reverse=True)
    h += f'<section class="section sx-sec" id="ix-recent">{sx_h2("最近開催された大会", "Recently held", "RECENT")}<ul class="egrid">'
    for x in recent[:8]:
        evs, span, has_photo = info(x, held)
        tags = "".join(f'<span class="tag">{e(N(g))}</span>' for g in x.get("groups") or [] if g != "未確認")
        latest = max(evs, key=lambda v: v.get("start") or f"{v['year']}-00-00") if evs else None
        cover = ""
        if set(x.get("groups") or []) <= SERIES_COVER_GROUPS and x.get("groups"):
            for ev in sorted(evs, key=lambda v: v.get("start") or "", reverse=True):
                vs = ctx["by_event"].get(ev["id"], [])
                m = next((v for v in vs if v.get("k") == "match"), vs[0] if vs else None)
                if m:
                    cover = m["id"]
                    break
        if cover:
            th = thumb(cover)
        else:
            th = f'<div class="thumb ix-plate"><span class="num">{latest["year"] if latest else ""}</span></div>'
        if has_photo:
            th = th[:-len("</div>")] + photo_mark() + "</div>"
        h += (f'<li><a class="tile" href="{U("/events/" + x["id"] + "/")}">{th}<span class="tt">{e(N(x["name"]))}</span>'
              f'<span class="tm"><span>{count_html(x.get("n_avail", 0), sum(v.get("n_up", 0) for v in evs))}</span><span>{e(span)}</span>{tags}</span></a></li>')
    h += "</ul></section>"

    # ---- 種別ごとの一覧(すべての大会)
    for g, en in order:
        label = N(g) if g != "その他" else L("その他", "Other")
        h += (f'<section class="section sx-sec" id="{cat_id(g)}">'
              f'{sx_h2(f"{g}の大会({len(cats[g])})", f"{label} ({len(cats[g])})", en)}<ul class="sx-tl ix-list">')
        for x in cats[g]:
            evs, span, has_photo = info(x)
            mark = photo_mark() if has_photo else ""
            na, nu = x.get("n_avail", 0), x.get("n_up", 0)
            cnt = f'<b class="num">{na}</b>{L("本", "")}' if na else count_html(0, nu)
            h += (f'<li><a href="{U("/events/" + x["id"] + "/")}"><span class="ob"><span class="ix-n">{e(N(x["name"]))}{mark}</span>'
                  f'<span class="ov">{e(span)}{e(L("・", ", ") + L(str(len(evs)) + "開催回", i18n.plural(len(evs), "edition"))) if evs else ""}</span></span>'
                  f'<span class="on">{cnt}</span></a></li>')
        h += "</ul></section>"
    h += "</main>" + footer(ctx["as_of"])
    return path, h


CONTACT_EMAIL = "kitamura@japanwrestlingchannel.com"


def email_html():
    """ページにメールアドレスをそのまま書かない(迷惑メールを送るロボットに集められにくくする)。
    HTML には「名前」と「ドメイン」を分けて置き、見る人のブラウザで組み立てる。JavaScript が無いときは [at] 表記で見せる"""
    u, d = CONTACT_EMAIL.split("@")
    return (f'<a class="eml" href="{U("/contact.html")}" data-u="{e(u)}" data-d="{e(d)}">{e(u)} [at] {e(d)}</a>')
# Formspree に登録したら発行された ID(例: xabcdefg)をここに入れる。空なら送信時にメールアプリが開く
FORMSPREE_ID = ""


def contact_page(ctx):
    h = head(L(f"お問い合わせ|{SITE_NAME}", f"Contact | {site_name()}"),
             L("レスリング配信アーカイブへのお問い合わせページです。動画の掲載・非表示のご依頼、掲載内容の誤り、サイトの不具合、お仕事のご相談はこちらから。",
               "Contact the Japan Wrestling Archive: requests to list or hide videos, corrections, bug reports and business inquiries."),
             "/contact.html", "",
             {"@context": "https://schema.org", "@type": "ContactPage", "name": L("お問い合わせ", "Contact"),
              "url": SITE + U("/contact.html")}, ctx["css"])
    u, d = CONTACT_EMAIL.split("@")
    body = (L(CONTACT_BODY, CONTACT_BODY_EN).replace("__EMAIL_LINK__", email_html())
            .replace("__CONTACT_JS__", site_js.contact_tags(FORMSPREE_ID, u, d, L(CONTACT_TEXT, CONTACT_TEXT_EN))))
    return h + body + footer(ctx["as_of"])


# お問い合わせフォームで出す文言(動かす処理は site_js.py の CONTACT_JS。Issue #18)
CONTACT_TEXT = {
    "page": "対象のページ: ", "required": "お名前・メールアドレス・お問い合わせ内容を入力してください。",
    "format": "メールアドレスの形式を確認してください。",
    "body": "お名前: {name}\n返信先: {email}\n種類: {kind}\n\n{msg}", "subject": "【お問い合わせ】{kind}",
    "mailapp": "メールアプリが開きます。内容を確認して送信してください。開かない場合は {to} へ直接お送りください。",
    "sending": "送信しています…", "sent": "送信しました。内容を確認のうえ、ご返信いたします。",
    "failed": "送信できませんでした。時間をおいて再度お試しいただくか、{to} へ直接お送りください。",
    "network": "通信に失敗しました。インターネット接続を確認するか、{to} へ直接お送りください。", "send": "送信する",
}
CONTACT_TEXT_EN = {
    "page": "Page: ", "required": "Please enter your name, email address and message.",
    "format": "Please check the email address format.",
    "body": "Name: {name}\nReply to: {email}\nTopic: {kind}\n\n{msg}", "subject": "[Contact] {kind}",
    "mailapp": "Your email app will open. Please review and send the message. If it does not open, email {to} directly.",
    "sending": "Sending…", "sent": "Sent. We will reply after reviewing your message.",
    "failed": "Could not send. Please try again later or email {to} directly.",
    "network": "Network error. Check your connection or email {to} directly.", "send": "Send",
}

CONTACT_BODY = r"""<main id="content" class="wrap page contact">
<nav class="crumbs" aria-label="パンくずリスト"><ol><li><a href="/">トップ</a></li><li>お問い合わせ</li></ol></nav>
<h1>お問い合わせ</h1>
<p class="lead">動画の掲載・非表示のご依頼、掲載内容の誤りのご指摘、サイトの不具合のご報告、お仕事のご相談など、お気軽にお送りください。内容を確認のうえ、ご返信いたします。</p>
<div class="direct"><span>メールで直接お送りいただくこともできます</span>__EMAIL_LINK__</div>
<form id="contact-form" class="cform" novalidate>
<div class="field"><label for="c-name">お名前<span class="req">必須</span></label>
<input type="text" id="c-name" name="name" autocomplete="name" required></div>
<div class="field"><label for="c-email">返信先のメールアドレス<span class="req">必須</span></label>
<input type="email" id="c-email" name="email" autocomplete="email" inputmode="email" autocapitalize="off" spellcheck="false" required>
<p class="fhint">全角で入力しても、自動で半角に直ります。</p></div>
<div class="field"><label for="c-kind">お問い合わせの種類</label>
<select id="c-kind" name="kind">
<option>動画の掲載・非表示について</option>
<option value="写真の掲載・取り下げについて" data-k="photo">写真の掲載・取り下げについて</option>
<option>掲載内容の誤り(大会名・日付など)</option>
<option>サイトの不具合</option>
<option>取材・お仕事のご相談</option>
<option>その他</option>
</select></div>
<div class="field"><label for="c-msg">お問い合わせ内容<span class="req">必須</span></label>
<p class="fhint">動画についてのご依頼は、該当するページのURLか動画のタイトルを添えてください。</p>
<textarea id="c-msg" name="message" required></textarea></div>
<input class="hp" type="text" name="_gotcha" tabindex="-1" autocomplete="off" aria-hidden="true">
<p class="fhint">いただいたお名前・メールアドレスは、お問い合わせへの返信のためだけに使用します。</p>
<button type="submit" id="c-send">送信する</button>
<div class="cresult" id="c-result" role="status"></div>
</form>
</main>
__CONTACT_JS__
"""

CONTACT_BODY_EN = r"""<main id="content" class="wrap page contact">
<nav class="crumbs" aria-label="Breadcrumb"><ol><li><a href="/en/">Home</a></li><li>Contact</li></ol></nav>
<h1>Contact</h1>
<p class="lead">Requests to list or hide videos, corrections, bug reports, business inquiries — feel free to get in touch. We will reply after reviewing your message. English is welcome.</p>
<div class="direct"><span>You can also email us directly</span>__EMAIL_LINK__</div>
<form id="contact-form" class="cform" novalidate>
<div class="field"><label for="c-name">Name<span class="req">Required</span></label>
<input type="text" id="c-name" name="name" autocomplete="name" required></div>
<div class="field"><label for="c-email">Email address for our reply<span class="req">Required</span></label>
<input type="email" id="c-email" name="email" autocomplete="email" inputmode="email" autocapitalize="off" spellcheck="false" required>
</div>
<div class="field"><label for="c-kind">Topic</label>
<select id="c-kind" name="kind">
<option>Listing or hiding a video</option>
<option value="Photos (removal request)" data-k="photo">Photos (removal request)</option>
<option>Incorrect information (tournament, date, etc.)</option>
<option>Website problem</option>
<option>Media or business inquiry</option>
<option>Other</option>
</select></div>
<div class="field"><label for="c-msg">Message<span class="req">Required</span></label>
<p class="fhint">For requests about a video, please include the page URL or the video title.</p>
<textarea id="c-msg" name="message" required></textarea></div>
<input class="hp" type="text" name="_gotcha" tabindex="-1" autocomplete="off" aria-hidden="true">
<p class="fhint">Your name and email address are used only to reply to your message.</p>
<button type="submit" id="c-send">Send</button>
<div class="cresult" id="c-result" role="status"></div>
</form>
</main>
__CONTACT_JS__
"""


PRIVACY_UPDATED = "2026-10-07"


FAQ_UPDATED = "2027-01-01"


# 選手ページの大会成績の出典(出典URL のサイト → 日本語・英語の名前)。ここに無いサイトは「その他」にまとめる
RESULT_SOURCE_NAMES = [
    ("wrestling-spirits.jp", None, None),  # 名前は champions.HISTORY_SOURCE と同じ書き方にする(faq_result_sources で入れる)
    ("www.japan-wrestling.jp", "日本レスリング協会のサイト(japan-wrestling.jp)で公開されている入賞者一覧(PDF)",
     "lists of medalists (PDF) published on the Japan Wrestling Federation website (japan-wrestling.jp)"),
    ("cdn.uww.org", "世界レスリング連合(UWW)の大会結果冊子(PDF)",
     "final result books (PDF) of United World Wrestling (UWW)"),
]


def faq_result_sources(players_list):
    """選手ページに出ている大会成績の件数と、出典のサイトごとの内訳 [(名前, 件数)]。数字はデータから数える"""
    import champions
    names = {h: (ja, en) for h, ja, en in RESULT_SOURCE_NAMES}
    names["wrestling-spirits.jp"] = (champions.HISTORY_SOURCE, champions.HISTORY_SOURCE_EN)
    count = Counter()
    for p in players_list:
        for r in p.get("results", []):
            host = urllib.parse.urlparse((r.get("出典URL") or "").strip()).netloc
            count[host if host in names else ""] += 1
    total = sum(count.values())
    parts = [(L(*names[h]), count[h]) for h, _, _ in RESULT_SOURCE_NAMES if count[h]]
    if count[""]:
        parts.append((L("その他", "other sources"), count[""]))
    return total, parts


# レスリング・スピリッツ(wrestling-spirits.jp)との提携と役割分担。/about/ と /faq/ で同じ文を使う
# 出典:レスリング・スピリッツの紹介記事(2026-11-19)「Japan Wrestling Channel(レスリング・スピリッツ提携)」
SPIRITS_URL = "https://wrestling-spirits.jp/"
SPIRITS_INTRO_URL = "https://wrestling-spirits.jp/2026/11/19/298500/"


def spirits_text():
    """提携と役割分担の文(1〜2文)。出典のある事実だけを書く"""
    return L("このサイトは、レスリング専門のウェブメディア「レスリング・スピリッツ」(wrestling-spirits.jp)と提携しています(2026年11月19日にレスリング・スピリッツの記事で紹介)。"
             "大会の記事と結果はレスリング・スピリッツ、大会の配信動画と選手ごとのデータはこのサイトが受け持ち、選手の成績と歴代優勝者の出典にはレスリング・スピリッツのサイトで公開されている資料も使っています。",
             "This site is a partner of Wrestling Spirits (wrestling-spirits.jp), a Japanese web media outlet dedicated to wrestling (introduced in a Wrestling Spirits article on November 19, 2026). "
             "Wrestling Spirits covers tournament articles and results, while this site covers tournament streams and player data; documents published on the Wrestling Spirits site are also among the sources for player results and past champions.")


def _en_list(xs):
    """英語の並べ方(A, B and C)"""
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def faq_items(data, series_list, players_list=None, ctx=None):
    """よくある質問。数字はデータから入れるので、毎日の更新で最新になる。
    ctx を渡すと、歴代優勝者・国際大会の動画・ニュースの質問も足す(数が0のものは出さない。#345)"""
    n_videos = watchable_counts(data)["all"]  # llms.txt と同じ「いま見られる動画」の本数(#469)
    years = [e["year"] for e in data.get("events", []) if e.get("n")]
    y0 = min(years) if years else ""
    n_series = watchable_series(series_list)
    items = [
        (L("このサイトは何ですか?", "What is this site?"),
         L(f"Japan Wrestling Channel 公式の配信アーカイブです。YouTube で公開されている日本のレスリング大会の配信・動画{n_videos:,}本を、大会・開催年・日程ごとに整理しています。",
           f"The official archive of Japan Wrestling Channel. It organizes {n_videos:,} Japanese wrestling streams and videos published on YouTube by tournament, year and day."),
         None),
        (L("大会の配信はどこで見られますか?", "Where can I watch tournament streams?"),
         L("動画はこのサイトの中(YouTube のプレーヤー)で再生できます。大会一覧から大会と開催年を選ぶと、その開催回の配信が日程・マットごとに並んでいます。",
           "Videos play right on this site in the YouTube player. Choose a tournament and year from the tournament list to see that edition's streams by day and mat."),
         ("/events/", L("大会一覧", "Tournaments"))),
        (L("これから行われる大会の配信予定はわかりますか?", "Can I see upcoming streams?"),
         L("大会カレンダーで、開催予定の大会を月ごとに確認できます。配信枠が公開されている大会は、大会のページに「配信予定」として表示されます。",
           "The tournament calendar shows upcoming tournaments by month. When stream slots are published, they appear on the tournament page as scheduled streams."),
         ("/events/calendar/", L("大会カレンダー", "Calendar"))),
        (L("過去の大会の動画はありますか?", "Are there videos of past tournaments?"),
         L(f"{y0}年以降の動画を掲載しています。いま動画を見られるのは{n_series}大会です。大会名・通称(例:インカレ、天皇杯)・年で検索できます。",
           f"Yes, going back to {y0}. You can currently watch videos from {n_series} tournaments. You can search by tournament name, nickname (e.g. Inter-College, Emperor's Cup) or year."),
         ("/", L("大会を検索", "Search"))),
        (L("選手の試合を探せますか?", "Can I find a wrestler's matches?"),
         L("選手検索から、選手ごとの出場大会・成績・関連する動画を見られます。",
           "Yes. Player pages list each wrestler's tournaments, results and related videos."),
         ("/players/", L("選手検索", "Players"))),
    ]
    total, parts = faq_result_sources(players_list or [])
    if total:
        items.append((
            L("大会成績の出典はどこですか?", "Where do the tournament results come from?"),
            L(f"選手ページの大会成績{total:,}件は、公開されている資料から取っています。内訳は、"
              + "、".join(f"{n}が{c:,}件" for n, c in parts)
              + "です。成績の行ごとに「出典」のリンクがあり、元の資料を開けます。"
              "未成年の選手(大人と確認できていない選手を含む)の選手ページは作っていません。誤りに気づいたら、お問い合わせからお知らせください。",
              f"The {total:,} tournament results on player pages are taken from published documents: "
              + _en_list([f"{c:,} from {n}" for n, c in parts])
              + ". Each result has a Source link that opens the original document. "
              "We do not make player pages for minors (including wrestlers not yet confirmed to be adults). If you find a mistake, please let us know through the contact form."),
            ("/contact.html", L("お問い合わせ", "Contact"))))
    # レスリング・スピリッツとの関係(提携と役割分担。/about/ と同じ文)
    items.append((L("レスリング・スピリッツとの関係は?", "What is the relationship with Wrestling Spirits?"), spirits_text(),
                  (SPIRITS_INTRO_URL, L("レスリング・スピリッツの紹介記事", "Introduction on Wrestling Spirits (in Japanese)"))))
    ctx = ctx or {}
    # 歴代優勝者(/champions/)。大会の数は champions.build と同じ表(ctx["champions"])から
    n_champ = len(ctx.get("champions") or {})
    if n_champ:
        import champions
        items.append((
            L("歴代優勝者は見られますか?", "Can I see past champions?"),
            L(f"見られます。天皇杯全日本選手権・明治杯全日本選抜選手権など{n_champ}大会の歴代優勝者を、スタイル・階級・年ごとの表で載せています。"
              f"日本レスリング協会が公開している入賞者一覧と、{champions.HISTORY_SOURCE}から作っています。"
              + (f"入賞者一覧がまだ出ていない大会は、{champions.LIVE_SOURCE}の優勝者を「速報」と付けて載せています。" if ctx.get("champion_live") else ""),
              f"Yes. Past champions of {n_champ} tournaments, including the Emperor's Cup and the Meiji Cup, are listed in tables by style, weight class and year. "
              f"They are compiled from the medalist lists published by the Japan Wrestling Federation and {champions.HISTORY_SOURCE_EN}."
              + (f" Where the federation's list is not out yet, champions come from {champions.LIVE_SOURCE_EN} and are marked Live." if ctx.get("champion_live") else "")),
            ("/champions/", L("歴代優勝者", "Champions"))))
    # オリンピックのメダリスト(/olympics/)。答えはそのページの質問と同じ文(数はデータから)
    if (ctx.get("olympics") or {}).get("medals"):
        import olympics_page
        q, a = olympics_page.faq(ctx["olympics"])[0]
        items.append((q, a, (olympics_page.PATH, olympics_page.link_text(ctx["olympics"]))))
    # 国際大会の動画(/uww/)。本数はページに載せている動画と同じ数え方(uww_page.load)
    n_uww = ctx.get("uww_n") or 0
    if n_uww:
        items.append((
            L("世界選手権など国際大会の動画はありますか?", "Are there videos of international events such as the World Championships?"),
            L(f"あります。世界レスリング連合(UWW)の公式 YouTube にある動画のうち、日本人選手が出ている試合・ハイライトなど{n_uww:,}本を、年代・年・大会ごとにまとめています。"
              "動画はこのサイトの中で再生できます。",
              f"Yes. {n_uww:,} matches, highlights and other videos featuring Japanese wrestlers from the official YouTube channel of United World Wrestling (UWW) "
              "are organized by age category, year and event. Videos play right on this site."),
            ("/uww/", L("国際大会の動画", "International videos"))))
    # ニュース(/news/)。日本語版だけにあるページなので、英語版では出さない
    n_news = len(ctx.get("news_articles") or [])
    if n_news and not i18n.en():
        items.append((
            "大会の結果のニュースはありますか?",
            f"あります。国内・海外の大会の結果や話題を記事にしていて、現在{n_news:,}本を載せています。記事ごとに日付と出典を書いています。",
            ("/news/", "ニュース")))
    # 高校生以下の選手の扱い。今の決まりをそのまま書く(広げも狭めもしない。運営者の考え 2026-11-13。天皇杯・明治杯の例外は運営者の決定 2026-12-30)
    items.append((
        L("高校生以下の選手のページはありますか?", "Are there player pages for high school and younger wrestlers?"),
        L("ありません。未成年の選手(大人と確認できていない選手を含む)の選手ページは作っていません。大会の開催回ページの優勝者・入賞者の欄にも載せていません。"
          "ただし、大人の日本一を決める天皇杯と明治杯に出た高校生は、結果・歴代優勝者・トーナメント表に名前と所属(学校)を載せています。"
          "ニュース記事の本文と結果の表には名前と所属(学校)が出ますが、選手ページへのリンクは付けていません。掲載について伝えたいことがあれば、お問い合わせからお知らせください。",
          "No. We do not make player pages for minors (including wrestlers not yet confirmed to be adults), and they are not listed in the champions and medalists sections of tournament edition pages. "
          "The exceptions are the Emperor's Cup and the Meiji Cup: high school wrestlers who compete there are listed by name and school in the results, champions tables and brackets. "
          "Their names and schools do appear in the text and result tables of news articles, without links to player pages. If you have a request about a listing, please use the contact form."),
        ("/contact.html", L("お問い合わせ", "Contact"))))
    items += [
        (L("写真は使ってもいいですか? 取り下げてほしい写真があります", "Can I use the photos? I want a photo removed"),
         L("写真は撮影者の許可を得て掲載しています。著作権は撮影者にあるため、利用したい場合は撮影者にご確認ください。写真の取り下げのご依頼は、お問い合わせの「写真の掲載・取り下げについて」から受け付けています。",
           "Photos are published with the photographers' permission, and the copyright belongs to them. Please ask the photographer before using a photo. To request a removal, use the contact form and choose Photos (removal request)."),
         ("/contact.html?kind=photo", L("写真の取り下げのご依頼", "Photo removal request"))),
        (L("動画の掲載や非表示、情報の誤りを伝えたいです", "How do I report a mistake or ask to list or hide a video?"),
         L("お問い合わせフォームからお送りください。内容を確認のうえ対応します。",
           "Please use the contact form. We will review it and respond."),
         ("/contact.html", L("お問い合わせ", "Contact"))),
        (L("情報はいつ更新されますか?", "How often is the site updated?"),
         L("毎日、日本時間の朝6時ごろに YouTube の新しい動画を取り込み、ページを自動で作り直しています。",
           "Every day at around 6:00 a.m. Japan time, new YouTube videos are added and the pages are rebuilt automatically."),
         None),
        (L("英語版はありますか?", "Is there a Japanese version?"),
         L("あります。すべてのページに英語版があり、大会名・会場名は英語で表示されます(動画タイトルは日本語の原題のままです)。",
           "Yes. Every page has a Japanese version at the same address without /en/. English pages show tournament and venue names in English; video titles stay in Japanese as originally published."),
         (L("/en/", "/"), L("English version", "Japanese version"))),
    ]
    return items


def about_page(data, series_list, ctx):
    """運営者情報(/about/)。誰が運営し、データをどこから集め、どう更新しているか(Google や AI が信頼できる情報源か判断する材料)"""
    n_videos = watchable_counts(data)["all"]  # llms.txt と同じ「いま見られる動画」の本数(#469)
    years = [x["year"] for x in data.get("events", []) if x.get("n")]
    y0 = min(years) if years else ""
    crumbs = [(L("トップ", "Home"), "/"), (L("運営者情報", "About"), None)]
    jsonld = {"@context": "https://schema.org", "@graph": [breadcrumb_ld(crumbs), org_ld(), {
        "@type": "AboutPage", "url": SITE + U("/about/"), "name": L("運営者情報", "About"),
        "about": {"@id": SITE + "/#organization"}, "publisher": {"@id": SITE + "/#organization"}}]}
    h = head(L(f"運営者情報|{SITE_NAME}", f"About | {site_name()}"),
             L("レスリング配信アーカイブは Japan Wrestling Channel 公式のサイトです。運営者、データの出典、更新のしかた、写真の掲載、連絡先について。",
               "The Japan Wrestling Archive is the official site of Japan Wrestling Channel. Who runs it, where the data comes from, how it is updated, photos and contact."),
             "/about/", "", jsonld, ctx["css"])
    rows = [
        (L("運営", "Operated by"), L("Japan Wrestling Channel(このサイトは Japan Wrestling Channel 公式の配信アーカイブです)",
                                     "Japan Wrestling Channel (this site is the official stream archive of Japan Wrestling Channel)")),
        (L("掲載している内容", "What is listed"),
         L(f"YouTube で公開されている日本のレスリング大会の配信・動画{n_videos:,}本({y0}年以降)を、大会・開催年・日程・マットごとに整理しています。あわせて、技術動画、選手ごとの出場大会と成績、国際大会の動画、大会の写真を掲載しています。動画はこのサイトの中(YouTube のプレーヤー)で再生できます。",
           f"{n_videos:,} streams and videos of Japanese wrestling tournaments published on YouTube (since {y0}), organized by tournament, year, day and mat, plus technique videos, player pages with results, international videos and tournament photos. Videos play right on this site in the YouTube player.")),
        (L("データの出典", "Data sources"),
         L("動画は YouTube(Japan Wrestling Channel ほか)の公開情報から取得しています。大会の開催日・会場は、公益財団法人日本レスリング協会の大会ページ・事業報告書、旧協会サイト由来の記録、専門媒体の記事などをもとにした照合用の大会データに基づきます。出典は各開催回のページに表示しています。国際大会の動画は、世界レスリング連合(UWW)の公式 YouTube から日本人選手が出ている動画を集めています。",
           "Videos come from public YouTube information (Japan Wrestling Channel and others). Tournament dates and venues come from our reference data, based on Japan Wrestling Federation event pages and annual reports, records from the former federation site and specialist media. Sources are shown on each edition page. International videos featuring Japanese wrestlers come from the official YouTube channel of United World Wrestling (UWW).")),
        (L("提携", "Partner"), spirits_text()),
        (L("更新", "Updates"),
         L("毎日、日本時間の朝6時ごろに新しい動画を取り込み、ページを自動で作り直しています。動画と大会の対応が確定していないものは「確認待ち」として区別し、確認できたものから手作業で直しています。",
           "Every day at around 6:00 a.m. Japan time, new videos are added and the pages are rebuilt automatically. Videos not yet confirmed to belong to an edition are marked \"Pending review\" and corrected by hand once checked.")),
        (L("写真", "Photos"),
         L("大会の写真は、撮影者の許可を得て掲載しています。著作権は撮影者にあります。写真の掲載・取り下げについては、お問い合わせからご連絡ください。",
           "Tournament photos are published with the photographers' permission, and the copyright belongs to them. For questions about a photo or removal requests, please contact us.")),
        (L("お問い合わせ", "Contact"),
         L("掲載内容の誤り、動画の掲載・非表示、写真の取り下げ、取材・お仕事のご相談は、お問い合わせフォームからお送りください。",
           "For corrections, listing or hiding a video, photo removal, or media and business inquiries, please use the contact form.")),
    ]
    h += '<main id="content" class="wrap page">' + breadcrumb_html(crumbs) + f'<h1>{L("運営者情報", "About this site")}</h1><dl class="facts">'
    h += "".join(f"<dt>{e(k)}</dt><dd>{e(v)}</dd>" for k, v in rows) + "</dl>"
    h += (f'<p class="tosearch-line"><a href="{U("/contact.html")}">{L("お問い合わせ", "Contact")} →</a>　'
          f'<a href="{U("/faq/")}">{L("よくある質問", "FAQ")} →</a>　<a href="{U("/privacy/")}">{L("プライバシーポリシー", "Privacy Policy")} →</a></p>')
    h += "</main>" + footer(ctx["as_of"])
    return "/about/", h


def faq_page(data, series_list, ctx):
    """よくある質問(/faq/)。FAQPage の構造化データ付き(Google や AI が答えとして引用しやすい形)"""
    items = faq_items(data, series_list, ctx.get("players"), ctx)
    crumbs = [(L("トップ", "Home"), "/"), (L("よくある質問", "FAQ"), None)]
    jsonld = {"@context": "https://schema.org", "@graph": [breadcrumb_ld(crumbs), {
        "@type": "FAQPage", "url": SITE + U("/faq/"), "dateModified": FAQ_UPDATED,
        "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a, _ in items]}]}
    h = head(L(f"よくある質問|{SITE_NAME}", f"FAQ | {site_name()}"),
             L("レスリング配信アーカイブ(Japan Wrestling Channel 公式)についてよくある質問と答えです。配信の見方、過去の大会、選手、写真、更新の頻度など。",
               "Frequently asked questions about the Japan Wrestling Archive (official, Japan Wrestling Channel): watching streams, past tournaments, players, photos and updates."),
             "/faq/", "", jsonld, ctx["css"])
    h += '<main id="content" class="wrap page">' + breadcrumb_html(crumbs) + f'<h1>{L("よくある質問", "Frequently asked questions")}</h1>'
    for q, a, link in items:
        h += f'<section class="section faq"><h2>{e(q)}</h2><p>{e(a)}</p>'
        if link:
            href = link[0] if link[0].startswith("/en/") else U(link[0])
            h += f'<p><a href="{e(href)}">{e(link[1])} →</a></p>'
        h += "</section>"
    h += "</main>" + footer(ctx["as_of"])
    return "/faq/", h


def privacy_page(ctx):
    """プライバシーポリシー(/privacy/)。App Store・Google Play・Firebase に登録する URL。アプリの実際の動きと合わせて書く"""
    h = head(L(f"プライバシーポリシー|{SITE_NAME}", f"Privacy Policy | {site_name()}"),
             L("レスリング配信アーカイブ(japanwrestlingchannel.com)とスマホアプリ「JWC」で扱う情報と、その使い方についての説明です。",
               "How the Japan Wrestling Archive (japanwrestlingchannel.com) and the JWC mobile app handle information."),
             "/privacy/", "",
             {"@context": "https://schema.org", "@type": "WebPage", "name": L("プライバシーポリシー", "Privacy Policy"),
              "url": SITE + U("/privacy/"), "dateModified": PRIVACY_UPDATED}, ctx["css"])
    body = (L(PRIVACY_BODY, PRIVACY_BODY_EN).replace("__EMAIL_LINK__", email_html()).replace("__UPDATED__", fmt_date(PRIVACY_UPDATED))
            .replace("__CONTACT__", U("/contact.html")))
    return "/privacy/", h + body + footer(ctx["as_of"])


PRIVACY_BODY = r"""<main id="content" class="wrap page policy">
<nav class="crumbs" aria-label="パンくずリスト"><ol><li><a href="/">トップ</a></li><li>プライバシーポリシー</li></ol></nav>
<h1>プライバシーポリシー</h1>
<p class="lead">Japan Wrestling Channel 公式の「レスリング配信アーカイブ」(japanwrestlingchannel.com。以下「サイト」)と、スマホアプリ「JWC - Japan Wrestling Channel」(iPhone・Android。以下「アプリ」)で扱う情報と、その使い方を説明します。</p>
<p class="upd">最終更新日:__UPDATED__</p>

<h2>1. サイトで扱う情報</h2>
<ul>
<li><b>アクセス解析</b>:サイトの使われ方を知るために Google アナリティクスを使っています。Cookie を使い、見たページ・おおよその地域・端末やブラウザの種類などを集めます。名前やメールアドレスなど、あなたを特定する情報は集めません。集めたくない場合は、<a href="https://tools.google.com/dlpage/gaoptout?hl=ja" rel="noopener">Google アナリティクス オプトアウト アドオン</a>を使うか、ブラウザで Cookie を無効にしてください。</li>
<li><b>お問い合わせ</b>:お問い合わせのときにいただいたお名前・メールアドレス・内容は、返信と対応のためだけに使います。</li>
<li><b>表示の設定</b>:言語やテーマ(白・黒)の設定は、あなたのブラウザの中だけに保存します。</li>
</ul>

<h2>2. アプリで扱う情報</h2>
<ul>
<li><b>アカウント登録はありません</b>。アプリが、お名前・メールアドレス・電話番号・位置情報・連絡先・写真などを集めることはありません。</li>
<li><b>お気に入り</b>:☆をつけた選手・大会は、<b>あなたのスマホの中だけ</b>に保存します。私たちのサーバーには送りません。アプリを削除すると、お気に入りも消えます。</li>
<li><b>通知</b>:通知を許可した場合に限り、Google の Firebase Cloud Messaging を使って通知を送ります。そのために、Firebase が発行する通知用の ID(トークン)と、受け取る通知の種類(新着動画、☆をつけた選手のお知らせ)が Firebase に登録されます。私たちはこの ID を、あなた個人と結びつけません。通知はアプリの設定やスマホの設定から、いつでもオフにできます。</li>
<li><b>アクセス解析・広告・追跡はしません</b>。アプリには広告を入れず、ほかのアプリやサイトをまたいだ行動の追跡(トラッキング)もしません。</li>
<li><b>大会・動画のデータ</b>:アプリは、大会や動画の情報を japanwrestlingchannel.com から読み込みます。このとき、ふつうのサイトを見るときと同じように、IP アドレスなどの通信の記録が、サイトの配信に使っている Cloudflare で処理されます。</li>
</ul>

<h2>3. 動画(YouTube)について</h2>
<p>サイトとアプリの動画は、YouTube の埋め込みプレーヤーで再生されます。再生のときには YouTube(Google)が Cookie などで情報を集めることがあり、その扱いは <a href="https://policies.google.com/privacy?hl=ja" rel="noopener">Google のプライバシーポリシー</a>に従います。</p>

<h2>4. 使っている外部のサービス</h2>
<table class="ptable">
<thead><tr><th>サービス</th><th>使う場所</th><th>目的</th></tr></thead>
<tbody>
<tr><td>Google アナリティクス</td><td>サイト</td><td>アクセス解析</td></tr>
<tr><td>Firebase Cloud Messaging(Google)</td><td>アプリ</td><td>通知を送る(許可した場合だけ)</td></tr>
<tr><td>YouTube(Google)</td><td>サイト・アプリ</td><td>動画の再生・サムネイルの表示</td></tr>
<tr><td>Cloudflare</td><td>サイト・アプリ</td><td>サイトとデータの配信、セキュリティ</td></tr>
<tr><td>Google Fonts</td><td>サイト</td><td>文字(フォント)の表示</td></tr>
</tbody>
</table>
<p>法令にもとづく場合を除き、いただいた情報を、上の目的のほかに第三者へ渡すことはありません。情報を売ることもありません。</p>

<h2>5. 選手の情報と写真</h2>
<ul>
<li>選手のお名前や成績は、大会の公式の結果など、公開されている情報をもとに載せています。<b>選手ページは、未成年の選手については掲載の許可が確認できた方だけ</b>作っています。大会の結果(速報)の欄には、公表されている結果のとおりに高校生などの名前も載せています。天皇杯と明治杯は、歴代優勝者の表・トーナメント表・検索にも、出場した高校生の名前と所属を載せています。</li>
<li>写真は、撮影した方の許可を得て載せています。写っているご本人や保護者の方から依頼があれば、取り下げます。</li>
<li>掲載内容の訂正・削除のご依頼は、下の窓口へお送りください。</li>
</ul>

<h2>6. お子さまの利用</h2>
<p>サイトとアプリは、お子さまから意図して個人情報を集めることはありません。</p>

<h2>7. このポリシーの変更</h2>
<p>サイトやアプリの機能が変わったときは、このページを更新し、最終更新日を書き換えます。</p>

<h2>8. お問い合わせ</h2>
<p>運営:Japan Wrestling Channel 公式<br>
情報の扱いについてのご質問、削除・訂正のご依頼は、<a href="__CONTACT__">お問い合わせ</a>、またはメール(__EMAIL_LINK__)へお送りください。</p>
</main>
"""

PRIVACY_BODY_EN = r"""<main id="content" class="wrap page policy">
<nav class="crumbs" aria-label="Breadcrumb"><ol><li><a href="/en/">Home</a></li><li>Privacy Policy</li></ol></nav>
<h1>Privacy Policy</h1>
<p class="lead">This policy explains what information the Japan Wrestling Archive, the official archive of Japan Wrestling Channel (japanwrestlingchannel.com, the "Site"), and the mobile app "JWC - Japan Wrestling Channel" (iPhone and Android, the "App") handle, and how it is used.</p>
<p class="upd">Last updated: __UPDATED__</p>

<h2>1. Information on the Site</h2>
<ul>
<li><b>Analytics</b>: We use Google Analytics to understand how the Site is used. It uses cookies to collect the pages you view, your approximate region, and your device and browser type. It does not collect information that identifies you, such as your name or email address. To opt out, use the <a href="https://tools.google.com/dlpage/gaoptout" rel="noopener">Google Analytics Opt-out Browser Add-on</a> or disable cookies in your browser.</li>
<li><b>Contact</b>: The name, email address and message you send us are used only to reply to and handle your inquiry.</li>
<li><b>Display settings</b>: Your language and theme (light or dark) settings are stored only in your browser.</li>
</ul>

<h2>2. Information in the App</h2>
<ul>
<li><b>No account is required.</b> The App does not collect your name, email address, phone number, location, contacts or photos.</li>
<li><b>Favorites</b>: Players and tournaments you star are stored <b>only on your device</b>. They are never sent to our servers. Deleting the App deletes your favorites.</li>
<li><b>Notifications</b>: Only if you allow notifications, we send them through Google's Firebase Cloud Messaging. For this, a notification ID (token) issued by Firebase and the kinds of notifications you receive (new videos, news about players you starred) are registered with Firebase. We never link this ID to you as a person. You can turn notifications off at any time in the App or in your device settings.</li>
<li><b>No analytics, ads or tracking.</b> The App contains no ads and does not track you across other apps or websites.</li>
<li><b>Tournament and video data</b>: The App downloads tournament and video information from japanwrestlingchannel.com. As with visiting any website, connection records such as your IP address are processed by Cloudflare, which delivers the Site.</li>
</ul>

<h2>3. Videos (YouTube)</h2>
<p>Videos on the Site and in the App play in the embedded YouTube player. YouTube (Google) may collect information through cookies and similar technologies during playback, as described in <a href="https://policies.google.com/privacy" rel="noopener">Google's Privacy Policy</a>.</p>

<h2>4. Third-party services</h2>
<table class="ptable">
<thead><tr><th>Service</th><th>Used in</th><th>Purpose</th></tr></thead>
<tbody>
<tr><td>Google Analytics</td><td>Site</td><td>Analytics</td></tr>
<tr><td>Firebase Cloud Messaging (Google)</td><td>App</td><td>Sending notifications (only if you allow them)</td></tr>
<tr><td>YouTube (Google)</td><td>Site, App</td><td>Video playback and thumbnails</td></tr>
<tr><td>Cloudflare</td><td>Site, App</td><td>Delivering the Site and data, security</td></tr>
<tr><td>Google Fonts</td><td>Site</td><td>Displaying fonts</td></tr>
</tbody>
</table>
<p>Except where required by law, we do not share information with third parties beyond the purposes above, and we never sell it.</p>

<h2>5. Player information and photos</h2>
<ul>
<li>Player names and results are based on public information such as official tournament results. <b>Player pages for minors are created only when permission has been confirmed.</b> The live results on tournament pages list names, including high school students, as published.</li>
<li>Photos are published with the photographer's permission. We will take a photo down at the request of the person in it or their guardian.</li>
<li>For corrections or removal requests, please contact us below.</li>
</ul>

<h2>6. Children</h2>
<p>The Site and the App do not knowingly collect personal information from children.</p>

<h2>7. Changes to this policy</h2>
<p>When the features of the Site or the App change, we will update this page and its "Last updated" date.</p>

<h2>8. Contact</h2>
<p>Operated by: Japan Wrestling Channel (official)<br>
For questions about how information is handled, or for removal and correction requests, please use the <a href="__CONTACT__">contact form</a> or email __EMAIL_LINK__.</p>
</main>
"""


def watchable_counts(data):
    """いま見られる動画の本数(今は llms.txt・llms-full.txt が使う)。配信前の枠(vs=upcoming)は別に数える。
    data.json の n(開催回・大会の本数)には配信前の枠も入っているので、本数を数えるところはここに寄せる
    (HTML のページの本数も、あとで別の issue で同じ関数に寄せる予定)。
    見られなくなった動画(unavailable)はどちらにも入れない(ページの「配信予定」「現在YouTubeで見られません」の札と同じ区別)。
    返すのは {"all": 見られる本数, "ev": 開催回ID→本数, "ev_up": 開催回ID→配信予定の本数, "s": 大会ID→本数, "s_up": 大会ID→配信予定の本数}"""
    vids = data.get("videos", [])
    ok = [v for v in vids if v.get("vs") not in ("upcoming", "unavailable")]
    up = [v for v in vids if v.get("vs") == "upcoming"]
    return {"all": len(ok),
            "ev": Counter(v["e"] for v in ok if v.get("e")), "ev_up": Counter(v["e"] for v in up if v.get("e")),
            "s": Counter(v["s"] for v in ok if v.get("s")), "s_up": Counter(v["s"] for v in up if v.get("s"))}


def watchable_series(series_list):
    """いま見られる動画がある大会の数(/events/ の頭の文・よくある質問・llms.txt で同じ数を使う)"""
    return sum(1 for x in series_list if x.get("n_avail"))


def llms_n(n, n_up):
    """「動画6本」「動画0本・配信予定4本」の形"""
    return f"動画{n}本" + (f"・配信予定{n_up}本" if n_up else "")


def llms_txt(data, series_list, ctx):
    """AI(ChatGPT・Claude・Perplexityなど)向けに、サイトの概要と主なページを平文でまとめる"""
    cnt = watchable_counts(data)
    n_videos = cnt["all"]
    lines = [
        f"# {SITE_NAME}(Japan Wrestling Channel アーカイブ)",
        "",
        f"> YouTubeで公開されている日本のレスリング大会の配信・動画{n_videos:,}本を、大会名・開催年・日程ごとに整理した Japan Wrestling Channel 公式のアーカイブです。"
        "動画はサイト内の YouTube プレーヤーで再生できます。大会の開催日・会場は照合用の大会データに基づきます。",
        "",
        f"- サイト: {SITE}/",
        f"- データ更新日: {fmt_date(data.get('as_of'))}",
        f"- お問い合わせ: {SITE}/contact.html",
        "",
        "## 主なページ",
        f"- [大会一覧]({SITE}/events/): {len(series_list)}大会の一覧(いま動画を見られるのは{watchable_series(series_list)}大会)",
        f"- [技術動画]({SITE}/technique/): レスリングクラブが公開している技術・トレーニング動画を、タックル・投げ技・グラウンドなどの区分で整理",
        f"- [写真]({SITE}/photos/): 大会で撮影された写真(撮影者の許可を得て掲載)を大会ごとに掲載",
        f"- [大会カレンダー]({SITE}/events/calendar/): 開催予定・過去の大会を月ごとに表示",
        f"- [選手検索]({SITE}/players/): 選手ごとの出場大会・成績・動画",
        f"- [歴代優勝者]({SITE}/champions/): 主な大会の階級ごとの歴代優勝者",
        f"- [ニュース]({SITE}/news/): 国内・海外の大会の結果や話題の記事(日付・出典つき)",
        f"- [国際大会]({SITE}/uww/): 世界レスリング連合(UWW)が公開している国際大会の動画を、大会ごとに整理",
        f"- [書籍]({SITE}/books/): レスリングに関する本の紹介",
        f"- [検索ページ]({SITE}/): 大会名・通称・動画タイトルで検索",
        f"- [English version]({SITE}/en/): 英語版(同じ内容。大会名・会場名は英語、動画タイトルは日本語の原題)",
        f"- [運営者情報]({SITE}/about/): 運営者(Japan Wrestling Channel)、データの出典、更新のしかた、写真の掲載について",
        f"- [よくある質問]({SITE}/faq/): 配信の見方・過去の大会・選手・写真・更新の頻度などの質問と答え",
        f"- [プライバシーポリシー]({SITE}/privacy/)",
        "",
    ]
    # 大きな大会の特設ページ(/special/。special_page.py)
    import special_page
    import sys
    lines += special_page.llms_lines(ctx, sys.modules[__name__])
    # オリンピックの日本人メダリスト(「主なページ」の1つ)
    import olympics_page
    i = next(i for i, x in enumerate(lines) if x.startswith("- [歴代優勝者]"))
    lines[i + 1:i + 1] = olympics_page.llms_line(ctx, sys.modules[__name__])
    lines += [
        "## 詳しい一覧",
        f"- [llms-full.txt]({SITE}/llms-full.txt): すべての大会の開催回(開催日・会場・動画の本数・ページのURL)、主な大会の歴代優勝者(いちばん新しい年の階級別の優勝者)、ニュース記事(日付・見出し・要旨)、選手(所属・主な成績・ページのURL)、国際大会の動画(年代・年ごとのページと大会名・本数)、技術動画(区分・チャンネルごとのページ)、書籍(書名・著者・出版社)の一覧",
        "",
        "## 大会(大会ごとのページ。各ページから開催回ごとのページへ移れます)",
    ]
    for x in series_list:
        # 年の幅は、見られる動画がある開催回から(配信前の枠しか無い回は入れない)
        evs = [v for v in ctx["events_by_series"].get(x["id"], []) if cnt["ev"][v["id"]]]
        yrs = [v["year"] for v in evs]
        span = (f"{min(yrs)}年" if min(yrs) == max(yrs) else f"{min(yrs)}〜{max(yrs)}年") if yrs else ""
        lines.append(f"- [{x['name']}]({SITE}/events/{x['id']}/): " + (f"{span} " if span else "") + llms_n(cnt["s"][x["id"]], cnt["s_up"][x["id"]]))
    return "\n".join(lines) + "\n"


def llms_winners(data, ctx):
    """llms-full.txt の開催回の行に足す「結果(速報)の1位」(event_results.csv)。{開催回ID: 1行}
    行は検索欄と同じ search_index.adult_result_rows で絞る(高校生以下の部・高校/中学の所属・未成年と同じ名前の人は入れない)。
    書くのは1位の名前と所属と、その行の出典 URL だけ(選手ページへのリンクは付けない)"""
    import search_index
    root = ctx.get("root") or "."
    rows, _ = search_index.adult_result_rows(root, search_index.minor_names(root), search_index.adult_events(data))
    # 絞り込みの前の1位の数(大会ごと)。落ちた階級がある大会には「全階級は出典で」と添える(載っていない階級を「優勝者なし」と読まれないため)
    import csv
    path = os.path.join(root, search_index.players_mod.EVENT_RESULTS_CSV)
    all_first = Counter()
    if os.path.exists(path):
        with open(path, encoding="utf-8-sig", newline="") as f:
            all_first.update(r["開催回ID"] for r in csv.DictReader(f) if (r.get("成績") or "").strip() == "1位")
    by_ev = defaultdict(list)
    for r in rows:
        if (r.get("成績") or "").strip() == "1位":
            by_ev[r["開催回ID"]].append(r)
    import players
    out = {}
    for ev, lst in by_ev.items():
        # 部・階級の並びは開催回ページの要約の文と同じ(players.result_firsts。#359)
        rctx = {"adult_results": {ev: lst}, "event_results": ctx.get("event_results", {})}
        divs = {d: [f"{w} {nm}({club})" if club else f"{w} {nm}" for w, nm, club, _ in xs]
                for d, xs, _ in players.result_firsts({"id": ev}, rctx)}
        srcs = list(dict.fromkeys(r["出典URL"].strip() for r in lst if r.get("出典URL")))
        out[ev] = (f"  - 結果(速報)の1位(大人の部・掲載できる人のみ)" + (f"(出典: {'、'.join(srcs)})" if srcs else "") + ": "
                   + "/".join(f"{d} " + "、".join(xs) for d, xs in divs.items())
                   + ("(大人と確かめられた部・階級だけを載せています。全階級の結果は出典を見てください)" if all_first[ev] > len(lst) else ""))
    return out


def llms_uww_medals(ev, ctx):
    """llms-full.txt のオリンピック・世界選手権の回に足す「日本代表のメダル」の1行。無ければ空文字。
    使うのは開催回ページの「日本代表の成績」と同じ ctx["winners"](players.load が「未成年=いいえ」「公開=はい」で選んだ、
    選手ページがある人だけ)の1〜3位。名前と所属だけで、選手ページへのリンクは付けない"""
    import players
    medals = defaultdict(list)
    srcs = []
    rows = sorted(ctx.get("winners", {}).get(ev["id"], []),
                  key=lambda x: (players.style_key(x[1].get("スタイル", "")), players.weight_key(x[1].get("階級", ""))))
    for p, r in rows:
        place = (r.get("成績") or "").strip()
        if place in ("1位", "2位", "3位") and players.is_uww(r):
            medals[place].append(f"{N(r.get('スタイル', ''))}{r.get('階級', '')} {players.pname(p).replace(' ', '').replace(chr(0x3000), '')}")
            if r.get("出典URL") and r["出典URL"].strip() not in srcs:
                srcs.append(r["出典URL"].strip())
    if not medals:
        return ""
    label = {"1位": "金", "2位": "銀", "3位": "銅"}
    return ("  - 日本代表のメダル(世界レスリング連合 UWW の公式結果。選手ページがある人のみ)"
            + (f"(出典: {'、'.join(srcs)})" if srcs else "") + ": "
            + " / ".join(f"{label[k]}{len(medals[k])} " + "、".join(medals[k]) for k in ("1位", "2位", "3位") if medals[k]))


def llms_uww_videos(ev, series_id, ctx):
    """llms-full.txt のオリンピック・世界選手権の回に足す「国際大会の動画(UWW)」の1行。無ければ空文字。
    本数とリンク先は uww_page.year_link と同じ(ページに載せている動画だけ・シニア・同じ年・大会名が完全一致)。
    選手名と動画の題名は書かない"""
    import uww_page
    ev_ja = {"x-olympics": "オリンピック", "x-world-championships": "世界選手権"}[series_id]
    got = uww_page.year_link(ctx.get("root") or ".", ctx, str(ev["year"]), ev=ev_ja)
    if not got:
        return ""
    href, n = got
    return (f"  - 国際大会の動画(世界レスリング連合 UWW の公式 YouTube。日本人選手が出ている動画): "
            f"[{ev['year']}年 国際大会の動画(シニア)]({SITE}{href}) {ev_ja} {n}本")


def llms_full_txt(data, series_list, ctx):
    """llms.txt の詳しい版。大会ごとに、開催回の開催日・会場・動画の本数・ページのURLを並べる"""
    lines = [llms_txt(data, series_list, ctx).rstrip("\n"), "", "## 開催回の一覧(新しい順)",
             "日付は公式の開催日です。公式の開催日を確認中の回は「動画の配信日」と書いています。動画の本数は、いま見られる動画の数です(配信前の枠は「配信予定」として別に数えます)。", ""]
    cnt = watchable_counts(data)
    winners = llms_winners(data, ctx)
    import special_page
    for x in series_list:
        lines.append(f"### {x['name']}")
        lines.append(f"- 大会ページ: {SITE}/events/{x['id']}/")
        for v in sorted(ctx["events_by_series"].get(x["id"], []), key=lambda v: v.get("start") or f"{v['year']}-99", reverse=True):
            if v["id"] not in ctx["slugs"]:
                continue
            when = "中止" if v.get("status") == "cancelled" else (fmt_range(v.get("start"), v.get("end")) if v.get("start") else "日付未確認")
            if v.get("derived") and v.get("start") and v.get("status") != "cancelled":
                # 日付が推定(動画の配信日から作った日付)の回は、開催回のページと同じく「配信日」と書く
                when = f"動画の配信日 {when}(公式の開催日は確認中)"
            if v.get("status") == "scheduled":
                when += "(予定)"
            parts = [when] + ([v["venue"]] if v.get("venue") and not v.get("derived") else []) + [llms_n(cnt["ev"][v["id"]], cnt["ev_up"][v["id"]])]
            if f"/events/{ctx['slugs'][v['id']]}/" in ctx.get("photo_paths", ()):
                parts.append("写真あり")
            lines.append(f"- [{v.get('official_name') or v['name']}]({SITE}/events/{ctx['slugs'][v['id']]}/): " + "・".join(parts))
            # 結果の出典(終わった回だけ。ページの「結果を見る」と同じ判定)と、その回のニュース(見出しと URL だけ)(#280)
            jwf, done = jwf_link(v, view_status(v))
            if jwf and done:
                lines.append(f"  - 結果(日本レスリング協会): {jwf}")
            if v["id"] in winners:
                lines.append(winners[v["id"]])
            if x["id"] in ("x-olympics", "x-world-championships"):
                medal_line = llms_uww_medals(v, ctx)
                if medal_line:
                    lines.append(medal_line)
                uww_line = llms_uww_videos(v, x["id"], ctx)
                if uww_line:
                    lines.append(uww_line)
            sp = special_page.for_event(v["id"])
            if sp:
                lines.append(f"  - 特集: [{sp[1]}]({SITE}{U(sp[0])})")
            for a in ctx.get("news_by_event", {}).get(v["id"], []):
                lines.append(f"  - ニュース: [{a['title']}]({SITE}/news/{a['slug']}/)")
        lines.append("")
    # 歴代優勝者(champions.py。未成年の名前はページと同じく「—」)
    import champions
    lines += champions.llms_lines(ctx, SITE)
    # オリンピックの日本人メダリスト(olympics_page.py)
    import olympics_page
    import sys
    lines += olympics_page.llms_lines(ctx, sys.modules[__name__])
    # ニュース記事(news.json)。要旨は記事の説明文(lead)と同じ文
    arts = ctx.get("news_articles") or []
    if arts:
        lines += ["## ニュース(新しい順)", ""]
        for a in arts:
            lead = a.get("lead") or ""
            lines.append(f"- {a['date']} [{a['title']}]({SITE}/news/{a['slug']}/)" + (f": {lead}" if lead else ""))
        lines.append("")
    # 選手(選手ページを作っている人だけ。未成年・非公開の人は players.load の時点で入っていない)
    pls = ctx.get("players") or []
    if pls:
        import players
        import sys
        bp = sys.modules[__name__]
        lines += ["## 選手(選手ページがある人。ふりがなの五十音順で、ふりがなが無い人は最後)",
                  "成績は日本レスリング協会の入賞者一覧と、世界レスリング連合(UWW)の公式結果によります。入賞者一覧がまだ出ていない大会は、大会速報の結果を入れています(「(速報)」と書いた成績)。所属は選手ごとに1つで、それぞれの大会のときのものとは限りません。", ""]
        for p in sorted(pls, key=lambda p: (p["kana"] or p["name"]).replace(" ", "").replace("\u3000", "")):
            club = N(p["club"])
            parts = [club] if club else []
            best = players.best_result(p, ctx, bp, mark_speed=True)
            if best:
                parts.append(best)
            n_res = len(players.all_results(p, ctx))
            if n_res:
                parts.append(f"大会成績{n_res}件")
            label = p["name"] + (f"({p['kana']})" if p["kana"] else "")
            lines.append(f"- [{label}]({SITE}/players/{p['id']}/)" + (": " + "・".join(parts) if parts else ""))
        lines.append("")
    # 国際大会の動画(年代・年ごとのページ)・技術動画(区分・チャンネルのページ)・書籍。ページに出ている大会名・本数・URL だけ(選手名は足さない)
    import uww_page
    import books
    lines += uww_page.llms_lines(ctx.get("root") or ".", ctx, SITE)
    lines += tech_llms_lines(ctx)
    lines += books.llms_lines(ctx, SITE)
    return "\n".join(lines).rstrip("\n") + "\n"


def tech_llms_lines(ctx):
    """llms-full.txt の「技術動画」の節。区分ごと・チャンネルごとのページの URL と本数(tech_pages と同じ数え方)"""
    t = ctx.get("tech_llms")
    if not t or not t["shown"]:
        return []
    cats, shown, channels = t["cats"], t["shown"], t["channels"]
    lines = [f"## 技術動画(レスリングクラブが公開している技術・トレーニング動画 {len(shown)}本)",
             "区分ごと・チャンネルごとのページがあります。動画はサイトの中(YouTube のプレーヤー)で再生できます。", "",
             f"- 入口のページ: {SITE}/technique/", "", "### 区分ごとのページ"]
    for c in cats:
        n = sum(1 for v in shown if v["cat"] == c["slug"])
        if n:
            lines.append(f"- [{c['name']}の技術動画]({SITE}/technique/{c['slug']}/): 動画{n}本" + (f"。{c['description']}" if c.get("description") else ""))
    if channels:
        lines += ["", "### チャンネルごとのページ"]
        for ch in channels:
            n = sum(1 for v in shown if v["_chslug"] == ch["slug"])
            lines.append(f"- [{ch['name']}]({SITE}/technique/{ch['slug']}/): 動画{n}本" + (f"。{ch['note']}" if ch.get("note") else ""))
    lines.append("")
    return lines


# 404 ページだけで動く小さなスクリプト(#331)。開いた URL の親(/events/kids/2025/ → /events/kids/ → /events/)を
# 下から順に確かめ、本当にあるページ(res.ok)が見つかったら「近いページ」としてリンクを出す。
# 確かめるのは親だけ(開いた URL そのものは出さない)・最大4回まで・自動では移動しない。
NOT_FOUND_JS = """<script>
(function(){
var path=location.pathname,en=/^\\/en(\\/|$)/.test(path),ja=document.getElementById('nf-ja'),eb=document.getElementById('nf-en');
if(en&&ja&&eb)ja.parentNode.insertBefore(eb,ja);
var KNOWN={'/events/':'大会一覧','/players/':'選手一覧','/news/':'ニュース','/photos/':'写真','/technique/':'技術動画','/books/':'書籍','/uww/':'国際大会','/champions/':'歴代優勝者','/olympics/':'オリンピックの日本人メダリスト',
'/en/events/':'Tournaments','/en/players/':'Players','/en/photos/':'Photos','/en/technique/':'Technique videos','/en/uww/':'International','/en/champions/':'Champions','/en/olympics/':'Olympic medalists'};
var seg=path.split('/').filter(Boolean),c=[],i;
for(i=seg.length-1;i>=(en?2:1);i--)c.push('/'+seg.slice(0,i).join('/')+'/');
c=c.slice(0,4);
if(!c.length||!window.fetch)return;
function show(u,t){var n=document.querySelectorAll('.nf-near'),k,a;for(k=0;k<n.length;k++){a=n[k].querySelector('a');a.href=u;a.textContent=t;n[k].hidden=false;}}
function title(html){var d=new DOMParser().parseFromString(html,'text/html'),h=d.querySelector('main h1')||d.querySelector('h1'),t=h?h.textContent:(d.title||'').split('|')[0];
t=(t||'').replace(/\\s+/g,' ').trim();return t.length>60?t.slice(0,60)+'…':t;}
(function next(j){
if(j>=c.length)return;var u=c[j],k=KNOWN[u];
fetch(u,{method:k?'HEAD':'GET',credentials:'same-origin'}).then(function(r){
if(!r.ok)return next(j+1);
if(k)return show(u,k);
return r.text().then(function(x){show(u,title(x)||u);});
}).catch(function(){next(j+1);});
})(0);
})();
</script>"""


def not_found_page(ctx):
    h = head(f"ページが見つかりません / Page not found|{SITE_NAME}", "お探しのページは見つかりませんでした。 The page you are looking for was not found.", "/404.html", "",
             {"@context": "https://schema.org", "@type": "WebPage", "name": "ページが見つかりません"}, ctx["css"], alternates=False)
    h = h.replace('<link rel="canonical" href="https://japanwrestlingchannel.com/404.html">', '<meta name="robots" content="noindex">')
    # 検索欄と、主なページへのリンク(#331)。ステータス 404 と noindex はそのまま。別のページへ自動で移すことはしない
    def block(en):
        x = "e" if en else "j"
        links = ([("/en/events/", "Tournaments"), ("/en/players/", "Players"), ("/en/events/calendar/", "Calendar"), ("/en/", "Home")] if en else
                 [("/events/", "大会一覧"), ("/players/", "選手"), ("/news/", "ニュース"), ("/events/calendar/", "カレンダー"), ("/", "トップ")])
        label = "Search tournaments and wrestlers" if en else "大会名・選手名で検索"
        return (f'<p class="nf-near" hidden><span>{"Nearby page" if en else "近いページ"}</span><a class="elink primary" href="/"></a></p>'
                f'<form class="nf-search" role="search" action="{"/en/" if en else "/"}" method="get">'
                f'<label class="sr" for="nfq-{x}">{label}</label>'
                f'<input id="nfq-{x}" name="q" type="search" autocomplete="off" placeholder="{label}">'
                f'<button type="submit">{"Search" if en else "検索"}</button></form>'
                f'<ul class="nf-links" aria-label="{"Main pages" if en else "主なページ"}">'
                + "".join(f'<li><a class="elink" href="{u}">{t}</a></li>' for u, t in links) + '</ul>')
    h += ('<main id="content" class="wrap page nf"><div id="nf-ja"><h1>ページが見つかりません</h1>'
          '<p class="lead">URLが変わったか、削除された可能性があります。下の検索欄かリンクから探してください。</p>'
          + block(False) + '</div>'
          '<div id="nf-en" lang="en"><h2>Page not found</h2>'
          '<p class="lead">The URL may have changed or the page may have been removed. Try the search box or the links below.</p>'
          + block(True) + '</div></main>' + NOT_FOUND_JS + footer(ctx["as_of"]))
    return h


# ---------------------------------------------------------------- 本体

PAGE_CSS = """
.contact{padding-bottom:44px}
.contact .direct{max-width:640px;margin:4px 0 22px;padding:12px 16px;background:var(--surface);border:1px solid var(--line);border-left:3px solid var(--pink);border-radius:8px}
.contact .direct span{display:block;font-size:12px;color:var(--ink3)}
.contact .direct a{font-size:17px;font-weight:700;text-decoration:none;word-break:break-all}
.cform{max-width:640px;background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:22px 22px 24px}
.cform .field{margin-bottom:18px}
.cform label{display:block;font-weight:700;font-size:14px;margin-bottom:6px}
.cform .req{display:inline-block;margin-left:8px;padding:0 7px;border-radius:4px;background:var(--pink-fill);color:#fff;font-size:11px;font-weight:700;vertical-align:1px}
.cform .fhint{font-size:12px;color:var(--ink3);margin:6px 0}
.cform input[type=text],.cform input[type=email],.cform select,.cform textarea{width:100%;box-sizing:border-box;font:inherit;font-size:16px;padding:11px 13px;border:1px solid var(--surface-2);border-radius:10px;background:var(--bg2);color:var(--ink)}
.cform textarea{min-height:170px;resize:vertical}
.cform input:focus,.cform select:focus,.cform textarea:focus{outline:none;border-color:var(--pink);box-shadow:0 0 0 3px var(--pink-tint)}
.cform button{display:block;width:100%;margin-top:14px;padding:13px;border:0;border-radius:999px;background:var(--pink-fill);color:#fff;font:inherit;font-size:16px;font-weight:700;cursor:pointer}
.cform button:hover{filter:brightness(1.12)}
.cform button:disabled{opacity:.6;cursor:wait}
.cform .hp{position:absolute;left:-9999px}
.cresult{display:none;margin-top:14px;padding:12px 14px;border-radius:8px;font-size:14px}
.cresult.ok{display:block;background:#12301f;border:1px solid #2f6b47}
:root[data-theme="light"] .cresult.ok{background:#e6f4ea;border-color:#9ccfab}
.cresult.ng{display:block;background:var(--st-cancel-bg);border:1px solid var(--st-cancel)}
@media (max-width:520px){.cform{padding:18px 14px 20px}}
.nf{padding-bottom:44px}
.nf #nf-en{margin-top:36px;padding-top:8px;border-top:1px solid var(--line)}
.nf #nf-en:first-child{margin-top:0;padding-top:0;border-top:0}
.nf #nf-en:first-child+#nf-ja{margin-top:36px;padding-top:8px;border-top:1px solid var(--line)}
.nf-near{display:flex;flex-wrap:wrap;align-items:center;gap:8px 12px;max-width:640px;margin:16px 0 0;padding:12px 16px;background:var(--surface);border:1px solid var(--line);border-left:3px solid var(--pink);border-radius:8px}
.nf-near[hidden]{display:none}
.nf-near span{font-size:13px;font-weight:700;color:var(--ink2)}
.nf-near .elink{display:inline-flex;align-items:center;min-height:44px;box-sizing:border-box;overflow-wrap:anywhere}
.nf-search{display:flex;gap:8px;max-width:640px;margin:16px 0 0}
.nf-search input{flex:1;min-width:0;box-sizing:border-box;font:inherit;font-size:16px;padding:11px 13px;border:1px solid var(--surface-2);border-radius:10px;background:var(--bg2);color:var(--ink)}
.nf-search input:focus{outline:none;border-color:var(--pink);box-shadow:0 0 0 3px var(--pink-tint)}
.nf-search button{flex:0 0 auto;min-height:44px;padding:0 22px;border:0;border-radius:999px;background:var(--pink-fill);color:#fff;font:inherit;font-size:15px;font-weight:700;cursor:pointer}
.nf-search button:hover{filter:brightness(1.12)}
.nf-links{display:flex;flex-wrap:wrap;gap:8px;list-style:none;margin:16px 0 0;padding:0}
.nf-links .elink{display:inline-flex;align-items:center;min-height:44px;box-sizing:border-box}
.page{padding-top:18px}
.policy{padding-bottom:44px}
.policy .upd{font-size:13px;color:var(--ink3);margin:0 0 8px}
.policy h2{font-size:18px;font-weight:700;margin:28px 0 8px;padding-left:10px;border-left:3px solid var(--pink)}
.policy p,.policy ul{max-width:70ch}
.policy li{margin:0 0 8px}
.ptable{border-collapse:collapse;font-size:14px;margin:4px 0 12px;max-width:70ch;width:100%}
.ptable th,.ptable td{border:1px solid var(--line);padding:8px 10px;text-align:left;vertical-align:top}
.ptable th{background:var(--surface);font-weight:700}
.crumbs ol{list-style:none;margin:0 0 14px;padding:0;display:flex;flex-wrap:wrap;gap:4px;font-size:12px;color:var(--ink3)}
.crumbs li+li::before{content:"/";margin-right:4px;color:var(--line)}
/* 文字だけの小さなリンクは、上下に押せる範囲を広げる(並びは変わらない) */
.crumbs a{color:var(--ink2);text-decoration:none;padding:7px 0}.crumbs a:hover{color:var(--pink)}
.page h1{font-size:28px;font-weight:700;line-height:1.35;margin:0 0 8px;letter-spacing:.03em}
.page h1 .yr-h{font-family:var(--num);font-weight:600;font-size:1.25em;color:var(--pink);letter-spacing:.02em}
.lead{color:var(--ink2);margin:0 0 14px;max-width:70ch}
.page .facts{font-size:14px;margin-bottom:6px}
.page .facts .calm{margin-left:8px;font-size:12px;color:var(--ink3);white-space:nowrap}
.page .vgroup h3{margin:0 0 8px;font-size:16px;font-weight:700;display:flex;align-items:baseline;gap:8px;flex-wrap:wrap}
.page .vgroup h3 small{font-weight:400;color:var(--ink3);font-size:12px}
.vgroup{margin-top:26px}
.page .ev-anchor>h2.vh{margin:26px 0 0}
.ev-anchor>h2.vh+.vgroup{margin-top:12px}
.related{margin-top:28px}
.related h2{font-size:18px;margin:0 0 10px}
.rel-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:12px 24px}
.related h3{font-size:14px;margin:0 0 6px;color:var(--ink2)}
.related .rel-v{font-size:12px;color:var(--ink3);margin:-2px 0 6px}
.related ul{list-style:none;margin:0;padding:0}
.related li{display:flex;justify-content:space-between;gap:10px;padding:7px 0;border-top:1px solid var(--line);font-size:14px}
.related li small{flex:0 0 auto;color:var(--ink3);font-size:12px}
a.yr{text-decoration:none}
.yr[aria-current] .dot{width:24px;height:24px;margin:2px auto;background:linear-gradient(120deg,var(--grad-a),var(--grad-b));box-shadow:0 0 0 3px var(--pink)}
.yr[aria-current] .y{color:var(--pink)}
.yr.off{cursor:default;opacity:.55}
.rail{margin:14px 0 4px;scrollbar-width:thin}
/* 横に動く帯の端のぼかし(続きがある側だけ。site_js.py の window.__edge が fade-l・fade-r を付ける。#330) */
.rail.fade-l,.rail.fade-r,.brand .topnav.fade-l,.brand .topnav.fade-r{-webkit-mask-image:linear-gradient(90deg,var(--fl,#000),#000 24px,#000 calc(100% - 24px),var(--fr,#000));mask-image:linear-gradient(90deg,var(--fl,#000),#000 24px,#000 calc(100% - 24px),var(--fr,#000))}
.rail.fade-l,.brand .topnav.fade-l{--fl:transparent}
.rail.fade-r,.brand .topnav.fade-r{--fr:transparent}
.more-box{margin-top:28px;background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:12px 16px}
.more-box summary{cursor:pointer;font-weight:700}
.more-box .facts{margin-top:12px}
.sources .url{display:block;color:var(--ink3);font-size:11px}
.sources li+li{margin-top:6px}
.elinks{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0 0}
.elink{display:inline-block;padding:8px 18px;border:1px solid var(--pink-line);border-radius:999px;color:var(--pink);text-decoration:none;font-size:14px;font-weight:700}
.elink:hover{border-color:var(--pink)}
.elink.primary{background:var(--pink-fill);border-color:var(--pink-fill);color:#fff}
.elink.primary:hover{filter:brightness(1.12)}
.tosearch-line{margin:26px 0 0;font-size:13px}
.tosearch-line a,.page .facts dd a{padding:6px 0}
.page .section{margin-top:24px}
.page .aliases{margin:0 0 6px}
.occ{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:6px}
.occ a,.occ .off>div{display:grid;grid-template-columns:72px 1fr auto;gap:12px;align-items:center;padding:12px 14px;border-radius:var(--card-r);transition:background .15s,border-color .15s;background:var(--surface);border:1px solid var(--line);color:var(--ink);text-decoration:none}
.occ a:hover{border-color:var(--line-hi);background:var(--surface-2)}
.occ .off>div{opacity:.6}
.occ .oy{font-family:var(--num);font-weight:600;font-size:26px;line-height:1;color:var(--pink)}
.occ .off .oy{color:var(--ink3)}
.occ .ob{min-width:0;display:flex;flex-direction:column}
.occ .od{font-size:14px}
.occ .ov{font-size:12px;color:var(--ink3)}
.occ .on{font-size:12px;color:var(--ink3);white-space:nowrap}
.occ .on .num{font-size:18px;color:var(--ink);margin-right:1px}
.slist-static a{grid-template-columns:1fr auto}
.slist-static .sname{font-weight:700}
.slist-static .tag{margin-left:4px}
.egrid{list-style:none;margin:6px 0 0;padding:0;display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:26px 16px}
.egrid .tile .tt{font-weight:700;font-size:14.5px}
.egrid .tile .tm{display:flex;flex-wrap:wrap;align-items:center;gap:4px 8px;margin-top:4px}
.egrid .tile .tm .num{font-size:16px}
.egrid .thumb .ph{font-size:13px}
.egrid .pmark{position:absolute;top:7px;right:8px;z-index:2;font-size:12px;line-height:1;background:rgba(0,0,0,.55);border-radius:4px;padding:4px 6px}
@media (max-width:980px){.egrid{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media (max-width:640px){.egrid{grid-template-columns:repeat(2,minmax(0,1fr));gap:20px 10px}.egrid .tile .tt{font-size:13.5px}}
.chlist{list-style:none;margin:0 0 30px;padding:0;display:flex;flex-direction:column;gap:6px}
.chlist a{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:14px 16px;border-radius:10px;background:var(--surface);border:1px solid var(--line);color:var(--ink);text-decoration:none}
.chlist a:hover{border-color:var(--line-hi);background:var(--surface-2)}
.chlist .cn{font-weight:700;min-width:0}
.chlist .cm{font-size:12px;color:var(--ink3);display:flex;align-items:center;gap:8px;white-space:nowrap;flex:0 0 auto}
.chlist .cm .num{font-size:16px;color:var(--ink);font-family:var(--num)}
@media (max-width:520px){
  .page .catcards{grid-template-columns:repeat(2,minmax(0,1fr));gap:6px}
  .page .catcards a{padding:10px 12px;gap:2px}
  .page .catcards .cn{font-size:14px}
  .page .catcards .cd{display:none}
  .page .catcards .cc .num{font-size:18px}
  .chlist a{flex-direction:column;align-items:flex-start;gap:6px}
  .chlist .cm{white-space:normal}
}
.v .ch{color:var(--ink2);text-decoration:none}
.v .chlabel{font-size:11px;color:var(--ink2);border:1px solid var(--line);border-radius:4px;padding:0 6px}
.v .ch:hover{color:var(--pink)}
.v .catlink{font-size:11px;border:1px solid var(--pink-line);color:var(--pink-deep);border-radius:4px;padding:0 7px;text-decoration:none}
.v .catlink:hover{border-color:var(--pink)}
.catnav{display:flex;gap:6px;overflow-x:auto;padding:4px 2px 10px;margin:4px 0 8px;scrollbar-width:thin}
.catnav a{flex:0 0 auto;display:inline-flex;align-items:baseline;gap:5px;font-size:13px;color:var(--ink);text-decoration:none;border:1px solid var(--line);border-radius:999px;padding:6px 14px;background:var(--surface)}
.catnav a b{font-family:var(--num);font-weight:600;font-size:15px;color:var(--ink3)}
.catnav a:hover{border-color:var(--pink)}
.catnav a[aria-current]{background:var(--pink-fill);border-color:var(--pink-fill);color:#fff}
.catnav a[aria-current] b{color:#fff}
.catcards{list-style:none;margin:10px 0 10px;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:8px}
.catcards a{display:flex;flex-direction:column;gap:4px;height:100%;padding:14px 16px;border-radius:12px;background:var(--surface);border:1px solid var(--line);color:var(--ink);text-decoration:none;border-top:3px solid var(--pink)}
.catcards a:hover{border-color:var(--line-hi);background:var(--surface-2)}
.catcards .cn{font-weight:700;font-size:16px}
.catcards .cd{font-size:12px;color:var(--ink3);line-height:1.55;flex:1}
.catcards .cc{font-size:12px;color:var(--ink3)}
.catcards .cc .num{font-size:20px;color:var(--pink);margin-right:2px}
.page h2.vh{margin:0 0 8px;font-size:17px;font-weight:700;display:flex;align-items:baseline;gap:8px;flex-wrap:wrap}
.page h2.vh small{font-weight:400;color:var(--ink3);font-size:12px}
.v .thumb img{width:100%;height:100%}
@media (max-width:760px){
  .page h1{font-size:22px}
  .logo-type{font-size:21px;white-space:nowrap}
  .page .facts{grid-template-columns:max-content 1fr}
  .page .facts dt{margin-top:0}
  .occ a,.occ .off>div{grid-template-columns:56px 1fr auto;gap:10px;padding:10px 12px}
  .occ .oy{font-size:22px}
}
/* seo: 大会(シリーズ)ページ(#319)。頭(英字+大きい題+数字の帯)・最新の開催回・入口のボタン・年表・ニュース */
.sx-hero{margin:4px 0 0;padding:0 0 24px;border-bottom:1px solid var(--line)}
.sx-eye{display:flex;flex-wrap:wrap;align-items:center;gap:6px 8px;margin:0 0 6px}
.sx-en{margin-right:4px;font-family:var(--num);font-weight:600;font-size:14px;letter-spacing:.18em;line-height:1.3;color:var(--pink)}
.page .sx-hero h1{font-size:clamp(28px,4.2vw,46px);font-weight:900;line-height:1.25;letter-spacing:.01em;margin:0 0 12px;text-wrap:balance;overflow-wrap:anywhere}
.sx-hero .lead{margin:0 0 8px}
.sx-hero .aliases{margin:0}
.sx-stats{display:flex;flex-wrap:wrap;gap:14px 30px;margin:20px 0 0;padding:0}
.sx-stats>div{min-width:0;padding-left:14px;border-left:1px solid var(--line-hi)}
.sx-stats dt{font-size:12px;line-height:1.5;color:var(--ink3)}
.sx-stats dd{margin:0;font-size:13px;line-height:1.2;color:var(--ink2);white-space:nowrap}
.sx-stats dd .num{font-size:38px;line-height:1.05;color:var(--ink);margin-right:2px}
.sx-stats .sx-to{margin:0 3px;font-family:var(--num);font-size:26px;color:var(--ink3)}
.page .sx-sec{margin-top:38px;scroll-margin-top:96px}
.sx-anchor{scroll-margin-top:96px}
.page .sx-h{font-size:22px;font-weight:900;letter-spacing:.01em;line-height:1.35;margin:0 0 14px;overflow-wrap:anywhere}
.sx-h[data-en]::before{content:attr(data-en);display:block;font-family:var(--num);font-weight:600;font-size:14px;letter-spacing:.18em;line-height:1.3;color:var(--pink)}
.sx-feat{display:grid;grid-template-columns:minmax(0,480px) minmax(0,1fr);gap:28px;align-items:center}
.sx-cover{position:relative;display:block;aspect-ratio:16/9;overflow:hidden;border:1px solid var(--line);border-radius:12px;background:linear-gradient(135deg,var(--navy),var(--navy-2));text-decoration:none}
.sx-cover .sx-cy{position:absolute;inset:0;display:grid;place-items:center;padding-top:.06em;font-family:var(--num);font-weight:600;font-size:clamp(88px,19vw,150px);line-height:1;letter-spacing:.03em;color:var(--on-navy)}
.sx-cover .sx-cy::after{content:"";position:absolute;left:50%;bottom:14%;width:56px;height:4px;margin-left:-28px;border-radius:2px;background:var(--pink-fill)}
.sx-cover img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;display:block}
.sx-fb{min-width:0}
.sx-fy{display:flex;flex-wrap:wrap;align-items:baseline;gap:2px 6px;margin:0;font-size:15px;font-weight:700;color:var(--ink2)}
.sx-fy .num{font-size:60px;line-height:1;color:var(--pink)}
.sx-fy .badge{margin-left:6px;vertical-align:0;align-self:center}
.sx-fb h3{margin:6px 0 10px;font-size:19px;font-weight:900;line-height:1.45;overflow-wrap:anywhere}
.page .sx-fb .facts{margin:0;font-size:14px;gap:5px 16px}
.page .sx-fb .facts .calm{margin-left:0;white-space:normal}
.sx-fb .elinks{margin-top:18px}
.sx-fb .elink{display:inline-flex;align-items:center;min-height:44px;box-sizing:border-box;padding:9px 22px}
.sx-next{display:flex;flex-wrap:wrap;align-items:center;gap:6px 12px;min-height:48px;box-sizing:border-box;margin:20px 0 0;padding:11px 16px;border:1px solid var(--line);border-left:3px solid var(--pink);border-radius:8px;background:var(--surface);color:var(--ink);font-size:14px;text-decoration:none}
a.sx-next:hover{border-color:var(--line-hi);border-left-color:var(--pink);background:var(--surface-2)}
.sx-next .badge{margin-left:0;vertical-align:0}
.sx-newer{margin:0 0 14px;font-size:14px;line-height:1.7;color:var(--ink2)}
.sx-next .sx-go{margin-left:auto;font-size:13px;font-weight:700;color:var(--pink);white-space:nowrap}
.sx-doors{display:flex;flex-wrap:wrap;gap:8px;margin:26px 0 0}
.sx-doors a{display:inline-flex;align-items:center;gap:7px;min-height:44px;box-sizing:border-box;padding:8px 18px;border:1px solid var(--line-hi);border-radius:999px;background:var(--surface);color:var(--ink);font-size:14px;font-weight:700;line-height:1.4;text-decoration:none}
.sx-doors a:hover{border-color:var(--pink);color:var(--pink)}
.sx-doors a.main{background:var(--pink-fill);border-color:var(--pink-fill);color:#fff}
.sx-doors a.main:hover{filter:brightness(1.12);color:#fff}
.sx-doors a .num{font-size:17px;line-height:1;color:var(--ink3)}
.sx-tl{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}
.sx-tl a,.sx-tl .off>div{display:grid;grid-template-columns:52px minmax(0,1fr) auto;gap:10px;align-items:center;height:100%;min-height:62px;box-sizing:border-box;padding:9px 12px;border:1px solid var(--line);border-radius:var(--card-r);background:var(--surface);color:var(--ink);text-decoration:none;transition:background .15s,border-color .15s}
.sx-tl a:hover{border-color:var(--line-hi);background:var(--surface-2)}
.sx-tl .off>div{opacity:.6}
.sx-tl .oy{font-family:var(--num);font-weight:600;font-size:26px;line-height:1;color:var(--pink)}
.sx-tl .off .oy{color:var(--ink3)}
.sx-tl .ob{min-width:0;display:flex;flex-direction:column;gap:1px}
.sx-tl .od{font-size:13px;line-height:1.5}
.sx-tl .od .badge{margin-left:5px;vertical-align:1px}
.sx-tl .ov{font-size:12px;line-height:1.5;color:var(--ink3);overflow-wrap:anywhere}
.sx-tl .on{font-size:11px;color:var(--ink3);white-space:nowrap;text-align:right}
.sx-tl .on .num{font-size:18px;color:var(--ink);margin-right:1px}
.sx .about-series{margin-top:38px}
.sx .about-series h2{font-size:22px;font-weight:900;letter-spacing:.01em}
.sx-nl{list-style:none;margin:0;padding:0;border-top:1px solid var(--line)}
.sx-nl a{display:grid;grid-template-columns:104px minmax(0,1fr);gap:12px;align-items:baseline;min-height:48px;box-sizing:border-box;padding:12px 2px;border-bottom:1px solid var(--line);color:var(--ink);text-decoration:none}
.sx-nl time{font-family:var(--num);font-weight:600;font-size:18px;letter-spacing:.02em;line-height:1.3;color:var(--ink3)}
.sx-nl span{font-size:15px;font-weight:700;line-height:1.55;overflow-wrap:anywhere}
.sx-nl a:hover span{color:var(--pink)}
@media (max-width:980px){.sx-tl{grid-template-columns:repeat(2,minmax(0,1fr))}.sx-feat{grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:20px}}
@media (max-width:640px){
  .sx-hero{padding-bottom:20px}
  .sx-stats{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px 12px}
  .sx-stats dd .num{font-size:32px}
  .sx-stats .sx-to{font-size:22px;margin:0 2px}
  .page .sx-sec,.sx .about-series{margin-top:32px}
  .page .sx-h,.sx .about-series h2{font-size:20px}
  .sx-feat{grid-template-columns:minmax(0,1fr);gap:14px}
  .sx-fy .num{font-size:50px}
  .sx-fb .elink{flex:1 1 100%;justify-content:center;text-align:center}
  .sx-next .sx-go{margin-left:0;flex-basis:100%}
  .sx-doors a{padding:8px 15px;font-size:13.5px}
  .sx-doors a.main{flex:1 1 100%;justify-content:center;text-align:center}
  .sx-tl{grid-template-columns:minmax(0,1fr);gap:6px}
  .sx-nl a{grid-template-columns:minmax(0,1fr);gap:0}
}
/* seo: 大会一覧(#319)。大会ページと同じ頭・入口・見出しに、種別ごとの一覧 */
.ix-plate{display:grid;place-items:center;background:linear-gradient(135deg,var(--navy),var(--navy-2))}
.ix-plate .num{font-size:clamp(44px,6vw,64px);line-height:1;color:var(--on-navy);letter-spacing:.03em}
.sx-tl.ix-list a{grid-template-columns:minmax(0,1fr) auto}
.ix-list .ix-n{font-size:14.5px;font-weight:700;line-height:1.5;overflow-wrap:anywhere}
.ix-list .ix-n .pmark{margin-left:6px;font-size:12px}
/* aio: 開催回ページ(頭・要点の箱・掲載している優勝者。#314) */
.ev-hero{position:relative;margin:2px 0 0;padding:22px 24px 20px;background:linear-gradient(135deg,var(--surface),var(--bg2));border:1px solid var(--line);border-radius:12px;overflow:hidden}
.ev-hero::before{content:"";position:absolute;left:0;right:0;top:0;height:3px;background:var(--pink-fill)}
.ev-eyebrow{display:flex;flex-wrap:wrap;align-items:baseline;gap:2px 12px;margin:0 0 6px;font-size:13px;line-height:1.4}
.ev-eyebrow .ev-en{font-family:var(--num);font-weight:600;font-size:15px;letter-spacing:.16em;color:var(--pink)}
.ev-eyebrow a{color:var(--ink2);text-decoration:none;font-weight:700;padding:6px 0}
.ev-eyebrow a::after{content:" ›";color:var(--ink3)}
.ev-eyebrow a:hover{color:var(--pink)}
.page .ev-hero h1{font-size:34px;font-weight:900;line-height:1.3;letter-spacing:.01em;margin:0 0 10px}
.ev-hero .lead{margin:0;max-width:60em}
.ev-key{display:flex;flex-wrap:wrap;gap:1px;margin:16px 0 0;background:var(--line);border:1px solid var(--line);border-radius:var(--card-r);overflow:hidden}
.ev-k{flex:1 1 180px;min-width:0;padding:10px 14px 11px;background:var(--bg2)}
.ev-k.full{flex-basis:100%}
.ev-k dt{font-size:11.5px;color:var(--ink3);letter-spacing:.06em}
.ev-k dd{margin:2px 0 0;font-size:16px;font-weight:700;line-height:1.5;word-break:break-word}
.ev-k dd a{font-weight:700}
.ev-k dd .calm{display:inline-block;padding:4px 0;font-size:12px;font-weight:400;color:var(--ink3);white-space:nowrap}
.ev-k .sessions{list-style:none;margin:0;padding:0;font-size:14px;font-weight:500}
.ev-jump{display:flex;gap:6px;overflow-x:auto;margin:14px 0 0;padding:2px 2px 4px;scrollbar-width:thin}
.ev-jump a{flex:0 0 auto;display:inline-flex;align-items:center;gap:5px;min-height:36px;box-sizing:border-box;padding:6px 14px;border:1px solid var(--line);border-radius:999px;background:var(--bg2);color:var(--ink);font-size:13px;text-decoration:none}
.ev-jump a b{font-family:var(--num);font-weight:600;font-size:14px;line-height:1;color:var(--ink3)}
.ev-jump a:hover{border-color:var(--pink)}
.ev-anchor,.ev-champs,#ev-news,#related,#sources{scroll-margin-top:84px}
.ev-champs{position:relative;margin-top:22px}
/* site: 結果(速報)の欄の出典の行と、部ごとの要約の文(#359) */
.event-results .rs-src{margin:0 0 6px;font-size:13px;line-height:1.7;color:var(--ink2)}
.event-results .rs-src a{padding:4px 0}
.event-results .rs-sum{margin:2px 0 6px;font-size:15px;line-height:1.7;max-width:60em}
.wc-head{display:flex;flex-wrap:wrap;align-items:baseline;gap:2px 14px;margin:0 0 10px}
.page .wc-head h2{margin:0;padding-left:10px;border-left:3px solid var(--pink);font-size:19px;font-weight:700;letter-spacing:.04em}
.wc-head h2 small{margin-left:4px;font-weight:400;font-size:12px;color:var(--ink3);letter-spacing:0}
.wc-head .hint{margin:0}
.wc-head .hint a{padding:6px 2px;white-space:nowrap}
.wc-r,.wc-tabs{display:none}
.wc-cols{display:grid;grid-template-columns:repeat(auto-fit,minmax(270px,1fr));gap:12px}
.wc-col{min-width:0;padding:10px 14px 4px;background:var(--surface);border:1px solid var(--line);border-radius:var(--card-r)}
.wc-col h3{margin:0 0 6px;font-size:14px;font-weight:700;color:var(--ink2)}
.wc-col ul{list-style:none;margin:0;padding:0}
.wc-col li{display:grid;grid-template-columns:54px minmax(0,1fr);gap:8px;align-items:baseline;padding:6px 0;border-top:1px solid var(--line);font-size:14.5px;line-height:1.5}
.wc-w{font-family:var(--num);font-weight:600;font-size:18px;line-height:1.2;color:var(--pink);white-space:nowrap}
.wc-n{display:block;word-break:break-word}
.wc-n a{font-weight:700;color:var(--ink);text-decoration:none;padding:4px 0}
.wc-n a:hover{color:var(--pink);text-decoration:underline}
.wc-n small{margin-left:6px;font-size:12px;color:var(--ink3)}
/* スタイルが1つだけの回は、階級を横に並べる */
.wc-cols.one .wc-col ul{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));column-gap:28px}
.ev-champs .more-box{margin-top:12px}
/* 結果と動画をつなぐボタン(#364。優勝者の表・選手の年表・「階級から探す」。video_titles.py) */
.wc-p{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:4px 10px;min-width:0}
.vgos{display:flex;flex-wrap:wrap;gap:6px}
.vgo{position:relative;display:inline-flex;align-items:center;gap:5px;min-height:34px;box-sizing:border-box;padding:4px 12px;border:1px solid var(--pink-line);border-radius:999px;background:var(--bg2);color:var(--ink);font-size:12.5px;font-weight:700;line-height:1.3;text-decoration:none;white-space:nowrap}
.vgo:hover{border-color:var(--pink)}
.vgo-i{color:var(--pink);font-size:10px}
.vgo-x{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.v .vk{margin:0 0 2px;font-size:13px;font-weight:700;line-height:1.5;color:var(--pink)}
.cidx{margin:12px 0 0;padding:12px 14px 14px;background:var(--surface);border:1px solid var(--line);border-radius:var(--card-r)}
.page .cidx h3{margin:0 0 8px;font-size:15px;font-weight:700}
.cidx h3 small{margin-left:8px;font-size:12px;font-weight:400;color:var(--ink3)}
.cidx dl{display:grid;gap:8px;margin:0}
.cidx dl>div{display:grid;grid-template-columns:150px minmax(0,1fr);gap:4px 12px;align-items:center}
.cidx dt{font-size:13px;font-weight:700;color:var(--ink2)}
.cidx dd{display:flex;flex-wrap:wrap;gap:6px;margin:0}
.cidx dd a{position:relative;display:inline-flex;align-items:center;justify-content:center;min-width:52px;min-height:36px;box-sizing:border-box;padding:2px 8px;border:1px solid var(--line-hi);border-radius:999px;background:var(--bg2);color:var(--ink);font-family:var(--num);font-weight:600;font-size:18px;line-height:1.2;text-decoration:none}
.cidx dd a small{margin-left:1px;font-size:13px;color:var(--ink3)}
.cidx dd a:hover{border-color:var(--pink)}
@media (max-width:760px){
  .ev-hero{padding:16px 14px 14px;border-radius:10px}
  .page .ev-hero h1{font-size:24px}
  .ev-hero .lead{font-size:14px}
  .ev-k{flex:1 1 40%;padding:8px 12px 9px}
  .ev-k.w{flex-basis:100%}
  .ev-k dd{font-size:15px}
  .ev-anchor,.ev-champs,#ev-news,#related,#sources{scroll-margin-top:150px}
  /* スタイルの切り替え:ラジオボタンは見えない形で残す(キーボードで選べる)。選んだスタイルの列だけを見せる */
  .wc-r{display:block;position:absolute;top:40px;left:0;width:1px;height:1px;margin:0;opacity:0;pointer-events:none}
  .wc-tabs{display:flex;flex-wrap:wrap;gap:4px;margin:0 0 8px}
  .wc-tabs label{flex:1 1 auto;display:flex;align-items:center;justify-content:center;gap:6px;min-height:44px;box-sizing:border-box;padding:4px 8px;border:1px solid var(--line);border-radius:999px;background:var(--surface);color:var(--ink2);font-size:13px;white-space:nowrap;font-weight:700;cursor:pointer}
  .wc-tabs label small{font-family:var(--num);font-weight:600;font-size:15px;color:var(--ink3)}
  .wc-r~.wc-cols{display:block}
  .wc-r~.wc-cols .wc-col{display:none}
  .wc-r~.wc-cols .wc-col h3{position:absolute;width:1px;height:1px;margin:-1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
  #wc-1:checked~.wc-cols .wc-col:nth-child(1),#wc-2:checked~.wc-cols .wc-col:nth-child(2),#wc-3:checked~.wc-cols .wc-col:nth-child(3),#wc-4:checked~.wc-cols .wc-col:nth-child(4),#wc-5:checked~.wc-cols .wc-col:nth-child(5),#wc-6:checked~.wc-cols .wc-col:nth-child(6),#wc-7:checked~.wc-cols .wc-col:nth-child(7),#wc-8:checked~.wc-cols .wc-col:nth-child(8){display:block}
  #wc-1:checked~.wc-tabs label:nth-child(1),#wc-2:checked~.wc-tabs label:nth-child(2),#wc-3:checked~.wc-tabs label:nth-child(3),#wc-4:checked~.wc-tabs label:nth-child(4),#wc-5:checked~.wc-tabs label:nth-child(5),#wc-6:checked~.wc-tabs label:nth-child(6),#wc-7:checked~.wc-tabs label:nth-child(7),#wc-8:checked~.wc-tabs label:nth-child(8){background:var(--pink-fill);border-color:var(--pink-fill);color:#fff}
  #wc-1:checked~.wc-tabs label:nth-child(1) small,#wc-2:checked~.wc-tabs label:nth-child(2) small,#wc-3:checked~.wc-tabs label:nth-child(3) small,#wc-4:checked~.wc-tabs label:nth-child(4) small,#wc-5:checked~.wc-tabs label:nth-child(5) small,#wc-6:checked~.wc-tabs label:nth-child(6) small,#wc-7:checked~.wc-tabs label:nth-child(7) small,#wc-8:checked~.wc-tabs label:nth-child(8) small{color:#fff}
  #wc-1:focus-visible~.wc-tabs label:nth-child(1),#wc-2:focus-visible~.wc-tabs label:nth-child(2),#wc-3:focus-visible~.wc-tabs label:nth-child(3),#wc-4:focus-visible~.wc-tabs label:nth-child(4),#wc-5:focus-visible~.wc-tabs label:nth-child(5),#wc-6:focus-visible~.wc-tabs label:nth-child(6),#wc-7:focus-visible~.wc-tabs label:nth-child(7),#wc-8:focus-visible~.wc-tabs label:nth-child(8){outline:2px solid var(--pink);outline-offset:2px}
  .wc-col{padding:6px 12px 2px}
  .wc-col ul,.wc-cols.one .wc-col ul{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));column-gap:14px}
  .wc-col li{grid-template-columns:46px minmax(0,1fr);gap:4px;font-size:14px}
  .wc-col li:nth-child(-n+2){border-top:0}
  .wc-w{font-size:15.5px}
  .wc-n small{display:block;margin-left:0;line-height:1.35}
  .wc-cols.wc-v .wc-col ul{grid-template-columns:minmax(0,1fr)}
  .wc-cols.wc-v .wc-col li:nth-child(2){border-top:1px solid var(--line)}
  .wc-cols.wc-v .wc-col li{align-items:center}
  .wc-v .wc-p{gap:4px 6px}
  .wc-v .vgos{gap:4px}
  .vgo{min-height:40px;padding:4px 10px;font-size:12px;gap:4px}
  .cidx{padding:12px}
  .cidx dl{gap:12px}
  .cidx dl>div{grid-template-columns:minmax(0,1fr)}
  .cidx dd a{min-width:48px;min-height:42px}
}
"""


def extract_css(index_path):
    with open(index_path, encoding="utf-8") as f:
        src = f.read()
    m = re.search(r"<style>(.*?)</style>", src, re.S)
    import players
    import calendar_page
    import photo_gallery
    import champions
    import uww_page
    import news
    import books
    return (m.group(1) if m else "") + books.BOOK_CSS + PAGE_CSS + players.PLAYER_CSS + calendar_page.CAL_CSS + photo_gallery.PHOTO_CSS + champions.CHAMP_CSS + uww_page.UWW_CSS + news.NEWS_CSS + __import__("special_page").SPECIAL_CSS + __import__("olympics_page").OLY_CSS


# AI の学習用のクローラーは断り、検索・引用用のクローラーと検索エンジンは受け入れる(Issue #23。運営者が決めた方針)。
# 写真は撮影者の方針で AI の学習に使えないので、学習用のクローラーにはサイト全体を見せない。
# 守るかどうかは各社しだいで、強制する力はない。Cloudflare の「AI クローラーのブロック」とは別のしくみ
AI_TRAINING_BOTS = [
    ("GPTBot", "OpenAI の学習用"),
    ("Google-Extended", "Google の AI(Gemini)の学習用。Google 検索には影響しない"),
    ("ClaudeBot", "Anthropic の学習用"),
    ("anthropic-ai", "Anthropic の学習用(古い名前)"),
    ("CCBot", "Common Crawl。多くの AI の学習に使われる"),
    ("Applebot-Extended", "Apple の AI の学習用。Apple の検索には影響しない"),
    ("Meta-ExternalAgent", "Meta の AI の学習用"),
    ("Bytespider", "ByteDance の AI の学習用"),
    ("cohere-ai", "Cohere の学習用"),
]


def robots_txt():
    """robots.txt。検索・引用用(OAI-SearchBot・ChatGPT-User・Claude-SearchBot・Claude-User・PerplexityBot など)と
    ふつうの検索エンジンは、下の「User-agent: *」で受け入れる"""
    out = ["# Search engines and AI search/citation are welcome. Use for AI training is not permitted",
           "# (the photos are copyrighted by the photographer and must not be used for AI training)."]
    for bot, _ in AI_TRAINING_BOTS:
        out += ["", f"User-agent: {bot}", "Disallow: /"]
    out += ["", "User-agent: *", "Allow: /", "", f"Sitemap: {SITE}/sitemap.xml", ""]
    return "\n".join(out)


TITLE_RE = re.compile(r"<title>(.*?)</title>", re.S)
DESC_RE = re.compile(r'<meta name="description" content="([^"]*)"')


def duplicate_meta(all_pages):
    """title と description が、ほかのページと同じになっているページを探す(Issue #25)。
    同じだと検索エンジンがページの違いを見分けにくいので、ビルドのときに知らせる(止めはしない)"""
    out = {}
    for lang, pages in all_pages:
        pre = "/en" if lang == "en" else ""
        for kind, rx in (("title", TITLE_RE), ("description", DESC_RE)):
            seen = defaultdict(list)
            for path, doc, _ in pages:
                m = rx.search(doc)
                if m and m.group(1).strip():
                    seen[html.unescape(m.group(1).strip())].append(pre + path)
            dups = [{"value": v, "pages": sorted(ps)} for v, ps in seen.items() if len(ps) > 1]
            out[f"{kind}_{lang}"] = sorted(dups, key=lambda d: (-len(d["pages"]), d["value"]))
    return out


def build(root=HERE, inline_css=False, only=None):
    with open(os.path.join(root, "data.json"), encoding="utf-8") as f:
        data = json.load(f)
    tech = data.get("tech", {"channels": []})
    css_text = extract_css(os.path.join(root, "index.html"))
    os.makedirs(os.path.join(root, "assets"), exist_ok=True)
    with open(os.path.join(root, "assets", "site.css"), "w", encoding="utf-8") as f:
        f.write(css_text)
    video_player.write_asset(root)
    site_js.write_asset(root, GA_ID)
    import calendar_page
    calendar_page.write_asset(root)
    # CSSの中身が変わるたびにURLの末尾(?v=…)も変わるので、ブラウザやCloudflareに古いCSSが残らない
    import hashlib
    ver = hashlib.md5(css_text.encode("utf-8")).hexdigest()[:8]
    css = f"<style>{css_text}</style>" if inline_css else f'<link rel="stylesheet" href="/assets/site.css?v={ver}">'

    import photo_gallery
    wanted = photo_gallery.wanted_pages(root)
    for ev in data["events"]:
        if f"{ev['series']}/{ev['year']}" in wanted:
            ev["_photo_page"] = True
    slugs = assign_slugs(data, os.path.join(root, "page_slugs.json"))
    # 表示用の本数(#469)。n はページを作るか・サイトマップの判定に使うので変えず、見られる動画の本数(n_avail)と
    # 配信前の枠の本数(n_up)を別に持つ。数え方は llms.txt と同じ watchable_counts
    wc = watchable_counts(data)
    for ev in data["events"]:
        ev["n_avail"], ev["n_up"] = wc["ev"][ev["id"]], wc["ev_up"][ev["id"]]
    for s in data["series"]:
        s["n_avail"], s["n_up"] = wc["s"][s["id"]], wc["s_up"][s["id"]]
    S = {s["id"]: s for s in data["series"]}
    events_by_series = defaultdict(list)
    for ev in data["events"]:
        events_by_series[ev["series"]].append(ev)
    for lst in events_by_series.values():
        lst.sort(key=lambda x: x.get("start") or f"{x['year']}-99")
    by_event, cand, loose_by_series = defaultdict(list), defaultdict(list), defaultdict(list)
    for v in data["videos"]:
        if v.get("e"):
            by_event[v["e"]].append(v)
        elif v.get("s"):
            loose_by_series[v["s"]].append(v)
        if not v.get("e"):
            for c in v.get("c") or []:
                cand[c].append(v)
    # 写真ギャラリー(photos.json)。写真があるページにだけ表示する
    import photo_gallery
    page_paths = {f"/events/{slugs[ev['id']]}/" for ev in data["events"] if ev["id"] in slugs}
    page_paths |= {f"/events/{s['id']}/" for s in data["series"] if s.get("n")}
    photos_by_page, photo_report = photo_gallery.load(root, page_paths)
    ctx = dict(S=S, slugs=slugs, by_event=by_event, cand=cand, loose_by_series=loose_by_series,
               events_by_series=events_by_series, all_events=data["events"], css=css, as_of=data.get("as_of"),
               gallery=lambda path, title: photo_gallery.gallery_html(photos_by_page.get(path), e, title, path,
                                                                     U(photo_gallery.photo_path(path)) if photos_by_page.get(path) else None),
               photo_paths=set(photos_by_page) | set(photo_gallery.ALBUMS),
               photos_by_page=photos_by_page, root=root)  # photos_by_page は特設ページ(special_page.py)の「前回大会の写真」で使う

    import players
    import calendar_page
    import sys
    me = sys.modules[__name__]
    i18n.load_names(root)
    i18n.load_translations(root)
    i18n.missing.clear()
    # 選手データ(players.csv / player_results.csv)。開催回ページの「入賞者」の欄でも使うので先に読む
    preport = players.prepare(root, data, ctx)
    # 書籍(books.json と books_cache.json)。選手ページの「関連する本」でも使うので先に読む
    import books
    books_report = {"errors": [], "warnings": []}
    search_report = {}
    try:
        ctx["books"] = books.load(root, ctx, books_report)
    except Exception as ex:
        # 書籍で何かあっても、ほかのページの更新は止めない
        ctx["books"] = []
        books_report["errors"].append(f"書籍を読めませんでした: {ex!r}")
    for w in books_report["errors"] + books_report["warnings"]:
        print(f"[書籍] {w}")
    # 大会ごとの歴代優勝者(player_results.csv の1位)。大会ページのリンクでも使うので先に読む
    import champions
    creport = champions.prepare(root, data, ctx)
    # オリンピックの日本人メダリスト(/olympics/。#361)。ほかのページの入口・llms.txt でも使うので先に数える
    import olympics_page
    oreport = olympics_page.prepare(root, ctx)
    # 結果(速報)のうち、名前を文に出してよい大人の部の行(検索欄・llms-full.txt と同じ search_index.adult_result_rows)。
    # 開催回ページの要約の文・構造化データ・llms-full.txt の3か所で同じ行を使う(#359)
    import search_index
    adult_rows, _ = search_index.adult_result_rows(root, search_index.minor_names(root), search_index.adult_events(data))
    ctx["adult_results"] = defaultdict(list)
    for r in adult_rows:
        ctx["adult_results"][r["開催回ID"]].append(r)
    # 開催回ごとのニュース記事(開催回ページの「この大会のニュース」)。エラーはニュースのページを作るときに出す
    import news
    ctx["news_by_event"] = news.by_event(root)
    # 選手ページの SNS 用画像を作った数(日本語版・英語版。players.build が書き込む)
    preport["og_cards"] = ctx.setdefault("og_cards", {})
    report = load_json(root, "build_report.json", {}) if only is None else None

    def latest(sr):
        return max((x.get("start") or "" for x in events_by_series[sr["id"]] if x.get("n")), default="")
    listed = sorted([x for x in data["series"] if x.get("n")], key=latest, reverse=True)

    all_pages = []
    hero, home = {}, {}
    # 日本語版(今までのURL)と英語版(/en/ の下)を同じ処理で作る
    for lang in ("ja", "en"):
        i18n.set_lang(lang)
        pages = []
        # 動画がまだ無い開催回の SNS 用画像(og_cards.py)
        import og_cards
        ctx["event_cards"] = og_cards.Cards(root, 0, og_cards.EVENT_DIR, keep_others=only is not None)
        ctx["same_name"] = same_name_events([ev for ev in data["events"] if ev["id"] in slugs], S)
        ctx["same_title"] = same_title_events([ev for ev in data["events"] if ev["id"] in slugs], S)
        def ev_lastmod(ev):
            """開催回ページの sitemap の lastmod(#433)。毎日の更新日(as_of)にはしない。次のいちばん新しい日:
            動画の公開日・結果(速報)の出典の記事の日付(#359)・この開催回のニュースの日付(日本語版だけ)・開催の最初の日と最終日
            (表示が「開催予定 → 開催中 → 開催されました」と変わるため。as_of 以前の日だけ)。どれも無ければ ""(lastmod を書かない)"""
            days = [jst_date(v.get("p")) for v in by_event.get(ev["id"], [])]
            days.append(players.results_date(ev, ctx))
            if not i18n.en():  # ニュースの欄は日本語版だけ
                days += [a.get("date") or "" for a in ctx.get("news_by_event", {}).get(ev["id"], [])]
            days += [(ev.get(k) or "")[:10] for k in ("start", "end") if not ev.get("derived")]
            as_of = (data.get("as_of") or "")[:10]
            return max((d for d in days if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d or "") and (not as_of or d <= as_of)), default="")
        for ev in data["events"]:
            if ev["id"] in slugs and (only is None or ev["id"] in only):
                path, doc = event_page(ev, ctx)
                pages.append((path, doc, ev_lastmod(ev) or None))
        ctx.setdefault("og_cards", {})["events-" + lang] = ctx.pop("event_cards").finish()
        for s in data["series"]:
            # 配信動画がなくても、写真・アルバムや結果のリンクで開催回のページがある大会は、大会のページも作る(開催回ページの「大会名」のリンク先)
            has_page = s.get("n") or any(x["id"] in slugs for x in events_by_series[s["id"]])
            if has_page and (only is None or s["id"] in only):
                path, doc = series_page(s, ctx)
                # 大会ページの lastmod は、ページがある開催回の lastmod と、大会に直接つながる動画の公開日のいちばん新しい日。無ければ書かない(#433)
                days = [ev_lastmod(x) for x in events_by_series[s["id"]] if x["id"] in slugs or x.get("n")]
                days += [jst_date(v.get("p")) for v in loose_by_series[s["id"]]]
                pages.append((path, doc, max((d for d in days if d), default="") or None))
        if only is None:
            tcfg = load_json(root, "tech_categories.json", {"categories": []})
            cats = tcfg.get("categories", [])
            shown, unclassified, to_tournament = classify_tech(tech, root)
            order = {slug: i for i, slug in enumerate(tcfg.get("display_order", []))}
            cats_view = sorted(cats, key=lambda c: order.get(c["slug"], len(order)))
            pages.extend(tech_pages(tech, cats_view, shown, ctx))
            if not i18n.en():
                ctx["root"] = root
                ctx["tech_llms"] = {"cats": cats_view, "shown": shown, "channels": tech.get("channels", [])}
            # 写真ページ(/photos/)。photos.json に写真があるページの分だけ作る
            pages.extend(photo_gallery.photo_pages(ctx, photos_by_page, me))
            hero[lang] = photo_gallery.hero_items(ctx, photos_by_page, me)
            # トップページの「技術動画」「写真」の列(assets/home.json)
            cat_names = {c["slug"]: c["name"] for c in cats}
            home[lang] = {"tech": [{"id": v["id"], "t": v["t"], "cat": N(cat_names.get(v["cat"], "")), "href": U("/technique/" + v["cat"] + "/")}
                                   for v in sorted(shown, key=lambda v: v.get("p") or "", reverse=True)[:12]],
                          "photos": photo_gallery.home_cards(ctx, photos_by_page, me),
                          # 結果がある開催回(トップの「結果が出ています」「結果あり」に使う)。開催回ページに結果の欄があるか、
                          # 「結果」のリンク(event_links。UWW の公式結果冊子など)がある回
                          "res": sorted(ev["id"] for ev in data["events"] if event_has_results(ev, ctx)
                                        or any("結果" in (x.get("label") or "") for x in ev.get("links") or []))}
            # 選手ページ(players.csv / player_results.csv があるときだけ作られる)
            pages.extend(players.build(root, data, ctx, me))
            # 歴代優勝者のページ(/champions/)。日本語版と英語版(英語版の名前はローマ字が確かな人だけ。#76)
            # lastmod は書かない(表がいつ変わったかの記録が無いため。毎日の更新日にしない。#433。構造化データの dateModified と同じ扱い)
            pages.extend((path, doc, None) for path, doc in champions.build(ctx, me))
            # オリンピックの日本人メダリスト一覧(/olympics/)。更新日は Olympedia と突き合わせた日
            pages.extend(olympics_page.build(ctx, me))
            # 大会の特設ページ(/special/)。日本語版だけ(special_page.py)
            import special_page
            pages.extend((path, doc, data.get("as_of")) for path, doc in special_page.build(ctx, me))
            # ニュース(/news/)。news.json と articles/ から。日本語版だけ
            import news
            news_report = {"errors": [], "warnings": []}
            pages.extend(news.build(root, ctx, me, news_report))
            # llms-full.txt にニュースの一覧を載せるため(エラーは上の news_report に出ているので、ここでは捨てる)
            ctx["news_articles"] = news.load(root, {"errors": [], "warnings": []})
            # トップページの「最新ニュース」(assets/home.json の news。日本語版だけ)。新しい6本の題名・区分・日付・書き出しと、記事に付いている写真
            if not i18n.en():
                home[lang]["news"] = [dict({"slug": a["slug"], "title": a["title"], "category": a.get("category") or "", "date": a["date"], "lead": a.get("lead") or ""},
                                           **({"img": f"/{news.IMAGE_DIR}/{a['image']['file']}", "w": a["image"].get("w"), "h": a["image"].get("h")} if a.get("image") else {}))
                                      for a in ctx["news_articles"][:6]]
            # 書籍(/books/)。日本語版だけ
            try:
                pages.extend(books.build(root, ctx, me, books_report))
            except Exception as ex:
                books_report["errors"].append(f"書籍のページを作れませんでした: {ex!r}")
                print(f"[書籍] ページを作れませんでした(ほかのページの更新は続けます): {ex!r}")
            for w in news_report["errors"] + news_report["warnings"]:
                print(f"[ニュース] {w}")
            path, doc = index_page(ctx, listed)
            pages.append((path, doc, data.get("as_of")))
            # 大会カレンダー(events/calendar/ に作るので update.yml の変更は不要)
            pages.append((*calendar_page.calendar_page(data, ctx, me), data.get("as_of")))
            # 国際大会(UWW)の動画のページ(uww_videos.csv があるときだけ作る)
            import uww_page
            pages.extend(uww_page.build(root, ctx, me))
            # よくある質問の「国際大会の動画」の本数(ページに載せている動画と同じ数え方。#345)
            ctx["uww_n"] = sum(len(v) for v in uww_page.load(root, ctx).values())
            # プライバシーポリシー(アプリの審査・Firebase にも登録する URL)
            pages.append((*privacy_page(ctx), PRIVACY_UPDATED))
            # よくある質問
            pages.append((*faq_page(data, listed, ctx), data.get("as_of")))
            # トップの検索欄で、ニュース・大会の結果(速報)の大人の部・よくある質問も探せるように(assets/search.json)
            import search_index
            search_index.write(root, data, ctx, faq_items(data, listed, ctx.get("players"), ctx), ctx.get("news_articles") or [], search_report)
            # 運営者情報
            pages.append((*about_page(data, listed, ctx), data.get("as_of")))
            contact = os.path.join(root, U("/contact.html").lstrip("/"))
            os.makedirs(os.path.dirname(contact), exist_ok=True)
            with open(contact, "w", encoding="utf-8") as f:
                f.write(contact_page(ctx))
            if lang == "ja":
                # 区分けできなかった動画はサイトに出さず、build_report.json に一覧を残す
                cnt = defaultdict(int)
                for v in shown:
                    cnt[v["cat"]] += 1
                report["players"] = preport
                report["champions"] = creport
                report["olympics"] = oreport
                report["photos"] = photo_report
                report["news"] = news_report
                report["books"] = books_report
                report["search"] = search_report
                report["tech"] = {"shown": len(shown), "by_category": dict(cnt), "moved_to_tournament": to_tournament,
                                  "unclassified_count": len(unclassified),
                                  "tech_unclassified": [{"video_id": v["id"], "title": v["t"], "channel": v["_ch"]} for v in unclassified]}
                with open(os.path.join(root, "404.html"), "w", encoding="utf-8") as f:
                    f.write(not_found_page(ctx))
                with open(os.path.join(root, "llms.txt"), "w", encoding="utf-8") as f:
                    f.write(llms_txt(data, listed, ctx))
                with open(os.path.join(root, "llms-full.txt"), "w", encoding="utf-8") as f:
                    f.write(llms_full_txt(data, listed, ctx))
            else:
                # 英語版の検索ページ(index.html をもとに作る)
                import en_index
                en_index.write(root, data, slugs)
        for path, doc, _ in pages:
            d = os.path.join(root, U(path).strip("/"))
            os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, "index.html"), "w", encoding="utf-8") as f:
                f.write(doc)
        all_pages.append((lang, pages))
    i18n.set_lang("ja")
    if only is None:
        photo_gallery.write_hero(root, hero)
        # トップページ(index.html・en/index.html)に、特集の1件目と大会の列を HTML として書き込む(#288)
        import top_prerender
        top_prerender.write(root, data, slugs, hero, report.setdefault("top_prerender", {"warnings": []})["warnings"], home=home)
        with open(os.path.join(root, "assets", "home.json"), "w", encoding="utf-8") as f:
            json.dump({"about": "自動生成。トップページの「技術動画」「写真」の列(build_pages.py)。手で編集しない", **home}, f, ensure_ascii=False, indent=1)
        # 「カレンダーに追加」の .ics ファイル。終わった大会の分が残らないよう、毎回作り直す
        import shutil
        import calendar_page
        for pre in ("", "/en"):
            shutil.rmtree(os.path.join(root, (pre + calendar_page.ICS_DIR).strip("/")), ignore_errors=True)
        for p, text in ctx.get("ics", {}).items():
            fp = os.path.join(root, p.strip("/"))
            os.makedirs(os.path.dirname(fp), exist_ok=True)
            with open(fp, "w", encoding="utf-8", newline="") as f:
                f.write(text)
    pages = all_pages[0][1]
    en_pages = all_pages[1][1]

    if only is None:
        report["en"] = {"pages": len(en_pages), "names": len(i18n.names_table()), "machine_translations": i18n.tr_count(),
                        "missing_names": sorted(i18n.missing)}
        report["duplicate_meta"] = dup = duplicate_meta(all_pages)
        with open(os.path.join(root, "build_report.json"), "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=1)
        urls = [(f"{SITE}/", data.get("as_of")), (f"{SITE}/en/", data.get("as_of"))]
        urls += [(SITE + p, lm) for p, _, lm in sorted(pages)] + [(SITE + "/en" + p, lm) for p, _, lm in sorted(en_pages)]
        urls += [(f"{SITE}/contact.html", None), (f"{SITE}/en/contact.html", None)]
        with open(os.path.join(root, "sitemap.xml"), "w", encoding="utf-8") as f:
            f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
            for u, lm in urls:
                f.write(f"  <url><loc>{e(u)}</loc>{f'<lastmod>{lm}</lastmod>' if lm else ''}</url>\n")
            f.write("</urlset>\n")
        with open(os.path.join(root, "robots.txt"), "w", encoding="utf-8") as f:
            f.write(robots_txt())
    n_ev = sum(1 for p in pages if p[0].startswith("/events/") and p[0].count("/") == 4)
    n_se = sum(1 for p in pages if p[0].startswith("/events/") and p[0].count("/") == 3)
    n_te = sum(1 for p in pages if p[0].startswith("/technique/"))
    n_pl = sum(1 for p in pages if p[0].startswith("/players/"))
    n_ph = sum(1 for p in pages if p[0].startswith("/photos/"))
    n_ch = sum(1 for p in pages if p[0].startswith("/champions/"))
    print(f"ページを生成しました: {len(pages)}ページ(開催回 {n_ev}・大会 {n_se}・技術動画 {n_te}・選手 {n_pl}・写真 {n_ph}・歴代優勝者 {n_ch})+英語版 {len(en_pages)}ページ")
    if i18n.missing:
        print(f"[英語版] 英語名が無い名前 {len(i18n.missing)}件(日本語のまま表示): " + "、".join(sorted(i18n.missing)[:10]) + " … en_names.csv に追加してください")
    if only is None:
        for k, lst in dup.items():
            if lst:
                n = sum(len(d["pages"]) for d in lst)
                print(f"[重複] {k}: 同じ文のページが {len(lst)}組・{n}ページ(例: 「{lst[0]['value'][:40]}」→ {', '.join(lst[0]['pages'][:3])})"
                      " … build_report.json の duplicate_meta を見てください")
    print(f"写真: {photo_report['shown']}枚を{photo_report['pages_with_photos']}ページに掲載"
          f"(非表示 {photo_report['hidden']}・未確認 {photo_report['unconfirmed']}・エラー {len(photo_report['errors'])}・警告 {len(photo_report['warnings'])})")
    return pages


if __name__ == "__main__":
    build()
