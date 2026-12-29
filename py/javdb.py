#!/usr/bin/python
# coding=utf-8
# JavDB Yingxia/TVBox py source, 2026-12-29
# 列表/搜索: MissAV 列表层 (missav_mianfan.py 写法; JavDB App API JD2 缺设备凭据、JavBus 超时, 故换)
# 播放: 解析线路按番号走 Jable / MissAV (jabletv.py / missav_mianfan.py 写法)
#   Jable: /videos/{番号}/ 取 var hlsUrl; MissAV: /dm247/cn/{番号} 解包/Surrit 取 m3u8
#   每线后跟嗅探兜底 (SexEmp 写法), 解析全失败快速降级手机 WebView 嗅探
import sys
import re
from urllib.parse import quote

sys.path.append('..')
try:
    from base.spider import Spider
except Exception:
    class Spider:
        pass

try:
    import requests
except Exception:
    requests = None


class Spider(Spider):
    # MissAV 分类路由 (missav_mianfan.py 同款, dm 号任意认 slug)
    ROUTES = [
        ("new", "最新", "/dm539/cn/new"),
        ("today_hot", "热门", "/dm301/cn/today-hot"),
        ("weekly_hot", "本周热门", "/dm170/cn/weekly-hot"),
        ("monthly_hot", "本月热门", "/dm273/cn/monthly-hot"),
        ("chinese_subtitle", "中文字幕", "/dm278/cn/chinese-subtitle"),
        ("uncensored_leak", "无码流出", "/dm817/cn/uncensored-leak"),
        # LTX 模型无码破解: MissAV 无独立 LTX 分类/搜索, uncensored-leak 版即 LTX 解码版 (详情页含 LTX 标记, 2026-12-29 实测)
        ("ltx", "LTX无码破解", "/dm817/cn/uncensored-leak"),
        ("release", "新作上市", "/dm635/cn/release"),
        ("fc2", "FC2", "/dm597/cn/fc2"),
    ]

    def init(self, extend=""):
        self.jable = "https://jable.sbs"
        self.jable_fallback = "https://jable.tv"
        self.missav = "https://www.missav123.nl"
        self.missav_fallback = "https://www.thisav.my"
        if str(extend or "").startswith("http"):
            self.missav = str(extend).rstrip("/")
        self.ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

    def getName(self):
        return "JavDB"

    def _get_text(self, url, headers=None):
        headers = headers or {"User-Agent": self.ua, "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"}
        if requests is not None:
            try:
                r = requests.get(url, headers=headers, timeout=15, verify=False)
            except Exception:
                return ""
            r.encoding = "utf-8"
            if r.status_code >= 400 or "Just a moment" in r.text:
                return ""
            return r.text
        import urllib.request
        try:
            req = urllib.request.Request(url, headers=headers)
            return urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "ignore")
        except Exception:
            return ""

    # ---- 列表层: MissAV 卡片解析 (学 missav_mianfan.py _parse_cards) ----
    def _code_of(self, slug):
        c = str(slug or "").strip().lower()
        for suf in ("-chinese-subtitle", "-uncensored-leak"):
            if c.endswith(suf):
                c = c[: -len(suf)]
        return c.upper()

    def _parse_cards(self, html):
        videos, seen = [], {}
        for chunk in re.split(r'(?=<a\s+[^>]*href=)', html or "", flags=re.I):
            m = re.search(r'href=["\']([^"\']+)["\']', chunk, re.I)
            if not m:
                continue
            href = m.group(1)
            if any(x in href for x in ("/genres/", "/actresses/", "/makers/", "/search/",
                                        "flags/", "/localize/", "login", "playlist")):
                continue
            clean = href.split("?")[0].rstrip("/")
            dm = re.search(r"/([A-Za-z0-9_-]+)$", clean)
            if not dm:
                continue
            slug = dm.group(1)
            seen.setdefault(slug, "")
            seen[slug] += chunk
        for slug, blob in seen.items():
            if "<img" not in blob.lower() and "data-src" not in blob.lower():
                continue
            cands = re.findall(r'alt=["\']([^"\']+)["\']', blob, re.I)
            cands += re.findall(r'title=["\']([^"\']+)["\']', blob, re.I)
            cands += re.findall(r'>\s*([^<]{4,150}?)\s*</a>', blob)
            title = ""
            for t in cands:
                t = t.strip()
                if len(t) > len(title) and t.lower() not in (
                        "4k", "vr", "中文字幕", "无码流出", "今日热门", "本周热门", "新作上市"):
                    title = t
            if not title:
                continue
            labels = [x for x in ("中文字幕", "无码流出") if x in title]
            title = re.sub(r'^(?:\[?中文字幕\]?|【中文字幕】|\[?无码流出\]?|【无码流出】)\s*',
                           '', title, flags=re.I).strip()
            code = self._code_of(slug)
            if re.match(r'^[A-Z][A-Z0-9]{1,9}(?:-[A-Z]{2,10})?-\d{2,}[A-Z]*$', code) \
                    and not title.upper().startswith(code):
                title = f"{code} {title}".strip()
            for lab in labels:
                if lab not in title:
                    title = f"{title} [{lab}]"
            pm = re.search(r'(?:data-src|data-original|src)=["\']([^"\']+\.(?:jpg|jpeg|png|webp)[^"\']*)["\']',
                           blob, re.I)
            if not pm:
                continue
            pic = pm.group(1).strip().split("@Referer=")[0]
            dur_m = re.search(r'(\d{1,2}:\d{2}(?::\d{2})?)', blob)
            res = "4K" if re.search(r'4[kK]', blob) else "1080P"
            remarks = f"{res} · {dur_m.group(1)}" if dur_m else res
            videos.append({
                "vod_id": f"{slug}|{code}|{pic}|{title.replace('|', '/')}",
                "vod_name": title,
                "vod_pic": pic,
                "vod_remarks": remarks,
            })
        return videos

    def _list_page(self, route, pg):
        # 主域名空则切备用域名 (同路由)
        for host in (self.missav, self.missav_fallback):
            url = host + route + (f"?page={pg}" if pg > 1 else "")
            videos = self._parse_cards(self._get_text(
                url, {"User-Agent": self.ua, "Referer": host + "/enter"}))
            if videos:
                return videos
        return []

    def homeContent(self, filter):
        return {"class": [{"type_id": t, "type_name": n} for t, n, _ in self.ROUTES],
                "filters": {}}

    def homeVideoContent(self):
        return {"list": self._list_page(self.ROUTES[0][2], 1)}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        route = dict((t, r) for t, _, r in self.ROUTES).get(str(tid), self.ROUTES[0][2])
        videos = self._list_page(route, pg)
        return {"list": videos, "page": pg, "pagecount": pg + 1 if videos else pg,
                "limit": len(videos), "total": 9999}

    def searchContent(self, key, quick, pg="1"):
        pg = int(pg or 1)
        route = f"/dm247/cn/search/{quote(str(key))}"
        videos = self._list_page(route, pg)
        return {"list": videos, "page": pg, "pagecount": pg + 1 if videos else pg}

    def detailContent(self, ids):
        raw = str(ids[0])
        parts = raw.split("|")
        code = parts[1] if len(parts) > 1 else raw
        pic, title = "", code
        if len(parts) > 3 and parts[2].startswith("http"):
            pic, title = parts[2], "|".join(parts[3:])
        elif len(parts) > 2:
            title = "|".join(parts[2:])
        slug = code.lower()
        vod = {
            "vod_id": raw,
            "vod_name": title if title.upper().startswith(code.upper()) else f"{code} {title}".strip(),
            "vod_pic": pic,
            "vod_play_from": "Jable解析$$$MissAV解析$$$Jable嗅探$$$MissAV嗅探",
            "vod_play_url": f"播放${code}$$$播放${code}$$$播放$sniff:{self.jable}/videos/{slug}/$$$播放$sniff:{self.missav}/dm247/cn/{slug}",
        }
        return {"list": [vod]}

    # ---- 解析线路（学 jabletv.py / missav_mianfan.py）----
    def _slugs(self, code):
        c = str(code or "").strip().lower()
        out = [c] if c else []
        if c.startswith("fc2-ppv-"):
            out.append("fc2-" + c[8:])
        return out

    def _norm(self, text):
        return re.sub(r"[^A-Z0-9]", "", str(text or "").upper())

    def _jable_m3u8(self, html):
        m = re.search(r'var\s+hlsUrl\s*=\s*["\']([^"\']+\.m3u8[^"\']*)', html or "")
        if m:
            return m.group(1)
        m = re.search(r'["\'](https?://[^"\']+\.m3u8[^"\']*)["\']', html or "")
        return m.group(1) if m else ""

    def _resolve_jable(self, code):
        # 直达 /videos/{番号}/，不行再搜索页找 slug 精确匹配（防播错片）
        pages = []
        for slug in self._slugs(code):
            pages += [f"{self.jable}/videos/{slug}/", f"{self.jable_fallback}/videos/{slug}/"]
        for page in pages:
            html = self._get_text(page, {"User-Agent": self.ua, "Referer": self.jable + "/"})
            url = self._jable_m3u8(html)
            if url:
                return url, page
        html = self._get_text(f"{self.jable}/search/{quote(code)}/",
                              {"User-Agent": self.ua, "Referer": self.jable + "/"})
        want = self._norm(code)
        for slug in re.findall(r'/videos/([A-Za-z0-9_-]+)/', html or ""):
            if self._norm(slug) == want:
                page = f"{self.jable}/videos/{slug}/"
                url = self._jable_m3u8(self._get_text(page, {"User-Agent": self.ua, "Referer": self.jable + "/"}))
                if url:
                    return url, page
        return "", ""

    def _unpack(self, packed):
        # Dean Edwards Packer 纯 Python 解包（missav_mianfan.py 同款）
        m = re.search(r"}\s*\(\s*['\"](.*?)['\"]\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*['\"](.*?)['\"]\s*\.split\(['\"]\|['\"]\)", packed, re.S)
        if not m:
            return ""
        p, a, c, k = m.group(1), int(m.group(2)), int(m.group(3)), m.group(4).split("|")
        def b36(n):
            chars = "0123456789abcdefghijklmnopqrstuvwxyz"
            if n == 0:
                return "0"
            r = ""
            while n > 0:
                n, x = divmod(n, 36)
                r = chars[x] + r
            return r
        d = {b36(i): (k[i] if i < len(k) and k[i] else b36(i)) for i in range(c)}
        return re.sub(r"\b\w+\b", lambda m: d.get(m.group(0), m.group(0)), p)

    def _missav_m3u8(self, html):
        if not html or len(html) < 2000:
            return ""
        pack = re.search(r"(eval\s*\(\s*function\s*\(\s*p\s*,\s*a\s*,\s*c\s*.*?\.split\(['\"]\|['\"]\).*?\)\s*\))", html, re.I | re.S)
        if pack:
            links = list(dict.fromkeys(re.findall(r"https?://[^\s'\"<>\\;]+\.m3u8", self._unpack(pack.group(1)).replace("\\/", "/"))))
            for pref in ("1080p", "720p"):
                for link in links:
                    if pref in link.lower():
                        return link
            if links:
                return links[0]
        m = re.search(r'hls\.loadSource\(["\']https?://[^/]+/([a-f0-9-]{36})/playlist\.m3u8["\']\)', html)
        if m:
            return f"https://surrit.com/{m.group(1)}/playlist.m3u8"
        for sc in re.findall(r"<script[^>]*>([\s\S]*?)</script>", html):
            if ("surrit.com" in sc or "sixyik.com" in sc) and "sample" not in sc:
                u = re.search(r"([a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12})", sc)
                if u:
                    return f"https://surrit.com/{u.group(1)}/playlist.m3u8"
        return ""

    def _resolve_missav(self, code):
        # 直达 /dm247/cn/{番号}（dm 号任意，服务端认 slug），不行再搜索找 slug 前缀匹配
        pages = []
        for slug in self._slugs(code):
            pages += [f"{self.missav}/dm247/cn/{slug}", f"{self.missav_fallback}/dm247/cn/{slug}"]
        for page in pages:
            html = self._get_text(page, {"User-Agent": self.ua, "Referer": self.missav + "/"})
            url = self._missav_m3u8(html)
            if url and self._norm(code) in self._norm(html[:4000]):
                return url, page
        html = self._get_text(f"{self.missav}/dm247/cn/search/{quote(code)}",
                              {"User-Agent": self.ua, "Referer": self.missav + "/"})
        want = self._norm(code)
        for slug in re.findall(r'/cn/([A-Za-z0-9_-]+)["\']', html or ""):
            if self._norm(slug).startswith(want):
                page = f"{self.missav}/dm247/cn/{slug}"
                url = self._missav_m3u8(self._get_text(page, {"User-Agent": self.ua, "Referer": self.missav + "/"}))
                if url:
                    return url, page
        return "", ""

    def playerContent(self, flag, id, vipFlags):
        raw = str(id).strip()
        if raw.startswith("sniff:"):
            return {"parse": 1, "playUrl": "", "url": raw[6:], "header": {"User-Agent": self.ua}}
        code = raw.split("|")[-1].strip()
        order = ["missav", "jable"]
        if "jable" in str(flag or "").lower():
            order = ["jable", "missav"]
        for line in order:
            if line == "jable":
                url, page = self._resolve_jable(code)
                if url:
                    return {"parse": 0, "playUrl": "", "url": url,
                            "header": {"User-Agent": self.ua, "Referer": page, "Origin": self.jable}}
            else:
                url, page = self._resolve_missav(code)
                if url:
                    return {"parse": 0, "playUrl": "", "url": url,
                            "header": {"User-Agent": self.ua, "Referer": "https://missav.ws/",
                                       "Origin": "https://missav.ws"}}
        # 快速降级: 解析全失败 -> 手机 WebView 嗅探详情页 (SexEmp 写法)
        slug = code.lower()
        sniff = f"{self.missav}/dm247/cn/{slug}" if "missav" in str(flag or "").lower() else f"{self.jable}/videos/{slug}/"
        return {"parse": 1, "playUrl": "", "url": sniff, "header": {"User-Agent": self.ua}}
