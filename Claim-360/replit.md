# V-SME AI Healthcare Backend

## Overview

V-SME AI is a FastAPI-based healthcare backend system designed for medical coding compliance and Electronic Remittance Advice (ERA) analysis. The system validates medical codes against NCCI (National Correct Coding Initiative) and MUE (Medically Unlikely Edits) rules, processes 835 EDI files, and manages payer information and policy documents. Built as an MVP with in-memory data storage, it includes a clear migration path to PostgreSQL for production use.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Application Framework
- **FastAPI Backend**: RESTful API using FastAPI with automatic OpenAPI documentation
- **Uvicorn ASGI Server**: Production-ready async server for handling concurrent requests
- **Pydantic Models**: Type-safe data validation and serialization throughout the application
- **Modular Router Structure**: Organized endpoints across three main domains (ERA analysis, medical codes, data ingestion)

### Data Storage Strategy
- **MVP Implementation**: Thread-safe in-memory dictionaries with locking mechanisms for concurrent access
- **Production Migration Path**: Configured for PostgreSQL with connection pooling and pgvector extension for embeddings
- **Data Structures**: 
  - Payer directory with contact and filing information
  - MUE rules mapping codes to unit limits and adjudication indicators
  - NCCI procedure-to-procedure and E/M-to-procedure rule sets
  - Policy document chunks with metadata for RAG capabilities

### Business Logic Services
- **ERA Parser**: 835 EDI document parsing with segment-based extraction of claims and service lines
- **Rules Engine**: NCCI/MUE compliance validation with severity-based findings and actionable recommendations
- **AMA CPT Client**: Integration layer for official CPT code descriptors with fallback placeholder system

### API Architecture
- **Three Core Endpoints**:
  - `/analyze/era`: ERA analysis with compliance checking
  - `/code-facts/{code}`: Medical code information retrieval
  - `/ingest/*`: Data ingestion for payers, rules, and policies
- **Request/Response Models**: Structured Pydantic models for type safety and validation
- **Error Handling**: HTTP exception handling with detailed error messages

### Configuration Management
- **Environment-Based Settings**: Pydantic Settings with .env file support
- **Development/Production Toggles**: Configurable CORS, rate limiting, and debug modes
- **External Service Configuration**: AMA API keys, database URLs, and Redis caching setup

## External Dependencies

### Medical Coding Standards
- **AMA CPT Developer API**: Official CPT code descriptors and metadata retrieval
- **NCCI Rule Sets**: National Correct Coding Initiative procedure-to-procedure edits
- **MUE Data**: CMS Medically Unlikely Edits unit limits and adjudication indicators

### Infrastructure Services
- **PostgreSQL Database**: Primary data storage (production configuration ready)
- **Redis Cache**: Caching layer for frequently accessed code information
- **pgvector Extension**: Vector database capabilities for policy document embeddings

### Development and Deployment
- **Uvicorn**: ASGI server for FastAPI application hosting
- **httpx**: Async HTTP client for external API integrations
- **Python Threading**: Concurrent access control for in-memory data stores

### File Processing
- **CSV Ingestion**: Support for MUE and NCCI rule imports
- **EDI Parsing**: 835 Electronic Remittance Advice document processing
- **PDF/Text Processing**: Policy document ingestion capabilities