import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.route_agent import router as agent_router
from app.api.route_auth import router as auth_router
from app.api.route_document import router as document_router
from app.api.route_user import router as user_router
from app.api.route_ws import router as ws_router

app = FastAPI(title="AI Agent API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(agent_router, prefix="/agent")
app.include_router(auth_router, prefix="/auth")
app.include_router(document_router, prefix="/documents")
app.include_router(user_router, prefix="/api")
app.include_router(ws_router)  # WS routes: /ws/{user_id}/{conversation_id}

# Serve built Vue frontend if available
_frontend_dist = os.path.join(os.path.dirname(__file__), "../frontend/dist")
if os.path.isdir(_frontend_dist):
    app.mount("/", StaticFiles(directory=_frontend_dist, html=True), name="static")