import asyncio
import base64
import json
import os
import threading

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.agent.graph import build_graph
from app.memory.ltm import save_memory
from app.api.route_document import (
    ALLOWED_EXTENSIONS,
    MAX_FILE_BYTES,
    _answer_from_document,
    _detect_intent,
    _parse_with_markitdown,
    _split_text,
    _summarize_chunks,
    _translate_chunks,
)
from app.core.logger import get_logger

router = APIRouter()
graph = build_graph()
logger = get_logger("api.ws")

_NODE_LABELS = {
    "planner": "Đang lên kế hoạch...",
    "tool": "Đang thực thi công cụ...",
    "reflect": "Đang phân tích kết quả...",
    "final": "Đang tổng hợp câu trả lời...",
}


async def _stream_agent(
    websocket: WebSocket,
    user_id: str,
    conversation_id: str,
    user_input: str,
) -> None:
    """Run the LangGraph agent in a background thread and stream status/result over WS."""
    q: asyncio.Queue = asyncio.Queue()
    loop = asyncio.get_running_loop()

    def _run_sync():
        try:
            for chunk in graph.stream(
                {
                    "input": user_input,
                    "user_id": user_id,
                    "conversation_id": conversation_id,
                    "history": [],
                    "current_step": 0,
                    "max_steps": 5,
                }
            ):
                asyncio.run_coroutine_threadsafe(q.put(("chunk", chunk)), loop)
        except Exception as exc:
            asyncio.run_coroutine_threadsafe(q.put(("error", str(exc))), loop)
        finally:
            asyncio.run_coroutine_threadsafe(q.put(("done", None)), loop)

    thread = threading.Thread(target=_run_sync, daemon=True)
    thread.start()

    final_answer = None
    final_history: list = []

    while True:
        kind, payload = await q.get()

        if kind == "error":
            await websocket.send_json({"type": "error", "content": payload})
            break

        if kind == "done":
            if final_answer is None:
                await websocket.send_json(
                    {"type": "error", "content": "Không nhận được câu trả lời."}
                )
            else:
                try:
                    await asyncio.to_thread(
                        save_memory,
                        question=user_input,
                        final_answer=final_answer,
                        history=final_history,
                        user_id=user_id,
                        conversation_id=conversation_id,
                    )
                except Exception as exc:
                    logger.warning("[WS] save_memory failed: %s", exc)
            break

        # kind == "chunk" — payload is {node_name: state}
        for node_name, state in payload.items():
            if not isinstance(state, dict):
                continue

            if node_name == "final":
                fa = state.get("final_answer")
                if fa:
                    final_answer = fa
                    final_history = state.get("history", [])
                    await websocket.send_json({"type": "done", "content": fa})
                continue

            # Build a human-readable status label
            label = _NODE_LABELS.get(node_name, f"Bước: {node_name}...")
            action = state.get("action")
            last_tool = state.get("last_tool")
            step = state.get("current_step", 0)
            max_steps = state.get("max_steps", 5)

            if node_name == "planner" and action:
                label = f"Đang lên kế hoạch: {action}..."
            elif node_name == "tool" and last_tool:
                label = f"Đang dùng công cụ: {last_tool}..."
            elif node_name == "reflect":
                label = f"Đang phân tích... (bước {step}/{max_steps})"

            await websocket.send_json({"type": "status", "content": label})


async def _process_document(
    websocket: WebSocket,
    filename: str,
    file_b64: str,
    prompt: str,
) -> None:
    """Decode, parse, and process an uploaded document, streaming status over WS."""
    try:
        file_bytes = base64.b64decode(file_b64)
    except Exception:
        await websocket.send_json(
            {"type": "error", "content": "File data không hợp lệ (base64 error)"}
        )
        return

    if len(file_bytes) > MAX_FILE_BYTES:
        await websocket.send_json(
            {"type": "error", "content": "File quá lớn (tối đa 20MB)"}
        )
        return

    extension = os.path.splitext(filename)[1].lower()
    if extension not in ALLOWED_EXTENSIONS:
        await websocket.send_json(
            {"type": "error", "content": f"Định dạng không hỗ trợ: {extension}"}
        )
        return

    # Step 1 — intent detection
    await websocket.send_json({"type": "status", "content": "Đang phân tích ý định..."})
    try:
        intent = await asyncio.to_thread(_detect_intent, prompt)
    except Exception as exc:
        await websocket.send_json(
            {"type": "error", "content": f"Phát hiện ý định thất bại: {exc}"}
        )
        return

    task = intent["task"]
    target_language = intent["target_language"]
    instruction = intent["instruction"]

    # Step 2 — parse file
    await websocket.send_json(
        {"type": "status", "content": f"Nhiệm vụ: {task} | Đang đọc file..."}
    )
    try:
        parsed_text = await asyncio.to_thread(_parse_with_markitdown, file_bytes, extension)
    except Exception as exc:
        await websocket.send_json({"type": "error", "content": f"Không đọc được file: {exc}"})
        return

    if not parsed_text or not parsed_text.strip():
        await websocket.send_json({"type": "error", "content": "File không có nội dung"})
        return

    chunks = _split_text(parsed_text)
    await websocket.send_json(
        {"type": "status", "content": f"Đã tách thành {len(chunks)} phần, đang xử lý..."}
    )

    # Step 3 — execute task
    try:
        if task == "summarize":
            result = await asyncio.to_thread(_summarize_chunks, chunks)
        elif task == "translate":
            result = await asyncio.to_thread(_translate_chunks, chunks, target_language)
        else:
            result = await asyncio.to_thread(_answer_from_document, chunks, instruction)
    except Exception as exc:
        await websocket.send_json({"type": "error", "content": f"Xử lý LLM thất bại: {exc}"})
        return

    await websocket.send_json(
        {
            "type": "done",
            "content": result,
            "meta": {
                "filename": filename,
                "detected_task": task,
                "chunks": len(chunks),
            },
        }
    )


@router.websocket("/ws/{user_id}/{conversation_id}")
async def websocket_endpoint(
    websocket: WebSocket, user_id: str, conversation_id: str
):
    await websocket.accept()
    logger.info("[WS] Connected: user=%s conv=%s", user_id, conversation_id)

    try:
        while True:
            raw = await websocket.receive_text()
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                await websocket.send_json({"type": "error", "content": "Invalid JSON"})
                continue

            msg_type = msg.get("type")

            if msg_type == "chat":
                user_input = (msg.get("input") or "").strip()
                if not user_input:
                    await websocket.send_json({"type": "error", "content": "Input trống"})
                    continue
                await _stream_agent(websocket, user_id, conversation_id, user_input)

            elif msg_type == "document":
                filename = msg.get("filename") or "file"
                file_b64 = msg.get("file") or ""
                prompt = (msg.get("prompt") or "").strip()
                if not file_b64 or not prompt:
                    await websocket.send_json(
                        {"type": "error", "content": "Thiếu file hoặc prompt"}
                    )
                    continue
                await _process_document(websocket, filename, file_b64, prompt)

            else:
                await websocket.send_json(
                    {"type": "error", "content": f"Unknown message type: {msg_type}"}
                )

    except WebSocketDisconnect:
        logger.info("[WS] Disconnected: user=%s conv=%s", user_id, conversation_id)
    except Exception as exc:
        logger.exception("[WS] Unexpected error: %s", exc)
        try:
            await websocket.send_json({"type": "error", "content": str(exc)})
        except Exception:
            pass
