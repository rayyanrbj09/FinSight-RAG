# FinSight RAG - Development Setup

## Overview

FinSight RAG currently provides FastAPI authentication, authenticated transcript upload, PDF/TXT parsing, chunking, and uploader-scoped corpus access. Cross-quarter retrieval, embeddings, generated analysis, and AWS deployment are planned capabilities, not currently implemented features. See [PROJECT_STATUS.md](./PROJECT_STATUS.md) for the verified implementation status.

The architecture, API, and module lists later in this guide include parts of the original target design. They should not be read as a list of working endpoints or modules.

---

## 🏗️ Architecture

```
Implemented:
Authenticated upload -> PDF/TXT parsing -> chunking -> SQL records

Planned:
Question -> company/quarter filters -> vector retrieval
         -> cross-quarter analysis with evidence citations
```

---

## 📁 Project Structure

```
app/
├── core/
│   ├── config.py          # Configuration management
│   ├── schemas.py         # Request/response Pydantic models
│   └── __init__.py
├── db/
│   ├── database.py        # PostgreSQL connection
│   ├── models.py          # SQLAlchemy ORM models
│   ├── crud.py            # Database operations
│   └── __init__.py
├── services/
│   ├── parser.py          # PDF parsing + chunking
│   ├── embedding.py       # AWS Bedrock embeddings + LLM
│   ├── vector_store.py    # FAISS wrapper
│   ├── rag_pipeline.py    # Retrieval + context grouping
│   ├── sentiment.py       # Sentiment analysis
│   ├── trend_analyzer.py  # Trend detection
│   └── __init__.py
├── routes/
│   ├── ingest.py          # POST /ingest
│   ├── query.py           # POST /query/analyze, /query/trends
│   ├── comapnies.py       # GET /companies, /companies/{company}/quarters
│   └── __init__.py
├── main.py                # FastAPI app
└── __init__.py

data/
├── transcripts/           # Input PDFs
└── indices/              # FAISS indices

scripts/
└── bulk_ingest.py        # Batch ingestion script

requirements.txt          # Dependencies
.env                      # Configuration (create from .env.example)
README.md                 # This file
```

---

## 🚀 Quick Start

### 1. Prerequisites

- Python 3.13.5 (the project virtual environment version)
- Docker Desktop with Docker Compose
- AWS account and Bedrock access only when working on the planned AWS integration

### 2. Setup

On Windows, create the environment if needed and install the pinned dependencies:

```powershell
py -3.13 -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 3. Local PostgreSQL with Docker

The development PostgreSQL service is defined in `docker-compose.yml`. It reads `POSTGRES_USER`, `POSTGRES_PASSWORD`, and `POSTGRES_DB` from the ignored local `.env` file and binds only to `127.0.0.1:5434`.

Add local values to `.env`; do not commit this file. Generate a URL-safe password locally, for example with `.\venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"`.

```dotenv
POSTGRES_USER=finsight_dev
POSTGRES_PASSWORD=<replace-with-generated-password>
POSTGRES_DB=finsight_dev
DATABASE_URL=postgresql://finsight_dev:<same-password>@127.0.0.1:5434/finsight_dev
```

Validate and start PostgreSQL:

```powershell
docker compose config --quiet
docker compose up -d postgres
docker compose ps
docker compose exec -T postgres sh -c 'pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
```

Stop the service with `docker compose down`; this keeps the named database volume. Do not use `docker compose down -v` unless you intentionally want to delete that local database.

The local service was verified running and accepting connections on 2026-11-28. Its application schema has been migrated; the SQLite data has **not** yet been transferred.

### Migration status and next steps

The migration chain now creates the pre-ownership schema and then applies uploader ownership. It was applied to the fresh local PostgreSQL database on 2026-11-28; `alembic check` reported no differences from the ORM models. No SQLite data has been imported yet.

Run migrations before starting the application:

```powershell
.\venv\Scripts\python.exe -m alembic upgrade head
.\venv\Scripts\python.exe -m alembic current
```

Application startup now checks that all required tables exist and the database is at the current Alembic head. It fails with instructions to apply migrations instead of creating tables with `create_all()`. `scripts/init_db.py` is retained as a one-off Alembic upgrade command.

The SQLite database at `earnings_analyzer.db` has no Alembic revision recorded and predates the ownership columns. It was backed up to `earnings_analyzer_20261128_142438.db.backup`; keep both files local and do not commit them. To transfer its data safely:

1. Confirm the PostgreSQL database is at the Alembic head.
2. Transfer SQLite rows in foreign-key order, preserving IDs and relationships.
3. Keep `owner_user_id` null for legacy transcripts and vector indices unless ownership is verified.
4. Reset PostgreSQL ID sequences after importing explicit IDs.
5. Compare source/target row counts and verify foreign keys, uniqueness, and uploader isolation.

