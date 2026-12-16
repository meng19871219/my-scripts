# coding=utf-8
# Tizam (big.tizam.ru) Marc Dorcel + Made in France + stockings, paged classes, English titles
import re, html, urllib.parse, requests
from concurrent.futures import ThreadPoolExecutor
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider: pass

HOST = "https://big.tizam.ru"
UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
BAD = ("doubleclick", "exoclick", "trafficjunky", "juicyads", "stripchat", "chaturbate",
       "magsrv", ".invalid", "placeholder", "blank.", "loading", "advert", "banner", "casino", "betting")
SERIES = (("marc", "MarcDorcel", "marc_dorcel", 10),
          ("france", "法国制造", "made_in_france", 1),
          ("stockings", "丝袜", "chulki", 10))

class Spider(BaseSpider):
    def getName(self): return "Tizam Marc"
    def init(self, extend=""):
        self.host = HOST
        self.session = requests.Session()
        self.headers = {"User-Agent": UA, "Referer": HOST + "/", "Accept-Language": "en-US,en;q=0.9"}
        self.cache = {}
        self.titles = {}
    def _get(self, url, timeout=20):
        if url in self.cache: return self.cache[url]
        t = ""
        try:
            r = self.session.get(url, headers=self.headers, timeout=timeout, allow_redirects=True)
            r.encoding = "utf-8"
            if r.status_code < 400: t = r.text
        except Exception:
            pass
        self.cache[url] = t
        return t
    def _abs(self, u):
        u = html.unescape((u or "").strip())
        if u.startswith("//"): return "https:" + u
        return urllib.parse.urljoin(self.host + "/", u)
    def _txt(self, s):
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html.unescape(s or ""))).strip()
    def _english(self, item):
        url = item["vod_id"]
        if url in self.titles:
            item["vod_name"] = self.titles[url]
            return item
        text = self._get(url, timeout=12)
        m = re.search(r'h1_content">([^<]+)', text)
        name = item["vod_name"]
        if m:
            h = self._txt(m.group(1))
            if " / " in h:
                name = re.sub(r"\s*-\s*\d{4}\s*г\.?\s*$", "", h.split(" / ", 1)[1]).strip() or name
        self.titles[url] = name
        item["vod_name"] = name
        if not item.get("vod_pic"):
            pm = re.search(r'property=["\']og:image["\'][^>]+content=["\']([^"\']+)', text, re.I) or \
                re.search(r'<img[^>]+src="(/images/cms/[^"]+)"', text)
            if pm: item["vod_pic"] = self._abs(pm.group(1))
        return item
    def _videos(self, text, english=True):
        out, seen = [], set()
        for m in re.finditer(r'<li[^>]*class="photo_album">([\s\S]*?)</li>', text or "", re.I):
            b = m.group(1)
            am = re.search(r'photo_album_title"><a href="([^"]+)">([^<]+)</a>', b)
            im = re.search(r'<img[^>]+src="([^"]+)"', b)
            if not am or not im: continue
            href = self._abs(am.group(1))
            if href in seen: continue
            pic = self._abs(im.group(1))
            if any(x in pic.lower() for x in BAD): continue
            seen.add(href)
            out.append({"vod_id": href, "vod_name": self._txt(am.group(2)),
                        "vod_pic": pic, "vod_remarks": ""})
        if english and out:
            with ThreadPoolExecutor(max_workers=16) as ex:
                out = list(ex.map(self._english, out))
        return out
    def _tag_url(self, tag, page):
        base = f"{self.host}/tags/{tag}/"
        return base if page <= 1 else f"{base}?p={page - 1}"
    def homeContent(self, filter=False):
        classes = []
        for key, name, _tag, pages in SERIES:
            if pages == 1:
                classes.append({"type_id": f"{key}:1", "type_name": name})
            else:
                classes += [{"type_id": f"{key}:{i}", "type_name": f"{name}·第{i}页"}
                            for i in range(1, pages + 1)]
        return {"class": classes,
                "list": self._videos(self._get(self._tag_url("marc_dorcel", 1)))[:15],
                "filters": {}}
    def homeVideoContent(self):
        return {"list": self._videos(self._get(self._tag_url("marc_dorcel", 1)))[:15]}
    def categoryContent(self, cid, pg=1, filter=False, ext=None):
        cid = str(cid or "marc:1")
        key, _, p = cid.partition(":")
        page = int(p or pg or 1)
        tag, pages = "marc_dorcel", 10
        for k, _name, t, n in SERIES:
            if k == key: tag, pages = t, n
        page = min(max(page, 1), pages)
        items = self._videos(self._get(self._tag_url(tag, page)))
        return {"page": page, "pagecount": pages, "limit": len(items) or 30,
                "total": pages * 30, "list": items}
    def detailContent(self, ids):
        did = self._abs(str(ids[0] or ""))
        text = self._get(did)
        name = ""
        m = re.search(r'h1_content">([^<]+)', text)
        if m:
            h = self._txt(m.group(1))
            name = re.sub(r"\s*-\s*\d{4}\s*г\.?\s*$", "",
                          h.split(" / ", 1)[1] if " / " in h else h).strip()
        pic = ""
        m = re.search(r'property=["\']og:image["\'][^>]+content=["\']([^"\']+)', text, re.I) or \
            re.search(r'<img[^>]+src="(/images/cms/[^"]+)"', text)
        if m: pic = self._abs(m.group(1))
        return {"list": [{"vod_id": did, "vod_name": name or "Tizam", "vod_pic": pic,
                          "vod_remarks": "", "vod_content": name,
                          "vod_play_from": "Tizam", "vod_play_url": "播放$" + did}]}
    def searchContentPage(self, key, quick, pg):
        page = int(pg or 1); key = str(key or "").strip()
        if not key:
            return {"list": [], "page": page, "pagecount": 1, "limit": 30, "total": 0}
        q = urllib.parse.quote(key)
        text = self._get(f"{self.host}/search/search_do/?search_string={q}")
        items = self._videos(text)
        if not items:
            out, seen = [], set()
            for href, title in re.findall(
                    r'<strong class="serial">\d+\.\s*</strong><a[^>]+href="(/[^"]+/)"[^>]*>([^<]+)</a>',
                    text):
                if href in seen or href.startswith(("/tags/", "/categories/")) and href.count("/") < 4:
                    continue
                seen.add(href)
                out.append({"vod_id": self._abs(href), "vod_name": self._txt(title),
                            "vod_pic": "", "vod_remarks": ""})
            items = out[:30]
            with ThreadPoolExecutor(max_workers=16) as ex:
                items = list(ex.map(self._english, items))
        return {"list": items, "page": page, "pagecount": 9999,
                "limit": len(items) or 30, "total": 9999}
    def searchContent(self, key, quick=False, pg="1"):
        return self.searchContentPage(key, quick, pg)
    def playerContent(self, flag, id, vipFlags=None):
        url = str(id or "")
        if "$" in url: url = url.split("$", 1)[-1]
        text = html.unescape(self._get(url)).replace("\\/", "/")
        m = re.search(r'directplayer\.html\?url=([^"\']+)', text)
        if m:
            play = urllib.parse.unquote(m.group(1))
            if re.search(r"\.(mp4|m3u8)(\?|$)", play, re.I) and not any(x in play.lower() for x in BAD):
                return {"parse": 0, "playUrl": "", "url": play,
                        "header": {"User-Agent": UA, "Referer": self.host + "/"}}
        for u in re.findall(r'["\'](https?://[^"\']+\.(?:m3u8|mp4)(?:\?[^"\']*)?)["\']', text, re.I):
            u = html.unescape(u).strip()
            if any(x in u.lower() for x in BAD): continue
            return {"parse": 0, "playUrl": "", "url": u, "header": self.headers}
        return {"parse": 1, "playUrl": "", "url": url, "header": self.headers}
