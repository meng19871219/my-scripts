# -*- coding: utf-8 -*-
"""
================================================================================
 TVBox / CatVod 系 -- Python 源「果果短剧」
================================================================================
 目标站点: https://app.ggduanju.com  (果果短剧)
 API 后端:  https://baidu.com.ifengying.cn/  (DSVod 模板，AES-CBC 加密响应)

 接口清单:
   GET  index.php/dsv1.api/config     -- 全站配置(分类表/筛选项/播放器配置)
   POST index.php/dsv1.vod/show       -- 分类列表 {id, pid, by, page, token, class?, area?, year?, lang?}
   POST index.php/dsv1.vod/search     -- 搜索   {wd, page, token}
   GET  index.php/dsv1.vod/player     -- 详情   {id, token}
   POST index.php/dsv1.vod/rank       -- 排行   {type, page, token}

 响应解密: AES-CBC, key=IV='EFCD8D3D1DAA31F4', padding=PKCS7, base64 密文

 播放地址: vod_play_url 里的链接均为直链 m3u8, parse=0 即可播放

【合规提醒】仅供技术交流与个人学习。请遵守目标站点服务条款与 robots.txt,
 控制请求频率, 不要对服务器造成压力; 不要采集、传播受版权保护的内容。
================================================================================
"""

import os
import re
import sys
import json
import time
import base64

from urllib.parse import quote, urljoin, unquote

# ================================================================================
# 一、可选依赖探测
# ================================================================================
try:
    import requests
    _HAS_REQUESTS = True
except ImportError:
    _HAS_REQUESTS = False

try:
    from pyquery import PyQuery as pq
    _HAS_PYQUERY = True
except ImportError:
    _HAS_PYQUERY = False

try:
    from Crypto.Cipher import AES
    from Crypto.Util.Padding import unpad
    _HAS_CRYPTO = True
except ImportError:
    _HAS_CRYPTO = False


# ================================================================================
# 二、基类导入兼容
# ================================================================================
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.append(_THIS_DIR)
sys.path.append(os.path.join(_THIS_DIR, '..'))

try:
    from base.spider import Spider
    _BASE_INFO = 'base.spider.Spider'
except ImportError:
    try:
        from base.spider import BaseSpider as Spider
        _BASE_INFO = 'base.spider.BaseSpider'
    except ImportError:
        try:
            from spider import Spider
            _BASE_INFO = 'spider.Spider'
        except ImportError:
            class _LocalStubSpider(object):
                def fetch(self, url, headers={}, cookies=""):
                    if not _HAS_REQUESTS:
                        raise RuntimeError('need requests')
                    return requests.get(url, headers=headers, timeout=15, verify=False)
                def post(self, url, data, headers={}, cookies={}):
                    return requests.post(url, data=data, headers=headers, timeout=15, verify=False)
                def postJson(self, url, json, headers={}, cookies={}):
                    return requests.post(url, json=json, headers=headers, timeout=15, verify=False)
                def html(self, content):
                    return content
                def xpText(self, root, expr):
                    return ''
                def regStr(self, src, reg, group=1):
                    m = re.search(reg, src)
                    return m.group(group) if m else ''
                def str2json(self, s):
                    return json.loads(s)
                def cleanText(self, src):
                    return src
                def loadModule(self, name, fileName):
                    return None
                def getDependence(self):
                    return []
            Spider = _LocalStubSpider
            _BASE_INFO = 'LocalStub'


