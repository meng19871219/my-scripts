#!/usr/bin/env python3
"""本地实测每个 py: 首页 -> 分类 -> 搜索 -> 详情 -> 播放直链可达性(HEAD/Range)"""
import importlib.util
import os
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITES = [
    ("archive", "chaplin"),
    ("nasa", "apollo"),
    ("commons", "cat"),
    ("anime", "betty boop"),
    ("shortdrama", "drama"),
    ("general", "comedy"),
]


def load(name):
    path = os.path.join(ROOT, "py", name + ".py")
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    spider = mod.Spider()
    spider.init()
    return spider


def check_url(url):
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0", "Range": "bytes=0-1023"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.status, resp.headers.get("Content-Type", "")
    except Exception as e:
        return None, str(e)[:120]


def main():
    failed = []
    for name, keyword in SITES:
        print("=" * 60)
        print(name)
        sp = load(name)
        home = sp.homeContent()
        classes = home.get("class", [])
        home_list = home.get("list", [])
        print("  home: classes=%d list=%d first=%s" % (
            len(classes), len(home_list),
            home_list[0]["vod_name"][:50] if home_list else "-"))
        if not classes or not home_list:
            failed.append(name + ":home")
            continue
        cat = sp.categoryContent(classes[1]["type_id"] if len(classes) > 1 else classes[0]["type_id"], 1)
        print("  category[%s]: list=%d total=%s" % (
            classes[1]["type_name"] if len(classes) > 1 else classes[0]["type_name"],
            len(cat.get("list", [])), cat.get("total")))
        search = sp.searchContent(keyword, False, "1")
        print("  search[%s]: list=%d" % (keyword, len(search.get("list", []))))
        target = (search.get("list") or home_list)[0]
        detail = sp.detailContent([target["vod_id"]])
        vod = (detail.get("list") or [{}])[0]
        play_url = vod.get("vod_play_url", "")
        episodes = [e for e in play_url.split("#") if "$" in e]
        print("  detail: %s episodes=%d" % (vod.get("vod_name", "")[:50], len(episodes)))
        if not episodes:
            failed.append(name + ":detail-no-episode")
            continue
        first_url = episodes[0].split("$", 1)[1]
        player = sp.playerContent(vod.get("vod_play_from", ""), first_url)
        status, ctype = check_url(player["url"])
        print("  player: parse=%s http=%s type=%s" % (player.get("parse"), status, ctype))
        print("          %s" % player["url"][:110])
        if status not in (200, 206):
            failed.append(name + ":play-url-%s" % status)
    print("=" * 60)
    if failed:
        print("FAILED:", ", ".join(failed))
        return 1
    print("ALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
