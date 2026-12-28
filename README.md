# 全球商用车情报监测

[进入网站](https://evan115726.github.io/global-cv-monitor/) · [轻量阅读](https://evan115726.github.io/global-cv-monitor/lite.html) · [公开数据](https://evan115726.github.io/global-cv-monitor/data/news.json)

按新闻发布日期查看中国企业海外布局、海外市场和产业生态动态。点开资讯可查看事件日期与原文链接，未确认的事件日期单独标注。收藏保存在当前浏览器。

## 数据与发布

- GitHub Pages 是正式主站。以本仓库 main 分支为准，新闻、制造项目、国别法规和 IAA 专题随同一提交发布。备用站只接收核验后的新闻增量，无法影响主站构建。
- 定时采编任务于北京时间每天 08:17、20:17 运行，按 [UPDATE.md](UPDATE.md) 扫描、审核、去重。无新内容就不改动源文件。main 分支更新后，Publish CV Monitor 自动校验并发布。
- GitHub Actions 另于北京时间每天 09:47、21:47 计划检查线上档案。发布前比对新闻、项目、国别指南和 IAA 历史，拒绝历史缺失和日期回退。定时检查无差异时跳过发布。也可在 Actions 中对 main 手动运行，权限和原排期保持不变。
- 本地使用 Python 3.12 和 Node.js 22 以上，运行 `python3 pipeline/sync.py` 从本仓库校验并构建，输出到 public 目录。运行 `python3 -m http.server 8080 --directory public` 后访问本机 8080 端口。采集依赖另见 UPDATE.md。
- 数据见 web/data，缩略图存于 web/photos.json。网页样式、脚本和数据均可在本地使用。原文及配图权利归各来源，地图使用 Natural Earth 数据。

## 扫描与历史补录

- 近期扫描覆盖 9 个区域，配置了 130 个入口、16 种语言。不同入口可能来自同一出版机构。15 个入口另用站内公开接口轮换检索。先去重，再按区域与来源轮选，单轮最多读取 320 篇近期原文。最近 72 小时优先，30 天内查漏。
- 欧盟 TED 公共采购公告和印度 CPPP 首页招标另列，保存在本机，不计入新闻篇数。GeM 及需交互查询的门户由采编补查。每轮查看本地覆盖报告、失败入口和补查清单。
- 历史档案从 2015 年起分批补录。41 个按月检索的公开档案与 2 个分页新闻库按北京时间上下午轮换，每个入口每轮最多抽取 2 篇。各源起始年以公开档案为限，不能从收录量推算行业活动总量。
- 在安装依赖后执行 `python3 pipeline/collect.py` 即可扫描两类候选。只看近期可用 `--recent-only`。指定旧月份可单独运行 `python3 pipeline/archive.py --month 2017-09`，仅替换本地历史候选和对应扫描报告。具体采编流程见 [UPDATE.md](UPDATE.md)。
- 自动采集只生成待审核资料，不会发布未经核实的内容。无需付费数据接口。正式站与备用站的历史窗口独立。

## 专题入口

- [IAA立法追踪](https://evan115726.github.io/global-cv-monitor/iaa.html) 独立交互专题，包含可筛选立法时间轴、事件详情、核心条款、商用车影响及官方文件入口。时间轴区分事件日期与发布日期，委员会提案、议会立场、理事会授权、三方谈判及正式生效不可混写。

- [出海地图](https://evan115726.github.io/global-cv-monitor/#map) 按企业、国家、产品、生产方式和进度筛选海外制造项目。点按数字放大并选择项目，可查看当地合作方、组装工艺、产品、投产记录及来源。坐标按所在城市或工业园区示意。
- [国别指南](https://evan115726.github.io/global-cv-monitor/#policy) 可选择两个市场对比商用车准入、运营和收费要求。核对日期见页面，具体合规请查看主管部门原文。
- [政策动态](https://evan115726.github.io/global-cv-monitor/#policy/news) 单独展示最新立法和监管进展。点开详情可复制地址分享该则新闻。
- 新闻按原始发布日期排序，首次报道与事件发生日分别记录。页面功能和已核验的内容均以主站发布版本为准。

## 新闻阅读与检索

- 首页默认使用紧凑列表。切换至「带摘要」可查看首句、配图和原文入口。显示偏好与新闻收藏分别保存在当前浏览器。桌面详情支持右栏选文和键盘左右键切换，手机与电脑均可用上一篇、下一篇在当前结果内连续阅读。
- 「收录分布」按原文发布日期统计，按年份或月份筛选。查看分布时暂时忽略日期限制，保留其余新闻筛选。空白月份仅代表没有匹配的报道。
- 「最新动态」搜索框同时查找新闻、企业档案、制造项目、渠道、国别指南和 IAA 专题入口。其他栏目先在当前栏目检索，再按「搜全站」或回车切换。可用 `#find?q=NOVUS` 打开检索页。项目通过专题编号关联时标明「关联项目」，不据此推断合作关系。筛选面板只影响新闻。

## 档案与浏览器回归

- 企业目录 `#company`，市场视图示例 `#company/byd/阿塞拜疆`、`#company/sinotruk/奥地利`、`#company/chery`。收录记录不代表企业业务全貌。制造项目 `#project/项目ID` 与原有 `#map/项目ID` 双向访问。渠道筛选入口为 `#channels`。
- 企业、专题、时间轴与渠道依据见 `web/data/industry.json`，由 `pipeline/industry.py` 校验。新闻研判仍写入 `web/data/insights.json`。保留现有新闻 ID 和收藏键。
- 安装采编依赖后执行 `python3 -m unittest discover -s tests`、`python3 pipeline/sync.py`。可在单独的测试环境安装 Python Playwright 与 Chromium，执行 `python3 tests/browser_industry.py`。可选环境变量 CHROMIUM_PATH 指向本机浏览器。此脚本只在本地打开构建结果，不触发发布。
