"""
動画の題名から「スタイル・階級・どの試合か」を読み取り、大会の結果や選手の成績と結びつける(#364)。

- read(v)      … 題名を読む(どのページでも同じ読み方)。分からないところは空にする
- label(v)     … 動画の行の頭に出す「フリー 57kg・決勝」
- link(…)      … 開催回が確定している動画を、大会の結果の行・選手の成績と結びつける
- link_uww(…)  … 国際大会(UWW)の動画を、選手の国際大会の成績と結びつける
- 決まり:まちがってつなぐより、つながないほうがよい。
  - 開催回・スタイル・階級がそろったときだけつなぐ。開催回が「確認待ち」の動画は使わない
  - 題名に勝った人と負けた人の名前があるときは、結果の1位・2位と合うかも確かめ、合わなければつながない
  - 団体戦・リーグ戦の「決勝」は、その階級の優勝を決める試合ではないので、つながない
  - つなぐ相手は「公開=はい・未成年=いいえ」の選手だけ。題名から読んだ名前をページに出すことはしない
"""
import re
import unicodedata
from collections import defaultdict

from i18n import L

FS, GR, WW = "フリースタイル", "グレコローマン", "女子"
STYLE_SHORT = {FS: ("フリー", "Freestyle"), GR: ("グレコ", "Greco-Roman"), WW: ("女子", "Women")}
STYLE_ORDER = [FS, GR, WW, ""]
# 部(同じ階級が年代ごとにある大会を見分ける)
DIVISIONS = [("シニア", "Senior"), ("ジュニア", "Junior"), ("カデット", "Cadet"), ("成年", "Senior"), ("少年", "Junior"),
             ("高校", "High school"), ("中学", "Junior high")]
DIV_EN = dict(DIVISIONS)
ROUNDS = {"final": ("決勝", "Final"), "third": ("3位決定戦", "Bronze medal match"), "playoff": ("プレーオフ", "Playoff"),
          "semi": ("準決勝", "Semifinal"), "quarter": ("準々決勝", "Quarterfinal"), "win_interview": ("優勝インタビュー", "Champion interview"),
          "interview": ("インタビュー", "Interview")}
ROUND_ORDER = list(ROUNDS)
SURE = {"matched", "manual", "livedate", "derived"}   # 開催回が決まっている動画(「確認待ち」の candidate などは使わない)

# 「F57kg級」「GR72kg級」「57g級(kg の打ちまちがい)」「G80級」。CODE_RE は「FS57」「W 76」のように kg も級も無いもの
WEIGHT_RE = re.compile(r"(?<![A-Za-z0-9])(FS|GR|WW|F|G|W)?\s*(\d{2,3})\s*(kg|g(?=級)|キロ|級)", re.I)
CODE_RE = re.compile(r"(?<![A-Za-z0-9])(FS|GR|WW|F|G|W)\s*(\d{2,3})(?!\s*(?:kg|\d|年|回|月|日|歳|人|分))", re.I)
CODE_STYLE = {"F": FS, "FS": FS, "G": GR, "GR": GR, "W": WW, "WW": WW}
TEAM_RE = re.compile(r"対抗戦|団体|リーグ戦")
TEAM_OK_RE = re.compile(r"個人対抗(?:対抗)?戦")   # 「個人対抗戦」(インターハイ)は個人の試合
WIN_MARK, LOSE_MARK = "○〇◯⚪", "●⚫"
BOUT_RE = re.compile(rf"([^{WIN_MARK}{LOSE_MARK}]+)[{WIN_MARK}]\ufe0e?\s*(?:\[[^\]]*\]|[-ー−]+)?\s*[{LOSE_MARK}]\ufe0e?\s*([^{WIN_MARK}{LOSE_MARK}]+)")
VARIANTS = str.maketrans("髙德﨑嵜𠮷濵濱邊邉齋齊斎冨國澤廣眞", "高徳崎崎吉浜浜辺辺斉斉斉富国沢広真")


def norm(s):
    return unicodedata.normalize("NFKC", s or "")


