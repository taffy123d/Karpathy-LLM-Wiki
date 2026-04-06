#!/usr/bin/env python3
"""
Wiki 健康检查脚本 - 检查知识库的一致性和完整性

功能：
1. 检查内容冲突（不同来源的矛盾信息）
2. 查找孤立页面（无入链的页面）
3. 检测死链（指向不存在的页面）
4. 检查过时内容（长时间未更新）
5. 验证来源完整性（缺失来源引用）
6. 检查格式一致性

作者: LLM Wiki 项目
版本: 0.1.0
"""

import os
import sys
import argparse
import logging
import yaml
import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Set, Tuple, Optional, Any
from dataclasses import dataclass, field
from collections import defaultdict
import hashlib

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/health_check.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


@dataclass
class HealthCheckConfig:
    """健康检查配置"""
    wiki_dir: str = "02-wiki"
    raw_sources_dir: str = "01-raw-sources"
    stale_days_threshold: int = 90  # 页面过时的天数阈值
    min_backlinks: int = 1  # 最小入链数（孤立页面阈值）
    check_conflicts: bool = True
    check_orphans: bool = True
    check_dead_links: bool = True
    check_stale_content: bool = True
    check_sources: bool = True
    check_format: bool = True


@dataclass
class WikiPageInfo:
    """Wiki 页面信息"""
    path: Path
    title: str
    content: str
    concepts: List[str]  # 页面中提到的概念（出链）
    backlinks: List[str] = field(default_factory=list)  # 指向此页面的页面（入链）
    sources: List[str] = field(default_factory=list)  # 来源文档
    last_modified: datetime = field(default_factory=datetime.now)
    created: datetime = field(default_factory=datetime.now)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class HealthIssue:
    """健康问题"""
    type: str  # conflict, orphan, dead_link, stale, source_missing, format
    severity: str  # low, medium, high, critical
    page_path: Optional[Path]
    description: str
    details: Dict[str, Any] = field(default_factory=dict)
    suggested_fix: Optional[str] = None


