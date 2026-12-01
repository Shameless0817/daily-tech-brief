# Daily Tech Brief · 技术早报

每天从 arXiv 计算机体系结构论文、Hugging Face 博客和 vLLM 正式版发布记录里，挑出最多 5 条值得读的动态。打开本地阅读页，就能按硬件、LLM 或 Infra 筛选，查看一条消息为什么入选，再跳到原文。

A daily digest of hardware, LLM and infrastructure updates. The reader and offline demo run on the Python standard library.

## 跑出第一份早报

准备 Git 和 Python 3.11 或 3.12。在终端运行以下三行。如果你的 Python 命令叫 `python3`，请将最后一行的 `python` 换为 `python3`。

```sh
git clone https://github.com/Shameless0817/daily-tech-brief.git
cd daily-tech-brief
python brief.py --demo
```

用浏览器打开 **`out/演示早报.html`**。默认会看到 4 条合成动态。展开第一条 AtlasCache 的「原文与入选依据」，可以看到模型发布和论文被合并成一条，两份来源链接都保留在页面上。克隆完成后，这个演示可以断网运行。

![离线演示的第一条 AtlasCache 动态，展开后可见关联的论文链接、匹配的关键词和已读按钮](docs/demo-preview.png)

## 读今天的动态

在同一目录运行以下命令，再用浏览器打开 **`out/早报.html`**。

```sh
python brief.py
```

实时采集需要联网。默认使用 MyMemory 翻译入选条目的公开标题和原文节选，并参考 Hacker News 分数排序。阅读页保留最近 30 期，点击「阅读原文」会在当前浏览器标记已读。你可以在本机配置中调整关键词、改用原文或本地模型。[配置说明](docs/settings.md)

| 接下来想做什么 | 从哪里开始 |
| --- | --- |
| 查看正在跟踪的一手来源 | [arXiv cs.AR](https://rss.arxiv.org/rss/cs.AR) · [Hugging Face](https://huggingface.co/blog/feed.xml) · [vLLM Releases](https://github.com/vllm-project/vllm/releases) |
| 每天早上在自己的 Microsoft 365 邮箱收一份早报 | [在 Windows 设置邮件提醒](docs/windows-email.md) |
| 用固定输入验证新来源、排序或去重规则 | [贡献指南](CONTRIBUTING.md) |
| 查看自动化测试或复用代码 | [GitHub Actions](https://github.com/Shameless0817/daily-tech-brief/actions/workflows/test.yml) · [MIT 许可证](LICENSE) |
