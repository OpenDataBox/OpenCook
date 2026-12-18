# OpenCook：无需 API key 的复现

[English](README.md) | 简体中文

默认使用 **mock 模式**演示 SQLite `abs`、`sum` 的源码删除与恢复。
模型回复和数据库验证为 mock，源码编辑真实执行。另提供论文 Fig. 7 绘图及可选的 real 实验入口。

## 1. 准备环境

以下命令面向 Linux，需要 Python 3.10+，在仓库根目录执行：

```bash
python3 -m venv .venv
source .venv/bin/activate
```

**mock 无需额外依赖、API key、数据库服务或完整数据库源码。** 所需的 `func.c` 已随案例提供。
所有运行的输出目录都必须不存在；重复运行请换一个新名字。

## 2. Mock：单任务与批量运行

```bash
# 单任务；也可将 sqlite-abs 换成 sqlite-sum
python -I -S reproduction/run.py --mode mock --case sqlite-abs --play --delay 0.5 --output reproduction/outputs/mock-abs

# 批量运行两个示例
python -I -S reproduction/run.py --mode mock --case all --play --delay 0.5 --output reproduction/outputs/mock-all
```

`--play` 展示回复、工具结果和实际编辑差异；将 `--play --delay 0.5` 换成 `--step` 可按回车逐步播放。
不加播放参数时输出普通日志；Ctrl+C 会停止并保留已完成的编辑与报告。

单任务打开 `reproduction/outputs/mock-abs/report.html`；批量运行打开
`reproduction/outputs/mock-all/<case>/report.html`，总结果位于 `mock-all/summary.json`。
每个案例保存 `original/`、`initial/`、`source/` 中删除前、删除后、恢复后的源码，
以及 `removal.patch`、`implementation.patch`、轨迹和结果 JSON。
mock 成功要求源码哈希匹配；实际编译和 SQL 执行跳过。

## 3. 重绘论文 Fig. 7

```bash
python -m pip install matplotlib
python reproduction/plot_fig7.py --output reproduction/outputs/fig7
```

使用论文数据绘制 Fig. 7，输出 PDF、SVG、PNG 和 CSV。

## 4. 可选：Real 真实实验

真实模式需要 Linux Bubblewrap（`bwrap`）、完整 OpenCook 依赖、数据库构建环境及自己的模型配置：

```bash
python -m pip install -e .
```

参考 `opencook_config.example.yaml` 创建并填写本地 `opencook_config.yaml`；已有配置直接复用。
参考 `reproduction/experiment.example.json` 创建本地 `reproduction/experiment.local.json`，填写：

- `agent_config`：模型及 Agent 配置文件。
- `databases.<db>.repository`：完整数据库源码的 Git 仓库根目录。
- `databases.<db>.revision`：源码提交哈希，示例已固定为匹配任务数据集的版本。
- `databases.<db>.build`、`test`：编译和函数测试的参数列表，使用 `{function_name}` 指定目标函数。

数据库源码仓库与固定版本（示例配置中已填写）：

| 数据库 | 源码仓库 | 固定版本 |
| --- | --- | --- |
| SQLite | [sqlite/sqlite](https://github.com/sqlite/sqlite) | [8ed5e7365e6f12f427910188bbf6b254daad2ef6](https://github.com/sqlite/sqlite/commit/8ed5e7365e6f12f427910188bbf6b254daad2ef6) |
| PostgreSQL | [postgres/postgres](https://github.com/postgres/postgres) | [5b40ce749c6fed49772458fca0fda633ae390b08](https://github.com/postgres/postgres/commit/5b40ce749c6fed49772458fca0fda633ae390b08) |
| DuckDB | [duckdb/duckdb](https://github.com/duckdb/duckdb) | [71c5c07cdd295e9409c0505885033ae9eb6b5ddd](https://github.com/duckdb/duckdb/commit/71c5c07cdd295e9409c0505885033ae9eb6b5ddd) |

`benchmark/tasks.jsonl` 包含 SQLite 75、PostgreSQL 145、DuckDB 128，共 348 条任务。
源码字段是实现与依赖的摘录，相对路径以对应数据库仓库为基准。
real 自动识别实现并精确匹配删除；版本不符或定位有歧义时停止。

```bash
# 真实运行单任务
python reproduction/run.py --mode real --experiment-config reproduction/experiment.local.json --task sqlite:abs --output reproduction/outputs/real-abs

# 真实批量运行全部 348 条任务
python reproduction/run.py --mode real --experiment-config reproduction/experiment.local.json --task all --output reproduction/outputs/real-all
```

可选预检：给对应 real 命令加上 `--check`，仅检查配置及源码定位，不启动实验。
每个任务从对应数据库的固定提交导出全新源码副本，并启动新的 Agent 进程；不沿用前序任务的源码修改或构建文件，原仓库不变。
生成、实际编译和配置的目标函数测试全部通过才记录成功，超时记为失败。
结果位于 `<输出目录>/summary.json` 和 `<输出目录>/<数据库-函数名>/`，包括源码、生成补丁、结果、模型轨迹和日志。

[许可证](LICENSE)。数据库源码摘录沿用各自许可；SQLite 源码为公有领域。论文来源与许可见绘图脚本头部。
