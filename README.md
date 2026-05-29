# AstrBot 智能搜索 RAG 插件

多引擎搜索 + 语义检索 + 每日汇总，兼容 AstrBot 知识库系统。

## 功能特性

- **多引擎并行搜索** — 支持百度、Google、Bing、GitHub、Stack Overflow、arXiv 六大搜索引擎
- **定时自动搜索** — 设定时间自动搜索并存储最新内容
- **每日内容汇总** — 自动生成今日搜索内容摘要，按关键词和来源分类
- **重排序模型** — 使用 LLM 对搜索结果进行相关性重排序
- **RAG 语义检索** — 将搜索内容向量化，支持语义检索（兼容 AstrBot 知识库 FaissVecDB）
- **AI 工具集成** — 注册为 LLM Tool，AI 可自动检索已搜索的内容
- **收藏与历史** — 支持收藏管理、搜索历史查看与清除
- **内容过滤** — 敏感词过滤和搜索频率限制
- **WebUI 配置** — 所有配置通过 AstrBot WebUI 完成，无需命令

## 安装

1. 将插件目录放入 AstrBot 的 `data/plugins/` 下
2. 安装依赖：`pip install -r requirements.txt`
3. 重启 AstrBot，在 WebUI 中启用插件

## 命令列表

| 命令 | 说明 |
|------|------|
| `/search query <关键词> [引擎]` | 搜索内容（可指定引擎或使用全部引擎） |
| `/search rag <查询>` | 语义检索知识库 |
| `/search today` | 查看今日搜索汇总 |
| `/search history` | 查看搜索历史 |
| `/search favorite [list\|add <ID>]` | 收藏管理 |
| `/search stats` | 查看搜索统计 |
| `/search clear` | 清除个人搜索历史 |
| `/search help` | 显示帮助信息 |

## 支持的搜索引擎

- 百度 (baidu)
- Google (google)
- 必应 (bing)
- GitHub (github)
- Stack Overflow (stackoverflow)
- arXiv (arxiv)

## 配置说明

插件通过 AstrBot WebUI 进行配置，主要配置项：

- **搜索引擎** — 选择启用的搜索引擎
- **定时任务** — 设置搜索时间和关键词
- **重排序** — 选择 LLM Provider 进行结果重排序
- **RAG 检索** — 设置返回结果数和相似度阈值
- **安全设置** — 敏感词过滤和频率限制
- **显示设置** — 结果格式、数量、摘要显示等

## 技术架构

```
astrbot_plugin_search_rag/
├── main.py              # 插件入口与命令定义
├── config.py            # 配置辅助函数
├── metadata.yaml        # 插件元数据
├── _conf_schema.json    # WebUI 配置定义
├── search/              # 搜索引擎模块
├── scheduler/           # 定时任务管理
├── rerank/              # 重排序模块
├── rag/                 # RAG 语义检索
├── summary/             # 内容汇总
├── database/            # SQLite 数据存储
├── embed/               # 嵌入模型调用
├── vectorstore/         # FAISS 向量存储
├── api/                 # API 接口
└── utils/               # 工具函数
```

## 依赖

- astrbot >= 4.16
- httpx、beautifulsoup4、lxml（网页解析）
- apscheduler（定时任务）
- faiss-cpu（向量检索）
- sqlalchemy（数据库 ORM）
- pydantic（数据验证）

## 许可证

MIT
