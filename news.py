"""
ニュース(/news/)のページを作る。日本語版だけ。

記事は2つのファイルで書く(どちらも手で編集する)。
  news.json            … 記事の一覧。1件 = {"slug", "date", "title", "category", "event_id", "lead", "tags", "file"}
                          slug は URL(/news/<slug>/)に使う半角英小文字・数字・ハイフン。date は YYYY-MM-DD。
                          event_id(開催回ID)を書くと、右の欄に大会ページへのリンクが出る。
                          image を書くと、見出しの下に写真を出し、SNS で共有したときの画像にも使う。
                          "image": {"file": "2026-univ-greco-final.jpg", "alt": "写真の説明", "credit": "撮影:…"}
                          写真は assets/news/ に入れる(長い辺 1600 ピクセルくらい・撮影データ(EXIF)は消す)
  articles/<slug>.md   … 記事の本文。次の書き方が使える
      空行            … 段落の区切り
      ## 見出し       … 小見出し
      | a | b |       … 表(1行目が見出しの行)
      [[p-xxxxxx|元木咲良]]                 … 選手ページへのリンク(選手IDは players.csv。公開していない選手は文字だけになる)
      [[event:wre-2026-kokutai-1012|国スポ]] … 開催回ページへのリンク
      [[news:2026-kokutai-day2|第2日]]       … ほかのニュース記事へのリンク
      [[https://…|出典]]                     … 外のサイトへのリンク
      [[photo:file.jpg|写真の説明|撮影:…]]     … 本文の途中の写真(1行だけで書く。写真は assets/news/。撮影者は省略可)

見た目は白地のニュース記事(ヘッダー・フッターはほかのページと同じ黒)。右の欄に、大会ページ・記事に出てくる選手・新着ニュースを出す。
本文の下に、同じ大会の記事・前後の記事・一覧へのリンクを出す(#321)。
一覧(/news/)はサイトのテーマのまま(黒が標準)。最新の1本を大きく、残りは月ごとの列。区分のチップで絞り込める(CSS だけ)。
一覧の右の欄に、提携先のレスリング・スピリッツの新着記事(見出しと外へのリンク)を出す。記事の一覧(RSS)は
毎朝の自動更新(update_site.py)で fetch_spirits() が取り、spirits_feed.json に入れる(手で編集しない)。
スピリッツの記事なので、高校生以下の大会の記事もそのまま出す(運営者の判断 2026-11-19)。
記事の本文の下にも、同じ大会のスピリッツの記事を1本出す(spirits_for_event)。同じ大会だと確かめられたものだけ。
大会ページには出さない(運営者の方針)。
"""
import html
import json
import os
import re
from collections import Counter

import i18n
import players
from players import all_results
from i18n import U

NEWS_JSON = "news.json"
IMAGE_DIR = "assets/news"  # 記事の写真(手で入れる)
PHOTO_RE = re.compile(r"\[\[photo:([\w.-]+)\|([^\]|]+)(?:\|([^\]]+))?\]\]")
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,80}$")
WEEK = "月火水木金土日"
SPIRITS_FEED = "https://wrestling-spirits.jp/feed/"
SPIRITS_JSON = "spirits_feed.json"
SPIRITS_SHOW = 8  # 一覧の右の欄に出す本数


def load(root, report):
    path = os.path.join(root, NEWS_JSON)
    if not os.path.exists(path):
        return []
    try:
        with open(path, encoding="utf-8-sig") as f:
            items = json.load(f).get("articles", [])
    except (ValueError, OSError) as ex:
        report["errors"].append(f"news.json を読めませんでした: {ex}")
        return []
    out = []
    for i, a in enumerate(items, 1):
        slug = str(a.get("slug") or "")
        body_path = os.path.join(root, "articles", a.get("file") or f"{slug}.md")
        if not SLUG_RE.match(slug):
            report["errors"].append(f"news.json {i}件目: slug「{slug}」は半角英小文字・数字・ハイフンで書いてください")
        elif not re.match(r"^\d{4}-\d{2}-\d{2}$", str(a.get("date") or "")):
            report["errors"].append(f"news.json {i}件目: date は YYYY-MM-DD で書いてください")
        elif not os.path.exists(body_path):
            report["errors"].append(f"news.json {i}件目: 本文のファイル {os.path.relpath(body_path, root)} がありません")
        else:
            with open(body_path, encoding="utf-8-sig") as f:
                out.append(dict(a, body=f.read()))
    for a in out:
        img = a.get("image")
        if img and not os.path.exists(os.path.join(root, IMAGE_DIR, img.get("file") or "")):
            report["errors"].append(f"news.json「{a['slug']}」: 写真 {IMAGE_DIR}/{img.get('file')} がありません")
            a.pop("image")
        elif img:
            a["image"] = with_size(root, img)
    out.sort(key=lambda a: (a["date"], a["slug"]), reverse=True)
    return out


def with_size(root, img):
    """写真の縦横の大きさを足す(読み込み中に文章がずれないように)。分からないときはそのまま。
    スマートフォン用の小さい版(800px・1200px)も作って srcset に使う(Issue #406)"""
    try:
        from PIL import Image
        with Image.open(os.path.join(root, IMAGE_DIR, img["file"])) as im:
            img = dict(img, w=im.width, h=im.height)
    except Exception:  # Pillow が無い・root が分からないときは大きさを書かずに出す
        return img
    small = sized_images(root, img)
    return dict(img, small=small) if small else img


SIZED_DIR = "sized"  # 小さい版を置く assets/news/sized/(自動で作る。手で入れない)
SIZED_WIDTHS = (800, 1200)


def sized_name(file, width):
    stem = os.path.splitext(file)[0]
    return f"{stem}-{width}.jpg"


def sized_images(root, img):
    """元の写真より幅の小さい版を assets/news/sized/ に作り、[(アドレス, 幅)] を返す。
    元の写真が新しくなったら作り直す。作れなかった版は入れない(元の写真だけで出す)"""
    src = os.path.join(root, IMAGE_DIR, img["file"])
    out_dir = os.path.join(root, IMAGE_DIR, SIZED_DIR)
    out = []
    for width in SIZED_WIDTHS:
        if not img.get("w") or img["w"] <= width:
            continue
        dst = os.path.join(out_dir, sized_name(img["file"], width))
        try:
            if not os.path.exists(dst) or os.path.getmtime(dst) < os.path.getmtime(src):
                from PIL import Image, ImageOps
                os.makedirs(out_dir, exist_ok=True)
                with Image.open(src) as im:
                    im = ImageOps.exif_transpose(im).convert("RGB")
                    im.thumbnail((width, width * 10), Image.LANCZOS)
                    # exif を渡さないので、撮影場所などの情報は保存されない(写真ページの縮小版と同じ画質 82)
                    im.save(dst, "JPEG", quality=82, optimize=True, progressive=True)
            out.append((f"/{IMAGE_DIR}/{SIZED_DIR}/{sized_name(img['file'], width)}", width))
        except Exception:
            continue
    return out


