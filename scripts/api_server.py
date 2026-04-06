#!/usr/bin/env python3
"""
LLM Wiki REST API 服务器
为 AI Agent 提供 HTTP 查询接口

安装依赖：
uv pip install fastapi uvicorn

启动服务：
python scripts/api_server.py
"""

import sys
from pathlib import Path
from typing import List, Optional, Dict, Any
import json

# 添加项目路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

try:
    from fastapi import FastAPI, HTTPException
    from pydantic import BaseModel
    import uvicorn
    from scripts.qmd_search_wrapper import QmdSearchWrapper, SearchConfig, SearchType
except ImportError as e:
    print(f"错误: 缺少必要依赖。请运行: uv pip install fastapi uvicorn")
    print(f"详细错误: {e}")
    sys.exit(1)

app = FastAPI(
    title="LLM Wiki API",
    description="LLM Wiki 知识库查询 API",
    version="0.1.0"
)

# 全局搜索器实例
searcher = None

class QueryRequest(BaseModel):
    """查询请求模型"""
    query: str
    search_type: str = "hybrid"
    limit: int = 10
    threshold: float = 0.1

class SearchResult(BaseModel):
    """搜索结果模型"""
    rank: int
    score: float
    title: Optional[str] = None
    path: str
    snippet: Optional[str] = None

class QueryResponse(BaseModel):
    """查询响应模型"""
    success: bool
    query: str
    count: int
    results: List[SearchResult]
    related_concepts: List[str] = []

@app.on_event("startup")
async def startup_event():
    """启动时初始化搜索器"""
    global searcher
    try:
        config = SearchConfig()
        searcher = QmdSearchWrapper(config)

        # 检查并初始化索引
        index_dir = Path(config.index_dir)
        if not index_dir.exists():
            print("索引不存在，正在初始化...")
            searcher.initialize_index()
        else:
            print(f"使用现有索引: {index_dir}")

        print("✓ 搜索器初始化完成")
    except Exception as e:
        print(f"✗ 搜索器初始化失败: {e}")
        searcher = None

@app.get("/")
async def root():
    """API 根路径"""
    return {
        "service": "LLM Wiki API",
        "version": "0.1.0",
        "endpoints": {
            "query": "POST /query - 查询知识库",
            "concepts": "GET /concepts/{concept}/related - 获取相关概念",
            "health": "GET /health - 健康检查",
            "stats": "GET /stats - 统计信息"
        }
    }

@app.get("/health")
async def health_check():
    """健康检查端点"""
    if searcher is None:
        return {"status": "unhealthy", "detail": "搜索器未初始化"}

    # 检查索引是否存在
    index_dir = Path(searcher.config.index_dir)
    if not index_dir.exists():
        return {"status": "unhealthy", "detail": "索引不存在"}

    return {"status": "healthy", "timestamp": __import__("datetime").datetime.now().isoformat()}

@app.get("/stats")
async def get_stats():
    """获取统计信息"""
    if searcher is None:
        raise HTTPException(status_code=503, detail="搜索器未初始化")

    try:
        # 统计 Wiki 页面数量
        wiki_dir = Path(searcher.config.wiki_dir)
        page_count = 0
        if wiki_dir.exists():
            page_count = len(list(wiki_dir.rglob("*.md")))

        # 检查索引状态
        index_dir = Path(searcher.config.index_dir)
        index_exists = index_dir.exists()

        return {
            "pages": page_count,
            "index_exists": index_exists,
            "wiki_dir": str(wiki_dir),
            "index_dir": str(index_dir)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/query", response_model=QueryResponse)
async def query_knowledge_base(request: QueryRequest):
    """查询知识库"""
    if searcher is None:
        raise HTTPException(status_code=503, detail="搜索器未初始化")

    try:
        # 映射搜索类型
        type_map = {
            "keyword": SearchType.KEYWORD,
            "semantic": SearchType.SEMANTIC,
            "hybrid": SearchType.HYBRID
        }

        search_type_enum = type_map.get(request.search_type.lower(), SearchType.HYBRID)

        # 执行搜索
        results = searcher.search(
            request.query,
            search_type=search_type_enum,
            limit=request.limit,
            threshold=request.threshold
        )

        # 格式化结果
        formatted_results = []
        for i, result in enumerate(results, 1):
            formatted_results.append(SearchResult(
                rank=i,
                score=result.score,
                title=result.title,
                path=str(result.file_path),
                snippet=result.snippet
            ))

        # 获取相关概念
        related = []
        if results and len(results) > 0:
            primary_concept = results[0].title or results[0].file_path.stem
            try:
                related_pairs = searcher.get_related_concepts(primary_concept, 3)
                related = [concept for concept, _ in related_pairs]
            except Exception:
                # 获取相关概念失败时不中断主要查询
                pass

        return QueryResponse(
            success=True,
            query=request.query,
            count=len(results),
            results=formatted_results,
            related_concepts=related
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/concepts/{concept}/related")
async def get_related_concepts(concept: str, limit: int = 5):
    """获取相关概念"""
    if searcher is None:
        raise HTTPException(status_code=503, detail="搜索器未初始化")

    try:
        related = searcher.get_related_concepts(concept, limit)
        return {
            "concept": concept,
            "related": [{"concept": c, "score": float(s)} for c, s in related]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/batch_query")
async def batch_query(queries: List[str], limit_per_query: int = 3):
    """批量查询"""
    if searcher is None:
        raise HTTPException(status_code=503, detail="搜索器未初始化")

    responses = []
    for query in queries:
        try:
            results = searcher.search(query, limit=limit_per_query)
            top_result = None
            if results and len(results) > 0:
                top_result = {
                    "title": results[0].title or results[0].file_path.stem,
                    "score": float(results[0].score),
                    "path": str(results[0].file_path)
                }

            responses.append({
                "query": query,
                "success": True,
                "count": len(results),
                "top_result": top_result
            })
        except Exception as e:
            responses.append({
                "query": query,
                "success": False,
                "error": str(e)
            })

    return {"queries": responses}

@app.get("/search_types")
async def get_search_types():
    """获取支持的搜索类型"""
    return {
        "search_types": [
            {"id": "keyword", "name": "关键词搜索", "description": "基于关键词匹配的搜索"},
            {"id": "semantic", "name": "语义搜索", "description": "基于向量相似度的语义搜索"},
            {"id": "hybrid", "name": "混合搜索", "description": "关键词和语义的混合搜索（默认）"}
        ]
    }

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="LLM Wiki API 服务器")
    parser.add_argument("--host", default="0.0.0.0", help="服务器主机地址")
    parser.add_argument("--port", type=int, default=8000, help="服务器端口")
    parser.add_argument("--reload", action="store_true", help="启用热重载（开发模式）")

    args = parser.parse_args()

    print(f"🚀 启动 LLM Wiki API 服务器")
    print(f"📡 地址: http://{args.host}:{args.port}")
    print(f"📚 文档: http://{args.host}:{args.port}/docs")
    print(f"📊 状态: http://{args.host}:{args.port}/health")
    print("\n按下 Ctrl+C 停止服务器\n")

    uvicorn.run(
        app,
        host=args.host,
        port=args.port,
        reload=args.reload
    )