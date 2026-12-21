# 全球商用车情报监测

[进入网站](https://evan115726.github.io/global-cv-monitor/) · [轻量阅读](https://evan115726.github.io/global-cv-monitor/lite.html) · [公开数据](https://evan115726.github.io/global-cv-monitor/data/news.json)

按新闻发布日期查看中国企业海外布局、海外市场和产业生态动态。点开资讯可查看事件日期与原文链接，未确认的事件日期单独标注。收藏保存在当前浏览器。

## 数据与发布

- 主站负责采集、核验和去重，GitHub Pages 提供独立阅读副本。北京时间每天 09:47、21:47 计划检查[新闻库](https://cv-global-radar.vocal-vale-1436.chatgpt.site/data/news.json)与[基地及法规档案](https://cv-global-radar.vocal-vale-1436.chatgpt.site/data/guides.json)。运行可能延迟。
- 定时同步会核对上一版完整存档，内容无变化则不发布。原站外部链接仅在点击时打开。可在 Actions 内手动运行 Publish CV Monitor。长期无仓库活动时请检查 GitHub 的定时工作流是否仍启用。
- 本地使用 Python 3.12 和 Node.js 22 以上，运行 `python3 pipeline/sync.py` 拉取并校验数据，或用 `python3 pipeline/build.py` 从已有数据构建。网页输出到 public 目录。运行 `python3 -m http.server 8080 --directory public` 后访问本机 8080 端口。
- 数据见 web/data，缩略图存于 web/photos.json。网页样式、脚本和数据均可在本地使用。原文及配图权利归各来源，地图使用 Natural Earth 数据。

## 专题入口

- [IAA立法追踪](https://evan115726.github.io/global-cv-monitor/iaa.html) 独立交互专题，包含可筛选立法时间轴、事件详情、核心条款、商用车影响及官方文件入口。时间轴区分事件日期与发布日期，委员会提案、议会立场、理事会授权、三方谈判及正式生效不可混写。

- [出海地图](https://evan115726.github.io/global-cv-monitor/#map) 按企业、国家、产品、生产方式和进度筛选海外制造项目。点按数字放大并选择项目，可查看当地合作方、组装工艺、产品、投产记录及来源。坐标按所在城市或工业园区示意。
- [国别指南](https://evan115726.github.io/global-cv-monitor/#policy) 可选择两个市场对比商用车准入、运营和收费要求。核对日期见页面，具体合规请查看主管部门原文。
- [政策动态](https://evan115726.github.io/global-cv-monitor/#policy/news) 单独展示最新立法和监管进展。点开详情可复制地址分享该则新闻。
- 新闻按原始发布日期排序，首次报道与事件发生日分别记录。网站功能随源码版本发布，日常新闻与档案更新由上述定时任务同步。
