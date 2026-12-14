# coding=utf-8
# KoreanPornMovie - full site (latest/category/all tags/actors) + separate stockings category
import re, html, urllib.parse, requests
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider: pass

HOST = "https://koreanpornmovie.com"
UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
BAD = ("doubleclick","exoclick","trafficjunky","juicyads","stripchat","chaturbate","magsrv",".invalid","placeholder","blank.","loading","advert","banner","casino","betting")
STOCKING_TAGS = ("stockings", "stocking", "pantyhose", "nylon")
PAGE_SIZE = 24

class Spider(BaseSpider):
    def getName(self): return "KoreanPornMovie"
    def init(self, extend=""):
        self.host = HOST
        self.session = requests.Session()
        self.headers = {"User-Agent": UA, "Referer": HOST + "/", "Accept-Language": "en-US,en;q=0.9"}
        self.cache = {}
        self._stockings = None
    def _get(self, url):
        if url in self.cache: return self.cache[url]
        try:
            r = self.session.get(url, headers=self.headers, timeout=20, allow_redirects=True)
            r.encoding = "utf-8"
            t = r.text if r.status_code < 400 else ""
            if "window.location.reload" in t and "<article" not in t: t = ""
        except Exception:
            t = ""
        self.cache[url] = t
        return t
    def _abs(self, u):
        u = html.unescape((u or "").strip())
        if u.startswith("//"): return "https:" + u
        return urllib.parse.urljoin(self.host + "/", u)
    def _txt(self, s):
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html.unescape(s or ""))).strip()
    def _pic(self, block):
        m = re.search(r'data-main-thumb=["\']([^"\']+)', block, re.I)
        cands = [m.group(1)] if m else []
        for k in ("data-original","data-src","data-lazy-src","src"):
            m = re.search(r'<img[^>]+%s=["\']([^"\']+)' % k, block, re.I)
            if m: cands.append(m.group(1))
        for u in cands:
            u = u.split(",")[0].split()[0].strip()
            if u and not any(x in u.lower() for x in BAD):
                return self._abs(u)
        return ""
    def _videos(self, text):
        out, seen = [], set()
        blocks = re.findall(r'<article[^>]*>.*?</article>', text or "", re.S | re.I)
        for b in blocks:
            if any(x in b.lower() for x in ("exoclick","stripchat","chaturbate","casino")): continue
            m = re.search(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*title=["\']([^"\']*)["\']', b, re.I) or \
                re.search(r'<a[^>]+href=["\']([^"\']+)["\']', b, re.I)
            if not m: continue
            href = self._abs(m.group(1))
            title = self._txt(m.group(2)) if m.lastindex and m.lastindex >= 2 else ""
            # actor entries on /actors/ listing
            if "/actor/" in href:
                if href in seen: continue
                pic = self._pic(b)
                if not title or not pic: continue
                seen.add(href)
                out.append({"vod_id": "actor:" + href, "vod_name": title, "vod_pic": pic, "vod_remarks": "演员"})
                continue
            hl = href.lower()
            if any(x in hl for x in ("/tag/","/tags/","/category/","/actors/","/page/","javascript:")): continue
            if "koreanpornmovie.com" not in hl: continue
            if href in seen or href.rstrip("/") == self.host: continue
            if not title:
                mm = re.search(r'<header[^>]*>[\s\S]*?<span>([\s\S]*?)</span>', b, re.I) or re.search(r'alt=["\']([^"\']+)["\']', b, re.I)
                title = self._txt(mm.group(1)) if mm else ""
            title = re.sub(r'\.mp4$', '', title, flags=re.I)
            pic = self._pic(b)
            if not title or len(title) < 3 or not pic: continue
            seen.add(href)
            rm = re.search(r'class=["\']duration["\'][^>]*>(?:<[^>]+>)*\s*(\d{1,2}:\d{2}(?::\d{2})?)', b, re.I)
            out.append({"vod_id": href, "vod_name": title, "vod_pic": pic, "vod_remarks": rm.group(1) if rm else ""})
        return out
    def _stocking_items(self):
        if self._stockings is not None: return self._stockings
        out, seen = [], set()
        for slug in STOCKING_TAGS:
            for it in self._videos(self._get(f"{self.host}/tag/{slug}/")):
                if it["vod_id"] not in seen:
                    seen.add(it["vod_id"]); it = dict(it); it["vod_remarks"] = it.get("vod_remarks") or "丝袜"
                    out.append(it)
        self._stockings = out
        return out
    def _all_tags(self):
        text = self._get(self.host + "/tags/")
        tags, seen = [], set()
        for _u, slug, n in re.findall(r'<a[^>]+href=["\'](https://koreanpornmovie\.com/tag/([^/"\']+)/)["\'][^>]*>([^<]+)</a>', text, re.I):
            name = self._txt(n)
            if slug in seen or slug in STOCKING_TAGS: continue
            seen.add(slug); tags.append((slug, name or slug))
        return tags
    def homeContent(self, filter=False):
        classes = []
        # separate stockings category, one class per page with previews
        n = max(1, (len(self._stocking_items()) + PAGE_SIZE - 1) // PAGE_SIZE)
        for i in range(1, n + 1):
            classes.append({"type_id": f"stockings:{i}", "type_name": f"丝袜·第{i}页"})
        classes.append({"type_id": "home", "type_name": "最新"})
        classes.append({"type_id": "category:korean", "type_name": "Korean"})
        for i in range(1, 32):
            classes.append({"type_id": f"actors:{i}", "type_name": f"演员·第{i}页"})
        for slug, name in self._all_tags():
            classes.append({"type_id": "tag:" + slug, "type_name": name})
        return {"class": classes, "list": self._videos(self._get(self.host + "/"))[:PAGE_SIZE], "filters": {}}
    def homeVideoContent(self):
        return {"list": self._videos(self._get(self.host + "/"))[:PAGE_SIZE]}
    def _paged_url(self, base, page):
        if page <= 1: return base
        return base.rstrip("/") + f"/page/{page}/"
    def categoryContent(self, cid, pg=1, filter=False, ext=None):
        cid = str(cid or "home"); page = int(pg or 1)
        if cid.startswith("stockings:"):
            p = int(cid.split(":", 1)[1] or 1)
            items = self._stocking_items()
            total_pages = max(1, (len(items) + PAGE_SIZE - 1) // PAGE_SIZE)
            chunk = items[(p - 1) * PAGE_SIZE:p * PAGE_SIZE]
            return {"page": p, "pagecount": total_pages, "limit": PAGE_SIZE, "total": len(items), "list": chunk}
        if cid.startswith("actors:"):
            p = int(cid.split(":", 1)[1] or 1)
            url = self._paged_url(self.host + "/actors/", p)
            items = self._videos(self._get(url))
            return {"page": p, "pagecount": 31, "limit": len(items) or 32, "total": 9999, "list": items}
        if cid == "home":
            url = self.host + "/" if page <= 1 else f"{self.host}/page/{page}/"
        elif cid.startswith("tag:"):
            url = self._paged_url(f"{self.host}/tag/{cid[4:]}/", page)
        elif cid.startswith("category:"):
            url = self._paged_url(f"{self.host}/category/{cid[9:]}/", page)
        else:
            url = self._paged_url(self._abs(cid), page)
        text = self._get(url)
        items = self._videos(text)
        pages = [int(x) for x in re.findall(r'/page/(\d+)/', text)]
        return {"page": page, "pagecount": max(pages) if pages else page, "limit": len(items) or PAGE_SIZE, "total": 9999, "list": items}
    def detailContent(self, ids):
        did = str(ids[0] or "")
        if did.startswith("actor:"):
            url = self._abs(did[6:])
            items = self._videos(self._get(url))
            name = urllib.parse.unquote(url.rstrip("/").split("/")[-1]).replace("-", " ").title()
            eps = "#".join(f"{it['vod_name']}${it['vod_id']}" for it in items) or ("播放$" + url)
            return {"list": [{"vod_id": did, "vod_name": name, "vod_pic": items[0]["vod_pic"] if items else "",
                              "vod_actor": name, "vod_remarks": "演员", "vod_content": name,
                              "vod_play_from": "KoreanPornMovie", "vod_play_url": eps}]}
        did = self._abs(did)
        text = self._get(did)
        name = ""
        m = re.search(r'property=["\']og:title["\'][^>]+content=["\']([^"\']+)', text, re.I) or re.search(r"<h1[^>]*>([\s\S]*?)</h1>", text, re.I)
        if m: name = re.sub(r'\s*\|\s*Korean Porn.*$', '', self._txt(m.group(1)))
        name = re.sub(r'\.mp4$', '', name, flags=re.I)
        pic = ""
        m = re.search(r'property=["\']og:image["\'][^>]+content=["\']([^"\']+)', text, re.I)
        if m: pic = self._abs(m.group(1))
        if not pic: pic = self._pic(text)
        actors = []
        for n in re.findall(r'actors-([a-z0-9\-]+)', text):
            n = n.replace("-", " ").title()
            if n not in actors: actors.append(n)
        return {"list": [{"vod_id": did, "vod_name": name or "Korean", "vod_pic": pic,
                          "vod_actor": " ".join(actors[:8]), "vod_remarks": "",
                          "vod_content": name, "vod_play_from": "KoreanPornMovie",
                          "vod_play_url": "播放$" + did}]}
    def searchContentPage(self, key, quick, pg):
        page = int(pg or 1); key = str(key or "").strip()
        slug = re.sub(r'[^a-z0-9]+', '-', key.lower()).strip('-')
        items = []
        # site ?s= search currently returns anti-bot reload page; tag route works for tag-like keys
        if slug:
            items = self._videos(self._get(self._paged_url(f"{self.host}/tag/{slug}/", page)))
        if not items:
            q = urllib.parse.quote(key)
            url = f"{self.host}/?s={q}" if page <= 1 else f"{self.host}/page/{page}/?s={q}"
            items = self._videos(self._get(url))
        return {"list": items, "page": page, "pagecount": 9999, "limit": len(items) or PAGE_SIZE, "total": 9999}
    def searchContent(self, key, quick=False, pg="1"):
        return self.searchContentPage(key, quick, pg)
    def playerContent(self, flag, id, vipFlags=None):
        url = str(id or "")
        if "$" in url: url = url.split("$", 1)[-1]
        if re.search(r'\.(m3u8|mp4)(\?|$)', url, re.I) and ".mp4.jpg" not in url.lower():
            return {"parse": 0, "playUrl": "", "url": url, "header": self.headers}
        text = html.unescape(self._get(url)).replace("\\/", "/")
        for u in re.findall(r'<(?:video|source)[^>]+src=["\']([^"\']+)["\']', text, re.I) + \
                 re.findall(r'["\'](https?://[^"\']+\.(?:m3u8|mp4)(?:\?[^"\']*)?)["\']', text, re.I):
            u = html.unescape(u).strip()
            if any(x in u.lower() for x in BAD) or ".mp4.jpg" in u.lower() or u.lower().endswith((".jpg", ".png")): continue
            if ".m3u8" in u.lower() or ".mp4" in u.lower():
                return {"parse": 0, "playUrl": "", "url": u, "header": self.headers}
        m = re.search(r'<iframe[^>]+src=["\']([^"\']+)["\']', text, re.I)
        if m:
            eu = self._abs(m.group(1))
            if not any(x in eu.lower() for x in BAD):
                return {"parse": 1, "playUrl": "", "url": eu, "header": self.headers}
        return {"parse": 1, "playUrl": "", "url": url, "header": self.headers}