# ================================================================================
# 二点五、纯 Python AES-128-CBC 解密兜底（无 pycryptodome 时用）
# ================================================================================
_SBOX = [
    0x63, 0x7c, 0x77, 0x7b, 0xf2, 0x6b, 0x6f, 0xc5, 0x30, 0x01, 0x67, 0x2b, 0xfe, 0xd7, 0xab, 0x76,
    0xca, 0x82, 0xc9, 0x7d, 0xfa, 0x59, 0x47, 0xf0, 0xad, 0xd4, 0xa2, 0xaf, 0x9c, 0xa4, 0x72, 0xc0,
    0xb7, 0xfd, 0x93, 0x26, 0x36, 0x3f, 0xf7, 0xcc, 0x34, 0xa5, 0xe5, 0xf1, 0x71, 0xd8, 0x31, 0x15,
    0x04, 0xc7, 0x23, 0xc3, 0x18, 0x96, 0x05, 0x9a, 0x07, 0x12, 0x80, 0xe2, 0xeb, 0x27, 0xb2, 0x75,
    0x09, 0x83, 0x2c, 0x1a, 0x1b, 0x6e, 0x5a, 0xa0, 0x52, 0x3b, 0xd6, 0xb3, 0x29, 0xe3, 0x2f, 0x84,
    0x53, 0xd1, 0x00, 0xed, 0x20, 0xfc, 0xb1, 0x5b, 0x6a, 0xcb, 0xbe, 0x39, 0x4a, 0x4c, 0x58, 0xcf,
    0xd0, 0xef, 0xaa, 0xfb, 0x43, 0x4d, 0x33, 0x85, 0x45, 0xf9, 0x02, 0x7f, 0x50, 0x3c, 0x9f, 0xa8,
    0x51, 0xa3, 0x40, 0x8f, 0x92, 0x9d, 0x38, 0xf5, 0xbc, 0xb6, 0xda, 0x21, 0x10, 0xff, 0xf3, 0xd2,
    0xcd, 0x0c, 0x13, 0xec, 0x5f, 0x97, 0x44, 0x17, 0xc4, 0xa7, 0x7e, 0x3d, 0x64, 0x5d, 0x19, 0x73,
    0x60, 0x81, 0x4f, 0xdc, 0x22, 0x2a, 0x90, 0x88, 0x46, 0xee, 0xb8, 0x14, 0xde, 0x5e, 0x0b, 0xdb,
    0xe0, 0x32, 0x3a, 0x0a, 0x49, 0x06, 0x24, 0x5c, 0xc2, 0xd3, 0xac, 0x62, 0x91, 0x95, 0xe4, 0x79,
    0xe7, 0xc8, 0x37, 0x6d, 0x8d, 0xd5, 0x4e, 0xa9, 0x6c, 0x56, 0xf4, 0xea, 0x65, 0x7a, 0xae, 0x08,
    0xba, 0x78, 0x25, 0x2e, 0x1c, 0xa6, 0xb4, 0xc6, 0xe8, 0xdd, 0x74, 0x1f, 0x4b, 0xbd, 0x8b, 0x8a,
    0x70, 0x3e, 0xb5, 0x66, 0x48, 0x03, 0xf6, 0x0e, 0x61, 0x35, 0x57, 0xb9, 0x86, 0xc1, 0x1d, 0x9e,
    0xe1, 0xf8, 0x98, 0x11, 0x69, 0xd9, 0x8e, 0x94, 0x9b, 0x1e, 0x87, 0xe9, 0xce, 0x55, 0x28, 0xdf,
    0x8c, 0xa1, 0x89, 0x0d, 0xbf, 0xe6, 0x42, 0x68, 0x41, 0x99, 0x2d, 0x0f, 0xb0, 0x54, 0xbb, 0x16]
_RCON = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1b, 0x36, 0x6c, 0xd8, 0xab, 0x4d]
_INV_SBOX = [0] * 256
for _i, _v in enumerate(_SBOX):
    _INV_SBOX[_v] = _i


def _xtime(a):
    return ((a << 1) ^ 0x1b) & 0xff if a & 0x80 else (a << 1) & 0xff


