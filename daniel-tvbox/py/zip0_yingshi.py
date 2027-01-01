# -*- coding: utf-8 -*-
# ZIP0影视 - 小晴纯净专线自写源（站方公开发现 API，蜂蜜 FongMi / CatVod Spider）
import json
from urllib.parse import quote
import sys
sys.path.append('..')
try:
    from base.spider import Spider as _Base
except Exception:
    _Base = object
requests = None  # stdlib only: Chaquo 环境不依赖 requests
HOST = "https://zip0.com"
UA = "Mozilla/5.0 (Linux; Android 13; Mobile) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
CATS = [("movie", "电影"), ("tv", "电视剧"), ("variety", "综艺"), ("short", "短剧"), ("documentary", "纪录片")]

class Spider(_Base):
    def __init__(self):
        self.headers = {"User-Agent": UA}
        if "HOST" in globals():
            self.headers["Referer"] = HOST + "/"
    def getDependence(self):
        return ""
    def getName(self):
        return "ZIP0影视"
    def init(self, extend=""):
        self.headers = {"User-Agent": UA, "Referer": HOST + "/"}
    def _json(self, url):
        try:
            if requests is not None:
                return requests.get(url, headers=self.headers, timeout=15, verify=False).json()
            import urllib.request, ssl
            req = urllib.request.Request(url, headers=self.headers)
            ctx = ssl._create_unverified_context()
            return json.loads(self._readall(req, ctx).decode("utf-8", "ignore"))
        except Exception:
            return {}
    def _search(self, key):
        data = self._json(HOST + "/api/videos/search?query=" + quote(key))
        out = []
        for v in data.get("data", []):
            url = v.get("url") or v.get("watch_url") or ""
            if url and not url.startswith("http"):
                url = HOST + url
            out.append({"vod_id": url, "vod_name": v.get("title", ""), "vod_pic": v.get("poster", "") or v.get("cover", ""),
                        "vod_remarks": str(v.get("year", ""))})
        return out
    def homeContent(self, filter):
        self._home_list = {"class": [{"type_id": k, "type_name": v} for k, v in CATS], "list": self._search("电影")[:30]}.get("list", [])
        return {"class": [{"type_id": k, "type_name": v} for k, v in CATS], "list": self._search("电影")[:30]}
    def homeVideoContent(self):
        if getattr(self, "_home_list", None):
            return {"list": self._home_list}
        return {"list": self._search("电影")[:30]}
    def categoryContent(self, tid, pg, filter, extend):
        name = dict(CATS).get(tid, tid)
        lst = self._search(name)
        return {"list": lst, "page": int(pg), "pagecount": 1, "limit": len(lst), "total": len(lst)}
    def searchContent(self, key, quick, pg="1"):
        lst = self._search(key)
        return {"list": lst, "page": int(pg), "pagecount": 1, "limit": len(lst), "total": len(lst)}
    def detailContent(self, ids):
        url = ids[0]
        return {"list": [{"vod_id": url, "vod_name": "ZIP0影视", "vod_pic": "",
                          "vod_play_from": "线路1", "vod_play_url": "播放$" + url}]}
    def playerContent(self, flag, id, vipFlags):
        return {"parse": 1, "url": id, "header": {"Referer": HOST + "/", "User-Agent": UA}}
    def isVideoFormat(self, url):
        return any(x in url for x in (".m3u8", ".mp4", ".mkv", ".flv"))
    def manualVideoCheck(self):
        return False
    def localProxy(self, param):
        return None
    def destroy(self):
        pass