def flat(s):
    return re.sub(r"[\s・]+", "", norm(s)).translate(VARIANTS)


def _style(t, code):
    """題名に書いてあるスタイル。2つ以上のスタイルが読めるとき・書いていないときは空"""
    if code:
        return CODE_STYLE[code.upper()]
    body = t.replace("女子フリー", "女子")
    found = {st for st, rx in ((GR, "グレコ"), (FS, "フリー"), (WW, "女子|クイーンズ")) if re.search(rx, body)}
    return found.pop() if len(found) == 1 else ""


def read(v):
    """動画の題名を読む。{"style", "div", "weight", "round", "team", "rookie", "win", "lose"}(分からないものは空)"""
    if "_title" in v:
        return v["_title"]
    t = norm(v.get("t"))
    ws = {((m.group(1) or "").upper(), int(m.group(2))) for m in WEIGHT_RE.finditer(t)} or {(m.group(1).upper(), int(m.group(2))) for m in CODE_RE.finditer(t)}
    ws = {(c, w) for c, w in ws if 20 <= w <= 135}
    # 階級が2つ以上書いてある題名(まとめの動画など)は、どちらか決められないので読まない
    code, weight = next(iter(ws)) if len(ws) == 1 else ("", 0)
    # サイトがもう持っているスタイル(st)が1つならそれを使う。題名の打ちまちがいは overrides.json の "styles" で直せる
    st = v.get("st") or []
    style = {"フリー": FS, "グレコ": GR, "女子": WW}.get(st[0], "") if len(st) == 1 else _style(t, code)
    div = next((d for d, _ in DIVISIONS if re.search(rf"[【(]\s*{d}(?!生|校)|{d}\s*(?=\d|フリー|グレコ|[FGW]\d)", t)), "")
    if v.get("k") == "interview" or "インタビュ" in t:
        rnd = "win_interview" if re.search(r"優勝者?インタビュ", t) else "interview"
    elif "プレーオフ" in t:
        rnd = "playoff"
    elif "準々決勝" in t:
        rnd = "quarter"
    elif "準決勝" in t:
        rnd = "semi"
    elif re.search(r"[3三]位決定戦", t):
        rnd = "third"
    elif "決勝" in t:
        rnd = "final"
    else:
        # 「1回戦」「2回戦」は、そのまま r1・r2 とする
        m = re.search(r"([1-9])回戦", t)
        rnd = f"r{m.group(1)}" if m else ""
    b = BOUT_RE.search(t)
    v["_title"] = {"style": style, "div": div, "weight": f"{weight}kg" if weight else "", "round": rnd,
                   "team": bool(TEAM_RE.search(TEAM_OK_RE.sub("", t))), "rookie": bool(re.search(r"新人(戦|選手権)", t)),
                   "men": "男子" in t and not style,
                   "win": flat(b.group(1)) if b else "", "lose": flat(b.group(2)) if b else ""}
    return v["_title"]


def sortable(v):
    """階級と、決勝・インタビューなどの区別が両方読めた動画か(団体戦の中の1試合は除く)"""
    r = read(v)
    return bool(r["weight"] and r["round"] in ROUNDS and not r["team"])


def round_label(rnd):
    """「決勝」「2回戦」など。どの試合か分からないときは「動画」"""
    if rnd in ROUNDS:
        return L(*ROUNDS[rnd])
    return L(f"{rnd[1:]}回戦", f"Round {rnd[1:]}") if rnd else L("動画", "Video")


def round_order(rnd):
    return ROUND_ORDER.index(rnd) if rnd in ROUNDS else 20 - int(rnd[1:]) if rnd else 99


def group_label(r):
    """「フリー」「少年 グレコ」「高校」など。スタイルが書いていない「男子57kg級」は「男子」"""
    style = L(*STYLE_SHORT[r["style"]]) if r["style"] else L("男子", "Men") if r["men"] else ""
    return " ".join(x for x in (L(r["div"], DIV_EN.get(r["div"], "")), style) if x)


