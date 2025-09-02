"""
V-SME AI FastAPI Application Factory
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import era, codes, ingest
from app.database import init_database

def create_app() -> FastAPI:
    """Create and configure FastAPI application"""
    
    app = FastAPI(
        title="V-SME AI Healthcare Backend",
        description="FastAPI backend for medical coding compliance and ERA analysis with NCCI/MUE validation",
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc"
    )
    
    # Configure CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # Configure appropriately for production
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # Initialize database (in-memory stores for MVP)
    init_database()
    
    # Include routers
    app.include_router(era.router, prefix="/analyze", tags=["ERA Analysis"])
    app.include_router(codes.router, prefix="/code-facts", tags=["Medical Codes"])
    app.include_router(ingest.router, prefix="/ingest", tags=["Data Ingestion"])
    
    @app.get("/")
    async def root():
        return {
            "message": "V-SME AI Healthcare Backend",
            "version": "1.0.0",
            "status": "operational",
            "endpoints": [
                "/analyze/era - ERA analysis with NCCI/MUE validation",
                "/code-facts/{code} - Medical code facts and descriptors", 
                "/ingest/payer - Payer directory management",
                "/ingest/mue-csv - MUE rules ingestion",
                "/ingest/ncci-csv - NCCI rules ingestion",
                "/ingest/policy - Policy document ingestion"
            ]
        }
    
    @app.get("/health")
    async def health_check():
        return {"status": "healthy", "service": "v-sme-ai-backend"}
    
    return app
