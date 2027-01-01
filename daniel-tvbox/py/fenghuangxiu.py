# -*- coding: utf-8 -*-
# 凤凰秀 - 小晴纯净专线自写源（蜂蜜 FongMi / CatVod Spider 接口）
# 只取目标域名 fengshows.com / api.fengshows.cn，代码自写
import re, json
from urllib.parse import urljoin
import sys
sys.path.append('..')
try:
    from base.spider import Spider as _Base
except Exception:
    _Base = object
requests = None  # stdlib only

HOST = "https://www.fengshows.com"
API = "https://api.fengshows.cn"
SITE_NAME = "凤凰秀"
CATS = [('live', '频道直播'), ('video', '视频栏目'), ('news', '新闻资讯'), ('hongkongv', '香港V')]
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
    def _get(self, url, app=False):
        try:
            import urllib.request, ssl
            headers = dict(self.headers)
            if app:
                headers.update({"User-Agent": "FengWatch/5.4.2 (iPhone; iOS 16.1.2; Scale/3.00)",
                                "fengshows-client": "app(ios,5040213);iPhone15,3;16.1.2",
                                "Referer": "https://m.fengshows.com/"})
            req = urllib.request.Request(url, headers=headers)
            ctx = ssl._create_unverified_context()
            return self._readall(req, ctx).decode("utf-8", "ignore")
        except Exception:
            return ""
    def _lives(self):
        try:
            data = json.loads(self._get(API + "/live/list-with-cover?live_type=tv&page=1&page_size=20", app=True))
        except Exception:
            data = []
        out = []
        for it in data if isinstance(data, list) else []:
            vid = str(it.get("_id") or it.get("id") or "")
            name = it.get("title") or it.get("name") or ""
            if not vid or not name:
                continue
            pic = str(it.get("cover") or "").replace("http://", "https://")
            out.append({"vod_id": "live:" + vid, "vod_name": name, "vod_pic": pic, "vod_remarks": "直播"})
        return out
    def _cards(self, html, prefix="video"):
        items, seen = [], set()
        for m in re.finditer(r'<a[^>]+href=["\']((?:https?://(?:www|m)\.fengshows\.com)?/(?:video|news|hongkongv|p)/[^"\']+)["\'][^>]*>(.*?)</a>', html, re.S | re.I):
            href, inner = m.group(1), m.group(2)
            path = re.sub(r"^https?://(?:www|m)\.fengshows\.com", "", href)
            if path in seen:
                continue
            tm = re.search(r'(?:title|alt)=["\']([^"\']{2,60})["\']', inner)
            title = tm.group(1).strip() if tm else re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", inner)).strip()
            if not title or len(title) < 2:
                continue
            seen.add(path)
            pm = re.search(r'(?:data-src|src)=["\']([^"\']+\.(?:jpg|jpeg|png|webp)[^"\']*)["\']', inner, re.I)
            pic = urljoin(HOST + "/", pm.group(1)) if pm else ""
            items.append({"vod_id": prefix + ":" + path, "vod_name": title[:60], "vod_pic": pic, "vod_remarks": "凤凰秀"})
        return items
    def homeContent(self, filter):
        self._home_list = self._lives()
        if len(self._home_list) < 10:
            self._home_list += self._cards(self._get(HOST + "/video"))[:24 - len(self._home_list)]
        return {"class": [{"type_id": k, "type_name": v} for k, v in CATS], "list": self._home_list[:30]}
    def homeVideoContent(self):
        if getattr(self, "_home_list", None):
            return {"list": self._home_list}
        return {"list": self._lives()[:30]}
    def categoryContent(self, tid, pg, filter, extend):
        tid = str(tid or "video")
        if tid == "live":
            lst = self._lives()
        else:
            lst = self._cards(self._get(HOST + "/" + tid), tid)
        return {"list": lst, "page": int(pg), "pagecount": int(pg) + (1 if len(lst) >= 8 else 0),
                "limit": len(lst), "total": len(lst)}
    def searchContent(self, key, quick, pg="1"):
        lst = [v for v in self._cards(self._get(HOST + "/video")) if key in v["vod_name"]]
        return {"list": lst, "page": int(pg), "pagecount": int(pg), "limit": len(lst), "total": len(lst)}
    def detailContent(self, ids):
        raw = str(ids[0]) if isinstance(ids, (list, tuple)) else str(ids)
        kind, _, vid = raw.partition(":")
        name, pic, play = SITE_NAME, "", ""
        if kind == "live":
            try:
                data = json.loads(self._get(API + "/live/list-with-cover?live_type=tv&page=1&page_size=20", app=True))
            except Exception:
                data = []
            for it in data if isinstance(data, list) else []:
                if str(it.get("_id") or "") == vid:
                    name = it.get("title") or name
                    pic = str(it.get("cover") or "").replace("http://", "https://")
                    for k in ("live_url_fhd", "live_url_hd", "live_url", "live_url_sd"):
                        if it.get(k):
                            play = str(it[k]); break
                    break
            play = play or HOST + "/live"
            label = "直播"
        else:
            page = vid if vid.startswith("http") else urljoin(HOST + "/", vid)
            html = self._get(page)
            tm = re.search(r"<title[^>]*>([^<]+)</title>", html, re.I)
            if tm:
                name = re.split(r"\s*[-_|]\s*", tm.group(1).strip())[0] or name
            sm = re.search(r'https?://[^\s"\']+\.(?:m3u8|mp4|flv)[^\s"\']*', html)
            play = sm.group(0) if sm else page
            label = "播放"
        return {"list": [{"vod_id": raw, "vod_name": name, "vod_pic": pic,
                          "vod_play_from": "凤凰秀", "vod_play_url": label + "$" + play}]}
    def playerContent(self, flag, id, vipFlags):
        url = str(id)
        header = {"Referer": HOST + "/", "User-Agent": UA}
        if re.search(r"\.(m3u8|mp4|flv)(\?|$)", url):
            return {"parse": 0, "url": url, "header": header}
        return {"parse": 1, "url": url, "header": header}
    def isVideoFormat(self, url):
        return any(x in url for x in (".m3u8", ".mp4", ".mkv", ".flv"))
    def manualVideoCheck(self):
        return False
    def localProxy(self, param):
        return None
    def destroy(self):
        pass
