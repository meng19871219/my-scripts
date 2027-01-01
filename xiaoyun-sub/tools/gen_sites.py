#!/usr/bin/env python3
"""生成 121 个自写站源: 综合 99 + 短剧 14 + 动漫 8。

打法: 不找外部站点, 用 Internet Archive 公开 API 的收藏/主题/年份
组合切分出独立站源, 每个站一个 py 文件 (py/sites/<key>.py),
模板来自 py/archive.py (self.net.json 优先, urllib 兜底)。
生成后写 tools/sites_registry.json, build_config.py 读取并入订阅。

组合:
- 综合 99 = 11 类型 x 9 年代 (feature_films 收藏; 个别组合内容太少时
  放宽为全站 subject 检索, 已逐个实测数量)
- 短剧 14 = 2 收藏 (short_films / classic_tv) x 7 类型
- 动漫 8  = animationandcartoons 收藏 x 8 年代
"""
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

GENRES = [("喜剧", "comedy"), ("剧情", "drama"), ("西部", "western"),
          ("恐怖", "horror"), ("爱情", "romance"), ("冒险", "adventure"),
          ("悬疑", "mystery"), ("科幻", "science fiction"), ("战争", "war"),
          ("犯罪", "crime"), ("歌舞", "musical")]
DECADES = [(1920, 1929), (1930, 1939), (1940, 1949), (1950, 1959),
           (1960, 1969), (1970, 1979), (1980, 1989), (1990, 1999), (2000, 2009)]
# feature_films 内数量 <5 的组合, 放宽检索范围 (2027-01-01 逐个实测)
WIDEN = {("western", 1980), ("western", 1990), ("romance", 1980),
         ("mystery", 1990), ("science fiction", 1920),
         ("science fiction", 1990), ("science fiction", 2000),
         ("crime", 1990), ("musical", 2000)}


def definitions():
    sites = []
    for gn, g in GENRES:
        for a, b in DECADES:
            coll = "" if (g, a) in WIDEN else "collection:feature_films AND "
            q = ("mediatype:movies AND %ssubject:(%s) AND year:[%d TO %d]"
                 % (coll, g, a, b))
            sites.append(("综合", "%s·%d年代" % (gn, a), q))
    for cn, c in [("经典短片", "short_films"), ("早期剧集", "classic_tv")]:
        for gn, g in [("剧情", "drama"), ("喜剧", "comedy"), ("西部", "western"),
                      ("悬疑", "mystery"), ("爱情", "romance"),
                      ("冒险", "adventure"), ("家庭", "family")]:
            q = "mediatype:movies AND collection:%s AND subject:(%s)" % (c, g)
            sites.append(("短剧", "%s·%s" % (cn, gn), q))
    for a, b in DECADES[:8]:
        q = ("mediatype:movies AND collection:animationandcartoons "
             "AND year:[%d TO %d]" % (a, b))
        sites.append(("动漫", "动画·%d年代" % a, q))
    return sites


PREFIX = {"综合": "zonghe", "短剧": "duanju", "动漫": "dongman"}


def main():
    template = open(os.path.join(ROOT, "py", "archive.py")).read()
    out_dir = os.path.join(ROOT, "py", "sites")
    os.makedirs(out_dir, exist_ok=True)
    counters = {}
    registry = []
    for category, name, q in definitions():
        counters[category] = counters.get(category, 0) + 1
        key = "%s_%02d" % (PREFIX[category], counters[category])
        s = template
        s = re.sub(r'"""小芸订阅 · Internet Archive 公版影视.*?"""',
                   '"""小芸订阅 · %s %s\n\n'
                   "数据源: Internet Archive 公开 API, 查询: %s\n"
                   "由 tools/gen_sites.py 生成, 接口同 py/archive.py\n"
                   '"""' % (category, name, q),
                   s, count=1, flags=re.S)
        s = s.replace('return "小芸·公版影视"', 'return "小芸·%s"' % name)
        cat_block = ('    CATEGORIES = [\n'
                     '        {"type_id": "all", "type_name": "全部",\n'
                     '         "q": "%s"},\n'
                     "    ]" % q)
        s = re.sub(r"    CATEGORIES = \[.*?\n    \]", cat_block, s,
                   count=1, flags=re.S)
        with open(os.path.join(out_dir, key + ".py"), "w") as f:
            f.write(s)
        registry.append({"key": key,
                         "name": "🍟[%s]%s" % (category, name),
                         "py": "sites/%s.py" % key,
                         "category": category})
    with open(os.path.join(ROOT, "tools", "sites_registry.json"), "w") as f:
        json.dump(registry, f, ensure_ascii=False, indent=1)
    print("generated:", counters, "total", len(registry))


if __name__ == "__main__":
    main()
