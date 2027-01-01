# -*- coding: utf-8 -*-
# 公版电影 - Daniel TVBox source (own code, stdlib only)
import json
import re
import urllib.parse
import urllib.request

try:
    from base.spider import Spider as _BaseSpider
except Exception:
    class _BaseSpider(object):
        pass


class Spider(_BaseSpider):
    def __init__(self):
        self.name = "公版电影"
        self.collection = "feature_films"
        self.query = "collection:feature_films AND mediatype:movies"
        self.ua = "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36"
        self.classes = [{'type_id': 'collection:feature_films AND mediatype:movies', 'type_name': '公版电影'}, {'type_id': 'collection:feature_films AND mediatype:movies AND year:[1930 TO 1949]', 'type_name': '三四十年代'}, {'type_id': 'collection:feature_films AND mediatype:movies AND year:[1950 TO 1969]', 'type_name': '五六十年代'}]

    def getName(self):
        return self.name

    def init(self, extend=""):
        return None

    def getDependence(self):
        return ""

    def _get(self, url):
        headers = {"User-Agent": self.ua, "Accept": "application/json,text/html"}
        net = getattr(self, "net", None)
        if net is not None:
            try:
                resp = net.req(url, {"headers": headers, "timeout": 8000, "buffer": 3})
                if isinstance(resp, dict) and not resp.get("error"):
                    content = resp.get("content")
                    if isinstance(content, bytes):
                        return content.decode("utf-8", "ignore")
                    if content:
                        return str(content)
            except Exception:
                pass
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return resp.read().decode("utf-8", "ignore")
        except Exception:
            return ""

    def _search(self, q, page, rows=30):
        params = [("q", q), ("fl[]", "identifier"), ("fl[]", "title"), ("fl[]", "year"),
                  ("fl[]", "description"), ("rows", str(rows)), ("page", str(page)),
                  ("sort[]", "downloads desc"), ("output", "json")]
        url = "https://archive.org/advancedsearch.php?" + urllib.parse.urlencode(params)
        try:
            data = json.loads(self._get(url) or "{}")
            return data.get("response", {}).get("docs", []) or []
        except Exception:
            return []

    def _item(self, doc):
        ident = str(doc.get("identifier") or "")
        title = re.sub(r"<[^>]+>", "", str(doc.get("title") or ident)).strip()
        year = str(doc.get("year") or "")
        return {"vod_id": ident, "vod_name": title,
                "vod_pic": "https://archive.org/services/img/" + urllib.parse.quote(ident),
                "vod_remarks": year, "vod_year": year}

    def homeContent(self, filter):
        docs = self._search(self.query, 1)
        return {"class": self.classes, "filters": {}, "list": [self._item(d) for d in docs if d.get("identifier")]}

    def homeVideoContent(self):
        docs = self._search(self.query, 1)
        return {"list": [self._item(d) for d in docs if d.get("identifier")]}

    def categoryContent(self, tid, pg, filter, extend):
        tid = str(tid or self.query)
        pg = int(pg) if str(pg).isdigit() else 1
        docs = self._search(tid, pg)
        lst = [self._item(d) for d in docs if d.get("identifier")]
        return {"list": lst, "page": pg, "pagecount": 999, "limit": 30, "total": 9999}

    def detailContent(self, ids):
        ident = str(ids[0]) if isinstance(ids, (list, tuple)) and ids else str(ids)
        try:
            meta = json.loads(self._get("https://archive.org/metadata/" + urllib.parse.quote(ident)) or "{}")
        except Exception:
            meta = {}
        md = meta.get("metadata", {}) or {}
        files = meta.get("files", []) or []
        plays = []
        for f in files:
            fn = str(f.get("name") or "")
            if fn.lower().endswith((".mp4", ".m4v", ".webm", ".ogv")):
                url = "https://archive.org/download/" + urllib.parse.quote(ident) + "/" + urllib.parse.quote(fn)
                plays.append(fn.rsplit(".", 1)[0][:40] + "$" + url)
        if not plays:
            plays = ["播放$https://archive.org/details/" + ident]
        title = md.get("title") or ident
        if isinstance(title, list):
            title = title[0] if title else ident
        desc = md.get("description") or ""
        if isinstance(desc, list):
            desc = " ".join(str(x) for x in desc)
        vod = {"vod_id": ident, "vod_name": str(title),
               "vod_pic": "https://archive.org/services/img/" + urllib.parse.quote(ident),
               "vod_remarks": str(md.get("year") or ""), "vod_year": str(md.get("year") or ""),
               "vod_content": re.sub(r"<[^>]+>", " ", str(desc))[:500],
               "vod_play_from": "Archive", "vod_play_url": "#".join(plays[:20])}
        return {"list": [vod]}

    def searchContent(self, key, quick, pg="1"):
        wd = str(key or "")
        pg = int(pg) if str(pg).isdigit() else 1
        q = self.query + " AND title:(" + wd + ")" if wd else self.query
        docs = self._search(q, pg)
        return {"list": [self._item(d) for d in docs if d.get("identifier")], "page": pg}

    def playerContent(self, flag, id, vipFlags):
        url = str(id or "")
        direct = url.lower().split("?")[0].endswith((".mp4", ".m4v", ".webm", ".ogv", ".m3u8"))
        return {"parse": 0 if direct else 1, "jx": 0, "playUrl": "", "url": url,
                "header": {"User-Agent": self.ua}}

    def localProxy(self, params):
        return [404, "text/plain; charset=utf-8", ""]

    def proxy(self, params):
        return [404, "text/plain; charset=utf-8", ""]

    def isVideoFormat(self, url):
        return str(url).lower().split("?")[0].endswith((".mp4", ".m4v", ".webm", ".ogv", ".m3u8"))

    def manualVideoCheck(self):
        return False

    def action(self, action):
        return {"msg": "ok"}

    def destroy(self):
        return None
