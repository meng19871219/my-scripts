# coding=utf-8
# Sex-Empire (sex-empire.org) Marc Dorcel + France + Italy, English site/titles
import re, html, random, string, time, urllib.parse, base64, json, requests
from concurrent.futures import ThreadPoolExecutor, as_completed
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider: pass

HOST = "https://mob.sex-empire.org"
UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
BAD = ("doubleclick", "exoclick", "trafficjunky", "juicyads", "stripchat", "chaturbate",
       "magsrv", ".invalid", "placeholder", "blank.", "loading", "advert", "banner", "casino", "betting")
# filmcdn.top is NOT an ad host: s2.filmcdn.top/e/<id> is a full-movie line
# (measured 2026-12-20, duration 6754s on The Adopted Daughter). It sat in
# BAD, so older titles whose only filled line is filmcdn (filmcdm/morencius
# ids empty) showed no lines at all: 13/91 sampled details.
# restricted for plain requests, but Yingxia's own webview sniffing runs on
# the phone exit where these players do load, so keep them as sniff lines
SNIFF = ()  # all embed types resolved in-plugin; sniff only as fallback
ORDER = ("playmogo.com", "my3cloud.com", "morencius.com", "filmcdm.top",
         "filmcdn.top", "voe.sx")
# Dood alias domains measured 2026-12-20: ds2play/d0000d/dood.to/dood.pm/
# dood.re/dood.so/dood.la/ds2video all 301 to playmogo same id, doodstream
# 301 to my3cloud, dood.watch own CF 403 no pass_md5 on VM exit. Aliases add
# no new parse path (redirect lands on the same gated host), so no extra
# detail lines; only recognize them if the site ever embeds one directly.
DOOD_HOSTS = ("playmogo.com", "my3cloud.com", "ds2play.com", "d0000d.com",
              "dood.to", "doodstream.com", "dood.pm", "dood.re", "dood.so",
              "dood.la", "ds2video.com")
LABELS = {"morencius.com": "morencius", "filmcdm.top": "filmcdm",
          "filmcdn.top": "filmcdn", "voe.sx": "voe",
          "playmogo.com": "playmogo解析", "my3cloud.com": "my3cloud解析"}
SERIES = (("marc", "MarcDorcel", "/en/movies/studios/marc_dorcel/", 37),
          ("france", "法国", "/en/watch/country/france/", 70),
          ("italy", "意大利", "/en/watch/country/italy/", 32))

