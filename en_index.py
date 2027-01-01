"""
英語版の検索ページ(/en/index.html)を、日本語版の index.html から自動で作る。

- 画面の文字のうち JavaScript で作る部分は、index.html の中で L('日本語', 'English') と書き分けてある
  (<html lang="en"> のときに英語が選ばれる)
- ここでは、HTML に直接書いてある見出し・説明・ボタンなどを英語に置き換え、大会名などの英語名(en_names.csv)を渡す
- index.html の文言を変えて置き換えが見つからなくなったときは、ビルドを止めて知らせる(英語版に日本語が残らないように)
"""
import json
import os

import i18n
import site_frame

SITE = "https://japanwrestlingchannel.com"
DESC = ("The official Japan Wrestling Channel archive of Japanese wrestling streams and videos (from Japan Wrestling Channel and others), "
        "searchable by tournament, year and day. Emperor's Cup, Meiji Cup, Inter-College, Inter-High and more.")

PAIRS = [
    ('aria-controls="filters">絞り込み</button>', 'aria-controls="filters">Filters</button>'),
    ('<a class="skip" href="#q">検索へ移動</a>', '<a class="skip" href="#q">Skip to search</a>'),
    ('<html lang="ja">', '<html lang="en">'),
    ('<title>レスリング配信アーカイブ|Japan Wrestling Channel 大会動画・結果・ニュース</title>', '<title>Japan Wrestling Archive – Japanese wrestling streams by tournament</title>'),
    ('<meta name="description" content="Japan Wrestling Channel 公式のアーカイブ。天皇杯・明治杯・インカレ・インターハイなどレスリング大会の配信動画を、大会名・開催年・日程から探せます。大会結果のニュース、選手ごとの成績、写真も掲載。">',
     f'<meta name="description" content="{DESC}">'),
    ('<link rel="canonical" href="https://japanwrestlingchannel.com/">', '<link rel="canonical" href="https://japanwrestlingchannel.com/en/">'),
    ('<meta property="og:site_name" content="レスリング配信アーカイブ">', '<meta property="og:site_name" content="Japan Wrestling Archive">\n<meta property="og:locale" content="en_US">'),
    ('<meta property="og:title" content="レスリング配信アーカイブ|Japan Wrestling Channel 大会動画・結果・ニュース">', '<meta property="og:title" content="Japan Wrestling Archive">'),
    ('<meta property="og:description" content="Japan Wrestling Channel 公式の配信アーカイブです。レスリングの配信・動画を、大会名・開催年・日程から探せます。">',
     f'<meta property="og:description" content="{DESC}">'),
    ('<meta property="og:url" content="https://japanwrestlingchannel.com/">', '<meta property="og:url" content="https://japanwrestlingchannel.com/en/">'),
    ('<meta property="og:image" content="https://japanwrestlingchannel.com/ogp.png?v=2">', '<meta property="og:image" content="https://japanwrestlingchannel.com/ogp-en.png?v=1">'),
    ('href="/" id="home" aria-label="レスリング配信アーカイブ(トップへ)"', 'href="/en/" id="home" aria-label="Japan Wrestling Archive (home)"'),
    (site_frame.official_text(False), site_frame.official_text(True)),
    ('<a class="lang" href="/en/" hreflang="en" lang="en" title="English version" data-lang="en">English</a>',
     '<a class="lang" href="/" hreflang="ja" lang="ja" title="日本語版を表示" data-lang="ja">日本語</a>'),
    ('<nav class="topnav" aria-label="メニュー"><a href="/events/">大会一覧</a><a href="/news/">ニュース</a><a href="/players/">選手</a><a href="/photos/">写真</a><a href="/events/calendar/">カレンダー</a><a href="/technique/">技術動画</a><a href="/books/">書籍</a><a href="/uww/">国際大会</a></nav>',
     '<nav class="topnav" aria-label="Menu"><a href="/en/events/">Tournaments</a><a href="/en/players/">Players</a><a href="/en/photos/">Photos</a><a href="/en/events/calendar/">Calendar</a><a href="/en/technique/">Technique</a><a href="/en/uww/">International</a></nav>'),
    # 新春ビデオ(index.html の <section class="nyv"> を消すときは、この2行も消す)
    ('aria-label="2027年 新春ビデオ"', 'aria-label="New Year video 2027"'),
    ('新春ビデオを見る(30秒・音が出ます)', 'Watch the New Year video (30 sec, sound on)'),
    ('<h1 id="jhero-h" class="sr">レスリング配信アーカイブ</h1>', '<h1 id="jhero-h" class="sr">Japan Wrestling Archive</h1>'),
    ('<p class="sr" id="tagline">Japan Wrestling Channel 公式 · レスリングの配信・動画を、大会名・開催年・日程から探せます。収録<b class="num" id="stat-v"></b>本(国際大会の動画を含む)</p>',
     '<p class="sr" id="tagline">Official Japan Wrestling Channel archive · Find wrestling streams and videos by tournament, year and day. <b class="num" id="stat-v"></b> videos, including international tournaments</p>'),
    ('<div class="qchips"><button type="button" data-cat="大学">大学</button><button type="button" data-cat="高校">高校</button><button type="button" data-cat="社会人">社会人</button><button type="button" data-cat="少年少女">少年少女</button><a href="/uww/">国際大会</a>',
     '<div class="qchips"><button type="button" data-cat="大学">University</button><button type="button" data-cat="高校">High school</button><button type="button" data-cat="社会人">Working adults</button><button type="button" data-cat="少年少女">Kids</button><a href="/en/uww/">International</a>'),
    ('<div class="searchbox" role="group" aria-label="絞り込み">', '<div class="searchbox" role="group" aria-label="Filters">'),
    ('aria-label="表示色を切り替え"', 'aria-label="Switch color theme"'),
    ('<label for="q" class="sr">大会名・通称・選手名・動画タイトルで検索</label>', '<label for="q" class="sr">Search by tournament name, player name or video title</label>'),
    ('placeholder="大会名・選手名で検索"', 'placeholder="Search tournaments or players"'),
    ('<p class="hint" id="q-hint">通称・略称や選手名(ふりがなでも可)でも探せます。スペースで区切ると複数の語で絞り込みます(例:天皇杯 2022)。</p>',
     '<p class="hint" id="q-hint">Search tournament names (English or Japanese) or player names. Separate words with spaces to narrow down (e.g. Emperor 2022). Video titles are in Japanese.</p>'),
    ('<label>開催年<select id="f-year"><option value="">すべて</option></select></label>', '<label>Year<select id="f-year"><option value="">All</option></select></label>'),
    ('<label>区分<select id="f-cat"><option value="">すべて</option></select></label>', '<label>Category<select id="f-cat"><option value="">All</option></select></label>'),
    ('<label>スタイル<select id="f-style"><option value="">すべて</option></select></label>', '<label>Style<select id="f-style"><option value="">All</option></select></label>'),
    ('<label>国内・海外<select id="f-scope"><option value="">すべて</option></select></label>', '<label>Domestic / overseas<select id="f-scope"><option value="">All</option></select></label>'),
    ('<label>動画の種類<select id="f-kind"><option value="">すべて</option></select></label>', '<label>Video type<select id="f-kind"><option value="">All</option></select></label>'),
    ('<label class="check"><input type="checkbox" id="f-all"> 動画のない大会・開催回も表示</label>', '<label class="check"><input type="checkbox" id="f-all"> Include tournaments without videos</label>'),
    ('<div class="loading">データを読み込んでいます</div>', '<div class="loading">Loading data…</div>'),
    (site_frame.foot_grid(False), site_frame.foot_grid(True)),
    ('<p>動画はこのサイトの中(YouTube のプレーヤー)で再生できます。</p>',
     '<p>Videos play right on this site in the YouTube player. Video titles are shown as originally published, in Japanese.</p>'),
    ('<p>大会の開催日・会場・出典は照合用の大会データ(<span id="master-asof"></span>時点)に基づきます。出典の種類(日本協会の大会ページ、事業報告書、旧協会サイト由来の記録、専門媒体の記事など)は各開催回に表示しています。主催・公認の関係は資料に記載があるものだけを示しています。</p>',
     '<p>Dates, venues and sources come from our tournament reference data (as of <span id="master-asof"></span>). Source types (JWF event pages, annual reports, records from the former JWF site, specialist media, etc.) are shown for each edition. Organizer relationships are shown only where documented. English names of tournaments and venues are our own translations.</p>'),
    ('<p>動画と開催回の対応には根拠を表示しています。「確認待ち」は大会名や年が曖昧なため、候補を示しているだけの動画です。</p>',
     '<p>The basis for linking each video to an edition is shown. "Pending review" marks videos whose tournament name or year is ambiguous and are only suggested matches.</p>'),
]