class WikiHealthChecker:
    """Wiki 健康检查器"""

    def __init__(self, config: HealthCheckConfig):
        self.config = config
        self.pages: Dict[str, WikiPageInfo] = {}  # 标题 -> 页面信息
        self.concept_to_pages: Dict[str, List[str]] = defaultdict(list)  # 概念 -> 页面标题列表
        self.issues: List[HealthIssue] = []
        self.stats = defaultdict(int)

    def load_wiki_pages(self):
        """加载所有 Wiki 页面"""
        wiki_dir = Path(self.config.wiki_dir)
        if not wiki_dir.exists():
            logger.warning(f"Wiki 目录不存在: {wiki_dir}")
            return

        for md_file in wiki_dir.rglob("*.md"):
            try:
                with open(md_file, 'r', encoding='utf-8') as f:
                    content = f.read()

                # 提取元数据
                stat = md_file.stat()
                created = datetime.fromtimestamp(stat.st_ctime)
                modified = datetime.fromtimestamp(stat.st_mtime)

                # 提取标题
                title = self._extract_title(content) or md_file.stem

                # 提取概念（出链）
                concepts = self._extract_concepts(content)

                # 提取来源
                sources = self._extract_sources(content)

                page_info = WikiPageInfo(
                    path=md_file,
                    title=title,
                    content=content,
                    concepts=concepts,
                    sources=sources,
                    created=created,
                    last_modified=modified
                )

                self.pages[title] = page_info

                # 注册概念
                for concept in concepts:
                    self.concept_to_pages[concept].append(title)

                logger.debug(f"加载页面: {title} ({len(concepts)} 个概念)")

            except Exception as e:
                logger.error(f"加载页面失败 {md_file}: {e}")

        logger.info(f"加载 {len(self.pages)} 个 Wiki 页面，注册 {len(self.concept_to_pages)} 个概念")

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
        # 匹配 [[概念]] 格式
        pattern = r'\[\[([^\]]+)\]\]'
        matches = re.findall(pattern, content)
        return list(set(matches))  # 去重

    def _extract_sources(self, content: str) -> List[str]:
        """从页面内容提取来源"""
        sources = []
        # 查找来源部分
        lines = content.split('\n')
        in_sources_section = False

        for line in lines:
            line_lower = line.lower()
            if '## 来源' in line_lower or '## sources' in line_lower:
                in_sources_section = True
                continue

            if in_sources_section:
                if line.strip().startswith('##'):  # 进入下一节
                    break
                # 提取文件路径
                if '路径:' in line or 'path:' in line:
                    parts = line.split(':')
                    if len(parts) > 1:
                        path = parts[1].strip()
                        if path:
                            sources.append(path)

        return sources

    def build_backlinks(self):
        """构建反向链接（入链）关系"""
        for title, page_info in self.pages.items():
            for concept in page_info.concepts:
                if concept in self.pages:
                    target_page = self.pages[concept]
                    if title not in target_page.backlinks:
                        target_page.backlinks.append(title)

        # 统计入链数
        backlink_counts = defaultdict(int)
        for page_info in self.pages.values():
            for backlink in page_info.backlinks:
                backlink_counts[backlink] += 1

        logger.info(f"构建反向链接完成，总入链数: {sum(backlink_counts.values())}")

    def check_all(self):
        """运行所有健康检查"""
        logger.info("=" * 60)
        logger.info("开始 Wiki 健康检查")
        logger.info("=" * 60)

        # 加载页面
        self.load_wiki_pages()
        if not self.pages:
            logger.warning("未找到 Wiki 页面，检查终止")
            return

        # 构建反向链接
        self.build_backlinks()

        # 运行各项检查
        if self.config.check_conflicts:
            self.check_content_conflicts()

        if self.config.check_orphans:
            self.check_orphan_pages()

        if self.config.check_dead_links:
            self.check_dead_links()

        if self.config.check_stale_content:
            self.check_stale_content()

        if self.config.check_sources:
            self.check_source_integrity()

        if self.config.check_format:
            self.check_format_consistency()

        # 生成报告
        self.generate_report()

    def check_content_conflicts(self):
        """检查内容冲突（相同概念的不同定义）"""
        logger.info("检查内容冲突...")

        # 对于每个概念，检查所有相关页面的一致性
        for concept, page_titles in self.concept_to_pages.items():
            if len(page_titles) <= 1:
                continue  # 只有一个页面提到此概念

            # 检查这些页面是否都有相同的定义
            definitions = []
            for title in page_titles:
                page = self.pages[title]
                definition = self._extract_definition(page.content)
                if definition:
                    definitions.append((title, definition))

            # 比较定义
            if len(definitions) > 1:
                # 简单的文本相似度检查
                unique_defs = set(def[1] for def in definitions)
                if len(unique_defs) > 1:
                    issue = HealthIssue(
                        type="conflict",
                        severity="medium",
                        page_path=None,
                        description=f"概念 '{concept}' 在不同页面中有不同的定义",
                        details={
                            "concept": concept,
                            "definitions": definitions,
                            "pages": page_titles
                        },
                        suggested_fix="请人工审查这些页面，统一概念定义或添加说明标注差异"
                    )
                    self.issues.append(issue)
                    self.stats["conflicts"] += 1

        logger.info(f"发现 {self.stats['conflicts']} 个内容冲突")

    def _extract_definition(self, content: str) -> Optional[str]:
        """从页面内容提取定义"""
        lines = content.split('\n')
        for i, line in enumerate(lines):
            line_lower = line.lower()
            if '定义' in line_lower or 'definition' in line_lower:
                # 返回接下来的几行作为定义
                definition_lines = []
                for j in range(i + 1, min(i + 5, len(lines))):
                    if lines[j].strip() and not lines[j].startswith('#'):
                        definition_lines.append(lines[j].strip())
                if definition_lines:
                    return ' '.join(definition_lines[:3])  # 最多3行
        return None

    def check_orphan_pages(self):
        """检查孤立页面（无入链的页面）"""
        logger.info("检查孤立页面...")

        for title, page_info in self.pages.items():
            if len(page_info.backlinks) < self.config.min_backlinks:
                # 排除一些特殊页面（如首页、目录页）
                if self._is_special_page(title):
                    continue

                issue = HealthIssue(
                    type="orphan",
                    severity="low",
                    page_path=page_info.path,
                    description=f"页面 '{title}' 是孤立页面（无入链）",
                    details={
                        "page": title,
                        "backlinks_count": len(page_info.backlinks),
                        "backlinks": page_info.backlinks
                    },
                    suggested_fix="1. 在其他页面中添加对此页面的引用\n2. 将此页面链接到相关概念\n3. 如果不再需要，考虑删除此页面"
                )
                self.issues.append(issue)
                self.stats["orphans"] += 1

        logger.info(f"发现 {self.stats['orphans']} 个孤立页面")

    def _is_special_page(self, title: str) -> bool:
        """检查是否为特殊页面（如首页、目录页）"""
        special_keywords = ['首页', '主页', 'index', 'home', '目录', 'toc', 'readme']
        return any(keyword.lower() in title.lower() for keyword in special_keywords)

    def check_dead_links(self):
        """检查死链（指向不存在的页面）"""
        logger.info("检查死链...")

        for title, page_info in self.pages.items():
            dead_links = []
            for concept in page_info.concepts:
                if concept not in self.pages:
                    dead_links.append(concept)

            if dead_links:
                issue = HealthIssue(
                    type="dead_link",
                    severity="medium",
                    page_path=page_info.path,
                    description=f"页面 '{title}' 包含 {len(dead_links)} 个死链",
                    details={
                        "page": title,
                        "dead_links": dead_links,
                        "total_links": len(page_info.concepts)
                    },
                    suggested_fix=f"1. 创建缺失的页面: {', '.join(dead_links[:3])}\n2. 或修正链接指向正确的概念"
                )
                self.issues.append(issue)
                self.stats["dead_links"] += len(dead_links)

        logger.info(f"发现 {self.stats['dead_links']} 个死链")

    def check_stale_content(self):
        """检查过时内容（长时间未更新）"""
        logger.info("检查过时内容...")

        threshold_date = datetime.now() - timedelta(days=self.config.stale_days_threshold)

        for title, page_info in self.pages.items():
            if page_info.last_modified < threshold_date:
                days_old = (datetime.now() - page_info.last_modified).days

                issue = HealthIssue(
                    type="stale",
                    severity="low",
                    page_path=page_info.path,
                    description=f"页面 '{title}' 已 {days_old} 天未更新",
                    details={
                        "page": title,
                        "last_modified": page_info.last_modified.isoformat(),
                        "days_old": days_old,
                        "threshold_days": self.config.stale_days_threshold
                    },
                    suggested_fix="1. 检查内容是否仍然准确\n2. 更新过时信息\n3. 添加新的相关发现"
                )
                self.issues.append(issue)
                self.stats["stale_pages"] += 1

        logger.info(f"发现 {self.stats['stale_pages']} 个过时页面")

    def check_source_integrity(self):
        """检查来源完整性"""
        logger.info("检查来源完整性...")

        # 检查所有原始源文件是否仍然存在
        raw_sources_dir = Path(self.config.raw_sources_dir)
        existing_sources = set()

        if raw_sources_dir.exists():
            for md_file in raw_sources_dir.rglob("*.md"):
                existing_sources.add(str(md_file))

        for title, page_info in self.pages.items():
            missing_sources = []
            for source in page_info.sources:
                source_path = Path(source)
                if not source_path.exists() and source not in existing_sources:
                    missing_sources.append(source)

            if missing_sources:
                issue = HealthIssue(
                    type="source_missing",
                    severity="medium",
                    page_path=page_info.path,
                    description=f"页面 '{title}' 引用了 {len(missing_sources)} 个不存在的源文件",
                    details={
                        "page": title,
                        "missing_sources": missing_sources,
                        "total_sources": len(page_info.sources)
                    },
                    suggested_fix="1. 恢复缺失的源文件\n2. 或更新页面删除无效引用\n3. 或更新引用路径"
                )
                self.issues.append(issue)
                self.stats["missing_sources"] += len(missing_sources)

        logger.info(f"发现 {self.stats['missing_sources']} 个缺失来源")

    def check_format_consistency(self):
        """检查格式一致性"""
        logger.info("检查格式一致性...")

        for title, page_info in self.pages.items():
            format_issues = []

            # 检查标题层级
            lines = page_info.content.split('\n')
            heading_levels = []
            for line in lines:
                if line.startswith('#'):
                    level = len(line.split(' ')[0])  # # 的数量
                    heading_levels.append(level)

            # 检查标题层级是否跳跃（如直接从 # 跳到 ###）
            if heading_levels:
                for i in range(1, len(heading_levels)):
                    if heading_levels[i] > heading_levels[i-1] + 1:
                        format_issues.append("标题层级跳跃")
                        break

            # 检查是否有空的章节
            for i, line in enumerate(lines):
                if line.startswith('##') and i + 1 < len(lines):
                    next_line = lines[i + 1].strip()
                    if not next_line or next_line.startswith('##'):
                        format_issues.append("空章节")

            # 检查行长度（超过120字符）
            long_lines = []
            for i, line in enumerate(lines):
                if len(line) > 120 and not line.startswith('#') and 'http' not in line:
                    long_lines.append(i + 1)

            if long_lines:
                format_issues.append(f"长行: {', '.join(map(str, long_lines[:3]))}")

            if format_issues:
                issue = HealthIssue(
                    type="format",
                    severity="low",
                    page_path=page_info.path,
                    description=f"页面 '{title}' 有格式问题",
                    details={
                        "page": title,
                        "issues": format_issues,
                        "total_issues": len(format_issues)
                    },
                    suggested_fix="1. 使用 Obsidian Linter 插件格式化\n2. 手动修正格式问题"
                )
                self.issues.append(issue)
                self.stats["format_issues"] += len(format_issues)

        logger.info(f"发现 {self.stats['format_issues']} 个格式问题")

    def generate_report(self):
        """生成健康检查报告"""
        report_dir = Path("logs/reports")
        report_dir.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_path = report_dir / f"health_check_report_{timestamp}.md"

        # 按严重程度分组问题
        issues_by_severity = defaultdict(list)
        for issue in self.issues:
            issues_by_severity[issue.severity].append(issue)

        # 生成报告内容
        report_content = f"""# Wiki 健康检查报告
生成时间: {datetime.now().isoformat()}
检查页面数: {len(self.pages)}

## 统计摘要
- 总问题数: {len(self.issues)}
- 严重问题: {len(issues_by_severity.get('critical', []))}
- 高优先级问题: {len(issues_by_severity.get('high', []))}
- 中优先级问题: {len(issues_by_severity.get('medium', []))}
- 低优先级问题: {len(issues_by_severity.get('low', []))}

## 详细问题列表

"""

        # 按类型分组显示问题
        issues_by_type = defaultdict(list)
        for issue in self.issues:
            issues_by_type[issue.type].append(issue)

        for issue_type, type_issues in issues_by_type.items():
            report_content += f"### {issue_type.upper()} 类问题 ({len(type_issues)} 个)\n\n"

            for issue in type_issues[:10]:  # 每类最多显示10个
                page_ref = issue.page_path.name if issue.page_path else "N/A"
                report_content += f"**{issue.severity.upper()}**: {issue.description}\n"
                report_content += f"- 页面: {page_ref}\n"
                if issue.suggested_fix:
                    fix_lines = issue.suggested_fix.split('\n')
                    report_content += f"- 建议修复: {fix_lines[0]}\n"
                report_content += "\n"

            if len(type_issues) > 10:
                report_content += f"*...还有 {len(type_issues) - 10} 个问题未显示*\n\n"

        # 添加详细统计
        report_content += "## 详细统计\n"
        for stat_name, count in self.stats.items():
            report_content += f"- {stat_name}: {count}\n"

        # 保存报告
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write(report_content)

        # 保存待办事项文件
        todo_path = Path(self.config.wiki_dir) / "pending-review" / "health_issues.md"
        self._generate_todo_file(todo_path)

        logger.info(f"报告已保存: {report_path}")
        logger.info(f"待办事项已保存: {todo_path}")

    def _generate_todo_file(self, todo_path: Path):
        """生成待办事项文件"""
        todo_path.parent.mkdir(parents=True, exist_ok=True)

        todo_content = """# 健康检查待办事项

以下问题需要人工审核和处理：

"""

        # 按优先级排序：critical > high > medium > low
        severity_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
        sorted_issues = sorted(self.issues, key=lambda x: severity_order.get(x.severity, 4))

        for issue in sorted_issues:
            todo_content += f"## {issue.severity.upper()}: {issue.type}\n"
            todo_content += f"**描述**: {issue.description}\n\n"

            if issue.page_path:
                todo_content += f"**页面**: [[{issue.page_path.stem}]]\n"
                todo_content += f"**路径**: `{issue.page_path}`\n"

            if issue.details:
                todo_content += "**详情**:\n"
                for key, value in issue.details.items():
                    if isinstance(value, list):
                        if value:
                            todo_content += f"- {key}: {', '.join(map(str, value[:3]))}"
                            if len(value) > 3:
                                todo_content += f" ...等 {len(value)} 项"
                            todo_content += "\n"
                    else:
                        todo_content += f"- {key}: {value}\n"

            if issue.suggested_fix:
                todo_content += "**建议修复**:\n"
                for line in issue.suggested_fix.split('\n'):
                    todo_content += f"- {line}\n"

            todo_content += "\n---\n\n"

        with open(todo_path, 'w', encoding='utf-8') as f:
            f.write(todo_content)


