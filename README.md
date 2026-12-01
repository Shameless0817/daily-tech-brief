# Daily Tech Brief · 技术早报

把硬件架构、LLM 和基础设施的公开动态整理成每天最多五条的中文阅读页。每条保留来源、发布日期、入选依据和原文链接。适合想跟进论文、模型和推理框架，又希望自己控制选题的人。

Daily Tech Brief turns architecture papers, model releases and inference-infrastructure updates into a short daily digest. The offline demo and tests use only the Python standard library.

## 先跑一份可复现的早报

准备 Git 和 Python 3.11 或 3.12，在终端运行以下命令。若系统里使用 `python3`，把命令中的 `python` 换成 `python3`。

```sh
git clone https://github.com/Shameless0817/daily-tech-brief.git
cd daily-tech-brief
python brief.py --demo
```

用浏览器打开 `out/演示早报.html`。默认会看到 **4 条**合成动态。展开 AtlasCache 的“原文与入选依据”，可以看到论文和模型发布合并在同一条。演示使用仓库内的订阅样例、固定的 UTC 时钟和内存数据库，断网也能运行。

## 生成今天的真实早报

```sh
python brief.py
```

打开 `out/早报.html`。程序读取 arXiv 的 cs.AR 订阅、Hugging Face 博客和 vLLM 正式版发布记录，结合关键词、新鲜度和可选的 Hacker News 分数挑选动态。点击原文会保存已读状态。阅读页可以切换最近 30 期，采集和投递记录保存在 `out/data/`。更换输出目录可使用 `--directory`。

默认会将入选条目的公开标题和原文节选发给 MyMemory 翻译，翻译不可用时保留原文。若希望只读原文或使用本机 Ollama，请调整下方设置。[arXiv 订阅](https://rss.arxiv.org/rss/cs.AR) · [Hugging Face 订阅](https://huggingface.co/blog/feed.xml) · [vLLM Releases](https://github.com/vllm-project/vllm/releases)

## 调整兴趣与摘要

把 [settings.example.json](settings.example.json) 复制为同目录的 `settings.json`。本机设置会覆盖默认值，文件已加入 Git 忽略列表。下面是一份仅覆盖三个选项的可用配置。

```json
{
  "interests": ["RISC-V", "memory", "FPGA"],
  "max_items": 2,
  "summary": "original"
}
```

再运行 `python brief.py --demo`，演示页会变为 2 条。实时采集支持 `original`、`translate` 和 `ollama` 三种摘要模式。选择 `ollama` 时，将 `ollama_model` 设为已在本机安装的模型名，程序会连接 `127.0.0.1:11434`。将 `community_signal` 设为 `false` 可关闭 Hacker News 查询。

## 每天在 Windows 收邮件

阅读页可用 Python 直接生成。Windows 用户可以用任务计划程序，通过自己的 Microsoft 365 邮箱给自己发早报。需要 PowerShell 7.4 或以上版本、可运行的 `python` 命令，以及允许授予发信权限的 Microsoft 账户。

1. 在本机 `settings.json` 填写 `mailbox`，将 `daily_time` 设为所需本地时间，例如 `09:00`。
2. 在仓库根目录的终端运行以下命令。根据本机授权窗口的提示，在微软页面输入设备码并授权 `Mail.Send`。首次授权会在当前用户下安装 Microsoft Graph 认证模块。

   ```powershell
   pwsh -File ./launch.ps1 -Action authorize
   ```

3. 安排任务并查看下次运行时间。

   ```powershell
   pwsh -File ./launch.ps1 -Action schedule
   pwsh -File ./launch.ps1 -Action status
   ```

任务名为 `DailyTechBrief`，会在当前 Windows 用户的登录会话运行。修改时间后重新执行 `schedule`。若登录窗口超时，重新执行 `authorize` 获取新的设备码。组织要求管理员批准时，本地阅读页仍可使用。要停止提醒，可在 Windows 任务计划程序中禁用 `DailyTechBrief`。

## 改进入选结果

通过离线测试后即可提交 Pull Request。贡献指南提供了用同一组输入比较排序、扩展来源和验证去重的方法。[贡献指南](CONTRIBUTING.md) · [MIT 许可证](LICENSE)
