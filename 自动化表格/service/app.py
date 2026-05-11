import json
import os
import threading
import traceback
import urllib.error
import urllib.request
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Tuple

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import tiktok_core as core

APP_TITLE = "TikTok Local Service for Feishu"
APP_VERSION = "1.1.0"
BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_ROOT = Path(os.getenv("LOCAL_TIKTOK_OUTPUT_ROOT", BASE_DIR / "outputs"))
OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
STATIC_DIR = BASE_DIR / 'service' / 'static'
DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
AI_SNAPSHOT_CHAR_BUDGET = int(os.getenv("AI_SNAPSHOT_CHAR_BUDGET", "60000"))
AI_SNAPSHOT_CELL_CHAR_LIMITS = [240, 160, 120, 80, 40]
AI_SNAPSHOT_ROW_LIMITS = [400, 250, 180, 120, 100, 80, 60, 40, 30, 20, 10, 5]

app = FastAPI(title=APP_TITLE, version=APP_VERSION)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount('/static', StaticFiles(directory=STATIC_DIR), name='static')


@app.middleware("http")
async def disable_browser_cache(request: Request, call_next):
    response = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response


class TaskCreateRequest(BaseModel):
    handles: List[str] = Field(default_factory=list, description="TikTok handle 列表")
    handles_text: str = Field(default="", description="可直接粘贴多行账号或主页链接")
    video_limit: int = Field(default=20, ge=1, le=500)
    export_excel: bool = True
    save_per_handle_json: bool = True
    save_summary_json: bool = True


class SyncScrapeRequest(BaseModel):
    handle: str = Field(..., description="单个 TikTok handle 或主页链接")
    video_limit: int = Field(default=20, ge=1, le=500)


class AiAnalyzeRequest(BaseModel):
    api_key: str = Field(..., description="DeepSeek API Key")
    model: Literal["deepseek-chat", "deepseek-reasoner"] = Field(default="deepseek-chat")
    question: str = Field(..., min_length=1, description="用户对表格的提问")
    system_prompt: str = Field(default="", description="系统提示词")
    table_snapshot: Dict[str, Any] = Field(default_factory=dict, description="前端采集的表格快照")


