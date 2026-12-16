#!/usr/bin/env python3
"""元サイト（JP Market Vis）のデータを取り、点検に通ったときだけ docs/index.html を作り直す。毎月 GitHub が自動で動かす。
使い方: python3 update.py            普段はこれ
        python3 update.py --force    件数の大きな変化を人が確かめたあとに使う
点検に1つでも落ちたら何も書き換えずに終了し、公開中のページは前のまま残る。
"""
import datetime, json, os, re, sys, unicodedata, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
BASE = "https://mattyamonaca.github.io/JP_Market_Vis/"
README = "https://raw.githubusercontent.com/mattyamonaca/JP_Market_Vis/main/README.md"
PAGE, STATUS = os.path.join(HERE, "docs", "index.html"), os.path.join(HERE, "status.json")
FORCE = "--force" in sys.argv
CATS = {"capital", "transaction", "alliance", "personnel", "group"}
CODE, DATE = re.compile(r"[0-9][0-9A-Z]{3,4}"), re.compile(r"[0-9]{4}(-[0-9]{2}){0,2}")

def stop(msg): sys.exit(f"更新を中止しました（公開中のページはそのままです）: {msg}")
def get(url):
    for i in range(3):
        try:
            with urllib.request.urlopen(url, timeout=180) as r: return r.read().decode("utf-8")
        except Exception as e: err = e
    stop(f"取得できません {url} {err}")
def jp(d): return f"{int(d[:4])}年{int(d[5:7])}月{int(d[8:10])}日"
nfkc = lambda s: unicodedata.normalize("NFKC", s or "")
corp = lambda s: re.sub(r"\s+", " ", nfkc(s).replace("株式会社", "")).strip()

def person(s):
    """戸籍名の併記・注記・空白の違いをそろえる"""
    return re.sub(r"\s+|注\d+", "", re.sub(r"[(\[【<].*?[)\]】>]", "", nfkc(s)))
def edinet_date(r): return max([e.get("as_of") or "" for e in r.get("evidence", []) if e.get("source") == "edinet"] or [""])

def slim(m4, m5):
    # 同じ2社に「親会社-子会社」と「関連会社」があるときは、有価証券報告書の基準日が新しい方だけを残す
    cap, drop = {}, set()
    for r in m5["relations"]:
        if r["status"] == "confirmed" and r["relation_type"] in ("parent_subsidiary", "affiliate"):
            k = (r["source"]["key"], r["target"]["key"]); q = cap.get(k)
            if q is None: cap[k] = r
            elif q["relation_type"] != r["relation_type"]:
                old, new = sorted((q, r), key=edinet_date); drop.add(old["relation_id"]); cap[k] = new
    # 親子・関連会社と重なる「株式保有・大株主」は省く
    drop |= {r["relation_id"] for r in m5["relations"] if r["relation_type"] == "ownership" and (r["source"]["key"], r["target"]["key"]) in cap}
    out, deg = [], {}
    for r in m5["relations"]:
        s, t = r["source"], r["target"]
        if r["status"] != "confirmed" or r["relation_id"] in drop or s["type"] != "listed" or t["type"] != "listed": continue
        s, t = s["key"], t["key"]
        if s not in m4 or t not in m4 or s == t: continue
        a = r.get("attributes") or {}; e = {"s": s, "t": t, "y": r["relation_type"]}
        if a.get("ownership_ratio") is not None: e["r"] = round(float(a["ownership_ratio"]), 4)
        if a.get("persons"):   # 氏名・役職は入れず、退任・要確認を除いた人数だけ
            e["c"] = len({person(p.get("name")) for p in a["persons"] if p.get("status") not in ("historical", "needs_review")})
            if not e["c"]: continue
        if a.get("contract_date") and DATE.fullmatch(str(a["contract_date"])): e["d"] = a["contract_date"]
        out.append(e); deg[s] = deg.get(s, 0) + 1; deg[t] = deg.get(t, 0) + 1
    comps = {k: {"n": corp(c["name"]), "k": c.get("name_kana") or "", "a": [x for x in c.get("aliases", []) if x],
                 "i": c.get("industry_33") or "不明", "e": c.get("name_en") or "", "g": deg.get(k, 0)} for k, c in m4.items()}
    types = {k: {"ja": v["ja"], "cat": v["category"], "dir": v["directed"]} for k, v in m5["relation_types"].items()}
    return comps, types, out