def label(v):
    """動画の行の頭に出す「フリー 57kg・決勝」。階級か、どの試合かが分からない動画は空"""
    if not sortable(v):
        return ""
    r = read(v)
    return f'{group_label(r)} {r["weight"]}'.strip() + L("・", " · ") + round_label(r["round"])


def sort_key(v):
    """部 → スタイル → 決勝・3位決定戦・… → 階級の軽い順"""
    r = read(v)
    divs = [d for d, _ in DIVISIONS]
    return (divs.index(r["div"]) if r["div"] else -1, STYLE_ORDER.index(r["style"]), ROUND_ORDER.index(r["round"]), int(r["weight"][:-2]), v.get("p") or "")


def chips(vids, about, bp):
    """結果の行・年表の行に付ける動画のボタン「▶ 決勝」「▶ インタビュー」。vids は [(動画のID, どの試合か)]。
    about(大会名・年・階級など)は画面には出さず、読み上げと、サイトの中のプレーヤーの題(assets/player.js は .tt の文字を題にする)に使う"""
    out, seen = "", defaultdict(int)
    for vid, rnd in vids:
        name = round_label(rnd)
        seen[name] += 1
        if seen[name] > 1:
            name += f" {seen[name]}"
        out += (f'<a class="vgo" href="{bp.e(bp.yt(vid))}" target="_blank" rel="noopener"><span class="vgo-i" aria-hidden="true">▶</span>'
                f'<span class="tt"><span class="vgo-x">{bp.e(about)} </span>{bp.e(name)}</span></a>')
    return f'<span class="vgos">{out}</span>' if out else ""


INDEX_MIN = 6   # 「階級から探す」を出す、階級の分かる動画の数(これより少ない回は、下の一覧を見るほうが早い)


def class_index(vids, about, bp):
    """開催回ページの「階級から探す」。部・スタイル・決勝などの区別ごとに、階級のボタンを軽い順に並べる(名前は出さない)。
    試合の動画がある回は試合だけ(インタビューは優勝者の表のボタンと、下の「インタビュー」の欄から行ける。長くなりすぎないように)"""
    vids = sorted((v for v in vids if v.get("vs") not in ("upcoming", "unavailable") and sortable(v)), key=sort_key)
    vids = [v for v in vids if "interview" not in read(v)["round"]] or vids
    if len(vids) < INDEX_MIN:
        return ""
    groups = defaultdict(list)
    for v in vids:
        r = read(v)
        groups[f'{group_label(r)} {round_label(r["round"])}'.strip()].append((r["weight"], v))
    rows = ""
    for name, lst in groups.items():
        links, seen = "", defaultdict(int)
        for w, v in lst:
            seen[w] += 1
            more = f'<small>({seen[w]})</small>' if seen[w] > 1 else ""
            links += (f'<a href="{bp.e(bp.yt(v["id"]))}" target="_blank" rel="noopener"><span class="tt"><span class="vgo-x">{bp.e(about)} {bp.e(name)} </span>'
                      f'{bp.e(w[:-2])}<span class="vgo-x">kg</span>{more}</span></a>')
        rows += f"<div><dt>{bp.e(name)}</dt><dd>{links}</dd></div>"
    return (f'<section class="cidx" aria-labelledby="cidx-h"><h3 id="cidx-h">{L("階級から探す", "Find by weight class")}'
            f'<small>{L("数字は kg。押すとその場で再生", "in kg, plays right here")}</small></h3><dl>{rows}</dl></section>')


def base_style(s):
    return (s or "").replace("新人戦", "").strip()


def _named(keys, side):
    """題名の勝った側・負けた側の文字に、その選手の名前があるか"""
    return any(flat(k) in side for k in keys)


def _add(table, key, v):
    if all(x["id"] != v["id"] for x in table[key]):
        table[key].append(v)


