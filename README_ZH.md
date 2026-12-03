# OpenCook：无需 API key 的复现

[English](README.md) | 简体中文

本分支提供 SQLite `abs`、`sum` 的编辑回放，以及论文 Fig. 7 的绘图脚本。
回放使用人工编排的回复，真实编辑文件；不运行完整 Agent、编译或 SQL 测试。

## 1. 准备环境

需要 Python 3.10+。在本分支的仓库根目录执行：

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install matplotlib
```

Matplotlib 仅用于绘图；只运行编辑回放可跳过安装。
Windows 使用 `python` 创建环境，再执行 `.venv\Scripts\Activate.ps1` 激活。
无需 API key、数据库服务或安装完整 OpenCook。

## 2. 运行复现

```bash
# 两个函数的编辑回放
python -I -S reproduction/run.py --case all --play --delay 0.5 --output reproduction/outputs/run-1

# 论文 Fig. 7
python reproduction/plot_fig7.py --output reproduction/outputs/fig7-run-1
```

输出目录必须不存在；重复运行请换一个新名字。案例输入及已有文件不会被覆盖。
单例运行可将 `all` 换成 `sqlite-abs` 或 `sqlite-sum`。
`--play` 自动展示回复、工具结果和真实编辑差异，`--delay` 控制每轮间隔（秒）。
将 `--play --delay 0.5` 换成 `--step` 可按回车逐步播放；不加播放选项时输出普通日志。
Ctrl+C 会停止后续步骤，并保存已完成的编辑与报告；逐步模式需要交互式终端。

Fig. 7 的 72 个百分比来自[论文第 17 页](https://arxiv.org/pdf/2604.06231v1)的柱顶标注，
脚本重绘已发表的数据，不重新执行准确率实验。安装依赖后，两个流程均可离线运行。

## 3. 查看结果

| 输出位置 | 内容 |
|---|---|
| `reproduction/outputs/run-1/summary.json` | 两个编辑案例的总结果 |
| `reproduction/outputs/run-1/<case>/` | 修改后的源码、patch、轨迹、结果 JSON 与 `report.html` |
| `reproduction/outputs/fig7-run-1/` | Fig. 7 的 PDF、SVG、PNG 和数据 CSV |

编辑成功表示最终源码哈希匹配参考文件；编译与 SQL 验证状态均为 `skipped`。
绘图结果仅生成到 `outputs/`，不随分支保存。两个编辑示例保留供预览：
[abs](reproduction/examples/sqlite-abs/report.html)、[sum](reproduction/examples/sqlite-sum/report.html)。
`outputs/` 和 `.venv/` 已被 Git 忽略。

可选的运行器检查：

```bash
python -I -S -B -m unittest discover -s reproduction/tests -v
```

[许可证](LICENSE)。SQLite 源码为公有领域；论文来源与许可见绘图脚本头部。
