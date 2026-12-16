# 全球商用车情报监测

[进入网站](https://evan115726.github.io/global-cv-monitor/) · [轻量阅读](https://evan115726.github.io/global-cv-monitor/lite.html) · [公开数据](https://evan115726.github.io/global-cv-monitor/data/news.json)

按新闻发布日期查看中国企业海外布局、海外市场和产业生态动态。点开资讯可查看事件日期与原文链接，未确认的事件日期单独标注。收藏保存在当前浏览器。

## 数据与发布

- 主站负责采集、核验和去重，GitHub Pages 提供独立阅读副本。北京时间每天 09:47、21:47 计划检查[公开数据源](https://cv-global-radar.vocal-vale-1436.chatgpt.site/data/news.json)。运行可能延迟。
- 定时同步会核对上一版完整存档，无新增则不发布。原站外部链接仅在点击时打开。可在 Actions 内手动运行 Publish CV Monitor。长期无仓库活动时请检查 GitHub 的定时工作流是否仍启用。
- 本地使用 Python 3.12 和 Node.js 22 以上，运行 `python3 pipeline/sync.py` 拉取并校验数据，或用 `python3 pipeline/build.py` 从已有数据构建。网页输出到 public 目录。运行 `python3 -m http.server 8080 --directory public` 后访问本机 8080 端口。
- 数据见 web/data，缩略图存于 web/photos.json。网页样式、脚本和数据均可在本地使用。原文及配图权利归各来源，地图使用 Natural Earth 数据。

## 专题入口

- [出海地图](https://evan115726.github.io/global-cv-monitor/#map) 支持按中国商用车企业、国家及事件筛选。点按聚合标记可放大，选择国家后可查看对应的报道。地图展示有公开资料的业务活动，标记是国家示意位置。签约、建厂规划、投产、发运和交付以具体报道为准。
- [政策法规](https://evan115726.github.io/global-cv-monitor/#policy) 可按市场、产品和文件发布时阶段筛选。历史记录不代表现行政策，申报或合规时请复核主管部门的最新文件。
- 历史库从2024年开始选录。主站每日两次检查近30天的公开报道，优先审核近72小时新增，首次发布日期决定排序。只有核验过且能确认具体国家的中企活动才会标在地图上。
