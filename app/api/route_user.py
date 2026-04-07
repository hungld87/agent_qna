"""User profile, personalization, and knowledge management routes."""
import asyncio
from typing import Any

from fastapi import APIRouter, HTTPException, Header

from app.db.postgres import (
    get_personalization,
    update_personalization,
    get_knowledge_folders,
    update_knowledge_folders,
)
from app.services.drive_sync import sync_knowledge_with_graph_rag, get_sync_progress

router = APIRouter()
SYNC_TASKS: dict[str, asyncio.Task] = {}


@router.get("/user/personalization")
async def get_user_personalization(x_user_email: str = Header(None)) -> dict[str, Any]:
    """Get user personalization data."""
    if not x_user_email:
        raise HTTPException(status_code=400, detail="User email not provided")
    
    try:
        data = get_personalization(x_user_email)
        return data
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve personalization: {str(e)}")


@router.post("/user/personalization")
async def save_user_personalization(
    data: dict[str, Any],
    x_user_email: str = Header(None)
) -> dict[str, Any]:
    """Save user personalization data."""
    if not x_user_email:
        raise HTTPException(status_code=400, detail="User email not provided")
    
    try:
        result = update_personalization(x_user_email, data)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save personalization: {str(e)}")


@router.get("/user/knowledge")
async def get_user_knowledge(x_user_email: str = Header(None)) -> dict[str, Any]:
    """Get user knowledge folders."""
    if not x_user_email:
        raise HTTPException(status_code=400, detail="User email not provided")
    
    try:
        folders = get_knowledge_folders(x_user_email)
        return {"folders": folders}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve knowledge folders: {str(e)}")


@router.post("/user/knowledge")
async def save_user_knowledge(
    data: dict[str, Any],
    x_user_email: str = Header(None)
) -> dict[str, Any]:
    """Save user knowledge folders."""
    if not x_user_email:
        raise HTTPException(status_code=400, detail="User email not provided")
    
    try:
        folders = data.get("folders", [])
        result = update_knowledge_folders(x_user_email, folders)
        return {"folders": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save knowledge folders: {str(e)}")


@router.post("/user/knowledge/sync")
async def sync_user_knowledge(
    data: dict[str, Any],
    x_user_email: str = Header(None)
) -> dict[str, Any]:
    """Sync knowledge from Google Drive folders."""
    if not x_user_email:
        raise HTTPException(status_code=400, detail="User email not provided")
    
    try:
        folders = data.get("folders", [])
        access_token = data.get("access_token")
        
        if not access_token:
            raise HTTPException(status_code=400, detail="Google Drive access token not provided")
        
        if not folders:
            raise HTTPException(status_code=400, detail="No folders selected")
        
        # Extract folder IDs from folder objects
        folder_ids = [f.get("id") for f in folders if f.get("id")]
        
        if not folder_ids:
            raise HTTPException(status_code=400, detail="No valid folder IDs found")
        
        existing_task = SYNC_TASKS.get(x_user_email)
        if existing_task and not existing_task.done():
            raise HTTPException(status_code=409, detail="A sync job is already running")

        async def _run_sync_job() -> None:
            try:
                await sync_knowledge_with_graph_rag(access_token, x_user_email, folder_ids)
            finally:
                current_task = SYNC_TASKS.get(x_user_email)
                if current_task is asyncio.current_task():
                    SYNC_TASKS.pop(x_user_email, None)

        task = asyncio.create_task(_run_sync_job())
        SYNC_TASKS[x_user_email] = task

        return {
            "status": "started",
            "message": "Knowledge sync started",
            "synced_folders": folder_ids,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to sync knowledge: {str(e)}")


@router.get("/user/knowledge/sync/status")
async def get_user_knowledge_sync_status(x_user_email: str = Header(None)) -> dict[str, Any]:
    """Get current sync status/progress for the authenticated user."""
    if not x_user_email:
        raise HTTPException(status_code=400, detail="User email not provided")

    progress = get_sync_progress(x_user_email)
    task = SYNC_TASKS.get(x_user_email)
    is_running = bool(task and not task.done())
    progress["is_running"] = is_running
    return progress
