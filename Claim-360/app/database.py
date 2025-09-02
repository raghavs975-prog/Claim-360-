"""
Database layer for healthcare data management
In-memory implementation for MVP with PostgreSQL migration path
"""
from typing import Dict, Tuple, List, Optional, Any
from threading import Lock
import logging

# Thread-safe locks for concurrent access
_payers_lock = Lock()
_mue_lock = Lock()
_ncci_lock = Lock()
_policy_lock = Lock()

# In-memory data stores (MVP implementation)
# These will be replaced with PostgreSQL tables in production

# Payer directory: payer_id -> payer_data
PAYERS: Dict[str, Dict[str, Any]] = {}

# MUE rules: code -> (mue_value, adjudication_indicator)  
MUE: Dict[str, Tuple[int, int]] = {}

# NCCI Procedure-to-Procedure rules: (code1, code2) -> modifier_allowed(0/1)
NCCI: Dict[Tuple[str, str], int] = {}

# NCCI E/M rules: (em_code, procedure_code) -> modifier_25_allowed(0/1)
NCCI_EM: Dict[Tuple[str, str], int] = {}

# Policy documents: List of policy chunks with metadata
POLICY_CHUNKS: List[Dict[str, Any]] = []

logger = logging.getLogger(__name__)

def init_database():
    """
    Initialize database connections and create tables if needed
    For MVP, this just initializes in-memory stores
    """
    logger.info("Initializing healthcare database (in-memory MVP)")
    
    # In production, this would:
    # 1. Create PostgreSQL connection pool
    # 2. Run database migrations
    # 3. Create tables if they don't exist
    # 4. Set up pgvector extension for embeddings
    
    # Load sample data if needed for development
    _load_sample_data()

def _load_sample_data():
    """Load minimal sample data for development/testing"""
    # Sample MUE data (from CMS)
    sample_mue = {
        "99213": (1, 3),  # Office visit, 1 unit max, AI=3
        "36415": (1, 3),  # Venipuncture, 1 unit max, AI=3
        "85025": (1, 3),  # CBC with differential, 1 unit max, AI=3
        "80053": (1, 3),  # Comprehensive metabolic panel, 1 unit max, AI=3
    }
    
    with _mue_lock:
        MUE.update(sample_mue)
    
    # Sample NCCI PTP data
    sample_ncci = {
        ("36415", "85025"): 1,  # Venipuncture with CBC - modifier allowed
        ("99213", "36415"): 1,  # Office visit with venipuncture - modifier allowed
    }
    
    with _ncci_lock:
        for key, value in sample_ncci.items():
            NCCI[key] = value
    
    # Sample NCCI E/M data
    sample_ncci_em = {
        ("99213", "12001"): 1,  # Office visit with simple repair - modifier 25 allowed
        ("99214", "10060"): 1,  # Office visit with I&D - modifier 25 allowed
    }
    
    with _ncci_lock:
        for key, value in sample_ncci_em.items():
            NCCI_EM[key] = value
    
    logger.info(f"Loaded sample data: {len(sample_mue)} MUE rules, {len(sample_ncci)} NCCI PTP rules, {len(sample_ncci_em)} NCCI E/M rules")

# Payer management functions
def add_payer(payer_id: str, payer_data: Dict[str, Any]):
    """Add or update payer information"""
    with _payers_lock:
        PAYERS[payer_id] = payer_data
    logger.info(f"Added/updated payer: {payer_id}")

def get_payer(payer_id: str) -> Optional[Dict[str, Any]]:
    """Retrieve payer information"""
    with _payers_lock:
        return PAYERS.get(payer_id)

def get_all_payers() -> Dict[str, Dict[str, Any]]:
    """Get all payers"""
    with _payers_lock:
        return PAYERS.copy()

def get_payers_count() -> int:
    """Get total number of payers"""
    with _payers_lock:
        return len(PAYERS)

# MUE management functions
def add_mue_rules(code: str, mue_value: int, adjudication_indicator: int):
    """Add or update MUE rule"""
    with _mue_lock:
        MUE[code] = (mue_value, adjudication_indicator)

def get_mue_data() -> Dict[str, Tuple[int, int]]:
    """Get all MUE rules (thread-safe copy)"""
    with _mue_lock:
        return MUE.copy()

def get_mue_rule(code: str) -> Optional[Tuple[int, int]]:
    """Get MUE rule for specific code"""
    with _mue_lock:
        return MUE.get(code)

def get_mue_count() -> int:
    """Get total number of MUE rules"""
    with _mue_lock:
        return len(MUE)

# NCCI management functions
def add_ncci_rules(rule_type: str, code1: str, code2: str, modifier_allowed: int):
    """
    Add NCCI rule
    
    Args:
        rule_type: 'ptp' for procedure-to-procedure or 'em' for E/M rules
        code1: Primary code
        code2: Secondary code
        modifier_allowed: 0 or 1
    """
    with _ncci_lock:
        if rule_type == 'ptp':
            # Add both directions for PTP pairs
            NCCI[(code1, code2)] = modifier_allowed
            NCCI[(code2, code1)] = modifier_allowed
        elif rule_type == 'em':
            NCCI_EM[(code1, code2)] = modifier_allowed

def get_ncci_data() -> Dict[Tuple[str, str], int]:
    """Get all NCCI PTP rules (thread-safe copy)"""
    with _ncci_lock:
        return NCCI.copy()