JSONLD_JA_START = '<script type="application/ld+json">{"@context":"https://schema.org","@graph":['
JSONLD_EN = ('<script type="application/ld+json">' + json.dumps({"@context": "https://schema.org", "@graph": [
    {"@type": "WebSite", "@id": SITE + "/en/#website", "name": "Japan Wrestling Archive", "url": SITE + "/en/", "inLanguage": "en", "description": DESC,
     "publisher": {"@id": SITE + "/#organization"}},
    {"@type": "Organization", "@id": SITE + "/#organization", "name": "Japan Wrestling Channel", "url": SITE + "/",
     "logo": SITE + "/assets/logo.png",
     "contactPoint": {"@type": "ContactPoint", "contactType": "customer support", "url": SITE + "/en/contact.html"}},
    {"@type": "CollectionPage", "name": "Japan Wrestling Archive", "url": SITE + "/en/", "isPartOf": {"@id": SITE + "/en/#website"},
     "hasPart": [{"@type": "WebPage", "name": "Tournaments", "url": SITE + "/en/events/"},
                 {"@type": "WebPage", "name": "Technique videos", "url": SITE + "/en/technique/"},
                 {"@type": "ContactPage", "name": "Contact", "url": SITE + "/en/contact.html"}]}]}, ensure_ascii=False) + '</script>')


