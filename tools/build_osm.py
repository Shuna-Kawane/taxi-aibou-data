#!/usr/bin/env python3
"""OpenStreetMap から、通りの名前・公共施設・時間帯の通行規制を取り、アプリ用の JSON を作る。
使い方: python3 tools/build_osm.py   （範囲を変えるときは BBOX を直す）
出力: street_labels.json / facilities.json / restrictions.json（このリポジトリの直下）
データ: © OpenStreetMap contributors（ODbL）
"""
import json, math, re, sys, time, urllib.parse, urllib.request, os

# 南, 西, 北, 東 （京都市の中心〜山科・伏見・醍醐・六地蔵・宇治）
BBOX = (34.84, 135.67, 35.08, 135.88)
OUT = os.path.join(os.path.dirname(__file__), "..")
EPS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]

def overpass(q):
    for ep in EPS:
        for _ in range(2):
            try:
                req = urllib.request.Request(ep, data=urllib.parse.urlencode({"data": q}).encode(),
                                             headers={"User-Agent": "taxi-aibou-data-builder"})
                return json.load(urllib.request.urlopen(req, timeout=300))
            except Exception as e:
                print("  retry", ep, e, file=sys.stderr); time.sleep(10)
    raise SystemExit("Overpass に繋がりませんでした")

def dist(a, b):
    la = math.radians((a[0] + b[0]) / 2)
    return math.hypot((a[0] - b[0]) * 111000, (a[1] - b[1]) * 111000 * math.cos(la))

def bearing(a, b):
    la1, la2 = math.radians(a[0]), math.radians(b[0]); dl = math.radians(b[1] - a[1])
    y = math.sin(dl) * math.cos(la2); x = math.cos(la1) * math.sin(la2) - math.sin(la1) * math.cos(la2) * math.cos(dl)
    return (math.degrees(math.atan2(y, x)) + 360) % 360

B = "(%s,%s,%s,%s)" % BBOX

def build_labels():
    q = ('[out:json][timeout:240];way["highway"~"^(motorway|trunk|primary|secondary|tertiary|unclassified|residential|living_street|'
         'motorway_link|trunk_link|primary_link|secondary_link|tertiary_link)$"]["name"]' + B + ';out geom qt;')
    d = overpass(q)
    byname = {}
    for e in d["elements"]:
        g = [(p["lat"], p["lon"]) for p in e.get("geometry", [])]
        if len(g) >= 2: byname.setdefault(e["tags"]["name"], []).append(g)
    labels = []
    for n, ways in byname.items():
        ways.sort(key=lambda g: -sum(dist(g[i], g[i + 1]) for i in range(len(g) - 1)))
        chosen = []
        for g in ways:
            acc = 0; nxt = 25
            for i in range(len(g) - 1):
                a, b = g[i], g[i + 1]; seg = dist(a, b)
                while seg > 0 and nxt <= acc + seg:
                    t = (nxt - acc) / seg
                    p = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
                    if all(dist(p, c) >= 350 for c in chosen):
                        rot = bearing(a, b) - 90
                        while rot > 90: rot -= 180
                        while rot <= -90: rot += 180
                        chosen.append(p)
                        labels.append({"n": n, "a": round(p[0], 5), "o": round(p[1], 5), "r": round(rot)})
                    nxt += 50
                acc += seg
    print("通りの名前", len(byname), "種類 /", len(labels), "か所")
    return labels

def build_facilities():
    q = ('[out:json][timeout:240];(nwr["amenity"~"^(school|hospital|townhall|police|fire_station|post_office|library|university|college|kindergarten|clinic)$"]["name"]'
         + B + ';);out center tags qt;')
    d = overpass(q); out = []
    for e in d["elements"]:
        t = e["tags"]
        if "lat" in e: la, lo = e["lat"], e["lon"]
        elif "center" in e: la, lo = e["center"]["lat"], e["center"]["lon"]
        else: continue
        k = t["amenity"]; n = t["name"]
        if k == "school":
            k = "elementary" if "小学校" in n else "juniorhigh" if "中学校" in n else "highschool" if ("高等学校" in n or "高校" in n) else "school"
        if k == "clinic" and "病院" not in n: continue
        if k == "clinic": k = "hospital"
        out.append({"k": k, "n": n, "a": round(la, 5), "o": round(lo, 5)})
    print("公共施設", len(out), "か所")
    return out

