#!/usr/bin/env python3
"""
qmd 搜索封装 - 为 LLM Wiki 提供混合搜索功能

qmd 是一个本地 Markdown 混合检索引擎，支持 BM25 + 向量检索。
此脚本提供 Python API 封装和命令行界面。

功能：
1. 关键词搜索 (BM25)
2. 语义搜索 (向量)
3. 混合搜索 (BM25 + 向量加权)
4. 搜索结果处理和格式化
5. 搜索索引管理

注意：需要先安装 qmd CLI 工具：
https://github.com/qdrant/qmd

作者: LLM Wiki 项目
版本: 0.1.0
"""

import os
import sys
import argparse
import logging
import json
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from enum import Enum
import tempfile

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/search.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


class SearchType(Enum):
    """搜索类型"""
    KEYWORD = "keyword"  # BM25 关键词搜索
    SEMANTIC = "semantic"  # 向量语义搜索
    HYBRID = "hybrid"  # 混合搜索


@dataclass
class SearchResult:
    """搜索结果"""
    rank: int
    score: float
    file_path: Path
    title: Optional[str] = None
    snippet: Optional[str] = None
    content_preview: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SearchConfig:
    """搜索配置"""
    wiki_dir: str = "02-wiki"
    index_dir: str = ".qmd"  # qmd 索引目录
    default_limit: int = 10
    keyword_weight: float = 0.5  # 混合搜索中关键词的权重
    semantic_weight: float = 0.5  # 混合搜索中语义的权重
    min_score: float = 0.1  # 最低分数阈值
    enable_snippets: bool = True
    enable_highlighting: bool = True


