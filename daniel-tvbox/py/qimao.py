# -*- coding: utf-8 -*-
# 七猫短剧 - Daniel 自有源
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

HOST = "https://7maoduanju.com"
UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 16_6_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.6.1 Mobile/15E148 Safari/604.1"
CLASSES = [
    {"type_id": "browse", "type_name": "全部短剧"},
    {"type_id": "category/最新上线", "type_name": "最新上线"},
    {"type_id": "category/热剧追更", "type_name": "热剧追更"},
    {"type_id": "category/精选推荐", "type_name": "精选推荐"},
    {"type_id": "category/魔改短剧", "type_name": "魔改短剧"},
    {"type_id": "category/免费专区", "type_name": "免费专区"},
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
        return "七猫短剧"

    def init(self, extend=""):
        if isinstance(extend, str) and extend.startswith("http"):
            self.host = extend.rstrip("/")
        return None

    def _get(self, url):
        return _fetch(url, self.headers)

    def _list(self, html):
        out, seen = [], set()
        pat = re.compile(
            r'href="(/drama/[^"]+/)"[^>]*>.*?<img src="([^"]+)" alt="([^"]*)"', re.S)
        for route, pic, title in pat.findall(html or ""):
            if route in seen or not title:
                continue
            seen.add(route)
            out.append({
                "vod_id": route, "vod_name": title.strip(), "vod_pic": pic,
                "vod_remarks": "", "style": {"type": "rect", "ratio": 0.75},
            })
        return out

    def homeContent(self, filter):
        return {"class": [dict(c) for c in CLASSES]}

    def homeVideoContent(self):
        return {"list": self._list(self._get(self.host + "/browse/"))}

    def categoryContent(self, tid, pg, filter, extend):
        page = max(1, int(pg or 1))
        cid = str(tid or "browse").strip("/")
        url = self.host + "/" + quote(cid, safe="/") + "/"
        if page > 1:
            url += "?page=%d" % page
        items = self._list(self._get(url))
        return {"list": items, "page": page,
                "pagecount": page + 1 if len(items) >= 18 else page,
                "limit": 30, "total": 0}

    def searchContent(self, key, quick, pg="1"):
        page = max(1, int(pg or 1))
        items = self._list(self._get(
            self.host + "/search/?q=" + quote(str(key or ""))))
        return {"list": items, "page": page, "pagecount": page, "limit": 30, "total": len(items)}

    def detailContent(self, ids):
        out = []
        for vid in ids or []:
            route = str(vid)
            html = self._get(route if route.startswith("http")
                             else self.host + "/" + route.lstrip("/"))
            title = ""
            m = re.search(r"<title>《([^》]+)》", html or "")
            if m:
                title = m.group(1)
            pic_m = re.search(r'property="og:image" content="([^"]+)"', html or "")
            desc_m = re.search(r'name="description" content="([^"]+)"', html or "")
            plays = []
            seen = set()
            for link in re.findall(r'href="(/play/[^"]+)"', html or ""):
                link = link.replace("&amp;", "&")
                if link not in seen:
                    seen.add(link)
                    plays.append(link)
            eps = ["第%d集$%s" % (i + 1, json.dumps({"p": link}))
                   for i, link in enumerate(plays)]
            if title and eps:
                out.append({
                    "vod_id": route, "vod_name": title,
                    "vod_pic": pic_m.group(1) if pic_m else "",
                    "vod_remarks": "%d集" % len(eps),
                    "vod_content": desc_m.group(1) if desc_m else "",
                    "vod_play_from": "七猫专线", "vod_play_url": "#".join(eps),
                    "style": {"type": "rect", "ratio": 0.75},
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
