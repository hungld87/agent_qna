"""
Service to sync Google Drive folders to local storage and index with GraphRAG.
"""

import asyncio
import logging
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Callable

import requests
from dotenv import load_dotenv

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

# Add graph_rag source to path
GRAPH_RAG_SRC = Path(__file__).parent.parent.parent / "graph_rag" / "src"
GRAPH_RAG_ENV = Path(__file__).parent.parent.parent / "graph_rag" / ".env"
if str(GRAPH_RAG_SRC) not in sys.path:
    sys.path.insert(0, str(GRAPH_RAG_SRC))


def _load_graph_rag_env() -> None:
    """Ensure graph_rag env values override app-level env during indexing."""
    if GRAPH_RAG_ENV.exists():
        load_dotenv(dotenv_path=GRAPH_RAG_ENV, override=True)


class DriveFileProcessor:
    """Process files downloaded from Google Drive."""

    @staticmethod
    def extract_text(file_path: Path, mime_type: str) -> str:
        """Extract text from file based on MIME type."""
        try:
            if mime_type == "text/plain":
                return file_path.read_text(encoding="utf-8", errors="ignore")

            elif mime_type == "application/pdf":
                try:
                    import PyPDF2

                    with open(file_path, "rb") as f:
                        reader = PyPDF2.PdfReader(f)
                        text = ""
                        for page in reader.pages:
                            text += page.extract_text() or ""
                    return text
                except ImportError:
                    return f"[PDF] {file_path.name}\n(PDF parsing requires PyPDF2)"

            elif mime_type in [
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                "application/msword",
            ]:
                try:
                    from docx import Document

                    doc = Document(file_path)
                    text = "\n".join([p.text for p in doc.paragraphs])
                    return text
                except ImportError:
                    return f"[DOCX] {file_path.name}\n(DOCX parsing requires python-docx)"

            elif mime_type == "text/html":
                try:
                    from markdownify import markdownify

                    html_content = file_path.read_text(encoding="utf-8", errors="ignore")
                    return markdownify(html_content)
                except ImportError:
                    html_content = file_path.read_text(encoding="utf-8", errors="ignore")
                    return f"[HTML]\n{html_content}"

            elif mime_type == "text/markdown":
                return file_path.read_text(encoding="utf-8", errors="ignore")

            else:
                # Fallback: treat as text
                return file_path.read_text(encoding="utf-8", errors="ignore")

        except Exception as e:
            return f"[ERROR parsing {file_path.name}] {str(e)}"


