#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
生成小芸订阅配置。

用法:
    python3 tools/build_config.py            # 首次自动生成 token 并保存到 .token
    XIAOYUN_TOKEN=xy_xxxx python3 tools/build_config.py   # 指定 token（换 token 时用）

产出:
    sub/<token>.json   订阅配置（把这个文件的 CDN 地址填进播放器）

说明:
    GitHub 是静态托管，校验不了 ?token= 参数，所以 token 做在文件名里：
    不知道完整文件名就猜不到订阅地址。换 token = 换文件名重新生成，
    旧地址随即失效（旧文件记得删）。
"""
import hashlib
import json
import os
import secrets

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OWNER = "meng19871219"
REPO = "my-scripts"
PREFIX = "xiaoyun-sub"
BRANCH = "main"
# jsDelivr 对国内网络更友好；raw 地址作为备用写在 README
PY_BASE = "https://cdn.jsdelivr.net/gh/%s/%s@%s/%s/py" % (OWNER, REPO, BRANCH, PREFIX)

# 站点注册表：加站 = 在 py/ 写好爬虫 + 在这里加一行 + 重新生成
SITES = [
    {"key": "archive", "name": "🍟[影视]公版影视", "py": "archive.py", "category": "综合"},
    {"key": "nasa", "name": "🍟[影像]NASA影像", "py": "nasa.py", "category": "综合"},
    {"key": "commons", "name": "🍟[视频]开放视频", "py": "commons.py", "category": "综合"},
    {"key": "general", "name": "🍟[综合]综合影视", "py": "general.py", "category": "综合"},
    {"key": "shortdrama", "name": "🍟[短剧]短剧短片", "py": "shortdrama.py", "category": "短剧"},
    {"key": "anime", "name": "🍟[动漫]经典动漫", "py": "anime.py", "category": "动漫"},
]

# 生成站源: 综合99 + 短剧14 + 动漫8 (tools/gen_sites.py 生成 py/sites/*.py)
_registry = os.path.join(ROOT, "tools", "sites_registry.json")
if os.path.exists(_registry):
    with open(_registry, encoding="utf-8") as _f:
        SITES = SITES + json.load(_f)


def get_token():
    token = os.environ.get("XIAOYUN_TOKEN", "").strip()
    token_file = os.path.join(ROOT, ".token")
    if token:
        with open(token_file, "w", encoding="utf-8") as f:
            f.write(token + "\n")
        return token
    if os.path.exists(token_file):
        with open(token_file, encoding="utf-8") as f:
            saved = f.read().strip()
        if saved:
            return saved
    token = "xy_" + secrets.token_hex(8)
    with open(token_file, "w", encoding="utf-8") as f:
        f.write(token + "\n")
    return token


def watermark(token):
    """把 token 哈希编码成零宽字符，泄漏时可溯源（学蝴蝶那套，自己实现）。"""
    digest = hashlib.sha256(token.encode()).hexdigest()[:16]
    bits = "".join(format(int(c, 16), "04b") for c in digest)
    return "".join("\u200b" if b == "0" else "\u200c" for b in bits)


def ijk_group(name, hard):
    options = [
        (4, "opensles", "0"), (4, "overlay-format", "842225234"),
        (4, "framedrop", "1"), (4, "soundtouch", "1"),
        (4, "start-on-prepared", "1"), (1, "http-detect-range-support", "0"),
        (1, "fflags", "fastseek"), (2, "skip_loop_filter", "48"),
        (4, "reconnect", "1"), (4, "enable-accurate-seek", "0"),
        (4, "mediacodec", "1" if hard else "0"),
        (4, "mediacodec-auto-rotate", "1" if hard else "0"),
        (4, "mediacodec-handle-resolution-change", "1" if hard else "0"),
        (4, "mediacodec-hevc", "1" if hard else "0"),
        (1, "dns_cache_timeout", "600000000"),
    ]
    return {"group": name,
            "options": [{"category": c, "name": n, "value": v} for c, n, v in options]}


def build(token):
    sites = []
    for s in SITES:
        site = {
            "key": s["key"],
            "name": s["name"],
            "type": 3,
            "api": s.get("api") or "%s/%s" % (PY_BASE, s["py"]),
            "searchable": 1,
            "quickSearch": 1,
            "filterable": s.get("filterable", 1),
            "ext": "",
            "category": s["category"],
        }
        for extra in ("changeable", "indexs", "style"):
            if extra in s:
                site[extra] = s[extra]
        sites.append(site)

    return {
        "notice": "🍟【小芸订阅】自己写的站源，自己用。加站/改站找小芸。",
        "wallpaper": "",
        "logo": "",
        "danmaku": "http://127.0.0.1:9978/proxy?do=danmaku&name={name}&episode={episode}",
        "rules": [
            {"name": "磁力广告", "hosts": ["magnet"],
             "regex": ["更多", "请访问", "example", "社区", "直播", "更新"]},
        ],
        "doh": [
            {"name": "Google", "url": "https://dns.google/dns-query",
             "ips": ["8.8.4.4", "8.8.8.8"]},
            {"name": "Cloudflare", "url": "https://cloudflare-dns.com/dns-query",
             "ips": ["1.1.1.1", "1.0.0.1"]},
            {"name": "AdGuard", "url": "https://dns.adguard.com/dns-query",
             "ips": ["94.140.14.140", "94.140.14.141"]},
            {"name": "Quad9", "url": "https://dns.quad9.net/dns-query",
             "ips": ["9.9.9.9", "149.112.112.112"]},
        ],
        "flags": ["youku", "优酷", "qq", "腾讯", "iqiyi", "qiyi", "爱奇艺",
                  "mgtv", "芒果", "bilibili", "哔哩", "sohu", "搜狐", "letv", "乐视"],
        "ijk": [ijk_group("软解码", False), ijk_group("硬解码", True)],
        "ads": [],
        "parses": [{"name": "聚合", "type": 3, "url": "Web"}],
        "sites": sites,
        "lives": [],
        "_wm": watermark(token),
    }


def main():
    token = get_token()
    config = build(token)
    out_dir = os.path.join(ROOT, "sub")
    os.makedirs(out_dir, exist_ok=True)
    # 清掉旧 token 的配置，避免旧地址还能用
    for name in os.listdir(out_dir):
        if name.endswith(".json") and name != token + ".json":
            os.remove(os.path.join(out_dir, name))
            print("removed old config:", name)
    out_path = os.path.join(out_dir, token + ".json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, separators=(",", ":"))
    print("token:", token)
    print("config:", os.path.relpath(out_path, ROOT))
    print("sites:", len(config["sites"]))
    print("subscribe (jsDelivr): https://cdn.jsdelivr.net/gh/%s/%s@%s/%s/sub/%s.json"
          % (OWNER, REPO, BRANCH, PREFIX, token))
    print("subscribe (raw):      https://raw.githubusercontent.com/%s/%s/%s/%s/sub/%s.json"
          % (OWNER, REPO, BRANCH, PREFIX, token))


if __name__ == "__main__":
    main()
