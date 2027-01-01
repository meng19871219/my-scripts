# -*- coding: utf-8 -*-
# 电影云集 - 小晴纯净专线自写源（蜂蜜 FongMi / CatVod Spider 接口）
import re, json, base64
from urllib.parse import urljoin, quote, unquote
import sys
sys.path.append('..')
try:
    from base.spider import Spider as _Base
except Exception:
    _Base = object
try:
    import requests
except Exception:
    requests = None  # 无 requests 时走 urllib 兜底

HOST = "https://dyyjpro.com"
SITE_NAME = "电影云集"
DETAIL_RE = r"/\d+\.html"
TYPE_RE = r"/category/([A-Za-z0-9%/_-]+?)(?:/page/\d+)?$"
PLAY_RE = r"(pan\.baidu|aliyundrive|pan\.quark|magnet:|115\.com)"
CAT_TMPLS = ['/category/{tid}/page/{pg}', '/category/{tid}']
SEARCH_TMPL = "/?s={key}"
FALLBACK_CATS = [('1', '电影'), ('2', '电视剧'), ('3', '综艺'), ('4', '动漫')]
BAD_CAT = ("伦理","论理","理论","里番","擦边","三级","两性","写真","福利","成人","热舞")
UA = "Mozilla/5.0 (Linux; Android 13; Mobile) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"