class QmdSearchWrapper:
    """qmd 搜索封装类"""

    def __init__(self, config: SearchConfig):
        self.config = config
        self.wiki_dir = Path(config.wiki_dir)
        self.index_dir = Path(config.index_dir)

        # 检查 qmd 是否安装
        if not self._check_qmd_installed():
            logger.warning("qmd 未安装，部分功能可能受限")
            logger.info("请从 https://github.com/qdrant/qmd 安装 qmd")

    def _check_qmd_installed(self) -> bool:
        """检查 qmd 是否安装"""
        try:
            result = subprocess.run(["qmd", "--version"],
                                  capture_output=True, text=True, timeout=5)
            return result.returncode == 0
        except (subprocess.SubprocessError, FileNotFoundError):
            return False

    def initialize_index(self, force: bool = False) -> bool:
        """初始化搜索索引"""
        if not self._check_qmd_installed():
            logger.error("qmd 未安装，无法初始化索引")
            return False

        if self.index_dir.exists() and not force:
            logger.info(f"索引已存在: {self.index_dir}")
            return True

        try:
            # 创建索引目录
            self.index_dir.mkdir(parents=True, exist_ok=True)

            # 运行 qmd init
            cmd = ["qmd", "init", str(self.wiki_dir), "--index-dir", str(self.index_dir)]
            logger.info(f"运行命令: {' '.join(cmd)}")

            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)

            if result.returncode == 0:
                logger.info("索引初始化成功")
                return True
            else:
                logger.error(f"索引初始化失败: {result.stderr}")
                return False

        except subprocess.TimeoutExpired:
            logger.error("索引初始化超时（300秒）")
            return False
        except Exception as e:
            logger.exception(f"索引初始化异常: {e}")
            return False

    def update_index(self) -> bool:
        """更新搜索索引"""
        if not self._check_qmd_installed():
            logger.error("qmd 未安装，无法更新索引")
            return False

        if not self.index_dir.exists():
            logger.warning("索引不存在，尝试初始化")
            return self.initialize_index()

        try:
            # 运行 qmd update
            cmd = ["qmd", "update", "--index-dir", str(self.index_dir)]
            logger.info(f"运行命令: {' '.join(cmd)}")

            result = subprocess.run(cmd, capture_output=True, text=True, timeout=180)

            if result.returncode == 0:
                logger.info("索引更新成功")
                return True
            else:
                logger.error(f"索引更新失败: {result.stderr}")
                return False

        except subprocess.TimeoutExpired:
            logger.error("索引更新超时（180秒）")
            return False
        except Exception as e:
            logger.exception(f"索引更新异常: {e}")
            return False

    def search(self, query: str, search_type: SearchType = SearchType.HYBRID,
               limit: Optional[int] = None, threshold: Optional[float] = None) -> List[SearchResult]:
        """执行搜索"""
        if not self._check_qmd_installed():
            logger.error("qmd 未安装，无法搜索")
            return []

        if not self.index_dir.exists():
            logger.warning("索引不存在，尝试初始化")
            if not self.initialize_index():
                return []

        limit = limit or self.config.default_limit
        threshold = threshold or self.config.min_score

        try:
            # 构建 qmd 搜索命令
            cmd = ["qmd", "search", query, "--index-dir", str(self.index_dir), "--limit", str(limit)]

            # 添加搜索类型参数
            if search_type == SearchType.KEYWORD:
                cmd.extend(["--mode", "keyword"])
            elif search_type == SearchType.SEMANTIC:
                cmd.extend(["--mode", "semantic"])
            elif search_type == SearchType.HYBRID:
                cmd.extend(["--mode", "hybrid", "--keyword-weight", str(self.config.keyword_weight),
                          "--semantic-weight", str(self.config.semantic_weight)])

            # 添加其他参数
            if self.config.enable_snippets:
                cmd.extend(["--snippets"])
            if self.config.enable_highlighting:
                cmd.extend(["--highlight"])

            cmd.extend(["--format", "json"])

            logger.debug(f"运行命令: {' '.join(cmd)}")

            # 执行搜索
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)

            if result.returncode != 0:
                logger.error(f"搜索失败: {result.stderr}")
                return []

            # 解析 JSON 结果
            search_results = self._parse_qmd_results(result.stdout, threshold)
            logger.info(f"搜索 '{query}' 返回 {len(search_results)} 个结果")
            return search_results

        except subprocess.TimeoutExpired:
            logger.error("搜索超时（30秒）")
            return []
        except Exception as e:
            logger.exception(f"搜索异常: {e}")
            return []

    def _parse_qmd_results(self, json_output: str, threshold: float) -> List[SearchResult]:
        """解析 qmd 的 JSON 输出"""
        try:
            data = json.loads(json_output)
            results = []

            for i, item in enumerate(data.get("results", [])):
                score = item.get("score", 0.0)
                if score < threshold:
                    continue

                file_path = Path(item.get("path", ""))
                if not file_path.exists():
                    continue

                # 提取标题和片段
                title = item.get("title") or self._extract_title_from_file(file_path)
                snippet = item.get("snippet")

                result = SearchResult(
                    rank=i + 1,
                    score=score,
                    file_path=file_path,
                    title=title,
                    snippet=snippet,
                    metadata=item.get("metadata", {})
                )

                results.append(result)

            return results

        except json.JSONDecodeError as e:
            logger.error(f"解析 JSON 结果失败: {e}")
            return []
        except Exception as e:
            logger.exception(f"解析搜索结果异常: {e}")
            return []

    def _extract_title_from_file(self, file_path: Path) -> str:
        """从文件中提取标题"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                first_line = f.readline().strip()
                if first_line.startswith('# '):
                    return first_line[2:].strip()
        except Exception:
            pass
        return file_path.stem

    def search_keyword(self, query: str, limit: Optional[int] = None) -> List[SearchResult]:
        """关键词搜索 (BM25)"""
        return self.search(query, SearchType.KEYWORD, limit)

    def search_semantic(self, query: str, limit: Optional[int] = None) -> List[SearchResult]:
        """语义搜索 (向量)"""
        return self.search(query, SearchType.SEMANTIC, limit)

    def search_hybrid(self, query: str, limit: Optional[int] = None,
                     keyword_weight: Optional[float] = None,
                     semantic_weight: Optional[float] = None) -> List[SearchResult]:
        """混合搜索"""
        # 临时覆盖权重配置
        original_keyword_weight = self.config.keyword_weight
        original_semantic_weight = self.config.semantic_weight

        if keyword_weight is not None:
            self.config.keyword_weight = keyword_weight
        if semantic_weight is not None:
            self.config.semantic_weight = semantic_weight

        results = self.search(query, SearchType.HYBRID, limit)

        # 恢复原始配置
        self.config.keyword_weight = original_keyword_weight
        self.config.semantic_weight = original_semantic_weight

        return results

    def search_by_path(self, path_pattern: str, query: Optional[str] = None,
                      limit: Optional[int] = None) -> List[SearchResult]:
        """在指定路径下搜索"""
        if not query:
            # 如果没有查询词，返回该路径下的所有文件
            return self._list_files_by_path(path_pattern, limit)

        # TODO: 实现路径过滤的搜索
        # 当前版本不支持路径过滤，先进行全局搜索然后过滤
        all_results = self.search(query, SearchType.HYBRID, limit * 2 if limit else None)
        filtered = []

        for result in all_results:
            if path_pattern in str(result.file_path):
                filtered.append(result)
                if limit and len(filtered) >= limit:
                    break

        return filtered

    def _list_files_by_path(self, path_pattern: str, limit: Optional[int]) -> List[SearchResult]:
        """列出指定路径下的文件"""
        import glob

        results = []
        search_path = self.wiki_dir / path_pattern

        try:
            files = list(search_path.rglob("*.md"))
            if not files:
                # 尝试 glob 模式
                pattern = str(self.wiki_dir / path_pattern / "*.md")
                files = [Path(f) for f in glob.glob(pattern, recursive=True)]

            for i, file_path in enumerate(files[:limit or len(files)]):
                title = self._extract_title_from_file(file_path)
                result = SearchResult(
                    rank=i + 1,
                    score=1.0,  # 列表模式分数为1
                    file_path=file_path,
                    title=title,
                    metadata={"list_mode": True}
                )
                results.append(result)

        except Exception as e:
            logger.error(f"列出文件失败: {e}")

        return results

    def get_related_concepts(self, concept: str, limit: int = 5) -> List[Tuple[str, float]]:
        """获取相关概念（基于共同出现）"""
        # TODO: 实现基于图分析的相关概念发现
        # 当前版本使用简单的文本分析

        try:
            # 搜索该概念
            concept_results = self.search(concept, SearchType.KEYWORD, limit=20)

            # 提取相关概念
            related = defaultdict(int)
            for result in concept_results:
                # 读取文件内容，提取其他概念
                try:
                    with open(result.file_path, 'r', encoding='utf-8') as f:
                        content = f.read()

                    # 提取双链概念
                    import re
                    concepts_in_file = re.findall(r'\[\[([^\]]+)\]\]', content)
                    for c in concepts_in_file:
                        if c != concept:
                            related[c] += 1

                except Exception:
                    continue

            # 排序并返回
            sorted_related = sorted(related.items(), key=lambda x: x[1], reverse=True)
            return [(concept, count / len(concept_results)) for concept, count in sorted_related[:limit]]

        except Exception as e:
            logger.error(f"获取相关概念失败: {e}")
            return []

    def generate_search_report(self, query: str, results: List[SearchResult]) -> str:
        """生成搜索报告"""
        report = f"# 搜索报告\n\n"
        report += f"**查询**: {query}\n"
        report += f"**时间**: {datetime.now().isoformat()}\n"
        report += f"**结果数量**: {len(results)}\n\n"

        report += "## 搜索结果\n\n"

        for result in results:
            report += f"### {result.rank}. {result.title or result.file_path.stem}\n"
            report += f"**分数**: {result.score:.3f}\n"
            report += f"**路径**: `{result.file_path}`\n"

            if result.snippet:
                report += f"**相关片段**: {result.snippet}\n"

            report += f"**预览**: [[{result.file_path.stem}]]\n\n"

        return report

    def save_search_results(self, query: str, results: List[SearchResult],
                          output_dir: Optional[Path] = None) -> Path:
        """保存搜索结果到文件"""
        if output_dir is None:
            output_dir = Path("logs/searches")

        output_dir.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_query = self._make_filename_safe(query)
        output_path = output_dir / f"search_{timestamp}_{safe_query}.md"

        report = self.generate_search_report(query, results)

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(report)

        logger.info(f"搜索结果已保存: {output_path}")
        return output_path

    def _make_filename_safe(self, text: str) -> str:
        """创建安全的文件名"""
        import re
        safe = re.sub(r'[<>:"/\\|?*]', '_', text)
        safe = safe.replace(' ', '_')
        if len(safe) > 50:
            safe = safe[:50]
        return safe


def load_config(config_path: str = "config/search_config.yaml") -> SearchConfig:
    """从配置文件加载配置"""
    default_config = SearchConfig()

    if not Path(config_path).exists():
        logger.warning(f"配置文件不存在: {config_path}，使用默认配置")
        return default_config

    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config_data = yaml.safe_load(f)

        if config_data:
            # 更新配置
            for key, value in config_data.items():
                if hasattr(default_config, key):
                    setattr(default_config, key, value)

        logger.info(f"从 {config_path} 加载配置")
        return default_config

    except Exception as e:
        logger.error(f"加载配置文件失败: {e}")
        return default_config


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="qmd 搜索封装工具")
    parser.add_argument("query", nargs="?", help="搜索查询词")
    parser.add_argument("--config", "-c", default="config/search_config.yaml",
                       help="配置文件路径")
    parser.add_argument("--type", "-t", choices=["keyword", "semantic", "hybrid"],
                       default="hybrid", help="搜索类型")
    parser.add_argument("--limit", "-l", type=int, default=10,
                       help="结果数量限制")
    parser.add_argument("--path", "-p", help="限制搜索路径")
    parser.add_argument("--init", action="store_true",
                       help="初始化索引")
    parser.add_argument("--update", action="store_true",
                       help="更新索引")
    parser.add_argument("--output", "-o", help="输出结果文件")
    parser.add_argument("--verbose", "-v", action="store_true",
                       help="详细输出模式")

    args = parser.parse_args()

    # 设置日志级别
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # 加载配置
    config = load_config(args.config)

    # 创建搜索封装实例
    search_wrapper = QmdSearchWrapper(config)

    # 处理索引操作
    if args.init:
        success = search_wrapper.initialize_index(force=True)
        sys.exit(0 if success else 1)

    if args.update:
        success = search_wrapper.update_index()
        sys.exit(0 if success else 1)

    # 执行搜索
    if not args.query:
        parser.print_help()
        sys.exit(1)

    # 确定搜索类型
    search_type_map = {
        "keyword": SearchType.KEYWORD,
        "semantic": SearchType.SEMANTIC,
        "hybrid": SearchType.HYBRID
    }
    search_type = search_type_map[args.type]

    # 执行搜索
    if args.path:
        results = search_wrapper.search_by_path(args.path, args.query, args.limit)
    else:
        results = search_wrapper.search(args.query, search_type, args.limit)

    # 输出结果
    if not results:
        print("未找到相关结果")
        sys.exit(1)

    # 显示结果
    print(f"找到 {len(results)} 个相关结果:\n")
    for i, result in enumerate(results, 1):
        print(f"{i}. [{result.score:.3f}] {result.title or result.file_path.stem}")
        print(f"   路径: {result.file_path}")
        if result.snippet:
            print(f"   片段: {result.snippet[:100]}...")
        print()

    # 保存结果
    if args.output:
        output_path = Path(args.output)
        search_wrapper.save_search_results(args.query, results, output_path.parent)
        print(f"结果已保存到: {args.output}")

    # 生成临时报告文件
    else:
        report_path = search_wrapper.save_search_results(args.query, results)
        print(f"详细报告: {report_path}")


if __name__ == "__main__":
    # 导入必要的模块
    import yaml
    from datetime import datetime
    from collections import defaultdict

    sys.exit(main())