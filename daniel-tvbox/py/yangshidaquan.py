# -*- coding: utf-8 -*-
# 央视大全 - 小晴纯净专线自写源（蜂蜜 FongMi / CatVod Spider 接口，JS站改py）
HOST = "https://api.cntv.cn"
SITE_NAME = "央视大全"
CATS = ["", "特别节目", "纪录片", "电视剧", "动画片"]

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

    def _albums(self, fc, pg=1, n=24):
        url = HOST + "/list/getVideoAlbumList?fc=" + quote(fc) + "&area=&letter=&n=%s&p=%s&serviceId=tvcctv&t=json" % (n, pg)
        lst = self._json(url).get("data", {}).get("list", []) or []
        out = []
        for d in lst:
            vid = "|".join(quote(str(x), safe="") for x in [d.get("id",""), d.get("title",""), d.get("image",""), d.get("brief",""), d.get("url","")])
            out.append({"vod_id": vid, "vod_name": d.get("title",""), "vod_pic": d.get("image",""), "vod_remarks": (d.get("channel","") + " " + str(d.get("count","")) + "集").strip()})
        return [x for x in out if x["vod_name"]]
    def homeContent(self, filter):
        lst = self._albums("", 1, 24)[:30]
        self._home_list = lst
        return {"class": [{"type_id": c or "全部", "type_name": c or "全部"} for c in CATS], "list": lst}
    def categoryContent(self, tid, pg, filter, extend):
        lst = self._albums("" if tid == "全部" else tid, pg, 24)
        return {"list": lst, "page": int(pg), "pagecount": int(pg)+1 if lst else int(pg), "limit": len(lst), "total": 9999}
    def searchContent(self, key, quick, pg="1"):
        lst = [x for x in self._albums("", pg, 100) if key in x["vod_name"]]
        return {"list": lst, "page": int(pg), "pagecount": int(pg), "limit": len(lst), "total": len(lst)}
    def detailContent(self, ids):
        p = [unquote(x) for x in str(ids[0]).split("|")] + [""]*5
        _id, name, pic, brief, url = p[:5]
        return {"list": [{"vod_id": ids[0], "vod_name": name or SITE_NAME, "vod_pic": pic, "vod_content": brief, "vod_play_from": "央视频", "vod_play_url": "立即播放$" + url}]}
    def playerContent(self, flag, id, vipFlags):
        return {"parse": 0 if ".m3u8" in id else 1, "url": id, "header": {"Referer": "https://tv.cctv.com/", "User-Agent": UA}}