class GoogleDriveSyncer:
    """Sync Google Drive folders and index them with GraphRAG."""

    def __init__(self, access_token: str, email: str):
        self.access_token = access_token
        self.email = email
        self.drive_api_url = "https://www.googleapis.com/drive/v3"
        self.headers = {"Authorization": f"Bearer {access_token}"}
        self.scan_errors: list[str] = []
        self._google_export_mimes = {
            "application/vnd.google-apps.document": "text/plain",
        }

    @staticmethod
    def _sanitize_file_name(name: str) -> str:
        return (
            name.replace("/", "_")
            .replace("\\", "_")
            .replace(":", "_")
            .replace("*", "_")
            .replace("?", "_")
            .replace('"', "_")
            .replace("<", "_")
            .replace(">", "_")
            .replace("|", "_")
        )

    def list_files_in_folder(self, folder_id: str) -> list[dict[str, Any]]:
        """List all files in a Google Drive folder recursively."""
        files = []

        def _recurse(folder_id: str, path_prefix: str = ""):
            query = f"'{folder_id}' in parents and trashed=false"
            page_token = None
            try:
                while True:
                    params = {
                        "q": query,
                        "spaces": "drive",
                        "fields": "nextPageToken, files(id, name, mimeType, webViewLink)",
                        "pageSize": 1000,
                        "includeItemsFromAllDrives": True,
                        "supportsAllDrives": True,
                    }
                    if page_token:
                        params["pageToken"] = page_token

                    response = requests.get(
                        f"{self.drive_api_url}/files",
                        headers=self.headers,
                        params=params,
                        timeout=30,
                    )
                    response.raise_for_status()
                    data = response.json()

                    for item in data.get("files", []):
                        item_path = f"{path_prefix}/{item['name']}" if path_prefix else item["name"]

                        if item["mimeType"] == "application/vnd.google-apps.folder":
                            _recurse(item["id"], item_path)
                        else:
                            files.append(
                                {
                                    "id": item["id"],
                                    "name": item["name"],
                                    "mimeType": item["mimeType"],
                                    "path": item_path,
                                    "webViewLink": item.get("webViewLink", ""),
                                }
                            )

                    page_token = data.get("nextPageToken")
                    if not page_token:
                        break
            except Exception as e:
                print(f"Error listing folder {folder_id}: {e}")
                self.scan_errors.append(f"Folder {folder_id}: {str(e)}")

        _recurse(folder_id)
        return files

    def download_file(self, file_id: str, file_name: str, mime_type: str) -> Path | None:
        """Download a file from Google Drive."""
        try:
            # Google native docs must be exported; regular files use alt=media.
            if mime_type in self._google_export_mimes:
                export_mime = self._google_export_mimes[mime_type]
                url = f"{self.drive_api_url}/files/{file_id}/export"
                params = {"mimeType": export_mime}
            else:
                url = f"{self.drive_api_url}/files/{file_id}"
                params = {"alt": "media"}

            response = requests.get(
                url=url,
                headers=self.headers,
                params=params,
                timeout=60,
                stream=True,
            )
            response.raise_for_status()

            # Save to temp file
            safe_name = self._sanitize_file_name(file_name)
            temp_file = Path(tempfile.gettempdir()) / f"drive_{file_id}_{safe_name}"
            temp_file.write_bytes(response.content)
            return temp_file
        except Exception as e:
            print(f"Error downloading file {file_name}: {e}")
            return None

    async def sync_folders_to_input_dir(
        self,
        folder_ids: list[str],
        output_dir: Path,
        progress_callback: Callable[[dict[str, Any]], None] | None = None,
    ) -> tuple[list[Path], int]:
        """
        Download files from Drive folders and convert to .txt files.
        Returns tuple of (created .txt file paths, total discovered files).
        """
        output_dir.mkdir(parents=True, exist_ok=True)
        txt_files = []

        all_files = []
        for folder_id in folder_ids:
            all_files.extend(self.list_files_in_folder(folder_id))

        total_files = len(all_files)
        if progress_callback:
            progress_callback(
                {
                    "status": "downloading",
                    "progress": 10,
                    "stage": "downloading",
                    "message": f"Discovered {total_files} files in selected folders",
                    "total_files": total_files,
                    "processed_files": 0,
                    "indexed_files": 0,
                }
            )

        processed_files = 0

        for file_info in all_files:
            file_path: Path | None = None
            try:
                if (
                    file_info["mimeType"].startswith("application/vnd.google-apps")
                    and file_info["mimeType"] not in self._google_export_mimes
                ):
                    print(f"Skipping {file_info['name']} (unsupported Google native format)")
                    continue

                # Download file
                file_path = self.download_file(
                    file_info["id"],
                    file_info["name"],
                    file_info["mimeType"],
                )
                if not file_path:
                    continue

                # Extract text
                text_content = DriveFileProcessor.extract_text(file_path, file_info["mimeType"])

                # Save as .txt
                safe_name = self._sanitize_file_name(file_info["path"])
                txt_file = output_dir / f"{safe_name}_{file_info['id']}.txt"
                txt_file.write_text(text_content, encoding="utf-8")
                txt_files.append(txt_file)

                print(f"Processed: {file_info['path']} -> {txt_file.name}")

            except Exception as e:
                print(f"Error processing {file_info['name']}: {e}")
            finally:
                processed_files += 1
                if progress_callback and total_files > 0:
                    progress = 10 + int((processed_files / total_files) * 60)
                    progress_callback(
                        {
                            "status": "downloading",
                            "progress": min(progress, 70),
                            "stage": "downloading",
                            "message": f"Processed {processed_files}/{total_files} files",
                            "total_files": total_files,
                            "processed_files": processed_files,
                            "indexed_files": len(txt_files),
                        }
                    )

                if file_path and file_path.exists():
                    file_path.unlink(missing_ok=True)

        return txt_files, total_files