class TaskStore:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._tasks: Dict[str, Dict[str, Any]] = {}

    def create(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        task_id = uuid.uuid4().hex[:12]
        now = datetime.now().isoformat(timespec="seconds")
        data = {
            "task_id": task_id,
            "status": "queued",
            "created_at": now,
            "updated_at": now,
            "progress": {
                "total_handles": 0,
                "completed_handles": 0,
                "current_handle": "",
            },
            "request": payload,
            "result": None,
            "error": "",
            "output_dir": "",
            "files": {},
        }
        with self._lock:
            self._tasks[task_id] = data
        return data

    def get(self, task_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            task = self._tasks.get(task_id)
            return json.loads(json.dumps(task, ensure_ascii=False, default=str)) if task else None

    def patch(self, task_id: str, **kwargs: Any) -> None:
        with self._lock:
            if task_id not in self._tasks:
                return
            self._tasks[task_id].update(kwargs)
            self._tasks[task_id]["updated_at"] = datetime.now().isoformat(timespec="seconds")

    def patch_progress(self, task_id: str, **kwargs: Any) -> None:
        with self._lock:
            if task_id not in self._tasks:
                return
            self._tasks[task_id].setdefault("progress", {}).update(kwargs)
            self._tasks[task_id]["updated_at"] = datetime.now().isoformat(timespec="seconds")


TASKS = TaskStore()


def _normalize_handles(handles: List[str], handles_text: str) -> List[str]:
    merged: List[str] = []
    merged.extend(handles or [])
    if handles_text:
        merged.extend(core.parse_handles_text(handles_text))

    cleaned: List[str] = []
    seen = set()
    for item in merged:
        handle = core.normalize_handle(item)
        if handle and handle not in seen:
            cleaned.append(handle)
            seen.add(handle)
    return cleaned


def _serialize_result(task: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "task_id": task["task_id"],
        "status": task["status"],
        "created_at": task["created_at"],
        "updated_at": task["updated_at"],
        "progress": task["progress"],
        "request": task["request"],
        "error": task.get("error", ""),
        "output_dir": task.get("output_dir", ""),
        "files": task.get("files", {}),
        "result": task.get("result"),
    }


def _truncate_snapshot_text(value: Any, max_chars: int) -> Tuple[str, bool]:
    text = "" if value is None else str(value).strip()
    if not text:
        return "", False
    if len(text) <= max_chars:
        return text, False
    if max_chars <= 3:
        return text[:max_chars], True
    return f"{text[:max_chars - 3].rstrip()}...", True


def _sample_snapshot_rows(rows: List[Dict[str, Any]], limit: int) -> List[Dict[str, Any]]:
    if limit <= 0 or not rows:
        return []
    if limit >= len(rows):
        return list(rows)
    if limit == 1:
        return [rows[0]]

    last_index = len(rows) - 1
    indexes = sorted({round(i * last_index / (limit - 1)) for i in range(limit)})
    return [rows[index] for index in indexes]


def _build_compacted_snapshot(
    table_snapshot: Dict[str, Any],
    *,
    rows: List[Dict[str, Any]],
    cell_char_limit: int,
    original_rows_count: int,
    original_columns_count: int,
) -> Dict[str, Any]:
    compacted_rows: List[Dict[str, Any]] = []
    used_fields = set()
    truncated_cells = 0

    for raw_row in rows:
        if not isinstance(raw_row, dict):
            continue

        compacted_row: Dict[str, Any] = {}
        for key, value in raw_row.items():
            if key in {"__record_id", "__scope_index"}:
                compacted_row[key] = value
                continue

            text, was_truncated = _truncate_snapshot_text(value, cell_char_limit)
            if not text:
                continue

            compacted_row[key] = text
            used_fields.add(key)
            if was_truncated:
                truncated_cells += 1

        if any(not key.startswith("__") for key in compacted_row):
            compacted_rows.append(compacted_row)

    raw_columns = table_snapshot.get("columns") or []
    compacted_columns = [
        column for column in raw_columns
        if isinstance(column, dict) and column.get("name") in used_fields
    ]

    raw_stats = table_snapshot.get("numeric_stats") or []
    compacted_stats = [
        item for item in raw_stats
        if isinstance(item, dict) and item.get("column") in used_fields
    ]

    compacted_snapshot = {
        **table_snapshot,
        "columns": compacted_columns,
        "numeric_stats": compacted_stats,
        "rows": compacted_rows,
        "included_rows": len(compacted_rows),
        "context_compaction": {
            "applied": len(compacted_rows) != original_rows_count
            or len(compacted_columns) != original_columns_count
            or truncated_cells > 0,
            "original_included_rows": original_rows_count,
            "final_included_rows": len(compacted_rows),
            "original_columns": original_columns_count,
            "final_columns": len(compacted_columns),
            "cell_char_limit": cell_char_limit,
            "truncated_cells": truncated_cells,
            "row_sampling": "uniform" if len(compacted_rows) < original_rows_count else "full",
        },
    }
    compacted_snapshot["truncated"] = bool(table_snapshot.get("truncated")) or len(compacted_rows) < original_rows_count
    return compacted_snapshot


def _compact_ai_table_snapshot(table_snapshot: Dict[str, Any]) -> Dict[str, Any]:
    raw_rows = [row for row in (table_snapshot.get("rows") or []) if isinstance(row, dict)]
    raw_columns = [column for column in (table_snapshot.get("columns") or []) if isinstance(column, dict)]

    original_rows_count = len(raw_rows)
    original_columns_count = len(raw_columns)

    row_limits = [original_rows_count]
    row_limits.extend(limit for limit in AI_SNAPSHOT_ROW_LIMITS if 0 < limit < original_rows_count)

    best_snapshot = _build_compacted_snapshot(
        table_snapshot,
        rows=raw_rows,
        cell_char_limit=AI_SNAPSHOT_CELL_CHAR_LIMITS[0],
        original_rows_count=original_rows_count,
        original_columns_count=original_columns_count,
    )
    best_length = len(json.dumps(best_snapshot, ensure_ascii=False))
    best_snapshot["context_compaction"]["json_chars"] = best_length

    for cell_char_limit in AI_SNAPSHOT_CELL_CHAR_LIMITS:
        for row_limit in row_limits:
            sampled_rows = _sample_snapshot_rows(raw_rows, row_limit)
            candidate = _build_compacted_snapshot(
                table_snapshot,
                rows=sampled_rows,
                cell_char_limit=cell_char_limit,
                original_rows_count=original_rows_count,
                original_columns_count=original_columns_count,
            )
            candidate_length = len(json.dumps(candidate, ensure_ascii=False))
            candidate["context_compaction"]["json_chars"] = candidate_length

            if candidate_length < best_length:
                best_snapshot = candidate
                best_length = candidate_length

            if candidate_length <= AI_SNAPSHOT_CHAR_BUDGET:
                return candidate

    return best_snapshot


def _build_ai_messages(system_prompt: str, question: str, table_snapshot: Dict[str, Any]) -> List[Dict[str, str]]:
    system_content = (system_prompt or "").strip() or (
        "你是一名擅长 TikTok 短视频电商数据分析的中文顾问。"
        "你必须严格基于用户提供的表格快照回答，不能编造表格里没有的数据。"
        "回答要直接、结构清晰、可执行。"
    )
    compaction = table_snapshot.get("context_compaction") or {}
    compaction_note = ""
    if compaction.get("applied"):
        compaction_note = (
            "\n\n注意：这份表格快照为了控制模型上下文，已经做过压缩。"
            f"原始约 {compaction.get('original_included_rows') or 0} 行 / {compaction.get('original_columns') or 0} 列，"
            f"当前发送 {compaction.get('final_included_rows') or 0} 行 / {compaction.get('final_columns') or 0} 列，"
            f"行采样方式={compaction.get('row_sampling') or 'full'}，"
            f"单元格最长保留 {compaction.get('cell_char_limit') or 0} 个字符。"
            "分析时优先结合 numeric_stats 和当前样本，不要把缺失字段当成原表一定为空。"
        )
    user_content = (
        "下面是当前表格快照，请先理解数据结构，再回答问题。\n\n"
        f"用户问题：\n{question.strip()}\n\n"
        "表格快照(JSON)：\n"
        f"{json.dumps(table_snapshot, ensure_ascii=False)}"
        f"{compaction_note}"
    )
    return [
        {"role": "system", "content": system_content},
        {"role": "user", "content": user_content},
    ]


def _parse_deepseek_response_text(text: str) -> Dict[str, Any]:
    content = (text or "").strip()
    if not content:
        raise HTTPException(status_code=502, detail="DeepSeek 返回了空响应。")

    if not content.startswith("{"):
        brace_index = content.find("{")
        if brace_index >= 0:
            content = content[brace_index:]

    try:
        return json.loads(content)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=502, detail=f"DeepSeek 响应不是合法 JSON：{exc}") from exc


def _extract_http_error_message(body_text: str, default_message: str) -> str:
    try:
        payload = _parse_deepseek_response_text(body_text)
        error = payload.get("error") or {}
        if isinstance(error, dict):
            return error.get("message") or default_message
        if isinstance(error, str):
            return error
    except HTTPException:
        pass
    except Exception:
        pass
    return default_message


def _call_deepseek(api_key: str, model: str, messages: List[Dict[str, str]]) -> Dict[str, Any]:
    body = {
        "model": model,
        "messages": messages,
        "stream": False,
        "temperature": 0.2,
    }
    request = urllib.request.Request(
        url=f"{DEEPSEEK_BASE_URL.rstrip('/')}/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=300) as response:
            raw_text = response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        raw_text = exc.read().decode("utf-8", errors="replace")
        message = _extract_http_error_message(raw_text, f"DeepSeek 请求失败：HTTP {exc.code}")
        raise HTTPException(status_code=exc.code, detail=message) from exc
    except urllib.error.URLError as exc:
        raise HTTPException(status_code=502, detail=f"无法连接 DeepSeek：{exc.reason}") from exc
    except TimeoutError as exc:
        raise HTTPException(status_code=504, detail="DeepSeek 响应超时，请稍后重试。") from exc

    data = _parse_deepseek_response_text(raw_text)
    choice = ((data.get("choices") or [{}])[0] or {}).get("message") or {}
    content = choice.get("content")
    if not content:
        raise HTTPException(status_code=502, detail="DeepSeek 没有返回可用内容。")

    return {
        "answer": content,
        "usage": data.get("usage") or {},
        "model": data.get("model") or model,
        "id": data.get("id") or "",
    }


def _run_batch_task(task_id: str) -> None:
    task = TASKS.get(task_id)
    if not task:
        return

    payload = task["request"]
    handles = _normalize_handles(payload.get("handles", []), payload.get("handles_text", ""))
    if not handles:
        TASKS.patch(task_id, status="failed", error="没有拿到有效的 TikTok 账号。")
        return

    TASKS.patch(task_id, status="running")
    TASKS.patch_progress(task_id, total_handles=len(handles), completed_handles=0, current_handle="")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir = OUTPUT_ROOT / f"task_{timestamp}_{task_id}"
    output_dir.mkdir(parents=True, exist_ok=True)

    results: List[Dict[str, Any]] = []
    try:
        for index, handle in enumerate(handles, start=1):
            TASKS.patch_progress(task_id, current_handle=handle, completed_handles=index - 1)
            result = core.scrape_profile(handle, video_limit=payload["video_limit"])
            results.append(result)

            if payload.get("save_per_handle_json", True):
                safe_name = core.make_safe_filename(handle, fallback=f"handle_{index}")
                core.save_json(output_dir / f"{safe_name}.json", result)

            TASKS.patch_progress(task_id, current_handle=handle, completed_handles=index)

        files: Dict[str, str] = {}
        if payload.get("save_summary_json", True):
            summary_path = output_dir / "summary.json"
            core.save_json(summary_path, {"结果列表": results})
            files["summary_json"] = str(summary_path)

        excel_path = None
        if payload.get("export_excel", True):
            excel_path = core.export_summary_to_excel(results, output_dir / "export.xlsx")
            if excel_path:
                files["excel"] = str(excel_path)

        core._save_translation_cache_if_needed()

        TASKS.patch(
            task_id,
            status="done",
            output_dir=str(output_dir),
            files=files,
            result={
                "结果列表": results,
                "成功账号数": sum(1 for r in results if not r.get("错误信息")),
                "失败账号数": sum(1 for r in results if r.get("错误信息")),
            },
        )
    except Exception as exc:
        TASKS.patch(
            task_id,
            status="failed",
            error=f"{type(exc).__name__}: {exc}",
            output_dir=str(output_dir),
            files=task.get("files", {}),
            result={"traceback": traceback.format_exc()},
        )


@app.get("/", response_class=HTMLResponse)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / 'index.html')


@app.get("/about", response_class=HTMLResponse)
def about() -> str:
    return """
<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <title>TikTok Local Service</title>
  <style>
    body { font-family: Arial, sans-serif; max-width: 900px; margin: 40px auto; line-height: 1.6; }
    code, pre { background: #f6f8fa; padding: 2px 6px; border-radius: 6px; }
    pre { padding: 12px; overflow: auto; }
  </style>
</head>
<body>
  <h1>TikTok Local Service 已启动</h1>
  <p>当前根路径已经切换为飞书可操作插件页面。</p>
  <p>如需查看接口说明，请访问 <code>/docs</code> 或 <code>/about</code>。</p>
  <ul>
    <li><code>GET /health</code></li>
    <li><code>GET /api/config</code></li>
    <li><code>POST /api/scrape/sync</code></li>
    <li><code>POST /api/tasks</code></li>
    <li><code>GET /api/tasks/{task_id}</code></li>
    <li><code>GET /api/tasks/{task_id}/download/summary</code></li>
    <li><code>GET /api/tasks/{task_id}/download/excel</code></li>
    <li><code>POST /api/ai/analyze-table</code></li>
  </ul>
</body>
</html>
"""


@app.get("/health")
def health() -> Dict[str, Any]:
    cookie = core.resolve_cookie()
    return {
        "ok": True,
        "service": APP_TITLE,
        "version": APP_VERSION,
        "cookie_configured": bool(cookie),
        "proxy_configured": bool(core.resolve_proxies()),
        "output_root": str(OUTPUT_ROOT),
        "deepseek_base_url": DEEPSEEK_BASE_URL,
    }


@app.get("/api/config")
def config() -> Dict[str, Any]:
    cookie = core.resolve_cookie()
    return {
        "ok": True,
        "cookie_configured": bool(cookie),
        "proxy": core.resolve_proxies(),
        "output_root": str(OUTPUT_ROOT),
        "default_video_limit": 20,
        "max_video_limit": 500,
        "ai_models": ["deepseek-chat", "deepseek-reasoner"],
    }


@app.post("/api/scrape/sync")
def scrape_sync(payload: SyncScrapeRequest) -> Dict[str, Any]:
    handle = core.normalize_handle(payload.handle)
    if not handle:
        raise HTTPException(status_code=400, detail="无效的 TikTok 账号或主页链接。")
    result = core.scrape_profile(handle, video_limit=payload.video_limit)
    return {"ok": True, "handle": handle, "result": result}


@app.post("/api/tasks")
def create_task(payload: TaskCreateRequest) -> Dict[str, Any]:
    handles = _normalize_handles(payload.handles, payload.handles_text)
    if not handles:
        raise HTTPException(status_code=400, detail="没有拿到有效的 TikTok 账号。")

    task = TASKS.create({
        "handles": handles,
        "handles_text": payload.handles_text,
        "video_limit": payload.video_limit,
        "export_excel": payload.export_excel,
        "save_per_handle_json": payload.save_per_handle_json,
        "save_summary_json": payload.save_summary_json,
    })
    worker = threading.Thread(target=_run_batch_task, args=(task["task_id"],), daemon=True)
    worker.start()
    return {"ok": True, **_serialize_result(TASKS.get(task["task_id"]))}


@app.get("/api/tasks/{task_id}")
def get_task(task_id: str) -> Dict[str, Any]:
    task = TASKS.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="task_id 不存在。")
    return {"ok": True, **_serialize_result(task)}


