// Yingxia 字幕源 v4：迅雷 + JAV字幕 + AVSubtitles + SubtitleCat（番号精确匹配，只留中英，中文优先，带时长）
// 安装：Yingxia 设置 › 字幕源 › 按地址添加，填托管此文件的 URL（需 https 直链）。
// 播放时在字幕菜单选「在线搜索」，脚本从片名提取番号（如 MIAB-201），三源并发查，中文优先。
// 规范：Docs/subtitles.md（manifest schema 1，QuickJS sandbox，$http 只达 domains 白名单）。
const UA = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1';

function codeOf(hint) {
    const text = `${hint.fileName || ''} ${hint.title || ''}`.toUpperCase();
    const fc2 = text.match(/FC2[-\s]?PPV[-\s]?(\d{5,8})/);
    if (fc2) return 'FC2-PPV-' + fc2[1];
    const m = text.match(/\b([A-Z]{2,7})[-\s_]?(\d{2,5})\b/);
    if (m && !/^(S|EP|E|HD|FHD|UHD)$/.test(m[1])) return m[1] + '-' + m[2];
    return '';
}
function langRank(lang) {
    if (lang === 'zh-Hans') return 0;
    if (lang === 'zh-Hant') return 1;
    if (lang === 'en') return 2;
    return 9;
}
function unescapeHtml(s) {
    return String(s || '').replace(/&amp;/g, '&').replace(/&quot;/g, '"').replace(/&#39;|&apos;/g, "'")
        .replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&nbsp;/g, ' ');
}
async function safe(fn) { try { return await fn(); } catch { return []; } }
// 慢源限时：超过 ms 还没回来就当它没结果，不能拖着整个搜索被 app 的时限放弃
function within(promise, ms) {
    return Promise.race([promise, new Promise(done => setTimeout(() => done([]), ms))]);
}
// app 会按设备语言给候选打分重排（英文也在设备语言里，会标“你的语言”），
// 脚本返回顺序压不过它。中文候选带 downloads 加权（app 热度分上限 +10），
// 保证简体排在英文前面；繁体次之。
function zhBoost(language) {
    return language === 'zh-Hans' ? 100000 : language === 'zh-Hant' ? 10000 : undefined;
}