class SyncProgressStore:
    """In-memory per-user progress store for knowledge sync jobs."""

    def __init__(self):
        self._data: dict[str, dict[str, Any]] = {}

    def set(self, email: str, payload: dict[str, Any]) -> None:
        self._data[email] = payload

    def get(self, email: str) -> dict[str, Any]:
        return self._data.get(
            email,
            {
                "status": "idle",
                "progress": 0,
                "stage": "idle",
                "message": "No sync job running",
                "total_files": 0,
                "processed_files": 0,
                "indexed_files": 0,
            },
        )


PROGRESS_STORE = SyncProgressStore()


def get_sync_progress(email: str) -> dict[str, Any]:
    """Read current sync progress for a user."""
    return PROGRESS_STORE.get(email)


async def sync_knowledge_with_graph_rag(
    access_token: str, email: str, folder_ids: list[str]
) -> dict[str, Any]:
    """
    Main entrypoint: sync Drive folders and index with GraphRAG.
    Returns status and summary.
    """
    try:
        PROGRESS_STORE.set(
            email,
            {
                "status": "running",
                "progress": 5,
                "stage": "preparing",
                "message": "Preparing sync workspace",
                "total_files": 0,
                "processed_files": 0,
                "indexed_files": 0,
            },
        )

        # Create user-specific input directory
        user_input_dir = Path(f"/tmp/graph_rag_input/{email}")
        user_input_dir.mkdir(parents=True, exist_ok=True)

        # Prevent stale documents from previous sync runs being re-indexed.
        for stale in user_input_dir.glob("*.txt"):
            stale.unlink(missing_ok=True)

        # Sync from Drive
        syncer = GoogleDriveSyncer(access_token, email)
        txt_files, total_files = await syncer.sync_folders_to_input_dir(
            folder_ids,
            user_input_dir,
            progress_callback=lambda payload: PROGRESS_STORE.set(email, payload),
        )

        if not txt_files:
            details = ""
            if syncer.scan_errors:
                details = f" Details: {' | '.join(syncer.scan_errors[:3])}"

            hint = (
                " Please ensure selected folders/files are accessible to this OAuth scope. "
                "If this app uses drive.file, only files granted to the app are readable."
            )
            PROGRESS_STORE.set(
                email,
                {
                    "status": "error",
                    "progress": 100,
                    "stage": "completed",
                    "message": f"No files were downloaded from Google Drive.{hint}{details}",
                    "total_files": total_files,
                    "processed_files": total_files,
                    "indexed_files": 0,
                },
            )
            return {
                "status": "error",
                "message": f"No files were downloaded from Google Drive.{hint}{details}",
                "files_processed": 0,
            }

        # Run GraphRAG indexing (remote API preferred for dockerized split deployment).
        logger.info(f"=== Starting GraphRAG indexing for {email} ===")
        logger.info(f"Input directory: {user_input_dir}")
        logger.info(f"Files to index: {[f.name for f in txt_files]}")

        PROGRESS_STORE.set(
            email,
            {
                "status": "running",
                "progress": 80,
                "stage": "indexing",
                "message": f"Indexing {len(txt_files)} prepared text files into GraphRAG",
                "total_files": total_files,
                "processed_files": total_files,
                "indexed_files": 0,
            },
        )

        loop = asyncio.get_event_loop()
        index_timeout_seconds = int(os.getenv("GRAPH_RAG_INDEX_TIMEOUT_SECONDS", "1800"))
        start_time = time.monotonic()

        graph_rag_api_url = os.getenv("GRAPH_RAG_API_URL", "").strip().rstrip("/")

        def _run_indexing_with_logging():
            try:
                if graph_rag_api_url:
                    logger.info("Using remote GraphRAG API for indexing: %s", graph_rag_api_url)
                    resp = requests.post(
                        f"{graph_rag_api_url}/index",
                        json={"input_dir": str(user_input_dir)},
                        timeout=index_timeout_seconds + 30,
                    )
                    if not resp.ok:
                        raise RuntimeError(f"Remote GraphRAG API error {resp.status_code}: {resp.text[:500]}")
                    logger.info("Remote GraphRAG API indexing completed: %s", resp.text[:300])
                    return

                _load_graph_rag_env()
                logger.info("Launching local GraphRAG CLI subprocess for indexing...")
                env = os.environ.copy()
                env["PYTHONPATH"] = str(GRAPH_RAG_SRC)

                cmd = [
                    sys.executable,
                    "-m",
                    "graph_rag.cli",
                    "index",
                    "--input-dir",
                    str(user_input_dir),
                ]
                logger.info(f"Running: {' '.join(cmd)}")

                process = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    env=env,
                    bufsize=1,
                )

                for line in process.stdout:
                    line = line.rstrip()
                    if line:
                        logger.info(f"[PIPELINE] {line}")

                returncode = process.wait()
                if returncode != 0:
                    raise RuntimeError(f"GraphRAG indexing failed with exit code {returncode}")

                logger.info("Local GraphRAG indexing subprocess completed successfully")
            except Exception as e:
                logger.error(f"GraphRAG indexing failed: {e}", exc_info=True)
                raise

        index_future = loop.run_in_executor(None, _run_indexing_with_logging)

        while True:
            done, _ = await asyncio.wait({index_future}, timeout=2)
            if done:
                logger.info("Indexing task completed")
                await index_future
                break

            elapsed = int(time.monotonic() - start_time)
            if elapsed % 10 == 0:
                logger.info(f"Indexing in progress... {elapsed}s elapsed, progress: {min(95, 80 + max(1, elapsed // 10))}%")

            if elapsed >= index_timeout_seconds:
                logger.error(f"Indexing timeout after {elapsed}s, max: {index_timeout_seconds}s")
                PROGRESS_STORE.set(
                    email,
                    {
                        "status": "error",
                        "progress": 100,
                        "stage": "completed",
                        "message": (
                            "Sync failed: GraphRAG indexing timed out. "
                            "Please check Neo4j/Qdrant/Azure connectivity and try again."
                        ),
                        "total_files": total_files,
                        "processed_files": total_files,
                        "indexed_files": 0,
                    },
                )
                return {
                    "status": "error",
                    "message": (
                        "Sync failed: GraphRAG indexing timed out. "
                        "Please check Neo4j/Qdrant/Azure connectivity and try again."
                    ),
                    "files_processed": len(txt_files),
                }

            heartbeat_progress = min(95, 80 + max(1, elapsed // 10))
            PROGRESS_STORE.set(
                email,
                {
                    "status": "running",
                    "progress": heartbeat_progress,
                    "stage": "indexing",
                    "message": f"Indexing in progress... {elapsed}s elapsed",
                    "total_files": total_files,
                    "processed_files": total_files,
                    "indexed_files": 0,
                },
            )

        PROGRESS_STORE.set(
            email,
            {
                "status": "completed",
                "progress": 100,
                "stage": "completed",
                "message": f"Successfully synced and indexed {len(txt_files)} files",
                "total_files": total_files,
                "processed_files": total_files,
                "indexed_files": len(txt_files),
            },
        )

        logger.info(f"=== GraphRAG indexing completed successfully for {email} ===")
        return {
            "status": "success",
            "message": f"Successfully synced and indexed {len(txt_files)} files",
            "files_processed": len(txt_files),
            "synced_folders": folder_ids,
        }

    except Exception as e:
        logger.error(f"Sync failed: {e}", exc_info=True)
        message = f"Sync failed: {str(e)}"
        if "Neo.ClientError.Security.Unauthorized" in str(e) or "authentication failure" in str(e).lower():
            message = (
                "Sync failed: Neo4j authentication failed. "
                "Please verify NEO4J_URI/NEO4J_USER/NEO4J_PASSWORD in both .env and graph_rag/.env."
            )
            logger.error(f"Neo4j auth issue detected: {message}")

        PROGRESS_STORE.set(
            email,
            {
                "status": "error",
                "progress": 100,
                "stage": "completed",
                "message": message,
                "total_files": 0,
                "processed_files": 0,
                "indexed_files": 0,
            },
        )
        return {
            "status": "error",
            "message": message,
            "files_processed": 0,
        }
