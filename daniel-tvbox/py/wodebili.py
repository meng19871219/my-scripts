# -*- coding: utf-8 -*-
# 我的哔哩[官] - 小晴纯净专线自写源（B站官方公开API，蜂蜜 FongMi / CatVod Spider）
import json
from urllib.parse import quote
import sys
sys.path.append('..')
try:
    from base.spider import Spider as _Base
except Exception:
    _Base = object
requests = None  # stdlib only: Chaquo 环境不依赖 requests
SITE_NAME = "我的哔哩[官]"
UA = "Mozilla/5.0 (Linux; Android 13; Mobile) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
CATS = [('0','热门'),('1','动画'),('3','音乐'),('4','游戏'),('5','娱乐'),('36','科技'),('119','鬼畜'),('129','舞蹈'),('155','时尚'),('160','生活'),('168','国创'),('181','影视')]

class Spider(_Base):
    def __init__(self):
        self.headers = {"User-Agent": UA, "Referer": "https://www.bilibili.com/"}
    def getDependence(self):
        return ""
    def getName(self):
        return SITE_NAME
    def init(self, extend=""):
        self.headers = {"User-Agent": UA, "Referer": "https://www.bilibili.com/"}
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
            except http.client.IncompleteRead as e:
                if e.partial: return e.partial
            except Exception:
                pass
        return last
    def _api(self, url):
        try:
            import urllib.request, ssl
            req = urllib.request.Request(url, headers=self.headers)
            ctx = ssl._create_unverified_context()
            return json.loads(self._readall(req, ctx).decode("utf-8", "ignore"))
        except Exception:
            return {}
    def _item(self, v):
        pic = v.get("pic", "")
        if pic.startswith("//"): pic = "https:" + pic
        return {"vod_id": v.get("bvid", ""), "vod_name": v.get("title", ""), "vod_pic": pic, "vod_remarks": v.get("tname", "")}
    def homeContent(self, filter):
        data = self._api("https://api.bilibili.com/x/web-interface/popular?ps=30&pn=1")
        lst = [self._item(v) for v in data.get("data", {}).get("list", [])]
        self._home_list = lst
        return {"class": [{"type_id": k, "type_name": n} for k, n in CATS], "list": lst}
    def homeVideoContent(self):
        if getattr(self, "_home_list", None):
            return {"list": self._home_list}
        return {"list": self.homeContent(False)["list"]}
    def categoryContent(self, tid, pg, filter, extend):
        if str(tid) == "0":
            data = self._api(f"https://api.bilibili.com/x/web-interface/popular?ps=30&pn={pg}")
            lst = [self._item(v) for v in data.get("data", {}).get("list", [])]
        else:
            data = self._api(f"https://api.bilibili.com/x/web-interface/newlist?rid={tid}&ps=30&pn={pg}")
            lst = [self._item(v) for v in data.get("data", {}).get("archives", [])]
        return {"list": lst, "page": int(pg), "pagecount": int(pg) + 1, "limit": len(lst), "total": 9999}
    def searchContent(self, key, quick, pg="1"):
        data = self._api(f"https://api.bilibili.com/x/web-interface/search/type?search_type=video&keyword={quote(key)}&page={pg}")
        lst = []
        for v in data.get("data", {}).get("result", []):
            import re
            v = dict(v); v["title"] = re.sub(r"<[^>]+>", "", v.get("title", ""))
            lst.append(self._item(v))
        return {"list": lst, "page": int(pg), "pagecount": int(pg) + 1, "limit": len(lst), "total": 9999}
    def detailContent(self, ids):
        bvid = str(ids[0])
        data = self._api(f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}")
        v = data.get("data", {})
        pages = v.get("pages", []) or [{"cid": v.get("cid", ""), "part": "正片"}]
        eps = "#".join(f"{p.get('part','正片')}${bvid}_{p.get('cid','')}" for p in pages)
        pic = v.get("pic", "")
        return {"list": [{"vod_id": bvid, "vod_name": v.get("title", SITE_NAME), "vod_pic": pic, "vod_play_from": "哔哩官方", "vod_play_url": eps}]}
    def playerContent(self, flag, id, vipFlags):
        bvid, _, cid = str(id).partition("_")
        return {"parse": 1, "url": f"https://www.bilibili.com/video/{bvid}", "header": {"Referer": "https://www.bilibili.com/", "User-Agent": UA}}
    def isVideoFormat(self, url):
        return any(x in url for x in (".m3u8", ".mp4", ".mkv", ".flv"))
    def manualVideoCheck(self):
        return False
    def localProxy(self, param):
        return None
    def destroy(self):
        pass