DAY = {"Mo": 2, "Tu": 3, "We": 4, "Th": 5, "Fr": 6, "Sa": 7, "Su": 1}
DAYJ = {"Mo": "月", "Tu": "火", "We": "水", "Th": "木", "Fr": "金", "Sa": "土", "Su": "日", "PH": "祝"}
ORDER = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]

def parse_days(s):
    days = set(); label = []
    for part in s.split(","):
        if part == "PH": label.append("祝"); continue
        if "-" in part:
            a, b = part.split("-"); i, j = ORDER.index(a), ORDER.index(b)
            days |= {DAY[ORDER[(i + k) % 7]] for k in range((j - i) % 7 + 1)}; label.append(DAYJ[a] + "〜" + DAYJ[b])
        else:
            days.add(DAY[part]); label.append(DAYJ[part])
    return sorted(days), "・".join(label)

def hm(t):
    h, m = t.split(":"); return "%02d:%s" % (int(h), m)

def parse_cond(v):
    m = re.match(r'\s*(yes|no)\s*@\s*\(?(.*?)\)?\s*$', v)
    if not m: return None
    val, body = m.group(1), m.group(2)
    note = " ".join(re.findall(r'"([^"]*)"', body)).replace("　", " ")
    body = re.sub(r'"[^"]*"', '', body)
    wins = []; daylabel = ""
    for chunk in body.split(";"):
        chunk = chunk.strip()
        if not chunk: continue
        days = None
        mm = re.match(r'((?:Mo|Tu|We|Th|Fr|Sa|Su|PH)[A-Za-z,\-]*)\s+(.*)', chunk)
        if mm:
            days, daylabel = parse_days(mm.group(1)); chunk = mm.group(2)
            if days == [1, 2, 3, 4, 5, 6, 7]: days = None; daylabel = ""
        for t in chunk.split(","):
            if "-" not in t: return None
            a, b = t.strip().split("-")
            wins.append({"days": days, "from": hm(a), "to": hm(b)})
    return val, wins, note, daylabel

def build_restrictions():
    keys = ["motor_vehicle:conditional", "access:conditional", "vehicle:conditional", "oneway:conditional"]
    q = "[out:json][timeout:240];(" + "".join('way["highway"]["%s"]%s;' % (k, B) for k in keys) + ");out geom tags;"
    d = overpass(q); out = []
    for e in d["elements"]:
        t = e["tags"]; hw = t.get("highway"); g = e.get("geometry") or []
        if len(g) < 2: continue
        name = t.get("name") or ("細い道" if hw in ("residential", "unclassified", "service") else "この道")
        path = [[round(p["lat"], 5), round(p["lon"], 5)] for p in g]
        for key in ("motor_vehicle", "vehicle", "access", "oneway"):
            v = t.get(key + ":conditional")
            if not v: continue
            try: p = parse_cond(v)
            except Exception: p = None
            if not p: continue
            val, wins, note, dl = p
            tx = (dl + " " if dl else "") + "・".join(f'{w["from"]}〜{w["to"]}' for w in wins)
            if key == "oneway":
                if hw == "pedestrian": continue
                if val == "yes": msg = f"{name}：{tx} は一方通行"; invert = False
                else: msg = f"{name}：ふだん一方通行（{tx} は両方向OK）"; invert = True
            else:
                if val == "no": msg = f"{name}：{tx} は車両通行止め"; invert = False
                else: msg = f"{name}：車が通れるのは {tx} だけ"; invert = True
            if note: msg += f"（{note}）"
            if "祝" in dl: msg += "※祝日は日曜と同じ扱い"
            out.append({"id": f'{e["id"]}-{key}', "name": name, "msg": msg, "windows": wins, "invert": invert, "path": path})
    print("時間帯の通行規制", len(out), "件")
    return out

def save(name, data):
    with open(os.path.join(OUT, name), "w") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))

if __name__ == "__main__":
    save("street_labels.json", build_labels()); time.sleep(5)
    save("facilities.json", build_facilities()); time.sleep(5)
    save("restrictions.json", build_restrictions())
