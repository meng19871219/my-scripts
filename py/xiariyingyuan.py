# -*- coding: utf-8 -*-
"""
夏日影院 Python Spider — 兼容 FongMi/TV (T3) 与 WebHomeTV / PeekPro (T4)
站点: https://sasa01.cc/（www 会 301 到裸域）

2026-12-16 站点改版后重写（旧 /movie/<分类>、<article> 卡片、
data-player-token 全部失效，分类页 410）：
  - 分类: /vod/<slug>/（电影 dianying-gsmmb6tv、动漫 dongman-hwuyz3g5、
    电视剧 dianshiju-7jcqaasz、经典 jingdian-xcgyrcei、短剧 duanju-v6p4lmcv）
    筛选 query: ?page=N&area=港台&type=剧情&year=2024&sort=推荐值
  - 卡片: <a class="card ..." href="/vod/<slug>.html">，
    封面 img[data-site-cover]（src 是 placeholder，别取），h3 标题，
    span.cov-badge 备注（正片/HD中字等），attr 里年份
  - 详情: /vod/<slug>.html，选集 div.ep-pane[data-group-id]，
    内含 a.ep-link href="/vod/play/<slug>/<集>.html?g=<组id>"，
    组模式 data-line-mode=本地流/嵌入播放
  - 播放页: div.supercms-player[data-address]，本地流直接是 index.m3u8；
    嵌入播放是云播放页（iframe），同路径 +/index.m3u8 即本地流地址
    （与同片本地流组实测一致），探不到就 parse=1 交播放器嗅探
  - 搜索: /search/vod?keyword=<kw>&page=N
"""

import sys
import json
import re
import time
import html as _html

sys.path.append('..')

# ===== 兼容导入 =====
try:
    from base.spider import Spider
except ImportError:
    import requests as _rq
    try:
        import urllib3
        urllib3.disable_warnings()
    except Exception:
        pass

    class Spider:
        def fetch(self, url, headers=None, **kw):
            timeout = kw.pop('timeout', 15)
            r = _rq.get(url, headers=headers, timeout=timeout, verify=False, **kw)
            r.encoding = 'utf-8'
            return r

from urllib.parse import quote, urlencode

HOST = "https://sasa01.cc"
UA = "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"

CLASSES = [
    {"type_name": "电影", "type_id": "dianying-gsmmb6tv"},
    {"type_name": "电视剧", "type_id": "dianshiju-7jcqaasz"},
    {"type_name": "动漫", "type_id": "dongman-hwuyz3g5"},
    {"type_name": "经典", "type_id": "jingdian-xcgyrcei"},
    {"type_name": "短剧", "type_id": "duanju-v6p4lmcv"},
]

_TYPE_OPTS = ["全部", "剧情", "喜剧", "动作", "爱情", "科幻", "恐怖", "战争",
              "悬疑", "奇幻", "古装", "犯罪", "家庭", "纪录", "惊悚", "历史",
              "冒险", "武侠", "西部", "灾难", "动画", "短片"]
_AREA_OPTS = ["全部", "中国大陆", "港台", "欧美", "日韩", "印度", "新马泰", "其他"]
_SORT_OPTS = [("最新", ""), ("推荐值", "推荐值"), ("总点击", "总点击"),
              ("周点击", "周点击"), ("更新正序", "更新时间:正序")]

FILTERS = {}
for _c in CLASSES:
    FILTERS[_c["type_id"]] = [
        {"key": "type", "name": "类型",
         "value": [{"n": x, "v": "" if x == "全部" else x} for x in _TYPE_OPTS]},
        {"key": "area", "name": "地区",
         "value": [{"n": x, "v": "" if x == "全部" else x} for x in _AREA_OPTS]},
        {"key": "year", "name": "年份",
         "value": [{"n": "全部", "v": ""}] +
                  [{"n": str(y), "v": str(y)} for y in range(2026, 2014, -1)]},
        {"key": "sort", "name": "排序",
         "value": [{"n": n, "v": v} for n, v in _SORT_OPTS]},
    ]

RE_CARD = re.compile(
    r'<a[^>]+href="(/vod/[^"/]+\.html)"[^>]*>(.*?)</a>', re.S)