`migrations/env.py` reads `DATABASE_URL` from application settings, so confirm that `.env` points to the intended database before running Alembic commands.

### 4. AWS Bedrock Setup

AWS/Bedrock setup is not required for local development. No RDS resources have been provisioned; production AWS work is deferred until a secure connection plan and least-privilege permissions are ready.

### 5. Run Application

```bash
# Start FastAPI server
.\venv\Scripts\python.exe -m uvicorn main:app --reload --host 127.0.0.1 --port 8000

# Server running at http://localhost:8000
# API docs at http://localhost:8000/docs
```

Do not start the application against the new PostgreSQL database until its Alembic schema has been created and startup behavior has been reviewed.

---

## 📡 API Endpoints

### Health Check
```bash
GET /health
```

### Ingest Transcript
```bash
POST /ingest
- Params: file (PDF), company (string), quarter (string, format: Q1-2024)
- Returns: IngestionResponse with transcript_id and chunk_count
```

### Query Analysis
```bash
POST /query/analyze
Body:
{
  "query": "How has revenue guidance changed?",
  "company": "TCS",
  "quarters": ["Q1-2024", "Q2-2024", "Q3-2024"],
  "top_k": 5
}
Returns: QueryResponse with retrieved chunks and LLM analysis
```

### Trend Analysis
```bash
POST /query/trends
Body:
{
  "company": "TCS",
  "quarters": ["Q1-2024", "Q2-2024"],
  "topic": "revenue growth"
}
Returns: TrendAnalysisResponse with sentiment trajectory and key shifts
```

### List Companies
```bash
GET /companies
Returns: List of CompanyResponse with available quarters
```

### Get Company Quarters
```bash
GET /companies/{company}/quarters
Returns: QuartersResponse with available quarters
```

---

## 🔄 Workflow

### 1. Ingestion

```python
# Via API
curl -F "file=@transcript.pdf" \
     -F "company=TCS" \
     -F "quarter=Q1-2024" \
     http://localhost:8000/ingest

# Or bulk script
python scripts/bulk_ingest.py \
    --directory ./data/transcripts \
    --company TCS \
    --quarter Q1-2024
```

**What happens:**
1. PDF extracted and parsed into chunks
2. Chunks segmented by speaker (CEO, CFO, etc.)
3. Embeddings generated (AWS Bedrock Titan)
4. Vectors stored in FAISS index
5. Metadata stored in PostgreSQL
6. Sentiment analysis performed

### 2. Querying

```python
# Via API
curl -X POST http://localhost:8000/query/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "query": "What are the main risks?",
    "company": "TCS",
    "quarters": ["Q1-2024", "Q2-2024"],
    "top_k": 5
  }'
```

**What happens:**
1. Query embedded using Bedrock
2. FAISS retrieves top-k relevant chunks
3. Context grouped by quarter
4. Claude LLM generates comparative analysis
5. Response includes retrieved chunks + analysis

### 3. Trend Analysis

```python
curl -X POST http://localhost:8000/query/trends \
  -H "Content-Type: application/json" \
  -d '{
    "company": "TCS",
    "quarters": ["Q1-2024", "Q2-2024", "Q3-2024"],
    "topic": "capital expenditure"
  }'
```

**What happens:**
1. Sentiment scores aggregated per quarter
2. Narrative shifts detected
3. Keywords extracted per quarter
4. Claude generates trend narrative
5. Response includes sentiment trajectory and key shifts

---

## 🔧 Configuration

### `core/config.py`

Settings are loaded from environment variables:

```python
# Database
DATABASE_URL              # PostgreSQL connection
SQLALCHEMY_ECHO          # Log SQL queries

# AWS
AWS_REGION              # Default: us-east-1
AWS_ACCESS_KEY_ID       # AWS credentials
AWS_SECRET_ACCESS_KEY   

# Bedrock Models
BEDROCK_EMBEDDING_MODEL # Default: amazon.titan-embed-text-v2:0
BEDROCK_LLM_MODEL       # Default: anthropic.claude-3-sonnet-20240229-v1:0

# Vector Store
VECTOR_DIMENSION        # Default: 1024 (Titan v2)
FAISS_INDEX_DIR         # Default: ./data/indices

# API
API_HOST                # Default: 0.0.0.0
API_PORT                # Default: 8000
```

---

## 🧪 Testing

Run tests using the project virtual environment:

