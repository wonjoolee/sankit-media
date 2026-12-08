"""공공데이터를 받아 data/ 에 저장한다 (GitHub Actions에서 실행, 키는 secrets).
환경변수: DATA_GO_KR_KEY (공공데이터포털 일반 인증키, Decoding)
산출:
  data/latest/festivals.json   오늘부터 21일 안에 열리는/진행 중인 축제·행사 (한국관광공사)
  data/latest/weather.json     스키장·명산 단기예보 요약 (기상청, 3일)
  data/latest/congestion.json  주요 시군 관광지 혼잡 예측 (한국관광공사, 30일)
  data/reference/*.json        (월요일 또는 없을 때) 두루누비 코스, 고캠핑, 무장애, 100대 명산 산정보
"""
import json, math, os, time, datetime, urllib.parse, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
K = os.environ.get("DATA_GO_KR_KEY", "")
KST = datetime.timezone(datetime.timedelta(hours=9))
NOW = datetime.datetime.now(KST)
B = "https://apis.data.go.kr"
C = {"MobileOS": "ETC", "MobileApp": "SANKIT", "_type": "json"}

def get(path, params, tries=3):
    q = urllib.parse.urlencode(dict(params, serviceKey=K))
    for i in range(tries):
        try:
            with urllib.request.urlopen(f"{B}{path}?{q}", timeout=40) as r:
                return json.loads(r.read().decode("utf-8", "ignore"))
        except Exception as e:
            err = e; time.sleep(3 * (i + 1))
    print("fail", path, err); return {}

def items(d):
    try:
        body = d["response"]["body"] if "response" in d else d["body"]
        it = body["items"]
        if isinstance(it, list):
            return it
        it = it.get("item", []) if isinstance(it, dict) else []
        return it if isinstance(it, list) else [it]
    except Exception:
        return []

