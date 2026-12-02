# 贡献指南

如果某条动态应该入选却排在了后面，请带上它的标题、来源、兴趣词和你期望的结果。一个能触发问题的小样例，比整份个人早报更容易复现。[提交 Issue](https://github.com/Shameless0817/daily-tech-brief/issues)

## 用同一组动态验证排名

离线演示固定使用 2026-01-15 的时钟、订阅样例和社区分数。先用下面的实验熟悉选题过程，再改打分规则。

1. 在本机 `settings.json` 中设置 `max_items` 为 `1`、`community_signal` 为 `false`、`interests` 为 `["FPGA"]`。运行第一条命令。
2. 只把 `interests` 改为 `["RISC-V"]`，运行第二条命令。

```sh
python brief.py --demo --directory out/fpga
python brief.py --demo --directory out/riscv
```

分别打开两个目录中的 `演示早报.html`，对照唯一入选的标题。

| 兴趣词 | 当前规则下的入选标题 |
| --- | --- |
| `FPGA` | Introducing AtlasCache: model weights for FPGA inference |
| `RISC-V` | Measuring RISC-V memory access |

验证**代码改动**时，保留同一份 `settings.json` 和订阅样例。在改动前运行 `python brief.py --demo --directory out/before`，改动后运行 `python brief.py --demo --directory out/after`。在 PR 中说明哪条动态的顺序或归组发生了变化，以及为什么这个结果更适合读者。

对照结果时，先看哪些原文被合并为同一事件，再看每条占用的主领域名额。综合排名也考虑企业与学术覆盖、已经出现过的细分主题和来源。限制为一条时，可以用上面的实验单独观察兴趣词的影响。[选稿与来源](docs/settings.md#选稿与来源)

## 从哪个文件开始

| 想改的行为 | 代码入口 | 可以验证的现象 |
| --- | --- | --- |
| 增加订阅来源或识别新格式 | [sources.py](sources.py) 的 `SOURCE_INFO` 和 `parse_feed` | 为新订阅验证标题、链接和发布日期。为演示添加来源时，一并更新[固定样例](examples/feeds)和 `brief.demo` 的文件映射。 |
| 调整相关性或摘要 | [editor.py](editor.py) 的 `assess` 和 `summarize` | 关键词改变相对排名。离线演示使用原文，模型与翻译服务的测试可使用模拟响应。 |
| 合并跨来源报道或调整最终顺序 | [sources.py](sources.py) 的 `event_keys` 与 [brief.py](brief.py) 的 `build` | 默认样例中，AtlasCache 只有一条，展开后仍能找到另一个来源。 |
| 调整邮件投递或重试 | [brief.py](brief.py) 的 `deliver` 与 [mail.ps1](mail.ps1) | 明确拒绝后可重试，提交结果不确定时保留记录以便核对。 |

## 提交前检查

```sh
python -m unittest discover -s tests -v
python brief.py --demo
```

测试使用固定输入和模拟发信进程。为新行为添加最小的合成或可再分发样例，并在测试中断言具体条目、顺序或关联链接。GitHub Actions 会在 Windows 和 Linux 的 Python 3.11、3.12 上执行上面两条命令。[现有测试](tests/test_brief.py) · [测试记录](https://github.com/Shameless0817/daily-tech-brief/actions/workflows/test.yml)