class Spider(_Base):
    def __init__(self):
        self.headers = {"User-Agent": UA}
        if "HOST" in globals():
            self.headers["Referer"] = HOST + "/"
    def getDependence(self):
        return ""
    def getName(self):
        return SITE_NAME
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
        if requests is not None:
            try:
                r = requests.get(url, headers=self.headers, timeout=12, verify=False)
                r.encoding = r.apparent_encoding or "utf-8"
                if r.text and len(r.text) > 500:
                    return self._decode(r.text)
            except Exception:
                pass
        try:
            import urllib.request, ssl
            req = urllib.request.Request(url, headers=self.headers)
            ctx = ssl._create_unverified_context()
            return self._decode(self._readall(req, ctx).decode("utf-8", "ignore"))
        except Exception:
            return ""
    def _decode(self, html):
        m = re.search(r"var str = '([A-Za-z0-9+/=\s]+)'", html)
        if m and len(m.group(1)) > 1000:
            try:
                raw = base64.b64decode(m.group(1))
                return base64.b64decode(raw).decode("utf-8", "ignore")
            except Exception:
                return html
        return html
    def _cards(self, html):
        items, seen = [], {}
        for m in re.finditer(r'<a[^>]+href=["\']([^"\']+)["\']([^>]*)>(.*?)</a>', html, re.S | re.I):
            href, attrs, inner = m.group(1), m.group(2), m.group(3)
            if not re.search(DETAIL_RE, href):
                continue
            full = urljoin(HOST + "/", href)
            if "真人访问验证" in (attrs + inner) or "网站频繁遭受攻击" in (attrs + inner):
                continue
            title = ""
            tm = re.search(r'title=["\']([^"\']+)["\']', attrs) or re.search(r'alt=["\']([^"\']+)["\']', inner)
            if tm:
                title = tm.group(1).strip()
            if not title:
                title = re.sub(r"<[^>]+>", "", inner).strip()
            title = re.sub(r"\s+", " ", title).strip()
            title = re.sub(r"\s*人气\s*\d+.*$", "", title).strip()
            if title in ("立即播放", "正片"):
                title = ""
            pic = ""
            pm = re.search(r'(?:data-original|data-src|src)=["\']([^"\']+\.(?:jpg|jpeg|png|webp)[^"\']*)["\']', attrs + inner, re.I)
            if pm:
                pic = urljoin(HOST + "/", pm.group(1))
            if full in seen:
                old = items[seen[full]]
                if title and (old["vod_name"] in ("", "未知") or (len(title) > len(old["vod_name"]) and not re.match(r"^(HD|TC|更新|第|正片|\d)", title))):
                    old["vod_name"] = title
                if pic and not old["vod_pic"]:
                    old["vod_pic"] = pic
                continue
            seen[full] = len(items)
            items.append({"vod_id": full, "vod_name": " ".join((title or "未知").split()), "vod_pic": pic.replace("&amp;","&"), "vod_remarks": ""})
        return [i for i in items if i["vod_name"] not in ("", "未知") or i["vod_pic"]]
    def _cats(self, html):
        cats, seen = [], {}
        for m in re.finditer(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', html, re.S | re.I):
            href, name = m.group(1), re.sub(r"<[^>]+>", "", m.group(2)).strip()
            mm = re.search(TYPE_RE, href)
            if not mm or not name or len(name) > 8:
                continue
            if any(b in name for b in BAD_CAT):
                continue
            tid = mm.group(1)
            if name in seen:
                # 导航子分类链接指向父分类，后文卡片里的子分类链接才是真 slug，长的覆盖短的
                if len(tid) > len(cats[seen[name]]["type_id"]):
                    cats[seen[name]]["type_id"] = tid
                continue
            seen[name] = len(cats)
            cats.append({"type_id": tid, "type_name": name})
        return cats or [{"type_id": k, "type_name": v} for k, v in FALLBACK_CATS]
    def homeContent(self, filter):
        html = self._get(HOST + "/")
        self._home_list = {"class": self._cats(html), "list": self._cards(html)[:30]}.get("list", [])
        return {"class": self._cats(html), "list": self._cards(html)[:30]}
    def homeVideoContent(self):
        if getattr(self, "_home_list", None):
            return {"list": self._home_list}
        return {"list": self._cards(self._get(HOST + "/"))[:30]}
    def categoryContent(self, tid, pg, filter, extend):
        for tmpl in CAT_TMPLS:
            url = HOST + tmpl.format(tid=tid, pg=pg)
            lst = self._cards(self._get(url))
            if lst:
                return {"list": lst, "page": int(pg), "pagecount": int(pg) + 1, "limit": len(lst), "total": 9999}
        return {"list": [], "page": int(pg), "pagecount": int(pg), "limit": 0, "total": 0}
    def searchContent(self, key, quick, pg="1"):
        if not SEARCH_TMPL:
            return {"list": [], "page": 1, "pagecount": 1, "limit": 0, "total": 0}
        url = HOST + SEARCH_TMPL.format(key=quote(key), pg=pg)
        lst = self._cards(self._get(url))
        return {"list": lst, "page": int(pg), "pagecount": int(pg) + 1, "limit": len(lst), "total": 9999}
    def detailContent(self, ids):
        url = ids[0] if str(ids[0]).startswith("http") else urljoin(HOST + "/", str(ids[0]))
        html = self._get(url)
        tm = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S | re.I) or re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I)
        name = re.sub(r"<[^>]+>", "", tm.group(1)).strip().split("-")[0].split("_")[0] if tm else SITE_NAME
        pm = re.search(r'property=["\']og:image["\'][^>]+content=["\']([^"\']+)', html) or re.search(r'(?:data-original|data-src)=["\']([^"\']+\.(?:jpg|png|webp)[^"\']*)', html, re.I)
        pic = urljoin(HOST + "/", pm.group(1)) if pm else ""
        plays, seen = [], set()
        for m in re.finditer(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', html, re.S | re.I):
            href, label = m.group(1), re.sub(r"<[^>]+>", "", m.group(2)).strip()
            if PLAY_RE and re.search(PLAY_RE, href):
                full = urljoin(HOST + "/", href)
                if full not in seen:
                    seen.add(full)
                    plays.append(((label if label and not label.startswith("http") else "网盘"), full))
        if plays:
            groups = {}
            for label, full in plays:
                mm = re.search(r"-(\d+)-(\d+)\.", full)
                line = mm.group(1) if mm else "1"
                groups.setdefault(line, []).append(label.replace("$", "").replace("#", "") + "$" + full)
            play_from = "$$$".join("线路" + k for k in sorted(groups, key=lambda x: int(x) if x.isdigit() else 99))
            play_url = "$$$".join("#".join(groups[k]) for k in sorted(groups, key=lambda x: int(x) if x.isdigit() else 99))
        else:
            play_from, play_url = "线路1", "播放$" + url
        return {"list": [{"vod_id": url, "vod_name": name, "vod_pic": pic, "vod_play_from": play_from, "vod_play_url": play_url}]}
    def playerContent(self, flag, id, vipFlags):
        url = id
        if re.search(r"\.(m3u8|mp4)(\?|$)", url):
            return {"parse": 0, "url": url, "header": {"Referer": HOST + "/", "User-Agent": UA}}
        html = self._get(url)
        m = re.search(r"player_(?:aaaa|data)\s*=\s*(\{.*?\})\s*</script>", html, re.S) or re.search(r"player_(?:aaaa|data)\s*=\s*(\{.*)", html, re.S)
        if m:
            try:
                data = json.loads(m.group(1).rstrip(";"))
                stream, enc = data.get("url", ""), int(data.get("encrypt", 0))
                if enc == 2:
                    stream = base64.b64decode(stream).decode("utf-8", "ignore")
                if enc in (1, 2):
                    stream = re.sub(r"%u([0-9a-fA-F]{4})", lambda x: chr(int(x.group(1), 16)), stream)
                    stream = unquote(stream)
                if stream.startswith("http"):
                    return {"parse": 0, "url": stream, "header": {"Referer": HOST + "/", "User-Agent": UA}}
            except Exception:
                pass
        sm = re.search(r'https?://[^"\'\s<>]+\.(?:m3u8|mp4)[^"\'\s<>]*', html.replace("\\/", "/"))
        if sm:
            return {"parse": 0, "url": sm.group(0).replace("\\/", "/"), "header": {"Referer": HOST + "/", "User-Agent": UA}}
        return {"parse": 1, "url": url, "header": {"Referer": HOST + "/", "User-Agent": UA}}
    def isVideoFormat(self, url):
        return any(x in url for x in (".m3u8", ".mp4", ".mkv", ".flv"))
    def manualVideoCheck(self):
        return False
    def localProxy(self, param):
        return None
    def destroy(self):
        pass
