#!/usr/bin/env python3
"""
定时任务运行器 - 使用 APScheduler 管理 Wiki 的定期维护任务

功能：
1. 定时运行格式检查（每日）
2. 定时运行健康检查（每周）
3. 定时运行索引更新（每日）
4. 定时备份清理（每月）
5. 可配置的调度策略

依赖：apscheduler>=3.10.0

作者: LLM Wiki 项目
版本: 0.1.0
"""

import os
import sys
import argparse
import logging
import yaml
import signal
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field
from enum import Enum

try:
    from apscheduler.schedulers.background import BackgroundScheduler
    from apscheduler.triggers.cron import CronTrigger
    from apscheduler.triggers.interval import IntervalTrigger
    from apscheduler.events import EVENT_JOB_EXECUTED, EVENT_JOB_ERROR
    from apscheduler.jobstores.memory import MemoryJobStore
    from apscheduler.executors.pool import ThreadPoolExecutor
except ImportError as e:
    print(f"错误: 缺少必要的依赖包。请运行: pip install apscheduler")
    print(f"详细错误: {e}")
    sys.exit(1)

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/scheduler.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


class TaskType(Enum):
    """任务类型"""
    FORMAT_LINTER = "format_linter"  # 格式检查
    HEALTH_CHECK = "health_check"    # 健康检查
    INDEX_UPDATE = "index_update"    # 索引更新
    BACKUP_CLEANUP = "backup_cleanup"  # 备份清理
    CUSTOM_SCRIPT = "custom_script"  # 自定义脚本


@dataclass
class TaskConfig:
    """任务配置"""
    name: str
    type: TaskType
    enabled: bool = True
    description: str = ""
    command: str = ""  # 要执行的命令或脚本
    parameters: Dict[str, Any] = field(default_factory=dict)
    trigger_type: str = "cron"  # cron, interval, date
    trigger_config: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SchedulerConfig:
    """调度器配置"""
    timezone: str = "Asia/Shanghai"
    max_instances: int = 3
    job_defaults: Dict[str, Any] = field(default_factory=lambda: {
        "coalesce": True,
        "max_instances": 3,
        "misfire_grace_time": 300
    })
    executors: Dict[str, Any] = field(default_factory=lambda: {
        "default": ThreadPoolExecutor(20)
    })
    jobstores: Dict[str, Any] = field(default_factory=lambda: {
        "default": MemoryJobStore()
    })
    tasks: List[TaskConfig] = field(default_factory=list)