RE_COVER = re.compile(r'data-site-cover="([^"]+)"')
RE_ALT = re.compile(r'alt="([^"]+)"')
RE_H3 = re.compile(r'<h3[^>]*>(.*?)</h3>', re.S)
RE_BADGE = re.compile(r'class="cov-badge"[^>]*>([^<]+)<')
RE_YEAR = re.compile(r'>(20\d\d|19\d\d)<')
RE_H1 = re.compile(r'<h1[^>]*>(.*?)</h1>', re.S)
RE_TITLE = re.compile(r'<title>([^<]+)')
RE_DESC = re.compile(r'<meta[^>]+name="description"[^>]+content="([^"]+)"')
RE_PANE = re.compile(
    r'<div class="ep-pane"[^>]*data-group="(\d+)"[^>]*>(.*?)(?=<div class="ep-pane"|</section>|$)',
    re.S)
RE_LINE_MODE = re.compile(r'data-line-mode="([^"]+)"')
RE_EP_LINK = re.compile(
    r'<a[^>]+class="ep-link"[^>]+href="(/vod/play/[^"]+)"[^>]*>([^<]+)</a>')
RE_PLAYER = re.compile(
    r'data-player-kind="([^"]+)"[^>]*data-address="([^"]+)"')
RE_IFRAME = re.compile(r'<iframe[^>]+src="(https?://[^"]+)"')
RE_M3U8 = re.compile(r'https?://[^\s"\'<>]+\.m3u8[^\s"\'<>]*')
RE_PAGE = re.compile(r'[?&]page=(\d+)')


def _txt(s):
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', _html.unescape(s or ''))).strip()


