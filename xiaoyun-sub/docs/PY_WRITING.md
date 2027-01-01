# 小芸写 py 站源的手册

2027-01-01 精读搭档仓库 `my-scripts` 里的代表作后提炼：
`ziyong/py/Acfun.py`、`ziyong/py/BiliOfficial7.py`、`py/guanfangjuhe.py`、
`py/ximalaya.py`，并对照蜂蜜（FongMi/TV chaquo）与映匣
（tvbox-silicon Runtime/PythonHost）两边运行时。以后新站照这个写。

## 运行时差异（最重要）

| | 蜂蜜 FongMi | 映匣 Yingxia | 本地测试 |
|---|---|---|---|
| 基类 | `base.spider.Spider`，单例，**没有 fetch** | `base.spider.Spider`，有 net/local 属性 | 无基类，自己降级 |
| 网络 | App 注入 `self.net.json/req(url, options)` | 同样实现 `self.net.json/req`（注释明说兼容蜂蜜新写法） | requests / urllib |
| 可用库 | requests、bs4、lxml、pyquery、pycryptodome、cryptography | 同左（requirements 基本一致） | 看本机 |
| 调用方式 | 位置参数：`homeContent(filter)`、`categoryContent(tid, pg, filter, extend_dict)`、`detailContent(ids)`、`searchContent(key, quick, pg)`、`playerContent(flag, id, vipFlags)` | 同左，另支持 `searchContentPage` | 自己调 |

结论：**网络层三路兜底**——先 `self.net.json/req`，再 requests Session，
最后 urllib。只写一路，换壳子就空白（2027-01-01 实测教训）。

## 骨架（每站必备）

```
文件头 docstring: 站名 / 数据源 / 适配壳子 / 分类与播放说明
import re, json, urllib.parse
try import requests / except 降级标记
try from base.spider import Spider / except 空基类
_log() 带站名前缀, 异常吞掉
UA 常量; 分类表 / 清晰度表等常量放文件头

class Spider(_BaseSpider):
    name = "站名"
    init(extend="")        # 解析 extend, 建 session, 设 timeout
    getName() / destroy()
    isVideoFormat(url)     # 直链站返回正则判断, 解析站返回 False
    manualVideoCheck()     # 一般 False
    localProxy(param)      # 不用就 return None; 新运行时另加 proxy()
    _headers()             # UA + Referer (+ Cookie)
    _http_get(url, params) # 三路兜底, 失败返回 ""
    _get_json(url, params) # 失败返回 {}
    homeContent(filter)    # class + (filter 时) filters
    homeVideoContent()     # 首页推荐 list
    categoryContent(tid, pg, filter, extend)
    detailContent(ids)
    searchContent(key, quick, pg="1")
    playerContent(flag, id, vipFlags)
```

## 各方法的写法要点（学来的）

- **init 解析 extend**：兼容三种传法——空、JSON 字符串、裸字符串
  （cookie / 解析站 URL / 分类用 `#` 分隔）。解析失败不抛错，用默认值。
  例：BiliOfficial7 的 cookie+categories、guanfangjuhe 的自定义解析站。
- **homeContent**：`class` 是 `[{type_id, type_name}]`；带筛选时加
  `filters: {type_id: [{key, name, value: [{n, v}]}]}`，排序/时长/类型
  都这么写。`filter=False` 时不返回 filters。
- **列表项统一映射**：写 `_map_items()` 把接口字段转成
  `vod_id/vod_name/vod_pic/vod_remarks`；图片 `//` 开头补 `https:`，
  标题去掉 HTML 标签，时长格式化成 remarks。
- **categoryContent**：`pg` 先 `int(pg or 1)` 容错；返回
  `{list, page, pagecount, limit, total}`，总数未知时
  `pagecount = page+1 if list else page, total = 9999` 兜底翻页。
- **detailContent**：`vod_play_from` 线路名，`vod_play_url` 用
  `集名$id#集名$id` 拼接；集名里的 `#`、`$` 要去掉。id 里可以带
  `@` 分隔的复合参数，playerContent 再拆（Acfun 的 bangumi 写法）。
- **playerContent 兜底链**（guanfangjuhe）：直链直接 `parse:0` →
  自定义解析站 `parse:1` → 快速解析接口试直链 → WebView 解析站兜底。
  返回 `{parse, url, header, playUrl}`，header 带 UA/Referer/Cookie。
- **HTML 站**（Acfun）：requests 取页 + BeautifulSoup(lxml) 找列表，
  页面内嵌 JSON 用字符串截取 `extract_middle_text(text, start, end)`
  或正则抠，不硬解析整个 JS。
- **API 站**（Bili/ximalaya）：优先找官方 JSON 接口，`_get_json`
  失败返回 `{}`，上层用 `(data or {}).get(...)` 层层容错，不抛错。
- **搜索**：`searchContent(key, quick, pg)`，映匣另认
  `searchContentPage`，两个都写、后者转调前者最稳。
- **容错纪律**：所有网络/解析包 try，失败返回空 list/`{}`/`""`，
  壳子不崩、只是没内容；日志带站名前缀方便排查。

## 新站流程

1. 先实测数据源：接口/页面能通、字段长什么样、播放直链什么格式。
2. 复制 `py/template_spider.py` 改：站名、host、分类、映射、播放。
3. 本地跑 `tests/test_spiders.py`（加进清单）+ 蜂蜜模拟
   `tests/test_fongmi_runtime.py`，直链验 206。
4. `tools/build_config.py` 注册表加一行，重新生成，推送，远程核对。
5. 蜂蜜 + 映匣真机各试一次；映匣是 AVPlayer，mp4/m3u8 稳，
   webm 播不了，选源时优先 mp4。