class WikiScheduler:
    """Wiki 定时任务调度器"""

    def __init__(self, config: SchedulerConfig):
        self.config = config
        self.scheduler = None
        self.running = False

    def initialize(self):
        """初始化调度器"""
        try:
            self.scheduler = BackgroundScheduler(
                timezone=self.config.timezone,
                jobstores=self.config.jobstores,
                executors=self.config.executors,
                job_defaults=self.config.job_defaults
            )

            # 添加事件监听器
            self.scheduler.add_listener(self._job_executed, EVENT_JOB_EXECUTED)
            self.scheduler.add_listener(self._job_error, EVENT_JOB_ERROR)

            logger.info("调度器初始化成功")
            return True

        except Exception as e:
            logger.error(f"调度器初始化失败: {e}")
            return False

    def add_tasks(self):
        """添加配置的任务"""
        if not self.scheduler:
            logger.error("调度器未初始化")
            return False

        added_count = 0
        for task_config in self.config.tasks:
            if not task_config.enabled:
                logger.debug(f"任务 '{task_config.name}' 已禁用，跳过")
                continue

            if self._add_task(task_config):
                added_count += 1

        logger.info(f"添加了 {added_count} 个任务")
        return added_count > 0

    def _add_task(self, task_config: TaskConfig) -> bool:
        """添加单个任务"""
        try:
            # 根据任务类型创建任务函数
            job_func = self._create_job_function(task_config)

            # 创建触发器
            trigger = self._create_trigger(task_config)

            if not trigger:
                logger.error(f"任务 '{task_config.name}' 触发器配置无效")
                return False

            # 添加任务到调度器
            job = self.scheduler.add_job(
                func=job_func,
                trigger=trigger,
                id=task_config.name,
                name=task_config.description or task_config.name,
                kwargs=task_config.parameters,
                replace_existing=True
            )

            logger.info(f"添加任务: {task_config.name} ({task_config.type.value}) - 下次运行: {job.next_run_time}")
            return True

        except Exception as e:
            logger.error(f"添加任务 '{task_config.name}' 失败: {e}")
            return False

    def _create_job_function(self, task_config: TaskConfig):
        """创建任务函数"""
        task_type = task_config.type

        if task_type == TaskType.FORMAT_LINTER:
            return self._run_format_linter
        elif task_type == TaskType.HEALTH_CHECK:
            return self._run_health_check
        elif task_type == TaskType.INDEX_UPDATE:
            return self._run_index_update
        elif task_type == TaskType.BACKUP_CLEANUP:
            return self._run_backup_cleanup
        elif task_type == TaskType.CUSTOM_SCRIPT:
            # 自定义脚本任务
            return lambda **kwargs: self._run_custom_script(task_config.command, **kwargs)
        else:
            raise ValueError(f"未知的任务类型: {task_type}")

    def _create_trigger(self, task_config: TaskConfig):
        """创建触发器"""
        trigger_type = task_config.trigger_type
        config = task_config.trigger_config

        if trigger_type == "cron":
            # Cron 触发器
            required_fields = ["hour", "minute"]
            if not all(field in config for field in required_fields):
                logger.error(f"Cron 触发器缺少必要字段: {required_fields}")
                return None

            return CronTrigger(
                year=config.get("year"),
                month=config.get("month"),
                day=config.get("day"),
                week=config.get("week"),
                day_of_week=config.get("day_of_week"),
                hour=config.get("hour"),
                minute=config.get("minute"),
                second=config.get("second", 0),
                timezone=self.config.timezone
            )

        elif trigger_type == "interval":
            # 间隔触发器
            required_fields = ["hours", "minutes", "seconds"]
            if not any(field in config for field in required_fields):
                logger.error(f"Interval 触发器缺少时间字段")
                return None

            return IntervalTrigger(
                weeks=config.get("weeks", 0),
                days=config.get("days", 0),
                hours=config.get("hours", 0),
                minutes=config.get("minutes", 0),
                seconds=config.get("seconds", 0),
                timezone=self.config.timezone
            )

        else:
            logger.error(f"不支持的触发器类型: {trigger_type}")
            return None

    def _run_format_linter(self, **kwargs):
        """运行格式检查任务"""
        logger.info("开始格式检查任务")

        try:
            # 运行 Obsidian Linter 或自定义格式检查
            # 这里可以调用外部脚本或直接实现逻辑
            from scripts.health_check import main as health_check_main
            import sys

            # 临时修改 sys.argv 来运行健康检查的格式检查部分
            original_argv = sys.argv.copy()
            sys.argv = ["health_check.py", "--check", "format"]

            try:
                health_check_main()
            finally:
                sys.argv = original_argv

            logger.info("格式检查任务完成")
            return True

        except Exception as e:
            logger.error(f"格式检查任务失败: {e}")
            return False

    def _run_health_check(self, **kwargs):
        """运行健康检查任务"""
        logger.info("开始健康检查任务")

        try:
            # 导入并运行健康检查脚本
            from scripts.health_check import main as health_check_main
            import sys

            original_argv = sys.argv.copy()

            # 构建参数
            args = ["health_check.py"]
            if "check_type" in kwargs:
                args.extend(["--check", kwargs["check_type"]])
            if "fix" in kwargs and kwargs["fix"]:
                args.append("--fix")

            sys.argv = args

            try:
                result = health_check_main()
                logger.info(f"健康检查任务完成，返回码: {result}")
                return result == 0
            finally:
                sys.argv = original_argv

        except Exception as e:
            logger.error(f"健康检查任务失败: {e}")
            return False

    def _run_index_update(self, **kwargs):
        """运行索引更新任务"""
        logger.info("开始索引更新任务")

        try:
            # 运行 qmd 索引更新
            from scripts.qmd_search_wrapper import QmdSearchWrapper, SearchConfig

            config = SearchConfig()
            search_wrapper = QmdSearchWrapper(config)

            success = search_wrapper.update_index()

            if success:
                logger.info("索引更新任务完成")
            else:
                logger.error("索引更新任务失败")

            return success

        except Exception as e:
            logger.error(f"索引更新任务失败: {e}")
            return False

    def _run_backup_cleanup(self, **kwargs):
        """运行备份清理任务"""
        logger.info("开始备份清理任务")

        try:
            # 清理旧的备份文件
            backup_dir = Path("backups")
            if not backup_dir.exists():
                logger.info("备份目录不存在，跳过清理")
                return True

            # 保留最近30天的备份
            cutoff_date = datetime.now() - timedelta(days=30)
            deleted_count = 0

            for backup_file in backup_dir.glob("*.zip"):
                try:
                    # 获取文件修改时间
                    mtime = datetime.fromtimestamp(backup_file.stat().st_mtime)
                    if mtime < cutoff_date:
                        backup_file.unlink()
                        deleted_count += 1
                        logger.debug(f"删除旧备份: {backup_file.name}")
                except Exception as e:
                    logger.warning(f"删除备份文件失败 {backup_file}: {e}")

            # 清理旧的日志文件（保留最近7天）
            logs_dir = Path("logs")
            if logs_dir.exists():
                for log_file in logs_dir.glob("*.log"):
                    try:
                        mtime = datetime.fromtimestamp(log_file.stat().st_mtime)
                        if mtime < cutoff_date:
                            # 压缩旧的日志文件而不是删除
                            self._compress_log_file(log_file)
                    except Exception as e:
                        logger.warning(f"处理日志文件失败 {log_file}: {e}")

            logger.info(f"备份清理任务完成，删除了 {deleted_count} 个旧备份")
            return True

        except Exception as e:
            logger.error(f"备份清理任务失败: {e}")
            return False

    def _compress_log_file(self, log_file: Path):
        """压缩日志文件"""
        try:
            import gzip
            import shutil

            compressed_file = log_file.with_suffix(".log.gz")

            with open(log_file, 'rb') as f_in:
                with gzip.open(compressed_file, 'wb') as f_out:
                    shutil.copyfileobj(f_in, f_out)

            # 删除原始文件
            log_file.unlink()
            logger.debug(f"压缩日志文件: {log_file.name} -> {compressed_file.name}")

        except Exception as e:
            logger.warning(f"压缩日志文件失败 {log_file}: {e}")

    def _run_custom_script(self, command: str, **kwargs):
        """运行自定义脚本"""
        logger.info(f"开始自定义脚本任务: {command}")

        try:
            import subprocess
            import shlex

            # 解析命令
            if kwargs:
                # 替换参数占位符
                for key, value in kwargs.items():
                    placeholder = f"${{{key}}}"
                    if placeholder in command:
                        command = command.replace(placeholder, str(value))

            # 执行命令
            args = shlex.split(command)
            result = subprocess.run(args, capture_output=True, text=True, timeout=300)

            if result.returncode == 0:
                logger.info(f"自定义脚本任务完成: {command}")
                if result.stdout:
                    logger.debug(f"脚本输出: {result.stdout[:500]}")
                return True
            else:
                logger.error(f"自定义脚本任务失败: {command}")
                if result.stderr:
                    logger.error(f"脚本错误: {result.stderr[:500]}")
                return False

        except subprocess.TimeoutExpired:
            logger.error(f"自定义脚本任务超时: {command}")
            return False
        except Exception as e:
            logger.error(f"运行自定义脚本失败: {e}")
            return False

    def _job_executed(self, event):
        """任务执行成功事件处理"""
        logger.info(f"任务执行成功: {event.job_id}")

        # 记录任务执行历史
        self._log_job_history(event.job_id, "success", event.retval)

    def _job_error(self, event):
        """任务执行错误事件处理"""
        logger.error(f"任务执行失败: {event.job_id}, 异常: {event.exception}")
        logger.error(f"任务跟踪: {event.traceback}")

        # 记录任务执行历史
        self._log_job_history(event.job_id, "error", str(event.exception))

        # 发送错误通知（TODO: 实现通知机制）
        # self._send_error_notification(event.job_id, event.exception)

    def _log_job_history(self, job_id: str, status: str, result: Any):
        """记录任务执行历史"""
        try:
            history_dir = Path("logs/scheduler_history")
            history_dir.mkdir(parents=True, exist_ok=True)

            history_file = history_dir / f"{datetime.now().strftime('%Y%m')}.csv"

            # 如果文件不存在，创建并写入标题行
            if not history_file.exists():
                with open(history_file, 'w', encoding='utf-8') as f:
                    f.write("timestamp,job_id,status,result\n")

            # 追加记录
            timestamp = datetime.now().isoformat()
            result_str = str(result).replace('"', '""').replace('\n', ' ')

            with open(history_file, 'a', encoding='utf-8') as f:
                f.write(f'"{timestamp}","{job_id}","{status}","{result_str}"\n')

        except Exception as e:
            logger.warning(f"记录任务历史失败: {e}")

    def start(self):
        """启动调度器"""
        if not self.scheduler:
            logger.error("调度器未初始化")
            return False

        try:
            self.scheduler.start()
            self.running = True
            logger.info("调度器已启动")
            return True
        except Exception as e:
            logger.error(f"启动调度器失败: {e}")
            return False

    def stop(self):
        """停止调度器"""
        if not self.scheduler or not self.running:
            return True

        try:
            self.scheduler.shutdown(wait=True)
            self.running = False
            logger.info("调度器已停止")
            return True
        except Exception as e:
            logger.error(f"停止调度器失败: {e}")
            return False

    def get_job_status(self) -> Dict[str, Any]:
        """获取任务状态"""
        if not self.scheduler:
            return {}

        jobs = []
        for job in self.scheduler.get_jobs():
            jobs.append({
                "id": job.id,
                "name": job.name,
                "next_run_time": job.next_run_time.isoformat() if job.next_run_time else None,
                "trigger": str(job.trigger),
                "pending": job.pending
            })

        return {
            "running": self.running,
            "job_count": len(jobs),
            "jobs": jobs
        }

    def run_once(self, task_name: str) -> bool:
        """立即运行一次指定任务"""
        if not self.scheduler:
            logger.error("调度器未初始化")
            return False

        try:
            job = self.scheduler.get_job(task_name)
            if not job:
                logger.error(f"任务不存在: {task_name}")
                return False

            # 立即运行任务
            job.modify(next_run_time=datetime.now())
            logger.info(f"已安排立即运行任务: {task_name}")
            return True

        except Exception as e:
            logger.error(f"安排立即运行任务失败: {e}")
            return False


