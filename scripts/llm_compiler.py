#!/usr/bin/env python3
"""
LLM Wiki 编译器 - 将原始文档编译为结构化 Wiki 知识库

基于 Karpathy 推荐的 LLM Wiki 工作流程，使用 LLM 将只读原始文档
一次性编译为带关联网络、可溯源的结构化 Markdown 知识库。

功能：
1. 读取原始数据源（Markdown 文件）
2. 使用 LLM 提取核心概念、论点、数据
3. 对比现有 Wiki 内容，融合新知识
4. 生成结构化 Wiki 页面，自动添加双链
5. 支持增量更新和批量处理

作者: LLM Wiki 项目
版本: 0.1.0
"""

import os
import sys
import argparse
import logging
import yaml
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
import hashlib

# LangChain 相关导入
try:

  
    from langchain_text_splitters import RecursiveCharacterTextSplitter
    from langchain_core.documents import Document
    from langchain_core.prompts import PromptTemplate
    from langchain_community.llms import OpenAI
    from langchain_openai import ChatOpenAI
    import dashscope
    from dashscope import Generation
except ImportError as e:
    print(f"错误: 缺少必要的依赖包。请运行: pip install -r requirements.txt")
    print(f"详细错误: {e}")
    sys.exit(1)

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/llm_compiler.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


@dataclass
class CompilationConfig:
    """编译配置"""
    provider: str = "deepseek"  # "tongyi" 或 "openai"
    model: str = "deepseek-chat"
    temperature: float = 0.3
    max_tokens: int = 4000
    chunk_size: int = 2000
    chunk_overlap: int = 200
    raw_sources_dir: str = "01-raw-sources"
    wiki_dir: str = "02-wiki"
    templates_dir: str = "templates"
    min_concept_length: int = 2
    max_concepts_per_page: int = 20
    similarity_threshold: float = 0.7


@dataclass
class SourceDocument:
    """原始文档"""
    path: Path
    content: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    hash: str = ""

    def __post_init__(self):
        """计算文档哈希值用于变更检测"""
        content_hash = hashlib.md5(self.content.encode()).hexdigest()
        self.hash = f"{self.path.name}_{content_hash[:8]}"


@dataclass
class WikiPage:
    """Wiki页面"""
    title: str
    content: str
    concepts: List[str] = field(default_factory=list)
    sources: List[str] = field(default_factory=list)
    backlinks: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    filepath: Optional[Path] = None


