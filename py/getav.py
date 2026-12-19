# coding=utf-8
# GetAV (getav.co) - categories paged classes + genres, search, HLS direct
# Playback: detail RSC videoSources -> deliveries index.txt (HLS, mpegurl)
# raw_* = original, uc-u_* = AI uncensored. Cover thumb avif -> cover jpg.
import re, html, urllib.parse, requests
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider: pass

HOSTS = ("https://getav.co", "https://getav.net")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
BAD = (".invalid", "placeholder", "advert", "banner", "casino", "betting", "camsk")
# key, name, path-template, paged-class pages
CATS = (
    ("latest", "最新", "/zh/latest?sort=uploadDate&page={p}", 30),
    ("hot", "热门", "/zh/hot?page={p}", 20),
    ("censored", "有码", "/zh/censored?page={p}", 30),
    ("uncensored", "无码", "/zh/uncensored?page={p}", 20),
    ("aiuc", "AI去码", "/zh/censored?source=uc&sort=latest&page={p}", 20),
    ("subtitle", "字幕", "/zh/subtitle?type=refined&page={p}", 20),
    ("4k", "4K", "/zh/4k?page={p}", 20),
    ("new", "新片上市", "/zh/new-releases?page={p}", 20),
)
GENRES = ((148,"内射"),(1,"巨乳"),(35,"已婚妇女"),(24,"出轨"),(250,"白天出轨"),
    (43,"荡妇"),(187,"熟女"),(3,"多P"),(18,"苗条"),(229,"淫乱真实"),(28,"口交"),
    (16,"潮吹"),(25,"剧情"),(8,"乳交"),(36,"女上位"),(27,"花痴"),(247,"企划"),
    (59,"颜射"),(601,"戏剧"),(157,"4小时以上"),(11,"高潮"),(12,"姐姐"),(238,"接吻"),
    (31,"白领女性"),(22,"通奸"),(20,"连裤袜"),(233,"素人作品"),(253,"美乳"),
    (29,"乳房"),(230,"大屁股"),(258,"流汗"),(69,"屁股"),(79,"恋腿癖"),(61,"母亲"),
    (54,"巨臀"),(73,"乱交"),(21,"女教师"),(239,"妹妹"),(100,"汗流浃背"),(57,"制服"))