class Spider(BaseSpider):
    def getName(self): return "SexEmpire Marc"
    def init(self, extend=""):
        self.host = HOST
        self.session = requests.Session()
        self.headers = {"User-Agent": UA, "Referer": HOST + "/en/", "Accept-Language": "en-US,en;q=0.9"}
        self.cache = {}
        self.play_cache = {}
        self.lut_cache = {}
    def _get(self, url):
        if url in self.cache: return self.cache[url]
        t = ""
        for _ in range(2):
            try:
                r = self.session.get(url, headers=self.headers, timeout=8, allow_redirects=True)
                r.encoding = "utf-8"
                if r.status_code < 400 and len(r.text) > 2000:
                    t = r.text; break
            except Exception:
                pass
        if t: self.cache[url] = t
        return t
    def _abs(self, u):
        u = html.unescape((u or "").strip())
        if u.startswith("//"): return "https:" + u
        return urllib.parse.urljoin(self.host + "/", u)
    def _txt(self, s):
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html.unescape(s or ""))).strip()
    def _videos(self, text):
        out, seen = [], set()
        for m in re.finditer(r'<a class="item item-poster[^"]*" href="([^"]+)">([\s\S]*?)</a>', text or "", re.I):
            href, b = self._abs(m.group(1)), m.group(2)
            if href in seen or "/en/movies/" not in href: continue
            im = re.search(r'<img[^>]+src="([^"]+)"[^>]*alt="([^"]*)"', b) or \
                 re.search(r'<img[^>]+alt="([^"]*)"[^>]*src="([^"]+)"', b)
            tm = re.search(r'item-poster__title[^>]*>([^<]+)<', b)
            title = self._txt(tm.group(1)) if tm else ""
            pic = ""
            if im:
                if im.group(1).startswith("http"):
                    pic = im.group(1); title = title or self._txt(im.group(2))
                else:
                    title = title or self._txt(im.group(1)); pic = im.group(2)
            pic = self._abs(pic)
            if not title or not pic or any(x in pic.lower() for x in BAD): continue
            mm = re.search(r'item-poster__meta[^>]*>([\s\S]*?)</div>', b)
            remarks = self._txt(mm.group(1)).replace("•", "·") if mm else ""
            seen.add(href)
            out.append({"vod_id": href, "vod_name": title, "vod_pic": pic,
                        "vod_remarks": remarks})
        return out
    def _url(self, path, page):
        return self.host + path if page <= 1 else f"{self.host}{path}page/{page}/"
    def homeContent(self, filter=False):
        classes = []
        for k, n, _p, pages in SERIES:
            classes += [{"type_id": f"{k}:{i}", "type_name": f"{n}·第{i}页"}
                        for i in range(1, pages + 1)]
        return {"class": classes,
                "list": self._videos(self._get(self._url(SERIES[0][2], 1)))[:24],
                "filters": {}}
    def homeVideoContent(self):
        return {"list": self._videos(self._get(self._url(SERIES[0][2], 1)))[:24]}
    def categoryContent(self, cid, pg=1, filter=False, ext=None):
        cid = str(cid or "marc:1")
        key, _, p = cid.partition(":")
        page = int(p or pg or 1)
        path, pages = SERIES[0][2], SERIES[0][3]
        for k, _n, pp, n in SERIES:
            if k == key: path, pages = pp, n
        page = min(max(page, 1), pages)
        text = self._get(self._url(path, page))
        items = self._videos(text)
        return {"page": page, "pagecount": pages,
                "limit": len(items) or 24, "total": pages * 24, "list": items}
    def _kind(self, u):
        for k in ORDER:
            if k in u: return k
        for k in DOOD_HOSTS:
            if k in u: return k
        return "other"
    def _embeds(self, text, sniff=False):
        # every embed line, typed and sorted by Wilson's phone test:
        # playmogo/my3cloud dood parse works on the phone exit (main),
        # then morencius > filmcdm > voe; sniff lines go last in detail
        out = []
        for u in re.findall(r"""s2\.src\s*=\s*["']([^"']+)["']""", text or ""):
            u = html.unescape(u)
            if u in out or any(x in u.lower() for x in BAD): continue
            if u.rstrip("/").endswith(("/e", "/embed")): continue
            out.append(u)
        if not out:
            for u in re.findall(r'(?:src|data-src)=["\'](https?://[^"\']+'
                                r'(?:embed|player|vsembed|dood|stream|voe)[^"\']*)["\']',
                                text or "", re.I):
                u = html.unescape(u)
                if u not in out and not any(x in u.lower() for x in BAD) \
                        and not u.rstrip("/").endswith(("/e", "/embed")):
                    out.append(u)
        out.sort(key=lambda u: ORDER.index(self._kind(u)) if self._kind(u) in ORDER
                 else (0 if self._kind(u) in DOOD_HOSTS else 99))
        return out[:6]
    def detailContent(self, ids):
        did = self._abs(str(ids[0] or ""))
        text = self._get(did)
        name = ""
        m = re.search(r'property=["\']og:title["\'][^>]+content=["\']([^"\']+)', text, re.I) or \
            re.search(r"<title>([^<]+)</title>", text, re.I)
        if m:
            name = re.sub(r"\s*\(\d{4}.*$|\s+porn movie online.*$", "", self._txt(m.group(1)))
        pic = ""
        m = re.search(r'property=["\']og:image["\'][^>]+content=["\']([^"\']+)', text, re.I)
        if m: pic = self._abs(m.group(1))
        embeds = self._embeds(text)
        if not embeds and len(text) < 2000:
            # page fetch itself failed; one retry. A full page with no
            # embeds will not change on refetch, so do not waste a round.
            self.cache.pop(did, None)
            text = self._get(did)
            embeds = self._embeds(text)
        # phone-tested order: playmogo解析 > my3cloud镜像解析 >
        # morencius > filmcdm > voe > sniff fallbacks last
        parse_lines, sniff_lines = [], []
        for seq, u in enumerate(embeds):
            k = self._kind(u)
            if k in DOOD_HOSTS:
                # dood parse is the main line; original before its mirror,
                # playmogo before my3cloud on ties
                # Wilson phone order is by target host: playmogo first,
                # my3cloud second, whichever host the site embedded
                for host in ("playmogo.com", "my3cloud.com"):
                    target = u if host == k else re.sub(
                        r"https?://[^/]+", "https://" + host, u)
                    prio = (0 if host == "playmogo.com" else 1, seq)
                    label = ("playmogo解析" if host == "playmogo.com"
                             else "my3cloud解析")
                    if host != k: label = label.replace("解析", "镜像解析")
                    parse_lines.append((prio, f"{label}${target}"))
            else:
                prio = (2 + (ORDER.index(k) - 2 if k in ORDER else 3), 0, seq)
                parse_lines.append((prio, f"{LABELS.get(k, 'embed')}${u}"))
            sniff_lines.append(
                f"{LABELS.get(k, 'embed').replace('解析', '')}嗅探$sniff:{u}")
        lines, seen = [], set()
        for _prio, line in sorted(parse_lines, key=lambda x: x[0]):
            target = line.split("$", 1)[-1]
            if target in seen: continue
            seen.add(target)
            lines.append(line)
        for line in sniff_lines:
            target = line.split("$", 1)[-1]
            if target in seen: continue
            seen.add(target)
            lines.append(line)
        lines = [f"线路{i + 1}·{x}" for i, x in enumerate(lines)]
        # site truly has no filled embed ids: one detail-page sniff line,
        # named like the normal lines so Yingxia shows it (the old bare
        # "播放$sniff:" fallback rendered as a blank line area on phone)
        play_url = "#".join(lines) if lines else "线路1·详情嗅探$sniff:" + did
        return {"list": [{"vod_id": did, "vod_name": name or "SexEmpire", "vod_pic": pic,
                          "vod_remarks": "", "vod_content": name,
                          "vod_play_from": "SexEmpire", "vod_play_url": play_url}]}
    def searchContentPage(self, key, quick, pg):
        page = int(pg or 1); key = str(key or "").strip()
        if not key:
            return {"list": [], "page": page, "pagecount": 1, "limit": 24, "total": 0}
        items, pages = [], page
        try:
            data = {"do": "search", "subaction": "search", "story": key}
            if page > 1: data["search_start"] = str(page)
            r = self.session.post(self.host + "/en/", data=data,
                                  headers=self.headers, timeout=12, allow_redirects=True)
            r.encoding = "utf-8"
            if r.status_code < 400:
                items = self._videos(r.text)
                # real total pages from the site pagination; a search page
                # returns a variable count, so full-page guessing would
                # cut the dropdown (14 items can still have 36 pages)
                nums = [int(x) for x in
                        re.findall(r"list_submit\((\d+)\)", r.text)]
                if nums: pages = max(nums + [page])
        except Exception:
            pass
        return {"list": items, "page": page, "pagecount": pages,
                "limit": len(items) or 24,
                "total": pages * (len(items) or 24)}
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
        if url.startswith("sniff:"):
            return {"parse": 1, "playUrl": "", "url": url[len("sniff:"):],
                    "header": {**self.headers, "Referer": "https://mob.sex-empire.org/"}}
        if re.search(r"\.(m3u8|mp4)(\?|$)", url, re.I):
            return {"parse": 0, "playUrl": "", "url": url, "header": self.headers}
        # resolved URLs carry short-lived tokens (Dood expiry), so the
        # play cache only covers an immediate replay: 120s TTL
        hit = self.play_cache.get(url)
        if hit:
            if time.time() - hit[0] < 120:
                return hit[1]
            self.play_cache.pop(url, None)
        candidates = [url]
        if "sex-empire.org" in url:
            embeds = self._embeds(self._get(url))
            if embeds:
                candidates = embeds
        for cand in candidates:
            got = self._dispatch(cand)
            if got:
                now = time.time()
                for k in [k for k, v in self.play_cache.items()
                          if now - v[0] >= 120]:
                    self.play_cache.pop(k, None)
                self.play_cache[url] = (now, got)
                return got
        # parse failed (e.g. dood Turnstile): Yingxia webview sniff on
        # phone exit, mob referer or playmogo judges domain restricted
        return {"parse": 1, "playUrl": "", "url": candidates[0],
                "header": {**self.headers, "Referer": "https://mob.sex-empire.org/"}}
    def _dispatch(self, url):
        k = self._kind(url)
        if k in DOOD_HOSTS:
            return self._dood(url)
        if k == "voe.sx":
            # VOE mirror/decode is flaky (measured ~1/3 first-try fail
            # 2027-01-01, retry succeeds): one retry before sniff fallback
            return self._voe(url) or self._voe(url)
        return self._resolve(url)
    def _voe(self, url, depth=0):
        # VOE: JS redirect to mirror -> json payload + external JS LUT ->
        # ROT13, strip LUT junk, b64, char-3, reverse, b64, JSON source
        if depth > 2: return None
        try:
            r = self.session.get(url, headers={**self.headers,
                                 "Referer": "https://mob.sex-empire.org/"},
                                 timeout=6, allow_redirects=True)
            r.encoding = "utf-8"
        except Exception:
            return None
        m = re.search(r"window\.location\.href\s*=\s*'([^']+)", r.text)
        if m:
            return self._voe(m.group(1), depth + 1)
        m = re.search(r'json">\["([^"]+)"]</script>.*?<script\s*src="([^"]+)', r.text, re.S)
        if not m:
            for mu in re.findall(r'https?://[^"\']+\.(?:m3u8|mp4)[^"\']*', r.text):
                if not any(x in mu.lower() for x in BAD) and "test-videos" not in mu:
                    return {"parse": 0, "playUrl": "", "url": mu,
                            "header": {**self.headers, "Referer": r.url}}
            return None
        try:
            js_url = urllib.parse.urljoin(r.url, m.group(2))
            js = self.lut_cache.get(js_url)
            if js is None:
                js = self.session.get(js_url, headers=self.headers,
                                      timeout=6).text
                self.lut_cache[js_url] = js
            lm = re.search(r"(\[(?:'\W{2}'[,\]]){1,9})", js, re.S)
            if not lm: return None
            lut = ["".join([("\\" + x) if x in ".*+?^${}()|[]\\" else x for x in i])
                   for i in lm.group(1)[2:-2].split("','")]
            txt = ""
            for i in m.group(1):
                x = ord(i)
                if 64 < x < 91: x = (x - 52) % 26 + 65
                elif 96 < x < 123: x = (x - 84) % 26 + 97
                txt += chr(x)
            for i in lut:
                txt = re.sub(i, "", txt)
            ct = base64.b64decode(txt).decode("utf-8")
            txt = "".join(chr(ord(i) - 3) for i in ct)
            data = json.loads(base64.b64decode(txt[::-1]).decode("utf-8"))
            src = next((data.get(x) for x in ("file", "direct_access_url", "source")
                        if data.get(x) and "test-videos" not in data.get(x)), None)
            if src:
                return {"parse": 0, "playUrl": "", "url": src,
                        "header": {**self.headers, "Referer": r.url}}
        except Exception:
            return None
        return None

    def _dood_one(self, target, deadline=None):
        # one Doodstream mirror; own requests call (no shared session).
        # Occasional gate hits (pass_md5 answering RELOAD/empty, or an
        # embed page with no pass_md5 and no challenge markers) get a
        # refetch with a fresh token, up to 3 attempts inside the shared
        # deadline. A real Turnstile/403 block fails fast with no retry,
        # so the sniff degrade stays quick; first success returns at once.
        hdrs = {**self.headers, "Referer": "https://mob.sex-empire.org/"}
        if deadline is None:
            deadline = time.time() + 8
        for attempt in range(3):
            remain = deadline - time.time()
            if remain < 1:
                return None
            # first try keeps the proven 6s cap, retries run shorter
            cap = 6 if attempt == 0 else 3
            try:
                r = requests.get(target, headers=hdrs,
                                 timeout=min(cap, remain),
                                 allow_redirects=True)
                r.encoding = "utf-8"
                m = re.search(r"/pass_md5/[^']+", r.text)
                if not m:
                    low = r.text.lower()
                    if r.status_code >= 400 or "turnstile" in low \
                            or "challenge" in low or "blocked" in low:
                        return None  # hard gate: fast fail, no retry
                    continue  # soft gate page: refetch for a fresh token
                origin = re.match(r"https?://[^/]+", r.url).group(0)
                md5url = origin + m.group(0)
                remain = deadline - time.time()
                if remain < 1:
                    return None
                prefix = requests.get(
                    md5url, headers={**hdrs, "Referer": r.url},
                    timeout=min(cap, remain)).text.strip()
                if not prefix.startswith("http") or "RELOAD" in prefix:
                    continue  # stale token: refetch embed, retry
                if "cloudflarestorage." in prefix:
                    return {"parse": 0, "playUrl": "", "url": prefix,
                            "header": {**self.headers,
                                       "Referer": origin + "/"}}
                rand = "".join(random.choices(
                    string.ascii_letters + string.digits, k=10))
                tm = re.search(r"token=([^&\s'\"]+)", r.text)
                token = tm.group(1) if tm else md5url.rsplit("/", 1)[-1]
                return {"parse": 0, "playUrl": "",
                        "url": prefix + rand + "?token=" + token +
                               "&expiry=" + str(int(time.time())),
                        "header": {**self.headers, "Referer": origin + "/"}}
            except Exception:
                return None
        return None
    def _dood(self, url):
        # playmogo/my3cloud are Doodstream mirrors (CloudStream/ResolveURL):
        # /e/ page -> /pass_md5/... -> CDN prefix + 10 random + ?token=
        # Race both mirrors concurrently (6s cap each), first success wins;
        # on the phone exit playmogo is the proven main line, my3cloud the
        # mirror, and detail line order keeps that ranking regardless.
        embed = url.replace("/d/", "/e/")
        targets = []
        for host in ("playmogo.com", "my3cloud.com"):
            t = re.sub(r"https?://[^/]+", "https://" + host, embed)
            if t not in targets: targets.append(t)
        # the exact line the user tapped goes first in the race
        targets.sort(key=lambda t: 0 if t == embed else 1)
        ex = ThreadPoolExecutor(max_workers=2)
        deadline = time.time() + 8  # shared cap incl. gate retries
        try:
            futs = [ex.submit(self._dood_one, t, deadline) for t in targets]
            for fut in as_completed(futs, timeout=9):
                got = fut.result()
                if got:
                    return got
        except Exception:
            pass
        finally:
            # do not let the with-block wait for the losing mirror:
            # cancel pending futures and return as soon as one wins
            try:
                ex.shutdown(wait=False, cancel_futures=True)
            except TypeError:  # Python < 3.9 has no cancel_futures
                ex.shutdown(wait=False)
        return None
    def _resolve(self, url):
        # embed players hide the stream in eval-packed JS and ad overlays
        # block Yingxia sniff clicks, so resolve the m3u8 directly
        try:
            hdrs = {**self.headers, "Referer": "https://mob.sex-empire.org/"}
            r = self.session.get(url, headers=hdrs,
                                 timeout=6, allow_redirects=True)
            r.encoding = "utf-8"
            if len(r.text) < 500:
                return None
        except Exception:
            return None
        body = r.text
        if "vsembed.com" in r.url:
            # stream API withholds sources from datacenter exits, but the
            # download API hands out a direct mp4 for the same slug
            slug = r.url.rstrip("/").rsplit("/", 1)[-1]
            for tier in ("720p", "540p"):
                try:
                    dr = self.session.get(
                        f"https://vsembed.com/api/download/get?s={slug}&t={tier}",
                        headers={**hdrs, "Referer": r.url},
                        timeout=6, allow_redirects=False)
                    loc = dr.headers.get("Location", "")
                    if loc.startswith("http"):
                        return {"parse": 0, "playUrl": "", "url": loc,
                                "header": self.headers}
                except Exception:
                    pass
        for mu in re.findall(r'https?://[^"\']+\.(?:m3u8|mp4)[^"\']*',
                             self._unpack(body) + "\n" + body):
            if not any(x in mu.lower() for x in BAD) and "test-videos" not in mu:
                origin = re.match(r"https?://[^/]+", url)
                return {"parse": 0, "playUrl": "", "url": mu,
                        "header": {**self.headers,
                                   "Referer": (origin.group(0) + "/") if origin else url}}
        return None
