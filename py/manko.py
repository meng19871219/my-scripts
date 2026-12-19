# coding=utf-8
# Manko (manko.fun) - JSON API (window.ip host, base91 data), m3u8 direct
# Categories: movie cats paged classes + actor-list (Censored/Uncensored/Western)
# paged classes + genres. Actor detail = her movies as play lines.
# Playback: wasabi_url_1 m3u8 parse=0, Referer = wasabi_embed_url origin
# (manko.fun referer gets CF 403; embed origin verified). Embed sniff backup.
import re, html, json, urllib.parse, requests
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider: pass

SITE = "https://manko.fun"
API_FALLBACK = ("klan6.shop", "chinaevergreeen.com")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
BAD = (".invalid", "placeholder", "advert", "banner", "casino", "betting")
B91 = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789!#$%&()*+,./:;<=>?@[]^_`{|}~"'
# key, name, api query template, paged-class pages
CATS = (
    ("new", "最新", "swx/movie/search?page={p}&size=48", 30),
    ("hot", "热门", "swx/movie/search?most_popular=true&page={p}&size=48", 20),
    ("top", "高分", "swx/movie/search?top_rated=true&page={p}&size=48", 20),
    ("sub", "字幕", "swx/movie/search?subtitle_link=true&page={p}&size=48", 20),
    ("censored", "有码", "swx/movie/search?category=Censored&page={p}&size=48", 30),
    ("uncensored", "无码", "swx/movie/search?category=Uncensored&page={p}&size=48", 20),
    ("fc2", "FC2", "swx/movie/search?category=FC2&page={p}&size=48", 20),
    ("leaked", "泄露", "swx/movie/search?category=Leaked&page={p}&size=48", 20),
    ("nomosaic", "原版无码", "swx/movie/search?category=No%20Mosaic&page={p}&size=48", 5),
)
ACTORS = (("Censored", "演员·有码", 30), ("Uncensored", "演员·无码", 20),
          ("Western", "演员·欧美", 20))
GENRES = ("Big Tits", "Creampie", "Married Woman", "Mature Woman", "Solowork",
          "Amateur", "Beautiful Girl Movie", "Slender", "POV", "Blow",
          "Cosplay", "Uniform", "OL", "Schoolgirl", "Squirting", "Facials",
          "Cum", "Deep Throating", "Titty Fuck", "Footjob", "Handjob",
          "Massage", "Lesbian", "Threesome", "Anal", "Bondage", "Nurse",
          "Teacher", "Maid", "Bunny Girl", "Swimsuit", "Stockings",
          "Glasses", "Sister", "Mother", "Wife", "Girlfriend", "4K", "HD",
          "Uncensored Leak")

def _b91(s):
    v = b = n = -1
    b = n = 0
    out = bytearray()
    for c in s or "":
        i = B91.find(c)
        if i < 0:
            continue
        if v < 0:
            v = i
        else:
            v += i * 91
            b |= v << n
            n += 13 if (v & 8191) > 88 else 14
            while n > 7:
                out.append(b & 255); b >>= 8; n -= 8
            v = -1
    if v > -1:
        out.append((b | (v << n)) & 255)
    return out.decode("utf-8", "replace")

