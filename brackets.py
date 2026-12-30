"""
特設ページ(special_page.py)の「トーナメント」の欄。階級ごとの勝ち上がり(対戦・勝者・スコア)をトーナメント表の形で出す。日本語版だけ。

データは special_data/<特設ページの名前>-results.json。_work/special/results_to_json.py で、レスリング・スピリッツの
速報の対戦結果の文字から作る(作り方はそのファイルの先頭)。天皇杯・明治杯は高校生も名前と学校名が入っている(運営者の決定
2026-12-30。選手ページへのリンクは付けない)。中学生と、ほかの大会の高校生は名前が入っていない({"minor"}。「高校生」とだけ出す)。
データの形:
  {"source": [{"url", "title"}], "updated": "2026-12-24T20:00+09:00",
   "classes": [{"style", "weight", "rounds": [{"name": "1回戦", "matches": [
       {"a": {"name", "club"} か {"minor": "h1"}, "b": 同じ, "win": "a" か "b"(まだなら無し), "score": "8-5"}]}]}]}
総当たりの階級は {"league": true} を付け、rounds は 1回戦・2回戦… の対戦(勝ち上がりの表にせず、回戦ごとに一覧で出す)。
rounds は 1回戦 → 決勝 の順。matches は組み合わせ表の上からの順。敗者復活戦・3位決定戦は、表の下に一覧で出す。
"""
import json
import os

import players as P
from i18n import U

MAIN = ("1回戦", "2回戦", "3回戦", "準々決勝", "準決勝", "決勝")
STYLES = ("フリースタイル", "グレコローマン", "女子")
WHO_MINOR = "高校生"


def load(root, key):
    path = os.path.join(root or ".", "special_data", key + "-results.json")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def key_of(x):
    """同じ選手かどうかを比べるための文字(階級の中だけで使う)"""
    return "minor:" + x["minor"] if x.get("minor") else P.same_name(x["name"])


def main_rounds(c):
    return sorted((r for r in c["rounds"] if r["name"] in MAIN), key=lambda r: MAIN.index(r["name"]))


def layout(rounds):
    """ラウンドごとの列。[(ラウンド名, [対戦 か None])]。None は試合が無い場所(不戦の選手の前)。
    後ろのラウンドの対戦の順に、その2人が勝った前のラウンドの試合を上から並べる。
    前の試合が片側にしか無いときは、列を細かく分けずに1か所にまとめる(縦に短くするため)"""
    if not rounds:
        return []
    cols = [(rounds[-1]["name"], list(rounds[-1]["matches"]))]
    for r in reversed(rounds[:-1]):
        won = {key_of(m[m["win"]]): m for m in r["matches"] if m.get("win")}
        # まだ終わっていない試合は、2人のどちらも次のラウンドに名前が無い
        feeds, used = [], set()
        for nxt in cols[-1][1]:
            pair = [won.get(key_of(nxt[s])) if nxt else None for s in "ab"]
            used.update(id(m) for m in pair if m)
            feeds.append(pair)
        rest = [m for m in r["matches"] if id(m) not in used]
        if rest:  # 次の対戦に結びつかない試合があるときは、もとの順のまま並べる
            cols.append((r["name"], list(r["matches"])))
        elif any(p[0] and p[1] for p in feeds):
            cols.append((r["name"], [m for p in feeds for m in p]))
        else:
            cols.append((r["name"], [p[0] or p[1] for p in feeds]))
    return cols[::-1]


def decided(c):
    """この階級の優勝者が決まっているか(決勝に勝者がいる。総当たりは全試合が終わり、いちばん多く勝った選手が1人)"""
    if not c.get("league"):
        rounds = main_rounds(c)
        return bool(rounds) and rounds[-1]["name"] == "決勝" and all(m.get("win") for m in rounds[-1]["matches"])
    ms = [m for r in c["rounds"] for m in r["matches"]]
    wins = {key_of(m[s]): 0 for m in ms for s in "ab"}
    for m in ms:
        if m.get("win"):
            wins[key_of(m[m["win"]])] += 1
    top = sorted(wins.values(), reverse=True)
    return len(top) > 1 and sum(top) == len(top) * (len(top) - 1) // 2 and top[0] > top[1]