def save(rel, obj):
    p = os.path.join(ROOT, "data", rel); os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump({"fetched_at": NOW.isoformat(), "data": obj}, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("saved", rel, len(obj) if hasattr(obj, "__len__") else "")

# ---- 격자 변환 (기상청 LCC) ----
def grid(lat, lon):
    RE, GRID, SLAT1, SLAT2, OLON, OLAT, XO, YO = 6371.00877, 5.0, 30.0, 60.0, 126.0, 38.0, 43, 136
    D = math.pi / 180.0; re = RE / GRID
    sl1, sl2, ol, oa = SLAT1 * D, SLAT2 * D, OLON * D, OLAT * D
    sn = math.log(math.cos(sl1) / math.cos(sl2)) / math.log(math.tan(math.pi * 0.25 + sl2 * 0.5) / math.tan(math.pi * 0.25 + sl1 * 0.5))
    sf = math.tan(math.pi * 0.25 + sl1 * 0.5) ** sn * math.cos(sl1) / sn
    ro = re * sf / math.tan(math.pi * 0.25 + oa * 0.5) ** sn
    ra = re * sf / math.tan(math.pi * 0.25 + lat * D * 0.5) ** sn
    th = lon * D - ol
    th = th - 2 * math.pi if th > math.pi else th + 2 * math.pi if th < -math.pi else th
    th *= sn
    return int(ra * math.sin(th) + XO + 0.5), int(ro - ra * math.cos(th) + YO + 0.5)

PLACES = [  # 이름, 위도, 경도 (리조트 베이스·산 정상 부근, 대략값)
 ("용평", 37.645, 128.680), ("하이원", 37.208, 128.825), ("휘닉스", 37.582, 128.322), ("비발디파크", 37.646, 127.683),
 ("알펜시아", 37.656, 128.672), ("웰리힐리", 37.486, 128.248), ("무주덕유산", 35.889, 127.737), ("곤지암", 37.337, 127.293),
 ("지산", 37.217, 127.343), ("엘리시안강촌", 37.817, 127.587), ("오크밸리", 37.410, 127.818), ("오투", 37.177, 128.948),
 ("설악산", 38.119, 128.465), ("지리산", 35.337, 127.731), ("한라산", 33.362, 126.533), ("북한산", 37.659, 126.978),
 ("덕유산", 35.860, 127.746), ("속리산", 36.543, 127.870), ("오대산", 37.795, 128.543), ("태백산", 37.095, 128.915),
 ("소백산", 36.957, 128.485), ("민둥산", 37.249, 128.759), ("황령산", 35.157, 129.083)]

def weather():
    base = NOW - datetime.timedelta(hours=3)
    hrs = [2, 5, 8, 11, 14, 17, 20, 23]
    h = max([x for x in hrs if x <= base.hour] or [23])
    if base.hour < 2: base -= datetime.timedelta(days=1)
    bd, bt = base.strftime("%Y%m%d"), f"{h:02d}00"
    out = {}
    for name, la, lo in PLACES:
        nx, ny = grid(la, lo)
        d = get("/1360000/VilageFcstInfoService_2.0/getVilageFcst", {"base_date": bd, "base_time": bt, "nx": nx, "ny": ny, "numOfRows": 1000, "dataType": "JSON"})
        days = {}
        for it in items(d):
            day = days.setdefault(it["fcstDate"], {"TMN": None, "TMX": None, "POP": 0, "SNO": set(), "PTY": set(), "SKY": set()})
            c, v = it["category"], it["fcstValue"]
            if c in ("TMN", "TMX"): day[c] = v
            elif c == "POP": day["POP"] = max(day["POP"], int(v))
            elif c == "SNO" and v not in ("적설없음", "0"): day["SNO"].add(v)
            elif c == "PTY" and v != "0": day["PTY"].add({"1": "비", "2": "비/눈", "3": "눈", "4": "소나기"}.get(v, v))
            elif c == "SKY": day["SKY"].add({"1": "맑음", "3": "구름많음", "4": "흐림"}.get(v, v))
        out[name] = {"grid": [nx, ny], "days": {k: {kk: (sorted(vv) if isinstance(vv, set) else vv) for kk, vv in v.items()} for k, v in sorted(days.items())}}
        time.sleep(0.2)
    save("latest/weather.json", {"base": bd + bt, "places": out})

def festivals():
    start = NOW.strftime("%Y%m%d"); end = (NOW + datetime.timedelta(days=21)).strftime("%Y%m%d")
    allit, page = [], 1
    while page <= 10:
        d = get("/B551011/KorService2/searchFestival2", dict(C, eventStartDate=(NOW - datetime.timedelta(days=60)).strftime("%Y%m%d"), numOfRows=200, pageNo=page, arrange="A"))
        it = items(d)
        if not it: break
        allit += it; page += 1
        if len(it) < 200: break
    keep = [{"title": i.get("title"), "start": i.get("eventstartdate"), "end": i.get("eventenddate"), "addr": i.get("addr1"),
             "areacode": i.get("areacode"), "contentid": i.get("contentid"), "tel": i.get("tel")}
            for i in allit if (i.get("eventenddate") or "0") >= start and (i.get("eventstartdate") or "9") <= end]
    for x in keep:
        try:
            dur = (datetime.datetime.strptime(x["end"], "%Y%m%d") - datetime.datetime.strptime(x["start"], "%Y%m%d")).days + 1
        except Exception:
            dur = None
        x["days"] = dur
        x["short"] = bool(dur and dur <= 31)   # 상시 행사(수개월~1년)는 False — WEEKLY 후보는 short 우선
    keep.sort(key=lambda x: (not x["short"], x["start"] or "", x["title"] or ""))
    save("latest/festivals.json", keep)

def festivals_std():
    """전국문화축제표준데이터(지자체 등록 축제) — 관광공사 목록에 없는 지역 축제 보완."""
    start = NOW.strftime("%Y-%m-%d"); end = (NOW + datetime.timedelta(days=21)).strftime("%Y-%m-%d")
    res, page = [], 1
    while page <= 20:
        q = urllib.parse.urlencode({"serviceKey": K, "type": "json", "numOfRows": 500, "pageNo": page})
        try:
            with urllib.request.urlopen("https://api.data.go.kr/openapi/tn_pubr_public_cltur_fstvl_api?" + q, timeout=40) as r:
                d = json.loads(r.read().decode("utf-8", "ignore"))
        except Exception as e:
            print("fail festivals_std", e); break
        it = items(d)
        if not it: break
        res += it; page += 1
        if len(it) < 500: break
    keep = [{"title": i.get("fstvlNm"), "start": i.get("fstvlStartDate"), "end": i.get("fstvlEndDate"), "place": i.get("opar"),
             "content": (i.get("fstvlCo") or "")[:120], "org": i.get("mnnstNm"), "addr": i.get("rdnmadr") or i.get("lnmadr"), "url": i.get("homepageUrl")}
            for i in res if (i.get("fstvlEndDate") or "0") >= start and (i.get("fstvlStartDate") or "9") <= end]
    keep.sort(key=lambda x: x["start"] or "")
    save("latest/festivals_local.json", keep)

SIGUNGU = {"평창": ("51", "51760"), "정선": ("51", "51770"), "홍천": ("51", "51720"), "속초": ("51", "51210"), "인제": ("51", "51810"),
           "춘천": ("51", "51110"), "강릉": ("51", "51150"), "무주": ("52", "52730"), "구례": ("46", "46730"), "제주": ("50", "50110")}
def congestion():
    out = {}
    for n, (a, s) in SIGUNGU.items():
        out[n] = [{"name": i.get("tAtsNm"), "date": i.get("baseYmd"), "rate": i.get("cnctrRate")} for i in items(get("/B551011/TatsCnctrRateService/tatsCnctrRatedList", dict(C, areaCd=a, signguCd=s, numOfRows=500)))]
        time.sleep(0.2)
    save("latest/congestion.json", out)

def paged(path, params, limit=3000):
    res, page = [], 1
    while len(res) < limit:
        it = items(get(path, dict(params, numOfRows=500, pageNo=page)))
        if not it: break
        res += it; page += 1
        if len(it) < 500: break
    return res

def reference():
    ref = os.path.join(ROOT, "data", "reference")
    if NOW.weekday() != 0 and os.path.exists(os.path.join(ref, "durunubi_courses.json")):
        return
    save("reference/durunubi_courses.json", [{k: c.get(k) for k in ("crsKorNm", "crsDstnc", "crsTotlRqrmHour", "crsLevel", "sigun", "brdDiv", "crsSummary", "crsTourInfo", "gpxpath")} for c in paged("/B551011/Durunubi/courseList", C)])
    save("reference/gocamping.json", [{k: c.get(k) for k in ("facltNm", "lineIntro", "addr1", "induty", "doNm", "sigunguNm", "animalCmgCl", "homepage", "resveUrl")} for c in paged("/B551011/GoCamping/basedList", C)])
    save("reference/barrier_free.json", [{k: c.get(k) for k in ("title", "addr1", "areacode", "contentid", "contenttypeid")} for c in paged("/B551011/KorWithService2/areaBasedList2", C)])

# 산악예보 지점 — 2026-11-28 전수 조회로 확인한 114곳 (research/mtn_stations.json)
MTN = {1:"설악산(정상)", 3:"오대산(정상)", 4:"오대산(탐방센터)", 5:"치악산(정상)", 6:"치악산(구룡탐방센터)", 7:"태백산(정상)", 8:"아미산(정상)", 
       9:"광덕산(정상)", 10:"삼악산(정상)", 11:"팔봉산(정상)", 13:"가리왕산(정상)", 14:"청옥산(정상)", 15:"두타산(정상)", 16:"삽당령", 
       17:"진부령", 18:"한계령", 19:"원창고개", 20:"치악재", 21:"속사재", 22:"뱃재", 23:"광치령", 24:"황재", 26:"고사리재", 27:"진고개", 
       28:"어평재", 29:"마차재", 30:"통리재", 31:"문재", 32:"운두령", 33:"원동재", 34:"멧둔재", 35:"비행기재", 36:"느릅재", 37:"두문동재", 
       38:"너그니재", 39:"백복령", 40:"북한산(정상)", 42:"연인산(정상)", 43:"남한산성(정상)", 44:"수리산(정상)", 45:"천마산(정상)", 
       46:"명지산(정상)", 47:"도봉산(정상)", 48:"소요산(정상)", 49:"운악산(정상)", 50:"용문산(정상)", 51:"청계산(정상)", 52:"마니산(정상)", 
       53:"계룡산(정상)", 55:"칠갑산(정상)", 56:"광덕산(천안정상)", 57:"속리산(정상)", 59:"월악산(정상)", 61:"민주지산(정상)", 62:"월출산(정상)", 
       63:"월출산(관리사무소)", 64:"지리산(노고단대피소)", 65:"무등산(정상)", 67:"조계산(정상)", 68:"팔영산(정상)", 69:"천관산(정상)", 
       70:"두륜산(정상)", 71:"백운산(정상)", 72:"첨찰산(정상)", 75:"내장산(정상)", 77:"덕유산(정상)", 79:"대둔산(정상)", 80:"마이산(정상)", 
       81:"모악산(정상)", 82:"선운산", 83:"장안산(정상)", 84:"강천산(정상)", 85:"지리산(뱀사골)", 86:"지리산(정상)", 88:"가야산", 
       90:"가지산(정상)", 91:"연화산(정상)", 92:"신불산(정상)", 93:"화왕산(정상)", 94:"기백산(정상)", 95:"황매산(정상)", 97:"방어산(정상)", 
       98:"봉명산(정상)", 99:"호구산(정상)", 100:"천태산(정상)", 101:"대성산(정상)", 102:"무학산(정상)", 103:"장산(정상)", 104:"금정산(정상)", 
       105:"주왕산(정상)", 106:"주왕산(탐방안내소)", 107:"소백산(정상)", 108:"소백산(관리사무소)", 109:"청량산(정상)", 110:"문경새재(정상)", 
       111:"금오산(정상)", 112:"팔공산(정상)", 113:"비슬산(정상)", 114:"운문산(정상)", 115:"성인봉(정상)", 116:"백암산(정상)", 
       117:"토함산(정상)", 118:"한라산(정상)", 120:"백운산(포천)", 121:"화악산(중봉)", 122:"감악산", 123:"축령산", 124:"유명산", 
       125:"관악산", 126:"황석산", 127:"재약산", 128:"천성산", 129:"지리산(사량도)", 130:"미륵산"}

def mountain_weather():
    kk = os.environ.get("KMA_KEY", "")
    if not kk:
        print("skip mountain_weather (KMA_KEY missing)"); return
    now = datetime.datetime.utcnow() + datetime.timedelta(hours=9, minutes=-40)
    h = max([x for x in (2, 5, 8, 11, 14, 17, 20, 23) if x <= now.hour], default=None)
    if h is None:
        now -= datetime.timedelta(days=1); h = 23
    bd, bt = now.strftime("%Y%m%d"), f"{h:02d}00"
    # 114개 지점을 순차로 40초씩 기다리면 최악에 몇 시간이 걸린다(2026-11-28 실측 15분 초과).
    # 동시에 던지고 타임아웃·재시도를 줄인다. 한 지점이 죽어도 전체는 돈다.
    import concurrent.futures as _cf

    def _one(item, tmo=9, tries=2):
        n, name = item
        u = (f"https://apihub.kma.go.kr/api/typ08/getMountainWeather?mountainNum={n}"
             f"&base_date={bd}&base_time={bt}&authKey={kk}")
        err = "?"
        for _ in range(tries):
            try:
                raw = urllib.request.urlopen(u, timeout=tmo).read()
                try:
                    return n, name, json.loads(raw)
                except Exception:
                    return n, name, ("BAD", raw[:80].decode("utf-8", "ignore"))
            except Exception as e:
                err = f"{type(e).__name__}: {str(e)[:60]}"
                time.sleep(0.5)
        return n, name, ("ERR", err)

    out = []
    # 2026-12-06: 114곳 중 32곳만 들어오는데 조용히 넘어가고 있었다(§39 세 번째).
    # 설악산·한라산·북한산 등 사람들이 실제로 묻는 산이 전부 빠져 있었다.
    # 기상청 쪽이 지점마다 응답 속도가 크게 다르다 — 9초로는 52곳이 못 들어오고,
    # 전부 25초로 주면 14분 제한에 걸린다. 그래서 두 번에 나눈다.
    #   1차: 동시 12개 · 9초 — 빠른 지점을 쓸어 담는다
    #   2차: 1차에서 못 받은 것만 · 동시 16개 · 30초 — 느린 지점을 건진다
    why = {}
    with _cf.ThreadPoolExecutor(max_workers=12) as _ex:
        _res = list(_ex.map(_one, MTN.items()))
    slow = [(n, name) for n, name, d in _res if isinstance(d, tuple)]
    if slow:
        print(f"1차 {len(_res)-len(slow)}곳 · 느린 지점 {len(slow)}곳 다시 시도")
        with _cf.ThreadPoolExecutor(max_workers=16) as _ex:
            _again = list(_ex.map(lambda it: _one(it, tmo=30, tries=2), slow))
        got = {n: (n, nm, d) for n, nm, d in _again if not isinstance(d, tuple)}
        _res = [got.get(n, (n, nm, d)) for n, nm, d in _res]
        # 3차: 그래도 안 들어온 것만 45초로. 설악산이 2차까지 못 들어왔다(2026-12-06).
        still = [(n, nm) for n, nm, d in _res if isinstance(d, tuple)]
        if still:
            print(f"2차 뒤 남은 {len(still)}곳 45초로 재시도")
            with _cf.ThreadPoolExecutor(max_workers=16) as _ex:
                _third = list(_ex.map(lambda it: _one(it, tmo=45, tries=2), still))
            got3 = {n: (n, nm, d) for n, nm, d in _third if not isinstance(d, tuple)}
            _res = [got3.get(n, (n, nm, d)) for n, nm, d in _res]

    for n, name, d in _res:
        if isinstance(d, tuple):
            why[d[0] + " " + d[1][:40]] = why.get(d[0] + " " + d[1][:40], 0) + 1
            continue
        if not isinstance(d, list) or not d:
            why["빈 응답"] = why.get("빈 응답", 0) + 1
            continue
        days = {}
        for x in d:
            day = days.setdefault(x["fcstBase"], {})
            c, v = x["category"], (x["fcstValue"] or "").strip()
            if c in ("SRE", "SSE"):
                day[c.lower()] = v; continue
            try: f = float(v)
            except ValueError:
                if c in ("PCP", "SNO") and "없음" not in v: day.setdefault(c.lower(), v)
                continue
            if c == "TMP":
                day["tmin"] = min(day.get("tmin", f), f); day["tmax"] = max(day.get("tmax", f), f)
            elif c in ("WSD", "POP", "SKY"):
                day[c.lower() + "_max"] = max(day.get(c.lower() + "_max", f), f)
        out.append({"no": n, "name": name, "station": d[0]["stn_nm"], "alt": d[0]["alt"], "days": days})
    print(f"산악예보 {len(out)}/{len(MTN)}곳")
    for k, v in sorted(why.items(), key=lambda kv: -kv[1]):
        print(f"   빠진 이유 {v:>3}곳  {k}")
    if len(out) < len(MTN) * 0.6:
        print(f"::error::산악예보가 {len(out)}/{len(MTN)}곳밖에 안 들어왔다 — "
              f"설악산·한라산 등 주요 산이 빠졌을 수 있다")
    # 2026-12-09: 적게 받은 회차가 많이 받은 회차를 덮어쓰고 있었다.
    # fetch-data 가 101곳을 받아 놨는데 뉴스 빌드가 64곳으로 덮어 한라산·덕유산이
    # 사라졌다. 같은 날 자료면 합친다 — 이번에 못 받은 지점은 있던 것을 남긴다.
    try:
        _old = json.load(open(os.path.join(ROOT, "data", "latest", "mountain_weather.json"),
                              encoding="utf-8"))["data"]
        if str(_old.get("base", ""))[:8] == bd:
            _have = {m["name"] for m in out}
            _kept = [m for m in _old.get("mountains", []) if m["name"] not in _have]
            if _kept:
                print(f"이번에 못 받은 {len(_kept)}곳은 같은 날 앞 회차 자료를 남긴다")
                out = out + _kept
    except Exception:
        pass
    print(f"저장 {len(out)}곳")
    save("latest/mountain_weather.json", {"base": bd + bt, "note": "기상청 산악예보(정상부). wsd m/s, pop %, sky 1맑음 3구름많음 4흐림", "mountains": out})

if __name__ == "__main__":
    if not K:
        raise SystemExit("DATA_GO_KR_KEY missing")
    for f in (festivals, festivals_std, weather, mountain_weather, congestion, reference):
        try: f()
        except Exception as e: print("ERROR", f.__name__, e)