class Spider(Spider):

    def getName(self):
        return "夏日影院"

    def init(self, extend=""):
        self.extend = extend if isinstance(extend, str) else ""
        self.header = {
            "User-Agent": UA,
            "Referer": HOST + "/",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9",
        }
        self._page_cache = {}
        self._page_cache_time = {}

    # ===== 网络 =====
    def _html(self, url, referer=None, timeout=10, use_cache=True):
        if use_cache and url in self._page_cache:
            if time.time() - self._page_cache_time.get(url, 0) < 300:
                return self._page_cache[url]
        headers = dict(self.header)
        if referer:
            headers["Referer"] = referer
        try:
            rsp = self.fetch(url, headers=headers, timeout=timeout)
            text = rsp.text or ""
        except Exception:
            text = ""
        if use_cache and text:
            self._page_cache[url] = text
            self._page_cache_time[url] = time.time()
        return text

    @staticmethod
    def _fix_pic(pic):
        pic = _html.unescape((pic or "").strip())
        if not pic or "placeholder" in pic or pic.endswith("no-cover.svg"):
            return ""
        if pic.startswith("//"):
            return "https:" + pic
        if pic.startswith("/"):
            return HOST + pic
        return pic

    # ===== 卡片解析 =====
    def _parse_cards(self, html):
        videos, seen = [], set()
        for href, inner in RE_CARD.findall(html or ""):
            slug = href[len("/vod/"):-len(".html")]
            if slug in seen or "/" in slug:
                continue
            # 只认带封面的卡片，滤掉导航/面包屑等纯链接
            cover_m = RE_COVER.search(inner)
            if not cover_m:
                continue
            title = ""
            m = RE_H3.search(inner)
            if m:
                title = _txt(m.group(1))
            if not title:
                m = RE_ALT.search(inner)
                title = _txt(m.group(1)) if m else ""
            if not title:
                continue
            badge = RE_BADGE.search(inner)
            year = RE_YEAR.search(inner)
            seen.add(slug)
            videos.append({
                "vod_id": slug,
                "vod_name": title,
                "vod_pic": self._fix_pic(cover_m.group(1)),
                "vod_remarks": _txt(badge.group(1)) if badge else (year.group(1) if year else ""),
            })
        return videos

    # ===== 首页 =====
    def homeContent(self, filter):
        return {"class": CLASSES, "filters": FILTERS}

    def homeVideoContent(self):
        return {"list": self._parse_cards(self._html(HOST + "/"))[:72]}

    # ===== 分类 =====
    def categoryContent(self, tid, pg, filter, extend):
        try:
            page = max(1, int(pg or 1))
        except Exception:
            page = 1
        ext = {}
        if isinstance(extend, dict):
            ext = extend
        elif isinstance(extend, str) and extend:
            try:
                ext = json.loads(extend)
            except Exception:
                ext = {}
        tid = str(tid or CLASSES[0]["type_id"]).strip("/")
        if tid.startswith("vod/"):
            tid = tid[4:]
        params = {}
        if page > 1:
            params["page"] = str(page)
        for k in ("area", "type", "year", "sort"):
            if ext.get(k):
                params[k] = str(ext[k])
        url = HOST + "/vod/" + tid + "/"
        if params:
            url += "?" + urlencode(params)
        html = self._html(url)
        videos = self._parse_cards(html)
        pages = [int(p) for p in RE_PAGE.findall(html or "")]
        pagecount = max(pages) if pages else page
        total_m = re.search(r'已收录\s*<strong>(\d+)</strong>', html or "")
        if total_m:
            # 分页条只露前几页，按收录总数算真实页数
            pagecount = max(pagecount, -(-int(total_m.group(1)) // 24))
        elif videos and pagecount <= page and len(videos) >= 24:
            pagecount = page + 1
        return {"list": videos, "page": page, "pagecount": pagecount,
                "limit": 24, "total": int(total_m.group(1)) if total_m else len(videos)}

    # ===== 详情 =====
    def detailContent(self, ids):
        if isinstance(ids, str):
            ids = [ids]
        raw = str(ids[0] or "")
        slug = raw.split("$")[0].strip()
        slug = re.sub(r'^https?://[^/]+', '', slug)
        slug = slug.replace("/vod/", "").replace(".html", "").strip("/")
        if not slug or "/" in slug:
            return {"list": []}
        url = HOST + "/vod/" + slug + ".html"
        html = self._html(url)
        if not html:
            return {"list": []}

        name = ""
        m = RE_H1.search(html)
        if m:
            name = _txt(m.group(1))
        if not name:
            m = RE_TITLE.search(html)
            name = _txt(m.group(1)).split(" - ")[0] if m else slug
            name = re.sub(r'(英语|国语|粤语)?(正片|HD中字)?免费在线观看.*$', '', name).strip() or slug

        pic = ""
        m = RE_COVER.search(html)
        if m:
            pic = self._fix_pic(m.group(1))

        text = _txt(html)
        def field(label):
            mm = re.search(label + r'[：:]\s*([^▶]{1,120}?)(?=\s+(?:导演|主演|年份|地区|语言|类型|立即播放)[：:]|\s+▶|$)', text)
            return mm.group(1).strip() if mm else ""
        director = field("导演")
        actor = field("主演")
        year = field("年份")
        area = field("地区")
        type_name = field("类型")
        content = ""
        m = RE_DESC.search(html)
        if m:
            content = _html.unescape(m.group(1)).strip()
            content = re.sub(r'^[^：:]{0,40}(?:高清播放与免费在线观看|免费在线观看)[：:]', '', content).strip()

        play_from, play_url = [], []
        for group_no, pane in RE_PANE.findall(html):
            eps, seen = [], set()
            for href, ep_name in RE_EP_LINK.findall(pane):
                href = _html.unescape(href)
                if href in seen:
                    continue
                seen.add(href)
                eps.append("%s$%s" % (_txt(ep_name) or "正片", HOST + href))
            if not eps:
                continue
            mode_m = RE_LINE_MODE.search(pane)
            mode = mode_m.group(1) if mode_m else ""
            play_from.append("播放组%s%s" % (group_no, "·" + mode if mode else ""))
            play_url.append("#".join(eps))
        if not play_url:
            # 兜底：页面里所有播放链接合成一组
            eps, seen = [], set()
            for href, ep_name in RE_EP_LINK.findall(html):
                href = _html.unescape(href)
                if href in seen:
                    continue
                seen.add(href)
                eps.append("%s$%s" % (_txt(ep_name) or "正片", HOST + href))
            if eps:
                play_from, play_url = ["播放组1"], ["#".join(eps)]
        if not play_url:
            return {"list": []}

        return {"list": [{
            "vod_id": slug,
            "vod_name": name,
            "vod_pic": pic,
            "type_name": type_name,
            "vod_year": year,
            "vod_area": area,
            "vod_remarks": year or "HD",
            "vod_actor": actor,
            "vod_director": director,
            "vod_content": content or name,
            "vod_play_from": "$$$".join(play_from),
            "vod_play_url": "$$$".join(play_url),
        }]}

    # ===== 搜索 =====
    def searchContent(self, key, quick, pg="1"):
        try:
            page = max(1, int(pg or 1))
        except Exception:
            page = 1
        url = HOST + "/search/vod?keyword=" + quote(str(key))
        if page > 1:
            url += "&page=" + str(page)
        html = self._html(url)
        videos = self._parse_cards(html)
        pages = [int(p) for p in RE_PAGE.findall(html or "")]
        return {"list": videos, "page": page,
                "pagecount": max(pages) if pages else page,
                "limit": 24, "total": len(videos)}

    def searchContentPage(self, key, quick, pg):
        return self.searchContent(key, quick, pg)

    # ===== 播放 =====
    def playerContent(self, flag, id, vipFlags):
        raw = str(id or "").rsplit("$", 1)[-1].strip()
        header = {"User-Agent": UA, "Referer": HOST + "/"}
        if not raw:
            return {"parse": 1, "playUrl": "", "url": HOST + "/", "header": header}
        if ".m3u8" in raw.lower() or ".mp4" in raw.lower():
            return {"parse": 0, "playUrl": "", "url": raw, "header": header}
        play_url = raw if raw.startswith("http") else HOST + "/" + raw.lstrip("/")
        html = self._html(play_url, referer=HOST + "/", use_cache=False)
        m = RE_PLAYER.search(html or "")
        if m:
            kind, address = m.group(1), _html.unescape(m.group(2)).strip()
            if ".m3u8" in address.lower() or ".mp4" in address.lower():
                return {"parse": 0, "playUrl": "", "url": address, "header": header}
            if address.startswith("http"):
                # 嵌入播放云页同路径 +/index.m3u8 即本地流（实测与本地流组一致）；
                # 探活通过才直给，探不到交播放器嗅探云页，不猜假地址
                guess = address.rstrip("/") + "/index.m3u8"
                probe = self._html(guess, referer=play_url, timeout=8, use_cache=False)
                if probe and "#EXTM3U" in probe[:1024]:
                    return {"parse": 0, "playUrl": "", "url": guess, "header": header}
                return {"parse": 1, "playUrl": "", "url": address, "header": header}
        m = RE_M3U8.search(html or "")
        if m:
            return {"parse": 0, "playUrl": "", "url": m.group(0), "header": header}
        m = RE_IFRAME.search(html or "")
        if m:
            return {"parse": 1, "playUrl": "", "url": _html.unescape(m.group(1)),
                    "header": header}
        return {"parse": 1, "playUrl": "", "url": play_url, "header": header}

    def isVideoFormat(self, url):
        return ".m3u8" in str(url).lower() or ".mp4" in str(url).lower()

    def manualVideoCheck(self):
        return False

    def localProxy(self, param):
        return [200, "video/MP2T", b"", ""]

    def destroy(self):
        pass

    def close(self):
        self.destroy()


if __name__ == "__main__":
    s = Spider()
    s.init()
    home = s.homeContent(True)
    print("homeContent:", len(home.get('class', [])), "分类")
    hv = s.homeVideoContent()
    print("homeVideoContent:", len(hv.get('list', [])), "卡片",
          [v['vod_name'] for v in hv.get('list', [])[:3]])
    cat = s.categoryContent(CLASSES[0]["type_id"], "1", False, {})
    print("categoryContent(电影):", len(cat.get('list', [])), "卡片 pagecount",
          cat.get('pagecount'), "total", cat.get('total'))
    cat2 = s.categoryContent(CLASSES[0]["type_id"], "2", False, {})
    ids1 = {v['vod_id'] for v in cat.get('list', [])}
    ids2 = {v['vod_id'] for v in cat2.get('list', [])}
    print("categoryContent p2:", len(ids2), "重叠", len(ids1 & ids2))
    if cat.get('list'):
        d = s.detailContent([cat['list'][0]['vod_id']])
        print("detailContent:", [(v['vod_name'], v['vod_play_from'][:40])
                                 for v in d.get('list', [])])
        if d.get('list'):
            ep = d['list'][0]['vod_play_url'].split('$$$')[0].split('#')[0].split('$', 1)[-1]
            p = s.playerContent("", ep, [])
            print("playerContent:", p.get('parse'), p.get('url', '')[:100])
    sr = s.searchContent("天", True, "1")
    print("searchContent:", len(sr.get('list', [])), "卡片")