class LLMCompiler:
    """LLM Wiki 编译器核心类"""

    def __init__(self, config: CompilationConfig):
        self.config = config
        self.llm = self._init_llm()
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=config.chunk_size,
            chunk_overlap=config.chunk_overlap,
            length_function=len,
            separators=["\n\n", "\n", "。", "！", "？", "；", "，", " ", ""]
        )
        self.concept_registry: Dict[str, List[str]] = {}  # 概念 -> 页面路径
        self.existing_pages: Dict[str, WikiPage] = {}

    def _init_llm(self):
        """初始化 LLM 客户端"""
        if self.config.provider == "openai":
            api_key = self._get_openai_api_key()
            base_url = self._get_openai_base_url()
            return ChatOpenAI(
                model=self.config.model,
                temperature=self.config.temperature,
                max_tokens=self.config.max_tokens,
                api_key=api_key,
                base_url=base_url
            )
        elif self.config.provider == "tongyi":
            # 通义千问通过 DashScope SDK
            # 注意: 这里需要配置 DASHSCOPE_API_KEY 环境变量
            os.environ["DASHSCOPE_API_KEY"] = self._get_tongyi_api_key()
            # 返回一个兼容 LangChain 的包装器
            return self._create_tongyi_wrapper()
        elif self.config.provider == "deepseek":
            # DeepSeek 使用 OpenAI 兼容 API
            api_key = self._get_deepseek_api_key()
            base_url = self._get_deepseek_base_url()
            return ChatOpenAI(
                model=self.config.model,
                temperature=self.config.temperature,
                max_tokens=self.config.max_tokens,
                api_key=api_key,
                base_url=base_url
            )
        else:
            raise ValueError(f"不支持的 LLM 提供商: {self.config.provider}")

    def _get_tongyi_api_key(self) -> str:
        """获取通义千问 API 密钥"""
        # 从环境变量或配置文件读取
        api_key = os.getenv("DASHSCOPE_API_KEY")
        if not api_key:
            # 尝试从配置文件读取
            config_path = Path("config/llm_config.yaml")
            if config_path.exists():
                with open(config_path, 'r', encoding='utf-8') as f:
                    config = yaml.safe_load(f)
                    api_key = config.get("tongyi", {}).get("api_key")

        if not api_key:
            raise ValueError("未找到通义千问 API 密钥。请设置 DASHSCOPE_API_KEY 环境变量或配置 config/llm_config.yaml")

        return api_key

    def _create_tongyi_wrapper(self):
        """创建通义千问的 LangChain 包装器"""
        # 这里创建一个简单的包装器类
        # 实际实现可能需要更复杂的集成
        class TongyiWrapper:
            def __init__(self, model: str, temperature: float):
                self.model = model
                self.temperature = temperature

            def invoke(self, prompt: str) -> str:
                """调用通义千问 API"""
                try:
                    response = Generation.call(
                        model=self.model,
                        prompt=prompt,
                        temperature=self.temperature
                    )
                    if response.status_code == 200:
                        return response.output.text
                    else:
                        logger.error(f"通义千问 API 错误: {response}")
                        return ""
                except Exception as e:
                    logger.error(f"调用通义千问 API 失败: {e}")
                    return ""

        return TongyiWrapper(self.config.model, self.config.temperature)

    def _get_deepseek_api_key(self) -> str:
        """获取 DeepSeek API 密钥"""
        # 从环境变量或配置文件读取
        api_key = os.getenv("DEEPSEEK_API_KEY")
        if not api_key:
            # 尝试从配置文件读取
            config_path = Path("config/llm_config.yaml")
            if config_path.exists():
                with open(config_path, 'r', encoding='utf-8') as f:
                    config = yaml.safe_load(f)
                    api_key = config.get("deepseek", {}).get("api_key")

        if not api_key:
            raise ValueError("未找到 DeepSeek API 密钥。请设置 DEEPSEEK_API_KEY 环境变量或配置 config/llm_config.yaml")

        return api_key

    def _get_deepseek_base_url(self) -> str:
        """获取 DeepSeek API 基础地址"""
        # 从环境变量或配置文件读取
        base_url = os.getenv("DEEPSEEK_BASE_URL")
        if not base_url:
            # 尝试从配置文件读取
            config_path = Path("config/llm_config.yaml")
            if config_path.exists():
                with open(config_path, 'r', encoding='utf-8') as f:
                    config = yaml.safe_load(f)
                    base_url = config.get("deepseek", {}).get("base_url")

        if not base_url:
            # 默认地址
            base_url = "https://api.deepseek.com"

        return base_url

    def _get_openai_api_key(self) -> str:
        """获取 OpenAI API 密钥"""
        # 从环境变量或配置文件读取
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            # 尝试从配置文件读取
            config_path = Path("config/llm_config.yaml")
            if config_path.exists():
                with open(config_path, 'r', encoding='utf-8') as f:
                    config = yaml.safe_load(f)
                    api_key = config.get("openai", {}).get("api_key")

        if not api_key:
            raise ValueError("未找到 OpenAI API 密钥。请设置 OPENAI_API_KEY 环境变量或配置 config/llm_config.yaml")

        return api_key

    def _get_openai_base_url(self) -> str:
        """获取 OpenAI API 基础地址"""
        # 从环境变量或配置文件读取
        base_url = os.getenv("OPENAI_BASE_URL")
        if not base_url:
            # 尝试从配置文件读取
            config_path = Path("config/llm_config.yaml")
            if config_path.exists():
                with open(config_path, 'r', encoding='utf-8') as f:
                    config = yaml.safe_load(f)
                    base_url = config.get("openai", {}).get("base_url")

        if not base_url:
            # 默认地址
            base_url = "https://api.openai.com/v1"

        return base_url

    def load_source_documents(self) -> List[SourceDocument]:
        """加载原始文档"""
        sources_dir = Path(self.config.raw_sources_dir)
        if not sources_dir.exists():
            logger.warning(f"原始数据目录不存在: {sources_dir}")
            return []

        documents = []
        for md_file in sources_dir.rglob("*.md"):
            try:
                with open(md_file, 'r', encoding='utf-8') as f:
                    content = f.read()

                # 提取元数据
                metadata = {
                    "source_path": str(md_file),
                    "source_type": md_file.parent.name,
                    "created_date": datetime.fromtimestamp(md_file.stat().st_ctime).isoformat(),
                    "file_size": md_file.stat().st_size
                }

                doc = SourceDocument(path=md_file, content=content, metadata=metadata)
                documents.append(doc)
                logger.info(f"加载文档: {md_file} ({len(content)} 字符)")

            except Exception as e:
                logger.error(f"加载文档失败 {md_file}: {e}")

        logger.info(f"共加载 {len(documents)} 个原始文档")
        return documents

    def load_existing_wiki(self):
        """加载现有 Wiki 页面，构建概念注册表"""
        wiki_dir = Path(self.config.wiki_dir)
        if not wiki_dir.exists():
            logger.info(f"Wiki 目录不存在，将创建: {wiki_dir}")
            return

        for md_file in wiki_dir.rglob("*.md"):
            try:
                with open(md_file, 'r', encoding='utf-8') as f:
                    content = f.read()

                # 提取标题（第一个 # 标题）
                title = self._extract_title(content) or md_file.stem

                # 提取概念（双链 [[概念]]）
                concepts = self._extract_concepts(content)

                page = WikiPage(
                    title=title,
                    content=content,
                    concepts=concepts,
                    filepath=md_file
                )

                self.existing_pages[title] = page

                # 注册概念
                for concept in concepts:
                    if concept not in self.concept_registry:
                        self.concept_registry[concept] = []
                    self.concept_registry[concept].append(str(md_file))

            except Exception as e:
                logger.error(f"加载 Wiki 页面失败 {md_file}: {e}")

        logger.info(f"加载 {len(self.existing_pages)} 个现有 Wiki 页面，注册 {len(self.concept_registry)} 个概念")

    def _extract_title(self, content: str) -> Optional[str]:
        """从 Markdown 内容提取标题"""
        lines = content.strip().split('\n')
        for line in lines:
            line = line.strip()
            if line.startswith('# '):
                return line[2:].strip()
            elif line.startswith('## '):
                return line[3:].strip()
        return None

    def _extract_concepts(self, content: str) -> List[str]:
        """从 Markdown 内容提取概念（双链）"""
        import re
        # 匹配 [[概念]] 格式
        pattern = r'\[\[([^\]]+)\]\]'
        matches = re.findall(pattern, content)
        return list(set(matches))  # 去重

    def compile_document(self, source_doc: SourceDocument) -> List[WikiPage]:
        """编译单个原始文档"""
        logger.info(f"开始编译文档: {source_doc.path.name}")

        # 1. 文本分块
        chunks = self.text_splitter.split_text(source_doc.content)
        logger.debug(f"文档分块为 {len(chunks)} 个片段")

        # 2. 提取核心概念
        all_concepts = []
        for i, chunk in enumerate(chunks):
            concepts = self._extract_concepts_with_llm(chunk)
            all_concepts.extend(concepts)
            logger.debug(f"片段 {i+1}/{len(chunks)} 提取到 {len(concepts)} 个概念")

        # 去重
        all_concepts = list(set(all_concepts))
        logger.info(f"从文档中提取到 {len(all_concepts)} 个唯一概念")

        # 3. 为每个概念创建/更新 Wiki 页面
        new_pages = []
        for concept in all_concepts[:self.config.max_concepts_per_page]:
            page = self._create_or_update_page(concept, source_doc, chunks)
            if page:
                new_pages.append(page)

        return new_pages

    def _extract_concepts_with_llm(self, text: str) -> List[str]:
        """使用 LLM 从文本中提取核心概念"""
        prompt = f"""请从以下文本中提取核心概念和关键词。只返回概念列表，每个概念一行，不要编号，不要解释。

文本内容：
{text[:1000]}  # 限制文本长度

核心概念："""

        # try:
        #     response = self.llm.invoke(prompt)
        #     if response:
        #         # 按行分割，清理空白
        #         concepts = [line.strip() for line in response.strip().split('\n') if line.strip()]
        #         # 过滤太短的概念
        #         concepts = [c for c in concepts if len(c) >= self.config.min_concept_length]
        #         return concepts
        # except Exception as e:
        #     logger.error(f"LLM 提取概念失败: {e}")

        # return []
        try:
            response = self.llm.invoke(prompt)
            
            # 【关键修复】处理 AIMessage 对象
            if hasattr(response, 'content'):
                response_text = response.content
            else:
                response_text = response
                
            if response_text:
                # 按行分割，清理空白
                concepts = [line.strip() for line in response_text.strip().split('\n') if line.strip()]
                # 过滤太短的概念
                concepts = [c for c in concepts if len(c) >= self.config.min_concept_length]
                return concepts
        except Exception as e:
            logger.error(f"LLM 提取概念失败: {e}")

        return []

    def _create_or_update_page(self, concept: str, source_doc: SourceDocument, chunks: List[str]) -> Optional[WikiPage]:
        """创建或更新 Wiki 页面"""
        # 检查是否已存在该概念的页面
        existing_page = self.existing_pages.get(concept)

        if existing_page:
            # 更新现有页面
            return self._update_existing_page(existing_page, concept, source_doc, chunks)
        else:
            # 创建新页面
            return self._create_new_page(concept, source_doc, chunks)

    def _create_new_page(self, concept: str, source_doc: SourceDocument, chunks: List[str]) -> Optional[WikiPage]:
        """创建新 Wiki 页面"""
        # 使用 LLM 生成页面内容
        relevant_chunks = self._find_relevant_chunks(concept, chunks)
        if not relevant_chunks:
            logger.warning(f"未找到概念 '{concept}' 的相关内容")
            return None

        content = self._generate_page_content(concept, relevant_chunks, source_doc)
        if not content:
            return None

        # 提取页面中的概念
        page_concepts = self._extract_concepts(content)

        # 确定文件路径
        filepath = self._determine_page_path(concept)

        page = WikiPage(
            title=concept,
            content=content,
            concepts=page_concepts,
            sources=[str(source_doc.path)],
            filepath=filepath
        )

        # 更新注册表
        self.existing_pages[concept] = page
        for c in page_concepts:
            if c not in self.concept_registry:
                self.concept_registry[c] = []
            self.concept_registry[c].append(str(filepath))

        logger.info(f"创建新页面: {concept} -> {filepath}")
        return page

    def _update_existing_page(self, existing_page: WikiPage, concept: str,
                            source_doc: SourceDocument, chunks: List[str]) -> Optional[WikiPage]:
        """更新现有 Wiki 页面"""
        # 检查源文档是否已在引用中
        if str(source_doc.path) in existing_page.sources:
            logger.debug(f"概念 '{concept}' 已包含当前源文档，跳过更新")
            return None

        # 查找相关内容
        relevant_chunks = self._find_relevant_chunks(concept, chunks)
        if not relevant_chunks:
            return None

        # 使用 LLM 决定如何补充内容
        update_content = self._generate_update_content(concept, relevant_chunks, existing_page.content, source_doc)
        if not update_content:
            return None

        # 合并内容
        merged_content = self._merge_page_content(existing_page.content, update_content)

        # 更新页面
        existing_page.content = merged_content
        existing_page.sources.append(str(source_doc.path))

        # 重新提取概念
        existing_page.concepts = self._extract_concepts(merged_content)

        logger.info(f"更新页面: {concept}")
        return existing_page

    def _find_relevant_chunks(self, concept: str, chunks: List[str]) -> List[str]:
        """查找包含概念的相关文本块"""
        relevant = []
        for chunk in chunks:
            if concept.lower() in chunk.lower():
                relevant.append(chunk)
        return relevant

    def _generate_page_content(self, concept: str, relevant_chunks: List[str],
                             source_doc: SourceDocument) -> str:
        """使用 LLM 生成 Wiki 页面内容"""
        # 构建上下文
        context = "\n\n".join(relevant_chunks[:3])  # 使用前3个相关块

        prompt = f"""请为概念 "{concept}" 创建一个结构化的 Wiki 页面。

相关文本内容：
{context}

请按照以下格式创建页面：
1. 使用一级标题作为概念名称
2. 添加定义部分（如果可能）
3. 添加核心内容部分，总结关键信息
4. 添加来源部分，列出参考来源
5. 添加相关概念部分，列出相关概念（使用双链格式 [[相关概念]]）
6. 确保内容清晰、准确、结构化

注意：使用 Markdown 格式，适当使用二级、三级标题。"""

        # try:
        #     response = self.llm.invoke(prompt)
        #     if response:
        #         # 添加来源信息
        #         source_info = f"\n\n## 来源\n- 文档: {source_doc.path.name}\n- 路径: {source_doc.path}\n- 日期: {datetime.now().isoformat()[:10]}"
        #         return response + source_info
        # except Exception as e:
        #     logger.error(f"生成页面内容失败: {e}")

        # return ""
        try:
            response = self.llm.invoke(prompt)
            
            # 【关键修复】处理 AIMessage 对象
            if hasattr(response, 'content'):
                response_text = response.content
            else:
                response_text = response
                
            if response_text:
                # 添加来源信息
                source_info = f"\n\n## 来源\n- 文档: {source_doc.path.name}\n- 路径: {source_doc.path}\n- 日期: {datetime.now().isoformat()[:10]}"
                return response_text + source_info
        except Exception as e:
            logger.error(f"生成页面内容失败: {e}")

        return ""


    def _generate_update_content(self, concept: str, relevant_chunks: List[str],
                               existing_content: str, source_doc: SourceDocument) -> str:
        """生成更新内容"""
        context = "\n\n".join(relevant_chunks[:2])

        prompt = f"""概念 "{concept}" 已有以下 Wiki 页面内容：

现有内容：
{existing_content[:1000]}

新发现的相关内容：
{context}

请生成需要添加到现有页面中的补充内容。注意：
1. 不要重复现有内容
2. 只添加新的、有价值的信息
3. 如果新内容与现有内容冲突，标注"冲突注意："
4. 保持 Markdown 格式

补充内容："""

        # try:
        #     response = self.llm.invoke(prompt)
        #     return response if response else ""
        # except Exception as e:
        #     logger.error(f"生成更新内容失败: {e}")
        #     return ""
        try:
            response = self.llm.invoke(prompt)
            
            # 【关键修复】处理 AIMessage 对象
            if hasattr(response, 'content'):
                response_text = response.content
            else:
                response_text = response
                
            return response_text if response_text else ""
        except Exception as e:
            logger.error(f"生成更新内容失败: {e}")
            return ""
        
    def _merge_page_content(self, existing: str, update: str) -> str:
        """合并页面内容"""
        # 简单的合并策略：将更新内容添加到现有内容末尾
        # 实际实现可能需要更智能的合并
        return existing + "\n\n---\n\n" + update

    def _determine_page_path(self, concept: str) -> Path:
        """确定页面保存路径"""
        # 简单策略：按首字母分类
        first_char = concept[0].upper() if concept else "Other"
        if first_char.isalpha():
            category = f"Domain-{first_char}"
        else:
            category = "Domain-Other"

        category_dir = Path(self.config.wiki_dir) / category
        category_dir.mkdir(parents=True, exist_ok=True)

        # 创建安全的文件名
        safe_name = self._make_filename_safe(concept)
        return category_dir / f"{safe_name}.md"

    def _make_filename_safe(self, text: str) -> str:
        """创建安全的文件名"""
        import re
        # 替换不安全的字符
        safe = re.sub(r'[<>:"/\\|?*]', '_', text)
        # 限制长度
        if len(safe) > 100:
            safe = safe[:100]
        return safe

    def save_pages(self, pages: List[WikiPage]):
        """保存 Wiki 页面"""
        saved_count = 0
        for page in pages:
            if page.filepath:
                try:
                    page.filepath.parent.mkdir(parents=True, exist_ok=True)
                    with open(page.filepath, 'w', encoding='utf-8') as f:
                        f.write(page.content)
                    saved_count += 1
                    logger.info(f"保存页面: {page.filepath}")
                except Exception as e:
                    logger.error(f"保存页面失败 {page.filepath}: {e}")

        logger.info(f"共保存 {saved_count} 个页面")

    def run(self, incremental: bool = False) -> bool:
        """运行编译过程"""
        logger.info("=" * 60)
        logger.info("开始 LLM Wiki 编译过程")
        logger.info(f"模式: {'增量编译' if incremental else '全量编译'}")
        logger.info("=" * 60)

        # 加载现有 Wiki
        self.load_existing_wiki()

        # 加载原始文档
        source_docs = self.load_source_documents()
        if not source_docs:
            logger.warning("未找到原始文档，编译终止")
            return False

        # 编译每个文档
        all_new_pages = []
        for source_doc in source_docs:
            # TODO: 增量编译需要检查文档是否已处理
            new_pages = self.compile_document(source_doc)
            all_new_pages.extend(new_pages)

        # 保存页面
        self.save_pages(all_new_pages)

        # 生成报告
        self._generate_report(all_new_pages, source_docs)

        logger.info("编译完成")
        return True

    def _generate_report(self, pages: List[WikiPage], source_docs: List[SourceDocument]):
        """生成编译报告"""
        report_dir = Path("logs/reports")
        report_dir.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_path = report_dir / f"compilation_report_{timestamp}.md"

        report_content = f"""# LLM Wiki 编译报告
生成时间: {datetime.now().isoformat()}

## 统计信息
- 处理原始文档: {len(source_docs)} 个
- 生成/更新页面: {len(pages)} 个
- 注册概念总数: {len(self.concept_registry)} 个

## 处理的原始文档
{chr(10).join(f"- {doc.path}" for doc in source_docs)}

## 生成的页面
{chr(10).join(f"- {page.title} -> {page.filepath}" for page in pages if page.filepath)}

## 概念注册表
注册了 {len(self.concept_registry)} 个概念及其关联页面。

"""

        with open(report_path, 'w', encoding='utf-8') as f:
            f.write(report_content)

        logger.info(f"报告已保存: {report_path}")


