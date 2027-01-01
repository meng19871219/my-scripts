# -*- coding: utf-8 -*-
# 橙果短剧 - Daniel 自有源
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

HOST = "https://chengguodj.com"
UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 16_6_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.6.1 Mobile/15E148 Safari/604.1"
CLASSES = [
    {"type_id": "yuanchuang", "type_name": "原创短剧"},
    {"type_id": "mogai", "type_name": "魔改短剧"},
    {"type_id": "manju", "type_name": "漫剧"},
    {"type_id": "zhenren", "type_name": "真人短剧"},
    {"type_id": "aiduanju", "type_name": "AI短剧"},
    {"type_id": "browse", "type_name": "片库索引"},
]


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
        return "橙果短剧"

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
            if not isinstance(it, dict) or "title" not in it:
                continue
            title = self._v(arr, it.get("title"))
            route = self._v(arr, it.get("detail_route"))
            if not route:
                slug = self._v(arr, it.get("slug"))
                route = "/drama/" + str(slug) if slug else ""
            if not title or not isinstance(title, str) or not route or route in seen:
                continue
            seen.add(route)
            pic = ""
            cover = self._v(arr, it.get("cover"))
            if isinstance(cover, dict):
                pic = self._v(arr, cover.get("url")) or ""
            eps = self._v(arr, it.get("total_episode_count"))
            out.append({
                "vod_id": route,
                "vod_name": title.strip(),
                "vod_pic": pic if isinstance(pic, str) else "",
                "vod_remarks": ("%s集" % eps) if eps else "",
                "style": {"type": "rect", "ratio": 0.56},
            })
        return out

    def homeContent(self, filter):
        return {"class": [dict(c) for c in CLASSES]}

    def homeVideoContent(self):
        return {"list": self._list(self._get(self.host + "/yuanchuang"))}

    def categoryContent(self, tid, pg, filter, extend):
        page = max(1, int(pg or 1))
        cid = str(tid or "yuanchuang").strip("/")
        url = self.host + "/" + cid + ("" if page == 1 else "/page-%d" % page)
        items = self._list(self._get(url))
        return {"list": items, "page": page,
                "pagecount": page + 1 if len(items) >= 20 else page,
                "limit": 30, "total": 0}

    def searchContent(self, key, quick, pg="1"):
        page = max(1, int(pg or 1))
        url = self.host + "/search/" + quote(str(key or ""), safe="")
        if page > 1:
            url += "/page-%d" % page
        items = self._list(self._get(url))
        return {"list": items, "page": page, "pagecount": page, "limit": 30, "total": len(items)}

    def detailContent(self, ids):
        out = []
        for vid in ids or []:
            route = str(vid)
            html = self._get(route if route.startswith("http") else self.host + "/" + route.lstrip("/"))
            arr = self._nuxt(html)
            title, pic, desc, total = "", "", "", 0
            m = re.search(r"<title>([^<]+)</title>", html or "")
            if m:
                title = m.group(1).split("-")[0].replace("在线观看", "").strip()
            dm = re.search(r'name="description"[^>]+content="([^"]+)"', html or "")
            if dm:
                desc = dm.group(1)
            slug = route.strip("/").split("/")[-1]
            for it in arr:
                if isinstance(it, dict) and "total_episode_count" in it:
                    t = self._v(arr, it.get("total_episode_count"))
                    if isinstance(t, (int, float)) and t > 0:
                        total = int(t)
                    cover = self._v(arr, it.get("cover"))
                    if isinstance(cover, dict):
                        pic = self._v(arr, cover.get("url")) or pic
                    break
            eps = []
            if total:
                eps = ["第%d集$%s" % (i, json.dumps({"p": "/play/%s/%d" % (slug, i)}))
                       for i in range(1, total + 1)]
            else:
                for link in sorted(set(re.findall(r'href="(/play/[^"]+)"', html or ""))):
                    if slug in link:
                        eps.append("第%s集$%s" % (link.rstrip("/").split("/")[-1],
                                                   json.dumps({"p": link})))
            if title and eps:
                out.append({
                    "vod_id": route, "vod_name": title, "vod_pic": pic or "",
                    "vod_remarks": "%d集" % len(eps), "vod_content": desc,
                    "vod_play_from": "橙果专线", "vod_play_url": "#".join(eps),
                    "style": {"type": "rect", "ratio": 0.56},
                })
        return {"list": out}

    def playerContent(self, flag, id, vipFlags):
        try:
            path = json.loads(id).get("p", "")
        except Exception:
            path = str(id or "")
        url = path if path.startswith("http") else self.host + "/" + path.lstrip("/")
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
