# -*- coding: utf-8 -*-
import re, json, sys
sys.path.append('..')
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider: pass
import requests
from urllib.parse import quote

class Spider(BaseSpider):
    def getName(self): return "黑骚视频"
    def init(self, extend=""):
        self.host = "https://hsspherelabebit.site"
        self.headers = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15", "Referer": self.host + "/"}
        self.cats = [("42","国产自拍"),("34","中文字幕"),("32","日本无码"),("54","三级伦理"),("38","欧美无码"),("30","SM系列"),("46","萝莉系列"),("28","人妖系列"),("22","女同系列")]
    def _get(self, url):
        return requests.get(url, headers=self.headers, timeout=15).text
    def _items(self, html):
        out, seen = [], set()
        for m in re.finditer(r'href="/index\.php/vod/play/id/(\d+)/sid/\d+/nid/\d+\.html"\s+title="([^"]*)">\s*<img[^>]*src="([^"]*)"', html):
            vid, name, pic = m.groups()
            if vid in seen: continue
            seen.add(vid)
            out.append({"vod_id": vid, "vod_name": name, "vod_pic": pic, "vod_remarks": ""})
        return out
    def _pagecount(self, html):
        pages = [int(p) for p in re.findall(r'/page/(\d+)\.html', html)]
        return max(pages) if pages else 1
    def homeContent(self, filter):
        html = self._get(self.host + "/")
        return {"class": [{"type_id": i, "type_name": n} for i, n in self.cats], "list": self._items(html)}
    def homeVideoContent(self):
        return {"list": self._items(self._get(self.host + "/"))}
    def categoryContent(self, tid, pg, filter, extend):
        url = f"{self.host}/index.php/vod/type/id/{tid}/page/{pg}.html" if int(pg) > 1 else f"{self.host}/index.php/vod/type/id/{tid}.html"
        html = self._get(url)
        lst = self._items(html)
        return {"list": lst, "page": int(pg), "pagecount": self._pagecount(html), "limit": len(lst), "total": self._pagecount(html) * max(len(lst),1)}
    def detailContent(self, ids):
        vid = str(ids[0])
        html = self._get(f"{self.host}/index.php/vod/play/id/{vid}/sid/1/nid/1.html")
        m = re.search(r'player_aaaa\s*=\s*(\{.*?\})\s*</script>', html, re.S)
        name, url = vid, ""
        if m:
            d = json.loads(m.group(1))
            name = d.get("vod_data", {}).get("vod_name", vid)
            url = d.get("url", "")
        pic = ""
        pm = re.search(r'property="og:image"\s+content="([^"]*)"', html)
        if pm: pic = pm.group(1)
        return {"list": [{"vod_id": vid, "vod_name": name, "vod_pic": pic,
                          "vod_play_from": "黑骚", "vod_play_url": f"播放${vid}"}]}
    def searchContent(self, key, quick, pg=1):
        url = f"{self.host}/index.php/vod/search/wd/{quote(key)}.html"
        if int(pg) > 1:
            url = f"{self.host}/index.php/vod/search/page/{pg}/wd/{quote(key)}.html"
        html = self._get(url)
        lst = self._items(html)
        return {"list": lst, "page": int(pg), "pagecount": self._pagecount(html)}
    def playerContent(self, flag, id, vipFlags):
        html = self._get(f"{self.host}/index.php/vod/play/id/{id}/sid/1/nid/1.html")
        m = re.search(r'player_aaaa\s*=\s*(\{.*?\})\s*</script>', html, re.S)
        if m:
            url = json.loads(m.group(1)).get("url", "")
            if url.startswith("http"):
                return {"parse": 0, "playUrl": "", "url": url, "header": {"Referer": self.host + "/", "User-Agent": self.headers["User-Agent"]}}
        return {"parse": 1, "playUrl": "", "url": f"{self.host}/index.php/vod/play/id/{id}/sid/1/nid/1.html", "header": {}}
    def proxy(self, params): return None
    def liveContent(self, url): return {"parse": 0, "playUrl": "", "url": url}
