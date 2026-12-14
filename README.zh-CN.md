# WheelPair

[English](README.md) · 适用 Python 3.10 及以上版本，运行时只用标准库。

WheelPair 在发布前检查 Python 安装包有没有漏掉文件。例如，源码里有类型标记 `py.typed`、翻译文件或 JSON 模板，构建成功后，其中一份 Windows 安装包却少了它。用源码作为基准，还能发现所有平台都漏掉的文件。

## 快速体验

解压后在项目根目录打开终端，运行以下命令。

```bat
python demo.py
```

演示会在临时目录生成两个模拟安装包，一个完整，一个故意漏掉 `acorn/py.typed`。看到一行 OK、一行 FAIL 和缺失路径就说明演示成功。不会安装或执行被检查的安装包。

## 检查自己的项目

在本仓库运行 `python -m pip install .`，再进入待检查项目的根目录。假设项目的包名为 acorn，构建结果放在 dist 目录，按需选择一条命令。

```bat
wheelpair src/acorn dist
wheelpair dist/acorn-1.tar.gz dist --package acorn --json
wheelpair old/acorn-1-py3-none-any.whl dist --strict --ignore "acorn/tests/*"
```

第一条以源码中的包目录为基准，第二条以源码压缩包为基准，第三条以旧版安装包为基准。可指定多个安装包或目录，每个目录只检查第一层的 .whl 文件。请把同一项目的待发布版本放在单独目录中。

| 退出码 | 含义 |
| --- | --- |
| 0 | 文件齐全。默认只提示新增文件。 |
| 1 | 存在缺失文件，或严格模式下发现新增文件。 |
| 2 | 参数、文件格式或输入路径有误，详情写入标准错误。 |

## 使用边界

- 目录模式要指向包本身，例如 src/acorn。源码压缩包须有单一顶层目录，支持其下的 acorn 或 src/acorn 二选一布局。旧版安装包默认检查所有包，可用 `--package` 限定顶层包名。
- 统一比较安装后的相对路径，区分大小写。自动跳过发行元数据、字节码缓存、.so 和 .pyd。可重复使用 `--ignore`，按完整路径匹配，星号可以跨越斜杠。
- 只比对文件名和路径，不验证内容、导入、兼容性或原生扩展。请使用可信构建产物，并另行做安装测试。
- 运行 `python -m unittest discover -s tests -v` 执行测试。反馈问题时请提供可复现的最小目录结构，避免上传私有项目或敏感日志。

[自动检查流程](.github/workflows/test.yml) · [MIT 许可证](LICENSE)
