"""player_results.csv の「所属」(その大会のときの所属)の空欄を、リポジトリの中の記録だけで確かめて埋める
使い方(リポジトリの一番上で): python3 _work/players/past_clubs.py [--dry]

入賞者一覧の PDF を読み直せば全部埋まる(build_candidates.py が「所属」も書き出す)。これは PDF が手元に無いときのためのもの。
推測では埋めない。次のどれかで1つに決まる行だけを埋め、残りは空欄のままにする(サイトでは所属を出さない)
  1. players_candidates.csv(入賞者一覧から作った表)で、その人の所属が全部の大会を通して1つだけ
     (「確認メモ」の「所属が複数」は、所属を古い順に、はじめて出てきた順で並べたもの)
  2. 所属が複数の人の、いちばん古い成績(=メモの最初の所属)・いちばん新しい成績(=「所属」の欄)・所属の数と成績の数が同じ人の全部の成績
  3. champions.csv(歴代記録)か event_results.csv(速報)に、同じ大会・階級の同じ人の所属がある
  4. 同じ人の、同じ開催回のほかの成績が 1〜3 で決まっている
1・2 と 3 が食い違う行は、どちらが正しいか決められないので空欄のままにして、画面に出す
"""
import csv
import json
import os
import re
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
import players as P  # noqa: E402
import search_index  # noqa: E402

CLUB = "所属"
# 歴代記録・速報の略した書き方 → 入賞者一覧の書き方
SHORT = {"日体大": "日本体育大学", "日大": "日本大学", "早大": "早稲田大学", "中大": "中央大学", "専大": "専修大学", "拓大": "拓殖大学",
         "明大": "明治大学", "法大": "法政大学", "慶大": "慶應義塾大学", "近大": "近畿大学", "福大": "福岡大学", "東農大": "東京農業大学",
         "大東大": "大東文化大学", "青学大": "青山学院大学", "山梨学大": "山梨学院大学", "自衛隊": "自衛隊体育学校", "国士大": "国士舘大学", "国士館大": "国士舘大学"}


def read(name):
    return P.read_csv(os.path.join(ROOT, name))


def full(s):
    """略した書き方を入賞者一覧の書き方にする(「日体大」→「日本体育大学」、「青山学院大」→「青山学院大学」)"""
    s = re.sub(r"^[^・]{2,4}・(?=.*(高|高教|高職|学校教?|大)$)", "", (s or "").strip())  # 「東京・自由ヶ丘学園高教」の県名
    if s in SHORT:
        return SHORT[s]
    for a, b in SHORT.items():  # 「日体大大学院」「拓大職」「早大OB」
        if s.startswith(a) and a.endswith("大"):
            s = b + s[len(a):]
            break
    s = re.sub(r"大$", "大学", s)
    s = re.sub(r"(大学?)職$", "大学職員", s)
    return s


def core(s):
    """くらべるときの形。会社の種類・「レスリング部」などの違いを無視する"""
    s = P.norm(P.club_name(full(s))).translate(P.VARIANTS)
    s = re.sub(r"株式会社|有限会社|\(株\)|\(有\)|㈱|体育会|レスリング部|\(集合訓練\)", "", s)
    s = re.sub(r"高等学校|高校", "高", s).lower()
    s = s.replace("レスリング協会", "協会").replace("レスリング教室", "教室").replace("工業高", "工高")
    return re.sub(r"(教員|教諭|教)$", "教", s)


def same(a, b):
    a, b = core(a), core(b)
    if not a or not b:
        return False
    if a.endswith("高教") and a == b + "教":  # 歴代記録は先生も「種市高」のように書くことがある。入賞者一覧の「〜教員」を使う
        return True
    return a == b or (min(len(a), len(b)) >= 3 and (a in b or b in a)
                      and not re.search(r"大学院|職員|助手|研究員|コーチ|OB|クラブ|高", a.replace(b, "") + b.replace(a, "")))


def orgs_of(c):
    """その人の所属(はじめて出てきた順)。区切り方は make_players_csv.py と同じ"""
    memo = [m for m in re.split(r"・(?=所属が|階級の幅|姓と名)", c.get("確認メモ") or "") if m.startswith("所属が複数")]
    return memo[0].split(": ", 1)[1].split(" / ") if memo else [c.get(CLUB, "")]


def row_key(r):
    return (r["開催回ID"], r["スタイル"], r["階級"], r["成績"], r["出典URL"])