def league_html(c, day, plain, listing, e):
    """総当たりの階級の1段。全部の対戦が終わっていれば、いちばん多く勝った選手(1人だけのとき)を優勝として出す"""
    wins = {}
    for r in c["rounds"]:
        for m in r["matches"]:
            for s in "ab":
                x = wins.setdefault(key_of(m[s]), [0, m[s]])
                x[0] += m.get("win") == s
    top = sorted(wins.values(), key=lambda x: -x[0])
    done = sum(x[0] for x in top) == len(top) * (len(top) - 1) // 2
    if done and top[0][0] > top[1][0]:
        state, names = "優勝", e(plain(top[0][1]))
    else:
        # まだの試合があれば、決勝と同じように最後の回戦の1試合目の組み合わせを出す(データには優勝がかかる試合を先に書く)
        last = c["rounds"][-1]
        yet = next((m for m in last["matches"] if not m.get("win")), None)
        when = f" {int(day[5:7])}月{int(day[8:])}日" if day and yet else ""
        state = f'総当たり {last["name"]}{when}'
        names = f'{e(plain(yet["a"]))} <i>対</i> {e(plain(yet["b"]))}' if yet else ""
    return (f'<details class="trn"><summary><b class="num">{e(c["weight"][:-2])}<small>kg</small></b>'
            f'<span class="trn-sum"><em>{e(state)}</em><strong>{names}</strong></span></summary>'
            f'<div class="trn-lg">{listing(c["rounds"])}</div></details>')


def section(key, ctx, bp, final_days):
    """特設ページの「トーナメント」の欄。データが無ければ ""。final_days = {(スタイル, 階級): 決勝の日 YYYY-MM-DD}"""
    import search_index
    data = load(ctx.get("root"), key)
    if not data or not data.get("classes"):
        return ""
    e = bp.e
    ids = {}
    for p in ctx.get("players", []):
        for k in p["keys"]:
            ids.setdefault(P.same_name(k), set()).add(p["id"])

    def who(x, link=True):
        if x.get("minor"):
            return f'<span class="trn-n trn-min">{WHO_MINOR}</span>'
        # 高校生は、同じ名前の大人の選手ページへ誤ってつながないように、リンクしない
        hit = set() if search_index.is_school(x.get("club")) else ids.get(P.same_name(x["name"]), set())
        nm = e(x["name"])
        if link and len(hit) == 1:
            nm = f'<a href="{U("/players/" + next(iter(hit)) + "/")}">{nm}</a>'
        return f'<span class="trn-n">{nm}</span>' + (f'<small>{e(x["club"])}</small>' if x.get("club") else "")

    def match(m):
        rows = ""
        for s in "ab":
            w = m.get("win")
            cls = "trn-w" if w == s else "trn-l" if w else ""
            rows += (f'<span class="trn-p {cls}">{who(m[s])}'
                     + ('<b class="trn-v">○<span class="sr">勝ち</span></b>' if w == s else "") + "</span>")
        return rows + (f'<span class="trn-s">{e(m["score"])}</span>' if m.get("score") else
                       "" if m.get("win") else '<span class="trn-s trn-yet">結果はまだ</span>')

    def listing(rounds):
        """回戦ごとの対戦の一覧(3位決定戦・敗者復活戦・総当たりの階級)"""
        return "".join(f'<p class="trn-r">{e(r["name"])}</p><ul class="trn-more">'
                       + "".join(f'<li class="trn-m"><div>{match(m)}</div></li>' for m in r["matches"]) + "</ul>" for r in rounds)

    def plain(x):
        return WHO_MINOR if x.get("minor") else x["name"]

    hidden = any(m[s].get("minor") for c in data["classes"] for r in c["rounds"] for m in r["matches"] for s in "ab")
    body = ""
    n = 0
    for st in STYLES:
        cs = [c for c in data["classes"] if c["style"] == st]
        if not cs:
            continue
        body += f'<h3 class="sp-st">{e(st)}</h3>'
        for c in sorted(cs, key=lambda c: P.weight_key(c["weight"])):
            n += 1
            if c.get("league"):
                body += league_html(c, final_days.get((st, c["weight"])), plain, listing, e)
                continue
            rounds = main_rounds(c)
            last = rounds[-1]
            fin = last["matches"][0] if last["name"] == "決勝" else None
            day = final_days.get((st, c["weight"]))
            when = f"{int(day[5:7])}月{int(day[8:])}日" if day else ""
            if fin and fin.get("win"):
                state, names = "優勝", e(plain(fin[fin["win"]]))
            elif fin:
                state, names = f"決勝 {when}".strip(), f'{e(plain(fin["a"]))} <i>対</i> {e(plain(fin["b"]))}'
            else:
                state, names = f'{last["name"]}まで', f"決勝は{when}" if when else ""
            cols = "".join(
                f'<li class="trn-col"><p class="trn-r">{e(name)}</p><ol>'
                + "".join(f'<li class="trn-m">{"<div>" + match(m) + "</div>"}</li>' if m else '<li class="trn-m trn-0" aria-hidden="true"></li>' for m in ms)
                + "</ol></li>" for name, ms in layout(rounds))
            more = listing([r for r in c["rounds"] if r["name"] not in MAIN])
            body += (f'<details class="trn"><summary><b class="num">{e(c["weight"][:-2])}<small>kg</small></b>'
                     f'<span class="trn-sum"><em>{e(state)}</em><strong>{names}</strong></span></summary>'
                     f'<div class="trn-scroll" tabindex="0" role="region" aria-label="{e(st)} {e(c["weight"])}のトーナメント表"><ol class="trn-cols">{cols}</ol></div>{more}</details>')
    u = data.get("updated", "")
    upd = f"{int(u[5:7])}月{int(u[8:10])}日{int(u[11:13])}時{u[14:16]}分" if len(u) >= 16 else ""
    srcs = "・".join(f'<a href="{e(s["url"])}" target="_blank" rel="noopener">{e(s["title"])} ↗</a>' for s in data.get("source", []))
    return ('<section class="sp-sec" id="sp-bracket" aria-labelledby="sp-bracket-h"><h2 id="sp-bracket-h">トーナメント '
            f'<small>{n}階級</small></h2><p class="hint trn-lead">階級を押すと、1回戦からの勝ち上がりが開きます。表は横に動かせます。</p>'
            + body +
            f'<p class="hint">{(upd + "に作った速報です。") if upd else ""}出典:{srcs}。'
            "「VSU」はテクニカルスペリオリティー(フリーと女子は10点差、グレコは8点差がついた時点での勝ち)です。"
            + ("「高校生」とある選手は名前を載せていません。" if hidden else "") +
            "正式な結果は日本レスリング協会の発表を見てください。</p></section>")


