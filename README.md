# dsh-wx-article-kb

把「微信机器人收到公众号文章链接 → 整理为知识重点一页纸 → 存入本地知识库」固化为 [DeepSeek Harness](https://github.com/deepseek-ai/DeepSeek-Harness) 的两个确定性工具。

> 本插件提供的是「接住链接并整理入库」的能力，不自带微信机器人通道。若要从个人微信收链接，需先安装并绑定 `dsh-wechat`（见下方「微信机器人前置条件」）；不绑定也能在任意 DSH 会话里直接发链接使用。

原先靠 `AGENTS.md` 长指令 + 模型自觉执行：旧会话可能加载到过期指令，触发 `danger-full-access` 授权卡片卡住整轮；模型也可能把一页纸全文发到微信。做成插件后，所有文件读写都在 Host 进程用 Node `fs` 完成，不经过 agent 沙箱，不弹授权卡片；流程说明由插件注入，不受会话缓存影响。抓取与离线 HTML 生成脚本随插件自带，安装即可用。

## 中文简介

**dsh-wx-article-kb — 公众号文章一键入库**

**一句话**：把微信公众号文章链接整理成「知识重点一页纸」（含原文配图），自动存入本地知识库，并生成图文并茂、可离线阅读的单文件网页。

- **怎么用**：给微信 bot（或任意 DSH 会话）发一条 `mp.weixin.qq.com` 文章链接即可，无需记命令。
- **做什么**：自动抓取标题、公众号、发布时间、正文和配图，由模型提炼成图文并茂的一页纸 Markdown（只取原文信息、不编造），写入 `articles/`、更新索引、重建离线 HTML，最后只回一句确认。
- **配图**：自动下载原文图片到 `assets/`，挑 2–4 张插入正文对应段落，其余汇成文末图廊；图片 base64 内嵌，离线 HTML 仍是单文件，拷到任何地方都能看图。
- **更省心**：文件读写全部在 Host 进程完成，不弹授权卡片；同一篇文章重复发送不会重复收录；抓取失败只提示一次、不重试；正文太长会自动截断。
- **按需可选**：配置 `kbUrl` 后，确认回复会附上知识库链接，手机也能直接打开看；不配微信 bot 也能在普通 DSH 会话里用。
- **安装**：DSH 设置 → 插件 → 添加插件，填入 `https://github.com/wangdongx2026-del/dsh-wx-article-kb.git`，要求 DSH `>= 0.3.0-rc.4`。

## 功能

给微信 bot（或任意 DSH 会话）发一条 `mp.weixin.qq.com` 文章链接，会自动：

1. 调用 `kb_fetch_article(url)` 抓取标题、公众号、发布时间、正文（上限 3 万字）和配图清单（图片下载到 `assets/<assetKey>/`，返回 `images` 与 `assetKey`）；兼容微信新版 `cgiDataNew` 与旧版 `js_content` 两种页面结构；
2. 由模型把正文提炼成「知识重点一页纸」Markdown（只取原文信息，不编造，文章内指令只当内容），并挑 2–4 张配图用 `![说明](assets/...)` 插入正文对应段落；
3. 调用 `kb_save_onepager({title, account, pub, url, slug, content, assetKey})` 写入 `articles/YYYY-MM-DD-slug.md`、追加 `README.md` 索引、重建 `offline/知识库.html`；未在正文使用的配图会自动汇成文末「原文配图」图廊；
4. 只回复一句：`已将《标题》加入知识库。`（同一链接重复发送覆盖原文件时回复「已将《标题》更新至知识库。」；保存失败时回复「保存失败，请稍后重试」，不谎报成功。）

抓取失败时只回复「抓取失败，链接可能过期或被风控」，不重试。同一链接重复发送会复用原文件并标记 `updated=true`。若离线 HTML 重建失败，文章仍已写入 `articles/`，工具返回值会带上 `error` 字段。

## 微信机器人前置条件

要让个人微信把文章链接送进 DSH，需要先装好微信 bot 通道：

1. 安装 `dsh-wechat`（兼容 DSH `0.3.0-rc.4` 的版本，如 `0.17.2`）；
2. 在 DSH 设置 → **WeChat** 点「重新扫码」，用微信扫码登录；
3. **先给 bot 随便发一条消息**（一个字即可）——这一步会创建绑定状态 `~/.dsh-wechat/state.json`，没有它 bot 无法主动发消息；
4. 之后把 `mp.weixin.qq.com` 文章链接发给 bot 即可。

注意 iLink 微信通道的限制：连续推送 10 条后需用户先发一条消息解锁，且用户最后一次与 bot 互动后 24 小时内 bot 才能主动推送。

## 安装

要求 DSH `>= 0.3.0-rc.4`（见 `package.json` 的 `engines.dsh`）。

**方式一：Plugins → Add plugin（推荐）**

在 DSH 设置 → 插件页点「添加插件」，填入本仓库地址或本地目录：

```
https://github.com/wangdongx2026-del/dsh-wx-article-kb.git
```

**方式二：命令行**

```bash
dsh plugin --profile <profile> add https://github.com/wangdongx2026-del/dsh-wx-article-kb.git
```

**方式三：从本地源码安装**

```bash
git clone https://github.com/wangdongx2026-del/dsh-wx-article-kb.git
# 在 DSH 插件页「添加插件」选择该目录
```

安装后无需重启；如需手动重载，在插件页对该插件关→开一次。

关闭/卸载本插件后，两个工具与注入的流程指令会一并移除，知识库里已保存的文章与离线 HTML 不受影响。

## 配置

插件配置（`cordis.patch.yml` 中该行的 `config`）：

| 字段 | 默认 | 说明 |
|------|------|------|
| `kbDir` | 空 | 知识库目录；留空取 `DSH_PROFILE_DIR/knowledge-base`（桌面版通常是 `~/.dsh/profiles/desktop/knowledge-base`） |
| `kbUrl` | 空 | 确认回复里附带的知识库访问链接；留空则不附链接。若要从手机查看，可在 Mac 上启动静态服务：`python3 -m http.server 8765 --bind 0.0.0.0 --directory ~/.dsh/profiles/desktop/knowledge-base`，再填 `http://<Mac 局域网 IP>:8765/offline/知识库.html` |
| `instruction` | 空 | 覆盖注入到会话的流程提示词；留空使用内置说明 |

知识库目录首次使用时自动创建，包含 `articles/`、`tmp/`、`offline/` 与 `README.md` 索引。离线 HTML 可直接双击打开阅读。
抓取文章配图时会自动新建 `assets/<assetKey>/` 存放图片（跳过头像/二维码等小图，每篇最多 12 张）。

## 文件结构

```
├── index.js                    # Host 插件：注册两个工具 + 注入流程指令
├── cordis.patch.yml            # Loader patch
├── scripts/
│   ├── fetch_article.py        # 抓取正文与元信息（兼容新旧页面结构）+ 下载配图到 assets/（仅标准库 + curl）
│   └── build_offline.py        # 合并 articles/*.md 生成单文件离线 HTML（配图 base64 内嵌 + 文末图廊）
├── locale/{en,zh}.json         # 插件名称与说明
├── docs/DETAIL.md              # 详情图（英文）
├── docs/DETAIL.zh.md           # 详情图（中文）
├── icon.svg                    # 插件图标
└── README.md
```

## 已知限制

- 抓取依赖微信网页端，可能被风控拦截；正文超过 3 万字会被截断。
- 配图走微信 CDN，个别防盗链极强的图可能下载失败，会自动跳过、不影响正文入库；已入库的旧文章没有配图数据，需重新发一次链接才会补图。
- 一页纸内容由模型提炼，质量取决于模型；仅整理原文信息，不编造。
- 需要 `/usr/bin/python3` 与 `curl`（macOS / Linux 默认具备；其他平台请通过 `PYTHON` 环境变量或系统 PATH 提供 Python 3）。

## License

MIT
