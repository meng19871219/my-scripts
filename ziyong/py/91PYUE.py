# -*- coding: utf-8 -*-
import sys
import re
import json
import base64
import requests
from urllib.parse import quote, unquote
sys.path.append('..')
from base.spider import Spider


class Spider(Spider):
    def init(self, extend=""):
        self.host = "https://www.91pyue.click"
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Linux; Android 11; SAMSUNG SM-G973U) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/87.0.4280.141 Mobile Safari/537.36",
            "Referer": self.host + "/",
            "Origin": self.host
        }
        # maotype 20-51 为视频分类（52-67 为图文/小说，不收）
        self.classes = [
            (20, "91国产"), (21, "日本无码"), (22, "日本有码"), (23, "中文字幕"),
            (24, "91三级"), (25, "巨乳系列"), (26, "人妻激情"), (27, "欧美极品"),
            (28, "制服诱惑"), (29, "自拍偷拍"), (30, "强奸乱伦"), (31, "人妖视频"),
            (32, "绝美少女"), (33, "首次亮相"), (34, "HEY诱惑"), (35, "独家DMM"),
            (36, "91主播"), (37, "日韩精品"), (38, "激情口交"), (39, "动漫电影"),
            (40, "极骚萝莉"), (41, "HEYZO"), (42, "高潮喷吹"), (43, "自慰颜射"),
            (44, "波多野结衣"), (45, "天使萌"), (46, "深田咏美"), (47, "吉泽明步"),
            (48, "天海翼"), (49, "三上悠亚"), (50, "桥本有菜"), (51, "苍井空"),
        ]

    def getName(self):
        return "91PYUE"

    def isVideoFormat(self, url):
        return bool(re.search(r'\.(m3u8|mp4|flv|avi|mkv|mov|ts)(\?|$)', url or "", re.I))

    def manualVideoCheck(self):
        return False

    def homeContent(self, filter):
        return {
            "class": [
                {"type_id": str(tid), "type_name": name}
                for tid, name in self.classes
            ]
        }

    def homeVideoContent(self):
        return {"list": self.parseList(self.get(self.host + "/"))}

    def categoryContent(self, tid, pg, filter, extend):
        # 第1页 /maotype/{tid}/，翻页必须用连字符 /maotype/{tid}-{pg}/
        if str(pg) == "1":
            url = self.host + "/maotype/" + str(tid) + "/"
        else:
            url = self.host + "/maotype/" + str(tid) + "-" + str(pg) + "/"
        lst = self.parseList(self.get(url))
        return {
            "page": int(pg),
            "pagecount": int(pg) + 1 if len(lst) >= 24 else int(pg),
            "limit": 24,
            "total": 999999,
            "list": lst
        }

    def detailContent(self, ids):
        # 本站无独立详情页，列表直达播放页 /maoplay/{id}-1-1/
        vid = str(ids[0])
        m = re.search(r'(\d+)', vid)
        vid = m.group(1) if m else vid
        play_url = self.host + "/maoplay/" + vid + "-1-1/"
        html = self.get(play_url)
        name = self.clean(
            self.match(html, r'<h1[^>]*>(.*?)</h1>')
            or self.match(html, r'<title>(.*?)\s*[-|]')
        )
        pic = self.fix(
            self.match(html, r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)')
            or self.match(html, r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']')
        )
        # 线路数：数页面上的“线路N”按钮，默认 1 条
        lines = sorted(set(re.findall(r'线路\s*(\d+)', html or "")))
        play_from = []
        play_urls = []
        for n in (lines or ["1"]):
            play_from.append("线路" + n)
            play_urls.append(
                "正片$" + self.host + "/maoplay/" + vid + "-" + n + "-1/"
            )
        return {
            "list": [{
                "vod_id": vid,
                "vod_name": name,
                "vod_pic": pic,
                "vod_remarks": "",
                "vod_year": "",
                "vod_area": "",
                "vod_actor": "",
                "vod_director": "",
                "vod_content": "",
                "vod_play_from": "$$$".join(play_from),
                "vod_play_url": "$$$".join(play_urls)
            }]
        }

    def searchContent(self, key, quick, pg="1"):
        k = quote(key)
        if str(pg) == "1":
            url = self.host + "/vod/search/?wd=" + k
        else:
            url = self.host + "/vod/search/wd/" + k + "/page/" + str(pg) + "/"
        lst = self.parseList(self.get(url))
        return {
            "list": lst,
            "page": int(pg),
            "pagecount": int(pg) + 1 if len(lst) >= 24 else int(pg),
            "limit": 24,
            "total": 999999
        }

    def playerContent(self, flag, id, vipFlags):
        url = str(id)
        if self.isVideoFormat(url):
            return {"parse": 0, "url": url, "header": self.headers}
        # 抓播放页，依次尝试：player 配置 JSON → 页面直链 → iframe 内直链
        stream = self.extractStream(self.get(url), depth=0)
        if stream:
            return {"parse": 0, "url": stream, "header": self.headers}
        # 兜底：交给映匣嗅探播放页
        return {"parse": 1, "url": url, "header": self.headers}

    def localProxy(self, param):
        return [404, "text/plain", "", ""]

    def destroy(self):
        return "正在Destroy"

    # ---------- 工具 ----------

    def get(self, url):
        try:
            r = requests.get(url, headers=self.headers, timeout=15)
            r.encoding = r.apparent_encoding or "utf-8"
            return r.text
        except Exception:
            return ""

    def match(self, text, rule):
        m = re.search(rule, text or "", re.S)
        return m.group(1) if m else ""

    def clean(self, text):
        text = re.sub(r"<.*?>", "", text or "")
        text = text.replace("&nbsp;", " ").replace("&amp;", "&")
        text = text.replace("&quot;", '"').replace("&#39;", "'")
        return re.sub(r"\s+", " ", text).strip()

    def fix(self, url):
        if not url:
            return ""
        url = url.replace("\\/", "/").strip()
        if url.startswith("//"):
            return "https:" + url
        if url.startswith("/"):
            return self.host + url
        return url

    def parseList(self, html):
        # 每条卡片有两个同 href 链接：封面链（title=标题，可见文本为日期）
        # 与标题链。按 id 合并两边的信息，保序输出。
        items = {}
        order = []
        html = html or ""
        for m in re.finditer(
            r'<a[^>]+href=["\'][^"\']*?/maoplay/(\d+)-\d+-\d+/["\'][^>]*>([\s\S]*?)</a>',
            html, re.S
        ):
            vid = m.group(1)
            block = m.group(0)
            inner = m.group(2)
            if vid not in items:
                items[vid] = {
                    "vod_id": vid, "vod_name": "",
                    "vod_pic": "", "vod_remarks": ""
                }
                order.append(vid)
            item = items[vid]
            name = self.clean(
                self.match(block, r'<img[^>]+alt=["\']([^"\']+)')
                or self.match(block, r'title=["\']([^"\']+)')
                or inner
            )
            if name and not re.fullmatch(r'\d{4}-\d{2}-\d{2}', name):
                if not item["vod_name"]:
                    item["vod_name"] = name
            if not item["vod_pic"]:
                item["vod_pic"] = self.fix(
                    self.match(block, r'data-original=["\']([^"\']+)')
                    or self.match(block, r'data-src=["\']([^"\']+)')
                    or self.match(block, r'<img[^>]+src=["\']([^"\']+)')
                    or self.match(block, r'url\(["\']?([^"\')]+/upload/vod/[^"\')]+)')
                    or self.match(block, r'(https?://[^"\'\s]+/upload/vod/[^"\'\s]+)')
                )
            if not item["vod_remarks"]:
                item["vod_remarks"] = self.match(
                    self.clean(inner), r'(\d{4}-\d{2}-\d{2})'
                )
        return [items[v] for v in order if items[v]["vod_name"]]

    def jsUnescape(self, text):
        # JS unescape：处理 %uXXXX 与普通 %XX
        text = re.sub(
            r'%u([0-9a-fA-F]{4})',
            lambda m: chr(int(m.group(1), 16)),
            text or ""
        )
        return unquote(text)

    def extractStream(self, html, depth=0):
        if not html or depth > 2:
            return ""
        # 1) MacCMS 风格 player_aaaa 配置（本站已确认：url 即 m3u8 直链，
        #    encrypt 1=unescape，2=base64 后 unescape，0=明文）
        for var in ("player_aaaa", "player_data"):
            seg = self.match(html, var + r'\s*=\s*(\{[\s\S]*?\})\s*;?\s*(?:</script>|var\s|$)')
            if not seg:
                seg = self.match(html, var + r'\s*=\s*(\{[\s\S]{0,4000}?\})')
            if seg:
                try:
                    data = json.loads(seg)
                except Exception:
                    data = {
                        "url": self.match(seg, r'"url"\s*:\s*"([^"]*)"'),
                        "encrypt": self.match(seg, r'"encrypt"\s*:\s*"?(\d+)"?') or "0",
                    }
                u = data.get("url", "") if isinstance(data, dict) else ""
                encrypt = str(data.get("encrypt", "0")) if isinstance(data, dict) else "0"
                if u:
                    if encrypt == "1":
                        u = self.jsUnescape(u)
                    elif encrypt == "2":
                        try:
                            u = self.jsUnescape(
                                base64.b64decode(u).decode("utf-8", "ignore")
                            )
                        except Exception:
                            pass
                    u = self.fix(u)
                    if self.isVideoFormat(u):
                        return u
                    if u.startswith("http"):
                        # url 可能是解析页，进去再找一层
                        found = self.extractStream(self.get(u), depth + 1)
                        if found:
                            return found
        # 2) 页面里直接出现的 m3u8/mp4
        for m in re.finditer(r'https?:\\?/\\?/[^"\'\s<>]+?\.(?:m3u8|mp4)(?:\?[^"\'\s<>]*)?', html):
            u = m.group(0).replace("\\/", "/")
            if "ad" not in u.lower():
                return u
        # 3) iframe 播放器页，进去找
        for m in re.finditer(r'<iframe[^>]+src=["\']([^"\']+)["\']', html, re.I):
            src = self.fix(m.group(1))
            # 本站 dplayer.html 靠父页传流、单独打开无流；/1.html 是广告，均跳过
            if not src or src == self.host + "/" or "/static/player/" in src \
                    or src.endswith("/1.html"):
                continue
            if self.isVideoFormat(src):
                return src
            found = self.extractStream(self.get(src), depth + 1)
            if found:
                return found
        return ""
