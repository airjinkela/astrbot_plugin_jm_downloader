# AstrBot JM 下载器插件

> **免责声明**: 本插件仅供学习交流使用。请遵守当地法律法规，尊重版权，支持正版。使用本插件下载的内容请勿用于商业用途或非法传播。

AstrBot 禁漫天堂（JMComic）下载器插件，支持漫画搜索、下载为 ZIP 压缩包或 PDF 格式。

## 功能特性

- 🔍 **漫画搜索**: 在禁漫天堂搜索漫画作品
- 📦 **ZIP 下载**: 下载漫画为加密 ZIP 压缩包（密码基于漫画标题生成）
- 📄 **PDF 下载**: 下载漫画为加密 PDF 文件（密码基于漫画标题生成）
- 🚀 **异步处理**: 基于 asyncio 的异步下载，不阻塞主线程
- 📤 **自动上传**: 下载完成后自动将文件上传到聊天会话

## 安装依赖

```bash
pip install -r requirements.txt
```

依赖包：
- `jmcomic` - 禁漫天堂 Python SDK
- `pyzipper` - ZIP 加密支持
- `img2pdf` - PDF 生成支持

## 使用方法

### 命令列表

| 命令 | 别名 | 说明 | 示例 |
|------|------|------|------|
| `/jm search <页码> <关键词>` | `/jm sc` | 搜索漫画 | `/jm sc 1 foo` |
| `/jm download <车号>` | `/jm dl` | 下载为 ZIP | `/jm dl 123456` |
| `/jm download_pdf <车号>` | `/jm dlpdf` | 下载为 PDF | `/jm dlpdf 123456` |
| `/jm help` | - | 查看帮助 | `/jm help` |

### 搜索漫画

```
/jm sc <页码> <关键词>
```

**参数说明：**
- `页码`: 要查看的页码（从 1 开始）
- `关键词`: 搜索关键词，支持中文、日文、英文

**返回结果：**
- 搜索统计信息（总数、页数、当前页）
- 每部漫画的详细信息（ID、标题、作者、标签）

### 下载漫画

#### ZIP 格式

```
/jm dl <车号>
```

#### PDF 格式

```
/jm dlpdf <车号>
```

## 注意事项

### 关于密码

下载的 ZIP/PDF 文件会使用基于漫画标题生成的密码加密：

```python
password = hashlib.md5(album.title.encode()).digest().hex()[:6]
```

## 许可证

本项目采用 GPL 许可证，详见 [LICENSE](LICENSE) 文件。

## 相关链接

- [AstrBot 官方仓库](https://github.com/AstrBotDevs/AstrBot)
- [AstrBot 插件开发文档](https://docs.astrbot.app/dev/star/plugin-new.html)
- [JMComic-Crawler-Python](https://github.com/hect0x7/JMComic-Crawler-Python)

## 贡献

欢迎提交 Issue 和 Pull Request！

## 更新日志

### v0.0.1 (2026-04-07)
- 初始版本发布
- 支持漫画搜索功能
- 支持 ZIP 和 PDF 下载
- 自动加密和文件上传