def example(m5, comps):
    """最初に出す例。3社ともイオンの子会社だと有価証券報告書にある間だけ使い、崩れたら例を出さない"""
    ok = {r["target"]["key"] for r in m5["relations"] if r["source"]["key"] == "8267" and r["relation_type"] == "parent_subsidiary" and r["status"] == "confirmed" and edinet_date(r)}
    return {"s": ["4343", "8278"], "t": "8198"} if {"4343", "8278", "8198"} <= ok and {"4343", "8278", "8198", "8267"} <= set(comps) else None

def main():
    prev = json.load(open(STATUS)) if os.path.exists(STATUS) else {}
    m4d, m5 = json.loads(get(BASE + "M4_companies.json")), json.loads(get(BASE + "M5_company_relations.json"))
    m4 = m4d["companies"]
    if m4d.get("dataset_id") != m5.get("dataset_id"): stop("会社と関係のデータの版が違います（元サイトの更新途中の可能性）")
    m = re.search(r"有価証券報告書は\s*(\d{4})年(\d+)月(\d+)日[〜~～](\d{4})年(\d+)月(\d+)日\s*提出分", get(README))
    if not m: stop("有価証券報告書の対象期間を読み取れません（元サイトの説明文が変わった可能性）")
    y1, mo1, d1, y2, mo2, d2 = map(int, m.groups())
    comps, types, rels = slim(m4, m5)
    # --- 点検
    if any(not CODE.fullmatch(k) for k in comps): stop("証券コードの形が想定と違います")
    if any(t["cat"] not in CATS for t in types.values()) or any(r["y"] not in types for r in rels): stop("知らない種類の関係が入っています")
    if len(comps) < 3000 or len(rels) < 7000: stop(f"件数が少なすぎます（会社 {len(comps)}、関係 {len(rels)}）")
    for label, new, old in (("会社", len(comps), prev.get("companies")), ("関係", len(rels), prev.get("relations"))):
        if old and abs(new - old) / old > .3 and not FORCE: stop(f"{label}の件数が前回から3割を超えて変わりました（{old}→{new}）")
    today = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)).date().isoformat()
    data = json.dumps({"ex": example(m5, comps), "types": types, "companies": comps, "rels": rels}, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    page = open(os.path.join(HERE, "page.template.html"), encoding="utf-8").read()
    for a, b in {"__PERIOD_SHORT__": f"{y1}年{mo1}月〜{y2}年{mo2}月", "__PERIOD__": f"{y1}年{mo1}月{d1}日〜{y2}年{mo2}月{d2}日", "__DATA_DATE__": jp(m5["generated_at"]),
                 "__CHECKED__": jp(today), "__COUNT__": f"{len(comps):,}", "__DATA__": data}.items():
        if a not in page: stop(f"画面の型に {a} がありません")
        page = page.replace(a, b)
    names = {n for r in m5["relations"] for p in ((r.get("attributes") or {}).get("persons") or []) for n in (p.get("name"), person(p.get("name"))) if n and len(n) >= 3}
    flat = page
    leak = sorted(n for n in names if n in flat)
    if leak: stop(f"役員の氏名と同じ文字列が {len(leak)}件あります（氏名は記録に出しません）")
    if re.search(r"__[A-Z_]+__", page): stop("埋め残しがあります")
    changed = prev.get("dataset_id") != m5["dataset_id"]
    open(PAGE, "w", encoding="utf-8").write(page)
    json.dump({"checked": today, "data_generated": m5["generated_at"], "dataset_id": m5["dataset_id"], "companies": len(comps), "relations": len(rels)}, open(STATUS, "w"), ensure_ascii=False, indent=1)
    print(("データを入れ替えました" if changed else "元データに変更なし。確認日だけ更新しました") + f"：会社 {len(comps)}、関係 {len(rels)}、氏名 0件")

main()
