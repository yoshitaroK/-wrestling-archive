"""
大会カレンダー(/events/calendar/)の生成

master_events.json(data.json の events)に入っている大会を月ごとのカレンダーに並べる。
大会を押すと、次の順でリンク先を決める。
  1. その開催回のページがある(動画がある)→ 開催回ページ
  2. 大会(系列)のページがある           → 大会ページ(過去の開催回の動画が見られる)
  3. どちらもないが公式の情報源URLがある → 公式サイト(別タブ)
  4. どれもない                         → リンクなし(名前だけ表示)
events/ フォルダの中に作るので、自動更新の保存対象(update.yml)を変える必要はない。

forecast_events.json(手で編集)の大会も並べる。
  - kind "forecast": まだ正式に決まっていない国内大会の予想日程。「予想」の札と出典を出す。
    同じ大会(series)・同じ年の開催回が master_events.json に入ったら(正式な日程が分かったら)出さない
  - kind "intl"    : 国際大会(UWW発表の日程)。「国際大会」の札を出し、国際大会の動画ページへリンクする
  - "month" だけの大会(日にちが未定)は、カレンダーのマスには出さず、その月の一覧の最後に「○月中」として出す
  - 終わりの日が過ぎた大会は出さない
"""
import hashlib
import json
import os
import re
from urllib.parse import quote, urlencode, urlsplit
from datetime import datetime, timedelta, timezone

import i18n
from i18n import L, U, N

JST = timezone(timedelta(hours=9))
SITE = "https://japanwrestlingchannel.com"
FORECAST_FILE = "forecast_events.json"
UWW_CATS = {"senior", "u23", "u20", "u17"}   # 国際大会の動画ページ(/uww/<区分>/)がある区分
ICS_DIR = "/events/calendar/ics/"   # 「カレンダーに追加」用のファイル(.ics)を置く場所。ビルドのたびに作り直す
# カレンダーの登録(購読)用。登録した人のアプリが何度も読みに来るので、アドレスは変えない・消さない(#365)
FEED_NAME = "calendar.ics"                    # 大会ごと: /events/<大会>/calendar.ics
FEED_ALL = "/events/calendar/all.ics"         # 日本で開かれる大会をまとめたもの
OFFICIAL_HOST = "japan-wrestling.jp"          # 日程の出典がここにある開催回だけを入れる


def today_jst():
    return datetime.now(JST).strftime("%Y-%m-%d")