def write(root, data, slugs):
    with open(os.path.join(root, "index.html"), encoding="utf-8") as f:
        s = f.read()
    # 日本語版に書き込まれた特集・大会の列(top_prerender.py)を空の形に戻してから英語にする(英語版の分はあとで書き込む)
    import top_prerender
    s = top_prerender.strip(s)
    import site_js
    missing = []
    # 英語版では、英語版への自動移動(data-redirect)を外す
    head_tag = (site_js.script_tag(redirect=True, intro=True), site_js.script_tag(intro=True))
    for ja, en in [head_tag] + PAIRS:
        if s.count(ja) != 1:
            missing.append(ja[:60])
            continue
        s = s.replace(ja, en)
    if missing:
        raise SystemExit("英語版の検索ページを作れませんでした。index.html の次の部分が見つかりません(en_index.py の PAIRS を直してください): " + " / ".join(missing))
    # 構造化データ(JSON-LD)は英語のものに差し替える
    a = s.index(JSONLD_JA_START)
    b = s.index("</script>", a) + len("</script>")
    s = s[:a] + JSONLD_EN + s[b:]
    # 画面で使う英語名(大会名・会場名・用語など)を渡す
    names = {k: v for k, v in i18n.names_table().items()}
    for ev in data.get("events", []):
        if ev.get("fy_label") and ev["fy_label"] not in names:
            names[ev["fy_label"]] = i18n.fy_label(ev["fy_label"])
    # 実行しない JSON として置き、assets/top.js が読む(Issue #18。CSP で止まらないように)
    inject = '<script type="application/json" id="en-names">' + json.dumps(names, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + "</script>\n"
    if s.count('<script src="/assets/top.js') != 1:
        raise SystemExit("英語版の検索ページを作れませんでした。index.html に assets/top.js を読み込むタグが見つかりません")
    s = s.replace('<script src="/assets/top.js', inject + '<script src="/assets/top.js', 1)
    os.makedirs(os.path.join(root, "en"), exist_ok=True)
    with open(os.path.join(root, "en", "index.html"), "w", encoding="utf-8") as f:
        f.write(s)
