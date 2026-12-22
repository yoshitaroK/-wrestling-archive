"""
天皇杯 2026 の特設ページ用データ(special_data/tenno-cup-2026.json)を、日本レスリング協会の大会ページの PDF から作る。

  python3 _work/special/tenno_2026.py <PDFを置いたフォルダ>

  - 出場選手の一覧(261224_competition10〜39.pdf):階級ごとの人数
  - 組み合わせ表(2026Ecup_<FS|GR|WW>_<階級>_bracket.pdf):シード(①〜④)・マット・準決勝と決勝の日
高校・中学に所属する選手(未成年)は、名前・所属を入れない(サイトの決まり)。
日付が大会の期間(12/24〜27)から外れている表と、ノルディック方式(総当たり)の表は、日付を入れない(書き間違いや読み取れない形があるため)。
"""
import json
import os
import re
import subprocess
import sys

BASE = "https://www.japan-wrestling.jp/wp-content/uploads/2026/"
STYLE = {"FS": "フリースタイル", "GR": "グレコローマン", "WW": "女子"}
TITLE_STYLE = {"フリースタイル": "フリースタイル", "グレコローマン": "グレコローマン", "女子": "女子"}
SCHOOL = re.compile(r"(高等学校|高校|中学|中等教育|高専)")
# 学校の先生・職員は大人なので、名前を載せる(「松江工業高校教員」「京都八幡高校教諭」「宮崎工業高校教職員」など)
STAFF = re.compile(r"(教員|教諭|教職員|職員)")
SEED = "①②③④⑤⑥⑦⑧"
DAYS = {"24", "25", "26", "27"}
# 組み合わせ表から日付が読めない階級は、大会要項(261224_competition09.pdf「4. 競技日程」)の A・B・C 日程で入れる
SCHEDULE = {("グレコローマン", "130"): ("24", "25"), ("女子", "62"): ("26", "27"), ("女子", "68"): ("25", "26")}
# 組み合わせ表にはいるが、出場選手の一覧に載っていない選手。
# (フリー70kgの白崎 誠也さんを入れていたが、協会が 2026-12-18 に「申込のない選手を抽選に入れていた」と発表し、
#  12/20 に再抽選。出場選手の一覧の18人が正しいので外した)
EXTRA = {}
# 階級ごとのお知らせ(特設ページの階級ガイドに出す)。フリー70kgは 12/22 に再抽選後の表(2026Ecup_FS_70_bracket_2.pdf)が出た
NOTE = {("フリースタイル", "70"): "12/22 日本レスリング協会が再抽選後の組み合わせを公開。決勝は12/25（金）。"}
# マットを出さない階級。フリー70kgの新しい表は見出しが「Cマット」なのに決勝の欄が「B-54」で食い違うため、確かめられるまで外す(運営者の依頼 2026-12-22)
NO_MAT = {("フリースタイル", "70")}
# 所属の直し(運営者の確認による)
FIX_CLUB = {"清岡 幸大郎": "カクシングループ", "尾﨑 野乃香": "DM三井製糖株式会社"}


def minor(club):
    return bool(SCHOOL.search(club)) and not STAFF.search(club)


def text(path):
    return subprocess.run(["pdftotext", "-layout", path, "-"], capture_output=True, text=True).stdout


def main(d):
    weights, clubs = {}, {}
    # 出場選手の一覧
    for i in range(10, 40):
        f = os.path.join(d, f"261224_competition{i:02d}.pdf")
        if not os.path.exists(f):
            continue
        t = text(f)
        m = re.search(r"(フリースタイル|グレコローマン|女子)レスリング\s*(\d+)\s*[Kk]g", t)
        if not m:
            continue
        key = (TITLE_STYLE[m.group(1)], m.group(2))
        rows = re.findall(r"^\s*\d+\s+(\S+(?: \S+)?)\s{2,}(.+?)\s*$", t.split("所 属", 1)[-1], re.M)
        weights[key] = {"style": key[0], "weight": key[1] + "kg", "entries": len(rows), "entry_url": BASE + f"12/261224_competition{i:02d}.pdf"}
        rows = [(nm, FIX_CLUB.get(nm, club)) for nm, club in rows] + EXTRA.get(key, [])
        weights[key]["entries"] = len(rows)
        clubs[key] = {nm.replace(" ", ""): club for nm, club in rows}
        # 出場する大人の選手(高校・中学の所属の人は入れない)。特設ページの「注目」を選ぶのに使う
        weights[key]["entrants"] = [{"name": nm, "club": club} for nm, club in rows if not minor(club)]
        if key in NOTE:
            weights[key]["note"] = NOTE[key]
    # 組み合わせ表
    for f in sorted(os.listdir(d)):
        m = re.match(r"2026Ecup_(FS|GR|WW)_(\d+)_bracket(?:[-_]\d+)?\.pdf$", f)
        if not m:
            continue
        key = (STYLE[m.group(1)], m.group(2))
        w = weights.setdefault(key, {"style": key[0], "weight": key[1] + "kg"})
        t = text(os.path.join(d, f))
        head = "\n".join(t.splitlines()[:12])
        w["bracket_url"] = BASE + "12/" + f
        mat = re.search(r"([A-D])\s*マット", head)
        if mat and key not in NO_MAT:
            w["mat"] = mat.group(1)
        semi = re.search(r"準決勝\s*12月(\d+)日", head)
        fin = re.findall(r"決勝\s*12月(\d+)日", head)
        if semi and fin and semi.group(1) in DAYS and fin[-1] in DAYS and semi.group(1) != fin[-1]:
            w["semi"], w["final"] = f"2026-12-{semi.group(1)}", f"2026-12-{fin[-1]}"
        elif key in SCHEDULE:
            w["semi"], w["final"] = (f"2026-12-{x}" for x in SCHEDULE[key])
        lines = t.splitlines()
        seeds = []
        for i, line in enumerate(lines):
            for sm in re.finditer(r"([①②③④])\s*(\S+(?: \S+)?)", line):
                # 所属は出場選手の一覧から取る(組み合わせ表は書き方がまちまちなため)
                name = sm.group(2).strip()
                club = clubs.get(key, {}).get(name.replace(" ", ""), "")
                seeds.append({"seed": SEED.index(sm.group(1)) + 1, **({"minor": True} if minor(club) else {"name": name, "club": club})})
        w["seeds"] = sorted(seeds, key=lambda x: x["seed"])
    # フリースタイルとグレコローマンの両方に出る選手の数(高校生も数える。名前は残さず、数だけ)
    names = {st: {nm for (s2, _), c in clubs.items() if s2 == st for nm in c} for st in ("フリースタイル", "グレコローマン")}
    both = len(names["フリースタイル"] & names["グレコローマン"])
    order = {"フリースタイル": 0, "グレコローマン": 1, "女子": 2}
    out = sorted(weights.values(), key=lambda w: (order[w["style"]], int(w["weight"][:-2])))
    data = {"about": "天皇杯 2026 の出場人数・シード・日程(日本レスリング協会の大会ページの PDF から _work/special/tenno_2026.py で作った)。"
                     "高校・中学に所属する選手の名前は入れていない",
            "source": "https://www.japan-wrestling.jp/competition/2026/7553", "checked_on": "2026-12-22", "both_styles": both, "weights": out}
    os.makedirs("special_data", exist_ok=True)
    with open("special_data/tenno-cup-2026.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(len(out), "階級")


if __name__ == "__main__":
    main(sys.argv[1])
