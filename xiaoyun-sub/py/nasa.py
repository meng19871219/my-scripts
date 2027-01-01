#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
小芸订阅 · NASA 影像
数据源: images-api.nasa.gov 公开 API（NASA 公版影像）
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
    API = "https://images-api.nasa.gov"
    UA = "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36"
    PAGE_SIZE = 24

    CATEGORIES = [
        {"type_id": "space", "type_name": "太空", "q": "space station"},
        {"type_id": "earth", "type_name": "地球", "q": "earth from space"},
        {"type_id": "moon", "type_name": "月球", "q": "moon landing apollo"},
        {"type_id": "mars", "type_name": "火星", "q": "mars rover"},
        {"type_id": "launch", "type_name": "发射", "q": "rocket launch"},
        {"type_id": "telescope", "type_name": "望远镜", "q": "hubble telescope"},
    ]

    def init(self, extend=""):
        self.extend = extend

    def getName(self):
        return "小芸·NASA影像"

    def isVideoFormat(self, url):
        return bool(re.search(r"\.(mp4|m4v|mov|webm|m3u8)(\?|$)", url or "", re.I))

    def manualVideoCheck(self):
        return False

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

    def _vod(self, item):
        data = (item.get("data") or [{}])[0]
        links = item.get("links") or []
        pic = next((l.get("href", "") for l in links if l.get("render") == "image"), "")
        if not pic and links:
            pic = links[0].get("href", "")
        return {
            "vod_id": data.get("nasa_id", ""),
            "vod_name": data.get("title") or data.get("nasa_id", ""),
            "vod_pic": pic,
            "vod_remarks": str(data.get("date_created", ""))[:10],
            "vod_year": str(data.get("date_created", ""))[:4],
            "vod_content": str(data.get("description", ""))[:500],
        }

    def _list(self, query, page):
        params = {"q": query, "media_type": "video",
                  "page_size": self.PAGE_SIZE, "page": int(page)}
        data = self._get_json(self.API + "/search?" + urllib.parse.urlencode(params))
        coll = data.get("collection", {}) if isinstance(data, dict) else {}
        items = coll.get("items", []) or []
        total = int((coll.get("metadata") or {}).get("total_hits", len(items)) or 0)
        return {
            "list": [self._vod(i) for i in items if (i.get("data") or [{}])[0].get("nasa_id")],
            "page": int(page),
            "pagecount": max(1, (total + self.PAGE_SIZE - 1) // self.PAGE_SIZE),
            "limit": self.PAGE_SIZE,
            "total": total,
        }

    def homeContent(self, filter=False):
        return {
            "class": [{"type_id": c["type_id"], "type_name": c["type_name"]}
                      for c in self.CATEGORIES],
            "filters": {},
            "list": self._list(self.CATEGORIES[0]["q"], 1)["list"],
        }

    def homeVideoContent(self):
        return {"list": self._list(self.CATEGORIES[0]["q"], 1)["list"]}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        query = next((c["q"] for c in self.CATEGORIES if c["type_id"] == tid),
                     self.CATEGORIES[0]["q"])
        return self._list(query, int(pg or 1))

    def searchContent(self, key, quick, pg="1"):
        if not (key or "").strip():
            return {"list": [], "page": 1, "pagecount": 1, "limit": self.PAGE_SIZE, "total": 0}
        return self._list(key.strip(), int(pg or 1))

    def detailContent(self, ids):
        nasa_id = (ids or [""])[0]
        if not nasa_id:
            return {"list": []}
        # 先查元数据拿标题/简介，再查资产拿 mp4 列表
        search = self._get_json(self.API + "/search?" + urllib.parse.urlencode(
            {"nasa_id": nasa_id, "media_type": "video"}))
        items = ((search.get("collection") or {}).get("items") or [])
        vod = self._vod(items[0]) if items else {
            "vod_id": nasa_id, "vod_name": nasa_id, "vod_pic": "",
            "vod_remarks": "", "vod_year": "", "vod_content": "",
        }
        asset = self._get_json("%s/asset/%s" % (self.API, urllib.parse.quote(nasa_id)))
        hrefs = [i.get("href", "") for i in ((asset.get("collection") or {}).get("items") or [])]
        mp4s = [h for h in hrefs if h.lower().split("?")[0].endswith((".mp4", ".m4v", ".mov"))]
        # orig 优先，其次 large / medium，避免 small 预览版排前面
        def rank(h):
            low = h.lower()
            for i, tag in enumerate(("~orig", "~large", "~medium", "~small")):
                if tag in low:
                    return i
            return 4
        mp4s.sort(key=rank)
        episodes = []
        for h in mp4s[:10]:
            label = urllib.parse.unquote(h.rsplit("/", 1)[-1])
            label = re.sub(r"\.[^.]+$", "", label)[-40:] or "播放"
            safe = urllib.parse.quote(h, safe=":/?&=#%")
            episodes.append("%s$%s" % (label.replace("$", " ").replace("#", " "), safe))
        vod["vod_play_from"] = "NASA"
        vod["vod_play_url"] = "#".join(episodes)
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
