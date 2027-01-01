# -*- coding: utf-8 -*-
# 绿果短剧 - Daniel 自有源
import json
import re
import sys
from urllib.parse import quote
from urllib.request import Request, urlopen


sys.path.append('..')
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

HOST = "https://www.lvguodj.com"
API = HOST + "/api/v1"
UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 16_6_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.6.1 Mobile/15E148 Safari/604.1"
CLASSES = [
    {"type_id": "", "type_name": "全部短剧"},
    {"type_id": "魔创", "type_name": "魔创"},
    {"type_id": "原创", "type_name": "原创"},
    {"type_id": "漫剧", "type_name": "漫剧"},
    {"type_id": "真人", "type_name": "真人"},
]


def _fetch(url, headers):
    try:
        req = Request(url, headers=headers)
        with urlopen(req, timeout=15) as r:
            if r.status == 200:
                return r.read().decode("utf-8", "ignore")
    except Exception:
        pass
    return ""

class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.host = HOST
        self.headers = {"User-Agent": UA, "Referer": HOST + "/"}

    def getName(self):
        return "绿果短剧"

    def init(self, extend=""):
        if isinstance(extend, str) and extend.startswith("http"):
            self.host = extend.rstrip("/")
        return None

    def _api(self, path):
        try:
            return json.loads(_fetch(self.host + "/api/v1" + path, self.headers) or "{}")
        except Exception:
            return {}

    @staticmethod
    def _card(d):
        return {
            "vod_id": str(d.get("id", "")), "vod_name": d.get("title", ""),
            "vod_pic": d.get("cover_url", ""),
            "vod_remarks": ("%s集" % d.get("episode_count")) if d.get("episode_count") else "",
            "style": {"type": "rect", "ratio": 0.56},
        }

    def homeContent(self, filter):
        return {"class": [dict(c) for c in CLASSES]}

    def homeVideoContent(self):
        data = self._api("/dramas?page=1").get("data") or []
        return {"list": [self._card(d) for d in data]}

    def categoryContent(self, tid, pg, filter, extend):
        page = max(1, int(pg or 1))
        path = "/dramas?page=%d" % page
        if tid:
            path += "&category=" + quote(str(tid))
        resp = self._api(path)
        data = resp.get("data") or []
        total = resp.get("total") or 0
        limit = resp.get("limit") or 20
        pagecount = -(-int(total) // int(limit)) if total else page
        return {"list": [self._card(d) for d in data], "page": page,
                "pagecount": max(pagecount, page), "limit": limit, "total": total}

    def searchContent(self, key, quick, pg="1"):
        page = max(1, int(pg or 1))
        resp = self._api("/dramas?page=%d&search=%s" % (page, quote(str(key or ""))))
        data = resp.get("data") or []
        return {"list": [self._card(d) for d in data], "page": page,
                "pagecount": page, "limit": 20, "total": resp.get("total") or len(data)}

    def detailContent(self, ids):
        out = []
        for vid in ids or []:
            d = self._api("/dramas/%s" % vid).get("data") or {}
            if not d.get("title"):
                continue
            eps = []
            for ep in sorted(d.get("episodes") or [],
                             key=lambda e: e.get("episode_number") or 0):
                name = ep.get("title") or ("第%s集" % ep.get("episode_number"))
                eps.append("%s$%s" % (name, json.dumps({
                    "vid": str(vid), "eid": ep.get("id"),
                    "url": ep.get("video_url") or "",
                })))
            if eps:
                out.append({
                    "vod_id": str(vid), "vod_name": d.get("title", ""),
                    "vod_pic": d.get("cover_url", ""),
                    "vod_remarks": "%d集" % len(eps),
                    "vod_content": d.get("description", ""),
                    "vod_play_from": "绿果专线", "vod_play_url": "#".join(eps),
                    "style": {"type": "rect", "ratio": 0.56},
                })
        return {"list": out}

    def playerContent(self, flag, id, vipFlags):
        headers = {"User-Agent": UA, "Referer": self.host + "/"}
        try:
            d = json.loads(id)
        except Exception:
            d = {}
        if d.get("url"):
            return {"parse": 0, "playUrl": "", "url": d["url"], "header": headers}
        # 接口不下发直链时回网页播放页走解析
        url = "%s/drama/%s" % (self.host, d.get("vid", ""))
        try:
            r = self.session.get(url, headers=self.headers, timeout=15)
            m = re.search(r'https?://[^"\'\s\\]+\.m3u8[^"\'\s\\]*', r.text or "")
            if m:
                return {"parse": 0, "playUrl": "",
                        "url": m.group(0).replace("\\u002F", "/"), "header": headers}
        except Exception:
            pass
        return {"parse": 1, "playUrl": "", "url": url, "header": headers}

    def isVideoFormat(self, url):
        return str(url).split("?")[0].lower().endswith((".m3u8", ".mp4", ".flv", ".ts"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        return None
