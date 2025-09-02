"""
V-SME AI FastAPI Backend - Healthcare Coding Compliance and ERA Analysis
Production-ready backend for medical coding validation and ERA processing
"""
import os
import uvicorn
from app import create_app

app = create_app()

if __name__ == "__main__":
    # Development server configuration
    port = int(os.getenv("PORT", "5000"))
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=port,
        reload=True,
        log_level="info"
    )