def clean_sized(root, arts):
    """記事で使わなくなった写真の小さい版を消す(photo_gallery.py の keep と同じ考え方)"""
    out_dir = os.path.join(root, IMAGE_DIR, SIZED_DIR)
    if not os.path.isdir(out_dir):
        return
    keep = set()
    for f in os.listdir(os.path.join(root, IMAGE_DIR)):
        if os.path.isfile(os.path.join(root, IMAGE_DIR, f)):
            keep.update(sized_name(f, w) for w in SIZED_WIDTHS)
    for name in os.listdir(out_dir):
        if name not in keep:
            os.remove(os.path.join(out_dir, name))


def srcset_attr(img, e, sizes):
    """srcset と sizes。src は元の写真のまま(srcset を読まない読み手にも大きい絵が渡るように)"""
    if not img.get("small") or not img.get("w"):
        return ""
    cand = [f"{u} {w}w" for u, w in img["small"]] + [f"/{IMAGE_DIR}/{img['file']} {img['w']}w"]
    return f' srcset="{e(", ".join(cand))}" sizes="{sizes}"'


def image_html(img, e, top=False):
    """記事の写真(見出しの下・本文の途中)"""
    wh = f' width="{img["w"]}" height="{img["h"]}"' if img.get("w") else ""
    ss = srcset_attr(img, e, "(max-width:720px) 100vw, 680px")  # 記事の写真は幅 680px まで
    return (f'<figure class="nw-fig"><img src="/{IMAGE_DIR}/{e(img["file"])}"{ss} alt="{e(img.get("alt") or "")}"{wh} decoding="async"'
            + (' fetchpriority="high">' if top else ' loading="lazy">')
            + (f'<figcaption>{e(img["credit"])}</figcaption>' if img.get("credit") else "") + "</figure>")


def fmt_day(d):
    import datetime
    y, m, dd = map(int, d.split("-"))
    w = WEEK[datetime.date(y, m, dd).weekday()]
    return f"{y}年{m}月{dd}日({w})"


def render_body(text, ctx, report, slug):
    """本文の書き方(上の説明)を HTML にする。出てきた選手を順に返す"""
    e = html.escape
    by_id = {p["id"]: p for p in ctx.get("players", [])}
    seen = []

    def link(m):
        target, label = m.group(1), m.group(2)
        if target.startswith("p-"):
            p = by_id.get(target)
            if not p:
                report["warnings"].append(f"{slug}: 選手 {target} は公開していないか、ありません(文字だけにしました)")
                return e(label)
            if p not in seen:
                seen.append(p)
            return f'<a href="{U("/players/" + p["id"] + "/")}">{e(label)}</a>'
        if target.startswith("event:"):
            eid = target[6:]
            if eid not in ctx["slugs"]:
                report["warnings"].append(f"{slug}: 開催回 {eid} のページがありません(文字だけにしました)")
                return e(label)
            return f'<a href="{U("/events/" + ctx["slugs"][eid] + "/")}">{e(label)}</a>'
        if target.startswith("news:"):
            ns = target[5:]
            if ns not in ctx.get("news_slugs", ()):
                report["warnings"].append(f"{slug}: ニュース {ns} がありません(文字だけにしました)")
                return e(label)
            return f'<a href="{U("/news/" + ns + "/")}">{e(label)}</a>'
        if target.startswith("https://"):
            return f'<a href="{e(target)}" target="_blank" rel="noopener">{e(label)} ↗</a>'
        report["warnings"].append(f"{slug}: リンク先「{target}」が分かりません")
        return e(label)

    def inline(s):
        parts = re.split(r"(\[\[[^\]|]+\|[^\]]+\]\])", s)
        return "".join(link(re.match(r"\[\[([^\]|]+)\|([^\]]+)\]\]", p)) if p.startswith("[[") else e(p) for p in parts)

    # 表のセルの「名前(所属)」は、選手検索にいる選手(公開・成人)と名前が1人だけ合えば選手ページへリンクする
    def name_key(x):
        return players.same_name(x).replace("・", "").replace("･", "").replace("=", "")
    by_name = {}
    for p in ctx.get("players", []):
        by_name.setdefault(name_key(p["name"]), []).append(p)

    def cell(c):
        if "[[" in c:
            return inline(c)
        if " − " in c:  # 「A(所属) − B(所属)」の対戦カードは、1人ずつリンクする
            return " − ".join(cell(x) for x in c.split(" − "))
        m = re.match(r"^([^(（|]+?)([(（].*)?$", c.strip())
        # 高校・中学の選手(未成年)はリンクしない(同じ名前の大人の選手ページへ誤ってつながないように)
        if m and re.search(r"(高|高校|中|中学|学園)[)）]|高等学校|中学校", m.group(2) or ""):
            return inline(c)
        hit = by_name.get(name_key(m.group(1))) if m and m.group(1).strip() else None
        if not hit or len(hit) != 1:
            return inline(c)
        p = hit[0]
        if p not in seen:
            seen.append(p)
        return f'<a href="{U("/players/" + p["id"] + "/")}">{e(m.group(1).strip())}</a>{e(m.group(2) or "")}'

    out = []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = [l.rstrip() for l in block.strip().split("\n")]
        m = PHOTO_RE.fullmatch(lines[0]) if len(lines) == 1 else None
        if m:
            img = {"file": m.group(1), "alt": m.group(2), "credit": m.group(3) or ""}
            root = ctx.get("news_root")
            if root and not os.path.exists(os.path.join(root, IMAGE_DIR, img["file"])):
                report["errors"].append(f"{slug}: 写真 {IMAGE_DIR}/{img['file']} がありません")
                continue
            out.append(image_html(with_size(root, img), e))
            continue
        if lines[0].startswith("## "):
            out.append(f'<h2>{inline(lines[0][3:].strip())}</h2>')
            lines = lines[1:]
            if not lines:
                continue
        if all(l.startswith("|") for l in lines):
            rows = [[c.strip() for c in l.strip("|").split("|")] for l in lines if not re.match(r"^\|[\s:|-]+\|$", l)]
            th = "".join(f"<th>{inline(c)}</th>" for c in rows[0])
            trs = "".join("<tr>" + "".join(f'<td data-l="{e(rows[0][i]) if i < len(rows[0]) else ""}">{cell(c)}</td>' for i, c in enumerate(r)) + "</tr>" for r in rows[1:])
            out.append(f'<div class="nw-tbl"><table><thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table></div>')
        else:
            out.append("<p>" + "<br>".join(inline(l) for l in lines) + "</p>")
    return "".join(out), seen