def get_ncci_em_data() -> Dict[Tuple[str, str], int]:
    """Get all NCCI E/M rules (thread-safe copy)"""
    with _ncci_lock:
        return NCCI_EM.copy()

def get_ncci_count() -> int:
    """Get total number of NCCI rules (PTP + E/M)"""
    with _ncci_lock:
        return len(NCCI) + len(NCCI_EM)

# Policy management functions
def add_policy_chunk(chunk_data: Dict[str, Any]):
    """Add policy document chunk"""
    with _policy_lock:
        POLICY_CHUNKS.append(chunk_data)

def get_policy_chunks() -> List[Dict[str, Any]]:
    """Get all policy chunks (thread-safe copy)"""
    with _policy_lock:
        return POLICY_CHUNKS.copy()

def search_policy_chunks(query: str, payer_id: Optional[str] = None, lob: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Search policy chunks (basic text matching for MVP)
    In production, this would use vector similarity search
    """
    with _policy_lock:
        results = []
        query_lower = query.lower()
        
        for chunk in POLICY_CHUNKS:
            # Filter by payer and LOB if specified
            if payer_id and chunk.get('payer_id') != payer_id:
                continue
            if lob and chunk.get('lob') != lob:
                continue
            
            # Basic text search (replace with vector search in production)
            if query_lower in chunk.get('text', '').lower():
                results.append(chunk)
        
        return results

def get_policy_chunks_count() -> int:
    """Get total number of policy chunks"""
    with _policy_lock:
        return len(POLICY_CHUNKS)

# Database migration functions (for future PostgreSQL implementation)
def create_tables():
    """
    Create database tables for production PostgreSQL deployment
    This would replace the in-memory stores
    """
    # SQL DDL for production tables:
    
    tables_sql = """
    -- Payers table
    CREATE TABLE IF NOT EXISTS payers (
        payer_id VARCHAR(50) PRIMARY KEY,
        name VARCHAR(255) NOT NULL,
        lob VARCHAR(100) NOT NULL,
        phone VARCHAR(20),
        fax VARCHAR(20),
        appeals_fax VARCHAR(20),
        mailing_address TEXT,
        appeals_address TEXT,
        portal_url VARCHAR(500),
        tfl_initial INTEGER,
        tfl_corrected INTEGER,
        tfl_appeal INTEGER,
        source_url VARCHAR(500),
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    
    -- MUE rules table
    CREATE TABLE IF NOT EXISTS mue_rules (
        code VARCHAR(10) PRIMARY KEY,
        mue_value INTEGER NOT NULL,
        adjudication_indicator INTEGER NOT NULL CHECK (adjudication_indicator IN (0,1,2,3)),
        effective_date DATE,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    
    -- NCCI PTP rules table
    CREATE TABLE IF NOT EXISTS ncci_ptp_rules (
        id SERIAL PRIMARY KEY,
        code1 VARCHAR(10) NOT NULL,
        code2 VARCHAR(10) NOT NULL,
        modifier_allowed INTEGER NOT NULL CHECK (modifier_allowed IN (0,1)),
        effective_date DATE,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(code1, code2)
    );
    
    -- NCCI E/M rules table
    CREATE TABLE IF NOT EXISTS ncci_em_rules (
        id SERIAL PRIMARY KEY,
        em_code VARCHAR(10) NOT NULL,
        procedure_code VARCHAR(10) NOT NULL,
        modifier_25_allowed INTEGER NOT NULL CHECK (modifier_25_allowed IN (0,1)),
        effective_date DATE,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(em_code, procedure_code)
    );
    
    -- Policy chunks table with vector support
    CREATE TABLE IF NOT EXISTS policy_chunks (
        id SERIAL PRIMARY KEY,
        payer_id VARCHAR(50) REFERENCES payers(payer_id),
        lob VARCHAR(100),
        text TEXT NOT NULL,
        citation VARCHAR(500),
        embedding vector(1536),  -- OpenAI embedding dimension
        word_count INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    
    -- Indexes for performance
    CREATE INDEX IF NOT EXISTS idx_mue_rules_code ON mue_rules(code);
    CREATE INDEX IF NOT EXISTS idx_ncci_ptp_code1 ON ncci_ptp_rules(code1);
    CREATE INDEX IF NOT EXISTS idx_ncci_ptp_code2 ON ncci_ptp_rules(code2);
    CREATE INDEX IF NOT EXISTS idx_ncci_em_em_code ON ncci_em_rules(em_code);
    CREATE INDEX IF NOT EXISTS idx_ncci_em_proc_code ON ncci_em_rules(procedure_code);
    CREATE INDEX IF NOT EXISTS idx_policy_payer ON policy_chunks(payer_id);
    CREATE INDEX IF NOT EXISTS idx_policy_lob ON policy_chunks(lob);
    
    -- Vector similarity index (requires pgvector extension)
    CREATE INDEX IF NOT EXISTS idx_policy_embedding ON policy_chunks USING ivfflat (embedding vector_cosine_ops);
    """
    
    # This would be executed during production deployment
    logger.info("Production table schemas ready for PostgreSQL migration")
    return tables_sql

def get_database_stats() -> Dict[str, Any]:
    """Get comprehensive database statistics"""
    return {
        "storage_type": "in-memory (MVP)",
        "payers": get_payers_count(),
        "mue_rules": get_mue_count(),
        "ncci_rules": get_ncci_count(),
        "policy_chunks": get_policy_chunks_count(),
        "migration_ready": True,
        "target_database": "PostgreSQL with pgvector"
    }