class Spider(BaseSpider):
    def getName(self): return "Manko"
    def init(self, extend=""):
        self.session = requests.Session()
        self.headers = {"User-Agent": UA, "Origin": SITE, "Referer": SITE + "/",
                        "Accept-Language": "zh-CN,zh;q=0.9"}
        self.cache = {}
        self.api_hosts = list(API_FALLBACK)
        try:  # discover current API host from homepage window.ip/ip2
            r = self.session.get(SITE + "/", headers=self.headers, timeout=15)
            hosts = re.findall(r"window\.ip2?\s*=\s*'([^']+)'", r.text)
            if hosts:
                self.api_hosts = hosts + [h for h in API_FALLBACK if h not in hosts]
        except Exception:
            pass
    def isVideoFormat(self, url):
        return ".m3u8" in (url or "").lower()
    def manualVideoCheck(self): return False
    def _api(self, path):
        if path in self.cache:
            return self.cache[path]
        data, total = None, 0
        for host in self.api_hosts:
            try:
                r = self.session.get("https://" + host + "/" + path,
                                     headers=self.headers, timeout=20)
                if r.status_code != 200:
                    continue
                j = r.json()
                total = j.get("total") or 0
                d = j.get("data")
                data = json.loads(_b91(d)) if isinstance(d, str) else d
                if data is not None:
                    break
            except Exception:
                continue
        self.cache[path] = (data, total)
        return data, total
    def _pic(self, u):
        u = html.unescape(u or "").strip()
        if not u.startswith("http") or any(x in u.lower() for x in BAD):
            return ""
        return u + "@User-Agent=" + urllib.parse.quote(UA)
    def _movies(self, items):
        out, seen = [], set()
        for m in items or []:
            mid, title = m.get("_id"), (m.get("title") or "").strip()
            if not mid or not title or mid in seen:
                continue
            seen.add(mid)
            subs = m.get("subtitle_link") or []
            has_zh = any(isinstance(x, dict) and ("ZH" in x or "TW" in x) for x in subs)
            remark = " ".join(x for x in [("中字" if has_zh else ""),
                                          str(m.get("share_date") or ""),
                                          ("★" + str(m["rating"])) if m.get("rating") else ""] if x)
            out.append({"vod_id": mid, "vod_name": title,
                        "vod_pic": self._pic(m.get("thumbnail_image") or m.get("wide_thumbnail")),
                        "vod_remarks": remark})
        return out
    def _actors(self, items):
        out, seen = [], set()
        for a in items or []:
            pid = a.get("person_id")
            aka = a.get("also_known_as") or {}
            name = (a.get("name") or aka.get("jp") or aka.get("tw") or aka.get("en") or "").strip()
            if not pid or not name or pid in seen:
                continue
            seen.add(pid)
            en = (aka.get("en") or "").strip()
            out.append({"vod_id": "person:" + pid + ":" + urllib.parse.quote(name),
                        "vod_name": name + (f" ({en})" if en and en != name else ""),
                        "vod_pic": self._pic(a.get("profile_path")),
                        "vod_remarks": "演员"})
        return out
    def homeContent(self, filter=False):
        classes = []
        for k, n, _t, pages in CATS:
            classes += [{"type_id": f"{k}:{i}", "type_name": f"{n}·第{i}页"}
                        for i in range(1, pages + 1)]
        for cat, n, pages in ACTORS:
            classes += [{"type_id": f"actor:{cat}:{i}", "type_name": f"{n}·第{i}页"}
                        for i in range(1, pages + 1)]
        classes += [{"type_id": "genre:" + g, "type_name": "题材·" + g} for g in GENRES]
        data, _ = self._api(CATS[0][2].format(p=1))
        return {"class": classes, "list": self._movies(data)[:24], "filters": {}}
    def homeVideoContent(self):
        data, _ = self._api(CATS[0][2].format(p=1))
        return {"list": self._movies(data)[:24]}
    def categoryContent(self, tid, pg, filter=False, extend=None):
        tid = str(tid); pg = int(pg or 1)
        if tid.startswith("actor:"):
            _a, cat, p = tid.split(":", 2)
            page = int(p or pg)
            data, total = self._api(
                f"swx/movie/actor/{cat}?offset={48 * (page - 1)}&limit=48")
            vids = self._actors(data)
        elif tid.startswith("genre:"):
            g = tid.split(":", 1)[1]
            page = pg
            data, total = self._api("swx/movie/search?genre=" +
                                    urllib.parse.quote(g) + f"&page={page}&size=48")
            vids = self._movies(data)
        else:
            k, _, p = tid.partition(":")
            page = int(p or pg or 1)
            tpl = next((t for kk, _n, t, _pg in CATS if kk == k), CATS[0][2])
            data, total = self._api(tpl.format(p=page))
            vids = self._movies(data)
        return {"list": vids, "page": page,
                "pagecount": page + (1 if len(vids) >= 48 else 0),
                "limit": len(vids) or 48, "total": total or 99999}
    def _play_lines(self, m):
        """(group_name, lines) for one movie dict/detail."""
        url = m.get("wasabi_url_1") or ""
        if ".m3u8" in url and not any(x in url.lower() for x in BAD):
            return url
        return ""
    def detailContent(self, ids):
        vid = str(ids[0])
        if vid.startswith("person:"):
            _p, pid, qname = vid.split(":", 2)
            name = urllib.parse.unquote(qname)
            data, total = self._api(
                f"swx/movie/search?person_id={urllib.parse.quote(pid)}&page=1&size=48")
            lines, pic = [], ""
            for m in data or []:
                u = self._play_lines(m)
                if u:
                    lines.append(f"{m.get('title') or '播放'}${u}@@https://sadie-shop.site/")
                pic = pic or (m.get("thumbnail_image") or "")
            if not lines:
                lines = [f"播放${SITE}/actor/{pid}"]
            return {"list": [{"vod_id": vid, "vod_name": name,
                              "vod_pic": self._pic(pic), "vod_actor": name,
                              "vod_remarks": f"共{total}部" if total else "",
                              "vod_play_from": "Manko",
                              "vod_play_url": "#".join(lines),
                              "vod_content": name}]}
        data, _ = self._api("swx/movie/detail/" + urllib.parse.quote(vid))
        d = data if isinstance(data, dict) else {}
        title = (d.get("title") or "").strip()
        if not title:
            for t in d.get("title_display_name") or []:
                if t.get("title"):
                    title = t["title"]; break
        title = title or vid
        desc = ""
        for x in d.get("discription") or []:
            if x.get("language") == "zh":
                desc = x.get("overview") or ""; break
        if not desc and d.get("discription"):
            desc = d["discription"][0].get("overview") or ""
        cast, _t = self._api(f"swx/movie/actors/{urllib.parse.quote(vid)}?size=6&page=1")
        actor = " ".join(a["vod_name"] for a in self._actors(cast))
        groups, names = [], []
        url = self._play_lines(d)
        embed = d.get("wasabi_embed_url") or ""
        origin = "https://sadie-shop.site/"
        if embed.startswith("http"):
            origin = urllib.parse.urljoin(embed, "/")
        if url:
            groups.append(f"播放${url}@@{origin}"); names.append("Manko直链")
        if embed.startswith("http"):
            groups.append(f"播放${embed}"); names.append("Manko嗅探")
        if not groups:
            groups, names = [f"播放${SITE}/movie-info/{vid}"], ["Manko"]
        return {"list": [{"vod_id": vid, "vod_name": title,
                          "vod_pic": self._pic(d.get("cover_image")),
                          "vod_actor": actor,
                          "vod_director": d.get("country") or "",
                          "vod_year": str(d.get("share_date") or ""),
                          "vod_remarks": " ".join(x for x in [
                              (str(d["video_duration"]) + "分钟") if d.get("video_duration") else "",
                              " ".join(d.get("tags") or [])] if x),
                          "vod_play_from": "$$$".join(names),
                          "vod_play_url": "$$$".join(groups),
                          "vod_content": desc or title}]}
    def playerContent(self, flag, id, vipFlags=None):
        if "@@" in id:
            url, origin = id.split("@@", 1)
            return {"parse": 0, "url": url,
                    "header": {"User-Agent": UA, "Referer": origin}}
        if ".m3u8" in id:
            return {"parse": 0, "url": id,
                    "header": {"User-Agent": UA, "Referer": "https://sadie-shop.site/"}}
        return {"parse": 1, "url": id, "header": {"User-Agent": UA}}
    def searchContent(self, key, quick=False, pg=1):
        pg = int(pg or 1)
        data, total = self._api("swx/movie/search?keyword=" +
                                urllib.parse.quote(key) + f"&page={pg}&size=48")
        vids = self._movies(data)
        if pg == 1 and len(vids) < 48:  # merge actress matches
            adata, _t = self._api("swx/searchBy?keyword=" + urllib.parse.quote(key) +
                                  "&by=actress&page=1&size=24")
            vids += self._actors(adata)
        return {"list": vids, "page": pg,
                "pagecount": pg + 1 if len(vids) >= 48 else pg,
                "limit": len(vids) or 48, "total": total or len(vids)}
    def searchContentPage(self, key, quick, pg):
        return self.searchContent(key, quick, pg)