def by_player(root, ctx):
    """選手ID → その選手が出てくる記事(新しい順)。選手ページの「この選手が出てくるニュース」に使う"""
    quiet = {"errors": [], "warnings": []}
    arts = load(root, quiet)
    ctx = dict(ctx, news_slugs={a["slug"] for a in arts})
    out = {}
    for a in arts:
        for p in render_body(a["body"], ctx, quiet, a["slug"])[1]:
            out.setdefault(p["id"], []).append(a)
    return out


def by_event(root):
    """開催回ID → その開催回の記事(新しい順)。開催回ページの「この大会のニュース」に使う(#221)"""
    out = {}
    for a in load(root, {"errors": [], "warnings": []}):
        if a.get("event_id"):
            out.setdefault(a["event_id"], []).append(a)
    return out


def event_section(arts, e):
    """開催回ページの「この大会のニュース」。リンクの文字は記事の見出しのまま。選手ページへのリンクは足さない"""
    if not arts:
        return ""
    return ('<section id="ev-news"><h2>この大会のニュース</h2><ul class="pl-news">' + "".join(
        f'<li><a href="{U("/news/" + a["slug"] + "/")}">{e(a["title"])}</a><small>{e(fmt_day(a["date"]))}</small></li>'
        for a in arts) + "</ul></section>")


