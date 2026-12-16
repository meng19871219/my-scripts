# coding=utf-8
# PornHoarder MarcDorcel (10 pages) + stockings category only
import re, html, urllib.parse, requests
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider: pass

HOST = "https://pornhoarder.st"
UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
BAD = ("doubleclick", "exoclick", "trafficjunky", "juicyads", "stripchat", "chaturbate",
       "magsrv", "bingebang", ".invalid", "placeholder", "blank.", "loading", "advert", "banner", "casino", "betting")
MARC_PAGES = 10
MARC_PER = 15
STOCK_PAGES = 10
STOCK_PER = 24

class Spider(BaseSpider):
    def getName(self): return "PornHoarder Marc"
    def init(self, extend=""):
        self.host = HOST
        self.session = requests.Session()
        self.headers = {"User-Agent": UA, "Referer": HOST + "/search/", "Accept-Language": "en-US,en;q=0.9"}
        self.cache = {}
        self._marc = None
        self._stock = None
    def _post_search(self, key, page):
        ck = ("s", key, page)
        if ck in self.cache: return self.cache[ck]
        try:
            r = self.session.post(self.host + "/ajax_search.php",
                                  data={"search": key, "sort": "0", "author": "0", "page": str(page)},
                                  headers=self.headers, timeout=25)
            r.encoding = "utf-8"
            t = r.text if r.status_code < 400 else ""
        except Exception:
            t = ""
        self.cache[ck] = t
        return t
    def _get(self, url):
        if url in self.cache: return self.cache[url]
        try:
            r = self.session.get(url, headers=self.headers, timeout=25, allow_redirects=True)
            r.encoding = "utf-8"
            t = r.text if r.status_code < 400 else ""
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
    def _videos(self, text):
        out, seen = [], set()
        for b in re.findall(r'<div class="video">([\s\S]*?)</article>', text or "", re.I):
            m = re.search(r'<a[^>]+href=["\'](/pornvideo/[^"\']+)["\']', b, re.I)
            if not m: continue
            href = self._abs(m.group(1))
            if href in seen: continue
            tm = re.search(r"<h1>([\s\S]*?)</h1>", b, re.I)
            title = self._txt(tm.group(1)) if tm else ""
            pm = re.search(r'video-image primary[^>]+data-src=["\']([^"\']+)', b, re.I) or \
                 re.search(r'data-src=["\']([^"\']+)', b, re.I)
            pic = self._abs(pm.group(1)) if pm else ""
            if any(x in pic.lower() for x in BAD): pic = ""
            if not title or not pic: continue
            lm = re.search(r'video-length">\s*([\d:]+)', b, re.I)
            seen.add(href)
            out.append({"vod_id": href, "vod_name": title, "vod_pic": pic,
                        "vod_remarks": lm.group(1) if lm else ""})
        return out
    def _marc_items(self):
        if self._marc is not None: return self._marc
        out, seen = [], set()
        for p in (1, 2):
            for it in self._videos(self._post_search("MarcDorcel", p)):
                if it["vod_id"] not in seen:
                    seen.add(it["vod_id"]); out.append(it)
            if len(out) >= MARC_PAGES * MARC_PER: break
        self._marc = out[:MARC_PAGES * MARC_PER]
        return self._marc
    def _stock_items(self):
        if self._stock is not None: return self._stock
        out, seen = [], set()
        for p in (1, 2, 3):
            for it in self._videos(self._post_search("stockings", p)):
                if it["vod_id"] not in seen:
                    seen.add(it["vod_id"]); it = dict(it)
                    it["vod_remarks"] = it.get("vod_remarks") or "丝袜"
                    out.append(it)
            if len(out) >= STOCK_PAGES * STOCK_PER: break
        self._stock = out[:STOCK_PAGES * STOCK_PER]
        return self._stock
    def homeContent(self, filter=False):
        classes = [{"type_id": f"marc:{i}", "type_name": f"MarcDorcel·第{i}页"}
                   for i in range(1, MARC_PAGES + 1)]
        classes += [{"type_id": f"stockings:{i}", "type_name": f"丝袜·第{i}页"}
                    for i in range(1, STOCK_PAGES + 1)]
        return {"class": classes, "list": self._marc_items()[:MARC_PER], "filters": {}}
    def homeVideoContent(self):
        return {"list": self._marc_items()[:MARC_PER]}
    def categoryContent(self, cid, pg=1, filter=False, ext=None):
        cid = str(cid or "marc:1")
        if cid.startswith("stockings:"):
            p = min(max(int(cid.split(":", 1)[1] or 1), 1), STOCK_PAGES)
            items = self._stock_items()
            chunk = items[(p - 1) * STOCK_PER:p * STOCK_PER]
            return {"page": p, "pagecount": STOCK_PAGES, "limit": STOCK_PER,
                    "total": len(items), "list": chunk}
        p = 1
        if cid.startswith("marc:"):
            p = min(max(int(cid.split(":", 1)[1] or 1), 1), MARC_PAGES)
        items = self._marc_items()
        chunk = items[(p - 1) * MARC_PER:p * MARC_PER]
        return {"page": p, "pagecount": MARC_PAGES, "limit": MARC_PER,
                "total": len(items), "list": chunk}
    def detailContent(self, ids):
        did = self._abs(str(ids[0] or ""))
        text = self._get(did)
        name = ""
        m = re.search(r'property=["\']og:title["\'][^>]+content=["\']([^"\']+)', text, re.I) or \
            re.search(r"<h1[^>]*>([\s\S]*?)</h1>", text, re.I)
        if m: name = self._txt(m.group(1))
        pic = ""
        m = re.search(r'property=["\']og:image["\'][^>]+content=["\']([^"\']+)', text, re.I)
        if m: pic = self._abs(m.group(1))
        if any(x in pic.lower() for x in BAD): pic = ""
        return {"list": [{"vod_id": did, "vod_name": name or "MarcDorcel", "vod_pic": pic,
                          "vod_remarks": "", "vod_content": name,
                          "vod_play_from": "PornHoarder", "vod_play_url": "播放$" + did}]}
    def searchContentPage(self, key, quick, pg):
        page = int(pg or 1); key = str(key or "").strip()
        items = self._videos(self._post_search(key, page))[:50] if key else []
        return {"list": items, "page": page, "pagecount": 9999,
                "limit": len(items) or 50, "total": 9999}
    def searchContent(self, key, quick=False, pg="1"):
        return self.searchContentPage(key, quick, pg)
    def _unpack(self, text):
        m = re.search(r"eval\(function\(p,a,c,k,e,d\)\{while\(c--\)if\(k\[c\]\)"
                      r"p=p\.replace\(new RegExp\('\\\\b'\+c\.toString\(a\)\+'\\\\b','g'\),k\[c\]\);"
                      r"return p\}\('(.*)',(\d+),(\d+),'([^']*)'\.split\('\|'\)", text or "", re.S)
        if not m: return text or ""
        p, a, c, k = m.group(1), int(m.group(2)), int(m.group(3)), m.group(4).split("|")
        digits = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
        def enc(n):
            return digits[n] if n < a else enc(n // a) + digits[n % a]
        for i in range(c - 1, -1, -1):
            if i < len(k) and k[i]:
                p = re.sub(r"\b" + re.escape(enc(i)) + r"\b", k[i].replace("\\", "\\\\"), p)
        return p
    def playerContent(self, flag, id, vipFlags=None):
        url = str(id or "")
        if "$" in url: url = url.split("$", 1)[-1]
        text = html.unescape(self._get(url)).replace("\\/", "/")
        for u in re.findall(r'<iframe[^>]+src=["\']([^"\']+)["\']', text, re.I):
            eu = self._abs(u)
            if "player.php" in eu and not any(x in eu.lower() for x in BAD):
                # player page needs a POST click before the real embed appears;
                # sniffing it directly times out, so resolve the embed here
                try:
                    r = self.session.post(eu, data={"play": ""},
                                          headers={**self.headers, "Referer": eu}, timeout=25)
                    r.encoding = "utf-8"
                    for eu2 in re.findall(r'<iframe[^>]+src=["\']([^"\']+)["\']', r.text, re.I):
                        eu2 = self._abs(eu2)
                        if any(x in eu2.lower() for x in BAD): continue
                        # hgcloud serves an anti-bot loading page to plain
                        # requests; its real player host is hanerix.com
                        eu3 = eu2.replace("://hgcloud.to/", "://hanerix.com/")
                        try:
                            r2 = self.session.get(eu3, headers={**self.headers, "Referer": eu},
                                                  timeout=25, allow_redirects=True)
                            r2.encoding = "utf-8"
                            plain = self._unpack(r2.text)
                            for mu in re.findall(r'https?://[^"\']+\.m3u8[^"\']*', plain):
                                if not any(x in mu.lower() for x in BAD):
                                    return {"parse": 0, "playUrl": "", "url": mu,
                                            "header": {**self.headers,
                                                       "Referer": "https://hanerix.com/"}}
                        except Exception:
                            pass
                        return {"parse": 1, "playUrl": "", "url": eu2,
                                "header": {**self.headers, "Referer": eu}}
                except Exception:
                    pass
                return {"parse": 1, "playUrl": "", "url": eu, "header": self.headers}
        for u in re.findall(r'["\'](https?://[^"\']+\.(?:m3u8|mp4)(?:\?[^"\']*)?)["\']', text, re.I):
            u = html.unescape(u).strip()
            if any(x in u.lower() for x in BAD) or u.lower().endswith((".jpg", ".png")): continue
            return {"parse": 0, "playUrl": "", "url": u, "header": self.headers}
        return {"parse": 1, "playUrl": "", "url": url, "header": self.headers}
