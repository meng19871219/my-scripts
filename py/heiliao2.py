# coding=utf-8
# Heiliao (heiliao.com via hlgw09.com gateway) - categories, paged classes
import re, html, urllib.parse, requests
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider: pass

HOSTS = ("https://heiliao.com", "https://czgn3.qlqhpiyn.cc", "https://ips01.kgzotnqn.cc")
UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
BAD = (".invalid", "placeholder", "advert", "banner", "casino", "betting")
CATS = (("hlcg", "最新黑料", 30), ("jrrs", "今日热瓜", 10), ("jqrm", "热门黑料", 20),
        ("lsdg", "经典黑料", 20), ("xycg", "校园黑料", 20), ("fczq", "反差专区", 20),
        ("whhl", "网红黑料", 20))

class Spider(BaseSpider):
    def getName(self): return "黑料网"
    def init(self, extend=""):
        self.host = HOSTS[0]
        self.session = requests.Session()
        self.headers = {"User-Agent": UA, "Referer": HOSTS[0] + "/", "Accept-Language": "zh-CN,zh;q=0.9"}
        self.cache = {}
    def _get(self, path):
        if path in self.cache: return self.cache[path]
        t = ""
        for host in HOSTS:
            try:
                r = self.session.get(host + path, headers=self.headers, timeout=20)
                r.encoding = "utf-8"
                if r.status_code < 400 and len(r.text) > 5000:
                    t = r.text; self.host = host; break
            except Exception:
                pass
        self.cache[path] = t
        return t
    def _txt(self, s):
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html.unescape(s or ""))).strip()
    def _videos(self, text):
        out, seen = [], set()
        for m in re.finditer(r'href="(/archives/(\d+)/)"[\s\S]{0,900}?<h3 class="title">([^<]+)</h3>[\s\S]{0,600}?z-image-loader-url="([^"]+)"', text or ""):
            vid, title, pic = m.group(2), self._txt(m.group(3)), html.unescape(m.group(4))
            if vid in seen or not title or any(x in pic.lower() for x in BAD): continue
            seen.add(vid)
            out.append({"vod_id": vid, "vod_name": title, "vod_pic": pic + "@Referer=https://heiliao.com/@User-Agent=" + urllib.parse.quote(UA), "vod_remarks": ""})
        return out
    def homeContent(self, filter=False):
        classes = []
        for k, n, pages in CATS:
            classes += [{"type_id": f"{k}:{i}", "type_name": f"{n}·第{i}页"} for i in range(1, pages + 1)]
        return {"class": classes, "list": self._videos(self._get("/hlcg/"))[:24], "filters": {}}
    def homeVideoContent(self):
        return {"list": self._videos(self._get("/hlcg/"))[:24]}
    def categoryContent(self, tid, pg, filter=False, extend=None):
        k, _, page = str(tid).partition(":")
        page = int(page or pg or 1)
        path = f"/{k}/" if page <= 1 else f"/{k}/page/{page}/"
        vids = self._videos(self._get(path))
        return {"list": vids, "page": page, "pagecount": page + (1 if vids else 0),
                "limit": len(vids) or 24, "total": 9999}
    def detailContent(self, ids):
        vid = str(ids[0]).strip("/")
        vid = vid.split("/")[-1]
        text = self._get(f"/archives/{vid}/")
        tm = re.search(r"<title>([^<]+)</title>", text)
        title = self._txt(tm.group(1)).split(" - ")[0] if tm else vid
        picm = re.search(r'z-image-loader-url="([^"]+)"', text)
        urls = []
        for m in re.finditer(r'https:\\/\\/[^"]+?\.m3u8[^"]*', text):
            u = m.group(0).replace("\\/", "/")
            u = html.unescape(u)
            if u not in urls: urls.append(u)
        # group by video hash: first hash = main video lines
        groups = {}
        for u in urls:
            h = re.search(r"/([0-9a-f]{32})/", u)
            groups.setdefault(h.group(1) if h else u, []).append(u)
        lines = []
        for i, (h, us) in enumerate(groups.items()):
            for j, u in enumerate(us[:3]):
                lines.append(f"视频{i+1}线路{j+1}${u}")
        if not lines:
            lines = [f"播放${self.host}/archives/{vid}/"]
        return {"list": [{"vod_id": vid, "vod_name": title,
                          "vod_pic": (html.unescape(picm.group(1)) + "@Referer=https://heiliao.com/@User-Agent=" + urllib.parse.quote(UA)) if picm else "",
                          "vod_play_from": "黑料网", "vod_play_url": "#".join(lines),
                          "vod_content": ""}]}
    def playerContent(self, flag, id, vipFlags=None):
        if ".m3u8" in id:
            return {"parse": 0, "url": id, "header": {"User-Agent": UA, "Referer": self.host + "/"}}
        return {"parse": 1, "url": id, "header": {"User-Agent": UA}}
    def searchContent(self, key, quick=False, pg=1):
        path = "/?s=" + urllib.parse.quote(key)
        return {"list": self._videos(self._get(path)), "page": 1}