// ---- v4: 只留中英 + 精确匹配 + 时长 + 缓存 ----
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
async function durFromUrl(url, headers) {
    if (!url) return 0;
    if (durCache.has(url)) return durCache.get(url);
    let sec = 0;
    try {
        const r = await $http.get(url, { headers: { 'User-Agent': UA, ...(headers || {}) }, encoding: 'iso-8859-1', timeout: 2500 });
        if (r.ok) sec = parseDurSec(decodeSubText(latin1Bytes(r.text)));
    } catch {}
    durCache.set(url, sec);
    return sec;
}
// 时长获取限时限量：只给排序靠前 8 条取，3 并发，整体 3 秒封顶，拿不到不显示、不拖整表
async function enrichDurations(cands, fetchOne) {
    const todo = cands.filter(c => !c.durSec).slice(0, 8);
    let i = 0;
    const worker = async () => { while (i < todo.length) { const c = todo[i++]; try { c.durSec = await fetchOne(c) || 0; } catch { c.durSec = 0; } } };
    await Promise.race([Promise.all([worker(), worker(), worker()]), new Promise(d => setTimeout(d, 3000))]);
}
async function mapLimit(items, limit, fn) {
    const out = new Array(items.length); let i = 0;
    const worker = async () => { while (i < items.length) { const n = i++; out[n] = await fn(items[n]); } };
    await Promise.all(Array.from({ length: Math.min(limit, items.length) }, worker));
    return out;
}
function durTitle(c) {
    if (!c.durSec) return c.title;
    return c.title + ` · 时长 ${fmtDur(c.durSec)}` + (c.durSec < 900 ? ' ⚠疑似预告' : c.durSec > 21600 ? ' ⚠疑似合集' : '');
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

function normCode(s) { return String(s || '').toUpperCase().replace(/[-_\s]/g, ''); }
// 番号精确匹配：候选名里必须有与搜索番号规范化后整码相等的番号，相近/子串/前缀一律滤掉
function hasExactCode(name, code) {
    const target = normCode(code);
    const tokens = String(name || '').toUpperCase().match(/FC2[-_\s]?PPV[-_\s]?\d{5,8}|[A-Z]{2,7}[-_\s]?\d{2,5}/g) || [];
    return tokens.some(t => normCode(t) === target);
}
function absSubcat(u) { return u.startsWith('http') ? u : 'https://www.subtitlecat.com' + (u.startsWith('/') ? u : '/' + u); }
function javzimuUrl(t) {
    const q = new URLSearchParams({ cid: t.cid || '', ext: t.ext || 'srt', name: t.name || 'subtitle.srt' });
    if (t.ts != null) q.append('_ts', String(t.ts));
    if (t.sig) q.append('_sig', t.sig);
    return 'https://javzimu.com/api/download?' + q.toString();
}
async function fetchAvsubText(path) {
    const detail = await $http.get('https://www.avsubtitles.com' + path, { headers: { 'User-Agent': UA }, timeout: 3000 });
    if (!detail.ok) throw SubtitleError.from(detail, 'AVSubtitles');
    const subid = detail.text.match(/name="subid" value="(\d+)"/)?.[1];
    const revid = detail.text.match(/name="revid" value="(\d+)"/)?.[1];
    if (!subid || !revid) throw new SubtitleError('downloadFailed', 'AVSubtitles 找不到下载参数');
    const dlPage = `https://www.avsubtitles.com/download_page.php?subid=${subid}&revid=${revid}`;
    await $http.get(dlPage, { headers: { 'User-Agent': UA }, timeout: 3000 });
    const zip = await $http.get(`https://www.avsubtitles.com/download_sub.php?subid=${subid}&revid=${revid}`,
        { headers: { 'User-Agent': UA, Referer: dlPage }, encoding: 'iso-8859-1', timeout: 3000 });
    if (!zip.ok) throw SubtitleError.from(zip, 'AVSubtitles');
    return unzipSubtitle(latin1Bytes(zip.text));
}
async function fetchDurJav(c) {
    const t = JSON.parse(c.token || '{}');
    if (t.src === 'xunlei') return durFromUrl(t.url);
    if (t.src === 'subcat') {
        if (t.links && t.links[0]) return durFromUrl(encodeURI(absSubcat(t.links[0])));
        let detailPath = t.path; try { detailPath = decodeURIComponent(t.path); } catch {}
        const page = await $http.get(encodeURI('https://www.subtitlecat.com/' + detailPath), { headers: { 'User-Agent': UA }, timeout: 2500 });
        if (!page.ok) return 0;
        const links = [...page.text.matchAll(/href="([^"]+\.srt)"/g)].map(x => unescapeHtml(x[1]))
            .filter(u => /-(zh-CN|zh-TW|en)\.srt$/i.test(u))
            .sort((a, b) => (/-zh-CN\.srt$/i.test(a) ? 0 : /-zh-TW\.srt$/i.test(a) ? 1 : 2) - (/-zh-CN\.srt$/i.test(b) ? 0 : /-zh-TW\.srt$/i.test(b) ? 1 : 2));
        return links.length ? durFromUrl(encodeURI(absSubcat(links[0]))) : 0;
    }
    if (t.src === 'javzimu') return t.url && !t.cid ? durFromUrl(t.url) : durFromUrl(javzimuUrl(t), { Referer: 'https://javzimu.com/' });
    if (t.src === 'avsub') return parseDurSec((await fetchAvsubText(t.path)).text);
    return 0;
}

// 迅雷字幕库：中字主力，srt 直链。手机网络下单次请求可能失败/超时，
// 失败或空结果时换小写番号再试一次，中文候选必须拿到。
async function searchXunlei(code) {
    for (const name of [code, code.toLowerCase()]) {
        const out = await safe(async () => {
            const r = await $http.get('https://api-shoulei-ssl.xunlei.com/oracle/subtitle',
                { query: { name }, headers: { 'User-Agent': UA }, timeout: 3000 });
            if (!r.ok) return [];
            const data = r.json()?.data || [];
            const seen = new Set();
            // 精确番号 + 只留中英 + 按名/语言/时长去重（迅雷 duration 是毫秒元数据，免下载）
            return data
                .filter(x => x.url && hasExactCode(x.name, code))
                .map(x => ({ x, language: langFromLangs((x.languages || []).join('/'), x.name), durSec: metaDurMs(x.duration) }))
                .filter(o => o.language)
                .filter(o => { const k = (o.x.name || '').toLowerCase() + '|' + o.language + '|' + o.durSec; return !seen.has(k) && seen.add(k); })
                .sort((a, b) => langRank(a.language) - langRank(b.language) || anomaly(a) - anomaly(b))
                .slice(0, 4)
                .map(o => ({
                    id: 'xunlei:' + (o.x.gcid || o.x.url), title: `[迅雷] ${o.x.name || code} ${(o.x.languages || []).join('/')}`,
                    language: o.language, format: (o.x.ext || 'srt').toLowerCase(), downloads: zhBoost(o.language), durSec: o.durSec,
                    token: JSON.stringify({ src: 'xunlei', url: o.x.url, name: o.x.name || code + '.srt' }),
                }));
        });
        if (out.length) return out;
    }
    return [];
}

// AVSubtitles：搜索→影片页→字幕行（中文/英文/日文），下载 zip 免登录（resolve 时建会话）
async function searchAvsub(code) {
    const r = await $http.get('https://www.avsubtitles.com/search_results.php', { query: { search: code }, headers: { 'User-Agent': UA }, timeout: 5000 });
    if (!r.ok) return [];
    // 影片名/链接里番号必须精确相等，不再盲取第一个结果（错配主源）
    const movies = [];
    const seen = new Set();
    const link = /<a[^>]+href="(\/movie\d+\/[^"#]+)"[^>]*>([^<]{2,220})<\/a>/g;
    let m;
    while ((m = link.exec(r.text))) {
        const name = unescapeHtml(m[2]).trim();
        if (seen.has(m[1]) || /^(details|reviews)$/i.test(name)) continue;
        if (!hasExactCode(name, code) && !hasExactCode(decodeURIComponent(m[1]), code)) continue;
        seen.add(m[1]);
        movies.push(m[1]);
    }
    const out = [];
    for (const path of movies.slice(0, 2)) {
        const page = await $http.get('https://www.avsubtitles.com' + path, { headers: { 'User-Agent': UA }, timeout: 3000 });
        if (!page.ok) continue;
        const row = /href="(\/movie\d+\/[^"]*\/subtitles\/(zh|en)\/(\d+))"/g;
        const perLang = {};
        let mm;
        while ((mm = row.exec(page.text))) {
            const language = mm[2] === 'zh' ? 'zh-Hans' : 'en';
            perLang[language] = (perLang[language] || 0) + 1;
            if (perLang[language] > 1) continue;
            out.push({
                id: 'avsub:' + mm[3], title: `[AVSubtitles] ${code} ${mm[2] === 'zh' ? '中文' : 'English'}`,
                language, format: 'srt', downloads: zhBoost(language),
                token: JSON.stringify({ src: 'avsub', path: mm[1] }),
            });
        }
    }
    return out;
}