def load_config(config_path: str = "config/health_check_config.yaml") -> HealthCheckConfig:
    """从配置文件加载配置"""
    default_config = HealthCheckConfig()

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
    parser = argparse.ArgumentParser(description="Wiki 健康检查工具")
    parser.add_argument("--config", "-c", default="config/health_check_config.yaml",
                       help="配置文件路径")
    parser.add_argument("--check", choices=["all", "conflicts", "orphans", "dead_links",
                                          "stale", "sources", "format"],
                       default="all", help="指定检查类型")
    parser.add_argument("--fix", action="store_true",
                       help="尝试自动修复一些问题")
    parser.add_argument("--output", "-o",
                       help="输出报告路径")
    parser.add_argument("--verbose", "-v", action="store_true",
                       help="详细输出模式")

    args = parser.parse_args()

    # 设置日志级别
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # 加载配置
    config = load_config(args.config)

    # 根据参数调整检查项
    if args.check != "all":
        config.check_conflicts = args.check == "conflicts"
        config.check_orphans = args.check == "orphans"
        config.check_dead_links = args.check == "dead_links"
        config.check_stale_content = args.check == "stale"
        config.check_sources = args.check == "sources"
        config.check_format = args.check == "format"

    # 创建检查器实例
    checker = WikiHealthChecker(config)

    # 运行检查
    try:
        checker.check_all()
        logger.info(f"健康检查完成，共发现 {len(checker.issues)} 个问题")
        return 0
    except Exception as e:
        logger.exception(f"健康检查失败: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())