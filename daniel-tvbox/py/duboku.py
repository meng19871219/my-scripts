# -*- coding: utf-8 -*-
# 独播库 - 小晴纯净专线自写源（蜂蜜 FongMi / CatVod Spider 接口，MacCMS网页版）
HOST = "https://www.dbku.tv"
SITE_NAME = "独播库"
DETAIL_RE = r"/voddetail/\d+\.html"
PLAY_RE = r"/vodplay/"
CATS = [("1", "电影"), ("2", "连续剧"), ("3", "综艺"), ("4", "动漫")]
CAT_TMPLS = ["/vodshow/{tid}-----------{pg}---.html", "/vodtype/{tid}.html"]
SEARCH_TMPL = "/vodsearch/{key}-------------.html"

import re, json, base64, sys, zlib
from urllib.parse import urljoin, quote, unquote
sys.path.append('..')
try:
    from base.spider import Spider as _Base
except Exception:
    _Base = object
requests = None
UA = "Mozilla/5.0 (Linux; Android 13; Mobile) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
class Spider(_Base):
    def __init__(self):
        self.headers = {"User-Agent": UA, "Referer": HOST + "/", "Accept-Encoding": "gzip"}
        self._home_list = []
    def getDependence(self): return ""
    def getName(self): return SITE_NAME
    def init(self, extend=""):
        self.headers = {"User-Agent": UA, "Referer": HOST + "/", "Accept-Encoding": "gzip"}
    def _readall(self, req, ctx):
        import urllib.request, http.client
        last = b""
        for _ in range(2):
            try:
                resp = urllib.request.urlopen(req, timeout=15, context=ctx)
                chunks = []
                while True:
                    try: c = resp.read(65536)
                    except http.client.IncompleteRead as e:
                        chunks.append(e.partial or b""); break
                    except Exception: break
                    if not c: break
                    chunks.append(c)
                    if sum(len(x) for x in chunks) > 3000000: break
                data = b"".join(chunks)
                if len(data) > 2000: return data
                if len(data) > len(last): last = data
            except http.client.IncompleteRead as e:
                if e.partial: return e.partial
            except Exception: pass
        return last
    def _get(self, url):
        best = ""
        for _ in range(3):
            try:
                import urllib.request, ssl
                req = urllib.request.Request(url, headers=self.headers)
                raw = self._readall(req, ssl._create_unverified_context())
                if raw[:2] == b"\x1f\x8b":
                    try: raw = zlib.decompressobj(31).decompress(raw)
                    except Exception: pass
                text = raw.decode("utf-8", "ignore")
                if len(text) > len(best): best = text
                if len(best) > 20000 or (best.strip().startswith("{") and len(best) > 2000): break
            except Exception:
                pass
        return best
    def _json(self, url):
        try: return json.loads(self._get(url))
        except Exception: return {}
    def homeVideoContent(self):
        if getattr(self, "_home_list", None): return {"list": self._home_list}
        return {"list": self.homeContent(False).get("list", [])}
    def isVideoFormat(self, url):
        return any(x in url for x in (".m3u8", ".mp4", ".mkv", ".flv"))
    def manualVideoCheck(self):
        return False
    def localProxy(self, param): return None
    def destroy(self): pass

    def _cards(self, html):
        items, seen = [], {}
        for m in re.finditer(r'<a[^>]+href=["\']([^"\']+)["\']([^>]*)>(.*?)</a>', html, re.S|re.I):
            href, attrs, inner = m.group(1), m.group(2), m.group(3)
            if not re.search(DETAIL_RE, href): continue
            full = urljoin(HOST + "/", href)
            tm = re.search(r'title=["\']([^"\']+)["\']', attrs) or re.search(r'alt=["\']([^"\']+)["\']', inner)
            title = tm.group(1).strip() if tm else re.sub(r"<[^>]+>", "", inner).strip()
            pm = re.search(r'(?:data-original|data-src|src)=["\']([^"\']+\.(?:jpg|jpeg|png|webp)[^"\']*)["\']', attrs + inner, re.I)
            pic = urljoin(HOST + "/", pm.group(1)) if pm and "data:image" not in pm.group(1) else ""
            if full in seen:
                old = items[seen[full]]
                if len(title) > len(old["vod_name"]) and not re.match(r"^(HD|TC|更新|第|正片|\d|\d+\.\d+分)", title): old["vod_name"] = title
                if pic and not old["vod_pic"]: old["vod_pic"] = pic
                continue
            seen[full] = len(items)
            items.append({"vod_id": full, "vod_name": " ".join((title or "未知").split()), "vod_pic": pic.replace("&amp;","&"), "vod_remarks": ""})
        return [i for i in items if i["vod_name"] not in ("", "未知") or i["vod_pic"]]
    def homeContent(self, filter):
        lst = self._cards(self._get(HOST + "/"))[:30]
        self._home_list = lst
        return {"class": [{"type_id": k, "type_name": v} for k, v in CATS], "list": lst}
    def categoryContent(self, tid, pg, filter, extend):
        for tmpl in CAT_TMPLS:
            lst = self._cards(self._get(HOST + tmpl.format(tid=tid, pg=pg)))
            if lst: return {"list": lst, "page": int(pg), "pagecount": int(pg)+1, "limit": len(lst), "total": 9999}
        return {"list": [], "page": int(pg), "pagecount": int(pg), "limit": 0, "total": 0}
    def searchContent(self, key, quick, pg="1"):
        lst = self._cards(self._get(HOST + SEARCH_TMPL.format(key=quote(key), pg=pg)))
        return {"list": lst, "page": int(pg), "pagecount": int(pg)+1 if lst else int(pg), "limit": len(lst), "total": 9999}
    def detailContent(self, ids):
        url = ids[0] if str(ids[0]).startswith("http") else urljoin(HOST + "/", str(ids[0]))
        html = self._get(url)
        tm = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S|re.I) or re.search(r"<title[^>]*>(.*?)</title>", html, re.S|re.I)
        name = re.sub(r"<[^>]+>", "", tm.group(1)).strip().split("-")[0].split("_")[0] if tm else SITE_NAME
        pm = re.search(r'property=["\']og:image["\'][^>]+content=["\']([^"\']+)', html) or re.search(r'(?:data-original|data-src)=["\']([^"\']+\.(?:jpg|png|webp)[^"\']*)', html, re.I)
        pic = urljoin(HOST + "/", pm.group(1)) if pm else ""
        plays, seen = [], set()
        for m in re.finditer(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', html, re.S|re.I):
            href, label = m.group(1), re.sub(r"<[^>]+>", "", m.group(2)).strip()
            if PLAY_RE and re.search(PLAY_RE, href):
                full = urljoin(HOST + "/", href)
                if full not in seen: seen.add(full); plays.append((label or "播放", full))
        if plays:
            groups = {}
            for label, full in plays:
                mm = re.search(r"-(\d+)-(\d+)\.", full)
                groups.setdefault(mm.group(1) if mm else "1", []).append(label.replace("$","").replace("#","") + "$" + full)
            keys = sorted(groups, key=lambda x: int(x) if x.isdigit() else 99)
            play_from, play_url = "$$$".join("线路"+k for k in keys), "$$$".join("#".join(groups[k]) for k in keys)
        else:
            play_from, play_url = "线路1", "播放$" + url
        return {"list": [{"vod_id": url, "vod_name": name, "vod_pic": pic, "vod_play_from": play_from, "vod_play_url": play_url}]}
    def playerContent(self, flag, id, vipFlags):
        if re.search(r"\.(m3u8|mp4)(\?|$)", id):
            return {"parse": 0, "url": id, "header": {"Referer": HOST + "/", "User-Agent": UA}}
        html = self._get(id)
        m = re.search(r"player_aaaa\s*=\s*(\{.*?\})\s*</script>", html, re.S)
        if m:
            try:
                data = json.loads(m.group(1).rstrip(";")); stream, enc = data.get("url",""), int(data.get("encrypt",0))
                if enc == 2: stream = base64.b64decode(stream).decode("utf-8","ignore")
                if enc in (1,2):
                    stream = unquote(re.sub(r"%u([0-9a-fA-F]{4})", lambda x: chr(int(x.group(1),16)), stream))
                if stream.startswith("http"):
                    return {"parse": 0, "url": stream, "header": {"Referer": HOST + "/", "User-Agent": UA}}
            except Exception: pass
        sm = re.search(r'https?://[^"\'\s<>]+\.(?:m3u8|mp4)[^"\'\s<>]*', html)
        if sm: return {"parse": 0, "url": sm.group(0).replace("\\/","/"), "header": {"Referer": HOST + "/", "User-Agent": UA}}
        return {"parse": 1, "url": id, "header": {"Referer": HOST + "/", "User-Agent": UA}}

UA = "curl/8.0"  # 该站对浏览器UA只回截断页，实测此UA回完整页