def load_config(config_path: str = "config/llm_config.yaml") -> CompilationConfig:
    """从配置文件加载配置"""
    default_config = CompilationConfig()

    if not Path(config_path).exists():
        logger.warning(f"配置文件不存在: {config_path}，使用默认配置")
        return default_config

    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config_data = yaml.safe_load(f)

        # 更新配置
        if config_data:
            if "provider" in config_data:
                default_config.provider = config_data["provider"]

            # 根据提供商读取模型名称
            provider = config_data.get("provider", "tongyi")
            if provider == "tongyi" and "tongyi" in config_data:
                default_config.model = config_data["tongyi"].get("model", "qwen-max")
            elif provider == "openai" and "openai" in config_data:
                default_config.model = config_data["openai"].get("model", "gpt-4-turbo-preview")
            elif provider == "deepseek" and "deepseek" in config_data:
                default_config.model = config_data["deepseek"].get("model", "deepseek-chat")
            elif "model" in config_data:  # 回退到顶级 model 字段
                default_config.model = config_data["model"]

            if "compilation" in config_data:
                comp = config_data["compilation"]
                if "temperature" in comp:
                    default_config.temperature = comp["temperature"]
                if "max_tokens" in comp:
                    default_config.max_tokens = comp["max_tokens"]
                if "chunk_size" in comp:
                    default_config.chunk_size = comp["chunk_size"]
                if "chunk_overlap" in comp:
                    default_config.chunk_overlap = comp["chunk_overlap"]
            if "extraction" in config_data:
                extr = config_data["extraction"]
                if "min_concept_length" in extr:
                    default_config.min_concept_length = extr["min_concept_length"]
                if "max_concepts_per_page" in extr:
                    default_config.max_concepts_per_page = extr["max_concepts_per_page"]
                if "similarity_threshold" in extr:
                    default_config.similarity_threshold = extr["similarity_threshold"]

        logger.info(f"从 {config_path} 加载配置")
        return default_config

    except Exception as e:
        logger.error(f"加载配置文件失败: {e}")
        return default_config


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="LLM Wiki 编译器")
    parser.add_argument("--config", "-c", default="config/llm_config.yaml",
                       help="配置文件路径")
    parser.add_argument("--incremental", "-i", action="store_true",
                       help="增量编译模式")
    parser.add_argument("--all", "-a", action="store_true",
                       help="全量编译模式（默认）")
    parser.add_argument("--debug", "-d", action="store_true",
                       help="调试模式")
    parser.add_argument("--dry-run", action="store_true",
                       help="试运行，不保存文件")

    args = parser.parse_args()

    # 设置日志级别
    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)

    # 加载配置
    config = load_config(args.config)

    # 创建编译器实例
    compiler = LLMCompiler(config)

    # 运行编译
    try:
        success = compiler.run(incremental=args.incremental or not args.all)
        if success:
            logger.info("编译成功完成")
            return 0
        else:
            logger.error("编译失败")
            return 1
    except KeyboardInterrupt:
        logger.info("编译被用户中断")
        return 130
    except Exception as e:
        logger.exception(f"编译过程发生错误: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())