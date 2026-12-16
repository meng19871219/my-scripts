# -*- coding: utf-8 -*-
import sys
import re
import requests
from urllib.parse import quote, unquote, urljoin
from bs4 import BeautifulSoup

sys.path.append('..')
from base.spider import Spider


class Spider(Spider):
    def getName(self):
        return "有声骚麦"

    def init(self, extend=""):
        self.host = "https://www.yssm5.xyz"
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Referer": self.host + "/",
        })

    def isVideoFormat(self, url):
        return any(x in url.lower() for x in ['.mp3', '.m4a', '.aac', '.m3u8', '.mp4'])

    def manualVideoCheck(self):
        return False

    def _fetch(self, url):
        try:
            r = self.session.get(url, timeout=15)
            r.encoding = "utf-8"
            return r.text
        except Exception as e:
            print(f"[yssm] 请求失败: {url} -> {e}")
            return ""

    def _abs_url(self, url):
        if not url:
            return ""
        if url.startswith(("http://", "https://")):
            return url
        if url.startswith("//"):
            return "https:" + url
        if url.startswith("/"):
            return self.host + url
        return self.host + "/" + url

    def _clean(self, text):
        if not text:
            return ""
        return re.sub(r"\s+", " ", text.strip())

    # ---------- 解析分类/首页/热播榜卡片（保持不变） ----------
    def _parse_book_list(self, html):
        soup = BeautifulSoup(html, 'html.parser')
        books = []

        # 2026-12-16 站点改版: a.au-book -> /read/{id}.html
        for card in soup.select('a.au-book'):
            href = card.get('href', '')
            m = re.search(r'/read/(\d+)\.html', href)
            if not m:
                continue
            title_tag = card.select_one('.au-book-title')
            title = self._clean(title_tag.text) if title_tag else self._clean(card.get('title', ''))
            author_tag = card.select_one('.au-book-author')
            author = self._clean(author_tag.text) if author_tag else ""
            views_tag = card.select_one('.au-book-views')
            ep_tag = card.select_one('.au-book-ep')
            remark = " ".join(x for x in [
                self._clean(ep_tag.text) if ep_tag else "",
                self._clean(views_tag.text) if views_tag else ""] if x)
            books.append({
                "vod_id": m.group(1),
                "vod_name": f"{title} - {author}" if author else title,
                "vod_pic": "",
                "vod_remarks": remark,
            })
        if books:
            return books

        cards = soup.select('a.book-card')
        if not cards:
            cards = soup.select('.book-card')

        for card in cards:
            try:
                href = card.get('href', '')
                if not href:
                    play_a = card.select_one('a')
                    if play_a:
                        href = play_a.get('href', '')
                vid_match = re.search(r'/play\.php\?id=(\d+)', href)
                if not vid_match:
                    continue
                vod_id = vid_match.group(1)

                title_tag = card.select_one('.book-title')
                title = self._clean(title_tag.text) if title_tag else ""

                meta_tag = card.select_one('.book-meta')
                author = ""
                if meta_tag:
                    text = meta_tag.get_text(strip=True)
                    if '：' in text:
                        author = text.split('：', 1)[1].strip()
                    elif ':' in text:
                        author = text.split(':', 1)[1].strip()
                    else:
                        author = text

                read_tag = card.select_one('.read-link')
                play_count = self._clean(read_tag.text) if read_tag else ""
                remark = f"播放:{play_count}" if play_count else ""

                books.append({
                    "vod_id": vod_id,
                    "vod_name": f"{title} - {author}" if author else title,
                    "vod_pic": "",
                    "vod_remarks": remark,
                })
            except Exception:
                continue
        return books

    # ---------- 解析最新更新列表（保持不变） ----------
    def _parse_update_list(self, html):
        soup = BeautifulSoup(html, 'html.parser')
        items = soup.select('.update-item')
        books = []
        for item in items:
            try:
                play_a = item.select_one('.update-play a')
                if not play_a:
                    continue
                href = play_a.get('href', '')
                vid_match = re.search(r'/play\.php\?id=(\d+)', href)
                if not vid_match:
                    continue
                vod_id = vid_match.group(1)

                title_a = item.select_one('.update-title a')
                title = self._clean(title_a.text) if title_a else ""

                author_span = item.select_one('.update-meta a')
                author = self._clean(author_span.text) if author_span else ""

                time_span = item.select_one('.update-meta span:last-child')
                date = self._clean(time_span.text) if time_span else ""

                read_link = item.select_one('.read-link')
                play_count = self._clean(read_link.text) if read_link else ""

                remark = f"{date} 播放:{play_count}" if play_count else date

                books.append({
                    "vod_id": vod_id,
                    "vod_name": f"{title} - {author}" if author else title,
                    "vod_pic": "",
                    "vod_remarks": remark,
                })
            except Exception:
                continue
        return books

    # ---------- 修复：解析主播列表（解码中文名） ----------
    def _parse_author_list(self, html):
        soup = BeautifulSoup(html, 'html.parser')
        # 2026-12-16 改版: /author.php?name=XX 链接, 文案 "名字 N 部 · M 集"
        authors_new = []
        seen = set()
        for a in soup.select('a[href*="author.php?name="]'):
            m = re.search(r'name=([^&]+)', a.get('href', ''))
            if not m:
                continue
            name = unquote(m.group(1))
            if name in seen:
                continue
            seen.add(name)
            text = self._clean(a.get_text(" "))
            remark = ""
            rm = re.search(r'(\d+\s*部.*)$', text)
            if rm:
                remark = rm.group(1)
            authors_new.append({"vod_id": name, "vod_name": name, "vod_pic": "", "vod_remarks": remark})
        if authors_new:
            return authors_new
        items = soup.select('a.host-item')
        if not items:
            items = soup.select('.host-item a')
            if not items:
                items = soup.select('.host-item')
        authors = []
        for item in items:
            try:
                href = item.get('href', '')
                if not href and item.name == 'a':
                    href = item.get('href', '')
                elif not href:
                    a_tag = item.select_one('a')
                    if a_tag:
                        href = a_tag.get('href', '')
                name_match = re.search(r'name=([^&]+)', href)
                if name_match:
                    # 对提取到的编码字符串进行 URL 解码
                    author_name = unquote(name_match.group(1))
                else:
                    name_tag = item.select_one('.host-name')
                    author_name = self._clean(name_tag.text) if name_tag else "未知"

                count_tag = item.select_one('.host-books')
                count = self._clean(count_tag.text) if count_tag else "0部作品"

                authors.append({
                    "vod_id": author_name,
                    "vod_name": author_name,
                    "vod_pic": "",
                    "vod_remarks": count,
                })
            except Exception:
                continue
        return authors

    # ---------- 修复：获取主播所有作品（防止死循环） ----------
    def _fetch_author_works(self, author_name):
        works = []
        page = 1
        max_pages = 100  # 安全限制，防止死循环
        while page <= max_pages:
            url = f"{self.host}/author.php?name={quote(author_name)}"  # 2026-12-16 改版单页
            html = self._fetch(url)
            if not html:
                break
            new_books = self._parse_book_list(html)
            if new_books:
                works.extend({"vod_id": b["vod_id"], "vod_name": b["vod_name"]} for b in new_books)
                break
            soup = BeautifulSoup(html, 'html.parser')
            cards = soup.select('a.book-card')
            if not cards:
                cards = soup.select('.book-card')
            if not cards:
                break
            page_works = []
            for card in cards:
                href = card.get('href', '')
                if not href:
                    play_a = card.select_one('a')
                    if play_a:
                        href = play_a.get('href', '')
                vid_match = re.search(r'/play\.php\?id=(\d+)', href)
                if not vid_match:
                    continue
                vid = vid_match.group(1)
                title_tag = card.select_one('.book-title')
                title = self._clean(title_tag.text) if title_tag else "未知"
                page_works.append({"vod_id": vid, "vod_name": title})
            if not page_works:
                break
            works.extend(page_works)

            # 检测下一页：查找 "»" 按钮（或 <a> 标签）
            next_btn = soup.find('button', string=re.compile('»'))
            if not next_btn or next_btn.get('disabled'):
                next_link = soup.find('a', string=re.compile('»'))
                if not next_link or 'disabled' in next_link.get('class', []):
                    break
            page += 1
        return works

    # ---------- 提取分页总页数（保持不变） ----------
    def _get_pagecount(self, html):
        soup = BeautifulSoup(html, 'html.parser')
        page_links = soup.select('.page-box a, .pagination a, .pagination-button')
        max_page = 1
        for link in page_links:
            href = link.get('href', '')
            m = re.search(r'[?&]page=(\d+)', href)
            if m:
                num = int(m.group(1))
                if num > max_page:
                    max_page = num
        text = soup.get_text()
        m = re.search(r'共\s*(\d+)\s*页', text)
        if m:
            return int(m.group(1))
        m = re.search(r'(\d+)\s*/\s*(\d+)\s*页', text)
        if m:
            return int(m.group(2))
        return max_page if max_page > 1 else 1

    # ---------- 分类入口（保持不变） ----------
    def homeContent(self, filter):
        # 2026-12-16 站点改版分类 (旧 cate_detail.php 已失效跳首页)
        categories = [
            {"type_id": "c1796985329", "type_name": "有声连载"},
            {"type_id": "c1796985340", "type_name": "单章小说"},
            {"type_id": "c1796985367", "type_name": "淫词艳曲"},
            {"type_id": "all", "type_name": "全部作品"},
            {"type_id": "author_list", "type_name": "👤 主播列表"},
            {"type_id": "toplist", "type_name": "🔥 排行榜"},
        ]
        return {"class": categories}

    def homeVideoContent(self):
        return self.categoryContent("toplist", "1", None, {})

    # ---------- 分类列表（保持不变） ----------
    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg) if pg else 1

        if tid == "author_list":
            url = f"{self.host}/author.php?page={pg}"
            html = self._fetch(url)
            if not html:
                return {"list": [], "page": pg, "pagecount": 1, "limit": 0, "total": 0}
            items = self._parse_author_list(html)
            pagecount = self._get_pagecount(html)
            return {
                "list": items,
                "page": pg,
                "pagecount": max(pagecount, pg),
                "limit": len(items) or 20,
                "total": max(pagecount, pg) * (len(items) or 20),
            }

        if tid == "toplist":
            url = f"{self.host}/rank.php"
        elif tid in ("all", "latest"):
            url = f"{self.host}/novels.php?page={pg}"
        elif str(tid).startswith("c") and str(tid)[1:].isdigit():
            url = f"{self.host}/category.php?slug={tid}&page={pg}"
        else:
            url = f"{self.host}/category.php?slug={quote(str(tid))}&page={pg}"

        html = self._fetch(url)
        if not html:
            return {"list": [], "page": pg, "pagecount": 1, "limit": 0, "total": 0}

        books = self._parse_book_list(html)
        if not books:
            books = self._parse_update_list(html)
        if not books:
            # 排行榜等页面兜底: 直接抓 /read/{id}.html 链接
            soup = BeautifulSoup(html, 'html.parser')
            seen_ids = set()
            for a in soup.select('a[href*="/read/"]'):
                m = re.search(r'/read/(\d+)\.html', a.get('href', ''))
                if not m or m.group(1) in seen_ids:
                    continue
                name = self._clean(a.get_text(" "))
                if not name:
                    continue
                seen_ids.add(m.group(1))
                books.append({"vod_id": m.group(1), "vod_name": name[:60], "vod_pic": "", "vod_remarks": ""})

        pagecount = self._get_pagecount(html)
        return {
            "list": books,
            "page": pg,
            "pagecount": max(pagecount, pg),
            "limit": len(books) or 20,
            "total": max(pagecount, pg) * (len(books) or 20),
        }

    # ---------- 详情页（支持主播名跳转） ----------
    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        vid = str(ids[0])

        # 如果是主播名（非数字），获取所有作品
        if vid and not vid.isdigit():
            works = self._fetch_author_works(vid)
            if works:
                play_list = [f"{w['vod_name']}${w['vod_id']}" for w in works]
                play_url = "#".join(play_list)
                return {
                    "list": [{
                        "vod_id": vid,
                        "vod_name": f"主播 {vid} 的作品",
                        "vod_pic": "",
                        "vod_content": "",
                        "vod_play_from": "有声骚麦",
                        "vod_play_url": play_url,
                    }]
                }
            else:
                return {"list": []}

        # 否则按普通音频处理 (2026-12-16 改版 /read/{vid}.html, 集数 /read/{vid}-{epid}.html)
        url = f"{self.host}/read/{vid}.html"
        html = self._fetch(url)
        if not html:
            return {"list": []}

        soup = BeautifulSoup(html, 'html.parser')

        title_tag = soup.select_one('h1') or soup.select_one('.book-name') or soup.select_one('title')
        title = self._clean(title_tag.text) if title_tag else f"音频{vid}"

        audio_url = ""
        audio_item = soup.select_one('.audio-item')
        if audio_item:
            src = audio_item.get('data-src', '')
            if src:
                audio_url = self._abs_url(src)
        if not audio_url:
            audio = soup.find('audio')
            if audio:
                src = audio.get('src')
                if src:
                    audio_url = self._abs_url(src)
                else:
                    source = audio.find('source')
                    if source:
                        src = source.get('src')
                        if src:
                            audio_url = self._abs_url(src)
        if not audio_url:
            m = re.search(r'((?:https?://|/)[^\s"\']+\.(?:mp3|m4a|aac)[^\s"\']*)', html)
            if m:
                audio_url = m.group(1)

        author = ""
        author_tag = soup.select_one('.book-author-link[href*="author_detail"]')
        if author_tag:
            author = self._clean(author_tag.text)

        # 集数列表
        episodes = []
        seen_ep = set()
        for a in soup.select('a.au-ep'):
            m = re.search(r'/read/(\d+)-(\d+)\.html', a.get('href', ''))
            if not m or m.group(2) in seen_ep:
                continue
            seen_ep.add(m.group(2))
            name_tag = a.select_one('.au-ep-name')
            ep_name = self._clean(name_tag.text) if name_tag else f"第{len(episodes)+1}集"
            episodes.append(f"{ep_name}${m.group(1)}-{m.group(2)}")
        if episodes:
            play_url = "#".join(episodes)
        else:
            play_url = f"第1集${audio_url}" if audio_url else ""
        vod = {
            "vod_id": vid,
            "vod_name": f"{title} - {author}" if author else title,
            "vod_pic": "",
            "vod_content": "",
            "vod_play_from": "有声骚麦",
            "vod_play_url": play_url,
        }
        return {"list": [vod]}

    # ---------- 播放器（保持不变） ----------
    def playerContent(self, flag, id, vipFlags=None):
        if '$' in id:
            target = id.split('$', 1)[1]
        else:
            target = id

        if target.isdigit() or re.fullmatch(r'\d+-\d+', target or ''):
            play_page_url = f"{self.host}/read/{target}.html"
            html = self._fetch(play_page_url)
            if html:
                soup = BeautifulSoup(html, 'html.parser')
                audio_url = ""
                audio_item = soup.select_one('.audio-item')
                if audio_item:
                    src = audio_item.get('data-src', '')
                    if src:
                        audio_url = self._abs_url(src)
                if not audio_url:
                    audio = soup.find('audio')
                    if audio:
                        src = audio.get('src')
                        if src:
                            audio_url = self._abs_url(src)
                        else:
                            source = audio.find('source')
                            if source:
                                src = source.get('src')
                                if src:
                                    audio_url = self._abs_url(src)
                if not audio_url:
                    m = re.search(r'((?:https?://|/)[^\s"\']+\.(?:mp3|m4a|aac)[^\s"\']*)', html)
                    if m:
                        audio_url = m.group(1)
                if audio_url:
                    return {
                        "parse": 0,
                        "url": audio_url,
                        "header": {"Referer": self.host + "/", "User-Agent": self.session.headers["User-Agent"]}
                    }
            return {"parse": 0, "url": "", "msg": "未找到音频地址"}

        if not target.startswith('http'):
            target = self._abs_url(target)

        if self.isVideoFormat(target):
            return {
                "parse": 0,
                "url": target,
                "header": {"Referer": self.host + "/", "User-Agent": self.session.headers["User-Agent"]}
            }

        return {"parse": 1, "url": target, "header": {}}

    # ---------- 搜索（保持不变） ----------
    def searchContent(self, key, quick=False, pg="1"):
        pg = int(pg) if pg else 1
        enc_key = quote(key)
        url = f"{self.host}/search.php?q={enc_key}"  # 2026-12-16 改版参数 q
        if pg > 1:
            url += f"&page={pg}"
        html = self._fetch(url)
        if not html:
            return {"list": [], "page": pg, "pagecount": 1, "limit": 0, "total": 0}

        books = self._parse_book_list(html)
        if not books:
            books = self._parse_update_list(html)

        pagecount = self._get_pagecount(html)
        return {
            "list": books,
            "page": pg,
            "pagecount": max(pagecount, pg),
            "limit": len(books) or 20,
            "total": max(pagecount, pg) * (len(books) or 20),
        }

    def localProxy(self, param):
        pass