"""
特設ページの「トーナメント」(brackets.py)のデータを、レスリング・スピリッツの速報の文字から作る。

  1. 速報のページ(《速報》2026年天皇杯全日本選手権・第N日)の対戦結果の文字を、そのままテキストファイルに写す。
     例:  男子フリースタイル
          【61kg級】
          ▼1回戦
          戸邉昇輝（中大）○［8-5］●藤田想士（育英大）
          ▼2回戦
          藤田颯（桑名クラブ）川合相希（近大）        ← まだ終わっていない試合
  2. python3 _work/special/results_to_json.py tenno-cup-2026 結果.txt --url 速報のURL --title 出典の名前 --updated 2026-12-24T20:00+09:00
  3. 出てきた注意(人数が合わない・勝った人が次の試合にいない・出場選手の一覧に無い名前)を、組み合わせ表の PDF と見くらべて直す。

special_data/<名前>-results.json の、テキストにある階級だけを入れ替える(ほかの日の階級は残る)。
前の日の階級に、決勝・3位決定戦・敗者復活戦だけを足すときは --add を付ける(テキストには足す回戦だけを書く。同じ名前の回戦は入れ替わる)。
総当たりの階級は、階級の行に「リーグ戦」と書く(例:【68kg級】＝4選手エントリー（リーグ戦）)。
天皇杯・明治杯は、高校生も名前と学校名を書き出す(運営者の決定 2026-12-30)。中学生と、ほかの大会の高校生は、名前も学校名も書き出さない
(階級の中だけの番号にする)。テキストのほうは PR に入れない。
--add のテキストでは、番号で入っている選手を JSON にある番号のまま「h1（高）」と書く(名前を書かなくてよい)。
"""
import argparse
import json
import os
import re
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import brackets  # noqa: E402
import players as P  # noqa: E402
import search_index  # noqa: E402

STYLE = {"男子フリースタイル": "フリースタイル", "男子グレコローマン": "グレコローマン", "女子": "女子"}
# 所属が高校・中学(「宮崎工高教」のような先生と、「日体大」のような大学は除く)
SCHOOL = re.compile(r"(高|高校|中|中学|中学校|高等学校|高専)$")
NAME = r"([^（()）○●［］]+?)\s*（([^）]*)）"
DONE = re.compile(rf"^{NAME}\s*○\s*［(.*?)］\s*●\s*{NAME}$")
YET = re.compile(rf"^{NAME}\s*(?:[-−ー－]\s*)?{NAME}$")


def score(s):
    """「VSU、2:13=10-0」→「VSU 10-0(2分13秒)」、「フォール、3:46=7-0」→「フォール(3分46秒)」、「不戦勝＝VFO」→「不戦勝」"""
    s = s.replace("＝", "=").replace("，", "、").strip()
    if "不戦" in s:
        return "不戦勝"
    m = re.match(r"^(.+?)、\s*(\d+):(\d+)\s*=\s*(\d+-\d+)$", s)
    if m:
        kind, mi, se, pt = m.group(1), int(m.group(2)), int(m.group(3)), m.group(4)
        mi, se = mi + se // 60, se % 60  # 「3:60」のような書き方は 4分0秒
        t = f"{mi}分{se:02d}秒"
        return f"フォール({t})" if kind == "フォール" else f"{kind} {pt}({t})"
    return s


def parse(text, warn, open_hs=False):
    out, style, c, rnd = [], None, None, None
    for ln in text.splitlines():
        ln = ln.strip().lstrip("\u3000").strip()
        if not ln or ln.startswith("－") or ln.startswith("#"):
            continue
        head = re.sub(r"[\s\u3000#]", "", ln)
        if head in STYLE:
            style = STYLE[head]
            continue
        m = re.match(r"^【(\d+)kg級】(?:＝(\d+)選手)?", ln)
        if m:
            c = {"style": style, "weight": m.group(1) + "kg", "entries": int(m.group(2) or 0), "rounds": [], "minors": {}}
            if "リーグ戦" in ln:
                c["league"] = True
            out.append(c)
            rnd = None
            continue
        if ln[0] in "▼▲":
            rnd = {"name": ln[1:].strip(), "matches": []}
            c["rounds"].append(rnd)
            continue
        m = DONE.match(ln) or YET.match(ln)
        if not m:
            warn.append(f"読めない行: {ln}")
            continue
        g = m.groups()
        done = len(g) == 5

        def person(name, club):
            name, club = name.strip(), club.strip()
            if re.fullmatch(r"h\d+", name):  # JSON にある高校生の番号
                return {"minor": name}
            if open_hs and search_index.HIGH_SCHOOL_RE.search(club):
                return {"name": name, "club": re.sub(r"(^|／)[^・／]+・", r"\1", club)}  # 「東京・〇〇高」→「〇〇高」
            if SCHOOL.search(club):
                k = c["minors"].setdefault(P.same_name(name), f"h{len(c['minors']) + 1}")
                return {"minor": k}
            return {"name": name, "club": club}
        x = {"a": person(g[0], g[1]), "b": person(g[3], g[4]) if done else person(g[2], g[3])}
        if done:
            x.update(win="a", score=score(g[2]))
        rnd["matches"].append(x)
    return out


def official_names(c):
    """速報の「3回戦」を、協会の組み合わせ表と同じ「準々決勝」にそろえる(決勝・準決勝の前で、4試合ある回戦)"""
    for r in c["rounds"]:
        if r["name"] in ("2回戦", "3回戦", "4回戦") and len(r["matches"]) == 4:
            r["name"] = "準々決勝"