def build(root, ctx, bp, report):
    """ニュースのページ [(path, html, lastmod)]。日本語版だけ"""
    if i18n.en():
        return []
    arts = load(root, report)
    report["articles"] = len(arts)
    clean_sized(root, arts)
    if not arts:
        return []
    e = bp.e
    pages = []
    ctx = dict(ctx, news_slugs={a["slug"] for a in arts}, news_root=root)
    rendered = {a["slug"]: render_body(a["body"], ctx, report, a["slug"]) for a in arts}

    import uww_page
    uww_year = {}

    def side(a, players):
        h = ""
        eid = a.get("event_id")
        if eid and eid in ctx["slugs"]:
            ev = ctx["events_by_id"][eid]
            s = ctx["S"].get(ev["series"], {"id": ev["series"], "name": ev["name"]})
            h += ('<section><h2>この大会のページ</h2><ul>'
                  f'<li><a href="{U("/events/" + ctx["slugs"][eid] + "/")}">{e(bp.event_name(ev, s))}<small>結果・大会情報・動画</small></a></li>'
                  f'<li><a href="{U("/events/" + s["id"] + "/")}">{e(bp.series_name(s))}<small>歴代の開催</small></a></li></ul></section>')
        if players:
            h += '<section><h2>記事に出てくる選手</h2><ul>'
            for p in players:
                n = len(all_results(p, ctx))
                h += f'<li><a href="{U("/players/" + p["id"] + "/")}">{e(p["name"])}<small>{e(p["club"])}{"・大会成績" + str(n) + "件" if n else ""}</small></a></li>'
            h += "</ul></section>"
        # 海外ニュース(出典が UWW の記事)から、その年の国際大会の動画(シニア)の場所へ
        if any("uww.org/" in str(x) for x in a.get("sources") or []):
            y = a["date"][:4]
            if y not in uww_year:
                uww_year[y] = uww_page.year_link(root, ctx, y)
            link = uww_year[y]
            if link:
                h += ('<section><h2>国際大会の動画</h2><ul>'
                      f'<li><a href="{e(link[0])}">{e(y)}年の国際大会の動画(シニア)<small>世界レスリング連合(UWW)の公式動画・{link[1]}本</small></a></li>'
                      '</ul></section>')
        others = [x for x in arts if x["slug"] != a["slug"]][:5]
        if others:
            h += '<section><h2>新着ニュース</h2><ul>' + "".join(
                f'<li><a href="{U("/news/" + x["slug"] + "/")}">{e(x["title"])}<small>{e(fmt_day(x["date"]))}</small></a></li>' for x in others) + "</ul></section>"
        return h

    idx = {a["slug"]: i for i, a in enumerate(arts)}
    # 記事ごとの、同じ大会のスピリッツの記事(本文の下に1本)
    sn = series_names(root)
    sp_by_slug = {}
    for a in arts:
        eid = a.get("event_id")
        if eid and eid in ctx["events_by_id"]:
            ev = ctx["events_by_id"][eid]
            hit = spirits_for_event(root, ev, sn.get(ev["series"], []) + [ev.get("name") or ""], a["date"])
            if hit:
                sp_by_slug[a["slug"]] = hit

    def more(a):
        """記事の本文の下:同じ大会の記事(同じ開催回、無ければ同じ区分)・前後の記事・一覧へ(#321)。
        リンクの文字は記事の見出しのまま。選手ページへのリンクは足さない"""
        i = idx[a["slug"]]
        newer = arts[i - 1] if i > 0 else None
        older = arts[i + 1] if i + 1 < len(arts) else None
        skip = {a["slug"]} | {x["slug"] for x in (newer, older) if x}
        rel = [x for x in arts if a.get("event_id") and x.get("event_id") == a["event_id"] and x["slug"] not in skip]
        title = "同じ大会の記事"
        if not rel and a.get("category"):
            rel = [x for x in arts if x.get("category") == a["category"] and x["slug"] not in skip]
            title = f'{a["category"]}の記事'
        h = '<nav class="nw-more" aria-label="次に読む記事">'
        if rel:
            h += f'<section><h2 data-en="MORE NEWS">{e(title)}</h2><ol class="nw-rows">' + "".join(
                f'<li><a href="{U("/news/" + x["slug"] + "/")}"><time datetime="{e(x["date"])}">'
                f'<span class="nd" aria-hidden="true">{x["date"][5:].replace("-", ".")}</span><span class="sr">{e(fmt_day(x["date"]))}</span></time>'
                f'<span class="nt">{e(x["title"])}</span></a></li>' for x in rel[:4]) + "</ol></section>"
        sp = sp_by_slug.get(a["slug"])
        if sp:
            # 同じ大会のスピリッツの記事(1本。外のサイト)
            h += ('<section><h2 data-en="WRESTLING SPIRITS">レスリング・スピリッツの記事</h2><ol class="nw-rows">'
                  f'<li><a href="{e(sp["url"])}" target="_blank" rel="noopener"><time datetime="{e(sp["date"])}">'
                  f'<span class="nd" aria-hidden="true">{sp["date"][5:].replace("-", ".")}</span><span class="sr">{e(fmt_day(sp["date"]))}</span></time>'
                  f'<span class="nt">{e(sp["title"])}<small class="nw-src">レスリング・スピリッツ(外のサイトが開きます)↗</small></span></a></li></ol></section>')
        if newer or older:
            h += '<div class="nw-pn">'
            if older:
                h += (f'<a class="prev" href="{U("/news/" + older["slug"] + "/")}" rel="prev"><span class="k">‹ 前の記事</span>'
                      f'<span class="nt">{e(older["title"])}</span><small>{e(fmt_day(older["date"]))}</small></a>')
            if newer:
                h += (f'<a class="next" href="{U("/news/" + newer["slug"] + "/")}" rel="next"><span class="k">次の記事 ›</span>'
                      f'<span class="nt">{e(newer["title"])}</span><small>{e(fmt_day(newer["date"]))}</small></a>')
            h += "</div>"
        return h + f'<p class="nw-back"><a href="{U("/news/")}">ニュース一覧へ ›</a></p></nav>'

    # 記事のページ
    for a in arts:
        body, players = rendered[a["slug"]]
        path = f"/news/{a['slug']}/"
        crumbs = [("トップ", "/"), ("ニュース", "/news/"), (a["title"], None)]
        desc = a.get("lead") or a["title"]
        jsonld = {"@context": "https://schema.org", "@graph": [bp.breadcrumb_ld(crumbs), {
            "@type": "NewsArticle", "headline": a["title"], "datePublished": a["date"], "description": desc,
            "url": bp.SITE + path, "mainEntityOfPage": bp.SITE + path, "inLanguage": "ja",
            "author": {"@type": "Organization", "name": bp.SITE_NAME, "url": bp.SITE + "/about/"},
            "publisher": {"@id": bp.ORG_ID}}]}
        # 発行者は、同じページの @graph にある運営者(Organization。bp.head が足す)を @id で指す。
        # 記事の区分・タグ・どの大会の話か・出てくる選手も、機械で読めるようにする(ページの横の欄と同じ範囲)
        art_ld = jsonld["@graph"][1]
        if a.get("category"):
            art_ld["articleSection"] = a["category"]
        if a.get("tags"):
            art_ld["keywords"] = [str(t) for t in a["tags"]]
        eid = a.get("event_id")
        if eid and eid in ctx["slugs"]:
            ev = ctx["events_by_id"][eid]
            s = ctx["S"].get(ev["series"], {"id": ev["series"], "name": ev["name"]})
            eurl = bp.SITE + "/events/" + ctx["slugs"][eid] + "/"
            ename = f"{bp.event_name(ev, s)} {ev['year']}"
            venue = bp.N(ev.get("venue"))
            if ev.get("start") and venue and not ev.get("derived"):
                # 開催回のページの SportsEvent と同じ項目(開催日・会場)。そろわない回は、ページへの参照だけにする
                about = {"@type": "SportsEvent", "name": ename, "sport": "Wrestling", "url": eurl,
                         "startDate": ev["start"], "endDate": ev.get("end") or ev["start"],
                         "eventStatus": "https://schema.org/" + bp.SCHEMA_STATUS.get(bp.view_status(ev), "EventScheduled"),
                         "location": {"@type": "Place", "name": venue}}
                addr = bp.venue_address(ev.get("venue") or "", (ev.get("organizers") or {}).get("会場", ""))
                if addr:
                    about["location"]["address"] = addr
            else:
                about = {"@type": "WebPage", "name": ename, "url": eurl}
            art_ld["about"] = about
        # 出てくる選手は、横の欄「記事に出てくる選手」と同じ一覧(選手ページがある人だけ。高校生以下は入らない)
        if players:
            art_ld["mentions"] = [{"@type": "Person", "name": p["name"], "url": bp.SITE + "/players/" + p["id"] + "/"} for p in players]
        # 記事の元になった発表・記事(news.json の sources)。AI や検索エンジンが出典を機械で読めるようにする
        srcs = [s for s in a.get("sources") or [] if isinstance(s, str) and s.startswith("http")]
        if srcs:
            jsonld["@graph"][1]["isBasedOn"] = srcs
        img = a.get("image")
        og = f"{bp.SITE}/{IMAGE_DIR}/{img['file']}" if img else ""
        # 代表画像:記事の写真。無い記事はサイトの共有画像(Google の記事の表示に image が要るため)。
        # 動画のサムネイルは使わない(高校生以下の選手が大きく写ることがあるため)
        jsonld["@graph"][1]["image"] = og or bp.OG_DEFAULT.split("?")[0]
        # 記事に更新日の記録は無いので、公開日と同じ
        jsonld["@graph"][1]["dateModified"] = a["date"]
        h = bp.head(f"{a['title']}|{bp.SITE_NAME}", desc, path, og, jsonld, ctx["css"], alternates=False)
        tags = "".join(f'<span>#{e(t)}</span>' for t in a.get("tags") or [])
        h += ('<div class="nw"><div class="wrap nw-grid"><main id="content" class="nw-main">' + bp.breadcrumb_html(crumbs)
              + '<p class="nw-eye"><span class="nw-en" aria-hidden="true">NEWS</span>'
              + (f'<span class="nw-cat">{e(a["category"])}</span>' if a.get("category") else "") + "</p>"
              + f'<h1>{e(a["title"])}</h1>'
              + f'<p class="nw-meta"><b>{e(bp.SITE_NAME)}</b><time datetime="{e(a["date"])}">{e(fmt_day(a["date"]))}</time></p>'
              + (image_html(img, e, top=True) if img else "")
              + f'<div class="nw-body">{body}</div>'
              + (f'<p class="nw-tags">{tags}</p>' if tags else "")
              + more(a)
              + f'</main><aside class="nw-side">{side(a, players)}</aside></div></div>')
        h += bp.footer(ctx["as_of"])
        pages.append((path, h, a["date"]))

    # 一覧のページ
    path = "/news/"
    crumbs = [("トップ", "/"), ("ニュース", None)]
    desc = "レスリングの大会の結果や話題を、Japan Wrestling Channel がまとめたニュースです。"
    jsonld = {"@context": "https://schema.org", "@graph": [bp.breadcrumb_ld(crumbs), {
        "@type": "CollectionPage", "name": "ニュース", "url": bp.SITE + path,
        "hasPart": [{"@type": "NewsArticle", "headline": a["title"], "url": bp.SITE + f"/news/{a['slug']}/", "datePublished": a["date"]} for a in arts]}]}
    # 検索結果に出る説明文(画面の文 desc とは別)。大会の名前は、記事が多い順に、今ある記事の区分から取る
    cats = [c for c, _ in Counter(a.get("category") or "" for a in arts).most_common() if c and "(" not in c][:3]
    meta_desc = ("レスリングのニュースと大会結果。" + ("・".join(cats) + "などの" if cats else "大会の")
                 + f"結果と話題を、出典を付けて Japan Wrestling Channel がまとめています。記事{len(arts)}本を新しい順に掲載。")
    h = bp.head(f"レスリングニュース・大会結果|{bp.SITE_NAME}", meta_desc, path, "", jsonld, ctx["css"], alternates=False)
    h += list_html(arts, ctx, bp, crumbs, desc)
    h += bp.footer(ctx["as_of"])
    pages.append((path, h, arts[0]["date"]))
    return pages


