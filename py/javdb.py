#!/usr/bin/python
# coding=utf-8
# JavDB Yingxia/TVBox py source, 2026-12-29
# 列表/搜索: JavDB App API (apidd.spthgb.com) JD2 签名
#   extend 填 "deviceId|secret|accessToken"（App 登录后凭据，缺则接口回 UpgradeRequired/未授权）
# 播放: 解析线路按番号走 Jable / MissAV（写法学自 jabletv.py / missav_mianfan.py）
#   Jable: /videos/{番号}/ 取 var hlsUrl；MissAV: /dm247/cn/{番号} 解包/Surrit 取 m3u8
import sys
import re
import time
import hmac
import hashlib
import secrets
import string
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
    def init(self, extend=""):
        self.api = "https://apidd.spthgb.com"
        self.jable = "https://jable.sbs"
        self.jable_fallback = "https://jable.tv"
        self.missav = "https://www.missav123.nl"
        self.missav_fallback = "https://www.thisav.my"
        self.ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        parts = (extend or "").split("|")
        self.device = parts[0] if len(parts) > 0 else ""
        self.secret = parts[1] if len(parts) > 1 else ""
        self.token = parts[2] if len(parts) > 2 else ""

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
        req = urllib.request.Request(url, headers=headers)
        return urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "ignore")

    def _api(self, path, query=""):
        # JD2: canonical 8 行 HMAC-SHA256(secret 文本)
        ts = str(int(time.time()))
        nonce = "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(24))
        body_hash = hashlib.sha256(b"").hexdigest()
        canonical = "\n".join(["JD2", "GET", path, query, body_hash, ts, nonce, self.device])
        sign = hmac.new(self.secret.encode(), canonical.encode(), hashlib.sha256).hexdigest()
        headers = {
            "User-Agent": "Dart/3.14 (dart:io)",
            "Accept": "application/json",
            "x-jd-device": self.device,
            "x-jd-ts": ts,
            "x-jd-nonce": nonce,
            "x-jd-sign": sign,
        }
        if self.token:
            headers["authorization"] = "Bearer " + self.token
        url = self.api + path + (("?" + query) if query else "")
        if requests is not None:
            return requests.get(url, headers=headers, timeout=20).json()
        import urllib.request, json
        req = urllib.request.Request(url, headers=headers)
        return json.loads(urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "ignore"))

    def _movies(self, data):
        videos = []
        items = []
        if isinstance(data, dict):
            d = data.get("data") or {}
            if isinstance(d, dict):
                items = d.get("movies") or d.get("list") or d.get("items") or []
            elif isinstance(d, list):
                items = d
        for m in items:
            if not isinstance(m, dict):
                continue
            code = m.get("number") or m.get("code") or ""
            title = m.get("title") or m.get("name") or code
            videos.append({
                "vod_id": f"{m.get('id','')}|{code}|{title}",
                "vod_name": f"{code} {title}".strip(),
                "vod_pic": m.get("cover_url") or m.get("cover") or m.get("thumb_url") or "",
                "vod_remarks": str(m.get("release_date") or m.get("score") or ""),
            })
        return videos

    def homeContent(self, filter):
        classes = [
            {"type_id": "latest", "type_name": "最新"},
            {"type_id": "hot", "type_name": "热门"},
        ]
        return {"class": classes, "filters": {}}

    def homeVideoContent(self):
        return {"list": self._movies(self._api("/api/v1/movies/latest", "page=1"))}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        path = "/api/v1/movies/latest" if tid == "latest" else "/api/v1/movies/hot"
        videos = self._movies(self._api(path, f"page={pg}"))
        return {"list": videos, "page": pg, "pagecount": pg + 1 if videos else pg,
                "limit": len(videos), "total": 9999}

    def searchContent(self, key, quick, pg="1"):
        pg = int(pg or 1)
        videos = self._movies(self._api("/api/v2/search", f"q={quote(key)}&page={pg}"))
        return {"list": videos, "page": pg, "pagecount": pg + 1 if videos else pg}

    def detailContent(self, ids):
        raw = str(ids[0])
        parts = raw.split("|")
        code = parts[1] if len(parts) > 1 else raw
        title = parts[2] if len(parts) > 2 else code
        vod = {
            "vod_id": raw,
            "vod_name": f"{code} {title}".strip(),
            "vod_pic": "",
            "vod_play_from": "Jable解析$$$MissAV解析$$$Jable嗅探$$$MissAV嗅探",
            "vod_play_url": f"播放${code}$$$播放${code}$$$播放$sniff:{self.jable}/videos/{code.lower()}/$$$播放$sniff:{self.missav}/dm247/cn/{code.lower()}",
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
