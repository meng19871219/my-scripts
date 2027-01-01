# -*- coding: utf-8 -*-
# 瓜子APP - 小晴纯净专线自写源（蜂蜜 FongMi / CatVod Spider 接口）
# 注：目标为APP加密接口，仅凭公开域名无法自写协议，本源只探活域名、列表为空，如实标注。
HOST = "https://apinew.uozvr.com"
HOSTS = ["https://apinew.uozvr.com", "https://api.w32z7vtd.com", "https://api.6a7nnf7.com", "https://api.umygrx3.com", "https://api.rmedphk.com"]
SITE_NAME = "瓜子APP"
CATS = [("1", "电影"), ("2", "电视剧"), ("3", "综艺"), ("4", "动漫")]

import re, json, base64, sys, zlib
from urllib.parse import urljoin, quote, unquote
sys.path.append('..')
try:
    from base.spider import Spider as _Base
except Exception:
    _Base = object
requests = None
UA = "Mozilla/5.0 (Linux; Android 13; Mobile) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
class Spider(_Base):
    def __init__(self):
        self.headers = {"User-Agent": UA, "Referer": HOST + "/", "Accept-Encoding": "gzip"}
        self._home_list = []
    def getDependence(self): return ""
    def getName(self): return SITE_NAME
    def init(self, extend=""):
        self.headers = {"User-Agent": UA, "Referer": HOST + "/", "Accept-Encoding": "gzip"}
    def _readall(self, req, ctx):
        import urllib.request, http.client
        last = b""
        for _ in range(2):
            try:
                resp = urllib.request.urlopen(req, timeout=15, context=ctx)
                chunks = []
                while True:
                    try: c = resp.read(65536)
                    except http.client.IncompleteRead as e:
                        chunks.append(e.partial or b""); break
                    except Exception: break
                    if not c: break
                    chunks.append(c)
                    if sum(len(x) for x in chunks) > 3000000: break
                data = b"".join(chunks)
                if len(data) > 2000: return data
                if len(data) > len(last): last = data
            except http.client.IncompleteRead as e:
                if e.partial: return e.partial
            except Exception: pass
        return last
    def _get(self, url):
        best = ""
        for _ in range(3):
            try:
                import urllib.request, ssl
                req = urllib.request.Request(url, headers=self.headers)
                raw = self._readall(req, ssl._create_unverified_context())
                if raw[:2] == b"\x1f\x8b":
                    try: raw = zlib.decompressobj(31).decompress(raw)
                    except Exception: pass
                text = raw.decode("utf-8", "ignore")
                if len(text) > len(best): best = text
                if len(best) > 20000 or (best.strip().startswith("{") and len(best) > 2000): break
            except Exception:
                pass
        return best
    def _json(self, url):
        try: return json.loads(self._get(url))
        except Exception: return {}
    def homeVideoContent(self):
        if getattr(self, "_home_list", None): return {"list": self._home_list}
        return {"list": self.homeContent(False).get("list", [])}
    def isVideoFormat(self, url):
        return any(x in url for x in (".m3u8", ".mp4", ".mkv", ".flv"))
    def manualVideoCheck(self):
        return False
    def localProxy(self, param): return None
    def destroy(self): pass

    def homeContent(self, filter):
        for h in HOSTS:
            self._get(h + "/")
        self._home_list = []
        return {"class": [{"type_id": k, "type_name": v} for k, v in CATS], "list": []}
    def categoryContent(self, tid, pg, filter, extend):
        return {"list": [], "page": int(pg), "pagecount": int(pg), "limit": 0, "total": 0}
    def searchContent(self, key, quick, pg="1"):
        return {"list": [], "page": int(pg), "pagecount": int(pg), "limit": 0, "total": 0}
    def detailContent(self, ids):
        return {"list": []}
    def playerContent(self, flag, id, vipFlags):
        return {"parse": 1, "url": id, "header": {"Referer": HOST + "/", "User-Agent": UA}}
