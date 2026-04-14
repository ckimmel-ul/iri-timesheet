# ==============================================================================
# File: main.py
# Description: Scalable FastAPI application for IRI Time Entry Portal.
# Author: Roo Code / Elite Python Architect
# Version: 4.1.0
# Date: 2026-04-14
# Notes: Fixed router inclusion and added explicit route debugging.
# ==============================================================================

import logging
from fastapi import FastAPI, Request, Response
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware

# Explicitly import routers to ensure they are loaded correctly
from api.routers.admin import router as admin_router
from api.routers.manager import router as manager_router
from api.routers.entries import router as entries_router
from api.routers.reports import router as reports_router

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="IRI Time Entry & Reporting Portal",
    description="Professional time tracking and reporting system.",
    version="4.1.0"
)

# Middleware for request logging
@app.middleware("http")
async def log_requests(request: Request, call_next):
    logger.info(f"REQ: {request.method} {request.url.path}")
    response = await call_next(request)
    logger.info(f"RES: {response.status_code}")
    return response

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include Routers with explicit prefixes (though they are already in the routers)
app.include_router(admin_router)
app.include_router(manager_router)
app.include_router(entries_router)
app.include_router(reports_router)

@app.get("/health")
async def health():
    return {"status": "ok", "version": "4.1.0"}

@app.get("/", response_class=HTMLResponse)
async def read_index():
    try:
        with open("index.html", "r", encoding="utf-8") as f:
            return f.read()
    except Exception as e:
        logger.error(f"Error reading index.html: {e}")
        return HTMLResponse(content="<h1>Error loading page</h1>", status_code=500)

# Debug endpoint to list all registered routes
@app.get("/debug-routes")
async def debug_routes():
    routes = []
    for route in app.routes:
        routes.append({
            "path": route.path,
            "name": route.name,
            "methods": list(route.methods) if hasattr(route, "methods") else None
        })
    return {"routes": routes}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8080, reload=True)