CSS = """
/* トーナメント:階級ごとに開く。中は横に動かせる表(brackets.py) */
.trn{border-top:1px solid var(--line)}
.sp-st+.trn{border-top:0}
.trn summary{display:flex;align-items:center;gap:18px;padding:16px 34px 16px 0;cursor:pointer;list-style:none;position:relative}
.trn summary::-webkit-details-marker{display:none}
.trn summary::after{content:"";position:absolute;right:8px;top:50%;width:9px;height:9px;margin-top:-7px;border:solid var(--sp-gold);border-width:0 2px 2px 0;transform:rotate(45deg)}
.trn[open] summary::after{margin-top:-2px;transform:rotate(-135deg)}
.trn summary b{flex:none;min-width:88px;font-size:46px;line-height:1;color:var(--sp-gold)}
.trn summary b small{margin-left:2px;font-size:15px}
.trn-sum em{display:block;font-style:normal;font-size:12px;font-weight:700;color:var(--ink3)}
.trn-sum strong{font-size:17px;font-weight:900;line-height:1.5}
.trn-sum i{margin:0 .2em;font-style:normal;font-size:12px;font-weight:400;color:var(--ink3)}
.trn-scroll{overflow-x:auto;padding:4px 0 24px;overscroll-behavior-x:contain}
.trn-cols{display:flex;width:max-content;min-width:100%;margin:0;padding:0;list-style:none}
.trn-col{display:flex;flex-direction:column;flex:1 0 196px;max-width:260px}
.trn-r{margin:0 0 8px;font-size:12px;font-weight:700;color:var(--sp-gold)}
.trn-col ol{display:flex;flex-direction:column;flex:1;margin:0;padding:0;list-style:none}
.trn-m{position:relative;display:flex;flex:1 0 auto;flex-direction:column;justify-content:center;padding:6px 22px 6px 0}
.trn-0{flex:1 1 0;padding:0}
.trn-m>div{padding:7px 10px;border-top:2px solid var(--line-hi);background:var(--surface)}
/* 次の試合への線 */
.trn-col:not(:last-child) .trn-m:not(.trn-0)::after{content:"";position:absolute;right:0;top:50%;width:22px;border-top:2px solid var(--line-hi)}
.trn-p{display:flex;align-items:baseline;gap:6px;font-size:14px;line-height:1.6;color:var(--ink)}
.trn-p .trn-n{flex:none;font-weight:700}
.trn .trn-p a{color:inherit;text-decoration:underline;text-decoration-color:var(--line-hi);text-underline-offset:3px}
.trn-p small{overflow:hidden;font-size:11px;color:var(--ink3);text-overflow:ellipsis;white-space:nowrap}
.trn-v{margin-left:auto;font-size:12px;color:var(--sp-gold)}
.trn-l{color:var(--ink3)}
.trn-l .trn-n{font-weight:400}
.trn-w .trn-n{color:var(--sp-gold-hi)}
.trn-min{font-size:13px}
.trn-s{display:block;margin-top:2px;font-size:12px;color:var(--ink2)}
.trn-yet{color:var(--ink3)}
.trn-more{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:0 12px;margin:0 0 20px;padding:0;list-style:none}
.trn-more .trn-m{padding-right:0}
.trn-lg{padding-top:4px}
@media (max-width:640px){.trn summary{gap:12px}.trn summary b{min-width:72px;font-size:38px}.trn-sum strong{font-size:15.5px}}
"""
