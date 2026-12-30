# 饮食营养智能顾问 Agent

基于大模型 + RAG + ReAct Agent 的饮食营养咨询系统

## 项目简介

这是一个基于 LangChain 构建的智能饮食营养顾问系统，集成了 RAG 检索增强生成和 ReAct Agent 工具调用能力，可以回答饮食营养相关问题、查询食物热量、生成月度饮食报告。

## 技术栈

- **前端**：Streamlit
- **Agent框架**：LangChain + LangGraph
- **RAG**：Chroma 向量数据库 + DashScope Embedding
- **大模型**：通义千问（Qwen）
- **数据库**：MySQL
- **重排序**：BGE Reranker

## 功能特性

- 📚 RAG 知识库问答：基于营养知识文档回答问题
- 🔧 ReAct Agent：支持多工具调用（营养查询、饮食记录、偏好查询等）
- 👤 用户系统：多用户登录，对话历史管理
- 📊 月度报告：根据饮食记录生成营养分析报告
- 🔄 动态提示词：对话模式和报告模式自动切换
- 📝 流式输出：打字机效果实时响应

## 项目结构

```
├── app.py                 # Streamlit 主入口
├── agent/                 # Agent 模块
│   ├── react_agent.py     # ReAct Agent 定义
│   └── tools/             # 工具集
│       ├── agent_tools.py # 业务工具
│       └── middleware.py   # 中间件
├── rag/                   # RAG 模块
│   ├── rag_service.py      # RAG 服务
│   ├── vector_store.py    # 向量存储
│   └── reranker.py        # 重排序
├── config/                # 配置文件
│   ├── rag.yml            # RAG 配置
│   ├── chroma.yml         # 向量库配置
│   ├── agent.yml          # Agent 配置
│   └── prompts.yml        # 提示词配置
├── prompts/               # 提示词模板
├── data/                  # 知识库原始文档
├── sql/                   # 数据库脚本
├── eval/                  # 评测脚本
├── utils/                 # 工具函数
├── model/                 # 模型初始化
└── logs/                  # 日志文件
```

## 快速开始

需要 Python 3.12、MySQL 8.0 和可用的阿里云百炼 API Key。以下命令在项目根目录执行。

### 1. 安装依赖

```bash
python -m pip install -r requirements.txt
```

### 2. 配置环境变量

复制 `.env.example` 为 `.env`，填写自己的 API Key 和 MySQL 登录信息。数据库用户需能访问应用数据库，执行初始化和升级时还需有建表、改表权限。使用百炼工作空间专属服务地址时，填写 `DASHSCOPE_BASE_HTTP_API_URL`。留空时使用 DashScope SDK 的默认地址。

### 3. 准备数据库

全新安装时，先用 MySQL 管理账号进入客户端。从项目根目录执行下列 SQL 会创建默认数据库和表。

```sql
SOURCE sql/init_db.sql;
```

然后在终端导入项目种子数据，再运行升级脚本。全新安装完成后，食物库有 185 条记录。使用已有数据库时，只需执行第二行升级命令。

```bash
python sql/apply_seed_foods.py
python sql/upgrade_db.py
```

### 4. 构建知识库

首次使用知识库问答前，从项目根目录运行以下命令。索引保存在本地 `chroma_db/`。重建时可先把旧的向量目录与 `md5.text` 一起移出项目，再运行同一命令。

```bash
python -m rag.vector_store
```

### 5. 启动应用

```bash
python -m streamlit run app.py
```

浏览器访问 http://localhost:8501

登录后可以查食物成分与份量换算、记录饮食、按日期查看和导出报表。对话中的新增、修改和删除操作会先显示待确认卡片，确认后写入。

食物库和饮食记录按克计算。修改可识别的食物和份量时会重算热量。旧记录缺少可核对的食物份量时，可以手动填写热量。记录已被更新或替换时，请重新查看后再确认修改或删除。

14 条补充食物取自 USDA FoodData Central 的 SR Legacy 数据。每条记录的 FDC ID 见 `sql/usda_foods.csv`，成分值统一为每 100 克。 [USDA 数据下载页](https://fdc.nal.usda.gov/download-datasets/)

## 评测

项目回归会在配置的数据库中创建和清理测试记录，请使用独立测试库。

```bash
python eval/project_test.py
```

运行 RAG 评测：

```bash
# 基础版评测
python eval/rag_eval.py

# 带 Rerank 的评测
python eval/rag_eval.py --rerank
```

## 核心技术点

### RAG 流程
1. 文档加载：支持 TXT / PDF 格式
2. 文本切分：RecursiveCharacterTextSplitter
3. 向量化：DashScope text-embedding-v4
4. 向量存储：Chroma
5. 重排序：BGE Reranker（可选）

### Agent 工具
- `rag_summarize`：RAG 知识库检索
- `get_nutrition`：查询食物营养成分
- `get_diet_preference`：查询用户饮食偏好
- `fetch_diet_record`：查询饮食记录
- `fill_context_for_report`：触发报告模式

## License

项目代码采用 [MIT](LICENSE)。知识库资料的出处见 [数据来源说明](data/数据来源说明.md)。
