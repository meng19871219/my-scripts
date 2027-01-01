# -*- coding: utf-8 -*-
# 魔法影视 - 小晴纯净专线自写源（MacCMS 采集接口，蜂蜜 FongMi / CatVod Spider）
import json
from urllib.parse import quote
import sys
sys.path.append('..')
try:
    from base.spider import Spider as _Base
except Exception:
    _Base = object
requests = None  # stdlib only: Chaquo 环境不依赖 requests

API = "https://api.wsyzy.net/api.php/provide/vod/"
SITE_NAME = "魔法影视"
UA = "Mozilla/5.0 (Linux; Android 13; Mobile) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"

class Spider(_Base):
    def __init__(self):
        self.headers = {"User-Agent": UA}
        if "HOST" in globals():
            self.headers["Referer"] = HOST + "/"
    def getDependence(self):
        return ""
    def getName(self):
        return SITE_NAME
    def init(self, extend=""):
        self.headers = {"User-Agent": UA}
    def _readall(self, req, ctx):
        import urllib.request, http.client
        last=b""
        for _ in range(4):
            try:
                resp=urllib.request.urlopen(req, timeout=15, context=ctx)
                chunks=[]
                while True:
                    try:
                        c=resp.read1(65536)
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
        try:
            if requests is not None:
                return requests.get(url, headers=self.headers, timeout=15, verify=False).json()
            import urllib.request, ssl
            req = urllib.request.Request(url, headers=self.headers)
            ctx = ssl._create_unverified_context()
            return json.loads(self._readall(req, ctx).decode("utf-8", "ignore"))
        except Exception:
            return {}
    def _item(self, v):
        return {"vod_id": str(v.get("vod_id", "")), "vod_name": v.get("vod_name", ""),
                 "vod_pic": v.get("vod_pic", ""), "vod_remarks": v.get("vod_remarks", "")}
    def homeContent(self, filter):
        data = self._api("ac=list")
        bad = ("伦理","论理","理论","里番","擦边","三级","两性","写真","福利","成人","热舞")
        cats = [{"type_id": str(c.get("type_id")), "type_name": c.get("type_name", "")}
                for c in data.get("class", []) if c.get("type_name") and not any(b in c.get("type_name", "") for b in bad)]
        detail = self._api("ac=detail&pg=1")
        lst = [self._item(v) for v in detail.get("list", [])] or [self._item(v) for v in data.get("list", [])]
        self._home_list = {"class": cats, "list": lst}.get("list", [])
        return {"class": cats, "list": lst}
    def homeVideoContent(self):
        if getattr(self, "_home_list", None):
            return {"list": self._home_list}
        return {"list": [self._item(v) for v in self._api("ac=list").get("list", [])]}
    def categoryContent(self, tid, pg, filter, extend):
        data = self._api("ac=detail&t=%s&pg=%s" % (tid, pg))
        lst = [self._item(v) for v in data.get("list", [])]
        if not lst:
            # parent types (1-4) hold no vods directly; filter recent pages by type_id_1
            seen = set()
            for p in range(int(pg), int(pg) + 6):
                for v in self._api("ac=detail&pg=%s" % p).get("list", []):
                    if str(v.get("type_id_1")) == str(tid) and v.get("vod_id") not in seen:
                        seen.add(v.get("vod_id")); lst.append(self._item(v))
                if len(lst) >= 20:
                    break
            return {"list": lst[:20], "page": int(pg), "pagecount": int(pg) + 1,
                     "limit": len(lst[:20]), "total": 9999}
        return {"list": lst, "page": int(pg), "pagecount": int(data.get("pagecount", pg)),
                 "limit": len(lst), "total": int(data.get("total", len(lst)))}
    def searchContent(self, key, quick, pg="1"):
        # API replies 暂不支持搜索 for wd; scan recent pages and match by name
        lst, seen = [], set()
        for p in range(1, 16):
            for v in self._api("ac=detail&pg=%s" % p).get("list", []):
                if key.lower() in str(v.get("vod_name", "")).lower() and v.get("vod_id") not in seen:
                    seen.add(v.get("vod_id")); lst.append(self._item(v))
        return {"list": lst, "page": 1, "pagecount": 1, "limit": len(lst), "total": len(lst)}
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
