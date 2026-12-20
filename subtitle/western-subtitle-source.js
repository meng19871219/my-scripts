// Yingxia 字幕源 v5（欧美成人片专用）：AVSubtitles + 迅雷字幕库 + SubtitleCat，只留中英 srt、中文优先、条目名 [平台] 语言 大小 [时长]
// 安装：Yingxia 设置 › 字幕来源 › 添加来源，填托管此文件的 URL（需 https 直链）。
// 播放欧美片（如 Marc Dorcel 的 Luxure: Uninhibited Wives）时在字幕菜单选「在线搜索」，
// 脚本按完整英文片名四源并发查，中文优先、英文兜底。番号片请用另一个番号字幕源。
// 规范：Docs/subtitles.md（manifest schema 1，QuickJS sandbox，$http 只达 domains 白名单）。
// 说明：只接成人字幕站。2026-12-10 实测 SubtitleTrans 有 Marc Dorcel 条目（中/英/日，付费定制为主）
// 但 VM 与新加坡 IP 均被 Cloudflare 挑战、搜索接口无法验证，未纳入；通用站（OpenSubtitles/SubDL/
// Podnapisi/YIFY 等）按 Wilson 要求不加。
const UA = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1';

function cleanTitle(hint) {
let t = String(hint.title || hint.fileName || '');
t = t.replace(/\.(mkv|mp4|avi|mov|ts|m4v)$/i, '');
t = t.replace(/[\[)）]*[\]】)）]/g, ' '); // 去掉 [中文字幕] (2026) 等括号内容
t = t.replace(/\b(19|20)\d{2}\b/g, ' '); // 去掉年份
t = t.replace(/marc\s*dorcel/i, ' '); // 厂牌名不参与搜索
t = t.replace(/\b(1080p|720p|480p|2160p|4k|hevc|x26[45]|web-?dl|bluray|full\s*hd|hd)\b/gi, ' ');
t = t.replace(/[._]+/g, ' ').replace(/\s+/g, ' ').trim();
return t;
}
function wordsOf(s) {
return String(s || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '')
.split(/[^a-z0-9]+/).filter(w => w.length > 1 &&!/^(the|a|an|of|and|to|in|on|my|xxx)$/.test(w))
.map(w => /^(wives|wifes)$/.test(w)? 'wife': w.length > 4 && w.endsWith('s')? w.slice(0, -1): w);
}
// 副标题词（冒号后）权重翻倍：同系列片只差副标题，Unleashed/Nights 这种区分词必须压过系列名
function titleInfo(title) {
const sub = title.includes(':')? title.split(':').slice(1).join(':'): '';
return { words: wordsOf(title), subWords: new Set(wordsOf(sub))};
}
// 相关性：片名词在候选名里命中比例。欧美字幕站模糊搜索噪声大（如搜 Luxure 出一堆同名老片），
// 命中太低的直接丢，宁缺毋滥；标题里带真实片名，用户能自己判断是不是同一部。
function relevance(info, candName) {
if (!info.words.length) return 0;
const cand = new Set(wordsOf(candName));
let hit = 0, total = 0;
for (const w of info.words) {
const weight = info.subWords.has(w)? 2: 1;
total += weight;
if (cand.has(w)) hit += weight;
}
return hit / total;
}
// 精确匹配（宁缺毋滥）：片名每个词都必须在候选名里命中（副标题区分词自然包含），
// 且候选名不能带片名里没有的数字（续集/卷号/集号，如 Thr3e 11 对 Thr3e 12 直接丢；
// 年份和分辨率数字除外）。同系列其他部、别名、词形相近全部滤掉。
function numbersOf(s) {
// 只认独立数字（Thr3e 里的 3 不算，THR3E 3 的 3 算续集号）
const found = [...String(s || '').matchAll(/(?:^|[^a-zA-Z0-9])(\d+)(?![a-zA-Z0-9])/g)].map(m => m[1]);
return new Set(found.filter(n => !/^(19|20)\d{2}$/.test(n) && !/^(480|720|1080|2160)$/.test(n)));
}
function isExact(info, candName, title) {
if (!info.words.length) return false;
const cand = new Set(wordsOf(candName));
if (!info.words.every(word => cand.has(word))) return false;
const titleNums = numbersOf(title);
const candNums = numbersOf(candName);
// 数字集合必须完全相等：搜 Thr3e 不出 THR3E 3，搜 Thr3e 2 不出第一部
if (candNums.size !== titleNums.size) return false;
for (const n of candNums) if (!titleNums.has(n)) return false;
return true;
}
function langRank(lang) {
return lang === 'zh-Hans'? 0: lang === 'zh-Hant'? 1: lang === 'en'? 2: 9;
}
// app 按设备语言打分重排，英文也算“你的语言”；中文带 downloads 加权保证排英文前面
function zhBoost(language) {
return language === 'zh-Hans'? 100000: language === 'zh-Hant'? 10000: undefined;
}

