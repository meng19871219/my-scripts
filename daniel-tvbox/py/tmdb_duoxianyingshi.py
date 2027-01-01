# -*- coding: utf-8 -*-
# TMDB多线影视 - 小晴纯净专线自写源（MacCMS 采集接口，蜂蜜 FongMi / CatVod Spider）
import json
from urllib.parse import quote
import sys
sys.path.append('..')
try:
    from base.spider import Spider as _Base
except Exception:
    _Base = object
requests = None  # stdlib only: Chaquo 环境不依赖 requests

API = "http://www.mdzyapi.com/api.php/provide/vod/"
SITE_NAME = "TMDB多线影视"
UA = "Mozilla/5.0 (Linux; Android 13; Mobile) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"

class Spider(_Base):
    def __init__(self):
        self.headers = {"User-Agent": UA, "Accept-Encoding": "identity"}
        if "HOST" in globals():
            self.headers["Referer"] = HOST + "/"
    def getDependence(self):
        return ""
    def getName(self):
        return SITE_NAME
    def init(self, extend=""):
        self.headers = {"User-Agent": UA, "Accept-Encoding": "identity"}
    def _readall(self, req, ctx):
        import urllib.request, http.client
        last=b""
        for _ in range(2):
            try:
                resp=urllib.request.urlopen(req, timeout=15, context=ctx)
                chunks=[]
                while True:
                    try:
                        c=resp.read(65536)
                    except http.client.IncompleteRead as e:
                        chunks.append(e.partial or b""); break
                    except Exception:
                        break
                    if not c: break
                    chunks.append(c)
                    if sum(len(x) for x in chunks)>3000000: break
                data=b"".join(chunks)
                if len(data)>2000: return data
                last=data if len(data)>len(last) else last
                last=data
            except http.client.IncompleteRead as e:
                if e.partial: return e.partial
            except Exception:
                pass
        return last
    def _api(self, params):
        url = API + "?" + params
        for _ in range(4):  # 接口偶发截断响应，截断的 JSON 解析必失败，重试整请求
            try:
                if requests is not None:
                    return requests.get(url, headers=self.headers, timeout=15, verify=False).json()
                import urllib.request, ssl
                req = urllib.request.Request(url, headers=self.headers)
                ctx = ssl._create_unverified_context()
                return json.loads(self._readall(req, ctx).decode("utf-8", "ignore"))
            except Exception:
                continue
        return {}
    def _item(self, v):
        return {"vod_id": str(v.get("vod_id", "")), "vod_name": v.get("vod_name", ""),
                 "vod_pic": v.get("vod_pic", ""), "vod_remarks": v.get("vod_remarks", "")}
    def homeContent(self, filter):
        data = self._api("ac=list")
        cats = [{"type_id": str(c.get("type_id")), "type_name": c.get("type_name", "")}
                for c in data.get("class", []) if c.get("type_name")]
        lst = [self._item(v) for v in data.get("list", [])]
        self._home_list = {"class": cats, "list": lst}.get("list", [])
        return {"class": cats, "list": lst}
    def homeVideoContent(self):
        if getattr(self, "_home_list", None):
            return {"list": self._home_list}
        return {"list": [self._item(v) for v in self._api("ac=list").get("list", [])]}
    def categoryContent(self, tid, pg, filter, extend):
        data = self._api("ac=detail&t=%s&pg=%s" % (tid, pg))
        lst = [self._item(v) for v in data.get("list", [])]
        return {"list": lst, "page": int(pg), "pagecount": int(data.get("pagecount", pg)),
                 "limit": len(lst), "total": int(data.get("total", len(lst)))}
    def searchContent(self, key, quick, pg="1"):
        data = self._api("ac=detail&wd=%s&pg=%s" % (quote(key), pg))
        lst = [self._item(v) for v in data.get("list", [])]
        return {"list": lst, "page": int(pg), "pagecount": int(data.get("pagecount", pg)),
                 "limit": len(lst), "total": int(data.get("total", len(lst)))}
    def detailContent(self, ids):
        data = self._api("ac=detail&ids=%s" % ids[0])
        out = []
        for v in data.get("list", []):
            item = self._item(v)
            item.update({"vod_year": v.get("vod_year", ""), "vod_area": v.get("vod_area", ""),
                          "vod_actor": v.get("vod_actor", ""), "vod_director": v.get("vod_director", ""),
                          "vod_content": v.get("vod_content", ""),
                          "vod_play_from": v.get("vod_play_from", ""),
                          "vod_play_url": v.get("vod_play_url", "")})
            out.append(item)
        return {"list": out}
    def playerContent(self, flag, id, vipFlags):
        if id.startswith("http"):
            return {"parse": 0, "url": id, "header": {"User-Agent": UA}}
        return {"parse": 1, "url": id, "header": {"User-Agent": UA}}
    def isVideoFormat(self, url):
        return any(x in url for x in (".m3u8", ".mp4", ".mkv", ".flv"))
    def manualVideoCheck(self):
        return False
    def localProxy(self, param):
        return None
    def destroy(self):
        pass