def load_config(config_path: str = "config/scheduler_config.yaml") -> SchedulerConfig:
    """从配置文件加载配置"""
    default_config = SchedulerConfig()

    if not Path(config_path).exists():
        logger.warning(f"配置文件不存在: {config_path}，使用默认配置")
        return _create_default_config()

    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config_data = yaml.safe_load(f)

        if not config_data:
            return _create_default_config()

        # 创建配置对象
        config = SchedulerConfig()

        # 加载基本配置
        if "timezone" in config_data:
            config.timezone = config_data["timezone"]
        if "max_instances" in config_data:
            config.max_instances = config_data["max_instances"]

        # 加载任务配置
        tasks = []
        for task_data in config_data.get("tasks", []):
            try:
                task_type = TaskType(task_data.get("type", "custom_script"))
                task_config = TaskConfig(
                    name=task_data["name"],
                    type=task_type,
                    enabled=task_data.get("enabled", True),
                    description=task_data.get("description", ""),
                    command=task_data.get("command", ""),
                    parameters=task_data.get("parameters", {}),
                    trigger_type=task_data.get("trigger_type", "cron"),
                    trigger_config=task_data.get("trigger_config", {})
                )
                tasks.append(task_config)
            except Exception as e:
                logger.error(f"加载任务配置失败: {task_data}, 错误: {e}")

        config.tasks = tasks
        logger.info(f"从 {config_path} 加载配置，包含 {len(tasks)} 个任务")
        return config

    except Exception as e:
        logger.error(f"加载配置文件失败: {e}")
        return _create_default_config()


