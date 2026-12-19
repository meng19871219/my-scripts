# coding=utf-8
# Huangguo short drama (huangguoai.com) - JSON API via parser Worker, HMAC signed
# + episodes ranking (finished first, then episode count desc; full scan ai-duanju+ai-manju, 30min cache)
# + same-sex, gender-swap (性转) AND crossdressing (女装/男娘/伪娘) content filtered everywhere (tag-level + title/desc text, anti-false-positive guards)
import time, hmac, hashlib, re, urllib.parse, requests
from concurrent.futures import ThreadPoolExecutor
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider: pass

API = "https://huangguo-parser.13681235735.workers.dev"
SITE = "https://huangguoai.com"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
SECRET = "hg-dx150-2026-11-w7Qm4pLz"
ORIGIN = "https://drdrdrrddrdr.github.io"
REFERER = "https://drdrdrrddrdr.github.io/huangguo-web/"
CATS = (("ai-duanju", "AI短剧", 30), ("ai-manju", "AI漫剧", 30),
        ("chigua", "吃瓜·全部", 20), ("chigua:remen", "吃瓜·热门", 10),
        ("chigua:yuanchuang", "吃瓜·AI原创", 10),
        ("rank:hot", "热播榜", 5), ("rank:recommend", "推荐榜", 5), ("rank:potential", "潜力榜", 5))
BLOCK_TAGS = {"男同", "女同", "同性", "耽美", "百合", "同志", "bl", "gl", "gay", "lesbian", "yaoi", "yuri", "lgbt", "lgbtq",
              "性转", "转性", "娘化", "雌化", "变性", "性别转换",
              "女装", "男娘", "伪娘", "女装大佬", "男扮女装", "异装", "异装癖",
              "crossdress", "cross-dress", "trap", "femboy", "otokonoko"}
BLOCK_RE = re.compile(
    r"男同(?!学|事)|女同(?!学|事|乐|床|欢)|同性恋|同性爱|耽美|双男主|攻受|断袖|龙阳|"
    r"百合(?!子)|(?<!克)拉拉(?!队)|同志|"
    r"性转|转性|娘化|雌化|变性手术|性别(?:转换|转变|互换|交换)|男女互换|变成女生(?!心目)|"
    r"(?<!猫)女装|男娘|伪娘|异装癖|(?:男)?扮成女(?:人|生)|假扮女(?:人|生)|"
    r"(?<![A-Za-z])(?:BL|GL|gay|lesbian|yaoi|yuri|LGBTQ?|cross-?dress(?:er|ing)?|femboy|otokonoko|trap)(?![A-Za-z])", re.I)

