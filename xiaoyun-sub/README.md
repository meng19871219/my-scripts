# 小芸订阅 🍟

我们自己写的 TVBox / FongMi 订阅：站源 py 自己写，配置自己生成，token 自己管。

## 订阅地址

生成后把地址填进播放器的配置地址栏（token 在文件名里，别外传）：

```
https://cdn.jsdelivr.net/gh/meng19871219/my-scripts@main/xiaoyun-sub/sub/<token>.json
```

备用（raw）：

```
https://raw.githubusercontent.com/meng19871219/my-scripts/main/xiaoyun-sub/sub/<token>.json
```

> GitHub 是静态托管，校验不了 `?token=` 参数，所以 token 做在文件名里：
> 不知道完整文件名就猜不到地址。仓库是公开的，能浏览仓库的人能看到文件名，
> 这层是防猜、防随手转发，不是真鉴权。要真鉴权（服务端校验 token），
> 下一步在前面加一层 Cloudflare Worker 校验后再转发 GitHub 内容。

## 现在的站源

| 站 | py | 数据源 |
|---|---|---|
| 公版影视 | `py/archive.py` | Internet Archive 公开 API（公版收藏） |
| NASA影像 | `py/nasa.py` | images-api.nasa.gov（NASA 公版影像） |
| 开放视频 | `py/commons.py` | Wikimedia Commons 公开 API（开放授权） |
| 综合影视 | `py/general.py` | Internet Archive 公版电影按类型分（喜剧/西部/恐怖/科幻/纪录） |
| 短剧短片 | `py/shortdrama.py` | Internet Archive 短片与早期电视收藏 |
| 经典动漫 | `py/anime.py` | Internet Archive 动画/卡通收藏 |
| 综合99 / 短剧14 / 动漫8 | `py/sites/*.py`（121 个） | `tools/gen_sites.py` 生成：类型×年代、收藏×类型组合切分，逐个实测有内容 |

每个 py 都是独立文件（播放器按 URL 单独加载），实现
`homeContent / categoryContent / searchContent / detailContent / playerContent`，
网络走蜂蜜/FongMi 新运行时的 `self.net.json`（对照 `meng19871219/TV` 的
`chaquo/src/main/python/base/spider.py`：基类没有 `fetch`，App 在 init 前注入 `net`）；
本地/旧壳子没有 `net` 时自动降级用 urllib，方便本地实测。
配置里不放 `csp_` 站，避免没有 spider jar 时加载失败。

## 加站 / 改站

1. 在 `py/` 下写新爬虫（照现有三个的骨架改数据源即可）
2. 在 `tools/build_config.py` 的 `SITES` 注册表加一行
3. 跑实测：`python3 tests/test_spiders.py` 和 `python3 tests/test_fongmi_runtime.py`（模拟蜂蜜运行时调用，新站记得加进测试清单）
4. 重新生成配置：`python3 tools/build_config.py`
5. 推送到 GitHub，播放器里刷新配置即可，订阅地址不变

## 换 token

```bash
XIAOYUN_TOKEN=xy_新token python3 tools/build_config.py
```

生成器会自动删掉旧 token 的配置文件。推送后旧订阅地址失效，
新地址重新填进播放器。`.token` 文件只存本地，不进仓库。

## 配置里学了什么、改了什么

骨架参考了蝴蝶影视那套的写法（notice / rules / doh / flags / ijk /
parses / sites / lives + 末尾零宽水印 `_wm`），但站源、解析、直播源
全部是我们自己的，不抄他的。他的毛病我们避开了：类型统一用数字、
DoH 地址拼写正确、解析不堆重复项。
