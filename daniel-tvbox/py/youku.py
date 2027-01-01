# -*- coding: utf-8 -*-
# 优酷 - 小晴纯净专线自写源（官方站搜索页抓取，蜂蜜 FongMi / CatVod Spider）
import re
from urllib.parse import quote, urljoin
import sys
sys.path.append('..')
try:
    from base.spider import Spider as _Base
except Exception:
    _Base = object
requests = None  # stdlib only: Chaquo 环境不依赖 requests
HOST = "https://www.youku.com"
UA = "Mozilla/5.0 (Linux; Android 13; Mobile) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"

class Spider(_Base):
    def __init__(self):
        self.headers = {"User-Agent": UA}
        if "HOST" in globals():
            self.headers["Referer"] = HOST + "/"
    def getDependence(self):
        return ""
    def getName(self):
        return "优酷"
    def init(self, extend=""):
        self.headers = {"User-Agent": UA, "Referer": HOST + "/"}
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
    def _get(self, url):
        try:
            if requests is not None:
                r = requests.get(url, headers=self.headers, timeout=12, verify=False)
                r.encoding = "utf-8"
                return r.text
            import urllib.request, ssl
            req = urllib.request.Request(url, headers=self.headers)
            ctx = ssl._create_unverified_context()
            return self._decode(self._readall(req, ctx).decode("utf-8", "ignore"))
        except Exception:
            return ""
    def _cards(self, html):
        items, seen = [], set()
        for m in re.finditer(r'href=["\']((?:https?:)?//v\.youku\.com/v_show/id_[A-Za-z0-9=]+\.html)["\'][^>]*(?:title=["\']([^"\']+)["\'])?', html):
            url = m.group(1)
            if url.startswith("//"):
                url = "https:" + url
            if url in seen:
                continue
            seen.add(url)
            items.append({"vod_id": url, "vod_name": (m.group(2) or "优酷视频").strip(), "vod_pic": "", "vod_remarks": ""})
        return items
    def homeContent(self, filter):
        self._home_list = {"class": [{"type_id": "电影", "type_name": "电影"}, {"type_id": "电视剧", "type_name": "电视剧"},
                          {"type_id": "综艺", "type_name": "综艺"}, {"type_id": "动漫", "type_name": "动漫"}],
                "list": self.searchContent("电影", False)["list"][:30]}.get("list", [])
        return {"class": [{"type_id": "电影", "type_name": "电影"}, {"type_id": "电视剧", "type_name": "电视剧"},
                          {"type_id": "综艺", "type_name": "综艺"}, {"type_id": "动漫", "type_name": "动漫"}],
                "list": self.searchContent("电影", False)["list"][:30]}
    def homeVideoContent(self):
        if getattr(self, "_home_list", None):
            return {"list": self._home_list}
        return {"list": self.searchContent("电影", False)["list"][:30]}
    def categoryContent(self, tid, pg, filter, extend):
        return self.searchContent(tid, False, pg)
    def searchContent(self, key, quick, pg="1"):
        html = self._get("https://search.youku.com/search_video/q_" + quote(key))
        lst = self._cards(html)
        return {"list": lst, "page": int(pg), "pagecount": 1, "limit": len(lst), "total": len(lst)}
    def detailContent(self, ids):
        url = ids[0]
        return {"list": [{"vod_id": url, "vod_name": "优酷", "vod_pic": "",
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
