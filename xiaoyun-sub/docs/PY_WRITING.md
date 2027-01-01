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

## 多线路 embed 解析（特殊站打法）

2027-01-01 精读 `py/sexempire_marc20.py`（451 行）提炼。适用于详情页
不给直链、只嵌多个第三方播放器 embed 的站。

### 文件头四张表

- `BAD`：广告/占位域名黑名单，列表图、embed、直链三处都过滤。
  **误删教训写进注释**：某域名曾被当广告删掉，结果一批详情无线路；
  实测确认是真线路后移出黑名单并注明日期和证据。
- `ORDER`：线路优先级，按**真机实测**排，不按猜测。
- `LABELS`：域名 -> 线路显示名。
- 别名域名表：同一播放器的镜像域名（301 跳同一 id 的不新增线路，
  只做识别），注释写清实测日期和跳转关系。

### 详情页组线路

1. `_embeds(text)`：先抠站方 JS 里赋值的 embed 地址
   （如 `s2.src = "..."`），抠不到再退到通用
   `(src|data-src)="...embed|player|stream..."` 正则；
   过滤 BAD、空 id（路径以 `/e`、`/embed` 结尾）、去重，
   按 ORDER 排序，最多留 6 条。
2. 每条 embed 展开成**解析线 + 嗅探线**两类：解析线走插件内解析，
   嗅探线 id 加 `sniff:` 前缀，playerContent 见前缀直接
   `parse:1` 交壳子 WebView 嗅（手机出口能过的播放器留这条后路）。
3. 同一播放器的镜像域名互相展开：原域名线 + 镜像线都给，
   命名区分「解析 / 镜像解析」，优先级原站 > 镜像。
4. 线路统一编号命名 `线路1·xxx$地址`，按优先级元组排序后去重；
   一条都没有时给「线路1·详情嗅探$sniff:详情页」兜底，
   命名要和正常线路一致，否则壳子里显示空白。
5. 详情页抓取失败（正文太短）才重试一次；页面完整但无 embed
   不重试，省一轮请求。

### playerContent 分发

```
url 去掉 $ 前缀
sniff: 前缀        -> parse:1 嗅探
已是 m3u8/mp4 直链 -> parse:0
查播放缓存 (TTL 120s, 解析直链带短时 token, 只覆盖立即重播)
候选列表逐个 _dispatch, 第一个成功就返回并写缓存
全失败 -> parse:1 把第一个候选交壳子嗅探 (Referer 带站方域名)
```

`_dispatch(url)` 按域名分发到各播放器解析函数，未知域名走通用
`_resolve`：取 embed 页 -> `_unpack` 解 eval 打包 JS ->
正则抠 m3u8/mp4（过滤 BAD 和测试视频）-> 带 Referer 返回。

### 各播放器解析的共性

- **镜像竞速**：同一播放器两个镜像域名用 ThreadPoolExecutor 并发，
  共享总 deadline（如 8s），先成功先返回，
  `shutdown(wait=False, cancel_futures=True)` 不等输家；
  用户点中的那条排竞速第一位。
- **软/硬门控区分**：页面有挑战标记（Turnstile/403/blocked）
  是硬门控，快速失败不重试，尽快降级嗅探；只是 token 过期/
  空响应是软门控，换新 token 重试（上限 3 次、重试超时递减）。
- **多层解码链**：有的播放器是 JS 跳转 -> JSON 载荷 + 外部 JS
  查表 -> ROT13 -> 去杂质 -> base64 -> 字符移位 -> 反转 -> base64
  -> JSON 取 file。逐层写清、外部查表文件做缓存、递归深度封顶。
- **旁路接口**：流接口对机房出口 withholding 时，试同站的
  下载接口拿直链（按清晰度档位逐个试，302 Location 即直链）。
- 每种解析函数失败都返回 `None` 不抛错，上层换下一条候选。

### 顺带学到的其他招

- `_get` 带缓存 + 重试：状态码 <400 且正文长度过阈值才算成功，
  成功才写缓存。
- 分类页数已知时，把「系列·第N页」展开成 class 列表，
  categoryContent 用 `key:page` 型 type_id 定位，页码夹取范围。
- 搜索总页数从站方分页标记里抠真实值，不用满页猜测
  （一页条数可变时猜测会截断下拉）。
- 列表正则一次抠 href+图+标题+备注，seen 去重，BAD 过滤封面。