def link(players, videos, exclude=frozenset()):
    """結果・成績と動画を結びつける。返すもの:(by_class, by_player, report)
      by_class[(開催回ID, 成績表のスタイル, 階級)] = [動画]           … 開催回ページの優勝者の行に出す
      by_player[(選手ID, 開催回ID, 成績表のスタイル, 階級)] = [動画]  … 選手ページの年表に出す
    exclude は外す (選手ID, 動画ID)。まちがったつなぎを見つけたら player_video_exclude.csv に1行足せば、ここでも外れる"""
    rows = defaultdict(list)          # (開催回, スタイル, 階級) → [(選手, 成績)]
    mine = defaultdict(list)          # (選手, 開催回) → [(スタイル, 階級, 成績)]
    vid_players = defaultdict(list)   # 題名に名前がある選手(players.attach_videos で結びついたもの)
    for p in players:
        for r in p["results"]:
            if r.get("開催回ID"):
                row = (r.get("スタイル", ""), r.get("階級", ""), (r.get("成績") or "").strip())
                rows[(r["開催回ID"], *row[:2])].append((p, row[2]))
                mine[(p["id"], r["開催回ID"])].append(row)
        for v in p["videos"]:
            vid_players[v["id"]].append(p)
    by_class, by_player = defaultdict(list), defaultdict(list)
    mismatch = []

    for v in videos:
        eid = v.get("e")
        if not eid or v.get("l") not in SURE or v.get("vs") in ("upcoming", "unavailable"):
            continue
        r = read(v)
        # オリンピックのインタビューは大会の前に撮ったもの(抱負など)なので、結果の横には出さない
        if r["team"] or v.get("s") == "x-olympics":
            continue
        # 1) 階級で:決勝は1位と2位の人、優勝インタビューは1位の人。部(高校・少年など)が書いてある題名は、成績表に部が無いので使わない
        if r["weight"] and r["style"] and not r["div"] and r["round"] in ("final", "win_interview"):
            key = (eid, ("新人戦 " if r["rookie"] else "") + r["style"], r["weight"])
            first = [p for p, pl in rows.get(key, []) if pl == "1位"]
            second = [p for p, pl in rows.get(key, []) if pl == "2位"]
            if len(first) <= 1 and len(second) <= 1:
                if ((r["win"] and first and not _named(first[0]["keys"], r["win"]))
                        or (r["lose"] and second and not _named(second[0]["keys"], r["lose"]))):
                    mismatch.append(f'{v["id"]} {norm(v["t"])}'.replace("\n", " "))
                    continue
                first = [p for p in first if (p["id"], v["id"]) not in exclude]
                second = [p for p in second if (p["id"], v["id"]) not in exclude]
                if first:
                    _add(by_class, key, v)
                    _add(by_player, (first[0]["id"], *key), v)
                if second and r["round"] == "final":
                    _add(by_player, (second[0]["id"], *key), v)
        # 2) 名前で:題名に名前がある選手が、その開催回の成績を1つだけ持つとき。階級・スタイルが読めるなら、それも合うときだけ
        for p in vid_players[v["id"]]:
            own = [x for x in mine.get((p["id"], eid), [])
                   if (not r["weight"] or x[1] == r["weight"]) and (not r["style"] or base_style(x[0]) == r["style"])
                   and r["rookie"] == x[0].startswith("新人戦")]
            if len(own) != 1:
                continue
            st, w, place = own[0]
            if r["round"] in ("win_interview", "interview"):
                # 決勝の相手として名前が出ているだけのインタビューは、その人のものにしない
                if (r["lose"] and _named(p["keys"], r["lose"])) or (r["round"] == "win_interview" and place != "1位"):
                    continue
            elif r["round"] == "final" and place not in ("1位", "2位"):
                continue
            elif r["round"] == "third" and place not in ("3位", "4位", "5位"):   # 負けた人は4位か5位(大会による)
                continue
            _add(by_player, (p["id"], eid, st, w), v)
            if place == "1位" and sum(pl == "1位" for _, pl in rows[(eid, st, w)]) == 1:
                _add(by_class, (eid, st, w), v)
    for lst in (*by_class.values(), *by_player.values()):
        lst.sort(key=lambda v: (round_order(read(v)["round"]), v.get("p") or ""))
    return dict(by_class), dict(by_player), {"class_rows": len(by_class), "player_rows": len(by_player), "name_mismatch": mismatch}


