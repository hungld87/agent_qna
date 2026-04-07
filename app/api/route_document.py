import json
import os
import re
import tempfile
from typing import Any, Dict, List

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from markitdown import MarkItDown

from app.core.llm import llm
from app.core.logger import get_logger


router = APIRouter()
logger = get_logger("api.route_document")

ALLOWED_EXTENSIONS = {".pdf", ".md", ".txt", ".docx", ".pptx"}
MAX_FILE_BYTES = 20 * 1024 * 1024
CHUNK_SIZE = 6000
CHUNK_OVERLAP = 400
SUPPORTED_TASKS = ["summarize", "translate", "qa", "extract", "analyze"]


def _split_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> List[str]:
    cleaned = (text or "").strip()
    if not cleaned:
        return []

    chunks = []
    start = 0
    length = len(cleaned)

    while start < length:
        end = min(start + chunk_size, length)
        chunk = cleaned[start:end]
        if chunk.strip():
            chunks.append(chunk)

        if end == length:
            break

        start = max(0, end - overlap)

    return chunks


def _parse_with_markitdown(file_bytes: bytes, suffix: str) -> str:
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp:
            temp.write(file_bytes)
            temp_path = temp.name

        md = MarkItDown()
        result = md.convert(temp_path)

        text_content = getattr(result, "text_content", None)
        if text_content and isinstance(text_content, str):
            return text_content

        return str(result)
    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)


def _summarize_chunks(chunks: List[str]) -> str:
    partial_summaries = []

    for idx, chunk in enumerate(chunks, start=1):
        prompt = (
            "You are a precise assistant. Summarize this document chunk in Vietnamese. "
            "Keep key facts, numbers, entities, and decisions.\n\n"
            f"Chunk {idx}/{len(chunks)}:\n{chunk}"
        )
        response = llm.invoke(prompt)
        partial = getattr(response, "content", str(response)).strip()
        partial_summaries.append(partial)

    if len(partial_summaries) == 1:
        return partial_summaries[0]

    merge_prompt = (
        "You are a precise assistant. Merge these partial summaries into one final summary in Vietnamese. "
        "Avoid duplication and keep the most important information only.\n\n"
        + "\n\n".join(
            [f"Partial summary {idx}:\n{item}" for idx, item in enumerate(partial_summaries, start=1)]
        )
    )
    merged = llm.invoke(merge_prompt)
    return getattr(merged, "content", str(merged)).strip()


def _translate_chunks(chunks: List[str], target_language: str) -> str:
    translated_parts = []

    for idx, chunk in enumerate(chunks, start=1):
        prompt = (
            f"Translate the following text to {target_language}. "
            "Preserve meaning, numbers, names, and formatting where possible. "
            "Return only translated text.\n\n"
            f"Chunk {idx}/{len(chunks)}:\n{chunk}"
        )
        response = llm.invoke(prompt)
        translated = getattr(response, "content", str(response)).strip()
        translated_parts.append(translated)

    # Return one final merged output for the user.
    return "\n\n".join(translated_parts)


def _detect_intent(user_prompt: str) -> Dict[str, Any]:
    """Use LLM to detect task intent and parameters from user's natural language prompt."""
    system = (
        "You are an intent classifier for a document processing system.\n"
        "Analyze the user's instruction and return a JSON object with these fields:\n"
        '  "task": one of ["summarize", "translate", "qa", "extract", "analyze"]\n'
        '  "target_language": language string if task is translate, else null\n'
        '  "instruction": a clean, concise version of what the user wants (English)\n\n'
        "Task definitions:\n"
        "  summarize  — condense the document into key points\n"
        "  translate  — convert document text to another language\n"
        "  qa         — answer a specific question about the document content\n"
        "  extract    — pull out specific data (list items, numbers, names, dates, etc.)\n"
        "  analyze    — in-depth analysis, critique, or evaluation of the document\n\n"
        "Return ONLY valid JSON, no explanation."
    )
    user_msg = f"User instruction: {user_prompt}"
    raw = llm.invoke([{"role": "system", "content": system}, {"role": "user", "content": user_msg}])
    raw_text = getattr(raw, "content", str(raw)).strip()

    # Strip markdown fences if present
    raw_text = re.sub(r"^```(?:json)?\s*", "", raw_text)
    raw_text = re.sub(r"\s*```$", "", raw_text)

    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError:
        logger.warning("[DOC] Intent JSON parse failed, defaulting to summarize. raw=%s", raw_text)
        parsed = {}

    task = parsed.get("task", "summarize")
    if task not in SUPPORTED_TASKS:
        task = "summarize"

    return {
        "task": task,
        "target_language": parsed.get("target_language") or "Vietnamese",
        "instruction": parsed.get("instruction") or user_prompt,
    }


