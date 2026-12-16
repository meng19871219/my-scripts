# coding=utf-8
# AiHi (aihi.cc) AI成人短剧 + AI成人漫剧 + 集数排名, gay content excluded
import re, html, time, json, urllib.parse, requests
from concurrent.futures import ThreadPoolExecutor
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider: pass

HOST = "https://aihi.cc"
HG = "https://huangguoai.io"
UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
BAD = ("doubleclick", "exoclick", "trafficjunky", "juicyads", "stripchat", "chaturbate",
       "magsrv", ".invalid", "placeholder", "blank.", "loading", "advert", "banner", "casino", "betting")
GAY = ("同性恋", "同性", "耽美", "男同", "女同", "双男主", "双女主", "男男", "女女", "gay", "lesbian", "bl剧", "gl剧", "纯爱男")
TYPES = (("1", "AI成人短剧"), ("2", "AI成人漫剧"))
RANK_PER = 50

class Spider(BaseSpider):
    def getName(self): return "AiHi"
    def init(self, extend=""):
        self.host = HOST
        self.session = requests.Session()
        self.headers = {"User-Agent": UA, "Referer": HOST + "/", "Accept-Language": "zh-CN,zh;q=0.9"}
        self.cache = {}
        self._rank = None
        self._rank_ts = 0
    def _get(self, url):
        if url in self.cache: return self.cache[url]
        t = ""
        for _ in range(3):
            try:
                r = self.session.get(url, headers=self.headers, timeout=20, allow_redirects=True)
                r.encoding = "utf-8"
                if r.status_code < 400 and len(r.text) > 2000:
                    t = r.text; break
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
    def _gay(self, s):
        s = (s or "").lower().replace("男同事", "").replace("女同事", "")
        return any(x in s for x in GAY)
    def _videos(self, text):
        out, seen = [], set()
        for m in re.finditer(r'<a[^>]+href=["\'](/voddetail/(\d+)/)["\'][^>]*>([\s\S]*?)(?=<a[^>]+href=["\']/voddetail/|\Z)', text or "", re.I):
            href, block = self._abs(m.group(1)), m.group(3)[:3000]
            if href in seen: continue
            im = re.search(r'<img[^>]+src=["\']([^"\']+)["\'][^>]*alt=["\']([^"\']*)', block, re.I) or \
                 re.search(r'<img[^>]+alt=["\']([^"\']*)["\'][^>]*src=["\']([^"\']+)', block, re.I)
            if not im: continue
            if im.group(1).startswith("http") or im.group(1).startswith("/"):
                pic, title = im.group(1), im.group(2)
            else:
                title, pic = im.group(1), im.group(2)
            title = self._txt(title)
            pic = self._abs(pic)
            tags = [urllib.parse.unquote(x) for x in re.findall(r"/vodsearch/([^/-]+)-+/", block)]
            if not title or self._gay(title) or any(self._gay(t) for t in tags) \
                    or any(x in pic.lower() for x in BAD): continue
            em = re.search(r"(?:更新至|共)\s*(\d+)\s*集", block)
            eps = int(em.group(1)) if em else 0
            seen.add(href)
            out.append({"vod_id": href, "vod_name": title, "vod_pic": pic,
                        "vod_remarks": f"更新至{eps}集" if eps else "", "_eps": eps})
        return out
    def _clean(self, items):
        return [{k: v for k, v in it.items() if not k.startswith("_")} for it in items]
    def _type_url(self, tid, page):
        return f"{self.host}/vodtype/{tid}/" if page <= 1 else f"{self.host}/vodtype/{tid}-{page}/"
    def _type_pages(self, tid, text):
        pages = [int(x) for x in re.findall(rf"/vodtype/{tid}-(\d+)/", text or "")]
        return max(pages) if pages else 1
    def _ranking(self):
        if self._rank is not None and time.time() - self._rank_ts < 1800:
            return self._rank
        jobs = []
        for tid, _name in TYPES:
            first = self._get(self._type_url(tid, 1))
            jobs.append(first)
            for p in range(2, self._type_pages(tid, first) + 1):
                jobs.append(self._type_url(tid, p))
        texts = [j for j in jobs if j.startswith("<")]
        urls = [j for j in jobs if j.startswith("http")]
        with ThreadPoolExecutor(max_workers=16) as ex:
            texts += list(ex.map(self._get, urls))
        out, seen = [], set()
        for t in texts:
            for it in self._videos(t):
                if it["vod_id"] not in seen:
                    seen.add(it["vod_id"]); out.append(it)
        out.sort(key=lambda x: -x["_eps"])
        for i, it in enumerate(out, 1):
            it["vod_remarks"] = f"第{i}名 · 共{it['_eps']}集" if it["_eps"] else f"第{i}名"
        self._rank, self._rank_ts = out, time.time()
        return out
    def homeContent(self, filter=False):
        classes = [{"type_id": "rank", "type_name": "集数排名"}]
        classes += [{"type_id": tid, "type_name": name} for tid, name in TYPES]
        return {"class": classes,
                "list": self._clean(self._videos(self._get(self._type_url("1", 1))))[:24],
                "filters": {}}
    def homeVideoContent(self):
        return {"list": self._clean(self._videos(self._get(self._type_url("1", 1))))[:24]}
    def categoryContent(self, cid, pg=1, filter=False, ext=None):
        cid = str(cid or "1"); page = int(pg or 1)
        if cid == "rank":
            items = self._ranking()
            chunk = items[(page - 1) * RANK_PER:page * RANK_PER]
            return {"page": page, "pagecount": max(1, (len(items) + RANK_PER - 1) // RANK_PER),
                    "limit": RANK_PER, "total": len(items), "list": self._clean(chunk)}
        tid = cid if cid in ("1", "2") else "1"
        text = self._get(self._type_url(tid, page))
        items = self._videos(text)
        return {"page": page, "pagecount": max(self._type_pages(tid, text), page),
                "limit": len(items) or 24, "total": 9999, "list": self._clean(items)}
    def detailContent(self, ids):
        did = self._abs(str(ids[0] or ""))
        text = self._get(did)
        name = ""
        m = re.search(r'property=["\']og:title["\'][^>]+content=["\']([^"\']+)', text, re.I)
        if m: name = re.sub(r"^《|》.*$", "", self._txt(m.group(1))).strip("《》 ")
        pic = ""
        m = re.search(r'property=["\']og:image["\'][^>]+content=["\']([^"\']+)', text, re.I)
        if m: pic = self._abs(m.group(1))
        sid = ""
        m = re.search(r"/voddetail/(\d+)/", did)
        if m: sid = m.group(1)
        eps = sorted({int(x) for x in re.findall(rf"/vodplay/{sid}-1-(\d+)/", text)}) if sid else []
        hg = ""
        m = re.search(r"/(\d+)\.jpg", pic)
        if m: hg = m.group(1)
        if not hg and sid and eps:
            play = self._get(f"{self.host}/vodplay/{sid}-1-{eps[0]}/")
            m = re.search(r'player_data\s*=\s*\{[^}]*"url"\s*:\s*"(\d+)\|', play)
            if m: hg = m.group(1)
        tags = [urllib.parse.unquote(x) for x in re.findall(r"/vodsearch/([^/-]+)-+/", text)]
        tags = [t for t in tags if t and not self._gay(t)]
        em = re.search(r"更新至\s*(\d+)\s*集", text)
        if hg and eps:
            play_url = "#".join(f"第{e}集$hg|{hg}|{e}" for e in eps)
        elif sid and eps:
            play_url = "#".join(f"第{e}集$site|{sid}|{e}" for e in eps)
        else:
            play_url = "播放$" + did
        return {"list": [{"vod_id": did, "vod_name": name or "AiHi", "vod_pic": pic,
                          "vod_remarks": f"更新至{em.group(1)}集" if em else "",
                          "vod_content": name, "vod_tag": " ".join(tags[:6]),
                          "vod_play_from": "AiHi", "vod_play_url": play_url}]}
    def searchContentPage(self, key, quick, pg):
        page = int(pg or 1); key = str(key or "").strip()
        if not key or self._gay(key):
            return {"list": [], "page": page, "pagecount": 1, "limit": 24, "total": 0}
        q = urllib.parse.quote(key)
        url = f"{self.host}/vodsearch/{q}-------------/" if page <= 1 else \
              f"{self.host}/vodsearch/{q}----------{page}---/"
        items = self._videos(self._get(url))
        def _ok(it):
            try:
                r = self.session.get(it["vod_id"], headers=self.headers, timeout=6)
                tags = [urllib.parse.unquote(x) for x in
                        re.findall(r"/vodsearch/([^/-]+)-+/", r.text)]
                return not any(self._gay(t) for t in tags)
            except Exception:
                return True
        with ThreadPoolExecutor(max_workers=16) as ex:
            items = [it for it, ok in zip(items, ex.map(_ok, items)) if ok]
        return {"list": self._clean(items), "page": page, "pagecount": 9999,
                "limit": len(items) or 24, "total": 9999}
    def searchContent(self, key, quick=False, pg="1"):
        return self.searchContentPage(key, quick, pg)
    def _playback(self, hg, ep):
        try:
            r = self.session.post(f"{HG}/api/videos/{hg}/episodes/{int(ep)}/playback",
                                  json={}, headers={**self.headers, "Referer": HG + "/"}, timeout=20)
            d = (r.json() or {}).get("data") or {}
            url = ((d.get("streams") or {}).get("main")) or d.get("video_url") or ""
            cdn = d.get("cdn") or {}
            pairs = []
            if cdn.get("authKey") and cdn.get("authValue"):
                pairs.append(f"{cdn['authKey']}: {cdn['authValue']}")
            if cdn.get("app"):
                pairs.append(f"x-cdn-app: {cdn['app']}")
            return url, "&".join(pairs)
        except Exception:
            return "", ""
    def playerContent(self, flag, id, vipFlags=None):
        token = str(id or "")
        if "$" in token: token = token.split("$", 1)[-1]
        hg = ep = ""
        if token.startswith("hg|"):
            _t, hg, ep = (token.split("|") + ["", ""])[:3]
        elif token.startswith("site|"):
            _t, sid, ep = (token.split("|") + ["", ""])[:3]
            play = self._get(f"{self.host}/vodplay/{sid}-1-{ep}/")
            m = re.search(r'player_data\s*=\s*\{[^}]*"url"\s*:\s*"(\d+)\|(\d+)"', play)
            if m: hg, ep = m.group(1), m.group(2)
        if hg and ep:
            url, header = self._playback(hg, ep)
            if url:
                return {"parse": 0, "playUrl": "", "url": url, "header": header}
            return {"parse": 1, "playUrl": "",
                    "url": f"{self.host}/huangguo-web/maccms-player.html?url={hg}%7C{ep}",
                    "header": self.headers}
        return {"parse": 1, "playUrl": "", "url": self._abs(token), "header": self.headers}
