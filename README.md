# LLM Wiki - 基于Karpathy推荐工具链的个人/小团队知识管理系统

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.13+](https://img.shields.io/badge/Python-3.13%2B-blue.svg)](https://www.python.org/)
[![Obsidian](https://img.shields.io/badge/Built%20for-Obsidian-purple.svg)](https://obsidian.md/)

## 📖 项目概述

**LLM Wiki** 是一个基于 Karpathy 推荐工具链和langchain开发框架的个人/小团队知识智能管理系统，核心思想是通过 LLM 将只读原始文档一次性编译为带关联网络、可溯源的结构化 Markdown 知识库。知识经过一次处理、持久化沉淀，实现复利式复用

### 核心理念
- **一次性处理**：原始文档通过 LLM 编译为结构化知识，避免重复处理
- **持久化沉淀**：知识以 Markdown 形式存储，形成可积累的知识资产
- **复利式复用**：结构化知识支持高效检索、关联查询和持续更新

## ✨ 核心特性

- **🔗 多源数据支持**：网页剪藏、PDF/Word文档、OCR图片文本提取
- **🧠 LLM智能编译**：自动提取核心概念、构建知识关联网络
- **📁 Obsidian集成**：本地Markdown存储，支持双链、图谱可视化
- **🔍 混合检索引擎**：qmd本地搜索（BM25 + 向量检索）
- **🔄 自维护系统**：定时健康检查、内容一致性验证
- **👥 团队协作**：Git版本控制、分支管理、冲突解决
- **⚙️ 轻量级架构**：基于Python + langchain，易于部署和维护

## 🏗️ 系统架构

```
原始数据源 → 预处理 → LLM编译 → 结构化Wiki → 检索查询 → 自维护
    │           │          │           │           │         │
   网页       格式统一   概念提取     Markdown   混合检索  健康检查
   PDF/Word    OCR      关联构建     双链网络    Obsidian  定时任务
```

### 技术栈
| 模块 | 技术选型 |
|------|----------|
| **多源数据接入** | Obsidian Web Clipper、PaddleOCR/Adobe Acrobat、Obsidian Importer |
| **LLM编译引擎** | Python 3.13+、langchain、通义千问/OpenAI/DeepSeek API |
| **Wiki存储** | Obsidian本地文件夹、Markdown格式 |
| **版本管理** | Git + GitHub/Gitee私有库 |
| **检索引擎** | qmd（本地混合检索）、Obsidian内置搜索 |
| **自维护系统** | APScheduler（定时任务）、自定义健康检查脚本 |
| **查询界面** | Obsidian（核心）、可选Streamlit增强界面 |

## 🚀 快速开始

### 1. 环境准备

#### 安装 Python 3.13+
```bash
# Ubuntu/Debian
sudo apt update && sudo apt install python3.13 python3.13-venv

# macOS
brew install python@3.13

# Windows
# 从 Python 官网下载安装包: https://www.python.org/downloads/
```

#### 安装 Git
```bash
# 各系统安装Git
# Ubuntu/Debian: sudo apt install git
# macOS: brew install git
# Windows: 从 https://git-scm.com/ 下载安装
```

#### 安装 Obsidian（可选但推荐）
- 从 [Obsidian官网](https://obsidian.md/) 下载并安装
- 安装必要插件：Web Clipper、Importer、Templater、Linter、Dataview

### 2. 项目安装

```bash
# 克隆项目
git clone <repository-url>
cd llm-wiki-karpathy-recommended

# 安装 uv (现代化的 Python 包管理工具)
# Linux/macOS
curl -LsSf https://astral.sh/uv/install.sh | sh

# Windows (PowerShell)
powershell -c "irm https://astral.sh/uv/install.ps1 | iex"

# 或者使用 pip 安装
pip install uv

# 使用 uv 创建虚拟环境并安装依赖
uv venv  # 创建虚拟环境

# 激活虚拟环境
# Linux/macOS
source .venv/bin/activate
# Windows
.venv\Scripts\activate

# 安装项目依赖
uv sync

uv pip install -e .  # 安装项目及其依赖

# 或者安装所有依赖（包括开发依赖）
uv pip install -e ".[dev,ocr,search]"  # 安装完整功能

# 安装 qmd（检索引擎）
# 从 https://github.com/tobi/qmd 下载并按照说明安装
```

### 3. 初始配置

```bash
# 复制配置文件模板
cp config/llm_config.yaml.example config/llm_config.yaml
cp config/scheduler_config.yaml.example config/scheduler_config.yaml

# 编辑配置文件
# 设置您的 LLM API 密钥和其他配置
vim config/llm_config.yaml

# 初始化 qmd 索引
qmd collection add .\ --name llm-wiki #.\即在当前目录下
```

###  4. 首次运行

```bash
# 测试 LLM 编译脚本
python scripts/llm_compiler.py

# 运行健康检查
python scripts/health_check.py

# 启动定时任务（后台运行）
python scripts/scheduler_runner.py
```

## 📁 项目结构

```
llm-wiki-karpathy-recommended/
├── 01-raw-sources/               # 只读原始数据源（不可直接编辑）
│   ├── {date}-web-clipping/      # 网页剪藏内容
│   ├── {date}-document-import/   # 文档导入内容
│   └── {date}-OCR-extraction/    # OCR提取内容
├── 02-wiki/                      # 结构化Wiki知识库（核心编辑区）
│   ├── Domain-A-Artificial-Intelligence/  # 领域分类
│   ├── Domain-B-Product-Management/
│   └── pending-review/           # 待审核内容
├── 03-assets/                    # 图片、附件存储
│   ├── images/                   # 图片文件
│   └── files/                    # 其他附件
├── scripts/                      # Python脚本
│   ├── llm_compiler.py          # LLM编译核心脚本
│   ├── health_check.py          # 健康检查脚本
│   ├── qmd_search_wrapper.py    # qmd检索封装
│   ├── scheduler_runner.py      # 定时任务运行器
│   └── api_server.py            # REST API服务器
├── config/                       # 配置文件
│   ├── llm_config.yaml          # LLM API配置
│   └── scheduler_config.yaml    # 定时任务配置
├── templates/                    # Obsidian模板
│   └── wiki_page_template.md    # Wiki页面生成模板
├── logs/                         # 运行日志
├── .gitignore                   # Git忽略规则
├── requirements.txt             # Python依赖
├── README.md                    # 本文件
└── CLAUDE.md                    # Claude开发指导
```

## ⚙️ 详细配置

### LLM 配置 (config/llm_config.yaml)

```yaml
# LLM 提供商选择: "tongyi", "openai" 或 "deepseek"
provider: "tongyi"

# 通义千问配置
tongyi:
  api_key: "your-tongyi-api-key"
  model: "qwen-max"
  base_url: "https://dashscope.aliyuncs.com/compatible-mode/v1"

# OpenAI 配置
openai:
  api_key: "your-openai-api-key"
  model: "gpt-4-turbo-preview"
  base_url: "https://api.openai.com/v1"

# DeepSeek 配置
deepseek:
  api_key: "your-deepseek-api-key"
  model: "deepseek-chat"
  base_url: "https://api.deepseek.com"

# 编译参数
compilation:
  temperature: 0.3
  max_tokens: 4000
  chunk_size: 2000  # 文本分块大小
  overlap: 200      # 分块重叠大小
  
# 知识提取策略
extraction:
  min_concept_length: 2    # 最小概念长度
  max_concepts_per_page: 20 # 每页最大概念数
  similarity_threshold: 0.7 # 概念相似度阈值
```

### 定时任务配置 (config/scheduler_config.yaml)

```yaml
# 定时任务配置
scheduler:
  # 每日任务 (UTC时间)
  daily:
    - name: "format_linter"
      hour: 2
      minute: 0
      enabled: true
      
  # 每周任务
  weekly:
    - name: "health_check"
      day_of_week: "sun"  # 周日
      hour: 3
      minute: 0
      enabled: true
      
  # 每月任务  
  monthly:
    - name: "backup_cleanup"
      day: 1              # 每月1号
      hour: 4
      minute: 0
      enabled: true
```

## 📚 使用指南

### 1. 添加新内容

#### 网页剪藏
1. 安装 Obsidian Web Clipper 浏览器插件
2. 浏览网页时点击插件图标剪藏
3. 内容自动保存到 `01-raw-sources/{date}-web-clipping/`

#### 文档导入
1. 使用 Obsidian Importer 插件导入 PDF/Word 文档
2. 图片/扫描件使用 PaddleOCR 提取文本
3. 保存到 `01-raw-sources/{date}-document-import/`

#### OCR 处理
```bash
# 使用 PaddleOCR 处理图片
python scripts/ocr_processor.py --input path/to/image.jpg --output 01-raw-sources/
```

### 2. 编译知识库

```bash
# 手动编译所有原始内容
python scripts/llm_compiler.py --all

# 增量编译（仅处理新内容）
python scripts/llm_compiler.py --incremental

# 编译特定文件
python scripts/llm_compiler.py --file "01-raw-sources/2026-04-07/行业报告.md"

# 调试模式
python scripts/llm_compiler.py --debug --dry-run
```

### 3. 检索知识

#### Obsidian 内置搜索
- 快捷键 `Ctrl+P` 打开命令面板
- 输入搜索关键词
- 使用 `tag:`、`path:`、`file:` 等过滤器

#### qmd 高级检索
```bash
# 关键词搜索
qmd search "机器学习 深度学习"

# 混合检索（关键词+语义）
qmd search --hybrid "人工智能发展现状"

# 指定领域搜索
qmd search --path "02-wiki/Domain-A-Artificial-Intelligence/" "神经网络"
```

#### Python API 检索
```python
from scripts.qmd_search_wrapper import QmdSearch

search = QmdSearch()
results = search.hybrid_search("查询内容", k=10)
```

### 4. 维护知识库

#### 健康检查
```bash
# 运行全面检查
python scripts/health_check.py --full

# 检查特定问题
python scripts/health_check.py --check conflicts      # 内容冲突
python scripts/health_check.py --check orphans        # 孤立页面
python scripts/health_check.py --check dead_links     # 死链
python scripts/health_check.py --check stale_content  # 过时内容

# 自动修复（需确认）
python scripts/health_check.py --fix --confirm
```

#### 格式规范
1. Obsidian Linter 插件自动运行
2. 手动运行：`python scripts/linter_runner.py`
3. 统一 Markdown 格式：标题层级、列表、链接等

### 5. 团队协作

#### Git 工作流
```bash
# 创建特性分支
git checkout -b feature/add-new-domain

# 添加修改
git add 02-wiki/Domain-C-New-Domain/

# 提交更改
git commit -m "feat: 新增领域C相关内容"

# 推送到远程
git push origin feature/add-new-domain

# 创建 Pull Request
# 通过 GitHub/Gitee 界面创建 PR，等待审核合并
```

#### 冲突解决
1. 定期 `git pull` 获取最新更改
2. 使用 `git diff` 查看差异
3. 手动合并冲突，保持知识一致性
4. 运行健康检查确保合并后无问题

## 🤖 Agent集成与查询

LLM Wiki 为 AI Agent（如 Claude、LangChain Agent 等）提供了多种查询接口，使 Agent 能够访问结构化知识库中的信息。

### 查询方式概述

| 方式 | 适用场景 | 复杂度 |
|------|----------|--------|
| **Python API 直接调用** | Agent 直接集成，性能最佳 | 低 |
| **命令行接口调用** | 简单脚本调用 | 低 |
| **REST API 服务** | 多语言、分布式调用 | 中 |
| **LangChain Tool 集成** | LangChain Agent 生态 | 中 |

### 1. Python API 直接调用（推荐）

Agent 可以直接导入项目的搜索模块进行查询：

```python
#!/usr/bin/env python3
"""Agent查询知识库示例"""

import sys
from pathlib import Path

# 添加项目路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from scripts.qmd_search_wrapper import QmdSearchWrapper, SearchConfig

class KnowledgeBaseQueryAgent:
    """知识库查询Agent"""
    
    def __init__(self):
        self.config = SearchConfig()
        self.searcher = QmdSearchWrapper(self.config)
        self.searcher.initialize_index()
    
    def query(self, query_text, search_type="hybrid", limit=5):
        """执行查询"""
        results = self.searcher.search(query_text, search_type, limit)
        return self._format_results(results)
    
    def _format_results(self, results):
        """格式化结果"""
        formatted = []
        for result in results:
            formatted.append({
                "title": result.title or result.file_path.stem,
                "score": result.score,
                "snippet": result.snippet[:100] + "..." if result.snippet else None,
                "path": str(result.file_path),
                "preview": f"[[{result.file_path.stem}]]"
            })
        return formatted

# 使用示例
kb_agent = KnowledgeBaseQueryAgent()
results = kb_agent.query("机器学习的基本概念")
for item in results:
    print(f"{item['title']} - 相关度: {item['score']:.3f}")
```

### 2. 命令行接口调用

Agent 可以通过 subprocess 调用搜索脚本：

```python
import subprocess
import json

def query_via_cli(query_text, limit=5):
    """通过命令行调用搜索脚本"""
    cmd = [
        "python", "scripts/qmd_search_wrapper.py",
        query_text,
        "--limit", str(limit),
        "--type", "hybrid"
    ]
    
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if result.returncode == 0:
            # 解析输出
            lines = result.stdout.strip().split('\n')
            return {"success": True, "results": lines}
        return {"success": False, "error": result.stderr}
    except Exception as e:
        return {"success": False, "error": str(e)}

# 使用示例
response = query_via_cli("深度学习", 3)
if response["success"]:
    print("查询结果:", response["results"])
```

### 3. REST API 服务

启动 Web 服务提供 HTTP 查询接口：

```bash
# 安装 API 依赖
uv pip install ".[api]"  # 或使用 pip: pip install fastapi uvicorn pydantic

# 启动 API 服务器
python scripts/api_server.py

# 指定主机和端口
python scripts/api_server.py --host 0.0.0.0 --port 8000

# 开发模式（热重载）
python scripts/api_server.py --reload
```

启动后访问：
- API 文档: http://localhost:8000/docs
- 健康检查: http://localhost:8000/health
- 统计信息: http://localhost:8000/stats

Agent 通过 HTTP 调用：

```python
import requests

def query_via_api(query_text, api_url="http://localhost:8000", limit=5):
    """通过 REST API 查询"""
    response = requests.post(
        f"{api_url}/query",
        json={"query": query_text, "limit": limit}
    )
    
    if response.status_code == 200:
        return response.json()
    return None

# 使用示例
results = query_via_api("神经网络", limit=3)
if results:
    print(f"找到 {results['count']} 个结果")
```

### 4. LangChain Agent 集成

将知识库查询作为 LangChain Tool 集成：

```python
from langchain.tools import BaseTool
from pydantic import BaseModel, Field

class KnowledgeBaseQueryInput(BaseModel):
    query: str = Field(description="查询内容")
    search_type: str = Field(default="hybrid", description="搜索类型")

class KnowledgeBaseTool(BaseTool):
    name = "query_knowledge_base"
    description = "查询LLM Wiki知识库获取准确信息"
    args_schema = KnowledgeBaseQueryInput
    
    def _run(self, query: str, search_type: str = "hybrid") -> str:
        # 实现查询逻辑
        from scripts.qmd_search_wrapper import QmdSearchWrapper
        searcher = QmdSearchWrapper()
        results = searcher.search(query, search_type, limit=3)
        
        # 生成自然语言回答
        if not results:
            return f"知识库中没有找到关于'{query}'的信息。"
        
        answer = [f"关于'{query}'的查询结果："]
        for i, result in enumerate(results, 1):
            title = result.title or result.file_path.stem
            answer.append(f"{i}. **{title}** (相关度: {result.score:.3f})")
            if result.snippet:
                answer.append(f"   片段: {result.snippet}")
        
        return "\n".join(answer)

# 集成到 LangChain Agent
kb_tool = KnowledgeBaseTool()
# 将 kb_tool 添加到 Agent 的工具列表中
```

### 5. Claude Agent 集成示例

为 Claude Agent 添加知识库查询工具：

```python
knowledge_base_tools = [
    {
        "name": "query_knowledge_base",
        "description": "查询LLM Wiki知识库，获取结构化专业知识",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "查询内容，如'机器学习的基本概念'"
                },
                "search_type": {
                    "type": "string",
                    "enum": ["keyword", "semantic", "hybrid"],
                    "default": "hybrid",
                    "description": "搜索类型：关键词、语义或混合搜索"
                }
            },
            "required": ["query"]
        }
    }
]

def handle_query_knowledge_base(query, search_type="hybrid"):
    """Claude Agent 处理知识库查询"""
    from scripts.qmd_search_wrapper import QmdSearchWrapper
    searcher = QmdSearchWrapper()
    results = searcher.search(query, search_type, limit=3)
    
    if not results:
        return "知识库中没有找到相关信息。"
    
    # 构建响应
    response = [f"**查询**: {query}", f"**找到 {len(results)} 个相关结果**:", ""]
    for i, result in enumerate(results, 1):
        title = result.title or result.file_path.stem
        response.append(f"### {i}. {title}")
        response.append(f"- **相关度**: {result.score:.3f}")
        if result.snippet:
            response.append(f"- **关键信息**: {result.snippet}")
        response.append(f"- **来源**: `{result.file_path}`")
        response.append("")
    
    response.append("---")
    response.append("*注：以上信息来自LLM Wiki结构化知识库*")
    
    return "\n".join(response)
```

### 查询结果处理策略

Agent 接收到查询结果后，可以根据场景选择不同处理方式：

1. **直接展示**：显示搜索结果列表和关键信息
2. **摘要生成**：基于多个结果生成综合摘要
3. **答案提取**：从最相关结果中提取具体答案
4. **溯源引用**：保留来源路径，支持信息溯源
5. **后续查询**：根据结果提出相关后续问题

### 最佳实践建议

1. **缓存机制**：对常见查询结果进行缓存，提高响应速度
2. **查询优化**：根据查询长度自动选择搜索策略
3. **错误处理**：优雅处理无结果、索引未初始化等情况
4. **日志记录**：记录查询历史，用于分析和改进
5. **权限控制**：根据 Agent 类型限制查询范围和频率

### 快速开始示例

```python
# 最简单的查询示例
from scripts.qmd_search_wrapper import QmdSearchWrapper

# 初始化并查询
searcher = QmdSearchWrapper()
searcher.initialize_index()  # 首次使用需要初始化索引
results = searcher.search("人工智能", limit=3)

# 处理结果
for result in results:
    print(f"• {result.title} (分数: {result.score:.3f})")
    if result.snippet:
        print(f"  片段: {result.snippet[:80]}...")
```

通过以上接口，您的 AI Agent 可以轻松查询 LLM Wiki 知识库，获取准确、结构化的专业知识，并基于这些信息生成更有依据的回答。

## 🔧 开发指南

### 环境设置
```bash
# 安装开发依赖
pip install -r requirements-dev.txt

# 设置预提交钩子
pre-commit install

# 运行测试
pytest tests/
```

### 添加新功能

#### 1. 扩展数据源支持
编辑 `scripts/data_ingestor.py`，添加新的数据源处理器

#### 2. 自定义 LLM 提示词
修改 `config/prompts/` 下的模板文件

#### 3. 添加新的健康检查规则
编辑 `scripts/health_check.py`，实现新的检查逻辑

### 调试技巧

```bash
# 启用详细日志
export LOG_LEVEL=DEBUG

# 查看运行日志
tail -f logs/llm_compiler.log

# 性能分析
python -m cProfile -o profile.stats scripts/llm_compiler.py --profile
```

## 🐛 故障排除

### 常见问题

#### Q1: LLM API 调用失败
- 检查 API 密钥是否正确配置
- 确认网络连接正常
- 查看 API 配额是否充足

#### Q2: qmd 搜索无结果
- 运行 `qmd init` 重新初始化索引
- 检查索引文件权限
- 确认内容已成功编译

#### Q3: Obsidian 插件不工作
- 重启 Obsidian
- 检查插件是否启用
- 查看插件兼容性

#### Q4: Git 冲突
- 使用 `git status` 查看冲突文件
- 手动编辑解决冲突
- 运行健康检查确保一致性

### 日志位置
- 应用日志: `logs/llm_compiler.log`
- 错误日志: `logs/error.log`
- 访问日志: `logs/access.log`