// SubtitleCat：条目名番号精确匹配；进详情页只取 zh-CN/zh-TW/en 链接（其余语言全丢），
// 下载选定 srt 验活+取时长。条目本身是英文/日文稿、靠站方机翻出中文的标「机翻」降权。
async function searchSubcat(code) {
    const r = await $http.get('https://www.subtitlecat.com/', { query: { search: code.toLowerCase() }, headers: { 'User-Agent': UA }, timeout: 5000 });
    if (!r.ok) return [];
    const entries = [];
    const seen = new Set();
    const link = /href="(subs\/\d+\/[^"]+\.html)"/g;
    let m;
    while ((m = link.exec(r.text)) && entries.length < 8) {
        const path = unescapeHtml(m[1]);
        if (seen.has(path)) continue;
        seen.add(path);
        let name = path.split('/').pop().replace(/\.html$/, '');
        try { name = decodeURIComponent(name); } catch {}
        if (!hasExactCode(name, code)) continue;
        entries.push({ path, name });
    }
    entries.sort((a, b) => (/简体|中文|zh[-_.]?cn/i.test(b.name) ? 1 : 0) - (/简体|中文|zh[-_.]?cn/i.test(a.name) ? 1 : 0));
    const checked = await mapLimit(entries.slice(0, 5), 4, e => Promise.race([checkSubcatEntry(e), new Promise(d => setTimeout(() => d(subcatFallback(e)), 4000))]));
    return checked.filter(Boolean);
}
function subcatFallback(e) {
    const language = /简体|中文|zh[-_.]?cn/i.test(e.name) ? 'zh-Hans' : /繁体|zh[-_.]?tw/i.test(e.name) ? 'zh-Hant' : /english/i.test(e.name) ? 'en' : '';
    if (!language) return null;
    return {
        id: 'subcat:' + e.path, title: `[SubtitleCat] ${e.name}${language === 'zh-Hans' ? ' 简体' : language === 'zh-Hant' ? ' 繁體' : ' English'}`,
        language, format: 'srt', downloads: zhBoost(language), durSec: 0, mt: 0,
        token: JSON.stringify({ src: 'subcat', path: e.path, links: [] }),
    };
}
async function checkSubcatEntry(e) {
        try {
            let detailPath = e.path; try { detailPath = decodeURIComponent(e.path); } catch {}
            const page = await $http.get(encodeURI('https://www.subtitlecat.com/' + detailPath), { headers: { 'User-Agent': UA }, timeout: 3000 });
            if (!page.ok) return subcatFallback(e);
            const all = [...new Set([...page.text.matchAll(/href="([^"]+\.srt)"/g)].map(x => unescapeHtml(x[1])))];
            const links = all.filter(u => /-(zh-CN|zh-TW|en)\.srt$/i.test(u))
                .sort((a, b) => (/-zh-CN\.srt$/i.test(a) ? 0 : /-zh-TW\.srt$/i.test(a) ? 1 : 2) - (/-zh-CN\.srt$/i.test(b) ? 0 : /-zh-TW\.srt$/i.test(b) ? 1 : 2));
            if (!links.length) return null;
            // 时长在 enrich 阶段限时取，这里不串行下载拖慢搜索；链接语言即候选语言
            const best = links[0], durSec = 0;
            const language = /-zh-CN\.srt$/i.test(best) ? 'zh-Hans' : /-zh-TW\.srt$/i.test(best) ? 'zh-Hant' : 'en';
            const nativeZh = /简体|中文|zh[-_.]?cn/i.test(e.name);
            const mt = language !== 'en' && !nativeZh && /english|japanese|preview|whisper|zh[-_.]?tw|\beng\b|original/i.test(e.name) ? 1 : 0;
            const label = language === 'zh-Hans' ? ' 简体' : language === 'zh-Hant' ? ' 繁體' : ' English';
            return {
                id: 'subcat:' + e.path, title: `[SubtitleCat] ${e.name}${label}${mt ? '（机翻）' : ''}`,
                language, format: 'srt', downloads: mt ? 50000 : zhBoost(language), durSec, mt,
                token: JSON.stringify({ src: 'subcat', path: e.path, links: [best, ...links.filter(u => u !== best)] }),
            };
        } catch { return subcatFallback(e); }
}

// JAV字幕 javzimu.com：聚合中字，/api/search?name=番号。站方对陌生 IP 要求验证码/Turnstile，
// 沙盒里过不了验证时静默返回空（手机 IP 若有免费额度则能出结果）。下载 /api/download?cid&ext&name&_ts&_sig。
async function searchJavzimu(code) {
    const r = await $http.get('https://javzimu.com/api/search', { query: { name: code }, headers: { 'User-Agent': UA } });
    if (!r.ok) return [];
    let answer;
    try { answer = r.json(); } catch { return []; }
    const data = Array.isArray(answer) ? answer : (answer.data || answer.results || answer.items || []);
    return data.filter(x => x && (x.cid || x.url) && hasExactCode(x.name || x.code || x.title || '', code)).slice(0, 8).map(x => {
        const langs = Array.isArray(x.languages) ? x.languages.join('/') : String(x.language || '中文');
        const language = langFromLangs(langs, x.name) || (/日|韩|泰/.test(langs) ? '' : 'zh-Hans');
        if (!language) return null;
        return {
            id: 'javzimu:' + (x.cid || x.url), title: `[JAV字幕] ${x.name || code} ${langs}`,
            language, format: String(x.ext || 'srt').toLowerCase(), downloads: zhBoost(language),
            durSec: metaDurMs(x.duration),
            token: JSON.stringify({ src: 'javzimu', cid: x.cid, ext: x.ext || 'srt', name: x.name || code + '.srt', ts: x._ts || x.ts, sig: x._sig || x.sig, url: x.url }),
        };
    }).filter(Boolean);
}

// AVSubtitles 的 zip 必须带会话 Cookie 下载，app 拿地址下载时带不上脚本会话的 Cookie
// （PHPSESSID 在搜索时就种下了，下载页不再下发新 Cookie，提取不到），站方会 302 到 error_403。
// 所以脚本自己带会话下载 zip（iso-8859-1 无损拿字节），pako 解压，返回字幕文本。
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
        if (u32(i) === 0x06054b50) { eocd = i; break; }
    }
    if (eocd < 0) throw new SubtitleError('downloadFailed', 'AVSubtitles 下载的不是 zip');
    const count = u16(eocd + 10);
    let p = u32(eocd + 16);
    let best = null;
    for (let n = 0; n < count && p + 46 <= bytes.length; n++) {
        if (u32(p) !== 0x02014b50) break;
        const method = u16(p + 10), size = u32(p + 24);
        const nameLen = u16(p + 28), extraLen = u16(p + 30), commentLen = u16(p + 32);
        const local = u32(p + 42);
        const nameBytes = bytes.subarray(p + 46, p + 46 + nameLen);
        let name = new TextDecoder('utf-8').decode(nameBytes);
        if (name.includes('\uFFFD')) name = new TextDecoder('gb18030').decode(nameBytes);
        if (/\.(srt|ass|ssa|vtt)$/i.test(name) && !name.startsWith('__MACOSX/')) {
            if (!best || size > best.size) best = { name, method, size, local };
        }
        p += 46 + nameLen + extraLen + commentLen;
    }
    if (!best) throw new SubtitleError('downloadFailed', 'AVSubtitles zip 里没有字幕文件');
    const lp = best.local;
    if (u32(lp) !== 0x04034b50) throw new SubtitleError('downloadFailed', 'AVSubtitles zip 损坏');
    const dataAt = lp + 30 + u16(lp + 26) + u16(lp + 28);
    const compSize = u32(lp + 18) || (bytes.length - dataAt);
    const comp = bytes.subarray(dataAt, dataAt + compSize);
    let data;
    if (best.method === 0) data = comp;
    else if (best.method === 8) data = globalThis.pako.inflateRaw(comp);
    else throw new SubtitleError('downloadFailed', 'AVSubtitles zip 压缩方式不支持');
    return { name: best.name.split('/').pop(), text: decodeSubText(data) };
}