def fetch_spirits(root, keep=400):
    """レスリング・スピリッツの記事の一覧(RSS)を取り、spirits_feed.json に入れる(毎朝の自動更新から呼ぶ)。
    取れなかったときは前のファイルのまま。[{title, url, date}] を新しい順に keep 本。
    RSS には新しい記事しか無いので、前に取った記事も残して貯める(記事の下の「同じ大会の記事」が
    1〜2週間で消えないように。一覧の右の欄は SPIRITS_SHOW 本で切るので見た目は変わらない)"""
    import urllib.request
    import xml.etree.ElementTree as ET
    from email.utils import parsedate_to_datetime
    from datetime import timedelta, timezone
    path = os.path.join(root, SPIRITS_JSON)
    old = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            old = json.load(f).get("items", [])
    req = urllib.request.Request(SPIRITS_FEED, headers={"User-Agent": "JapanWrestlingChannel-archive/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        root_el = ET.fromstring(r.read())
    jst = timezone(timedelta(hours=9))
    new = []
    for it in root_el.iter("item"):
        title, url, pub = ((it.findtext(k) or "").strip() for k in ("title", "link", "pubDate"))
        if not title or not url.startswith("https://wrestling-spirits.jp/"):
            continue
        try:
            day = parsedate_to_datetime(pub).astimezone(jst).strftime("%Y-%m-%d")
        except (TypeError, ValueError):
            continue
        new.append({"title": title, "url": url, "date": day})
    seen, items = set(), []
    for x in new + old:
        if x["url"] not in seen:
            seen.add(x["url"])
            items.append(x)
    items = sorted(items, key=lambda x: x["date"], reverse=True)[:keep]
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"about": "自動生成。レスリング・スピリッツの新着記事(news.py の fetch_spirits)。手で編集しない", "items": items},
                  f, ensure_ascii=False, indent=1)
    return f"{len(new)}本を取得(保存 {len(items)}本)"


def spirits_items(root):
    """一覧の右の欄に出すスピリッツの記事(新しい順に SPIRITS_SHOW 本)"""
    path = os.path.join(root, SPIRITS_JSON)
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        items = json.load(f).get("items", [])
    return items[:SPIRITS_SHOW]


SP_DATE_RE = re.compile(r"^(\d{1,2})\.(\d{1,2})(?:[～~〜-]\d{1,2}(?:\.\d{1,2})?)?")


def _sp_norm(t):
    """見出しと大会名を比べやすくする(空白・「レスリング」「大会」「U15」を除く。U15 は中学選抜の名前の揺れ)"""
    t = re.sub(r"\s", "", t)
    for w in ("レスリング", "大会", "U15"):
        t = t.replace(w, "")
    return t


def spirits_for_event(root, ev, names, after=""):
    """開催回 ev と同じ大会だと確かめられたスピリッツの記事を1本。無ければ None。
    当てはまる記事のうち、こちらの記事の日付(after)以後でいちばん早いもの(その日の試合の記事が出やすい)。
    無ければ、いちばん新しいもの。
    同じ大会とみなすのは、見出しに次のどちらかがあるときだけ(ほかの年・ほかの大会の記事を出さないため)。
      ・「<開催年>年<大会名>」(例:2026年全日本大学選手権)。年と大会名の間に何も挟まらない
      ・先頭が開催回の始まりの日の「月.日」(例:11.21～23東京都知事杯…)で、そのあとに大会名を含む
    大会名は series_aliases.json の表示名・別名と開催回の名前(names)。記事の日付は開催の30日前〜60日後の間だけ。
    【リンク】(ほかの媒体の記事の紹介)は出さない"""
    import datetime
    if not ev.get("start") or not ev.get("year"):
        return None
    keys = {k for k in (_sp_norm(n) for n in names if n) if len(k) >= 4}
    if not keys:
        return None
    try:
        start = datetime.date.fromisoformat(ev["start"])
        end = datetime.date.fromisoformat(ev.get("end") or ev["start"])
    except ValueError:
        return None
    path = os.path.join(root, SPIRITS_JSON)
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        items = json.load(f).get("items", [])
    hits = []
    for x in reversed(items):  # 古い順
        title = x.get("title") or ""
        if title.startswith("【リンク】") or not str(x.get("url") or "").startswith("https://wrestling-spirits.jp/"):
            continue
        try:
            day = datetime.date.fromisoformat(x.get("date") or "")
        except ValueError:
            continue
        if not (start - datetime.timedelta(days=30) <= day <= end + datetime.timedelta(days=60)):
            continue
        t = _sp_norm(title)
        ok = any(f'{ev["year"]}年{k}' in t for k in keys)
        if not ok:
            m = SP_DATE_RE.match(t)
            if m and (int(m.group(1)), int(m.group(2))) == (start.month, start.day):
                ok = any(k in t[m.end():] for k in keys)
        if ok:
            hits.append(x)
    later = [x for x in hits if x["date"] >= after]
    return (later[0] if later else hits[-1]) if hits else None


def series_names(root):
    """series_aliases.json の series_id → [表示名, 別名…]"""
    path = os.path.join(root, "series_aliases.json")
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return {s["series_id"]: [s.get("display_name") or ""] + list(s.get("search_aliases") or [])
                for s in json.load(f).get("series", []) if s.get("series_id")}