def _create_default_config() -> SchedulerConfig:
    """创建默认配置"""
    config = SchedulerConfig()

    # 添加默认任务
    config.tasks = [
        TaskConfig(
            name="daily_format_check",
            type=TaskType.FORMAT_LINTER,
            enabled=True,
            description="每日格式检查",
            trigger_type="cron",
            trigger_config={"hour": 2, "minute": 0}  # 每天凌晨2点
        ),
        TaskConfig(
            name="weekly_health_check",
            type=TaskType.HEALTH_CHECK,
            enabled=True,
            description="每周健康检查",
            parameters={"check_type": "all"},
            trigger_type="cron",
            trigger_config={"day_of_week": "sun", "hour": 3, "minute": 0}  # 每周日凌晨3点
        ),
        TaskConfig(
            name="daily_index_update",
            type=TaskType.INDEX_UPDATE,
            enabled=True,
            description="每日索引更新",
            trigger_type="cron",
            trigger_config={"hour": 4, "minute": 30}  # 每天凌晨4:30
        ),
        TaskConfig(
            name="monthly_backup_cleanup",
            type=TaskType.BACKUP_CLEANUP,
            enabled=True,
            description="每月备份清理",
            trigger_type="cron",
            trigger_config={"day": 1, "hour": 5, "minute": 0}  # 每月1号凌晨5点
        )
    ]

    return config