// ---- v5: 只留中英 srt + 精确匹配 + 大小/时长 + 缓存 ----
const searchCache = new Map();
const durCache = new Map();
function cacheGet(k) { const v = searchCache.get(k); return v && Date.now() - v.at < 600000 ? JSON.parse(JSON.stringify(v.res)) : null; }
function cachePut(k, res) { searchCache.set(k, { at: Date.now(), res: JSON.parse(JSON.stringify(res)) }); }
function parseDurSec(text) {
    let max = 0, m;
    const re = /(?:(\d{1,2}):)?(\d{2}):(\d{2})[,.]\d+\s*-->\s*(?:(\d{1,2}):)?(\d{2}):(\d{2})[,.]\d+/g;
    while ((m = re.exec(text))) { const s = (+(m[4] || 0)) * 3600 + (+m[5]) * 60 + (+m[6]); if (s > max) max = s; }
    if (!max) {
        const re2 = /Dialogue:[^,]*,[^,]*,(\d+):(\d{2}):(\d{2})\.\d{2}/g;
        while ((m = re2.exec(text))) { const s = (+m[1]) * 3600 + (+m[2]) * 60 + (+m[3]); if (s > max) max = s; }
    }
    return max;
}
function fmtDur(sec) {
    const h = Math.floor(sec / 3600), m = Math.floor(sec % 3600 / 60), s = sec % 60;
    return h ? `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}` : `${m}:${String(s).padStart(2, '0')}`;
}
function metaDurMs(ms) { const s = Math.round((+ms || 0) / 1000); return s >= 5 && s <= 43200 ? s : 0; }
function anomaly(c) { return c.durSec && (c.durSec < 900 || c.durSec > 21600) ? 1 : 0; }
// v5: 只留 srt。下载内容验格式：必须有 --> 时间轴，且不是 ASS([Events])/VTT(WEBVTT)
function isSrtText(text) {
    const t = String(text || '');
    return t.includes('-->') && !t.includes('[Events]') && !/^\uFEFF?WEBVTT/.test(t);
}
function fmtSize(bytes) {
    if (!bytes) return '';
    return bytes < 1024 ? bytes + 'B' : Math.round(bytes / 1024) + 'KB';
}
// 条目名极简：[平台] 语言 大小 [时长]，机翻只加二字，不堆标记
function entryTitle(c) {
    const lang = c.language === 'zh-Hans' ? '简体' : c.language === 'zh-Hant' ? '繁體' : 'English';
    const parts = [`[${c.srcLabel || '字幕'}]`, lang];
    if (c.mt) parts.push('机翻');
    if (c.sizeBytes) parts.push(fmtSize(c.sizeBytes));
    if (c.durSec) parts.push(`[${fmtDur(c.durSec)}]`);
    return parts.join(' ');
}
// 下载字幕取大小+时长+验 srt：latin1 文本长度即字节数。失败返回 null（不误杀，保留候选）
async function metaFromUrl(url, headers) {
    if (!url) return null;
    if (durCache.has(url)) return durCache.get(url);
    let meta = null;
    try {
        const r = await $http.get(url, { headers: { 'User-Agent': UA, ...(headers || {}) }, encoding: 'iso-8859-1', timeout: 3000 });
        if (r.ok) {
            const text = decodeSubText(latin1Bytes(r.text));
            meta = { sizeBytes: r.text.length, durSec: parseDurSec(text), isSrt: isSrtText(text) };
        }
    } catch {}
    durCache.set(url, meta);
    return meta;
}
// 大小/时长补全：最终候选全取，4 并发，整体 4 秒封顶；验出非 srt 的标记待滤
async function enrichMeta(cands, fetchOne) {
    const todo = cands.filter(c => !c.sizeBytes || !c.durSec);
    let i = 0;
    const worker = async () => {
        while (i < todo.length) {
            const c = todo[i++];
            try {
                const meta = await fetchOne(c);
                if (meta) {
                    if (meta.sizeBytes) c.sizeBytes = meta.sizeBytes;
                    if (meta.durSec) c.durSec = meta.durSec;
                    if (meta.isSrt === false) c.notSrt = 1;
                }
            } catch {}
        }
    };
    await Promise.race([Promise.all([worker(), worker(), worker(), worker()]), new Promise(d => setTimeout(d, 4000))]);
}
// 同语言+同时长+同大小视为同一字幕重复，只留排序靠前的一条
// 时长共识：同片字幕时长应接近中位数，偏离大的多半是续集/错配，排序降权
function durDeviation(cands) {
    const ds = cands.filter(c => c.durSec >= 900 && c.durSec <= 21600).map(c => c.durSec).sort((a, b) => a - b);
    if (ds.length < 3) return () => 0;
    const med = ds[Math.floor(ds.length / 2)];
    return c => c.durSec ? Math.abs(c.durSec - med) : 99999;
}
function dedupeCands(cands) {
    const seen = new Set();
    return cands.filter(c => {
        if (!c.durSec || !c.sizeBytes) return true;
        const k = c.language + '|' + c.durSec + '|' + Math.round(c.sizeBytes / 1024);
        return !seen.has(k) && seen.add(k);
    });
}
async function mapLimit(items, limit, fn) {
    const out = new Array(items.length); let i = 0;
    const worker = async () => { while (i < items.length) { const n = i++; out[n] = await fn(items[n]); } };
    await Promise.all(Array.from({ length: Math.min(limit, items.length) }, worker));
    return out;
}