```powershell
.\venv\Scripts\python.exe -m pytest tests -q
```
```

---

## 📊 Database Schema

### Companies
```sql
- id (PK)
- name (unique)
- created_at
```

### Transcripts
```sql
- id (PK)
- company_id (FK)
- company_name
- quarter
- year
- filename
- raw_text
- chunk_count
- created_at, updated_at
```

### Chunks
```sql
- id (PK)
- transcript_id (FK)
- company
- quarter
- speaker
- role (management, analyst, etc.)
- section (prepared, qa)
- text
- created_at
```

### Sentiments
```sql
- id (PK)
- chunk_id (FK, unique)
- score (-1.0 to 1.0)
- label (positive, negative, neutral)
- confidence
- created_at
```

### VectorIndices
```sql
- id (PK)
- company (unique)
- index_path
- chunk_count
- embedding_model
- created_at, updated_at
```

---

## 🔍 Key Modules

### Parser (`services/parser.py`)
- Extracts text from PDF
- Segments by speaker
- Detects sections (prepared vs Q&A)
- Chunks with configurable size/overlap
- Returns structured `ChunkCreate` objects

### Embeddings (`services/embedding.py`)
- `BedrockEmbeddingsClient`: AWS Bedrock Titan embeddings
- `LLMClient`: AWS Bedrock Claude for generation
- Handles batch operations efficiently

### Vector Store (`services/vector_store.py`)
- FAISS IndexFlatL2 (Euclidean distance)
- Per-company indices
- Persistent storage to disk
- Quarter-filtered search
- Metadata management

### RAG Pipeline (`services/rag_pipeline.py`)
- Retrieve context across quarters
- Group by quarter
- Generate LLM analysis
- Full query → response orchestration

### Sentiment (`services/sentiment.py`)
- Uses Claude for sentiment analysis
- Returns score, label, confidence
- Batch processing support
- Aggregation functions

### Trends (`services/trend_analyzer.py`)
- Quarter-to-quarter sentiment tracking
- Keyword extraction
- Narrative shift detection
- Comparative analysis generation

---

## 🐛 Troubleshooting

### PostgreSQL Connection Error
```
Error: could not connect to server: No such file or directory
```
**Solution:** Ensure PostgreSQL is running and DATABASE_URL is correct
```bash
docker compose exec postgres psql -U finsight_dev -d finsight_dev -c "SELECT 1"
```

### AWS Bedrock Access Denied
```
Error: User is not authorized to perform: bedrock:InvokeModel
```
**Solution:** Verify IAM permissions for Bedrock and credentials are configured
```bash
aws sts get-caller-identity
aws bedrock list-foundation-models --region us-east-1
```

### FAISS Index Errors
```
Error: Cannot create index of type IndexFlatL2 with dimension 768
```
**Solution:** Ensure VECTOR_DIMENSION in config matches embedding model output
- Titan v2: 1024 dimensions
- Update config if using different model

### Empty Query Results
```
No results retrieved for query
```
**Solution:** 
- Verify transcripts are ingested: `GET /companies`
- Check vector store has data: inspect `data/indices/` directory
- Ensure query text is substantive (min 5 chars)

---

## 📚 Dependencies

Key packages:
- **FastAPI** - Web framework
- **SQLAlchemy** - ORM
- **psycopg2** - PostgreSQL adapter
- **boto3** - AWS SDK (Bedrock)
- **faiss** - Vector search
- **pdfplumber** - PDF extraction
- **sentence-transformers** - Embeddings (local alternative)
- **langchain** - LLM orchestration

See `requirements.txt` for full list.

---

## 🚀 Performance Tips

1. **Batch Ingestion:** Use `scripts/bulk_ingest.py` for multiple files
2. **Chunk Size:** Tune `CHUNK_SIZE` based on GPU memory
3. **Vector Store:** FAISS uses CPU by default (IndexFlatL2)
   - For GPU support, use `index_cpu_to_gpu()`
4. **Embeddings:** Cache frequently used embeddings
5. **Database:** Add indexes on `(company, quarter)` for queries

---

## 🤝 Contributing

### Code Style
```bash
black app/
flake8 app/ --max-line-length=120
```

### Type Checking
```bash
mypy app/
```

---

## 📝 License

[Your license here]

---

## 🎯 Future Enhancements

- [ ] Topic modeling across quarters
- [ ] Speaker influence scoring
- [ ] Real-time ingestion pipeline
- [ ] Sentiment trend visualization
- [ ] Alerting for narrative shifts
- [ ] Multi-model ensemble (Claude + Llama)
- [ ] Caching layer (Redis)
- [ ] Advanced NLP (NER, relation extraction)
- [ ] Batch query optimization
- [ ] Web dashboard (Streamlit/React)

---

## 📞 Support

For issues or questions:
1. Check `Troubleshooting` section above
2. Review AWS Bedrock documentation
3. Check FastAPI docs at `/docs` endpoint
4. Verify configuration in `.env`

---

**Happy analyzing! 📊**
