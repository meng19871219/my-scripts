#!/usr/bin/python
# coding=utf-8
# Huyamba (ХУЯМБА) Yingxia/TVBox py source, 2026-12-29
import sys
import re
from urllib.parse import quote

sys.path.append('..')
try:
    from base.spider import Spider
except Exception:
    class Spider:
        pass

try:
    import requests
except Exception:
    requests = None


class Spider(Spider):
    def init(self, extend=""):
        self.host = "https://mamba.huyamba.icu"
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Referer": self.host + "/",
        }

    def getName(self):
        return "Huyamba"

    def _get(self, url):
        if requests is not None:
            r = requests.get(url, headers=self.headers, timeout=20)
            r.encoding = "utf-8"
            return r.text
        import urllib.request
        req = urllib.request.Request(url, headers=self.headers)
        return urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "ignore")

    def _parse_list(self, html):
        videos = []
        seen = set()
        pat = re.compile(
            r'<a class="card" href="(?:https?://[^"]+)?/video/(\d+)/" title="([^"]*)"[^>]*>.*?'
            r'data-original="([^"]+)"',
            re.S,
        )
        for vid, title, pic in pat.findall(html):
            if vid in seen:
                continue
            seen.add(vid)
            videos.append({
                "vod_id": vid,
                "vod_name": title.strip(),
                "vod_pic": pic,
                "vod_remarks": "",
            })
        return videos

    def homeContent(self, filter):
        classes = [
            {"type_id": "videos", "type_name": "最新"},
            {"type_id": "videos/?by=most_viewed", "type_name": "最热"},
            {"type_id": "videos/?by=duration", "type_name": "长片"},
            {"type_id": "videos/?by=most_favourited", "type_name": "收藏"},
        ]
        return {"class": classes, "filters": {}}

    def homeVideoContent(self):
        return {"list": self._parse_list(self._get(self.host + "/videos/"))}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        base = tid if tid.endswith("/") or "?" in tid else tid + "/"
        sep = "&" if "?" in base else "?"
        url = f"{self.host}/{base}{sep}from={pg}" if pg > 1 else f"{self.host}/{base}"
        videos = self._parse_list(self._get(url))
        return {"list": videos, "page": pg, "pagecount": pg + 1 if videos else pg,
                "limit": len(videos), "total": 9999}

    def searchContent(self, key, quick, pg="1"):
        pg = int(pg or 1)
        url = f"{self.host}/search/{quote(key)}/"
        if pg > 1:
            url += f"?from={pg}"
        videos = self._parse_list(self._get(url))
        return {"list": videos, "page": pg, "pagecount": pg + 1 if videos else pg}

    def detailContent(self, ids):
        vid = str(ids[0]).split("|")[-1]
        html = self._get(f"{self.host}/video/{vid}/")
        m = re.search(r"<title>([^<|]+)", html)
        name = m.group(1).strip() if m else vid
        pic_m = re.search(r"preview_url: '([^']+)'", html)
        vod = {
            "vod_id": vid,
            "vod_name": name,
            "vod_pic": pic_m.group(1) if pic_m else "",
            "vod_play_from": "Huyamba",
            "vod_play_url": f"播放${vid}",
        }
        return {"list": [vod]}

    def playerContent(self, flag, id, vipFlags):
        vid = str(id).split("|")[-1]
        html = self._get(f"{self.host}/video/{vid}/")
        m = re.search(r"video_url: '([^']+)'", html)
        url = m.group(1) if m else ""
        return {"parse": 0, "playUrl": "", "url": url,
                "header": {"User-Agent": self.headers["User-Agent"],
                           "Referer": f"{self.host}/video/{vid}/"}}