// 语言判定：只认简/繁/英，其余（含判不出）一律不要
function langFromLangs(langs, name) {
    const s = String(langs || '');
    if (/简/.test(s)) return 'zh-Hans';
    if (/繁/.test(s)) return 'zh-Hant';
    if (/英/.test(s) && !/简|繁/.test(s)) return 'en';
    if (/日|韩|泰|印尼|阿拉伯|法|德|西|俄|越|马来/.test(s)) return '';
    const n = String(name || '');
    if (/简体|简中|chs|zh[-_.]?(cn|hans)|\.zh\b|中字/i.test(n)) return 'zh-Hans';
    if (/繁体|繁中|cht|big5|zh[-_.]?(tw|hant)/i.test(n)) return 'zh-Hant';
    if (/english|[-_.]eng?\b/i.test(n)) return 'en';
    return '';
}

function absSubcat(u) { return u.startsWith('http')? u: 'https://www.subtitlecat.com' + (u.startsWith('/')? u: '/' + u); }
async function fetchAvsubText(path) {
const detail = await $http.get('https://www.avsubtitles.com' + path, { headers: { 'User-Agent': UA}, timeout: 3000});
if (!detail.ok) throw SubtitleError.from(detail, 'AVSubtitles');
const subid = detail.text.match(/name="subid" value="(\d+)"/)?.[1];
const revid = detail.text.match(/name="revid" value="(\d+)"/)?.[1];
if (!subid ||!revid) throw new SubtitleError('downloadFailed', 'AVSubtitles 找不到下载参数');
const dlPage = `https://www.avsubtitles.com/download_page.php?subid=${subid}&revid=${revid}`;
await $http.get(dlPage, { headers: { 'User-Agent': UA}, timeout: 3000});
const zip = await $http.get(`https://www.avsubtitles.com/download_sub.php?subid=${subid}&revid=${revid}`,
{ headers: { 'User-Agent': UA, Referer: dlPage}, encoding: 'iso-8859-1', timeout: 3000});
if (!zip.ok) throw SubtitleError.from(zip, 'AVSubtitles');
return unzipSubtitle(latin1Bytes(zip.text));
}
async function fetchMetaWest(c) {
const t = JSON.parse(c.token || '{}');
if (t.src === 'xunlei') return metaFromUrl(t.url);
if (t.src === 'subcat' && t.links && t.links[0]) return metaFromUrl(encodeURI(absSubcat(t.links[0])));
if (t.src === 'avsub') {
try {
const sub = await fetchAvsubText(t.path);
return { sizeBytes: sub.size || 0, durSec: parseDurSec(sub.text), isSrt: isSrtText(sub.text) };
} catch { return { isSrt: false }; }
}
return null;
}
function unescapeHtml(s) {
return String(s || '').replace(/&amp;/g, '&').replace(/&quot;/g, '"').replace(/&#39;|&apos;/g, "'")
.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&nbsp;/g, ' ');
}
async function safe(fn) { try { return await fn();} catch { return [];}}
function within(promise, ms) {
return Promise.race([promise, new Promise(done => setTimeout(() => done([]), ms))]);
}

