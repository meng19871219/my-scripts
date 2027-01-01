# -*- coding: utf-8 -*-
# 爱优腾芒b - 小晴纯净专线自写源（蜂蜜 FongMi / CatVod Spider 接口）
# 目标 cj.tianwe.cn（TW资源站/官采，原 api.php/provide 接口已404，现走 MacCMS 网页），代码自写
import re, json, base64
from urllib.parse import urljoin, quote, unquote
import sys
sys.path.append('..')
try:
    from base.spider import Spider as _Base
except Exception:
    _Base = object
requests = None  # stdlib only

HOST = "http://cj.tianwe.cn"
SITE_NAME = "爱优腾芒b"
UA = "Mozilla/5.0 (Linux; Android 13; Mobile) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
FALLBACK_CATS = [('1','电影'),('2','连续剧'),('3','综艺'),('4','动漫'),('5','少儿'),('6','纪录片'),('7','短剧')]

class Spider(_Base):
    def __init__(self):
        self.headers = {"User-Agent": UA, "Referer": HOST + "/"}
        self._home_list = []
    def getDependence(self):
        return ""
    def getName(self):
        return SITE_NAME
    def init(self, extend=""):
        self.headers = {"User-Agent": UA, "Referer": HOST + "/"}
    def _readall(self, req, ctx):
        import urllib.request, http.client
        last = b""
        for _ in range(2):
            try:
                resp = urllib.request.urlopen(req, timeout=15, context=ctx)
                chunks = []
                while True:
                    try:
                        c = resp.read(65536)
                    except http.client.IncompleteRead as e:
                        chunks.append(e.partial or b""); break
                    except Exception:
                        break
                    if not c: break
                    chunks.append(c)
                    if sum(len(x) for x in chunks) > 3000000: break
                data = b"".join(chunks)
                if len(data) > 2000: return data
                last = data if len(data) > len(last) else last
            except http.client.IncompleteRead as e:
                if e.partial: return e.partial
            except Exception:
                pass
        return last
    def _get(self, url):
        try:
            import urllib.request, ssl
            req = urllib.request.Request(url, headers=self.headers)
            ctx = ssl._create_unverified_context()
            return self._readall(req, ctx).decode("utf-8", "ignore")
        except Exception:
            return ""
    def _cards(self, html):
        items, seen = [], {}
        for m in re.finditer(r'<a[^>]+href=["\']([^"\']*vod/detail/id/\d+\.html)["\']([^>]*)>(.*?)</a>', html, re.S | re.I):
            href, attrs, inner = m.group(1), m.group(2), m.group(3)
            full = urljoin(HOST + "/", href)
            tm = re.search(r'title=["\']([^"\']+)["\']', attrs) or re.search(r'alt=["\']([^"\']+)["\']', inner)
            title = tm.group(1).strip() if tm else re.sub(r"<[^>]+>", "", inner).strip()
            pm = re.search(r'(?:data-original|data-src|src)=["\']([^"\']+\.(?:jpg|jpeg|png|webp)[^"\']*)["\']', attrs + inner, re.I)
            pic = urljoin(HOST + "/", pm.group(1)) if pm else ""
            if full in seen:
                old = items[seen[full]]
                if len(title) > len(old["vod_name"]):
                    old["vod_name"] = title
                if pic and not old["vod_pic"]:
                    old["vod_pic"] = pic
                continue
            seen[full] = len(items)
            items.append({"vod_id": full, "vod_name": title, "vod_pic": pic, "vod_remarks": ""})
        return [i for i in items if i["vod_name"]]
    def _cats(self, html):
        cats, seen = [], set()
        for m in re.finditer(r'href=["\'][^"\']*vod/type/id/(\d+)\.html["\'][^>]*>([^<]{1,8})<', html):
            name = m.group(2).strip()
            if not name or name in seen:
                continue
            seen.add(name)
            cats.append({"type_id": m.group(1), "type_name": name})
        return cats or [{"type_id": k, "type_name": v} for k, v in FALLBACK_CATS]
    def homeContent(self, filter):
        html = self._get(HOST + "/")
        self._home_list = self._cards(html)[:30]
        return {"class": self._cats(html), "list": self._home_list}
    def homeVideoContent(self):
        if getattr(self, "_home_list", None):
            return {"list": self._home_list}
        return {"list": self._cards(self._get(HOST + "/"))[:30]}
    def categoryContent(self, tid, pg, filter, extend):
        for url in (HOST + "/index.php/vod/show/id/%s/page/%s.html" % (tid, pg),
                    HOST + "/index.php/vod/type/id/%s.html" % tid):
            lst = self._cards(self._get(url))
            if lst:
                return {"list": lst, "page": int(pg), "pagecount": int(pg) + 1, "limit": len(lst), "total": 9999}
        return {"list": [], "page": int(pg), "pagecount": int(pg), "limit": 0, "total": 0}
    def searchContent(self, key, quick, pg="1"):
        lst = []
        for url in (HOST + "/index.php/vod/search/wd/%s/page/%s.html" % (quote(key), pg),
                    HOST + "/index.php/vod/search.html?wd=%s" % quote(key)):
            lst = self._cards(self._get(url))
            if lst:
                break
        return {"list": lst, "page": int(pg), "pagecount": int(pg) + (1 if lst else 0), "limit": len(lst), "total": 9999}
    def detailContent(self, ids):
        url = str(ids[0]) if isinstance(ids, (list, tuple)) else str(ids)
        if not url.startswith("http"):
            url = urljoin(HOST + "/", url)
        html = self._get(url)
        tm = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S | re.I) or re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I)
        name = re.sub(r"<[^>]+>", "", tm.group(1)).strip() if tm else SITE_NAME
        name = re.split(r"详情介绍|在线观看| - ", name)[0].strip() or SITE_NAME
        pm = re.search(r'property=["\']og:image["\'][^>]+content=["\']([^"\']+)', html)
        pic = urljoin(HOST + "/", pm.group(1)) if pm else ""
        groups, seen = {}, set()
        for m in re.finditer(r'href=["\']([^"\']*vod/play/id/\d+/sid/(\d+)/nid/(\d+)\.html)["\'][^>]*>(.*?)</a>', html, re.S | re.I):
            full = urljoin(HOST + "/", m.group(1))
            if full in seen:
                continue
            seen.add(full)
            label = re.sub(r"<[^>]+>", "", m.group(4)).strip() or ("第%s集" % m.group(3))
            groups.setdefault(m.group(2), []).append(label.replace("$", "").replace("#", "") + "$" + full)
        if groups:
            keys = sorted(groups, key=lambda x: int(x))
            play_from = "$$$".join("线路" + k for k in keys)
            play_url = "$$$".join("#".join(groups[k]) for k in keys)
        else:
            play_from, play_url = "线路1", "播放$" + url
        return {"list": [{"vod_id": url, "vod_name": name, "vod_pic": pic,
                          "vod_play_from": play_from, "vod_play_url": play_url}]}
    def playerContent(self, flag, id, vipFlags):
        url = str(id)
        if re.search(r"\.(m3u8|mp4)(\?|$)", url):
            return {"parse": 0, "url": url, "header": {"Referer": HOST + "/", "User-Agent": UA}}
        html = self._get(url)
        m = re.search(r"player_aaaa\s*=\s*(\{.*?\})\s*</script>", html, re.S)
        if m:
            try:
                data = json.loads(m.group(1).rstrip(";"))
                stream, enc = data.get("url", ""), int(data.get("encrypt", 0))
                if enc == 2:
                    stream = base64.b64decode(stream).decode("utf-8", "ignore")
                if enc in (1, 2):
                    stream = unquote(re.sub(r"%u([0-9a-fA-F]{4})", lambda x: chr(int(x.group(1), 16)), stream))
                if stream.startswith("http"):
                    return {"parse": 0, "url": stream, "header": {"Referer": HOST + "/", "User-Agent": UA}}
            except Exception:
                pass
        sm = re.search(r'https?://[^"\'\s<>]+\.(?:m3u8|mp4)[^"\'\s<>]*', html)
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
