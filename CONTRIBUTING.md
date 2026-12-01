# 贡献指南

欢迎提交选题、订阅解析、中文摘要和阅读体验方面的改进。报告排序问题时，请给出一组可公开的输入、当前入选结果和期望结果，说明读者为什么更需要其中一条。

## 比较一次排序改动

在同一份本机配置下运行下面的第一条命令，改动排序规则后运行第二条。两个目录分别保留前后的演示页。它们使用相同的样例、时间和社区分数，可以直接比较入选条目、顺序和合并的原文。

```sh
python brief.py --demo --directory out/before
python brief.py --demo --directory out/after
```

打分函数位于 [editor.py](editor.py) 的 `assess`。最终挑选在 [brief.py](brief.py) 的 `build`，会优先照顾有新内容的来源和领域，再按分数填充。相同分数依次比较发布时间和网址。跨来源的标题或事件标识匹配时，可以合并成一条并保留相关链接。

## 为新行为添加用例

- **来源解析**：在 [sources.py](sources.py) 中维护来源和领域映射，给新格式添加解析逻辑。将少量自编输入放入 [examples/feeds](examples/feeds)，在 [tests/test_brief.py](tests/test_brief.py) 断言哪些条目应保留。要让新来源出现在离线演示里，同时更新 `brief.demo` 的样例映射。
- **排序和去重**：构造两个可比较的事件，验证关键词改变排序、相同事件合并或不相关事件分别保留。把预期写成针对条目的断言，便于定位失败原因。
- **投递和重试**：使用测试中的模拟发信进程覆盖成功、明确拒绝和结果不确定三种情况。运行测试无需邮箱或授权码。

## 提交前检查

```sh
python -m unittest discover -s tests -v
python brief.py --demo
```

Pull Request 中附上改动的原因、复现命令和你观察到的差异。GitHub Actions 会在 Windows 和 Linux 的 Python 3.11、3.12 上执行以上检查。配置、数据库、日志和生成的早报应保留在本机。提交的示例请使用合成数据或可再分发的材料。