def ics_text(s):
    return str(s or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def ics_fold(line):
    """iCalendar の決まりで、1行を75バイト以内に折り返す"""
    out, cur = [], b""
    for ch in line:
        b = ch.encode("utf-8")
        if len(cur) + len(b) > (75 if not out else 74):
            out.append(cur.decode("utf-8"))
            cur = b""
        cur += b
    out.append(cur.decode("utf-8"))
    return "\r\n ".join(out)


def ics_key(key):
    """大会の id から作る、.ics のファイル名と UID のもと。「カレンダーに追加」と購読で同じ UID になるように、どちらもこれを使う"""
    k = re.sub(r"[^a-z0-9-]", "", key.lower())
    return k if k == key.lower() else k + "-" + hashlib.md5(key.encode("utf-8")).hexdigest()[:6]


def add_to_calendar(key, name, start, end, venue, url, ctx):
    """これから開催される大会の「カレンダーに追加」。Google カレンダーのURLと .ics ファイルのURLを返し、
    .ics の中身は ctx["ics"] に入れておく(build_pages.build() がまとめて書き出す)"""
    end1 = (datetime.strptime(end or start, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y%m%d")
    s0 = start.replace("-", "")
    page = (SITE + url) if url.startswith("/") else url
    detail = (L("大会の情報と配信:", "Tournament info and streams: ") + page) if page else ""
    gc = "https://calendar.google.com/calendar/render?" + urlencode(
        {"action": "TEMPLATE", "text": name, "dates": f"{s0}/{end1}", "location": venue or "", "details": detail})
    k = ics_key(key)
    ic = U(ICS_DIR + k + ".ics")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Japan Wrestling Channel//Archive//" + L("JA", "EN"), "CALSCALE:GREGORIAN",
             "METHOD:PUBLISH", "BEGIN:VEVENT", f"UID:{k}@japanwrestlingchannel.com", f"DTSTAMP:{s0}T000000Z",
             f"DTSTART;VALUE=DATE:{s0}", f"DTEND;VALUE=DATE:{end1}", "SUMMARY:" + ics_text(name)]
    if venue:
        lines.append("LOCATION:" + ics_text(venue))
    if page:
        lines += ["URL:" + page, "DESCRIPTION:" + ics_text(detail)]
    lines += ["END:VEVENT", "END:VCALENDAR"]
    ctx.setdefault("ics", {})[ic] = "\r\n".join(ics_fold(x) for x in lines) + "\r\n"
    return gc, ic


def add_buttons_html(gc, ic, e, cls="elink"):
    return (f'<a class="{cls} addcal" href="{e(gc)}" target="_blank" rel="noopener">{L("Google カレンダーに追加", "Add to Google Calendar")} ↗</a>'
            f'<a class="{cls} addcal" href="{e(ic)}" download>{L("iPhone・Outlook などに追加(.ics)", "Add to Apple / Outlook (.ics)")}</a>')


DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}")
MONTH_RE = re.compile(r"^(\d{4})-(\d{2})$")


def load_forecast(root=None):
    path = os.path.join(root or os.path.dirname(os.path.abspath(__file__)), FORECAST_FILE)
    if not os.path.exists(path):
        return {"sources": {}, "events": []}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def month_last_day(ym):
    y, m = int(ym[:4]), int(ym[5:7])
    nxt = datetime(y + (m == 12), m % 12 + 1, 1)
    return (nxt - timedelta(days=1)).strftime("%Y-%m-%d")


def forecast_entries(data, ctx, fc=None):
    """forecast_events.json の大会をカレンダーの形にする"""
    fc = fc if fc is not None else load_forecast()
    S, today = ctx["S"], today_jst()
    have = {(ev.get("series"), (ev.get("start") or "")[:4]) for ev in data["events"] if DATE_RE.match(ev.get("start") or "")}
    out = []
    for x in fc.get("events") or []:
        k = x.get("kind")
        if k not in ("forecast", "intl"):
            continue
        m = MONTH_RE.match(x.get("month") or "")
        if m:
            s, e = x["month"] + "-01", month_last_day(x["month"])
        elif DATE_RE.match(x.get("start") or ""):
            s, e = x["start"][:10], (x.get("end") or x["start"])[:10]
        else:
            continue
        if e < today:
            continue
        ser = x.get("series") or ""
        if k == "forecast" and ser and (ser, s[:4]) in have:
            continue   # 正式な日程が master_events.json に入った
        name = x.get("name") or ""
        if i18n.en():
            name = N(S.get(ser, {}).get("name") or name) if ser and S.get(ser, {}).get("name") else N(name)
        url = ""
        if k == "forecast" and ser and S.get(ser, {}).get("n"):
            url = U(f"/events/{ser}/")
        elif k == "intl":
            cat = x.get("uww") or ""
            url = U(f"/uww/{cat}/") if cat in UWW_CATS else ""
        src = (fc.get("sources") or {}).get(x.get("source") or "", {})
        if k == "forecast":
            nt = L(f"予想:{src.get('site', '')}調べ" if src.get("site") else "予想", "Projected date (not yet announced)")
            if x.get("official"):
                nt += L("。" + x["official"], "; matches the Japan Wrestling Federation's announcement")
        else:
            nt = L("世界レスリング連合(UWW)発表の日程", "Dates announced by United World Wrestling")
        item = {"n": name, "s": s, "e": e, "v": N(x.get("venue") or ""), "u": url, "x": False, "vid": False,
                "st": "", "d": False, "fc": k, "nt": nt}
        if m:
            item["m"] = True
        elif k == "intl":
            item["gc"], item["ic"] = add_to_calendar(x.get("id") or (s + name), name, s, e, item["v"], url, ctx)
        out.append(item)
    return out


def sort_key(x):
    # 日にちが未定(○月中)の大会は、その月の最後に並べる
    return (x["e"] if x.get("m") else x["s"], 1 if x.get("m") else 0, x["n"])


def entries(data, ctx):
    slugs, S = ctx["slugs"], ctx["S"]
    # 「動画あり」は、いま見られる動画(配信前の枠・見られなくなった動画を除く)が1本以上ある大会だけ。
    # 配信前の枠しか無い大会は「配信予定」と出す。配信が始まれば(vs が live・available になれば)「動画あり」に戻る
    watch, upcoming = set(), set()
    for v in data.get("videos") or []:
        if v.get("vs") == "upcoming":
            upcoming.add(v.get("e"))
        elif v.get("vs") != "unavailable":
            watch.add(v.get("e"))
    out = []
    for ev in data["events"]:
        name = ev.get("official_name") or ev.get("name") or ""
        if i18n.en():
            # 英語版は開催回の正式名ではなく、大会名の英語を使う
            name = N(S.get(ev["series"], {}).get("name") or name)
        if ev["id"] in slugs:
            url, ext = U(f"/events/{slugs[ev['id']]}/"), False
        elif S.get(ev["series"], {}).get("n"):
            url, ext = U(f"/events/{ev['series']}/"), False
        else:
            src = next((x.get("url") for x in ev.get("sources") or [] if (x.get("url") or "").startswith("http")), "")
            url, ext = src, bool(src)
        has = bool(ev.get("n")) and ev["id"] in watch
        base = {"u": url, "x": ext, "vid": has, "st": ev.get("status") or "",
                "d": bool(ev.get("derived"))}
        if not has and ev["id"] in upcoming:
            base["up"] = True
        sessions = [x for x in ev.get("sessions") or [] if DATE_RE.match(x.get("start_date") or "")]
        if sessions:
            for i, x in enumerate(sessions, 1):
                base["k"] = f"{ev['id']}-{i}"
                label = N(x.get("label") or "")
                out.append(dict(base, n=(f"{name} {label}" if not i18n.en() else (label or name)).strip(), s=x["start_date"][:10],
                                e=(x.get("end_date") or x["start_date"])[:10], v=N(x.get("venue") or ev.get("venue") or "")))
        elif DATE_RE.match(ev.get("start") or ""):
            base["k"] = ev["id"]
            out.append(dict(base, n=name, s=ev["start"][:10], e=(ev.get("end") or ev["start"])[:10],
                            v=N(ev.get("venue") or "")))
    today = today_jst()
    for x in out:
        if x["e"] >= today and x["st"] not in ("cancelled", "postponed") and not x["d"]:
            x["gc"], x["ic"] = add_to_calendar(x["k"], x["n"], x["s"], x["e"], x["v"], x["u"], ctx)
        x.pop("k")
    out += forecast_entries(data, ctx)
    out.sort(key=sort_key)
    return out


def official_url(ev):
    """その開催回の日程の出典になっている、日本レスリング協会のページ。無ければ空"""
    for x in ev.get("sources") or []:
        host = urlsplit(x.get("url") or "").hostname or ""
        if host == OFFICIAL_HOST or host.endswith("." + OFFICIAL_HOST):
            return x["url"]
    return ""


def feed_events(evs):
    """購読のカレンダーに入れる開催回。日本レスリング協会のページに出典がある日程だけ(去年のはじめから先の回)。
    日付が推定の回(derived)・専門媒体の記事だけが出典の回・延期(新しい日が決まっていない回)は入れない。
    予想の日程(forecast_events.json)は、もともとここに来ない"""
    since = f"{int(today_jst()[:4]) - 1}-01-01"
    return sorted((x for x in evs if DATE_RE.match(x.get("start") or "") and x["start"] >= since and not x.get("derived")
                   and x.get("status") != "postponed" and official_url(x)), key=lambda x: (x["start"], x["id"]))


def feed_text(title, evs, ctx):
    """購読用の .ics の中身。中身が同じなら毎日同じ文字になるように、作った日時は書かない
    (DTSTAMP は「カレンダーに追加」と同じで、大会の初日にそろえる)"""
    S, slugs = ctx["S"], ctx["slugs"]
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Japan Wrestling Channel//Archive//" + L("JA", "EN"), "CALSCALE:GREGORIAN",
             "METHOD:PUBLISH", "X-WR-CALNAME:" + ics_text(title), "REFRESH-INTERVAL;VALUE=DURATION:P1D", "X-PUBLISHED-TTL:P1D"]
    for x in evs:
        s0, end = x["start"][:10], (x.get("end") or x["start"])[:10]
        end1 = (datetime.strptime(end, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y%m%d")
        ser = S.get(x["series"], {})
        off = x.get("status") == "cancelled"
        name = f"{N(ser.get('name') or x.get('name') or '')} {x['year']}"
        page = U(f"/events/{slugs[x['id']]}/") if x["id"] in slugs else U(f"/events/{x['series']}/") if has_series_page(ser, ctx) else U("/events/calendar/")
        lines += ["BEGIN:VEVENT", f"UID:{ics_key(x['id'])}@japanwrestlingchannel.com", f"DTSTAMP:{s0.replace('-', '')}T000000Z",
                  f"DTSTART;VALUE=DATE:{s0.replace('-', '')}", f"DTEND;VALUE=DATE:{end1}",
                  "SUMMARY:" + ics_text((L("【中止】", "[Cancelled] ") if off else "") + name),
                  "STATUS:" + ("CANCELLED" if off else "CONFIRMED"), "TRANSP:TRANSPARENT"]
        if x.get("venue"):
            lines.append("LOCATION:" + ics_text(N(x["venue"])))
        lines += ["URL:" + SITE + page,
                  "DESCRIPTION:" + ics_text(L("大会の情報と配信:", "Tournament info and streams: ") + SITE + page + "\n"
                                            + L("日程の出典(日本レスリング協会):", "Dates from the Japan Wrestling Federation: ") + official_url(x)),
                  "END:VEVENT"]
    lines.append("END:VCALENDAR")
    return "\r\n".join(ics_fold(x) for x in lines) + "\r\n"


def has_series_page(s, ctx):
    """大会(シリーズ)のページがあるか(build_pages.build() と同じ決め方)"""
    return bool(s and (s.get("n") or any(x["id"] in ctx["slugs"] for x in ctx["events_by_series"].get(s["id"], []))))


def series_feed(s, ctx):
    """その大会の購読用 .ics のアドレス(無いときは空)。中身は ctx["ics"] に入れ、build_pages.build() が書き出す。
    入れられる公式の日程が1つも無い大会・ページの無い大会・1回だけの大会(other-…)には作らない"""
    evs = feed_events(ctx["events_by_series"].get(s["id"], []))
    if not evs or s["id"].startswith("other-") or not has_series_page(s, ctx):
        return ""
    path = U(f"/events/{s['id']}/{FEED_NAME}")
    ctx.setdefault("ics", {})[path] = feed_text(N(s["name"]), evs, ctx)
    return path


def feed_buttons(path, e, what=""):
    """購読のボタン2つ。webcal:// は iPhone・Mac・Outlook のカレンダーが開く。Google はアドレスを渡すと登録の画面が出る"""
    cal = "webcal://" + urlsplit(SITE).netloc + path
    lab = f' aria-label="{e(L(what + "を{0}に登録", "Subscribe to " + what + " in {0}"))}"' if what else ""
    apps = (("webcal", cal, L("iPhone・Mac・Outlook", "Apple / Outlook"), ""),
            ("google", "https://calendar.google.com/calendar/render?cid=" + quote(cal, safe=""), L("Google カレンダー", "Google Calendar"), ' target="_blank" rel="noopener"'))
    return "".join(f'<a class="elink" href="{e(u)}"{lab.replace("{0}", e(t))}{x}>{e(t)}{" ↗" if k == "google" else ""}</a>' for k, u, t, x in apps)


def feed_note():
    return L("一度登録すると、次の大会の日程も、日本レスリング協会の発表をこのサイトに載せたあと、しばらくしてカレンダーに入ります(アプリによって1日以上かかります)。"
             "Google カレンダーの登録は、パソコンのブラウザーで押してください。",
             "Subscribe once, and future dates appear in your calendar after the Japan Wrestling Federation announces them and we list them here "
             "(this can take a day or more, depending on the app). For Google Calendar, use a computer browser.")


def series_feed_html(s, ctx, e):
    """大会ページの「この大会をカレンダーに登録」"""
    path = series_feed(s, ctx)
    if not path:
        return ""
    return (f'<details class="calsubs"><summary>{L("この大会をカレンダーに登録", "Subscribe to this tournament in your calendar")}</summary><div class="calsub-b">'
            f'<p class="elinks">{feed_buttons(path, e)}</p><p class="hint">{feed_note()}'
            + L("1回分の日程だけを入れるときは、開催予定の大会のページの「カレンダーに追加」を使ってください。",
                " To add just one edition, use the “Add to calendar” links on an upcoming edition's page.") + "</p></div></details>")


def feeds_html(data, ctx, e):
    """大会カレンダーのページの「カレンダーのアプリに登録」。まとめて1つと、大会ごと"""
    evs = feed_events(data["events"])
    if not evs:
        return ""
    path = U(FEED_ALL)
    ctx.setdefault("ics", {})[path] = feed_text(L("日本で開かれるレスリング大会(Japan Wrestling Channel)", "Wrestling tournaments in Japan (Japan Wrestling Channel)"), evs, ctx)
    rows = [(s, p) for s in data["series"] for p in [series_feed(s, ctx)] if p]
    h = (f'<details class="calsubs" id="subscribe"><summary>{L("カレンダーのアプリに登録する", "Subscribe in your calendar app")}</summary>'
         f'<p class="hint">{feed_note()}{L("入るのは、日本レスリング協会のページに日程がある大会だけです。「予想」の日程は入りません。", " Only dates published by the federation are included; projected dates are not.")}</p>'
         f'<div class="calsub"><h3>{L("日本で開かれる大会をまとめて", "All tournaments in Japan")}</h3><p class="elinks">{feed_buttons(path, e)}</p></div>')
    if rows:
        h += f'<h3 class="cals-h">{L("大会ごとに", "By tournament")}</h3><ul class="cals">'
        for s, p in rows:
            nm = N(s["name"])
            h += f'<li><a class="cals-n" href="{U("/events/" + s["id"] + "/")}">{e(nm)}</a><span class="elinks">{feed_buttons(p, e, nm)}</span></li>'
        h += "</ul>"
    return h + "</details>"


def month_url(start):
    """その日が入っている月のカレンダーのアドレス(/events/calendar/#2025-08)。日付が無いときは空(Issue #25)"""
    return U("/events/calendar/") + "#" + start[:7] if DATE_RE.match(start or "") else ""


def fmt_md(s, e, month_only=False):
    if month_only:
        return L(f"{int(s[5:7])}月中", datetime.strptime(s, "%Y-%m-%d").strftime("%b") + " (TBA)")
    a = f"{int(s[5:7])}/{int(s[8:10])}"
    if e and e != s:
        b = f"{int(e[5:7])}/{int(e[8:10])}" if e[:7] != s[:7] else f"{int(e[8:10])}"
        return f"{a}{L('〜', '–')}{b}"
    return a


# カレンダーの画面に出す文字(JavaScript に渡す)
JS_TEXT = {
    "ja": {"ym": "{y}年{m}月", "wd": ["日", "月", "火", "水", "木", "金", "土"], "more": "ほか{n}件", "cell": "{m}月{d}日 大会{n}件",
           "day": "{m}月{d}日の大会", "month": "この月の大会({n}件)", "can": "中止", "vid": "動画あり", "sch": "予定", "up": "配信予定", "held": "開催済み",
           "derived": "(配信日)", "noday": "この日の大会はありません。", "nomonth": "この月に登録されている大会はありません。", "dash": "〜",
           "gc": "＋ Google カレンダー", "ic": "＋ iPhone・Outlook など",
           "fc": "予想", "intl": "国際大会", "mo": "{m}月中",
           "live": "開催中", "soonnone": "この週の大会はありません。", "this": "今週", "next": "来週", "soonh": "今週・来週の大会"},
    "en": {"ym": "{M} {y}", "wd": ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"], "more": "+{n} more", "cell": "{M} {d}: {n} tournaments",
           "day": "Tournaments on {M} {d}", "month": "Tournaments this month ({n})", "can": "Cancelled", "vid": "Videos", "sch": "Scheduled", "up": "Stream scheduled", "held": "Held",
           "derived": " (stream dates)", "noday": "No tournaments on this day.", "nomonth": "No tournaments listed for this month.", "dash": "–",
           "gc": "+ Google Calendar", "ic": "+ Apple / Outlook",
           "fc": "Projected", "intl": "International", "mo": "{M} (TBA)",
           "live": "On now", "soonnone": "No tournaments this week.", "this": "This week", "next": "Next week", "soonh": "This week and next"},
}


def calendar_page(data, ctx, bp):
    e, SITE = bp.e, bp.SITE
    path = "/events/calendar/"
    cal_t = L("大会カレンダー", "Tournament calendar")
    crumbs = [(L("トップ", "Home"), "/"), (L("大会一覧", "Tournaments"), "/events/"), (cal_t, None)]
    items = entries(data, ctx)
    today = datetime.now(JST).strftime("%Y-%m-%d")
    soon = [x for x in items if x["e"] >= today][:40]
    desc = L("レスリング大会の開催予定と過去の大会をカレンダーで確認できます。大会を選ぶと、その大会の配信動画ページへ移動します。",
             "Upcoming and past Japanese wrestling tournaments on a calendar. Choose a tournament to open its video page.")
    ld_events = [{"@type": "SportsEvent", "name": x["n"], "startDate": x["s"], "endDate": x["e"],
                  **({"location": {"@type": "Place", "name": x["v"]}} if x["v"] else {}),
                  **({"url": SITE + x["u"]} if x["u"] and not x["x"] else {})}
                 for x in soon if not x["d"] and x["st"] != "cancelled" and not x.get("fc")][:20]
    jsonld = {"@context": "https://schema.org", "@graph": [bp.breadcrumb_ld(crumbs),
              {"@type": "CollectionPage", "name": cal_t, "url": SITE + U(path), "hasPart": ld_events}]}
    h = bp.head(f"{cal_t}{L('|', ' | ')}{bp.site_name()}", desc, path, "", jsonld, ctx["css"])
    h += '<main id="content" class="wrap page cal">' + bp.breadcrumb_html(crumbs)
    h += f'<h1>{cal_t}</h1><p class="lead">{e(desc)}</p>'
    # 今週・来週の大会(2026-12。トップの上の帯をやめた代わりに、近い大会はここで一覧にする)。assets/calendar.js が今日の日付で描き直す
    h += f'<section class="cal-soon" id="cal-soon" aria-labelledby="cal-soon-h">{soon_html(items, today, e)}</section>'
    h += feeds_html(data, ctx, e)
    h += (f'<div class="cal-bar"><button type="button" class="cal-nav" id="cal-prev" aria-label="{L("前の月", "Previous month")}">‹</button>'
          '<h2 id="cal-title" aria-live="polite"></h2>'
          f'<button type="button" class="cal-nav" id="cal-next" aria-label="{L("次の月", "Next month")}">›</button>'
          f'<button type="button" class="cal-today" id="cal-today">{L("今月", "This month")}</button></div>'
          f'<p class="cal-legend"><span class="lg vid">{L("動画あり", "Videos available")}</span><span class="lg held">{L("開催済み・動画なし", "Held / no videos")}</span>'
          f'<span class="lg sch">{L("開催予定・動画なし", "Scheduled / no videos")}</span><span class="lg can">{L("中止", "Cancelled")}</span>'
          f'<span class="lg fc">{L("予想(正式発表前)", "Projected (not yet announced)")}</span><span class="lg intl">{L("国際大会", "International")}</span></p>'
          + forecast_note(e) +
          '<div class="cal-grid" id="cal-grid" role="grid"></div>'
          f'<div class="cal-listhead"><h2 id="cal-listtitle">{L("この月の大会", "Tournaments this month")}</h2>'
          f'<button type="button" class="cal-all" id="cal-all" hidden>{L("月の大会をすべて表示", "Show the whole month")}</button></div>')
    # JavaScriptが動かない環境・検索エンジン向けに、これからの大会を最初から書いておく
    h += '<ol class="cal-list" id="cal-list">'
    for x in soon:
        h += list_item(x, e)
    if not soon:
        h += f'<li class="cal-empty">{L("登録されている予定の大会はありません。", "No upcoming tournaments are listed.")}</li>'
    h += "</ol></main>"
    # データは実行しない JSON として置き、動かす処理は assets/calendar.js から読む(Issue #18。CSP で止まらないように)
    h += '<script type="application/json" id="cal-t">' + json.dumps(JS_TEXT[i18n.LANG], ensure_ascii=False).replace("</", "<\\/") + "</script>"
    h += '<script type="application/json" id="cal-ev">' + json.dumps(items, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + "</script>"
    h += SCRIPT_TAG + bp.footer(ctx["as_of"])
    return path, h


def week_ranges(today):
    """今週と来週(カレンダーと同じく日曜はじまり)の (はじめ, おわり)"""
    d = datetime.strptime(today, "%Y-%m-%d")
    sun = d - timedelta(days=(d.weekday() + 1) % 7)
    f = lambda x: x.strftime("%Y-%m-%d")
    return [(f(sun), f(sun + timedelta(days=6))), (f(sun + timedelta(days=7)), f(sun + timedelta(days=13)))]


def soon_rows(items, today):
    """今週・来週の大会。[(見出し, はじめ, おわり, [大会…]), …]。日にち未定(○月中)・中止・もう終わった大会は出さない。
    assets/calendar.js の soon() と同じ決め方にする"""
    out = []
    for i, (a, b) in enumerate(week_ranges(today)):
        label = L("今週", "This week") if i == 0 else L("来週", "Next week")
        # 今週から続いている大会は、来週の欄にはもう一度出さない
        evs = [x for x in items if not x.get("m") and x["st"] != "cancelled" and x["e"] >= today and x["s"] <= b and x["e"] >= a
               and not (i == 1 and x["s"] < a)]
        out.append((label, a, b, evs))
    return out


def soon_html(items, today, e):
    T = JS_TEXT[i18n.LANG]
    h = f'<h2 id="cal-soon-h">{L("今週・来週の大会", "This week and next")}</h2>'
    for label, a, b, evs in soon_rows(items, today):
        h += f'<h3>{label}<small>{e(fmt_md(a, b))}</small></h3>'
        if not evs:
            h += f'<p class="cs-empty">{T["soonnone"]}</p>'
            continue
        h += '<ul class="cs-list">'
        for x in evs:
            h += soon_item(x, today, e)
        h += '</ul>'
    return h


def soon_item(x, today, e):
    T = JS_TEXT[i18n.LANG]
    live = x["s"] <= today <= x["e"]
    k = kind(x)
    badge = T["live"] if live else T["up" if k == "sch" and x.get("up") else k]
    wd = T["wd"][(datetime.strptime(x["s"], "%Y-%m-%d").weekday() + 1) % 7]
    inner = (f'<span class="cs-d"><b>{int(x["s"][5:7])}/{int(x["s"][8:10])}</b><i>{wd}</i>'
             + (f'<small>{T["dash"]}{e(fmt_md(x["e"], x["e"]))}</small>' if x["e"] != x["s"] else '') + '</span>'
             f'<span class="cs-n">{e(x["n"])}{" ↗" if x["x"] else ""}<small>{e(x["v"])}</small></span>'
             f'<span class="cs-b">{badge}</span>')
    cls = "cs " + ("live" if live else k)
    if x["u"]:
        tgt = ' target="_blank" rel="noopener"' if x["x"] else ""
        return f'<li><a class="{cls}" href="{e(x["u"])}"{tgt}>{inner}</a></li>'
    return f'<li><div class="{cls}">{inner}</div></li>'


def forecast_note(e):
    """「予想」「国際大会」の出典の説明(カレンダーの上に出す)"""
    srcs = [v for v in (load_forecast().get("sources") or {}).values() if v.get("url")]
    if not srcs:
        return ""
    links = L("、", ", ").join(
        f'<a href="{e(v["url"])}" target="_blank" rel="noopener">{e(L(v.get("site", ""), v.get("site_en") or v.get("site", "")))}{L("「", " “")}{e(L(v.get("title", ""), v.get("title_en") or v.get("title", "")))}{L("」", "”")}'
        f'{L("(", " (")}{e(v.get("published", ""))}) ↗</a>' for v in srcs)
    return ('<p class="cal-note">' +
            L(f"「予想」の大会は、{links}をもとにした予想の日程で、日本レスリング協会や各連盟の正式な発表ではありません。"
              "正式な日程が分かると、カレンダーもその日程に切り替わります。日にちが決まっていない大会は、その月の一覧の最後に「○月中」として出しています。"
              "「国際大会」は、同じ記事にある世界レスリング連合(UWW)発表の日程です。",
              f"“Projected” tournaments use dates projected in {links}; they are not official announcements by the Japan Wrestling Federation. "
              "Once official dates are known, the calendar switches to them. Tournaments without a fixed day are listed at the end of the month as “TBA”. "
              "“International” tournaments use the United World Wrestling schedule given in the same article.") + "</p>")


def kind(x):
    """札の種類。予想・国際大会 → 中止 → 動画あり → 開催済み(動画なし) → 予定。assets/calendar.js の kind() と同じ決め方にする(Issue #163)"""
    if x.get("fc"):
        return x["fc"] if x["fc"] == "intl" else "fc"
    if x["st"] == "cancelled":
        return "can"
    if x["vid"]:
        return "vid"
    return "held" if x["st"] == "held" else "sch"


def list_item(x, e):
    cls = kind(x)
    badge = JS_TEXT[i18n.LANG]["up" if cls == "sch" and x.get("up") else cls]
    name = e(x["n"])
    if x["u"]:
        tgt = ' target="_blank" rel="noopener"' if x["x"] else ""
        name = f'<a href="{e(x["u"])}"{tgt}>{name}{" ↗" if x["x"] else ""}</a>'
    note = f'<small>{JS_TEXT[i18n.LANG]["derived"]}</small>' if x["d"] else ""
    T = JS_TEXT[i18n.LANG]
    nt = f'<small class="fcn">{e(x["nt"])}</small>' if x.get("nt") else ""
    add = (f'<span class="addc"><a href="{e(x["gc"])}" target="_blank" rel="noopener">{T["gc"]}</a>'
           f'<a href="{e(x["ic"])}" download>{T["ic"]}</a></span>') if x.get("gc") else ""
    return (f'<li class="{cls}"><span class="cd">{e(fmt_md(x["s"], x["e"], x.get("m")))}{note}</span>'
            f'<span class="cn">{name}<small>{e(x["v"])}</small>{nt}{add}</span><span class="cb">{badge}</span></li>')


CAL_CSS = """
/* カレンダーの登録(購読)。大会ページと大会カレンダーで使う */
.calsub{margin:16px 0 0;padding:14px 16px;border:1px solid var(--line);border-radius:var(--card-r);background:var(--surface)}
.page .calsub h3,.page .cals-h{margin:0;font-size:15px}
.calsub .elinks{margin:10px 0 0}
.calsub-b{padding:0 14px 14px}
.calsub-b .elinks{margin:4px 0 0}
.calsub .elink,.calsub-b .elink,.cals .elink{display:inline-flex;align-items:center;min-height:44px;box-sizing:border-box}
.page .calsub-b .hint{margin:10px 0 0}
.calsubs{margin:18px 0 0;border:1px solid var(--line);border-radius:var(--card-r)}
.calsubs>summary{display:flex;align-items:center;gap:10px;min-height:48px;padding:8px 14px;box-sizing:border-box;cursor:pointer;list-style:none;font-size:14.5px;font-weight:700}
.calsubs>summary::-webkit-details-marker{display:none}
.calsubs>summary::after{content:"+";margin-left:auto;flex:none;display:grid;place-items:center;width:28px;height:28px;border:1px solid var(--line-hi);border-radius:999px;color:var(--ink2);font-size:20px;font-weight:400;line-height:1}
.calsubs[open]>summary::after{content:"−";color:var(--pink);border-color:var(--pink)}
.calsubs>.hint{margin:0 14px}
.calsubs>.calsub{margin:12px 14px 0}
.page .cals-h{margin:20px 14px 0}
.cals{list-style:none;margin:4px 0 0;padding:0 14px 8px}
.cals li{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px 16px;padding:10px 0;border-top:1px solid var(--line)}
.cals li:first-child{border-top:0}
.cals .elinks{margin:0}
.cals-n{color:var(--ink);font-size:14.5px;font-weight:700;text-decoration:none}
.cals-n:hover{color:var(--pink)}
@media(max-width:600px){.cals .elink,.calsub-b .elink{padding:6px 9px;font-size:12.5px}.cals .elinks,.calsub-b .elinks{gap:6px}}
.cal{padding-bottom:40px}
.cal-bar{display:flex;align-items:center;gap:10px;margin:14px 0 8px;flex-wrap:wrap}
.cal-bar h2{margin:0;min-width:150px;text-align:center;font-size:22px}
.cal-nav,.cal-today,.cal-all{font:inherit;color:var(--ink);background:var(--surface);border:1px solid var(--line);border-radius:999px;cursor:pointer}
.cal-nav{width:40px;height:40px;font-size:22px;line-height:1}
.cal-today,.cal-all{padding:7px 14px;font-size:13px}
.cal-nav:hover,.cal-today:hover,.cal-all:hover{border-color:var(--pink)}
.cal-legend{display:flex;gap:14px;flex-wrap:wrap;font-size:12px;color:var(--ink3);margin:0 0 10px}
.cal-legend .lg::before{content:"";display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:5px;vertical-align:0}
.lg.vid::before{background:var(--pink)}.lg.sch::before{background:#5b8def}.lg.can::before{background:#6b6a73}
.lg.held::before,.dots i.held{background:transparent;box-shadow:inset 0 0 0 2px var(--ink2)}
.cal-grid{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));border:1px solid var(--line);border-radius:12px;overflow:hidden;background:var(--line);gap:1px}
.cal-grid .cal-row{display:contents}
.cal-grid .wd{background:var(--bg2);text-align:center;font-size:12px;color:var(--ink3);padding:6px 0}
.cal-grid .wd.sun{color:#ff6a8a}.cal-grid .wd.sat{color:#7aa6ff}
.cal-grid .day{background:var(--surface);min-height:104px;padding:5px;display:flex;flex-direction:column;gap:3px;cursor:pointer;border:0;text-align:left;font:inherit;color:inherit}
.cal-grid .day.out{background:var(--bg2);opacity:.45;cursor:default}
.cal-grid .day.today{box-shadow:inset 0 0 0 2px var(--pink)}
.cal-grid .day.sel{background:var(--surface-2)}
.cal-grid .dn{font-size:13px;font-weight:700;color:var(--ink2)}
.cal-grid .day.sun .dn{color:#ff6a8a}.cal-grid .day.sat .dn{color:#7aa6ff}
.cal-grid .chip{display:block;font-size:11px;line-height:1.35;padding:2px 5px;min-height:24px;box-sizing:border-box;padding-top:4px;border-radius:5px;color:#fff;text-decoration:none;
  white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.chip.vid{background:var(--pink-fill)}.chip.sch{background:#2f4f8f}.chip.held{background:var(--surface-2);color:var(--ink);box-shadow:inset 0 0 0 1px var(--line-hi)}.chip.can{background:#3a3a42;text-decoration:line-through}
.cal-grid .cal-more{font-size:11px;color:var(--ink3)}
.cal-grid .dots{display:none;gap:3px;flex-wrap:wrap}
.cal-grid .dots i{width:7px;height:7px;border-radius:50%}
.dots i.vid{background:var(--pink)}.dots i.sch{background:#5b8def}.dots i.can{background:#6b6a73}
.cal-listhead{display:flex;align-items:center;justify-content:space-between;gap:10px;margin:26px 0 6px;flex-wrap:wrap}
.cal-listhead h2{margin:0;font-size:18px}
.cal-list{list-style:none;padding:0;margin:0;border-top:1px solid var(--line)}
.cal-list li{display:grid;grid-template-columns:88px 1fr auto;gap:12px;align-items:center;padding:11px 4px;border-bottom:1px solid var(--line)}
.cal-list .cd{font-weight:700;font-size:14px;color:var(--ink2)}
.cal-list .cd small{display:block;font-size:11px;font-weight:400;color:var(--ink3)}
.cal-list .cn{font-size:15px;line-height:1.45}
.cal-list .cn small{display:block;font-size:12px;color:var(--ink3)}
.cal-list .cn a{color:var(--ink);text-decoration:none}
.cal-list .cn a:hover{color:var(--pink)}
.cal-list .cb{font-size:11px;padding:2px 9px;border-radius:999px;white-space:nowrap}
.cal-list .vid .cb{background:var(--pink-tint);color:var(--pink)}
.cal-list .sch .cb{background:rgba(91,141,239,.16);color:#8fb0ff}
.cal-list .can .cb{background:#26262c;color:var(--ink3)}
.cal-list .held .cb{background:var(--surface-2);color:var(--ink2);box-shadow:inset 0 0 0 1px var(--line-hi)}
[data-theme="light"] .cal-grid .wd.sun,[data-theme="light"] .cal-grid .day.sun .dn{color:#c62850}
[data-theme="light"] .cal-grid .wd.sat,[data-theme="light"] .cal-grid .day.sat .dn{color:#1d5bbf}
[data-theme="light"] .cal-list .sch .cb{background:#e7effa;color:#1d4f91}[data-theme="light"] .cal-list .can .cb{background:#ececf0}
[data-theme="light"] .lg.can::before,[data-theme="light"] .dots i.can{background:#9a9aa3}[data-theme="light"] .chip.can{background:#6b6b75}
.cal-list .can .cn{text-decoration:line-through;color:var(--ink3)}
.cal-list .cal-empty{display:block;color:var(--ink3);padding:16px 4px}
.lg.fc::before,.dots i.fc{background:transparent;box-shadow:inset 0 0 0 2px #5b8def;border-radius:2px}
.lg.intl::before,.dots i.intl{background:#e0a33a}
.chip.fc{background:transparent;color:var(--ink);box-shadow:inset 0 0 0 1px #5b8def;border:1px dashed #5b8def}
.chip.intl{background:#8a5a12}
.cal-list .fc .cb{background:transparent;color:#8fb0ff;box-shadow:inset 0 0 0 1px #5b8def}
.cal-list .intl .cb{background:rgba(224,163,58,.16);color:#f0bd62}
.cal-list .cn small.fcn{color:var(--ink3);font-size:11px}
.cal-note{font-size:12px;color:var(--ink3);line-height:1.6;margin:0 0 12px}
.cal-note a{color:var(--ink2)}
[data-theme="light"] .cal-list .fc .cb{color:#1d4f91}[data-theme="light"] .cal-list .intl .cb{background:#fbefd9;color:#7a4a00}
.cal-list .addc{display:flex;flex-wrap:wrap;gap:6px;margin-top:6px}
.cal-list .addc a{font-size:12px;font-weight:700;color:var(--pink);border:1px solid var(--pink-line);border-radius:999px;padding:4px 10px;text-decoration:none}
.cal-list .addc a:hover{border-color:var(--pink)}
/* 今週・来週の大会(2026-12。トップの上の帯の代わり) */
.cal-soon{margin:18px 0 26px;padding:18px 18px 8px;border:1px solid var(--line);border-top:3px solid var(--pink-fill);border-radius:12px;background:var(--surface)}
.cal-soon h2{margin:0 0 4px;font-size:20px;font-weight:900}
.cal-soon h3{display:flex;align-items:baseline;gap:8px;margin:14px 0 6px;font-size:14px;font-weight:700;color:var(--pink)}
.cal-soon h3 small{font-size:12px;font-weight:500;color:var(--ink3)}
.cs-list{list-style:none;margin:0;padding:0}
.cs{display:grid;grid-template-columns:64px minmax(0,1fr) auto;gap:12px;align-items:center;padding:11px 2px;border-top:1px solid var(--line);color:var(--ink);text-decoration:none}
a.cs:hover .cs-n{color:var(--pink)}
.cs-d{display:flex;flex-direction:column;line-height:1.15}
.cs-d b{font-family:var(--num);font-weight:600;font-size:24px;letter-spacing:.02em}
.cs-d i{font-style:normal;font-size:11px;color:var(--ink3)}
.cs-d small{font-size:11px;color:var(--ink3)}
.cs-n{font-size:15px;font-weight:700;line-height:1.45}
.cs-n small{display:block;font-size:12px;font-weight:400;color:var(--ink3)}
.cs-b{font-size:11px;padding:2px 9px;border-radius:999px;white-space:nowrap;background:var(--surface-2);color:var(--ink2)}
.cs.vid .cs-b{background:var(--pink-tint);color:var(--pink)}
.cs.sch .cs-b{background:rgba(91,141,239,.16);color:#8fb0ff}
.cs.live .cs-b{background:var(--pink-fill);color:#fff}
.cs.fc .cs-b{background:transparent;color:#8fb0ff;box-shadow:inset 0 0 0 1px #5b8def}
.cs.intl .cs-b{background:rgba(224,163,58,.16);color:#f0bd62}
.cs-empty{margin:0;padding:10px 2px;border-top:1px solid var(--line);font-size:13px;color:var(--ink3)}
[data-theme="light"] .cs.sch .cs-b{background:#e7effa;color:#1d4f91}[data-theme="light"] .cs.intl .cs-b{background:#fbefd9;color:#7a4a00}
@media (max-width:640px){
  .cal-soon{padding:14px 12px 4px}
  .cs{grid-template-columns:54px minmax(0,1fr);gap:4px 10px}
  .cs-d{grid-row:1/3}
  .cs-b{justify-self:start}
}
@media (max-width:640px){
  .cal-grid .day{min-height:54px;align-items:center}
  .cal-grid .chip,.cal-grid .cal-more{display:none}
  .cal-grid .dots{display:flex;justify-content:center}
  .cal-list li{grid-template-columns:70px 1fr;}
  .cal-list .cb{grid-column:2;justify-self:start}
}
"""

CAL_VER = "6"
SCRIPT_TAG = f'<script src="/assets/calendar.js?v={CAL_VER}"></script>'

CAL_JS = r"""(function(){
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
"""


def write_asset(root):
    """カレンダーの JavaScript を assets/calendar.js に書き出す。中身を変えたときは CAL_VER を上げる"""
    with open(os.path.join(root, "assets", "calendar.js"), "w", encoding="utf-8") as f:
        f.write(CAL_JS)