# 国際大会(UWW)の動画の題名。「1/2 WW - 53 kg: …」「Gold Medal | FS 57Kg」「… - Final // World Championships 2022 // 65kg」
UWW_WEIGHT_RE = re.compile(r"\b(?:(FS|GR|WW|FW)\s*-?\s*)?(\d{2,3})\s*kg\b", re.I)
UWW_STYLE_RE = re.compile(r"\b(FS|GR|WW|FW)\b")
UWW_STYLE = {"FS": FS, "GR": GR, "WW": WW, "FW": WW}
UWW_ROUNDS = [("quarter", r"\b1/4\b|quarter\s*-?final"), ("semi", r"\b1/2\b|semi\s*-?final"), ("", r"\b1/\d+\b|eighth|\bqual|repechage|\bround\b"),
              ("third", r"\bbronze\b"), ("final", r"\bgold\b|\bfina[lł]\b")]
# 「A (JPN) vs. B (KOR)」の形の題名だけを使う(「決勝へ進んだ」のような話題の動画を、決勝の試合とまちがえないように)
UWW_BOUT_RE = re.compile(r"\([A-Z]{3}\)\s*vs?\b.*\([A-Z]{3}\)")
UWW_PLACES = {"final": ("1位", "2位"), "third": ("3位", "5位"), "semi": ("1位", "2位", "3位", "5位")}
# 選手の成績の大会名(player_results.csv)→ 動画の大会・年代(uww_videos.csv)
UWW_EVENTS = {"世界選手権": ("世界選手権", "senior"), "U23世界選手権": ("世界選手権", "u23"),
              "アジア選手権": ("アジア選手権", "senior"), "アジア大会": ("アジア大会", "senior")}


def read_uww(title):
    """UWW の試合の題名から (スタイル, 階級, どの試合か)。分からないものは空"""
    t = norm(title)
    ws = {m.group(2) for m in UWW_WEIGHT_RE.finditer(t)}
    st = {UWW_STYLE[x] for x in UWW_STYLE_RE.findall(t)}
    rnd = next((k for k, rx in UWW_ROUNDS if re.search(rx, t, re.I)), "")
    return st.pop() if len(st) == 1 else "", f"{ws.pop()}kg" if len(ws) == 1 else "", rnd


def link_uww(players, uww_by_player, exclude=frozenset()):
    """by_player[(選手ID, 大会名, 開催年, スタイル, 階級)] = [(動画, どの試合か)]。大会・年・年代・階級・成績が合う「試合」だけ"""
    out = defaultdict(list)
    for p in players:
        vids = [v for v in uww_by_player.get(p["id"], []) if v["k"] == "試合" and (p["id"], v["id"]) not in exclude]
        rows = [r for r in p["results"] if r.get("大会名") in UWW_EVENTS]
        if not vids or not rows:
            continue
        for v in vids:
            st, w, rnd = read_uww(v["t"])
            if not rnd or not w or not UWW_BOUT_RE.search(v["t"]):
                continue
            own = [r for r in rows if UWW_EVENTS[r["大会名"]] == (v["ev"], v["c"]) and r.get("開催年") == v["y"] and r.get("階級") == w
                   and (not st or r.get("スタイル") == st)]
            if len(own) != 1 or (rnd in UWW_PLACES and (own[0].get("成績") or "").strip() not in UWW_PLACES[rnd]):
                continue
            r = own[0]
            key = (p["id"], r["大会名"], r["開催年"], r.get("スタイル", ""), w)
            # 同じ試合の動画が2本あるとき(公開し直したもの)は、先に公開した1本だけ
            if all(x[1] != rnd for x in out[key]) or rnd == "third":
                out[key].append((v, rnd))
    for lst in out.values():
        lst.sort(key=lambda x: (ROUND_ORDER.index(x[1]), x[0]["p"]))
    return dict(out)