class Spider(BaseSpider):
    def getName(self): return "黄果短剧"
    def init(self, extend=""):
        self.session = requests.Session()
        self.cache = {}
        self._rank = None
        self._rank_ts = 0
        self._blocked_ids = set()
    def _req(self, url, method="get", body=None):
        signed = url.startswith(API)
        path = url[len(API):] if signed else ""
        for shift in ([0, -1, 1] if signed else [0, 0]):
            h = {"User-Agent": UA, "Accept": "application/json, text/plain, */*", "Referer": SITE + "/"}
            if signed:
                win = int(time.time()) // 300 + shift
                h["Origin"] = ORIGIN; h["Referer"] = REFERER
                h["X-HG-Ts"] = str(win * 300)
                h["X-HG-Sig"] = hmac.new(SECRET.encode(), f"{win}\n{path}".encode(), hashlib.sha256).hexdigest()
            try:
                r = self.session.request(method, url, headers=h, json=body, timeout=15)
                if r.status_code == 200:
                    return r.json()
                if not signed or r.status_code not in (401, 403):
                    return None
            except Exception:
                pass
        return None
    def _pic(self, u):
        u = str(u or "")
        if not u: return ""
        if u.startswith("http"): return API + "/media?url=" + urllib.parse.quote(u, safe="")
        return API + u
    def _blocked_text(self, *texts):
        return any(BLOCK_RE.search(str(s or "")) for s in texts)
    def _blocked_raw(self, x):
        for key in ("vod_tags", "tags"):
            tags = x.get(key)
            if isinstance(tags, list) and any(str(v).strip().lower() in BLOCK_TAGS for v in tags):
                return True
            if isinstance(tags, str) and tags.strip().lower() in BLOCK_TAGS:
                return True
        return self._blocked_text(x.get("vod_name"), x.get("title"), x.get("vod_remarks"),
                                  x.get("vod_desc"), x.get("description"), x.get("desc"),
                                  x.get("vod_type_name"))
    def _blocked_vod(self, v):
        return self._blocked_text(v.get("vod_name"), v.get("vod_remarks"),
                                  v.get("vod_content"), v.get("type_name"))
    def _filter_site_items(self, raw_items):
        # site-API items carry no tags: cross-check ids against the ranking scan's blocked set
        self._ranking()
        return [x for x in raw_items
                if str(x.get("id") or "") not in self._blocked_ids and not self._blocked_raw(x)]
    def _vod(self, x):
        tags = x.get("vod_tags")
        return {"vod_id": str(x.get("vod_id") or x.get("id") or ""),
                "vod_name": str(x.get("vod_name") or x.get("title") or ""),
                "vod_pic": self._pic(x.get("vod_pic") or x.get("cover")),
                "vod_remarks": str(x.get("vod_remarks") or ""),
                "vod_year": str(x.get("vod_year") or ""),
                "vod_content": str(x.get("vod_desc") or x.get("description") or ""),
                "type_name": " / ".join(tags) if isinstance(tags, list) else str(x.get("vod_type_name") or "")}
    def _site_vod(self, x):
        eps = x.get("episode_count") or 0
        tag = [f"{eps}集" if eps else "", "原创" if x.get("is_original") else "", f"{x['score']}分" if x.get("score") else ""]
        return {"vod_id": str(x.get("id") or ""), "vod_name": str(x.get("title") or ""),
                "vod_pic": self._pic(x.get("cover")), "vod_remarks": " · ".join(t for t in tag if t),
                "vod_content": str(x.get("description") or "")}
    def _list(self, tid, page):
        size = 50
        if tid.startswith("topic:"):
            d = self._req(f"{SITE}/api/topics/{urllib.parse.quote(tid[6:])}?page={page}&size={size}")
            v = ((d or {}).get("data") or {}).get("videos") or {}
            items = [self._site_vod(x) for x in self._filter_site_items(v.get("items") or [])]
            pg = v.get("pagination") or {}
            return items, int(pg.get("pages") or (page + 1 if items else page))
        if tid.startswith("chigua"):
            cate = tid.split(":")[1] if ":" in tid else "all"
            d = self._req(f"{API}/api/chigua?cate={cate}&page={page}&size={size}")
            items = [self._vod(x) for x in (d or {}).get("list") or [] if not self._blocked_raw(x)]
            if items:
                return items, int(d.get("pagecount") or page + 1)
            s = self._req(f"{SITE}/api/posts?cate={cate}&page={page}&size={size}")
            data = (s or {}).get("data") or {}
            items = [{"vod_id": "archives_" + str(x.get("id") or ""), "vod_name": str(x.get("title") or ""),
                      "vod_pic": self._pic(x.get("cover")), "vod_remarks": str(x.get("created_at") or ""),
                      "vod_content": str(x.get("desc") or "")} for x in data.get("items") or [] if not self._blocked_raw(x)]
            pg = data.get("pagination") or {}
            return items, int(pg.get("pages") or (page + 1 if items else page))
        if tid.startswith("rank:"):
            d = self._req(f"{API}/api/ranks/{tid[5:]}?page={page}&size={size}")
        else:
            d = self._req(f"{API}/api/category/{urllib.parse.quote(tid)}?page={page}&size={size}&sort=latest")
        items = [self._vod(x) for x in (d or {}).get("list") or [] if not self._blocked_raw(x)]
        return items, int((d or {}).get("pagecount") or (page + 1 if items else page))

    def _cat_raw(self, tid, page):
        for attempt in range(3):
            d = self._req(f"{API}/api/category/{urllib.parse.quote(tid)}?page={page}&size=50&sort=latest")
            if d and isinstance(d.get("list"), list):
                return d
            if attempt < 2:
                time.sleep(0.5)
        return None
    def _ranking(self):
        if getattr(self, "_rank", None) is not None and time.time() - self._rank_ts < 1800:
            return self._rank
        jobs = []
        for tid in ("ai-duanju", "ai-manju"):
            first = self._cat_raw(tid, 1)
            pages = int((first or {}).get("pagecount") or 30)
            if first:
                jobs.append(first)
            jobs += [(tid, p) for p in range(2, pages + 1)]
        def fetch(job):
            return self._cat_raw(job[0], job[1])
        todo = [j for j in jobs if isinstance(j, tuple)]
        done = [j for j in jobs if isinstance(j, dict)]
        if todo:
            with ThreadPoolExecutor(max_workers=8) as ex:
                done += [d for d in ex.map(fetch, todo) if d]
        out, seen, blocked = [], set(), set()
        for d in done:
            for x in d.get("list") or []:
                vid = str(x.get("vod_id") or x.get("id") or "")
                name = str(x.get("vod_name") or x.get("title") or "")
                pic = str(x.get("vod_pic") or x.get("cover") or "")
                if not vid or not name or vid in seen or ".invalid" in pic or ".invalid" in vid:
                    continue
                seen.add(vid)
                if self._blocked_raw(x):
                    blocked.add(vid)
                    continue
                remarks = str(x.get("vod_remarks") or "")
                eps = x.get("vod_episode_count")
                if not isinstance(eps, (int, float)) or eps <= 0:
                    m = re.search(r"(?:全|更新至)(\d+)集", remarks)
                    eps = int(m.group(1)) if m else 0
                fin = x.get("vod_finished")
                if not isinstance(fin, bool):
                    fin = remarks.startswith("全")
                vod = self._vod(x)
                vod["_eps"] = int(eps)
                vod["_fin"] = bool(fin)
                vod["_score"] = float(x.get("vod_score") or 0)
                vod["_hot"] = float(x.get("vod_hot") or 0)
                out.append(vod)
        out.sort(key=lambda v: (0 if v["_fin"] else 1, -v["_eps"], -v["_score"], -v["_hot"]))
        for i, v in enumerate(out, 1):
            label = f"全{v['_eps']}集" if v["_fin"] else f"更新至{v['_eps']}集"
            v["vod_remarks"] = f"第{i}名 · {label}" + (f" · {v['_score']:g}分" if v["_score"] else "")
        self._rank, self._rank_ts = out, time.time()
        self._blocked_ids = blocked
        return out
    def homeContent(self, filter=False):
        classes = [{"type_id": "episodes_rank", "type_name": "集数排名"}]
        for k, n, pages in CATS:
            classes += [{"type_id": f"{k}:{i}", "type_name": f"{n}·第{i}页"} for i in range(1, pages + 1)]
        try:
            t = self._req(SITE + "/api/topics")
            for it in ((t or {}).get("data") or {}).get("items") or []:
                if it.get("slug") and not self._blocked_text(it.get("title"), it.get("slug")):
                    classes.append({"type_id": "topic:" + it["slug"] + ":1",
                                    "type_name": "专题·" + str(it.get("title") or "")[:10]})
        except Exception:
            pass
        d = self._req(API + "/api/all")
        sec = ((d or {}).get("sections") or {}).get("recommend") or {}
        lst = [self._vod(x) for x in sec.get("list") or [] if not self._blocked_raw(x)]
        if not lst:
            lst, _ = self._list("ai-duanju", 1)
        return {"class": classes, "list": lst[:24], "filters": {}}
    def categoryContent(self, tid, pg, filter, extend):
        if str(tid) == "episodes_rank":
            page = max(1, int(pg or 1))
            items = self._ranking()
            chunk = [{k: v for k, v in x.items() if not k.startswith("_")}
                     for x in items[(page - 1) * 50:page * 50]]
            return {"list": chunk, "page": page,
                    "pagecount": max(1, (len(items) + 49) // 50),
                    "limit": 50, "total": len(items)}
        base, _, p = str(tid).rpartition(":")
        if base and p.isdigit() and not tid.startswith(("chigua:", "rank:")):
            tid, page = base, int(p)
        elif tid.startswith(("chigua:", "rank:")):
            parts = tid.split(":")
            if len(parts) == 3 and parts[2].isdigit():
                tid, page = ":".join(parts[:2]), int(parts[2])
            else:
                page = int(pg or 1)
        else:
            page = int(pg or 1)
        items, pages = self._list(tid, page)
        return {"list": items, "page": page, "pagecount": pages, "limit": len(items), "total": pages * len(items)}
    def detailContent(self, ids):
        vid = str(ids[0] if ids else "").strip()
        if not vid: return {"list": []}
        d = self._req(f"{API}/api/detail/{urllib.parse.quote(vid)}")
        lst = (d or {}).get("list") or []
        x = lst[0] if lst else None
        if not x and vid.startswith("archives_"):
            s = self._req(f"{SITE}/api/posts/{vid[9:]}")
            pd = (s or {}).get("data") or {}
            if pd.get("title") or pd.get("content"):
                x = {"vod_id": vid, "vod_name": pd.get("title") or "", "vod_pic": pd.get("cover") or "",
                     "vod_remarks": pd.get("created_at") or "", "vod_content": pd.get("content") or "", "episodes": []}
        if not x: return {"list": []}
        eps = x.get("episodes") or []
        if vid.startswith("archives_"):
            pv = self._post_videos(vid[9:])
            if pv:
                eps = [{"ep": str(i + 1), "title": f"视频{i+1}"} for i in range(len(pv))]
        if not eps:
            eps = [{"ep": "1", "title": "第1集"}]
        vod = self._vod(x)
        vod["vod_id"] = vid
        vod["vod_play_from"] = "黄果"
        vod["vod_play_url"] = "#".join(f"{e.get('title') or '第' + str(e.get('ep') or 1) + '集'}${vid}|||{e.get('ep') or 1}" for e in eps)
        return {"list": [vod]}
    def _post_videos(self, pid):
        d = self._req(f"{SITE}/api/posts/{pid}/playback", "post", {})
        data = (d or {}).get("data") or {}
        return [{"index": v.get("index", i), "url": v["url"], "cdn": data.get("cdn") or {}}
                for i, v in enumerate(data.get("videos") or []) if v.get("url")]
    def searchContent(self, key, quick, pg="1"):
        page = int(pg or 1)
        d = self._req(f"{API}/api/search/{urllib.parse.quote(key)}?page={page}&size=50")
        items = [self._vod(x) for x in (d or {}).get("list") or [] if not self._blocked_raw(x)]
        pages = page + 1 if items else page
        if not items:
            s = self._req(f"{SITE}/api/search?q={urllib.parse.quote(key)}&page={page}&size=50")
            data = (s or {}).get("data") or {}
            items = [self._site_vod(x) for x in self._filter_site_items(data.get("items") or [])]
            pg2 = data.get("pagination") or {}
            pages = int(pg2.get("pages") or (page + 1 if items else page))
        return {"list": items, "page": page, "pagecount": pages, "limit": len(items), "total": pages * len(items)}
    def playerContent(self, flag, id, vipFlags):
        parts = str(id).split("|||")
        vid, ep = parts[0].strip(), parts[1] if len(parts) > 1 else "1"
        hdr = {"User-Agent": UA, "Referer": SITE + "/"}
        if vid.startswith("archives_"):
            pv = self._post_videos(vid[9:])
            n = max(1, int(ep) if str(ep).isdigit() else 1)
            v = next((x for x in pv if int(x["index"]) == n - 1), pv[n - 1] if len(pv) >= n else (pv[0] if pv else None))
            if v:
                cdn = v["cdn"]
                if cdn.get("authKey") and cdn.get("authValue"): hdr[str(cdn["authKey"])] = str(cdn["authValue"])
                if cdn.get("app"): hdr["x-cdn-app"] = str(cdn["app"])
                return {"parse": 0, "url": v["url"], "header": hdr}
            s = self._req(f"{SITE}/api/posts/{vid[9:]}")
            pd = (s or {}).get("data") or {}
            if str(pd.get("video_url") or "").startswith("http"):
                return {"parse": 0, "url": pd["video_url"], "header": hdr}
            import re
            m = re.search(r"/video/(\d+)/", str(pd.get("content") or ""))
            if not m: return {"parse": 0, "url": ""}
            vid = m.group(1)
        d = self._req(f"{API}/api/play?url={urllib.parse.quote(vid)}&ep={urllib.parse.quote(str(ep))}")
        if not d or not d.get("url"): return {"parse": 0, "url": ""}
        return {"parse": 0, "url": str(d["url"]), "header": hdr}
