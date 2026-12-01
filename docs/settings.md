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
| `max_items` | `5` | 每期最多入选几条，接受 1 至 5 的整数。 |
| `summary` | `"translate"` | `translate` 用 MyMemory 翻译公开标题和节选，`original` 保留原文，`ollama` 调用本地模型写中文摘要。 |
| `ollama_model` | 空字符串 | 选择 `ollama` 时，填写本机已安装的模型名，并启动监听 `127.0.0.1:11434` 的 Ollama 服务。 |
| `community_signal` | `true` | 参考匹配原文链接的 Hacker News 分数。设为 `false` 可关闭查询。 |
| `mailbox` | 空字符串 | Windows 邮件投递使用的 Microsoft 365 地址。发件人和收件人均为这个账户。 |
| `daily_time` | `"09:00"` | Windows 的本地提醒时间，使用 24 小时制 `HH:mm`。修改后重新运行 `schedule`。 |

实时采集和投递记录默认保存在 `out/data/`。命令行参数 `--directory` 可以指定另一处输出目录。例如，`python brief.py --directory out/today` 会生成 `out/today/早报.html`，并在该目录下维护单独的历史记录。

[返回首页](../README.md) · [设置邮件提醒](windows-email.md)