def list_html(arts, ctx, bp, crumbs, desc):
    """ニュース一覧の本体(#321)。サイトのテーマ(黒が標準・白テーマなら白)に合わせる。
    最新の1本を大きく、残りは月ごとの見出し(h2)で区切った「日付+区分+見出し+リード」の列。記事は全部 HTML のリンクで出す。
    区分のチップは CSS だけで絞り込む(:has() が使えないブラウザではチップを出さず、全部の記事が見える)"""
    import datetime
    e = bp.e
    cats = []
    for a in arts:
        if a.get("category") and a["category"] not in cats:
            cats.append(a["category"])
    cid = {c: f"c{i}" for i, c in enumerate(cats)}
    chips = len(cats) > 1

    def cls(a, extra=""):
        return "nl-item" + (f' {cid[a["category"]]}' if a.get("category") else "") + extra

    def when(a, wd=False):
        """日付は Teko の数字(読み上げは「2026年11月7日(土)」)"""
        y, m, d = map(int, a["date"].split("-"))
        return (f'<time datetime="{e(a["date"])}"><span class="nd" aria-hidden="true">{m:02d}.{d:02d}</span>'
                + (f'<span class="nwd" aria-hidden="true">{WEEK[datetime.date(y, m, d).weekday()]}</span>' if wd else "")
                + f'<span class="sr">{e(fmt_day(a["date"]))}</span></time>')

    def href(a):
        return U("/news/" + a["slug"] + "/")

    h = '<div class="nl">'
    if chips:
        # 絞り込みの決まりは区分の数だけあるので、このページの中に書く
        h += "<style>" + "".join(
            f".nl:has(#nf-{k}:checked) .nl-item:not(.{k}),.nl:has(#nf-{k}:checked) .nl-month:not(:has(.{k})){{display:none}}"
            for k in cid.values()) + "</style>"
    h += ('<div class="wrap"><main id="content">' + bp.breadcrumb_html(crumbs)
          + f'<header class="nl-h"><h1 data-en="NEWS">ニュース</h1><p>{e(desc)}<span class="nl-n">全<b class="num">{len(arts)}</b>本</span></p></header>')
    if chips:
        h += ('<fieldset class="nl-f"><legend class="sr">区分で絞り込む</legend><div class="nl-fs">'
              f'<input type="radio" name="nf" id="nf-all" checked><label for="nf-all">すべて<b class="num">{len(arts)}</b></label>'
              + "".join(f'<input type="radio" name="nf" id="nf-{k}"><label for="nf-{k}">{e(c)}<b class="num">{sum(1 for a in arts if a.get("category") == c)}</b></label>'
                        for c, k in cid.items()) + "</div></fieldset>")
    h += '<div class="nl-grid"><div class="nl-main">'
    # 最新の1本(写真がある記事は写真とクレジットつき)
    a = arts[0]
    img = a.get("image")
    wh = f' width="{img["w"]}" height="{img["h"]}"' if img and img.get("w") else ""
    h += (f'<article class="{cls(a, " nl-top" + ("" if img else " noimg"))}"><a href="{href(a)}">'
          + (f'<span class="nl-img"><img src="/{IMAGE_DIR}/{e(img["file"])}"{srcset_attr(img, e, "(max-width:900px) 100vw, 880px")} alt="{e(img.get("alt") or "")}"{wh} decoding="async" fetchpriority="high">'
             + (f'<small class="nl-cr">{e(img["credit"])}</small>' if img.get("credit") else "") + "</span>" if img else "")
          + '<span class="nl-tx"><span class="nl-k"><span class="nl-new">LATEST</span>' + when(a)
          + (f'<span class="nc">{e(a["category"])}</span>' if a.get("category") else "")
          + f'</span><span class="nt">{e(a["title"])}</span>'
          + (f'<span class="nl-l">{e(a["lead"])}</span>' if a.get("lead") else "")
          + "</span></a></article>")
    # 残りは月ごとの列
    months = []
    for a in arts[1:]:
        if not months or months[-1][0] != a["date"][:7]:
            months.append((a["date"][:7], []))
        months[-1][1].append(a)
    for ym, items in months:
        y, m = ym.split("-")
        h += (f'<section class="nl-month" aria-labelledby="m{y}{m}"><h2 id="m{y}{m}"><span class="num">{y}</span>年<span class="num">{int(m)}</span>月</h2>'
              '<ol class="nl-rows">')
        for a in items:
            h += (f'<li class="{cls(a)}"><a href="{href(a)}">' + when(a, True) + '<span class="nl-tx">'
                  + (f'<span class="nc">{e(a["category"])}</span>' if a.get("category") else "")
                  + f'<span class="nt">{e(a["title"])}</span>'
                  + (f'<span class="nl-l">{e(a["lead"])}</span>' if a.get("lead") else "")
                  + "</span></a></li>")
        h += "</ol></section>"
    h += '</div><aside class="nl-side">'
    # 記事がある大会のページ(大会名へのリンクだけ。選手ページへのリンクは足さない)
    evs = []
    for a in arts:
        eid = a.get("event_id")
        if eid and eid in ctx["slugs"] and eid not in evs:
            evs.append(eid)
    if evs:
        h += '<section aria-labelledby="nl-ev-h"><h2 id="nl-ev-h" data-en="TOURNAMENTS">記事がある大会</h2><ul>'
        for eid in evs:
            ev = ctx["events_by_id"][eid]
            s = ctx["S"].get(ev["series"], {"id": ev["series"], "name": ev["name"]})
            n = sum(1 for a in arts if a.get("event_id") == eid)
            h += (f'<li><a href="{U("/events/" + ctx["slugs"][eid] + "/")}">{e(bp.event_name(ev, s))}'
                  f'<small>{ev["year"]}年・記事{n}本</small></a></li>')
        h += "</ul></section>"
    sp = spirits_items(ctx.get("root", "."))
    if sp:
        h += ('<section aria-labelledby="nl-sp-h"><h2 id="nl-sp-h" data-en="WRESTLING SPIRITS">レスリング・スピリッツの新着</h2>'
              '<p class="nl-sp-n">提携しているレスリング専門のWebメディアの記事です(外のサイトが開きます)</p><ul>'
              + "".join(f'<li><a href="{e(x["url"])}" target="_blank" rel="noopener">{e(x["title"])}'
                        f'<small>{e(fmt_day(x["date"]))}・レスリング・スピリッツ ↗</small></a></li>' for x in sp)
              + '</ul><p class="nl-sp-more"><a href="https://wrestling-spirits.jp/" target="_blank" rel="noopener">レスリング・スピリッツのサイトへ ↗</a></p></section>')
    h += (f'<section aria-labelledby="nl-go-h"><h2 id="nl-go-h" data-en="SEARCH">大会を探す</h2><ul>'
          f'<li><a href="{U("/events/calendar/")}">大会カレンダー<small>これからの大会・最近の大会</small></a></li>'
          f'<li><a href="{U("/events/")}">大会一覧<small>結果・動画のある大会</small></a></li></ul></section>')
    return h + "</aside></div></main></div></div>"


