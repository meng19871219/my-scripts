# -*- coding: utf-8 -*-
# 爱奇艺 - 小晴纯净专线自写源（蜂蜜 FongMi / CatVod Spider 接口）
# 现成源为 JS(drpy iqiyi.js)，只取目标域名 iqiyi.com / pcw-api.iqiyi.com，代码自写
import re, json
from urllib.parse import quote
import sys
sys.path.append('..')
try:
    from base.spider import Spider as _Base
except Exception:
    _Base = object
requests = None  # stdlib only

HOST = "https://www.iqiyi.com"
API = "https://pcw-api.iqiyi.com"
SITE_NAME = "爱奇艺"
CATS = [('1', '电影'), ('2', '电视剧'), ('6', '综艺'), ('4', '动漫'), ('3', '纪录片')]
UA = "Mozilla/5.0 (Linux; Android 13; Mobile) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"

class Spider(_Base):
    def __init__(self):
        self.headers = {"User-Agent": UA, "Referer": HOST + "/"}
        self._home_list = []
    def getDependence(self):
        return ""
    def getName(self):
        return SITE_NAME
    def init(self, extend=""):
        self.headers = {"User-Agent": UA, "Referer": HOST + "/"}
    def _readall(self, req, ctx):
        import urllib.request, http.client
        last = b""
        for _ in range(2):
            try:
                resp = urllib.request.urlopen(req, timeout=15, context=ctx)
                chunks = []
                while True:
                    try:
                        c = resp.read(65536)
                    except http.client.IncompleteRead as e:
                        chunks.append(e.partial or b""); break
                    except Exception:
                        break
                    if not c: break
                    chunks.append(c)
                    if sum(len(x) for x in chunks) > 3000000: break
                data = b"".join(chunks)
                if len(data) > 2000: return data
                last = data if len(data) > len(last) else last
            except http.client.IncompleteRead as e:
                if e.partial: return e.partial
            except Exception:
                pass
        return last
    def _get(self, url):
        try:
            import urllib.request, ssl
            req = urllib.request.Request(url, headers=self.headers)
            ctx = ssl._create_unverified_context()
            return self._readall(req, ctx).decode("utf-8", "ignore")
        except Exception:
            return ""
    def _json(self, url):
        try:
            return json.loads(self._get(url))
        except Exception:
            return {}
    def _item(self, it):
        aid = str(it.get("albumId") or it.get("tvId") or "")
        name = it.get("name") or it.get("title") or ""
        if not aid or not name:
            return None
        play = (it.get("playUrl") or "").replace("http://", "https://")
        cid = str(it.get("channelId") or "")
        pic = (it.get("imageUrl") or "").replace("http://", "https://")
        return {"vod_id": aid + "|" + cid + "|" + play, "vod_name": name,
                "vod_pic": pic, "vod_remarks": str(it.get("focus") or it.get("period") or "")[:30]}
    def _list(self, cid, pg):
        url = API + "/search/recommend/list?channel_id=%s&data_type=1&page_id=%s&ret_num=30" % (cid, pg)
        data = (self._json(url).get("data") or {})
        out = []
        for it in data.get("list") or []:
            v = self._item(it)
            if v: out.append(v)
        return out
    def homeContent(self, filter):
        self._home_list = self._list("2", 1) or self._list("1", 1)
        return {"class": [{"type_id": k, "type_name": v} for k, v in CATS], "list": self._home_list[:30]}
    def homeVideoContent(self):
        if getattr(self, "_home_list", None):
            return {"list": self._home_list}
        return {"list": self._list("2", 1)[:30]}
    def categoryContent(self, tid, pg, filter, extend):
        lst = self._list(str(tid), pg)
        return {"list": lst, "page": int(pg), "pagecount": int(pg) + (1 if lst else 0), "limit": len(lst), "total": 9999}
    def searchContent(self, key, quick, pg="1"):
        url = "https://search.video.iqiyi.com/o?if=html5&key=%s&pageNum=%s&pos=1&pageSize=24&site=iqiyi" % (quote(key), pg)
        data = (self._json(url).get("data") or {})
        out = []
        for doc in data.get("docinfos") or []:
            info = doc.get("albumDocInfo") or {}
            aid = str(info.get("albumId") or "")
            name = info.get("albumTitle") or ""
            if not aid or not name:
                continue
            link = (info.get("albumLink") or "").replace("http://", "https://")
            pic = (info.get("albumVImage") or info.get("albumHImage") or "").replace("http://", "https://")
            out.append({"vod_id": aid + "||" + link, "vod_name": name, "vod_pic": pic, "vod_remarks": ""})
        return {"list": out, "page": int(pg), "pagecount": int(pg) + (1 if out else 0), "limit": len(out), "total": 9999}
    def detailContent(self, ids):
        raw = str(ids[0]) if isinstance(ids, (list, tuple)) else str(ids)
        parts = raw.split("|")
        aid = parts[0].strip()
        cid = parts[1] if len(parts) > 1 else ""
        play = parts[2] if len(parts) > 2 else ""
        name, pic, plays = SITE_NAME, "", []
        data = (self._json(API + "/albums/album/avlistinfo?aid=%s&size=200&page=1" % aid).get("data") or {})
        eps = data.get("epsodelist") or []
        for ep in eps:
            u = (ep.get("playUrl") or "").replace("http://", "https://")
            if not u:
                continue
            label = ep.get("shortTitle") or ("第%s集" % ep.get("order", len(plays) + 1))
            plays.append(str(label).replace("$", "").replace("#", "") + "$" + u)
            if not pic:
                pic = (ep.get("imageUrl") or "").replace("http://", "https://")
        if not plays and play:
            plays = ["正片$" + play]
        if eps:
            name = eps[0].get("albumName") or eps[0].get("name") or name
        return {"list": [{"vod_id": raw, "vod_name": name, "vod_pic": pic,
                          "vod_play_from": "爱奇艺", "vod_play_url": "#".join(plays) if plays else "正片$" + HOST}]}
    def playerContent(self, flag, id, vipFlags):
        if re.search(r"\.(m3u8|mp4)(\?|$)", str(id)):
            return {"parse": 0, "url": id, "header": {"Referer": HOST + "/", "User-Agent": UA}}
        return {"parse": 1, "url": id, "header": {"Referer": HOST + "/", "User-Agent": UA}}
    def isVideoFormat(self, url):
        return any(x in url for x in (".m3u8", ".mp4", ".mkv", ".flv"))
    def manualVideoCheck(self):
        return False
    def localProxy(self, param):
        return None
    def destroy(self):
        pass
