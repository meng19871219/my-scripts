#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
小芸订阅 · Internet Archive 公版影视
数据源: archive.org 公开 API（公版 / 开放收藏）
接口: TVBox / FongMi Python Spider
"""
import json
import re
import urllib.parse
import urllib.request

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        def fetch(self, url, headers=None):
            req = urllib.request.Request(url, headers=headers or {})
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = resp.read()

            class R:
                text = data.decode("utf-8", errors="ignore")
                content = data
                status_code = resp.status

            return R()


class Spider(BaseSpider):
    HOST = "https://archive.org"
    UA = "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36"
    PAGE_SIZE = 24
    VIDEO_EXT = (".mp4", ".m4v", ".mkv", ".webm", ".ogv", ".mov", ".avi")

    CATEGORIES = [
        {"type_id": "comedy", "type_name": "喜剧",
         "q": "mediatype:movies AND collection:feature_films AND subject:comedy"},
        {"type_id": "western", "type_name": "西部",
         "q": "mediatype:movies AND collection:feature_films AND subject:western"},
        {"type_id": "horror", "type_name": "恐怖",
         "q": "mediatype:movies AND collection:feature_films AND subject:horror"},
        {"type_id": "scifi", "type_name": "科幻",
         "q": "mediatype:movies AND collection:feature_films AND subject:(science fiction)"},
        {"type_id": "doc", "type_name": "纪录",
         "q": "mediatype:movies AND subject:documentary AND collection:prelinger"},
    ]

    def init(self, extend=""):
        self.extend = extend

    def getName(self):
        return "小芸·综合"

    def isVideoFormat(self, url):
        return bool(re.search(r"\.(mp4|m4v|mkv|webm|ogv|mov|avi|m3u8)(\?|$)", url or "", re.I))

    def manualVideoCheck(self):
        return False

    # ---------- helpers ----------
    def _get_json(self, url):
        try:
            return self._fetch_json(url, {"User-Agent": self.UA,
                                          "Accept": "application/json"})
        except Exception:
            return {}

    def _fetch_json(self, url, headers):
        # 蜂蜜/FongMi 新运行时: self.net.json（App 注入，见 chaquo base/spider.py，
        # 基类没有 fetch）；本地/旧壳子: urllib 兜底
        net = getattr(self, "net", None)
        if net is not None:
            try:
                return net.json(url, {"headers": headers, "timeout": 20000})
            except Exception:
                pass
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8", errors="ignore"))

    def _search_url(self, query, page):
        params = [
            ("q", query),
            ("fl[]", "identifier"), ("fl[]", "title"), ("fl[]", "description"),
            ("fl[]", "year"), ("fl[]", "downloads"), ("fl[]", "format"),
            ("sort[]", "downloads desc"),
            # 多取一倍，本地过滤掉没有可播视频文件的条目
            ("rows", str(self.PAGE_SIZE * 2)), ("page", str(page)),
            ("output", "json"),
        ]
        return self.HOST + "/advancedsearch.php?" + urllib.parse.urlencode(params)

    def _vod(self, doc):
        ident = doc.get("identifier", "")
        desc = doc.get("description", "")
        if isinstance(desc, list):
            desc = " ".join(desc)
        return {
            "vod_id": ident,
            "vod_name": doc.get("title") or ident,
            "vod_pic": "%s/services/img/%s" % (self.HOST, urllib.parse.quote(ident)),
            "vod_remarks": str(doc.get("year") or ""),
            "vod_year": str(doc.get("year") or ""),
            "vod_content": re.sub(r"<[^>]+>", "", str(desc))[:500],
        }

    def _list(self, query, page):
        data = self._get_json(self._search_url(query, page))
        resp = data.get("response", {}) if isinstance(data, dict) else {}
        docs = resp.get("docs", []) or []
        total = int(resp.get("numFound", 0) or 0)

        def playable(d):
            fmt = d.get("format") or []
            if isinstance(fmt, str):
                fmt = [fmt]
            joined = " ".join(str(f).lower() for f in fmt)
            return any(k in joined for k in ("mpeg4", "h.264", "mp4", "webm", "matroska"))

        docs = [d for d in docs if d.get("identifier") and playable(d)][:self.PAGE_SIZE]
        return {
            "list": [self._vod(d) for d in docs],
            "page": int(page),
            "pagecount": max(1, (total + self.PAGE_SIZE - 1) // self.PAGE_SIZE),
            "limit": self.PAGE_SIZE,
            "total": total,
        }

    # ---------- TVBox interface ----------
    def homeContent(self, filter=False):
        result = self._list(self.CATEGORIES[0]["q"], 1)
        return {
            "class": [{"type_id": c["type_id"], "type_name": c["type_name"]}
                      for c in self.CATEGORIES],
            "filters": {},
            "list": result["list"],
        }

    def homeVideoContent(self):
        return {"list": self._list(self.CATEGORIES[0]["q"], 1)["list"]}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        query = next((c["q"] for c in self.CATEGORIES if c["type_id"] == tid),
                     self.CATEGORIES[0]["q"])
        return self._list(query, int(pg or 1))

    def searchContent(self, key, quick, pg="1"):
        safe = re.sub(r'["\\]', " ", key or "").strip()
        if not safe:
            return {"list": [], "page": 1, "pagecount": 1, "limit": self.PAGE_SIZE, "total": 0}
        return self._list('mediatype:movies AND title:(%s)' % safe, int(pg or 1))

    def detailContent(self, ids):
        ident = (ids or [""])[0]
        if not ident:
            return {"list": []}
        meta = self._get_json("%s/metadata/%s" % (self.HOST, urllib.parse.quote(ident)))
        info = meta.get("metadata", {}) if isinstance(meta, dict) else {}
        files = meta.get("files", []) if isinstance(meta, dict) else []
        videos = [f for f in files
                  if str(f.get("name", "")).lower().endswith(self.VIDEO_EXT)]
        # mp4 优先，其次体积大的（通常清晰度高）
        videos.sort(key=lambda f: (0 if str(f.get("name", "")).lower().endswith((".mp4", ".m4v")) else 1,
                                   -int(f.get("size") or 0)))
        episodes = []
        for f in videos[:30]:
            name = str(f.get("name", ""))
            label = re.sub(r"\.[^.]+$", "", name)[:60] or "播放"
            url = "%s/download/%s/%s" % (self.HOST, urllib.parse.quote(ident),
                                         urllib.parse.quote(name))
            episodes.append("%s$%s" % (label.replace("$", " ").replace("#", " "), url))
        desc = info.get("description", "")
        if isinstance(desc, list):
            desc = " ".join(desc)
        vod = {
            "vod_id": ident,
            "vod_name": info.get("title") or ident,
            "vod_pic": "%s/services/img/%s" % (self.HOST, urllib.parse.quote(ident)),
            "vod_remarks": str(info.get("year") or info.get("date") or "")[:10],
            "vod_year": str(info.get("year") or ""),
            "vod_content": re.sub(r"<[^>]+>", "", str(desc))[:1000],
            "vod_play_from": "Archive",
            "vod_play_url": "#".join(episodes),
        }
        return {"list": [vod]}

    def playerContent(self, flag, id, vipFlags=None):
        return {"parse": 0, "playUrl": "", "url": id,
                "header": {"User-Agent": self.UA}}

    def destroy(self):
        pass

    def proxy(self, params):
        return [404, "text/plain", ""]

    def localProxy(self, param):
        return None