def from_lists():
    """1・2: {(選手候補の名前, 成績の行): 所属}"""
    cands = {r["選手ID"]: r for r in read("_work/players/players_candidates.csv")}
    rows = defaultdict(list)
    for r in read("_work/players/player_results_candidates.csv"):  # 1人の中は build_candidates.py の並び(古い順)のまま
        rows[r["選手ID"]].append(r)
    out = {}
    for pid, rs in rows.items():
        c = cands[pid]
        orgs = orgs_of(c)
        one = len({P.club_name(o) for o in orgs}) == 1
        for i, r in enumerate(rs):
            org = (c[CLUB] if one else orgs[i] if len(orgs) == len(rs) else orgs[0] if i == 0 else c[CLUB] if i == len(rs) - 1 else "")
            if org and org != "コーチ":  # 「〇〇コーチ」の前が読めていない行
                out[(P.same_name(c["氏名"]).strip("()"), row_key(r))] = re.sub(r"^\((.*)\)$", r"\1", org)
    # 書き方をそろえるための表:くらべる形 → 入賞者一覧でいちばん多い書き方(「サイサン」→「株式会社サイサン」)
    spell = defaultdict(Counter)
    for c in cands.values():
        for o in orgs_of(c):
            spell[core(o)][P.club_name(o)] += 1
    return out, {k: v.most_common(1)[0][0] for k, v in spell.items() if k}, {P.same_name(c["氏名"]).strip("()"): orgs_of(c) for c in cands.values()}


def main(dry):
    people = {r["選手ID"]: r for r in read("players.csv")}
    data = json.load(open(os.path.join(ROOT, "data.json"), encoding="utf-8"))
    series = {e["id"]: e["series"] for e in data["events"]}
    abroad = {s["id"] for s in data["series"] if s.get("scope") == "海外"}
    lists, spell, orgs = from_lists()
    champ, live = {}, {}
    for r in read("champions.csv"):
        champ[(r["大会ID"], r["スタイル"], r["開催年"], r["階級"], P.same_name(r["氏名"]))] = r[CLUB]
    for r in read("event_results.csv"):
        live[(r["開催回ID"], P.same_name(r["氏名"]))] = r[CLUB]
    path = os.path.join(ROOT, "player_results.csv")
    rows = read("player_results.csv")
    cols = list(rows[0]) + ([CLUB] if CLUB not in rows[0] else [])
    n, loose, conflicts, skipped, by_event = Counter(), Counter(), [], [], {}
    for r in rows:
        r.setdefault(CLUB, "")
        p, sid = people.get(r["選手ID"], {}), series.get(r["開催回ID"])
        if r[CLUB]:
            n["もう入っている"] += 1
            continue
        if not sid or sid in abroad:
            n["国際大会(所属は出さない)"] += 1
            continue
        if P.is_yes(p.get("未成年")):
            n["未成年(入れない)"] += 1
            continue
        names = [P.same_name(x) for x in [p.get("氏名", "")] + (p.get("別表記") or "").split(";") if x.strip()]
        a = next((lists[(x, row_key(r))] for x in names if (x, row_key(r)) in lists), "")
        b = next((champ[k] for x in names if r["成績"] == "1位" and (k := (sid, r["スタイル"], r["開催年"], r["階級"], x)) in champ), "") \
            or next((live[(r["開催回ID"], x)] for x in names if (r["開催回ID"], x) in live), "")
        if a and b and not same(a, b):
            conflicts.append(f'{p["氏名"]} {r["開催回ID"]} {r["階級"]} {r["成績"]}: 入賞者一覧「{a}」/ 歴代記録・速報「{b}」')
            n["食い違い(空欄)"] += 1
            continue
        if not a and b:
            # 入賞者一覧の書き方が1つに決まるなら、そちらの書き方にそろえる
            hit = list(dict.fromkeys(P.club_name(o) for x in names for o in orgs.get(x, []) if core(o) == core(b)))
            a = hit[0] if len(hit) == 1 else spell.get(core(b)) or full(b)
            if len(hit) != 1:
                loose[(b, a)] += 1
            n["歴代記録・速報から"] += 1
        elif a:
            n["入賞者一覧の表から"] += 1
        if search_index.HIGH_SCHOOL_RE.search(P.norm(a)):
            n["高校(入れない)"] += 1  # 高校生のときの記録には選手ページへのリンクを付けない決まり。今は大人の人でも、学校名は足さない
            skipped.append(f'{p["氏名"]} {r["開催回ID"]} {r["階級"]} {r["成績"]}: {a}')
            continue
        r[CLUB] = a
        if a:
            by_event.setdefault((r["選手ID"], r["開催回ID"]), set()).add(a)
    for r in rows:
        got = by_event.get((r["選手ID"], r["開催回ID"]), set())
        if not r[CLUB] and len(got) == 1 and not any(people[r["選手ID"]]["氏名"] + " " + r["開催回ID"] in c for c in conflicts + skipped):
            r[CLUB] = next(iter(got))
            n["同じ開催回のほかの成績から"] += 1
    n["空欄のまま"] = sum(not r[CLUB] and series.get(r["開催回ID"]) not in abroad | {None} for r in rows)
    print(dict(n))
    print("\n".join(["食い違い:"] + conflicts))
    print("\n".join(["高校:"] + skipped))
    print("入賞者一覧の書き方に合わせられなかった所属(元 → 入れた形):", ", ".join(f"{a}→{b} {k}" for (a, b), k in loose.most_common()))
    if not dry:
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
            w.writeheader()
            w.writerows(rows)


if __name__ == "__main__":
    main("--dry" in sys.argv)