def _answer_from_document(chunks: List[str], instruction: str) -> str:
    """Answer a free-form question / extract / analyze request about document content."""
    # For large docs, summarize chunks first then answer from combined summary
    if len(chunks) == 1:
        combined = chunks[0]
    else:
        partial_summaries = []
        for idx, chunk in enumerate(chunks, start=1):
            resp = llm.invoke(
                f"Briefly summarize the key content of this document chunk (chunk {idx}/{len(chunks)}):\n\n{chunk}"
            )
            partial_summaries.append(getattr(resp, "content", str(resp)).strip())
        combined = "\n\n".join(partial_summaries)

    prompt = (
        "You are a helpful document assistant. "
        "Based on the document content below, fulfill the user's instruction.\n\n"
        f"Document content:\n{combined}\n\n"
        f"User instruction: {instruction}\n\n"
        "Respond in the same language as the user's instruction."
    )
    response = llm.invoke(prompt)
    return getattr(response, "content", str(response)).strip()


@router.post("/process")
def process_document(
    file: UploadFile = File(...),
    prompt: str = Form(...),
):
    """
    Process an uploaded document based on a natural language prompt.
    The intent (summarize / translate / qa / extract / analyze) is auto-detected from the prompt.
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename")

    extension = os.path.splitext(file.filename)[1].lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Unsupported file type. Allowed: pdf, md, txt, docx, pptx")

    file_bytes = file.file.read()
    if not file_bytes:
        raise HTTPException(status_code=400, detail="Empty file")

    if len(file_bytes) > MAX_FILE_BYTES:
        raise HTTPException(status_code=400, detail="File too large. Max size is 20MB")

    # --- Step 1: Detect intent from user prompt ---
    logger.info("[DOC] Detecting intent from prompt: %s", prompt[:120])
    try:
        intent = _detect_intent(prompt)
    except Exception as exc:
        logger.exception("[DOC] Intent detection failed: %s", exc)
        raise HTTPException(status_code=500, detail="Failed to detect intent from prompt")

    task = intent["task"]
    target_language = intent["target_language"]
    instruction = intent["instruction"]
    logger.info("[DOC] Detected intent: task=%s target_language=%s file=%s size=%s",
                task, target_language, file.filename, len(file_bytes))

    # --- Step 2: Parse file ---
    try:
        parsed_text = _parse_with_markitdown(file_bytes=file_bytes, suffix=extension)
    except Exception as exc:
        logger.exception("[DOC] Parse failed: %s", exc)
        raise HTTPException(status_code=500, detail="Failed to parse file")

    if not parsed_text or not parsed_text.strip():
        raise HTTPException(status_code=400, detail="Parsed text is empty")

    chunks = _split_text(parsed_text)
    if not chunks:
        raise HTTPException(status_code=400, detail="No usable text after parsing")

    logger.info("[DOC] Parsed chars=%s chunks=%s", len(parsed_text), len(chunks))

    # --- Step 3: Execute task ---
    try:
        if task == "summarize":
            final_output = _summarize_chunks(chunks)
        elif task == "translate":
            final_output = _translate_chunks(chunks, target_language=target_language)
        else:
            # qa / extract / analyze — free-form answer
            final_output = _answer_from_document(chunks, instruction=instruction)
    except Exception as exc:
        logger.exception("[DOC] LLM processing failed: %s", exc)
        raise HTTPException(status_code=500, detail="LLM processing failed")

    return {
        "filename": file.filename,
        "detected_task": task,
        "instruction": instruction,
        "target_language": target_language if task == "translate" else None,
        "chunks": len(chunks),
        "result": final_output,
    }