// AVSubtitles：欧美片中字主力。整名搜噪声大，改搜冒号前系列名/首词，再按标题相关性筛，
// 进影片页取 zh/en 字幕行。下载 zip 免登录（resolve 时建会话自己解压）。
async function searchAvsub(title, info) {
const series = title.split(':')[0].trim();
const query = series.length >= 3? series: title;
const r = await $http.get('https://www.avsubtitles.com/search_results.php', { query: { search: query}, headers: { 'User-Agent': UA}});
if (!r.ok) return [];
const movies = [];
const seen = new Set();
const link = /<a[^>]+href="(\/movie\d+\/[^"#]+)"[^>]*>([^<]{2,220})<\/a>/g;
let m;
while ((m = link.exec(r.text))) {
const name = unescapeHtml(m[2]).trim();
if (seen.has(m[1]) || /^(details|reviews)$/i.test(name)) continue;
seen.add(m[1]);
const rel = relevance(info, name);
if (isExact(info, name, title)) movies.push({ path: m[1], name, rel, exact: true});
}
movies.sort((a, b) => b.rel - a.rel);
const out = [];
for (const movie of movies.slice(0, 3)) {
const page = await $http.get('https://www.avsubtitles.com' + movie.path, { headers: { 'User-Agent': UA}});
if (!page.ok) continue;
const row = /href="(\/movie\d+\/[^"]*\/subtitles\/(zh|en)\/(\d+))"/g;
let mm;
const perLang = {};
while ((mm = row.exec(page.text))) {
const language = mm[2] === 'zh'? 'zh-Hans': mm[2];
perLang[language] = (perLang[language] || 0) + 1;
if (perLang[language] > 1) continue; // 每片每语言只留 1 条，免得同片重复刷屏
out.push({
id: 'avsub:' + mm[3], rel: movie.rel, exact: movie.exact,
srcLabel: 'AVSubtitles',
language, format: 'srt', downloads: zhBoost(language),
token: JSON.stringify({ src: 'avsub', path: mm[1]}),
});
}
}
return out;
}

