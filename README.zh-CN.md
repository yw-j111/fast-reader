# Fast Reader 智能文档阅读助手

[English](README.md) · [命令示例](docs/usage.md) · [性能实测](docs/benchmark.md) · [隐私和缓存](docs/privacy.md)

在几十页的报告里找一段话，先在电脑上定位页码，再把相关段落交给 AI。Fast Reader 既可以独立运行，也可以作为 Codex 技能使用。安装后，文档解析、图片识别和检索都在本机完成，无需 API 密钥或常驻服务。

**0.1.0 正式支持 Windows x64，使用 64 位 CPython 3.12。** 默认只在 Windows 上运行自动化测试。Ubuntu 24.04 x64 和 macOS 15（Apple Silicon、Intel）保留实验性适配，尚未实机验证。后续可在 Actions 中选择 Run workflow，勾选 Include experimental Linux and macOS tests。

## 三步试用

在仓库根目录执行以下命令。安装器会创建专用的 `.fr-venv`，安装二进制依赖，再检查 OCR 的三个模型。首次安装需要联网下载依赖或提供离线安装包。安装器不会注册或覆盖全局技能。

**Windows PowerShell**

```powershell
.\install.ps1
$py = ".\.fr-venv\Scripts\python.exe"
& $py scripts/read.py README.zh-CN.md --find "定位页码" --context 35 --no-cache
```

**Linux 和 macOS（实验性）**

```sh
sh install.sh
py=.fr-venv/bin/python
"$py" scripts/read.py README.zh-CN.md --find "定位页码" --context 35 --no-cache
```

如果找不到解释器，将环境变量 `FAST_READER_PYTHON` 设为 Python 3.12 可执行文件的绝对路径。Ubuntu 需要对应的 venv 组件。离线安装可预设 `PIP_NO_INDEX=1` 并将 `PIP_FIND_LINKS` 指向包含全部兼容 wheel 的目录。

## 按任务选择参数

| 任务 | 建议操作 |
| --- | --- |
| 找 PDF 中的文字 | 用 `--inspect` 查看页数和图片，再用 `--pages 3-6 --find 循环队列` |
| 读取扫描件、图文混排页 | 默认自动识别扫描页，混排页可用 `--ocr all` 强制识图 |
| 读取 Word、PPT 和 Excel | 支持 DOCX 主体及表格、PPTX 普通文本框和表格、XLSX 已保存的单元格值 |
| 识别 Office 插图 | 用 `--inspect` 获取图片编号，再用 `--media 1` |
| 读取长截图、照片 | 支持 JPEG、PNG、TIFF、WebP、BMP、GIF。细字用 `--mode fine`，拍摄文档用 `--mode photo` |
| 检索文本 | 按行读取 UTF-8 的 TXT、MD、CSV、TSV 和 JSON |

每行输出一个 JSON 对象。末行包含错误数和续读位置。对关键数字、公式、跨栏排版和低置信度识别结果，请核对原图。**敏感文件请加 `--no-cache`，默认缓存不加密。**

## 技能接入与卸载

需要自动发现时，先把全新仓库放入客户端识别的技能目录，再运行安装器。已有同名技能时，可在另一个目录直接使用命令行，避免覆盖。调用规则见 [SKILL.md](SKILL.md)。

Windows 用 `.\install.ps1 --uninstall`，其他平台用 `sh install.sh --uninstall`。只移除本仓库创建的运行环境，保留源码和缓存。移动目录前请先卸载。需要清空缓存时请先阅读[缓存范围](docs/privacy.md)。

[测试与贡献](CONTRIBUTING.md) · [更新记录](CHANGELOG.md) · [依赖说明](THIRD_PARTY.md) · [AGPL-3.0-only 许可证](LICENSE)
