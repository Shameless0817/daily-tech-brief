# 自定义早报

程序先读取仓库的默认配置，再用同目录的 `settings.json` 覆盖其中的同名字段。可以直接新建 `settings.json`，只写想改的几项。这个文件已加入 Git 忽略列表。[默认配置](../settings.example.json)

下面这份配置关注 RISC-V 和内存，每天最多选两条。

```json
{
  "interests": ["RISC-V", "memory"],
  "max_items": 2,
  "summary": "original"
}
```

在仓库根目录运行 `python brief.py --demo`，重新打开 `out/演示早报.html`，可看到 2 条样例。离线演示固定使用原文。要查看摘要模式的效果，运行 `python brief.py` 并打开 `out/早报.html`。

| 字段 | 默认值 | 作用 |
| --- | --- | --- |
| `interests` | 10 个关键词，包括 GPU、FPGA、RISC-V | 填写字符串数组。标题命中比简介命中加分更多。`GPU` 可匹配 `GPUs`，`KV cache` 可匹配 `KV-cache`。重复配置这些等价写法时只加一次分，入选依据显示第一种写法。 |
| `max_items` | `8` | 每期最多入选几条，接受 1 至 8 的整数。 |
| `track_engineering_agents` | `false` | 设为 `true` 后，除常规来源外还会采集 [Cadence AI](https://community.cadence.com/cadence_blogs_8/b/artificial-intelligence/rss)、[AWS Cloud Operations](https://aws.amazon.com/blogs/mt/feed/) 和 [arXiv cs.SE](https://rss.arxiv.org/rss/cs.SE)。根据标题、简介中的工程任务识别 Agent for Chip（如 RTL 生成、验证）和 Agent for Infra（如生产故障诊断、集群调度）。有符合条件的新事件时，在硬件和 Infra 各自的选稿中优先覆盖，沿用每期总条数和去重规则。 |
| `exclude_classic_rnns` | `false` | 设为 `true` 后，在排序前跳过以 LSTM、GRU 或明确标为经典 RNN 的模型为主体的动态。程序检查英文标题和摘要中的研究目标，允许其他模型使用这些架构作为对比基线。 |
| `summary` | `"translate"` | `translate` 用 MyMemory 翻译公开标题和节选，`original` 保留原文，`ollama` 调用本地模型写中文摘要。 |
| `ollama_model` | 空字符串 | 选择 `ollama` 时，填写本机已安装的模型名，并启动监听 `127.0.0.1:11434` 的 Ollama 服务。 |
| `community_signal` | `true` | 参考匹配原文链接的 Hacker News 分数。设为 `false` 可关闭查询。 |
| `mailbox` | 空字符串 | Windows 邮件投递使用的 Microsoft 365 地址。发件人和收件人均为这个账户。 |
| `daily_time` | `"09:00"` | Windows 的本地提醒时间，使用 24 小时制 `HH:mm`。修改后重新运行 `schedule`。 |

实时采集和投递记录默认保存在 `out/data/`。命令行参数 `--directory` 可以指定另一处输出目录。例如，`python brief.py --directory out/today` 会生成 `out/today/早报.html`，并在该目录下维护单独的历史记录。

## 选稿与来源

默认的 8 个名额优先分给硬件、LLM、Infra 各两条，再尽量把余下两条分给不同的主领域。候选中同时有相关论文和企业公告时，会为两者留位。同一事件只占一个名额，即使它有多个领域标签或来自两家公司的联合公告。

同一领域内，FPGA 等受跟踪的细分主题已有两条时优先选别的主题。某个领域缺稿时，其他领域可以补位；合格事件不足 8 个时，按实际数量出刊。

| 来源类型 | 跟踪的一手来源 |
| --- | --- |
| 学术 | arXiv 的[计算机体系结构](https://rss.arxiv.org/rss/cs.AR)、[计算与语言](https://rss.arxiv.org/rss/cs.CL)和[分布式计算](https://rss.arxiv.org/rss/cs.DC)。语言类论文需有语言模型相关信号。 |
| 企业 | [NVIDIA Newsroom](https://nvidianews.nvidia.com/rss.xml)、[Cerebras 新闻稿](https://www.cerebras.ai/company/press-release)、[AWS News Blog](https://aws.amazon.com/blogs/aws/feed/)、[OpenAI News](https://openai.com/news/rss.xml)。结合技术主题和兴趣词筛选，技术合作公告获得额外权重。 |
| 社区 | [Hugging Face 博客](https://huggingface.co/blog/feed.xml)、[vLLM 正式版](https://github.com/vllm-project/vllm/releases)和[Kubernetes 博客](https://kubernetes.io/feed.xml)。 |

[返回首页](../README.md) · [设置邮件提醒](windows-email.md)