def _gmul(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = _xtime(a)
        b >>= 1
    return r


_MUL9 = [_gmul(i, 9) for i in range(256)]
_MUL11 = [_gmul(i, 11) for i in range(256)]
_MUL13 = [_gmul(i, 13) for i in range(256)]
_MUL14 = [_gmul(i, 14) for i in range(256)]


def _expand_key128(key):
    Nk, Nr = 4, 10
    w = [list(key[4 * i:4 * i + 4]) for i in range(Nk)]
    for i in range(Nk, 4 * (Nr + 1)):
        t = list(w[i - 1])
        if i % Nk == 0:
            t = [_SBOX[t[1]] ^ _RCON[i // Nk - 1], _SBOX[t[2]], _SBOX[t[3]], _SBOX[t[0]]]
        w.append([w[i - Nk][j] ^ t[j] for j in range(4)])
    return [bytes(sum(w[4 * r:4 * r + 4], [])) for r in range(Nr + 1)]


def _inv_shift_rows(s):
    out = [0] * 16
    for r in range(4):
        for c in range(4):
            out[4 * c + r] = s[4 * ((c - r) % 4) + r]
    return out


def _inv_mix_columns(s):
    out = [0] * 16
    for c in range(4):
        a0, a1, a2, a3 = s[4 * c:4 * c + 4]
        out[4 * c + 0] = _MUL14[a0] ^ _MUL11[a1] ^ _MUL13[a2] ^ _MUL9[a3]
        out[4 * c + 1] = _MUL9[a0] ^ _MUL14[a1] ^ _MUL11[a2] ^ _MUL13[a3]
        out[4 * c + 2] = _MUL13[a0] ^ _MUL9[a1] ^ _MUL14[a2] ^ _MUL11[a3]
        out[4 * c + 3] = _MUL11[a0] ^ _MUL13[a1] ^ _MUL9[a2] ^ _MUL14[a3]
    return out


def _aes128_decrypt_block(block, rkeys):
    s = [b ^ k for b, k in zip(block, rkeys[10])]
    for rnd in range(9, 0, -1):
        s = [_INV_SBOX[b] for b in s]
        s = _inv_shift_rows(s)
        s = [b ^ k for b, k in zip(s, rkeys[rnd])]
        s = _inv_mix_columns(s)
    s = [_INV_SBOX[b] for b in s]
    s = _inv_shift_rows(s)
    s = [b ^ k for b, k in zip(s, rkeys[0])]
    return bytes(s)


_AES_RKEYS_CACHE = {}


def _aes_cbc_decrypt(b64text, key, iv):
    """base64 文本 → AES-128-CBC 解密 → 明文字节（含 PKCS7 去填充）。
    纯 Python 实现：影匣环境不保证有 pycryptodome，原版无 Crypto 时
    解密恒返回 {}，表现为列表全空。"""
    rkeys = _AES_RKEYS_CACHE.get(key)
    if rkeys is None:
        rkeys = _expand_key128(key)
        _AES_RKEYS_CACHE[key] = rkeys
    if isinstance(b64text, bytes):
        b64text = b64text.decode("ascii", "ignore")
    b64text = "".join(b64text.split())
    try:
        raw = base64.b64decode(b64text)
    except Exception:
        return b""
    if not raw or len(raw) % 16:
        return b""
    out = bytearray()
    prev = iv
    for i in range(0, len(raw), 16):
        blk = raw[i:i + 16]
        dec = _aes128_decrypt_block(blk, rkeys)
        out.extend(bytes(a ^ b for a, b in zip(dec, prev)))
        prev = blk
    if out:
        pad = out[-1]
        if 1 <= pad <= 16 and len(out) >= pad:
            out = out[:-pad]
    return bytes(out)

# ================================================================================
# 三、源主体
# ================================================================================
class Spider(Spider):

    # ============================================================================
    # 配置区
    # ============================================================================
    HOST = 'https://baidu.com.ifengying.cn'   # API 后端地址
    NAME = '果果短剧'                          # 源显示名
    AES_KEY = b'EFCD8D3D1DAA31F4'              # AES-CBC 密钥(同时用作 IV)
    API_PREFIX = '/index.php/dsv1.'            # URL 前缀: {host}{prefix}{action}

    # -- 分类表: 显示名 -> type_id --
    CATES = {
        '短剧': '1',
        '电影': '2',
        '电视剧': '3',
        '动漫': '4',
    }

    # -- 电影子类型 (pid) --
    MOVIE_SUB = {
        '动作片': '6', '喜剧片': '7', '爱情片': '8', '科幻片': '9',
        '恐怖片': '10', '剧情片': '11', '战争片': '12',
    }

    # -- 电视剧子类型 (pid) --
    TV_SUB = {
        '国产剧': '13', '港台剧': '14', '日韩剧': '15', '欧美剧': '16',
    }

    # -- 播放线路代码 -> 显示名 --
    LINE_NAMES = {
        'wwm3u8': '望望线路',
        'modum3u8': '魔都线路',
        '1080zyk': '幼稚线路',
        'bfzym3u8': '暴风线路',
        'ffm3u8': '非凡线路',
        'dyttm3u8': '天堂线路',
        'tym3u8': '天涯线路',
        'ffzy': '非凡资源',
        'lzm3u8': '量子线路',
        'snm3u8': '索尼线路',
        'takm3u8': '天空线路',
    }

    # -- 分类筛选配置 (type_id -> 支持的筛选维度) --
    FILTER_CONFIG = {
        '1': ['class'],
        '2': ['class', 'area', 'year'],
        '3': ['class', 'area', 'year'],
        '4': ['class', 'area', 'year'],
    }

    # -- 各分类的 class 选项 --
    CLASS_OPTIONS = {
        '1': ['重生民国', '穿越年代', '现代言情', '反转爽文', '女恋总裁', '闪婚离婚', '都市脑洞', '古装仙侠'],
        '2': ['爱情', '喜剧', '动作', '剧情', '科幻', '战争', '奇幻', '音乐', '西部', '历史',
              '恐怖', '动画', '传记', '悬疑', '歌舞', '犯罪', '武侠', '惊悚', '冒险', '灾难', '家庭'],
        '3': ['古装', '战争', '喜剧', '家庭', '犯罪', '动作', '奇幻', '剧情', '历史', '商战'],
        '4': ['科幻', '热血', '推理', '搞笑', '冒险', '动作', '少女', '益智'],
    }

    # -- 地区选项 --
    AREA_OPTIONS = ['大陆', '香港', '台湾', '日本', '韩国', '美国', '泰国', '新加坡', '其他']

    # -- 年份选项 --
    YEAR_OPTIONS = ['2026', '2025', '2024', '2023', '2022', '2021', '2020',
                    '2019', '2018', '2017', '2016', '2015', '2014', '2013',
                    '2012', '2011', '2010']

    # -- 网络参数 --
    # 2026-12-16：API 域 baidu.com.ifengying.cn 对境外 IP 不通
    # （app.ggduanju.com JS 仍指向它、key 未变，国内 IP 应正常）；
    # 原 15s×3 次重试表现为长时间超时，收紧为 10s×2。
    TIMEOUT = (5, 10)  # (connect, read)
    RETRY = 1
    SLEEP_BASE = 0.5
    ENCODING = 'utf-8'

    # ============================================================================
    # 四、生命周期方法
    # ============================================================================
    def init(self, extend=""):
        self.host = extend if (extend and extend.startswith('http')) else self.HOST
        self.host = self.host.rstrip('/')

        self.headers = {
            'User-Agent': ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                           '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'),
            'Referer': 'https://app.ggduanju.com/',
            'Accept': 'application/json, text/plain, */*',
            'Accept-Language': 'zh-CN,zh;q=0.9',
            'Origin': 'https://app.ggduanju.com',
        }

        self.session = None
        if _HAS_REQUESTS:
            self.session = requests.Session()
            self.session.headers.update(self.headers)

        self._dbg('init done: base=%s | requests=%s | crypto=%s'
                  % (_BASE_INFO, _HAS_REQUESTS, _HAS_CRYPTO))

    def getName(self):
        return self.NAME

    def getDependence(self):
        return []

    def destroy(self):
        pass

    # ============================================================================
    # 五、工具方法
    # ============================================================================
    def _dbg(self, *msg):
        print('[%s] %s' % (self.NAME, ' '.join(str(m) for m in msg)))

    def _aes_decrypt(self, text):
        """AES-CBC 解密 base64 密文, 返回 JSON dict"""
        if not text:
            return {}
        try:
            if _HAS_CRYPTO:
                raw = base64.b64decode(text)
                cipher = AES.new(self.AES_KEY, AES.MODE_CBC, self.AES_KEY)
                dec = unpad(cipher.decrypt(raw), AES.block_size)
            else:
                dec = _aes_cbc_decrypt(text, self.AES_KEY, self.AES_KEY)
            return json.loads(dec.decode('utf-8'))
        except Exception as e:
            self._dbg('AES decrypt fail:', e)
            return {}

    def _api_url(self, action):
        """构造 API URL"""
        return self.host + self.API_PREFIX + action

    def _api_get(self, action, params=None):
        """GET 请求 API, 返回解密后的 dict"""
        url = self._api_url(action)
        if params:
            qs = '&'.join('%s=%s' % (k, quote(str(v), safe='')) for k, v in params.items() if v is not None)
            if qs:
                url += '?' + qs

        for i in range(self.RETRY + 1):
            try:
                if _HAS_REQUESTS and self.session is not None:
                    r = self.session.get(url, timeout=self.TIMEOUT, verify=False)
                    if r.status_code == 200:
                        return self._aes_decrypt(r.text)
                    self._dbg('GET %d: %s' % (r.status_code, url))
                else:
                    resp = self.fetch(url, headers=self.headers)
                    if resp:
                        return self._aes_decrypt(resp.text)
            except Exception as e:
                self._dbg('GET fail(%d/%d) %s -> %s' % (i, self.RETRY, url, e))
                if 'ConnectTimeout' in type(e).__name__ or \
                        'ConnectTimeout' in str(e):
                    break
            time.sleep(self.SLEEP_BASE * (i + 1))
        return {}

    def _api_post(self, action, data=None):
        """POST 请求 API, 返回解密后的 dict"""
        url = self._api_url(action)
        post_data = data or {}

        for i in range(self.RETRY + 1):
            try:
                if _HAS_REQUESTS and self.session is not None:
                    r = self.session.post(url, data=post_data, timeout=self.TIMEOUT, verify=False)
                    if r.status_code == 200:
                        return self._aes_decrypt(r.text)
                    self._dbg('POST %d: %s' % (r.status_code, url))
                else:
                    resp = self.post(url, post_data, headers=self.headers)
                    if resp:
                        return self._aes_decrypt(resp.text)
            except Exception as e:
                self._dbg('POST fail(%d/%d) %s -> %s' % (i, self.RETRY, url, e))
                if 'ConnectTimeout' in type(e).__name__ or \
                        'ConnectTimeout' in str(e):
                    break
            time.sleep(self.SLEEP_BASE * (i + 1))
        return {}

    def fixUrl(self, u):
        """相对路径补全"""
        if not u:
            return ''
        u = u.strip()
        if u.startswith('http://') or u.startswith('https://'):
            return u
        if u.startswith('//'):
            return 'https:' + u
        if u.startswith('/'):
            return self.host + u
        return urljoin(self.host + '/', u)

    def cleanText(self, src):
        """清洗文本: 去 HTML 标签、HTML 实体、压空白"""
        if not src:
            return ''
        src = str(src)
        # HTML 实体转换
        entities = {
            '&ldquo;': '"', '&rdquo;': '"', '&lsquo;': "'", '&rsquo;': "'",
            '&hellip;': '...', '&amp;': '&', '&nbsp;': ' ',
            '&lt;': '<', '&gt;': '>', '&quot;': '"',
        }
        for k, v in entities.items():
            src = src.replace(k, v)
        # 去标签
        src = re.sub(r'<[^>]+>', '', src)
        return re.sub(r'\s+', ' ', src).strip()

    def _map_line_name(self, code):
        """线路代码 -> 显示名"""
        return self.LINE_NAMES.get(code, code)

    # ============================================================================
    # 六、homeContent: 分类条与筛选器
    # ============================================================================
    def homeContent(self, filter):
        result = {'class': [], 'filters': {}}

        # -- 主分类 --
        for name, tid in self.CATES.items():
            result['class'].append({'type_id': str(tid), 'type_name': name})

        # -- 子分类 (作为独立分类入口) --
        for name, pid in self.MOVIE_SUB.items():
            result['class'].append({'type_id': '2_%s' % pid, 'type_name': name})
        for name, pid in self.TV_SUB.items():
            result['class'].append({'type_id': '3_%s' % pid, 'type_name': name})

        # -- 筛选器: 只为主分类 1-4 生成 --
        for tid, dims in self.FILTER_CONFIG.items():
            filters = []

            # 子分类 (pid) - 仅电影和电视剧
            if tid == '2':
                sub_values = [{'n': '全部', 'v': ''}]
                for sn, sp in self.MOVIE_SUB.items():
                    sub_values.append({'n': sn, 'v': sp})
                filters.append({'key': 'pid', 'name': '类型', 'value': sub_values})
            elif tid == '3':
                sub_values = [{'n': '全部', 'v': ''}]
                for sn, sp in self.TV_SUB.items():
                    sub_values.append({'n': sn, 'v': sp})
                filters.append({'key': 'pid', 'name': '类型', 'value': sub_values})

            # class (分类)
            if 'class' in dims:
                vals = [{'n': '全部', 'v': ''}]
                for c in self.CLASS_OPTIONS.get(tid, []):
                    vals.append({'n': c, 'v': c})
                filters.append({'key': 'class', 'name': '类型', 'value': vals})

            # area (地区)
            if 'area' in dims:
                vals = [{'n': '全部', 'v': ''}]
                for a in self.AREA_OPTIONS:
                    vals.append({'n': a, 'v': a})
                filters.append({'key': 'area', 'name': '地区', 'value': vals})

            # year (年份)
            if 'year' in dims:
                vals = [{'n': '全部', 'v': ''}]
                for y in self.YEAR_OPTIONS:
                    vals.append({'n': y, 'v': y})
                filters.append({'key': 'year', 'name': '年份', 'value': vals})

            # by (排序)
            filters.append({
                'key': 'by', 'name': '排序', 'value': [
                    {'n': '最新', 'v': 'time'},
                    {'n': '最热', 'v': 'hits'},
                ]
            })

            result['filters'][tid] = filters

        return result

    def homeVideoContent(self):
        """首页推荐: 取短剧分类第一页"""
        return self.categoryContent('1', '1', {}, {})

    # ============================================================================
    # 七、categoryContent: 分类列表页
    # ============================================================================
    def categoryContent(self, tid, pg, filter, extend):
        result = {'list': [], 'page': 1, 'pagecount': 1, 'limit': 20, 'total': 0}
        page = int(pg) if pg else 1
        result['page'] = page

        try:
            # 解析 tid: "1" 或 "2_6" (父_子)
            tid = str(tid)
            if '_' in tid:
                parts = tid.split('_', 1)
                type_id = parts[0]
                pid = parts[1]
            else:
                type_id = tid
                pid = (extend or {}).get('pid', '')

            # 构造 POST 参数
            data = {
                'id': type_id,
                'pid': pid or '',
                'by': (extend or {}).get('by', ''),
                'page': page,
                'token': '',
            }

            # 筛选参数
            for k in ('class', 'area', 'year', 'lang'):
                v = (extend or {}).get(k, '')
                if v:
                    data[k] = v

            resp = self._api_post('vod/show', data)
            if not resp or resp.get('code') != 0:
                self._dbg('vod/show error: code=%s msg=%s' % (resp.get('code', '?'), resp.get('msg', '')))
                return result

            videos = []
            for item in resp.get('list', []):
                videos.append({
                    'vod_id': str(item.get('vod_id', '')),
                    'vod_name': self.cleanText(item.get('vod_name', '')),
                    'vod_pic': item.get('vod_pic', '') or item.get('vod_pic_thumb', ''),
                    'vod_remarks': self.cleanText(item.get('vod_remarks', '')),
                })

            result['list'] = videos
            result['pagecount'] = int(resp.get('pagecount', 1) or 1)
            result['limit'] = int(resp.get('limit', len(videos)) or len(videos))
            result['total'] = int(resp.get('total', len(videos)) or len(videos))

        except Exception as e:
            self._dbg('categoryContent error:', e)

        return result

    # ============================================================================
    # 八、detailContent: 详情页与播放线路
    # ============================================================================
    def detailContent(self, ids):
        result = {'list': []}
        if not ids:
            return result
        vid = str(ids[0])

        vod = {
            'vod_id': vid,
            'vod_name': '',
            'vod_pic': '',
            'vod_content': '',
            'vod_remarks': '',
            'vod_year': '',
            'vod_area': '',
            'vod_actor': '',
            'vod_director': '',
            'type_name': '',
            'vod_play_from': '',
            'vod_play_url': '',
        }

        try:
            resp = self._api_get('vod/player', {'id': vid, 'token': ''})
            if not resp or resp.get('code') != 0:
                self._dbg('vod/player error: code=%s' % resp.get('code', '?'))
                return result

            info = resp.get('info', {})
            if not info:
                return result

            vod['vod_name'] = self.cleanText(info.get('vod_name', ''))
            vod['vod_pic'] = info.get('vod_pic', '') or info.get('vod_pic_thumb', '')
            vod['vod_content'] = self.cleanText(info.get('vod_content', ''))
            vod['vod_remarks'] = self.cleanText(info.get('vod_remarks', ''))
            vod['vod_year'] = self.cleanText(info.get('vod_year', ''))
            vod['vod_area'] = self.cleanText(info.get('vod_area', ''))
            vod['vod_actor'] = self.cleanText(info.get('vod_actor', ''))
            vod['vod_director'] = self.cleanText(info.get('vod_director', ''))
            vod['type_name'] = self.cleanText(info.get('type_name', ''))

            # -- 播放线路 --
            play_from_raw = info.get('vod_play_from', '')
            play_url_raw = info.get('vod_play_url', '')

            if play_from_raw and play_url_raw:
                # 拆线路
                from_list = play_from_raw.split('$$$')
                url_list = play_url_raw.split('$$$')

                # 线路代码 -> 显示名
                display_names = [self._map_line_name(code) for code in from_list]

                # 如果线路数与集数组数不一致, 用原始值兜底
                if len(display_names) != len(url_list):
                    self._dbg('line count mismatch: from=%d url=%d' % (len(from_list), len(url_list)))
                    # 对齐: 缺少的部分用默认值
                    while len(display_names) < len(url_list):
                        display_names.append('线路%d' % (len(display_names) + 1))
                    url_list = url_list[:len(display_names)]

                vod['vod_play_from'] = '$$$'.join(display_names)
                vod['vod_play_url'] = '$$$'.join(url_list)
            else:
                # 兜底
                vod['vod_play_from'] = '默认'
                vod['vod_play_url'] = '播放$' + vid

            # 自检
            n_from = len(vod['vod_play_from'].split('$$$'))
            n_url = len(vod['vod_play_url'].split('$$$'))
            self._dbg('detail OK: lines=%d episodes_groups=%d' % (n_from, n_url))

            result['list'].append(vod)
        except Exception as e:
            self._dbg('detailContent error:', e)

        return result

    # ============================================================================
    # 九、playerContent: 拿到能播的真实地址
    # ============================================================================
    def playerContent(self, flag, id, vipFlags=''):
        if not id:
            return {'parse': 0, 'url': '', 'header': {}}

        play_url = id if str(id).startswith('http') else self.fixUrl(id)
        header = {
            'User-Agent': self.headers['User-Agent'],
            'Referer': self.host + '/',
        }

        # m3u8 / mp4 直链 -> parse=0
        if re.search(r'\.(m3u8|mp4)(\?|$)', play_url, re.I):
            return {'parse': 0, 'url': play_url, 'jx': 0, 'header': header}

        # 非 m3u8/mp4 链接, 尝试从播放页提取
        try:
            if _HAS_REQUESTS and self.session is not None:
                r = self.session.get(play_url, timeout=self.TIMEOUT, verify=False)
                if r and r.status_code == 200:
                    html = r.text
                    # 正则抠 m3u8
                    for pat in [
                        r'\burl\s*[:=]\s*["\']([^"\']+\.m3u8[^"\']*)["\']',
                        r'\bsrc\s*[:=]\s*["\']([^"\']+\.m3u8[^"\']*)["\']',
                        r'"(https?://[^"]+\.m3u8[^"]*)"',
                    ]:
                        m = re.search(pat, html, re.DOTALL)
                        if m:
                            return {'parse': 0, 'url': m.group(1), 'jx': 0, 'header': header}
        except Exception as e:
            self._dbg('playerContent extract error:', e)

        # 交给壳解析
        self._dbg('no direct link, parse=1:', play_url)
        return {'parse': 1, 'url': play_url, 'jx': 0, 'header': header}

    # ============================================================================
    # 十、searchContent: 搜索
    # ============================================================================
    def searchContent(self, key, quick='', pg=1):
        page = int(pg) if pg else 1
        result = {'list': [], 'page': page, 'pagecount': 1, 'limit': 20, 'total': 0}
        if not key:
            return result

        try:
            resp = self._api_post('vod/search', {
                'wd': key,
                'page': page,
                'token': '',
            })
            if not resp or resp.get('code') != 0:
                self._dbg('vod/search error: code=%s msg=%s' % (resp.get('code', '?'), resp.get('msg', '')))
                return result

            videos = []
            for item in resp.get('list', []):
                videos.append({
                    'vod_id': str(item.get('vod_id', '')),
                    'vod_name': self.cleanText(item.get('vod_name', '')),
                    'vod_pic': item.get('vod_pic', '') or item.get('vod_pic_thumb', ''),
                    'vod_remarks': self.cleanText(item.get('vod_remarks', '')),
                })

            result['list'] = videos
            result['pagecount'] = int(resp.get('pagecount', 1) or 1)
            result['limit'] = int(resp.get('limit', len(videos)) or len(videos))
            result['total'] = int(resp.get('total', len(videos)) or len(videos))
        except Exception as e:
            self._dbg('searchContent error:', e)

        return result

    def searchContentPage(self, key, quick='', page='1'):
        return self.searchContent(key, quick, int(page) if page else 1)

    # ============================================================================
    # 十一、可选方法
    # ============================================================================
    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False


# ================================================================================
# 本地自检
# ================================================================================
if __name__ == '__main__':
    print('=' * 60)
    print('果果短剧 TVBox Python 源 - 本地自检')
    print('=' * 60)
    print('base      :', _BASE_INFO)
    print('requests  :', _HAS_REQUESTS)
    print('crypto    :', _HAS_CRYPTO)
    print('-')

    s = Spider()
    s.init('')

    # 方法签名自检
    required = ['init', 'getName', 'homeContent', 'categoryContent',
                'detailContent', 'playerContent', 'searchContent']
    for m in required:
        print('method %-18s %s' % (m, 'OK' if hasattr(s, m) else 'MISSING!'))

    print('-')
    print('categories:', list(s.CATES.keys()))
    print('line names:', s.LINE_NAMES)

    # 分隔符自检
    print('-')
    play_from = '望望线路$$$魔都线路'
    play_url = '01$https://a/1.m3u8#02$https://a/2.m3u8$$$01$https://b/1.m3u8#02$https://b/2.m3u8'
    print('vod_play_from:', play_from)
    print('vod_play_url :', play_url)

    # 实际 API 测试
    if _HAS_REQUESTS and _HAS_CRYPTO:
        print('-')
        print('=== Testing vod/search ===')
        r = s.searchContent('总裁', '', 1)
        print('search total:', r.get('total'), 'list:', len(r.get('list', [])))
        if r['list']:
            print('first:', r['list'][0])

        print('-')
        print('=== Testing categoryContent (短剧) ===')
        r2 = s.categoryContent('1', '1', {}, {})
        print('cat total:', r2.get('total'), 'list:', len(r2.get('list', [])))
        if r2['list']:
            print('first:', r2['list'][0])

        print('-')
        print('=== Testing detailContent ===')
        if r2['list']:
            vid = r2['list'][0]['vod_id']
            r3 = s.detailContent([vid])
            if r3['list']:
                v = r3['list'][0]
                print('name:', v.get('vod_name'))
                pf = v.get('vod_play_from', '')
                pu = v.get('vod_play_url', '')
                print('play_from:', pf[:100])
                print('play_url:', pu[:200])
                lines = pf.split('$$$')
                urls = pu.split('$$$')
                print('line count:', len(lines), 'url groups:', len(urls))
    else:
        print('Skip API test (need requests + pycryptodome)')

    print('=' * 60)