// 迅雷字幕库：按英文片名查，文件名相关性过滤（它模糊匹配会返回同系列其他部，标题里带真实文件名）
async function searchXunlei(title, info) {
const r = await $http.get('https://api-shoulei-ssl.xunlei.com/oracle/subtitle',
{ query: { name: title}, headers: { 'User-Agent': UA}, timeout: 6000});
if (!r.ok) return [];
const data = r.json()?.data || [];
const seen = new Set();
return data
.filter(x => x.url && String(x.ext || '').toLowerCase() === 'srt' && isExact(info, x.name, title))
.map(x => ({ x, language: langFromLangs((x.languages || []).join('/'), x.name), durSec: metaDurMs(x.duration)}))
.filter(o => o.language)
.filter(o => { const k = (o.x.name || '').toLowerCase() + '|' + o.language + '|' + o.durSec; return !seen.has(k) && seen.add(k);})
.sort((a, b) => langRank(a.language) - langRank(b.language) || anomaly(a) - anomaly(b))
.slice(0, 4)
.map(o => ({
id: 'xunlei:' + (o.x.gcid || o.x.url), rel: relevance(info, o.x.name), exact: true,
srcLabel: '迅雷',
language: o.language, format: 'srt', downloads: zhBoost(o.language), durSec: o.durSec,
token: JSON.stringify({ src: 'xunlei', url: o.x.url, name: o.x.name || 'subtitle.srt'}),
}));
}

// SubtitleCat：按片名搜。注意部分条目详情页还在但 srt 文件已失效（全 404），
// 也有条目详情页根本没有 srt 链接；搜索阶段就进详情页验链接、按实际可用语言标注，
// 无可用链接的条目直接丢，不把死候选丢给用户点。resolve 自己下载验证返回文本。
function subcatLinkRank(u) {
return /-zh-CN\.srt$/i.test(u)? 0: /-zh-TW\.srt$/i.test(u)? 1: /-en\.srt$/i.test(u)? 2: 9;
}
function subcatLinks(html) {
const links = [...String(html || '').matchAll(/href="([^"]+\.srt)"/g)].map(x => unescapeHtml(x[1]));
return [...new Set(links)].filter(u => subcatLinkRank(u) <= 2).sort((a, b) => subcatLinkRank(a) - subcatLinkRank(b)).slice(0, 6);
}
async function searchSubcat(title, info) {
const r = await $http.get('https://www.subtitlecat.com/', { query: { search: title.toLowerCase()}, headers: { 'User-Agent': UA}});
if (!r.ok) return [];
const entries = [];
const seen = new Set();
const link = /href="(subs\/\d+\/[^"]+\.html)"/g;
let m;
while ((m = link.exec(r.text)) && entries.length < 12) {
const path = unescapeHtml(m[1]);
if (seen.has(path)) continue;
seen.add(path);
let name = path.split('/').pop().replace(/\.html$/, '');
try { name = decodeURIComponent(name);} catch {}
const rel = relevance(info, name);
if (!isExact(info, name, title)) continue;
entries.push({ path, name, rel, exact: true});
}
entries.sort((a, b) => (b.exact - a.exact) || b.rel - a.rel);
const checked = await mapLimit(entries.slice(0, 4), 3, async e => {
try {
let detailPath = e.path; try { detailPath = decodeURIComponent(e.path);} catch {}
const page = await $http.get(encodeURI('https://www.subtitlecat.com/' + detailPath), { headers: { 'User-Agent': UA}});
if (!page.ok) return null;
const links = subcatLinks(page.text);
if (!links.length) return null;
// 链接在但文件可能已 404，逐个验到真能下的为止，死条目不进候选
let best = '', durSec = 0, sizeBytes = 0;
for (const u of links.slice(0, 3)) {
try {
const abs = u.startsWith('http')? u: 'https://www.subtitlecat.com' + (u.startsWith('/')? u: '/' + u);
const dl = await $http.get(encodeURI(abs), { headers: { 'User-Agent': UA}, encoding: 'iso-8859-1'});
if (dl.ok && isSrtText(decodeSubText(latin1Bytes(dl.text)))) { best = u; sizeBytes = dl.text.length; durSec = parseDurSec(decodeSubText(latin1Bytes(dl.text))); break;}
} catch {}
}
if (!best) return null;
const orderedLinks = [best,...links.filter(u => u !== best)];
const language = /-zh-CN\.srt$/i.test(best)? 'zh-Hans': /-zh-TW\.srt$/i.test(best)? 'zh-Hant'
: /-en\.srt$/i.test(best)? 'en': '';
return {
id: 'subcat:' + e.path, rel: e.rel, exact: e.exact, durSec, sizeBytes, srcLabel: 'SubtitleCat', language, format: 'srt',
downloads: zhBoost(language),
token: JSON.stringify({ src: 'subcat', path: e.path, links: orderedLinks}),
};
} catch { return null;}
});
return checked.filter(Boolean);
}

