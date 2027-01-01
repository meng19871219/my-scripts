# -*- coding: utf-8 -*-
# 野果短剧 - Daniel 自有源
import json
import re
import sys
from urllib.parse import quote
from urllib.request import Request, urlopen


sys.path.append('..')
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

HOST = "https://yeguodj.com"
UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 16_6_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.6.1 Mobile/15E148 Safari/604.1"


def _fetch(url, headers):
    try:
        req = Request(url, headers=headers)
        with urlopen(req, timeout=15) as r:
            if r.status == 200:
                return r.read().decode("utf-8", "ignore")
    except Exception:
        pass
    return ""

class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.host = HOST
        self.headers = {"User-Agent": UA, "Referer": HOST + "/"}

    def getName(self):
        return "野果短剧"

    def init(self, extend=""):
        if isinstance(extend, str) and extend.startswith("http"):
            self.host = extend.rstrip("/")
        return None

    def _get(self, url):
        return _fetch(url, self.headers)

    def _nuxt(self, html):
        m = re.search(r'id="__NUXT_DATA__"[^>]*>(.*?)</script>', html or "", re.S)
        if not m:
            return []
        try:
            arr = json.loads(m.group(1))
            return arr if isinstance(arr, list) else []
        except Exception:
            return []

    @staticmethod
    def _v(arr, val):
        if isinstance(val, bool):
            return val
        if isinstance(val, (int, float)) and int(val) < len(arr):
            return arr[int(val)]
        return val

    def _list(self, html):
        arr = self._nuxt(html)
        out, seen = [], set()
        for it in arr:
            if not isinstance(it, dict) or "video_id" not in it or "title" not in it:
                continue
            vid = self._v(arr, it.get("video_id"))
            title = self._v(arr, it.get("title"))
            if not vid or not title or not isinstance(title, str) or str(vid) in seen:
                continue
            seen.add(str(vid))
            cover = self._v(arr, it.get("cover"))
            eps = self._v(arr, it.get("latest_regular_episode"))
            out.append({
                "vod_id": str(vid), "vod_name": title.strip(),
                "vod_pic": cover if isinstance(cover, str) else "",
                "vod_remarks": ("更新至%s集" % eps) if eps else "",
                "style": {"type": "rect", "ratio": 0.56},
            })
        return out

    def homeContent(self, filter):
        return {"class": [{"type_id": "home", "type_name": "最新短剧"}]}

    def homeVideoContent(self):
        return {"list": self._list(self._get(self.host + "/"))}

    def categoryContent(self, tid, pg, filter, extend):
        page = max(1, int(pg or 1))
        url = self.host + "/" + ("" if page == 1 else "?page=%d" % page)
        items = self._list(self._get(url))
        return {"list": items, "page": page,
                "pagecount": page + 1 if items else page, "limit": 30, "total": 0}

    def searchContent(self, key, quick, pg="1"):
        page = max(1, int(pg or 1))
        items = []
        for url in (self.host + "/search/?keyword=" + quote(str(key or "")),
                    self.host + "/search/" + quote(str(key or ""), safe="")):
            items = self._list(self._get(url))
            if items:
                break
        return {"list": items, "page": page, "pagecount": page, "limit": 30, "total": len(items)}

    def detailContent(self, ids):
        out = []
        for vid in ids or []:
            html = self._get("%s/drama/detail/%s/" % (self.host, vid))
            arr = self._nuxt(html)
            title, pic, desc, total, cur = "", "", "", 0, ""
            for it in arr:
                if isinstance(it, dict) and "episode_count" in it and "title" in it:
                    if str(self._v(arr, it.get("video_id"))) != str(vid):
                        continue
                    title = self._v(arr, it.get("title")) or ""
                    pic = self._v(arr, it.get("cover")) or ""
                    desc = self._v(arr, it.get("description")) or ""
                    total = self._v(arr, it.get("episode_count")) or 0
                    cur = self._v(arr, it.get("current_episode_id")) or ""
                    break
            if not title:
                m = re.search(r"<title>([^<]+)</title>", html or "")
                title = m.group(1).split("-")[0].strip() if m else ""
            try:
                total = int(total)
            except Exception:
                total = 0
            eps = []
            if total:
                eps = ["第%d集$%s" % (i, json.dumps({"vid": str(vid), "ep": i, "eid": str(cur)}))
                       for i in range(1, total + 1)]
            if title and eps:
                out.append({
                    "vod_id": str(vid), "vod_name": title, "vod_pic": pic,
                    "vod_remarks": "%d集" % len(eps), "vod_content": desc,
                    "vod_play_from": "野果专线", "vod_play_url": "#".join(eps),
                    "style": {"type": "rect", "ratio": 0.56},
                })
        return {"list": out}

    def playerContent(self, flag, id, vipFlags):
        try:
            d = json.loads(id)
            url = "%s/drama/detail/%s/" % (self.host, d.get("vid", ""))
        except Exception:
            url = self.host + "/"
        html = self._get(url)
        m = re.search(r'https?://[^"\'\s\\]+\.m3u8[^"\'\s\\]*', html or "")
        headers = {"User-Agent": UA, "Referer": self.host + "/"}
        if m:
            return {"parse": 0, "playUrl": "", "url": m.group(0).replace("\\u002F", "/"),
                    "header": headers}
        return {"parse": 1, "playUrl": "", "url": url, "header": headers}

    def isVideoFormat(self, url):
        return str(url).split("?")[0].lower().endswith((".m3u8", ".mp4", ".flv", ".ts"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        return None
