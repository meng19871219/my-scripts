# coding=utf-8
# GetAV (getav.co) v5 - all uc variants (uc_/uc-u_/uc-ltx_/uc-uc_/uc_4k/uc_original) as 无码 first group - site-order categories, badge remarks, external VTT subs
# Site chips: 全部 4K 精校字幕 AI去码 无码 巨乳 内射 人妻 熟女 美少女 出轨 剧情
#             荡妇 潮吹 口交 多P 苗条 更多题材; bottom: 首页 最新 热门 资料库 搜索
# Badges (site aria-label): is4k->4K, isCracked->无码, subtitleLanguages zh->字幕
# Subtitles: detail RSC subtitles[] separate .vtt files (not in HLS);
#            playerContent returns Yingxia/CatVod "subs" [{name,url,lang,format}]
import re, html, json, urllib.parse, requests
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider: pass

HOSTS = ("https://getav.co", "https://getav.net")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
BAD = (".invalid", "placeholder", "advert", "banner", "casino", "betting", "camsk")
BAN_GENRES = {"167", "138", "1185", "623", "201", "714", "1080", "202"}
BAN_WORDS = ("男同", "女同性恋", "女同", "耽美", "百合", "拉拉", "性转", "性转换",
             "女装", "男娘", "伪娘", "人妖", "变性者", "娘化", "雌化")
CATS = (
    ("all", "全部", "/zh/hot?page={p}", 20, ()),
    ("4k", "4K", "/zh/4k?page={p}", 20, ("4K",)),
    ("refined", "精校字幕", "/zh/subtitle?type=refined&page={p}", 20, ("字幕",)),
    ("aiuc", "AI去码", "/zh/censored?source=uc&sort=latest&page={p}", 20, ("无码",)),
    ("uncensored", "无码", "/zh/uncensored?page={p}", 20, ("无码",)),
    ("latest", "最新", "/zh/latest?sort=uploadDate&page={p}", 20, ()),
    ("hot", "热门", "/zh/hot?page={p}", 10, ()),
    ("censored", "有码", "/zh/censored?page={p}", 20, ()),
    ("new", "新片上市", "/zh/new-releases?page={p}", 10, ()),
)
CHIP_GENRES = ((1, "巨乳"), (148, "内射"), (35, "人妻"), (187, "熟女"),
               (10, "美少女"), (24, "出轨"), (25, "剧情"), (43, "荡妇"),
               (16, "潮吹"), (28, "口交"), (3, "多P"), (18, "苗条"))
GENRES = ((250, "白天出轨"), (229, "淫乱真实"), (36, "女上位"), (27, "花痴"),
          (247, "企划"), (59, "颜射"), (601, "戏剧"), (157, "4小时以上作品"),
          (11, "高潮"), (12, "姐姐"), (238, "接吻"), (31, "白领女性"),
          (22, "通奸"), (20, "连裤袜"), (233, "素人作品"), (253, "美乳"),
          (29, "乳房"), (230, "大屁股"), (258, "流汗"), (69, "屁股"),
          (79, "恋腿癖"), (61, "母亲"), (73, "乱交"), (54, "巨臀"),
          (21, "女教师"), (239, "妹妹"), (100, "汗流浃背"), (57, "制服"),
          (71, "主观视角"), (68, "姐妹"), (14, "恋乳癖"), (240, "美臀"),
          (288, "精选综合"), (88, "深喉"), (191, "合集"), (19, "羞耻"),
          (268, "原作改编"), (17, "偶像艺人"), (62, "乳液"), (15, "纪录片"))

