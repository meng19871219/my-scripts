#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
小芸订阅 · Wikimedia Commons 开放视频
数据源: commons.wikimedia.org 公开 API（开放授权视频）
接口: TVBox / FongMi Python Spider
"""
import json
import re
import time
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
    API = "https://commons.wikimedia.org/w/api.php"
    UA = "XiaoyunSub/1.0 (personal TVBox subscription; contact via GitHub meng19871219)"
    PAGE_SIZE = 24

    CATEGORIES = [
        {"type_id": "nature", "type_name": "自然", "q": "nature landscape"},
        {"type_id": "animals", "type_name": "动物", "q": "wildlife animals"},
        {"type_id": "space", "type_name": "天文", "q": "astronomy space"},
        {"type_id": "city", "type_name": "城市", "q": "city timelapse"},
        {"type_id": "ocean", "type_name": "海洋", "q": "ocean underwater"},
        {"type_id": "history", "type_name": "历史", "q": "historical footage"},
    ]

    def init(self, extend=""):
        self.extend = extend

    def getName(self):
        return "小芸·开放视频"

    def isVideoFormat(self, url):
        return bool(re.search(r"\.(mp4|m4v|webm|ogv|mov|m3u8)(\?|$)", url or "", re.I))

    def manualVideoCheck(self):
        return False

    def _get_json(self, params):
        # Commons 搜索偶尔返回 cirrussearch-too-busy，重试两次
        url = self.API + "?" + urllib.parse.urlencode(params)
        for attempt in range(4):
            try:
                data = self._fetch_json(url, {"User-Agent": self.UA,
                                              "Accept": "application/json"})
                if isinstance(data, dict) and data.get("error"):
                    time.sleep(0.8 * (attempt + 1))
                    continue
                return data
            except Exception:
                continue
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

    @staticmethod
    def _clean_title(title):
        name = re.sub(r"^File:", "", title or "")
        name = re.sub(r"\.[^.]+$", "", name)
        return name.replace("_", " ")[:80]

    def _list(self, query, page):
        # Commons 搜索用 offset 分页：gsroffset
        offset = (int(page) - 1) * self.PAGE_SIZE
        data = self._get_json({
            "action": "query", "format": "json", "formatversion": "2",
            "generator": "search",
            "gsrsearch": "filetype:video %s" % query,
            "gsrnamespace": "6", "gsrlimit": str(self.PAGE_SIZE),
            "gsroffset": str(offset),
            "prop": "imageinfo", "iiprop": "url|mime|size",
            "iiurlwidth": "400",
        })
        pages = ((data.get("query") or {}).get("pages") or [])
        vods = []
        for p in pages:
            info = (p.get("imageinfo") or [{}])[0]
            mime = info.get("mime", "")
            if not mime.startswith("video/"):
                continue
            vods.append({
                "vod_id": str(p.get("pageid", "")),
                "vod_name": self._clean_title(p.get("title", "")),
                "vod_pic": info.get("thumburl", ""),
                "vod_remarks": mime.replace("video/", "").upper(),
                "vod_year": "",
                "vod_content": "",
                "_url": info.get("url", ""),
            })
        # 列表阶段就把直链带上，详情阶段再按 pageid 复查
        for v in vods:
            v.pop("_url", None)
        has_more = bool(data.get("continue"))
        return {
            "list": vods,
            "page": int(page),
            "pagecount": int(page) + (1 if has_more else 0),
            "limit": self.PAGE_SIZE,
            "total": offset + len(vods) + (self.PAGE_SIZE if has_more else 0),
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
        pageid = (ids or [""])[0]
        if not pageid:
            return {"list": []}
        data = self._get_json({
            "action": "query", "format": "json", "formatversion": "2",
            "pageids": str(pageid),
            "prop": "imageinfo|videoinfo",
            "iiprop": "url|mime|size|extmetadata",
            "viprop": "derivatives",
            "iiurlwidth": "400",
        })
        pages = ((data.get("query") or {}).get("pages") or [])
        if not pages:
            return {"list": []}
        p = pages[0]
        info = (p.get("imageinfo") or [{}])[0]
        # 优先 mp4 转码版（兼容性最好），其次原文件
        candidates = []
        for d in ((p.get("videoinfo") or [{}])[0].get("derivatives") or []):
            src = d.get("src", "")
            if src:
                candidates.append(src)
        if info.get("url"):
            candidates.append(info["url"])
        # 去掉 .mpd 清单（xml 不是视频流），mp4/mov 兼容性优先
        candidates = [u for u in candidates
                      if u.lower().split("?")[0].endswith((".mp4", ".mov", ".webm", ".ogv"))]
        candidates.sort(key=lambda u: 0 if u.lower().split("?")[0].endswith((".mp4", ".mov")) else 1)
        episodes = []
        seen = set()
        for u in candidates:
            if u in seen:
                continue
            seen.add(u)
            label = urllib.parse.unquote(u.rsplit("/", 1)[-1])
            label = re.sub(r"\.[^.]+$", "", label)[-40:] or "播放"
            safe = urllib.parse.quote(u, safe=":/?&=#%")
            episodes.append("%s$%s" % (label.replace("$", " ").replace("#", " "), safe))
            if len(episodes) >= 8:
                break
        meta = info.get("extmetadata") or {}
        desc = re.sub(r"<[^>]+>", "", str((meta.get("ImageDescription") or {}).get("value", "")))
        return {"list": [{
            "vod_id": str(pageid),
            "vod_name": self._clean_title(p.get("title", "")),
            "vod_pic": info.get("thumburl", ""),
            "vod_remarks": str(info.get("mime", "")).replace("video/", "").upper(),
            "vod_year": "",
            "vod_content": desc[:800],
            "vod_play_from": "Commons",
            "vod_play_url": "#".join(episodes),
        }]}

    def playerContent(self, flag, id, vipFlags=None):
        return {"parse": 0, "playUrl": "", "url": id,
                "header": {"User-Agent": self.UA}}

    def destroy(self):
        pass

    def proxy(self, params):
        return [404, "text/plain", ""]

    def localProxy(self, param):
        return None