def check(c, entrants, warn):
    t = f'{c["style"]} {c["weight"]}'
    rounds = brackets.main_rounds(c)
    seen = {}
    alive = set()
    for i, r in enumerate(rounds):
        keys = [brackets.key_of(m[s]) for m in r["matches"] for s in "ab"]
        for k, n in Counter(keys).items():
            if n > 1:
                warn.append(f'{t} {r["name"]}: {k} が{n}回出ている')
        for k in keys:
            if k in seen and k not in alive:
                warn.append(f'{t} {r["name"]}: {k} は前に負けた選手')
        missing = [k for k in alive if k not in keys]
        if missing:
            warn.append(f'{t} {r["name"]}: 前の回戦で勝った {missing} がいない')
        seen.update(dict.fromkeys(keys))
        alive = {brackets.key_of(m[m["win"]]) for m in r["matches"] if m.get("win")}
        # まだ終わっていない試合の選手は「負けた」にしない
        alive |= {brackets.key_of(m[s]) for m in r["matches"] if not m.get("win") for s in "ab"} if i < len(rounds) - 1 else set()
    if c["entries"] and len(seen) != c["entries"]:
        warn.append(f'{t}: 選手が{len(seen)}人(エントリーは{c["entries"]}人)')
    names = {P.same_name(x["name"]) for x in entrants}
    for r in c["rounds"]:
        for m in r["matches"]:
            for s in "ab":
                if m[s].get("name") and not SCHOOL.search(m[s]["club"]) and P.same_name(m[s]["name"]) not in names:
                    warn.append(f'{t} {r["name"]}: 出場選手の一覧に無い名前 {m[s]["name"]}({m[s]["club"]})')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("key")
    ap.add_argument("text")
    ap.add_argument("--url", required=True)
    ap.add_argument("--title", required=True)
    ap.add_argument("--updated", required=True)
    ap.add_argument("--add", action="store_true", help="いまある階級に、テキストの回戦だけを足す(同じ名前の回戦は入れ替える)")
    a = ap.parse_args()
    warn = []
    with open(a.text, encoding="utf-8") as f:
        new = parse(f.read(), warn, open_hs=a.key.startswith(search_index.OPEN_SERIES))
    with open(os.path.join(ROOT, "special_data", a.key + ".json"), encoding="utf-8") as f:
        guide = {(w["style"], w["weight"]): w for w in json.load(f)["weights"]}
    data = brackets.load(ROOT, a.key) or {
        "about": "特設ページの「トーナメント」のデータ(_work/special/results_to_json.py で作った)。中学生と、天皇杯・明治杯のほかの大会の高校生は名前を入れていない",
        "source": [], "classes": []}
    if a.add:
        old = {(c["style"], c["weight"]): c for c in data["classes"]}
        for c in new:
            o = old.get((c["style"], c["weight"]))
            if not o:
                sys.exit(f'--add:まだ無い階級です: {c["style"]} {c["weight"]}')
            names = {r["name"] for r in c["rounds"]}
            c["rounds"] = [r for r in o["rounds"] if r["name"] not in names] + c["rounds"]
    for c in new:
        w = guide.get((c["style"], c["weight"]))
        if not w:
            warn.append(f'階級ガイドに無い階級: {c["style"]} {c["weight"]}')
        else:
            if c["entries"] and c["entries"] != w["entries"]:
                warn.append(f'{c["style"]} {c["weight"]}: エントリーの人数が階級ガイド({w["entries"]}人)と違う({c["entries"]}人)')
            if not c.get("league"):
                official_names(c)
                check(c, w["entrants"], warn)
        order = {n: i for i, n in enumerate(brackets.MAIN)}
        c["rounds"].sort(key=lambda r: order.get(r["name"], 99))
        c.pop("entries"), c.pop("minors")
    keys = {(c["style"], c["weight"]) for c in new}
    data["classes"] = [c for c in data["classes"] if (c["style"], c["weight"]) not in keys] + new
    data["classes"].sort(key=lambda c: (brackets.STYLES.index(c["style"]), P.weight_key(c["weight"])))
    data["source"] = [s for s in data["source"] if s["url"] != a.url] + [{"url": a.url, "title": a.title}]
    data["updated"] = a.updated
    with open(os.path.join(ROOT, "special_data", a.key + "-results.json"), "w", encoding="utf-8") as f:
        f.write(dump(data))
    print(f"{len(new)}階級、{sum(len(r['matches']) for c in new for r in c['rounds'])}試合")
    print("\n".join("注意: " + w for w in warn) or "注意はありません")


def dump(data):
    """1試合を1行にして、差分を読みやすくする"""
    j = lambda x: json.dumps(x, ensure_ascii=False)  # noqa: E731
    cs = []
    for c in data["classes"]:
        rs = ",\n".join(f'   {{"name": {j(r["name"])}, "matches": [\n' + ",\n".join("    " + j(m) for m in r["matches"]) + "]}" for r in c["rounds"])
        league = '"league": true, ' if c.get("league") else ""
        cs.append(f'  {{"style": {j(c["style"])}, "weight": {j(c["weight"])}, {league}"rounds": [\n{rs}]}}')
    head = "".join(f' {j(k)}: {j(data[k])},\n' for k in ("about", "source", "updated"))
    return "{\n" + head + ' "classes": [\n' + ",\n".join(cs) + "\n ]\n}\n"


if __name__ == "__main__":
    main()