class Spider(BaseSpider):
    def getName(self): return "GetAV"
    def init(self, extend=""):
        self.host = HOSTS[0]
        self.session = requests.Session()
        self.headers = {"User-Agent": UA, "Referer": HOSTS[0] + "/zh/",
                        "Accept": "text/html,application/xhtml+xml",
                        "Accept-Language": "zh-CN,zh;q=0.9"}
        self.cache = {}
    def isVideoFormat(self, url):
        u = (url or "").lower()
        return ".m3u8" in u or ("deliveries" in u and "index.txt" in u)
    def manualVideoCheck(self): return False
    def _get(self, path):
        if path in self.cache: return self.cache[path]
        t = ""
        for host in HOSTS:
            try:
                r = self.session.get(host + path, headers=self.headers, timeout=20)
                r.encoding = "utf-8"
                if r.status_code < 400 and len(r.text) > 5000:
                    t = r.text; self.host = host; break
            except Exception:
                pass
        self.cache[path] = t
        return t
    def _txt(self, s):
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html.unescape(s or ""))).strip()
    def _pic(self, u):
        u = html.unescape(u or "").split("?")[0]
        u = re.sub(r"/images/cover/thumb/([^/]+)_thumb\.avif$", r"/images/cover/\1.jpg", u)
        if u.startswith("/"):
            u = "https://static.worldstatic.com" + u
        return u
    def _banned(self, title, genre_ids):
        if BAN_GENRES & set(str(g) for g in (genre_ids or [])):
            return True
        title = title or ""
        if re.search(r"男同(?!事|学|胞)|女同(?!事|学)|(?<!莎)(?<!克)拉拉(?!队)", title):
            return True
        return any(w in title for w in BAN_WORDS if w not in ("男同", "女同", "拉拉"))
    def _remark(self, badges, dur):
        seen = []
        for b in badges:
            if b and b not in seen: seen.append(b)
        dur = re.sub(r"\.0+$", "", dur or "")
        return " ".join(x for x in ["·".join(seen), dur] if x)
    def _objects(self, text):
        # RSC objects nest stars/genres arrays whose own {"id":...} broke
        # whole-object json.loads (search pages parsed only 8-13 of 24).
        # Extract fields per video object, bounded by the next video object.
        text = text or ""
        starts = [m for m in re.finditer(
            r'\{\\"id\\":\\"([A-Za-z0-9][A-Za-z0-9-]*-[A-Za-z0-9-]+)\\",\\"title\\":\\"((?:\\.|[^"\\])*?)\\"', text)]
        out = []
        for i, m in enumerate(starts):
            end = starts[i + 1].start() if i + 1 < len(starts) else m.start() + 6000
            seg = text[m.start():end]
            def field(name):
                fm = re.search(r'\\"' + name + r'\\":\\"((?:\\.|[^"\\])*?)\\"', seg)
                return fm.group(1) if fm else ""
            def flag(name):
                return bool(re.search(r'\\"' + name + r'\\":true', seg))
            langs = []
            lm = re.search(r'\\"subtitleLanguages\\":\[([^\]]*)\]', seg)
            if lm:
                langs = re.findall(r'\\"([^\\"]+)\\"', lm.group(1))
            gids = []
            gm = re.search(r'\\"genreIds\\":\[([^\]]*)\]', seg)
            if gm:
                gids = re.findall(r'\d+', gm.group(1))
            try:
                title = json.loads('"' + m.group(2).replace('\\"', '"').replace('"', '\\"') + '"')
            except Exception:
                title = m.group(2)
            out.append({"id": m.group(1), "title": title,
                        "localImg": field("localImg"), "img": field("img"),
                        "durationFormatted": field("durationFormatted"),
                        "is4k": flag("is4k"), "isCracked": flag("isCracked"),
                        "subtitleLanguages": langs, "genreIds": gids})
        return out
    def _pagecount(self, text, pg, vids):
        m = re.search(r'\\"totalPages\\":(\d+)', text or "")
        if m:
            return max(int(m.group(1)), pg)
        return pg + 1 if vids else pg
    def _videos(self, text, forced=(), purity=None):
        items, seen = {}, []
        for o in self._objects(text):
            code = str(o.get("id") or "").lower()
            title = self._txt(o.get("title") or "")
            if "-" not in code or not title or code in items:
                continue
            if self._banned(title, o.get("genreIds")):
                continue
            if purity == "uncensored" and not (code.startswith("fc2ppv") or o.get("isCracked")):
                continue
            if purity == "aiuc" and not o.get("isCracked"):
                continue
            if purity == "4k" and not o.get("is4k"):
                continue
            if purity == "refined" and not any(str(x).startswith("zh") for x in (o.get("subtitleLanguages") or [])):
                continue
            pic = self._pic(o.get("localImg") or o.get("img") or "")
            if any(x in pic.lower() for x in BAD):
                continue
            badges = list(forced)
            if o.get("is4k"): badges.append("4K")
            if o.get("isCracked") or code.startswith("fc2ppv"): badges.append("无码")
            if any(str(x).startswith("zh") for x in (o.get("subtitleLanguages") or [])):
                badges.append("字幕")
            badges.sort(key=lambda b: {"4K": 0, "无码": 1, "字幕": 2}.get(b, 3))
            items[code] = {"vod_id": code, "vod_name": title,
                           "vod_pic": pic + "@User-Agent=" + urllib.parse.quote(UA) if pic else "",
                           "vod_remarks": self._remark(badges, o.get("durationFormatted") or "")}
            seen.append(code)
        for m in re.finditer(r'href="/zh/videos/([a-z0-9][a-z0-9-]*)"', text or ""):
            code = m.group(1)
            if purity and code not in items:
                continue
            seg = text[m.start():m.start() + 3000]
            img = re.search(r'<img src="([^"]+)" alt="([^"]+)"', seg)
            if img and code.upper() in img.group(2).upper():
                title = self._txt(img.group(2))
            else:
                # lazy cards past the fold have no <img> yet; title link is in h3
                tm = re.search(r'href="/zh/videos/' + re.escape(code) + r'">([^<]+)</a>', seg)
                if not tm:
                    continue
                title = code.upper() + " " + self._txt(tm.group(1))
            if self._banned(title, []):
                items.pop(code, None)
                if code in seen: seen.remove(code)
                continue
            badge_m = re.search(r'aria-label="((?:4K|无码|字幕)(?: \| (?:4K|无码|字幕))*)"', seg)
            badges = [b.strip() for b in badge_m.group(1).split("|")] if badge_m else []
            badges = list(forced) + badges
            if code.startswith("fc2ppv") and "无码" not in badges:
                badges.append("无码")
            badges.sort(key=lambda b: {"4K": 0, "无码": 1, "字幕": 2}.get(b, 3))
            dur_m = re.search(r'>(\d+:\d{2}:\d{2})<', seg)
            pic = self._pic(img.group(1)) if img else ""
            if any(x in pic.lower() for x in BAD):
                continue
            if code in items:
                if len(title) > len(items[code]["vod_name"]):
                    items[code]["vod_name"] = title
                if badges and "无码" not in items[code]["vod_remarks"] and "字幕" not in items[code]["vod_remarks"]:
                    items[code]["vod_remarks"] = self._remark(
                        badges, dur_m.group(1) if dur_m else items[code]["vod_remarks"].split()[-1] if items[code]["vod_remarks"].split() else "")
                continue
            items[code] = {"vod_id": code, "vod_name": title,
                           "vod_pic": pic + "@User-Agent=" + urllib.parse.quote(UA) if pic else "",
                           "vod_remarks": self._remark(badges, dur_m.group(1) if dur_m else "")}
            seen.append(code)
        return [items[c] for c in seen]
    def homeContent(self, filter=False):
        classes = []
        for k, n, _tpl, pages, _f in CATS:
            classes += [{"type_id": f"{k}:{i}", "type_name": f"{n}·第{i}页"}
                        for i in range(1, pages + 1)]
            if k == "uncensored":
                classes += [{"type_id": f"genre:{gid}", "type_name": n}
                            for gid, n in CHIP_GENRES]
        classes += [{"type_id": f"genre:{gid}", "type_name": f"题材·{n}"}
                    for gid, n in GENRES]
        return {"class": classes,
                "list": self._videos(self._get("/zh/hot?page=1"))[:24],
                "filters": {}}
    def homeVideoContent(self):
        return {"list": self._videos(self._get("/zh/hot?page=1"))[:24]}
    def categoryContent(self, tid, pg, filter=False, extend=None):
        tid = str(tid); pg = int(pg or 1)
        forced = ()
        if tid.startswith("genre:"):
            gid = tid.split(":", 1)[1]
            path, page = f"/zh/genres/{gid}?page={pg}", pg
        else:
            k, _, p = tid.partition(":")
            base = int(p or 1)
            page = base + pg - 1 if pg > 1 else base
            tpl, forced = next(((t, f) for kk, _n, t, _pg, f in CATS if kk == k),
                               (CATS[0][2], ()))
            path = tpl.format(p=page)
        text = self._get(path)
        purity = k if (not tid.startswith("genre:") and k in ("uncensored", "aiuc", "4k", "refined")) else None
        vids = self._videos(text, forced, purity)
        return {"list": vids, "page": page,
                "pagecount": self._pagecount(text, page, vids),
                "limit": len(vids) or 40, "total": 99999}
    def _subtitles(self, text):
        found = []
        for lang, src, url, q in re.findall(
                r'\\"language\\":\\"([^\\"]+)\\",\\"source\\":\\"([^\\"]+)\\",'
                r'\\"filePath\\":\\"([^\\"]+)\\",\\"qualityScore\\":(\d+)', text or ""):
            if lang not in ("zh", "zhtw", "zh-hk", "en"):
                continue
            rank = {("zh", "refined"): 0, ("zh", "subtitlecat"): 1,
                    ("zhtw", "refined"): 2, ("zhtw", "subtitlecat"): 3,
                    ("zh-hk", "refined"): 4, ("en", "refined"): 5,
                    ("en", "subtitlecat"): 6}.get((lang, src), 9)
            name = {"zh": "简体字幕", "zhtw": "繁体字幕", "zh-hk": "繁体字幕",
                    "en": "英文字幕"}[lang] + ("·精校" if src == "refined" else "")
            found.append((rank, {"name": name, "url": url.replace("\\/", "/"),
                                 "lang": "zh-Hans" if lang == "zh" else
                                         "zh-Hant" if lang in ("zhtw", "zh-hk") else "en",
                                 "format": "text/vtt"}))
        found.sort(key=lambda x: x[0])
        out, seen = [], set()
        for _r, s in found:
            if s["lang"] in seen: continue
            seen.add(s["lang"]); out.append(s)
        return out[:4]
    def detailContent(self, ids):
        code = str(ids[0]).strip("/").split("/")[-1].lower()
        text = self._get(f"/zh/videos/{code}")
        tm = re.search(r"<title>([^<]+)</title>", text)
        raw_title = self._txt(tm.group(1)) if tm else code.upper()
        badges = []
        if "无码" in raw_title.split("]")[0] or "【无码】" in raw_title or code.startswith("fc2ppv"):
            badges.append("无码")
        if "中文字幕" in raw_title or "精校中字" in raw_title: badges.append("字幕")
        title = re.sub(r"\s*\|\s*GetAV\s*$", "", raw_title)
        title = re.sub(r"^\[[^\]]*\]\s*", "", title)
        picm = re.search(r'property="og:image" content="([^"]+)"', text) or \
               re.search(r'https://static\.worldstatic\.com/images/cover/[^"\']+\.jpg', text)
        pic = ""
        if picm:
            pic = picm.group(1) if picm.lastindex else picm.group(0)
        plain = self._txt(re.sub(r"<script[\s\S]*?</script>", "", text))
        actor = ""
        am = re.search(r"分享演员(.+?)发行日期", plain)
        if am: actor = am.group(1)
        date = re.search(r"发行日期\s*:\s*([\d-]+)", plain)
        studio = re.search(r"片商\s*:\s*(\S+(?:\s\S+)?)\s+发行商", plain)
        dur = re.search(r'\\"durationFormatted\\":\\"([\d:.]+)', text)
        subs = self._subtitles(text)
        sub_tag = "~getav-subs~" + urllib.parse.quote(json.dumps(subs)) if subs else ""
        # videoSources type variants (426-title sample 2026-12-20):
        # raw_* 原版, raw_4k; uc_* / uc-u_* / uc-ltx_* / uc-uc_* / uc_4k /
        # uc_original all 无码 (old uc- prefix missed uc_ = MIAB-108);
        # cn_* 中文版. Dedupe same resolution across uc variants by priority.
        srcs = []
        for typ, url, pri in re.findall(
                r'\\"type\\":\\"([^\\"]+)\\",\\"url\\":\\"([^\\"]+)'
                r'(?:\\",\\"priority\\":(\d+))?', text):
            url = url.replace("\\u0026", "&").replace("\\/", "/")
            if "deliveries" in url:
                srcs.append((typ, url, int(pri or 0)))
        def classify(t):
            if t.startswith("uc"): return "无码"
            if t.startswith("cn"): return "中文版"
            if t.startswith("raw"): return "原版"
            return t.split("_")[0]
        def label(t):
            if t.endswith("_4k") or t == "raw_4k": return "4K", 4320
            if t.endswith("_original"): return "原画", 4000
            q = re.search(r"(\d+)p$", t)
            return (q.group(1) + "p", int(q.group(1))) if q else (t, 0)
        by_group = {}
        for typ, url, pri in srcs:
            g = classify(typ); lab, rank = label(typ)
            cur = by_group.setdefault(g, {})
            if lab not in cur or pri > cur[lab][0]:
                cur[lab] = (pri, rank, url)
        if code.startswith("fc2ppv") and "原版" in by_group and "无码" not in by_group:
            by_group["无码"] = by_group.pop("原版")  # FC2 native uncensored
        # remarks badge must match playable versions
        if "无码" in by_group:
            if "无码" not in badges: badges.insert(0, "无码")
        elif "无码" in badges:
            badges.remove("无码")
        if subs and "字幕" not in badges: badges.append("字幕")
        if any(t.endswith("_4k") for t, _u, _p in srcs) and "4K" not in badges:
            badges.insert(0, "4K")
        badges.sort(key=lambda b: {"4K": 0, "无码": 1, "字幕": 2}.get(b, 3))
        sub_mark = "（字幕）" if subs else ""
        groups, names = [], []
        for g in ["无码", "中文版", "原版"] + [x for x in by_group if x not in ("无码", "中文版", "原版")]:
            if g not in by_group: continue
            eps = sorted(by_group[g].items(), key=lambda kv: -kv[1][1])
            groups.append("#".join(f"{lab}${v[2]}{sub_tag}" for lab, v in eps))
            names.append(g + sub_mark)
        if not groups:
            groups, names = [f"播放${self.host}/zh/videos/{code}"], ["GetAV"]
        return {"list": [{"vod_id": code, "vod_name": title,
                          "vod_pic": pic + "@User-Agent=" + urllib.parse.quote(UA) if pic else "",
                          "vod_actor": actor,
                          "vod_director": studio.group(1) if studio else "",
                          "vod_year": date.group(1) if date else "",
                          "vod_remarks": self._remark(badges, dur.group(1) if dur else "") or code.upper(),
                          "vod_play_from": "$$$".join(names),
                          "vod_play_url": "$$$".join(groups),
                          "vod_content": title}]}
    def playerContent(self, flag, id, vipFlags=None):
        url, _, tag = str(id).partition("~getav-subs~")
        if "deliveries" in url or ".m3u8" in url:
            out = {"parse": 0, "url": url,
                   "header": {"User-Agent": UA, "Referer": self.host + "/"}}
            if tag:
                try:
                    out["subs"] = json.loads(urllib.parse.unquote(tag))
                except Exception:
                    pass
            return out
        return {"parse": 1, "url": url, "header": {"User-Agent": UA}}
    def searchContent(self, key, quick=False, pg=1):
        pg = int(pg or 1)
        path = "/zh/search?q=" + urllib.parse.quote(key) + f"&page={pg}"
        text = self._get(path)
        vids = self._videos(text)
        # site search page size is 24 and RSC carries real totalPages;
        # old len>=24 gate failed because parsing dropped most cards
        return {"list": vids, "page": pg,
                "pagecount": self._pagecount(text, pg, vids),
                "limit": len(vids) or 24, "total": 9999}
    def searchContentPage(self, key, quick, pg):
        return self.searchContent(key, quick, pg)
