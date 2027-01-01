#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
站名 —— 小芸订阅 py 模板（不进订阅配置，复制后改 TODO 处）
适配: 蜂蜜 FongMi / 映匣 Yingxia / TVBox Python 源
写法手册: docs/PY_WRITING.md
"""
import html
import json
import re
import time
import urllib.parse
import urllib.request

try:
    import requests as _requests
    _HAS_REQUESTS = True
except Exception:
    _requests = None
    _HAS_REQUESTS = False

try:
    from base.spider import Spider as _BaseSpider
except Exception:
    class _BaseSpider:
        pass


def _log(*args):
    try:
        print("站名", *args)
    except Exception:
        pass


UA = ("Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 "
      "Chrome/120.0.0.0 Mobile Safari/537.36")
HOST = "https://example.com"  # TODO 数据源

# 多线路 embed 站才需要下面三张表 (见 docs/PY_WRITING.md 多线路一节)
BAD = ("doubleclick", "exoclick", "trafficjunky", "placeholder",
       "blank.", "loading", "advert", "banner", "casino", "betting")
ORDER = ()    # TODO 线路域名优先级, 按真机实测排
LABELS = {}   # TODO 域名 -> 线路显示名


class Spider(_BaseSpider):
    name = "站名"  # TODO

    # ---------- 生命周期 ----------
    def init(self, extend=""):
        self.extend = extend
        self.timeout = 15
        self.cookie = ""
        # extend 兼容: 空 / JSON 字符串 / 裸字符串(cookie 或解析站)
        try:
            if isinstance(extend, dict):
                ext = extend
            elif extend and str(extend).strip().startswith("{"):
                ext = json.loads(extend)
            else:
                ext = {"cookie": str(extend).strip()} if extend else {}
            self.cookie = str(ext.get("cookie") or "")
        except Exception as e:
            _log("init extend", e)
        self.session = None
        if _HAS_REQUESTS:
            self.session = _requests.Session()
            self.session.headers.update(self._headers())
        return True

    def getName(self):
        return self.name

    def destroy(self):
        pass

    def isVideoFormat(self, url):
        return bool(re.search(r"\.(mp4|m4v|mkv|webm|mov|m3u8)(\?|$)",
                              url or "", re.I))

    def manualVideoCheck(self):
        return False

    def proxy(self, params):
        return [404, "text/plain", ""]

    def localProxy(self, param):
        return None

    # ---------- 网络: net -> requests -> urllib 三路兜底 ----------
    def _headers(self):
        h = {"User-Agent": UA, "Referer": HOST + "/"}
        if self.cookie:
            h["Cookie"] = self.cookie
        return h

    def _http_get(self, url, params=None):
        if params:
            url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
        net = getattr(self, "net", None)
        if net is not None:
            try:
                resp = net.req(url, {"headers": self._headers(),
                                     "timeout": self.timeout * 1000})
                if not resp.get("error") and 200 <= resp.get("code", 0) < 300:
                    return resp.get("content") or ""
            except Exception as e:
                _log("net.req", e)
        try:
            if _HAS_REQUESTS:
                sess = self.session or _requests
                r = sess.get(url, headers=self._headers(),
                             timeout=self.timeout, verify=False)
                r.encoding = "utf-8"
                return r.text
            req = urllib.request.Request(url, headers=self._headers())
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return resp.read().decode("utf-8", "ignore")
        except Exception as e:
            _log("http", e)
            return ""

    def _get_json(self, url, params=None):
        net = getattr(self, "net", None)
        if net is not None:
            try:
                full = url
                if params:
                    full += ("&" if "?" in url else "?") + \
                        urllib.parse.urlencode(params)
                return net.json(full, {"headers": self._headers(),
                                       "timeout": self.timeout * 1000})
            except Exception as e:
                _log("net.json", e)
        try:
            return json.loads(self._http_get(url, params) or "{}")
        except Exception:
            return {}

    # ---------- 列表映射 ----------
    def _map_items(self, items):
        out = []
        for item in items or []:
            vid = item.get("id") or item.get("vod_id")  # TODO 字段
            if not vid:
                continue
            pic = item.get("pic") or item.get("cover") or ""
            if pic.startswith("//"):
                pic = "https:" + pic
            out.append({
                "vod_id": str(vid),
                "vod_name": re.sub(r"<[^>]+>", "", item.get("title") or ""),
                "vod_pic": pic,
                "vod_remarks": item.get("remarks") or "",
            })
        return out

    def _page(self, lst, page, total=None):
        return {"list": lst, "page": page,
                "pagecount": page + 1 if lst else page,
                "limit": len(lst), "total": total if total is not None else 9999}

    # ---------- 接口 ----------
    def homeContent(self, filter=False):
        classes = [{"type_id": "all", "type_name": "全部"}]  # TODO 分类
        result = {"class": classes, "list": self.homeVideoContent()["list"]}
        if filter:
            result["filters"] = {}  # TODO {type_id: [{key,name,value:[{n,v}]}]}
        return result

    def homeVideoContent(self):
        return {"list": []}  # TODO 首页推荐

    def categoryContent(self, tid, pg, filter=False, extend=None):
        try:
            page = int(pg or 1)
        except Exception:
            page = 1
        extend = extend if isinstance(extend, dict) else {}
        return self._page([], page)  # TODO 分类列表

    def detailContent(self, ids):
        vid = (ids or [""])[0]
        episodes = []  # TODO ["集名$id", ...], 集名去掉 # $
        return {"list": [{
            "vod_id": vid, "vod_name": "", "vod_pic": "",
            "vod_content": "", "vod_play_from": self.name,
            "vod_play_url": "#".join(episodes),
        }]}

    def searchContent(self, key, quick, pg="1"):
        try:
            page = int(pg or 1)
        except Exception:
            page = 1
        return self._page([], page)  # TODO 搜索

    def searchContentPage(self, key, quick, pg):
        return self.searchContent(key, quick, pg)

    # ---------- 多线路 embed 解析 (普通站可删) ----------
    def _kind(self, url):
        for k in ORDER:
            if k in url:
                return k
        return "other"

    def _embeds(self, text):
        out = []
        for u in re.findall(r"""s2\.src\s*=\s*["']([^"']+)["']""", text or ""):
            u = html.unescape(u)
            if u not in out and not any(x in u.lower() for x in BAD) \
                    and not u.rstrip("/").endswith(("/e", "/embed")):
                out.append(u)
        if not out:
            for u in re.findall(
                    r'(?:src|data-src)=["\'](https?://[^"\']+'
                    r'(?:embed|player|stream)[^"\']*)["\']', text or "", re.I):
                u = html.unescape(u)
                if u not in out and not any(x in u.lower() for x in BAD) \
                        and not u.rstrip("/").endswith(("/e", "/embed")):
                    out.append(u)
        out.sort(key=lambda u: ORDER.index(self._kind(u))
                 if self._kind(u) in ORDER else 99)
        return out[:6]

    def _unpack(self, text):
        """解 eval(function(p,a,c,k,e,d)...) 打包 JS。"""
        m = re.search(
            r"eval\(function\(p,a,c,k,e,d\)\{while\(c--\)if\(k\[c\]\)"
            r"p=p\.replace\(new RegExp\('\\\\b'\+c\.toString\(a\)\+'\\\\b','g'\),k\[c\]\);"
            r"return p\}\('(.*)',(\d+),(\d+),'([^']*)'\.split\('\|'\)",
            text or "", re.S)
        if not m:
            return text or ""
        p_, a, c, k = m.group(1), int(m.group(2)), int(m.group(3)), \
            m.group(4).split("|")
        digits = ("0123456789abcdefghijklmnopqrstuvwxyz"
                  "ABCDEFGHIJKLMNOPQRSTUVWXYZ")

        def enc(n):
            return digits[n] if n < a else enc(n // a) + digits[n % a]

        for i in range(c - 1, -1, -1):
            if i < len(k) and k[i]:
                p_ = re.sub(r"\b" + re.escape(enc(i)) + r"\b",
                            k[i].replace("\\", "\\\\"), p_)
        return p_

    def _resolve(self, url):
        """通用 embed 解析: 取页 -> unpack -> 抠 m3u8/mp4。"""
        body = self._http_get(url)
        if len(body) < 500:
            return None
        for mu in re.findall(r'https?://[^"\']+\.(?:m3u8|mp4)[^"\']*',
                             self._unpack(body) + "\n" + body):
            if not any(x in mu.lower() for x in BAD) \
                    and "test-videos" not in mu:
                origin = re.match(r"https?://[^/]+", url)
                return {"parse": 0, "playUrl": "", "url": mu,
                        "header": {**self._headers(),
                                   "Referer": (origin.group(0) + "/")
                                   if origin else url}}
        return None

    def _dispatch(self, url):
        # TODO 按域名分发到各播放器专用解析, 未知走通用 _resolve
        return self._resolve(url)

    def playerContent(self, flag, id, vipFlags=None):
        url = str(id or "")
        if "$" in url:
            url = url.split("$", 1)[-1]
        if url.startswith("sniff:"):
            return {"parse": 1, "playUrl": "", "url": url[len("sniff:"):],
                    "header": self._headers()}
        if re.search(r"\.(m3u8|mp4)(\?|$)", url, re.I):
            return {"parse": 0, "playUrl": "", "url": url,
                    "header": self._headers()}
        cache = getattr(self, "play_cache", None)
        if cache is None:
            cache = self.play_cache = {}
        hit = cache.get(url)
        if hit and time.time() - hit[0] < 120:
            return hit[1]
        got = self._dispatch(url)
        if got:
            cache[url] = (time.time(), got)
            return got
        # 解析全失败: 交壳子 WebView 嗅探
        return {"parse": 1, "playUrl": "", "url": url,
                "header": self._headers()}
