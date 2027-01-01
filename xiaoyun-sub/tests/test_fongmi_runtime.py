#!/usr/bin/env python3
"""模拟蜂蜜/FongMi 新 Python 运行时（chaquo）调用我们的 py。

关键点（对照 meng19871219/TV 仓库 chaquo/src/main/python/）：
- base.spider.Spider 没有 fetch，网络靠 App 注入的 self.net.json(url, options)
- 方法按位置参数调用：homeContent(filter)、categoryContent(tid, pg, filter, extend dict)、
  detailContent(ids list)、searchContent(key, quick, pg)、playerContent(flag, id, vipFlags list)
- 返回值必须能 json.dumps(allow_nan=False)
"""
import importlib.util
import json
import os
import sys
import types
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class FakeNet:
    """模拟 NetAdapter.json：非 2xx / 无效 JSON 抛例外。"""

    def json(self, url, options=None):
        options = options or {}
        req = urllib.request.Request(url, headers=options.get("headers") or {})
        with urllib.request.urlopen(req, timeout=20) as resp:
            if not 200 <= resp.status < 300:
                raise RuntimeError("HTTP %s" % resp.status)
            return json.loads(resp.read().decode("utf-8", errors="ignore"))


def install_fake_base():
    base = types.ModuleType("base")
    spider_mod = types.ModuleType("base.spider")

    class Spider:  # 对照 chaquo base/spider.py：单例、无 fetch
        _instance = None

        def __new__(cls, *args, **kwargs):
            if cls.__dict__.get("_instance") is None:
                cls._instance = super().__new__(cls)
            return cls._instance

        def init(self, extend=""):
            pass

        def destroy(self):
            pass

    spider_mod.Spider = Spider
    base.spider = spider_mod
    sys.modules["base"] = base
    sys.modules["base.spider"] = spider_mod


def load(name):
    path = os.path.join(ROOT, "py", name + ".py")
    spec = importlib.util.spec_from_file_location("fongmi_" + name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    spider = mod.Spider()
    spider.net = FakeNet()      # App 在 init 前注入
    spider.siteKey = name
    spider.init("")             # ext 原始字符串
    return spider


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def main():
    install_fake_base()
    failed = []
    for name, keyword in [("archive", "chaplin"), ("nasa", "apollo"), ("commons", "cat"),
              ("anime", "betty boop"), ("shortdrama", "drama"), ("general", "comedy")]:
        print("=" * 60)
        print(name)
        sp = load(name)
        assert not hasattr(sp, "fetch"), "基类不该有 fetch"
        home = sp.homeContent(True)
        encode(home)
        print("  homeContent(True): class=%d list=%d" % (
            len(home.get("class", [])), len(home.get("list", []))))
        tid = home["class"][0]["type_id"]
        cat = sp.categoryContent(tid, "1", False, {})
        encode(cat)
        print("  categoryContent: list=%d" % len(cat.get("list", [])))
        search = sp.searchContent(keyword, False, "1")
        encode(search)
        print("  searchContent: list=%d" % len(search.get("list", [])))
        target = (search.get("list") or cat.get("list") or home.get("list"))[0]
        detail = sp.detailContent([target["vod_id"]])
        encode(detail)
        vod = detail["list"][0]
        episodes = [e for e in vod.get("vod_play_url", "").split("#") if "$" in e]
        print("  detailContent: %s episodes=%d" % (vod.get("vod_name", "")[:40], len(episodes)))
        player = sp.playerContent(vod.get("vod_play_from", ""),
                                  episodes[0].split("$", 1)[1], [])
        encode(player)
        print("  playerContent: parse=%s url=%s" % (player.get("parse"), player.get("url", "")[:80]))
        assert sp.isVideoFormat(player["url"]) is True
        assert sp.manualVideoCheck() is False
        assert sp.proxy({})[0] == 404
        sp.destroy()
        if not home.get("list") or not episodes or player.get("parse") != 0:
            failed.append(name)
    print("=" * 60)
    print("FAILED: " + ", ".join(failed) if failed else "FONGMI RUNTIME SIM: ALL PASS")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