// zip/gz 解压（AVSubtitles zip 必须带会话 Cookie，app 带不上，脚本自己下自己解）
function latin1Bytes(text) {
const out = new Uint8Array(text.length);
for (let i = 0; i < text.length; i++) out[i] = text.charCodeAt(i) & 255;
return out;
}
function decodeSubText(bytes) {
if (bytes[0] === 0xFF && bytes[1] === 0xFE) return new TextDecoder('utf-16le').decode(bytes);
if (bytes[0] === 0xFE && bytes[1] === 0xFF) return new TextDecoder('utf-16be').decode(bytes);
const utf8 = new TextDecoder('utf-8').decode(bytes);
const bad = (utf8.match(/\uFFFD/g) || []).length;
if (bad > 4) {
const gb = new TextDecoder('gb18030').decode(bytes);
if ((gb.match(/\uFFFD/g) || []).length < bad) return gb;
}
return utf8;
}
function unzipSubtitle(bytes) {
const u16 = o => bytes[o] | (bytes[o + 1] << 8);
const u32 = o => (bytes[o] | (bytes[o + 1] << 8) | (bytes[o + 2] << 16) | (bytes[o + 3] << 24)) >>> 0;
let eocd = -1;
for (let i = bytes.length - 22; i >= 0 && i >= bytes.length - 65557; i--) {
if (u32(i) === 0x06054b50) { eocd = i; break;}
}
if (eocd < 0) throw new SubtitleError('downloadFailed', '下载的不是 zip');
const count = u16(eocd + 10);
let p = u32(eocd + 16);
let best = null;
for (let n = 0; n < count && p + 46 <= bytes.length; n++) {
if (u32(p)!== 0x02014b50) break;
const method = u16(p + 10), size = u32(p + 24);
const nameLen = u16(p + 28), extraLen = u16(p + 30), commentLen = u16(p + 32);
const local = u32(p + 42);
const nameBytes = bytes.subarray(p + 46, p + 46 + nameLen);
let name = new TextDecoder('utf-8').decode(nameBytes);
if (name.includes('\uFFFD')) name = new TextDecoder('gb18030').decode(nameBytes);
if (/\.srt$/i.test(name) &&!name.startsWith('__MACOSX/')) {
if (!best || size > best.size) best = { name, method, size, local};
}
p += 46 + nameLen + extraLen + commentLen;
}
if (!best) throw new SubtitleError('downloadFailed', 'zip 里没有字幕文件');
const lp = best.local;
if (u32(lp)!== 0x04034b50) throw new SubtitleError('downloadFailed', 'zip 损坏');
const dataAt = lp + 30 + u16(lp + 26) + u16(lp + 28);
const compSize = u32(lp + 18) || (bytes.length - dataAt);
const comp = bytes.subarray(dataAt, dataAt + compSize);
let data;
if (best.method === 0) data = comp;
else if (best.method === 8) data = globalThis.pako.inflateRaw(comp);
else throw new SubtitleError('downloadFailed', 'zip 压缩方式不支持');
return { name: best.name.split('/').pop(), text: decodeSubText(data), size: data.length};
}

