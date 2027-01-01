# -*- coding: utf-8 -*-
# 努努影院 - 小晴纯净专线自写源（蜂蜜 FongMi / CatVod Spider 接口）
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

HOST = "https://nnyy.la"
SITE_NAME = "努努影院"
DETAIL_RE = r"/vodplay/(\d+)-\d+-\d+\.html"
TYPE_RE = r"/vodshow/(\d+)-+\.html"
PLAY_RE = r"/vodplay/"
CAT_TMPLS = ['/vodshow/{tid}--------{pg}---.html', '/vodshow/{tid}-----------.html']
SEARCH_TMPL = "/vodsearch/{key}-------------.html"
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
            title = ""
            tm = re.search(r'title=["\']([^"\']+)["\']', attrs) or re.search(r'alt=["\']([^"\']+)["\']', inner)
            if tm:
                title = tm.group(1).strip()
            if not title:
                title = re.sub(r"<[^>]+>", "", inner).strip()
            pic = ""
            pm = re.search(r'(?:data-original|data-src|src)=["\']([^"\']+\.(?:jpg|jpeg|png|webp)[^"\']*)["\']', attrs + inner, re.I)
            if pm:
                pic = urljoin(HOST + "/", pm.group(1))
            if full in seen:
                old = items[seen[full]]
                if len(title) > len(old["vod_name"]) and not re.match(r"^(HD|TC|更新|第|正片|\d)", title):
                    old["vod_name"] = title
                if pic and not old["vod_pic"]:
                    old["vod_pic"] = pic
                continue
            seen[full] = len(items)
            items.append({"vod_id": full, "vod_name": " ".join((title or "未知").split()), "vod_pic": pic.replace("&amp;","&"), "vod_remarks": ""})
        return [i for i in items if i["vod_name"] not in ("", "未知") or i["vod_pic"]]
    def _cats(self, html):
        cats, seen = [], set()
        for m in re.finditer(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', html, re.S | re.I):
            href, name = m.group(1), re.sub(r"<[^>]+>", "", m.group(2)).strip()
            mm = re.search(TYPE_RE, href)
            if not mm or not name or len(name) > 8 or name in seen:
                continue
            if any(b in name for b in BAD_CAT):
                continue
            seen.add(name)
            cats.append({"type_id": mm.group(1), "type_name": name})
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
    def _rc4(self, hexs):
        key = b"i_love_you"
        try:
            data = bytes.fromhex(hexs)
        except Exception:
            return ""
        box = list(range(256)); j = 0
        for i in range(256):
            j = (j + box[i] + key[i % len(key)]) % 256
            box[i], box[j] = box[j], box[i]
        i = j = 0; out = bytearray()
        for b in data:
            i = (i + 1) % 256; j = (j + box[i]) % 256
            box[i], box[j] = box[j], box[i]
            out.append(b ^ box[(box[i] + box[j]) % 256])
        return out.decode("utf-8", "ignore")
    def _dict_urls(self, html):
        urls = {}
        for m in re.finditer(r'urlDictionary\[(\d+)\]\[(\d+)\]\s*=\s*"([0-9a-fA-F]+)"', html):
            urls[(m.group(1), m.group(2))] = self._rc4(m.group(3))
        return urls
    def detailContent(self, ids):
        url = ids[0] if str(ids[0]).startswith("http") else urljoin(HOST + "/", str(ids[0]))
        html = self._get(url)
        tm = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S | re.I) or re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I)
        name = re.sub(r"<[^>]+>", "", tm.group(1)).strip().split("-")[0].split("_")[0] if tm else SITE_NAME
        pm = re.search(r'property=["\']og:image["\'][^>]+content=["\']([^"\']+)', html) or re.search(r'(?:data-original|data-src)=["\']([^"\']+\.(?:jpg|png|webp)[^"\']*)', html, re.I)
        pic = urljoin(HOST + "/", pm.group(1)) if pm else ""
        dict_urls = self._dict_urls(html)
        if dict_urls:
            vid = re.search(r"/vodplay/(\d+)-", url)
            vid = vid.group(1) if vid else "0"
            line_names = dict(re.findall(r'<dt data-sid="(\d+)"[^>]*>([^<]+)</dt>', html))
            labels = {}
            for lm in re.finditer(r'<li data-sid="(\d+)" data-nid="(\d+)"[^>]*>\s*<a[^>]*>(.*?)</a>', html, re.S):
                labels[(lm.group(1), lm.group(2))] = re.sub(r"<[^>]+>", "", lm.group(3)).strip() or ("第" + lm.group(2) + "集")
            groups = {}
            for (sid, nid) in sorted(dict_urls, key=lambda x: (int(x[0]), int(x[1]))):
                label = labels.get((sid, nid), "第" + nid + "集").replace("$", "").replace("#", "")
                groups.setdefault(sid, []).append(label + "$" + HOST + "/vodplay/" + vid + "-" + sid + "-" + nid + ".html")
            order = sorted(groups, key=lambda x: int(x))
            play_from = "$$$".join(re.sub(r"\(\d+\)$", "", line_names.get(k, "线路" + k)).strip() or ("线路" + k) for k in order)
            play_url = "$$$".join("#".join(groups[k]) for k in order)
            for h1 in re.finditer(r"<h1[^>]*>(.*?)</h1>", html, re.S | re.I):
                cand = re.sub(r"<[^>]+>", "", h1.group(1)).strip()
                cand = re.sub(r"\(\d{4}\)|\d+\.\d+$", "", cand).strip()
                if cand and len(cand) < 60 and SITE_NAME not in cand:
                    name = cand
                    break
            return {"list": [{"vod_id": url, "vod_name": name, "vod_pic": pic, "vod_play_from": play_from, "vod_play_url": play_url}]}
        plays, seen = [], set()
        for m in re.finditer(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', html, re.S | re.I):
            href, label = m.group(1), re.sub(r"<[^>]+>", "", m.group(2)).strip()
            if PLAY_RE and re.search(PLAY_RE, href):
                full = urljoin(HOST + "/", href)
                if full not in seen:
                    seen.add(full)
                    plays.append((label or "播放", full))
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
        dict_urls = self._dict_urls(html)
        if dict_urls:
            mm = re.search(r"/vodplay/\d+-(\d+)-(\d+)\.html", url)
            stream = dict_urls.get((mm.group(1), mm.group(2)), "") if mm else ""
            if not stream:
                stream = next(iter(dict_urls.values()), "")
            if stream.startswith("http"):
                return {"parse": 0, "url": stream, "header": {"Referer": HOST + "/", "User-Agent": UA}}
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