class Spider(BaseSpider):
    def getName(self): return "GetAV"
    def init(self, extend=""):
        self.host = HOSTS[0]
        self.session = requests.Session()
        self.headers = {"User-Agent": UA, "Referer": HOSTS[0] + "/zh/",
                        "Accept": "text/html,application/xhtml+xml",
                        "Accept-Language": "zh-CN,zh;q=0.9"}
        self.cache = {}
    def isVideoFormat(self, url):
        u = (url or "").lower()
        return ".m3u8" in u or ("deliveries" in u and "index.txt" in u)
    def manualVideoCheck(self): return False
    def _get(self, path):
        if path in self.cache: return self.cache[path]
        t = ""
        for host in HOSTS:
            try:
                r = self.session.get(host + path, headers=self.headers, timeout=20)
                r.encoding = "utf-8"
                if r.status_code < 400 and len(r.text) > 5000 and "/zh/videos/" in r.text or (r.status_code < 400 and "videoSources" in r.text):
                    t = r.text; self.host = host; break
            except Exception:
                pass
        self.cache[path] = t
        return t
    def _txt(self, s):
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html.unescape(s or ""))).strip()
    def _pic(self, u):
        u = html.unescape(u or "").split("?")[0]
        # thumb avif -> full cover jpg (Yingxia avif support unreliable)
        u = re.sub(r"/images/cover/thumb/([^/]+)_thumb\.avif$", r"/images/cover/\1.jpg", u)
        return u
    def _videos(self, text):
        out, seen = [], set()
        # RSC payload: all items (HTML cards only first 5 eager, rest skeleton)
        for m in re.finditer(r'\\"id\\":\\"([A-Za-z0-9][A-Za-z0-9-]*)\\",\\"title\\":\\"(.+?)\\",\\"(?:img|localImg)\\":(?:null|\\"[^\\"]*\\")(?:,\\"(?:img|localImg)\\":(?:null|\\"([^\\"]*)\\"))?', text or ""):
            code, title = m.group(1).lower(), self._txt(m.group(2).replace('\\"', '"'))
            img = m.group(3) or ""
            if not img:
                lm = re.search(r'\\"localImg\\":\\"([^\\"]*)\\"', text[m.start():m.start() + 500])
                img = lm.group(1) if lm else ""
            if code in seen or not title: continue
            pic = img if img.startswith("http") else "https://static.worldstatic.com" + img if img.startswith("/") else ""
            if any(x in pic.lower() for x in BAD): continue
            seen.add(code)
            tail = text[m.end():m.end() + 600]
            dur = re.search(r'\\"durationFormatted\\":\\"([\d:]+)', tail)
            sub = re.search(r'\\"subtitleLanguages\\":\[([^\]]*)\]', tail)
            remark = " ".join(x for x in [("字幕" if sub and "zh" in sub.group(1) else ""),
                                          (dur.group(1) if dur else "")] if x)
            out.append({"vod_id": code, "vod_name": title,
                        "vod_pic": pic + "@User-Agent=" + urllib.parse.quote(UA) if pic else "",
                        "vod_remarks": remark})
        if out: return out
        # fallback: HTML cards
        for m in re.finditer(r'href="/zh/videos/([a-z0-9][a-z0-9-]*)"[\s\S]{0,600}?<img src="([^"]+)" alt="([^"]+)"', text or ""):
            code, pic, title = m.group(1), self._pic(m.group(2)), self._txt(m.group(3))
            if code in seen or not title or any(x in pic.lower() for x in BAD): continue
            seen.add(code)
            out.append({"vod_id": code, "vod_name": title, "vod_pic": pic + "@User-Agent=" + urllib.parse.quote(UA) if pic else "", "vod_remarks": ""})
        return out
    def homeContent(self, filter=False):
        classes = []
        for k, n, _tpl, pages in CATS:
            classes += [{"type_id": f"{k}:{i}", "type_name": f"{n}·第{i}页"}
                        for i in range(1, pages + 1)]
        classes += [{"type_id": f"genre:{gid}", "type_name": f"题材·{n}"}
                    for gid, n in GENRES]
        return {"class": classes,
                "list": self._videos(self._get("/zh/latest?sort=uploadDate&page=1"))[:24],
                "filters": {}}
    def homeVideoContent(self):
        return {"list": self._videos(self._get("/zh/latest?sort=uploadDate&page=1"))[:24]}
    def categoryContent(self, tid, pg, filter=False, extend=None):
        tid = str(tid); pg = int(pg or 1)
        if tid.startswith("genre:"):
            gid = tid.split(":", 1)[1]
            path, page = f"/zh/genres/{gid}?page={pg}", pg
        else:
            k, _, p = tid.partition(":")
            page = int(p or pg or 1)
            tpl = next((t for kk, _n, t, _pg in CATS if kk == k), CATS[0][2])
            path = tpl.format(p=page)
        vids = self._videos(self._get(path))
        return {"list": vids, "page": page,
                "pagecount": page + (1 if vids else 0),
                "limit": len(vids) or 40, "total": 99999}
    def detailContent(self, ids):
        code = str(ids[0]).strip("/").split("/")[-1].lower()
        text = self._get(f"/zh/videos/{code}")
        tm = re.search(r"<title>([^<]+)</title>", text)
        title = self._txt(tm.group(1)) if tm else code.upper()
        title = re.sub(r"\s*\|\s*GetAV\s*$", "", title)
        title = re.sub(r"^\[[^\]]*\]\s*", "", title)
        picm = re.search(r'property="og:image" content="([^"]+)"', text) or \
               re.search(r'https://static\.worldstatic\.com/images/cover/[^"\']+\.jpg', text)
        pic = ""
        if picm:
            pic = picm.group(1) if picm.lastindex else picm.group(0)
        # actors / studio / date from SSR text
        plain = self._txt(re.sub(r"<script[\s\S]*?</script>", "", text))
        actor = ""
        am = re.search(r"分享演员(.+?)发行日期", plain)
        if am: actor = am.group(1)
        date = re.search(r"发行日期\s*:\s*([\d-]+)", plain)
        studio = re.search(r"片商\s*:\s*(\S+(?:\s\S+)?)\s+发行商", plain)
        # videoSources in RSC escaped JSON
        srcs = []
        for typ, url in re.findall(r'\\"type\\":\\"([^\\"]+)\\",\\"url\\":\\"([^\\"]+)', text):
            url = url.replace("\\u0026", "&").replace("\\/", "/")
            if "deliveries" in url and (typ, url) not in srcs:
                srcs.append((typ, url))
        def lines(prefix):
            sel = [(t, u) for t, u in srcs if t.startswith(prefix)]
            sel.sort(key=lambda x: -int(re.search(r"(\d+)p", x[0]).group(1)) if re.search(r"(\d+)p", x[0]) else 0)
            out = []
            for t, u in sel:
                q = re.search(r"(\d+p)", t)
                out.append(f"{q.group(1) if q else t}${u}")
            return out
        groups, names = [], []
        raw, uc = lines("raw_"), lines("uc-")
        if raw: groups.append("#".join(raw)); names.append("GetAV原版")
        if uc: groups.append("#".join(uc)); names.append("AI去码")
        if not groups:  # other source types
            others = [f"{t}${u}" for t, u in srcs]
            if others: groups, names = ["#".join(others)], ["GetAV"]
        if not groups:
            groups, names = [f"播放${self.host}/zh/videos/{code}"], ["GetAV"]
        return {"list": [{"vod_id": code, "vod_name": title, "vod_pic": pic + "@User-Agent=" + urllib.parse.quote(UA) if pic else "",
                          "vod_actor": actor,
                          "vod_director": studio.group(1) if studio else "",
                          "vod_year": date.group(1) if date else "",
                          "vod_remarks": code.upper(),
                          "vod_play_from": "$$$".join(names),
                          "vod_play_url": "$$$".join(groups),
                          "vod_content": title}]}
    def playerContent(self, flag, id, vipFlags=None):
        if "deliveries" in id or ".m3u8" in id:
            return {"parse": 0, "url": id,
                    "header": {"User-Agent": UA, "Referer": self.host + "/"}}
        return {"parse": 1, "url": id, "header": {"User-Agent": UA}}
    def searchContent(self, key, quick=False, pg=1):
        pg = int(pg or 1)
        path = "/zh/search?q=" + urllib.parse.quote(key) + f"&page={pg}"
        text = self._get(path)
        vids = self._videos(text)
        return {"list": vids, "page": pg,
                "pagecount": pg + 1 if len(vids) >= 24 else pg,
                "limit": len(vids) or 24, "total": 9999}
    def searchContentPage(self, key, quick, pg):
        return self.searchContent(key, quick, pg)