const subtitleSource = {
manifest: {
schema: 1, id: 'western-subs', name: '欧美字幕',
version: '5', minimumHost: 1,
domains: ['avsubtitles.com', 'api-shoulei-ssl.xunlei.com', 'geilijiasu.com', 'subtitlecat.com',
],
languages: ['zh-Hans', 'zh-Hant', 'en'],
homepage: 'https://avsubtitles.com',
},

async search(hint, context) {
const title = cleanTitle(hint);
if (!title) return [];
const cached = cacheGet(title.toLowerCase());
if (cached) return cached;
const info = titleInfo(title);
// 单源封顶：慢源放弃不拖整表；总预算明显低于 15 秒
const [av, xl, sc] = await Promise.all([
within(safe(() => searchAvsub(title, info)), 9000),
within(safe(() => searchXunlei(title, info)), 8000),
within(safe(() => searchSubcat(title, info)), 9000),
]);
const srcRank = c => c.srcLabel === 'AVSubtitles'? 0: c.srcLabel === '迅雷'? 1: 2;
let cands = [...av,...xl,...sc].filter(c => c.exact && langRank(c.language) <= 2 && c.format === 'srt');
cands.sort((a, b) => langRank(a.language) - langRank(b.language) || srcRank(a) - srcRank(b));
cands = cands.slice(0, 10);
await enrichMeta(cands, fetchMetaWest);
cands = cands.filter(c => !c.notSrt);
const normal = cands.some(c => c.durSec >= 900 && c.durSec <= 21600);
if (normal) cands = cands.filter(c => !(c.durSec > 0 && (c.durSec < 600 || c.durSec > 21600)));
const dev = durDeviation(cands);
cands.sort((a, b) => langRank(a.language) - langRank(b.language) || anomaly(a) - anomaly(b)
|| dev(a) - dev(b) || (b.rel || 0) - (a.rel || 0) || srcRank(a) - srcRank(b));
cands = dedupeCands(cands);
const out = cands.map(c => {
const { rel, exact: isEx, durSec, sizeBytes, mt, notSrt, srcLabel, ...rest } = c;
return {
...rest, title: entryTitle(c), fileMatch: true,
downloads: anomaly(c)? (c.language === 'zh-Hans'? 1000: c.language === 'zh-Hant'? 100: undefined)
: langRank(c.language) <= 1? 100000: 1000,
};
});
if (out.length) cachePut(title.toLowerCase(), out);
return out;
},

async resolve(candidate, context) {
const t = JSON.parse(candidate.token || '{}');
if (t.src === 'xunlei') {
return { url: t.url, name: t.name, format: 'srt', headers: { 'User-Agent': UA}};
}
if (t.src === 'subcat') {
let links = Array.isArray(t.links)? t.links: [];
if (!links.length) {
let detailPath = t.path; try { detailPath = decodeURIComponent(t.path);} catch {}
const page = await $http.get(encodeURI('https://www.subtitlecat.com/' + detailPath), { headers: { 'User-Agent': UA}});
if (!page.ok) throw SubtitleError.from(page, 'SubtitleCat');
links = subcatLinks(page.text);
}
if (!links.length) throw new SubtitleError('downloadFailed', 'SubtitleCat 条目里没有 srt');
// 详情页列的语言文件可能已失效（404），逐个自己下载验证，拿到含时间轴的才返回文本
for (const pick of links) {
const url = pick.startsWith('http')? pick: 'https://www.subtitlecat.com' + (pick.startsWith('/')? pick: '/' + pick);
try {
const dl = await $http.get(encodeURI(url), { headers: { 'User-Agent': UA}, encoding: 'iso-8859-1'});
if (!dl.ok) continue;
const text = decodeSubText(latin1Bytes(dl.text));
if (!isSrtText(text)) continue;
let name = url.split('/').pop(); try { name = decodeURIComponent(name);} catch {}
return { text, name, format: 'srt'};
} catch {}
}
throw new SubtitleError('downloadFailed', 'SubtitleCat 字幕文件已失效');
}
if (t.src === 'avsub') {
const sub = await fetchAvsubText(t.path);
if (!isSrtText(sub.text)) throw new SubtitleError('downloadFailed', 'AVSubtitles 不是 srt 字幕');
return { text: sub.text, name: sub.name, format: 'srt'};
}
throw new SubtitleError('failed' , '未知字幕来源');
},
};
