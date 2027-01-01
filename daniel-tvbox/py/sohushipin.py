# -*- coding: utf-8 -*-
# 搜狐视频 - 小晴纯净专线自写源（蜂蜜 FongMi / CatVod Spider 接口）
# 只取目标域名 api.tv.sohu.com / m.tv.sohu.com，代码自写
import re, json
from urllib.parse import quote
import sys
sys.path.append('..')
try:
    from base.spider import Spider as _Base
except Exception:
    _Base = object
requests = None  # stdlib only

HOST = "https://tv.sohu.com"
API = "https://api.tv.sohu.com"
MAPI = "https://m.tv.sohu.com"
SITE_NAME = "搜狐视频"
CATS = [('1', '电影'), ('2', '电视剧'), ('7', '综艺'), ('16', '动漫'), ('8', '纪录片')]
UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 16_6 like Mac OS X) AppleWebKit/605.1.15 Version/16.6 Mobile/15E148 Safari/604.1"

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
        aid = str(it.get("aid") or "")
        name = it.get("album_name") or it.get("video_name") or ""
        if not aid or not name:
            return None
        pic = it.get("ver_high_pic") or it.get("hor_high_pic") or it.get("ver_big_pic") or ""
        return {"vod_id": aid, "vod_name": name, "vod_pic": pic.replace("http://", "https://"),
                "vod_remarks": str(it.get("tip") or it.get("latest_video_count_tip") or "")[:30]}
    def _channel(self, cid, pg):
        data = (self._json(API + "/v4/search/channel.json?cid=%s&page=%s&page_size=24" % (cid, pg)).get("data") or {})
        out = []
        for it in data.get("videos") or []:
            v = self._item(it)
            if v: out.append(v)
        return out, int(data.get("count") or len(out))
    def homeContent(self, filter):
        self._home_list, _ = self._channel("1", 1)
        if not self._home_list:
            self._home_list, _ = self._channel("2", 1)
        return {"class": [{"type_id": k, "type_name": v} for k, v in CATS], "list": self._home_list[:30]}
    def homeVideoContent(self):
        if getattr(self, "_home_list", None):
            return {"list": self._home_list}
        lst, _ = self._channel("1", 1)
        return {"list": lst[:30]}
    def categoryContent(self, tid, pg, filter, extend):
        lst, total = self._channel(str(tid), pg)
        pc = max(1, (total + 23) // 24) if total else int(pg)
        return {"list": lst, "page": int(pg), "pagecount": pc, "limit": len(lst), "total": total}
    def searchContent(self, key, quick, pg="1"):
        out = []
        for path in ("/v4/search/album.json", "/v4/search/video.json"):
            data = (self._json(API + path + "?key=%s&keyword=%s&page=%s&page_size=20" % (quote(key), quote(key), pg)).get("data") or {})
            for it in data.get("albums") or data.get("videos") or []:
                v = self._item(it)
                if v: out.append(v)
            if out:
                break
        return {"list": out, "page": int(pg), "pagecount": int(pg) + (1 if out else 0), "limit": len(out), "total": len(out)}
    def detailContent(self, ids):
        aid = str(ids[0]).split("_")[0] if isinstance(ids, (list, tuple)) else str(ids)
        info = (self._json(API + "/v4/album/info/%s.json" % aid).get("data") or {})
        plays, page = [], 1
        while page <= 10:
            body = (self._json(API + "/v4/album/videos/%s.json?page=%s&page_size=50" % (aid, page)).get("data") or {})
            part = body.get("videos") or []
            for ep in part:
                vid = str(ep.get("vid") or "")
                if not vid:
                    continue
                label = ep.get("albumVideoShowName") or ep.get("video_name") or ("第%s集" % (len(plays) + 1))
                plays.append(str(label).replace("$", "").replace("#", "") + "$vid:" + vid)
            if len(part) < 50:
                break
            page += 1
        if not plays:
            plays = ["正片$aid:" + aid]
        pic = info.get("ver_high_pic") or info.get("hor_high_pic") or ""
        return {"list": [{"vod_id": aid, "vod_name": info.get("album_name") or info.get("video_name") or aid,
                          "vod_pic": pic.replace("http://", "https://"),
                          "vod_content": str(info.get("album_desc") or "")[:500],
                          "vod_play_from": "搜狐视频", "vod_play_url": "#".join(plays)}]}
    def playerContent(self, flag, id, vipFlags):
        play = str(id or "")
        header = {"Referer": HOST + "/", "User-Agent": UA}
        if re.search(r"\.(m3u8|mp4)(\?|$)", play):
            return {"parse": 0, "url": play.replace("http://", "https://"), "header": header}
        vid = ""
        if play.startswith("vid:"):
            vid = play[4:]
        elif play.startswith("aid:"):
            body = (self._json(API + "/v4/album/videos/%s.json?page=1&page_size=1" % play[4:]).get("data") or {})
            vs = body.get("videos") or []
            vid = str(vs[0].get("vid") or "") if vs else ""
        if vid:
            data = self._json(MAPI + "/phone_playinfo?vid=" + vid)
            urls = ((data.get("data") or {}).get("urls") or {})
            for kind in ("mp4", "m3u8"):
                for q in ("sup", "ori", "hig", "nor"):
                    lst = (urls.get(kind) or {}).get(q) or []
                    if lst and str(lst[0]).startswith("http"):
                        return {"parse": 0, "url": str(lst[0]).replace("http://", "https://"), "header": header}
        return {"parse": 1, "url": HOST + "/", "header": header}
    def isVideoFormat(self, url):
        return any(x in url for x in (".m3u8", ".mp4", ".mkv", ".flv"))
    def manualVideoCheck(self):
        return False
    def localProxy(self, param):
        return None
    def destroy(self):
        pass