def signal_handler(signum, frame):
    """信号处理函数"""
    logger.info(f"接收到信号 {signum}，正在停止调度器...")
    # 调度器停止逻辑将在主循环中处理


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="Wiki 定时任务调度器")
    parser.add_argument("--config", "-c", default="config/scheduler_config.yaml",
                       help="配置文件路径")
    parser.add_argument("--daemon", "-d", action="store_true",
                       help="以守护进程模式运行")
    parser.add_argument("--once", "-o", metavar="TASK_NAME",
                       help="立即运行一次指定任务，然后退出")
    parser.add_argument("--status", "-s", action="store_true",
                       help="显示任务状态")
    parser.add_argument("--list", "-l", action="store_true",
                       help="列出所有任务")
    parser.add_argument("--verbose", "-v", action="store_true",
                       help="详细输出模式")

    args = parser.parse_args()

    # 设置日志级别
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # 加载配置
    config = load_config(args.config)

    # 创建调度器实例
    scheduler = WikiScheduler(config)

    # 初始化调度器
    if not scheduler.initialize():
        logger.error("调度器初始化失败")
        return 1

    # 添加任务
    if not scheduler.add_tasks():
        logger.warning("未添加任何任务")

    # 处理一次性任务
    if args.once:
        success = scheduler.run_once(args.once)
        return 0 if success else 1

    # 显示状态
    if args.status or args.list:
        status = scheduler.get_job_status()
        print(f"调度器状态: {'运行中' if status.get('running') else '已停止'}")
        print(f"任务数量: {status.get('job_count', 0)}")

        if args.list and "jobs" in status:
            print("\n任务列表:")
            for job in status["jobs"]:
                next_run = job.get("next_run_time", "N/A")
                print(f"  - {job['id']}: {job['name']}")
                print(f"    下次运行: {next_run}")
                print(f"    触发器: {job.get('trigger', 'N/A')}")
        return 0

    # 以守护进程模式运行
    if args.daemon:
        # 设置信号处理
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)

        # 启动调度器
        if not scheduler.start():
            return 1

        logger.info("调度器以守护进程模式运行，按 Ctrl+C 停止")

        # 保持主线程运行
        try:
            while scheduler.running:
                time.sleep(1)

                # 可以在这里添加健康检查或其他维护逻辑
                # 例如：每5分钟检查一次调度器状态

        except KeyboardInterrupt:
            logger.info("接收到键盘中断，正在停止...")
        finally:
            scheduler.stop()

        return 0

    # 交互式运行（默认）
    print("Wiki 定时任务调度器")
    print("=" * 40)

    if scheduler.start():
        print("调度器已启动")
        print("任务列表:")

        status = scheduler.get_job_status()
        for job in status.get("jobs", []):
            next_run = job.get("next_run_time", "N/A")
            print(f"  - {job['id']}: {next_run}")

        print("\n按 Enter 键停止调度器...")
        input()

        scheduler.stop()
        print("调度器已停止")
        return 0
    else:
        print("启动调度器失败")
        return 1


if __name__ == "__main__":
    sys.exit(main())