@app.get("/api/tasks/{task_id}/download/{file_kind}")
def download_task_file(task_id: str, file_kind: Literal["summary", "excel"]) -> FileResponse:
    task = TASKS.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="task_id 不存在。")

    files = task.get("files", {}) or {}
    if file_kind == "summary":
        path = files.get("summary_json")
        media_type = "application/json"
        filename = f"{task_id}_summary.json"
    else:
        path = files.get("excel")
        media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        filename = f"{task_id}_export.xlsx"

    if not path or not Path(path).exists():
        raise HTTPException(status_code=404, detail="文件暂不可用，请先确认任务已完成。")

    return FileResponse(path=path, media_type=media_type, filename=filename)


@app.post("/api/ai/analyze-table")
def analyze_table_with_ai(payload: AiAnalyzeRequest) -> Dict[str, Any]:
    api_key = payload.api_key.strip()
    if not api_key:
        raise HTTPException(status_code=400, detail="请先填写 DeepSeek API Key。")

    if not payload.table_snapshot:
        raise HTTPException(status_code=400, detail="没有收到表格快照数据。")

    compacted_snapshot = _compact_ai_table_snapshot(payload.table_snapshot)

    messages = _build_ai_messages(
        system_prompt=payload.system_prompt,
        question=payload.question,
        table_snapshot=compacted_snapshot,
    )
    result = _call_deepseek(api_key=api_key, model=payload.model, messages=messages)
    return {
        "ok": True,
        "answer": result["answer"],
        "usage": result["usage"],
        "model": result["model"],
        "id": result["id"],
        "snapshot_meta": {
            "table_name": compacted_snapshot.get("table_name") or "",
            "view_name": compacted_snapshot.get("view_name") or "",
            "included_rows": compacted_snapshot.get("included_rows") or 0,
            "scope_total_rows": compacted_snapshot.get("scope_total_rows") or 0,
            "truncated": bool(compacted_snapshot.get("truncated")),
            "context_compaction": compacted_snapshot.get("context_compaction") or {},
        },
    }