const subtitleSource = {
    manifest: {
        schema: 1, id: 'jav-subs-3in1', name: '番号字幕（迅雷/JAV字幕/SubtitleCat/AVSubtitles）',
        version: '4', minimumHost: 1,
        domains: ['api-shoulei-ssl.xunlei.com', 'geilijiasu.com', 'avsubtitles.com', 'subtitlecat.com', 'javzimu.com'],
        languages: ['zh-Hans', 'zh-Hant', 'en'],
        homepage: 'https://avsubtitles.com',
    },

    async search(hint, context) {
        const code = codeOf(hint);
        if (!code) return [];
        const cached = cacheGet(code);
        if (cached) return cached;
        // 四源并发、单源 7 秒封顶；慢源放弃不拖整表
        const [xl, jz, av, sc] = await Promise.all([
            within(searchXunlei(code), 7000),
            within(safe(() => searchJavzimu(code)), 7000),
            within(safe(() => searchAvsub(code)), 7000),
            within(safe(() => searchSubcat(code)), 7000),
        ]);
        const srcRank = t => t.startsWith('[迅雷]') ? 0 : t.startsWith('[JAV字幕]') ? 1 : t.startsWith('[SubtitleCat]') ? 2 : 3;
        let cands = [...xl, ...jz, ...sc, ...av].filter(c => langRank(c.language) <= 2);
        cands.sort((a, b) => langRank(a.language) - langRank(b.language) || (a.mt || 0) - (b.mt || 0) || srcRank(a.title) - srcRank(b.title));
        cands = cands.slice(0, 12);
        await enrichDurations(cands, fetchDurJav);
        const normal = cands.some(c => c.durSec >= 900 && c.durSec <= 21600);
        if (normal) cands = cands.filter(c => !(c.durSec > 0 && c.durSec < 600));
        cands.sort((a, b) => langRank(a.language) - langRank(b.language) || (a.mt || 0) - (b.mt || 0) || anomaly(a) - anomaly(b) || srcRank(a.title) - srcRank(b.title));
        const out = cands.slice(0, 20).map(c => {
            const { durSec, mt, ...rest } = c;
            return { ...rest, title: durTitle(c), downloads: anomaly(c) ? (c.language === 'zh-Hans' ? 1000 : c.language === 'zh-Hant' ? 100 : undefined) : rest.downloads };
        });
        if (out.length) cachePut(code, out);
        return out;
    },

    async resolve(candidate, context) {
        const t = JSON.parse(candidate.token || '{}');
        if (t.src === 'xunlei') {
            return { url: t.url, name: t.name, format: 'srt', headers: { 'User-Agent': UA } };
        }
        if (t.src === 'javzimu') {
            if (t.url && !t.cid) return { url: t.url, name: t.name, format: t.ext || 'srt', headers: { 'User-Agent': UA } };
            return { url: javzimuUrl(t), name: t.name, format: t.ext || 'srt', headers: { 'User-Agent': UA, Referer: 'https://javzimu.com/' } };
        }
        if (t.src === 'subcat') {
            let links = Array.isArray(t.links) ? t.links : [];
            if (!links.length) {
                let detailPath = t.path; try { detailPath = decodeURIComponent(t.path); } catch {}
                const page = await $http.get(encodeURI('https://www.subtitlecat.com/' + detailPath), { headers: { 'User-Agent': UA } });
                if (!page.ok) throw SubtitleError.from(page, 'SubtitleCat');
                links = [...page.text.matchAll(/href="([^"]+\.srt)"/g)].map(x => unescapeHtml(x[1]))
                    .filter(u => /-(zh-CN|zh-TW|en)\.srt$/i.test(u));
            }
            if (!links.length) throw new SubtitleError('downloadFailed', 'SubtitleCat 条目里没有中英 srt');
            const url = absSubcat(links[0]);
            return { url: encodeURI(url), name: decodeURIComponent(url.split('/').pop()), format: 'srt', headers: { 'User-Agent': UA } };
        }
        if (t.src === 'avsub') {
            const sub = await fetchAvsubText(t.path);
            if (!sub.text.includes('-->') && !sub.text.includes('[Events]')) {
                throw new SubtitleError('downloadFailed', 'AVSubtitles 字幕内容异常');
            }
            return { text: sub.text, name: sub.name, format: sub.name.split('.').pop().toLowerCase() };
        }
        throw new SubtitleError('failed', '未知字幕来源');
    },
};