# 白地の記事。ヘッダー・フッターはほかのページと同じ黒のまま、間の帯だけ白テーマの色にする
NEWS_CSS = """
.nw{--bg:#f2f3f5;--surface:#ffffff;--surface-2:#eef0f4;--ink:#1d1f23;--ink2:#4a4f58;--ink3:#626873;--line:#e2e4e8;--line-hi:#c4c8d0;
  --pink:#c8102e;--pink-deep:#a50d26;--pink-line:#f0bcc4;--link:#0b57c2;background:var(--bg);color:var(--ink);padding:18px 0 48px;color-scheme:light}
.nw-grid{display:grid;grid-template-columns:minmax(0,1fr) 300px;gap:20px;align-items:start}
@media (max-width:860px){.nw-grid{grid-template-columns:1fr}}
.nw-main{background:var(--surface);border:1px solid var(--line);border-radius:6px;padding:22px 28px 28px;min-width:0}
@media (max-width:520px){.nw-main{padding:16px 16px 22px}}
.nw .crumbs a{color:var(--ink2)}
.nw h1{font-size:26px;line-height:1.5;margin:4px 0 10px;font-weight:700;letter-spacing:.01em;text-wrap:balance}
@media (max-width:520px){.nw h1{font-size:21px}}
.nw-cat{font-size:12px;font-weight:700;color:var(--pink)}
.nw-meta{display:flex;flex-wrap:wrap;gap:4px 14px;font-size:13px;color:var(--ink3);margin:0 0 18px;padding-bottom:14px;border-bottom:1px solid var(--line)}
.nw-meta b{color:var(--ink)}
.nw-body{font-size:16px;line-height:1.95;max-width:680px}
.nw-fig{margin:0 0 22px;max-width:680px}
.nw-fig img{display:block;width:100%;height:auto;border-radius:6px;background:var(--surface-2)}
.nw-fig figcaption{margin-top:6px;font-size:12px;color:var(--ink3);text-align:right}
.nw-body p{margin:0 0 1.2em}
.nw-body a{color:var(--link);text-decoration:underline;text-decoration-thickness:1px;text-underline-offset:3px}
.nw-body a:hover{text-decoration-thickness:2px}
.nw-body h2{font-size:17px;line-height:1.5;margin:1.8em 0 .7em;padding-left:10px;border-left:4px solid var(--pink)}
.nw-tbl{overflow-x:auto;border:1px solid var(--line);border-radius:4px;margin:0 0 1.2em}
.nw-tbl table{border-collapse:collapse;width:100%;min-width:520px;font-size:14px;line-height:1.6}
.nw-tbl th,.nw-tbl td{padding:8px 10px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
.nw-tbl th{background:var(--surface-2);color:var(--ink2);font-weight:500;font-size:12.5px;white-space:nowrap}
.nw-tbl td:first-child{white-space:nowrap;color:var(--ink2);font-variant-numeric:tabular-nums}
/* スマートフォンでは表を1行ずつのカードにする(横にはみ出さない) */
@media (max-width:520px){.nw-tbl{border:0;overflow:visible}.nw-tbl table{min-width:0}.nw-tbl thead{display:none}
  .nw-tbl tr{display:block;border:1px solid var(--line);border-radius:4px;padding:8px 12px;margin-bottom:8px}
  .nw-tbl td{display:flex;gap:10px;border:0;padding:2px 0}
  .nw-tbl td::before{content:attr(data-l);flex:0 0 4.5em;color:var(--ink3);font-size:12px;padding-top:2px}
  .nw-tbl td:nth-child(2){font-weight:700}}
.nw-tags{display:flex;flex-wrap:wrap;gap:6px;margin:18px 0 0}
.nw-tags span{background:var(--surface-2);font-size:12.5px;padding:3px 10px;border-radius:999px;color:var(--ink2)}
.nw-side{display:grid;gap:16px;min-width:0}
.nw-side section{background:var(--surface);border:1px solid var(--line);border-radius:6px;padding:14px 16px}
.nw-side h2{font-size:14px;margin:0 0 6px;padding-bottom:8px;border-bottom:2px solid var(--pink)}
.nw-side ul{list-style:none;margin:0;padding:0}
.nw-side li+li{border-top:1px solid var(--line)}
.nw-side a{display:block;padding:9px 0;color:var(--ink);text-decoration:none;font-size:14px;line-height:1.55}
.nw-side a:hover{color:var(--link)}
.nw-side small{display:block;color:var(--ink3);font-size:12px}
.nw :focus-visible{outline-color:var(--pink)}
/* 記事の上の細い英字(トップの「最新ニュース」・選手ページ・大会ページと同じ調子) */
.nw-eye{display:flex;flex-wrap:wrap;align-items:baseline;gap:2px 12px;margin:2px 0 0}
.nw-en{font-family:var(--num);font-weight:600;font-size:15px;letter-spacing:.18em;line-height:1.3;color:var(--pink)}
/* 記事の本文の下:同じ大会の記事・前後の記事・一覧へ(#321) */
.nw-more{margin:36px 0 0;max-width:680px}
.nw-more h2{font-size:19px;font-weight:900;line-height:1.4;margin:0;padding-bottom:8px;border-bottom:2px solid var(--pink)}
.nw-more h2::before{content:attr(data-en);display:block;font-family:var(--num);font-weight:600;font-size:14px;letter-spacing:.18em;line-height:1.3;color:var(--pink)}
.nw-rows{list-style:none;margin:0 0 26px;padding:0}
.nw-rows a{display:grid;grid-template-columns:58px minmax(0,1fr);column-gap:12px;align-items:baseline;padding:12px 0;border-bottom:1px solid var(--line);color:var(--ink);text-decoration:none}
.nw-rows .nd{font-family:var(--num);font-weight:600;font-size:25px;line-height:1.1;letter-spacing:.02em;color:var(--pink)}
.nw-rows .nt{font-size:15px;font-weight:700;line-height:1.6}
.nw-rows a:hover .nt{color:var(--link);text-decoration:underline}
.nw-rows .nw-src{display:block;margin-top:2px;font-size:12px;font-weight:400;color:var(--ink3)}
.nw-pn{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:0 0 22px}
.nw-pn a{display:flex;flex-direction:column;gap:4px;min-width:0;padding:14px 16px;border:1px solid var(--line-hi);border-radius:8px;color:var(--ink);text-decoration:none}
.nw-pn .next{grid-column:2;text-align:right}
.nw-pn .k{font-size:12.5px;font-weight:700;color:var(--pink)}
.nw-pn .nt{font-size:14.5px;font-weight:700;line-height:1.6}
.nw-pn small{font-size:12px;color:var(--ink3)}
.nw-pn a:hover{border-color:var(--pink)}
.nw-pn a:hover .nt{color:var(--link)}
@media (max-width:520px){.nw-pn{grid-template-columns:1fr}.nw-pn .next{grid-column:auto}}
.nw-back{margin:0;text-align:center}
.nw-back a{display:inline-block;padding:12px 30px;border-radius:999px;background:var(--pink);color:var(--surface);font-size:15px;font-weight:700;text-decoration:none}
.nw-back a:hover{background:var(--pink-deep)}

/* ニュース一覧(#321)。サイトのテーマのまま(黒が標準・白テーマなら白) */
.nl{padding:6px 0 56px}
.nl-h{margin:10px 0 20px}
.nl-h h1{margin:0;font-size:34px;font-weight:900;line-height:1.3;letter-spacing:.01em}
.nl-h h1::before{content:attr(data-en);display:block;font-family:var(--num);font-weight:600;font-size:17px;letter-spacing:.2em;line-height:1.3;color:var(--pink)}
.nl-h p{margin:6px 0 0;font-size:14px;line-height:1.7;color:var(--ink2)}
.nl-n{margin-left:12px;color:var(--ink3);white-space:nowrap}
.nl-n .num{margin:0 3px;font-size:21px;line-height:1;color:var(--ink)}
/* 区分のチップ。CSS の :has() で絞り込む。使えないブラウザでは出さない(全部の記事が見える) */
.nl-f{display:none;min-width:0;margin:0 0 26px;padding:0;border:0}
@supports selector(:has(*)){.nl-f{display:block}}
.nl-fs{display:flex;flex-wrap:wrap;gap:8px}
.nl-f input{position:absolute;width:1px;height:1px;opacity:0;pointer-events:none}
.nl-f label{display:inline-flex;align-items:baseline;gap:7px;padding:8px 15px 7px;border:1px solid var(--line-hi);border-radius:999px;font-size:13px;font-weight:700;line-height:1.4;color:var(--ink);white-space:nowrap;cursor:pointer;user-select:none}
.nl-f label .num{font-size:17px;line-height:1;color:var(--ink3)}
.nl-f label:hover{border-color:var(--pink);color:var(--pink)}
.nl-f input:checked+label{background:var(--pink-fill);border-color:var(--pink-fill);color:var(--on-navy)}
.nl-f input:checked+label .num{color:inherit}
.nl-f input:focus-visible+label{outline:2px solid var(--pink);outline-offset:2px}
.nl-grid{display:grid;grid-template-columns:minmax(0,1fr) 280px;gap:32px 48px;align-items:start}
/* 最新の1本 */
.nl-top{margin:0 0 36px}
.nl-top>a{display:flex;flex-direction:column;gap:14px;color:var(--ink);text-decoration:none}
.nl-top.noimg>a{display:block;padding:28px 32px 30px;border:1px solid var(--line);border-top:3px solid var(--pink-fill);border-radius:10px;background:var(--surface)}
.nl-img img{display:block;width:100%;height:auto;aspect-ratio:16/9;object-fit:cover;border-radius:10px;background:var(--surface-2)}
.nl-tx{display:flex;flex-direction:column;gap:6px;min-width:0}
.nl-k{display:flex;flex-wrap:wrap;align-items:center;gap:4px 12px}
.nl-new{padding:3px 8px 1px;border-radius:3px;background:var(--pink-fill);color:var(--on-navy);font-family:var(--num);font-weight:600;font-size:14px;letter-spacing:.16em;line-height:1.2}
.nl-top .nd{font-family:var(--num);font-weight:600;font-size:30px;line-height:1;letter-spacing:.02em;color:var(--pink)}
.nl-top .nc{font-size:12.5px;font-weight:700;color:var(--ink2)}
.nl-top .nt{font-size:28px;font-weight:900;line-height:1.4;word-break:auto-phrase;text-wrap:balance}
.nl-top.noimg .nt{font-size:32px}
.nl-l{font-size:14px;line-height:1.8;color:var(--ink2)}
.nl-top .nl-l{font-size:15px}
.nl-top a:hover .nt,.nl-rows a:hover .nt{text-decoration:underline}
.nl-img{display:block}
.nl-cr{display:block;margin-top:6px;font-size:12px;color:var(--ink3);text-align:right}
/* 月ごとの列 */
.nl-month{margin:0 0 32px}
.nl-month h2{display:flex;align-items:baseline;margin:0;padding:0 0 8px;border-bottom:2px solid var(--pink-fill);font-size:15px;font-weight:700;color:var(--ink2)}
.nl-month h2 .num{margin:0 3px;font-size:30px;line-height:1;color:var(--ink)}
.nl-month h2 .num:first-child{margin-left:0}
.nl-rows{list-style:none;margin:0;padding:0}
.nl-rows a{display:grid;grid-template-columns:72px minmax(0,1fr);column-gap:18px;padding:16px 0;border-bottom:1px solid var(--line);color:var(--ink);text-decoration:none}
.nl-rows time{display:flex;flex-direction:column}
.nl-rows .nd{font-family:var(--num);font-weight:600;font-size:30px;line-height:1.05;letter-spacing:.02em;color:var(--pink)}
.nwd{font-size:12px;font-weight:700;color:var(--ink3)}
.nl-rows .nc{font-size:12px;font-weight:700;color:var(--ink3)}
.nl-rows .nt{font-size:17px;font-weight:700;line-height:1.55;word-break:auto-phrase}
.nl-rows .nl-l{margin-top:2px;font-size:13.5px;line-height:1.75;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
/* 横の欄 */
.nl-side{display:grid;gap:28px;min-width:0}
.nl-side h2{margin:0;padding-bottom:8px;border-bottom:2px solid var(--pink-fill);font-size:17px;font-weight:900;line-height:1.4}
.nl-side h2::before{content:attr(data-en);display:block;font-family:var(--num);font-weight:600;font-size:13px;letter-spacing:.18em;line-height:1.3;color:var(--pink)}
.nl-side ul{list-style:none;margin:0;padding:0}
.nl-side li{border-bottom:1px solid var(--line)}
.nl-side a{display:block;padding:11px 0;color:var(--ink);font-size:14px;font-weight:700;line-height:1.55;text-decoration:none}
.nl-side a:hover{color:var(--pink)}
.nl-side small{display:block;font-size:12px;font-weight:400;color:var(--ink3)}
.nl-side .nl-sp-n{margin:8px 0 0;font-size:12px;color:var(--ink3)}
.nl-side .nl-sp-more{margin:10px 0 0}
.nl-side .nl-sp-more a{display:inline;padding:0;font-size:13px;color:var(--pink)}
@media (max-width:900px){.nl-grid{grid-template-columns:minmax(0,1fr)}}
@media (max-width:760px){
  .nl-h h1{font-size:26px}
  .nl-h h1::before{font-size:15px}
  .nl-fs{flex-wrap:nowrap;overflow-x:auto;margin:0 -16px;padding:0 16px 4px;scrollbar-width:none}
  .nl-fs::-webkit-scrollbar{display:none}
  .nl-f label{flex:0 0 auto}
  .nl-top.noimg>a{padding:20px 18px 22px}
  .nl-top .nt,.nl-top.noimg .nt{font-size:22px}
  .nl-top .nd{font-size:26px}
  .nl-month h2 .num{font-size:26px}
  .nl-rows a{grid-template-columns:60px minmax(0,1fr);column-gap:12px;padding:14px 0}
  .nl-rows .nd{font-size:24px}
  .nl-rows .nt{font-size:15.5px}
  .nl-rows .nl-l{font-size:13px}
}
"""
