# FinSight RAG - Shared Project Guide and Status

**Status assessed:** 2026-11-28
**Purpose:** Shared source of truth for the project goal, current implementation, agreed roadmap, and decisions.

## How we maintain this document

This is a collaboration document, not authorization to change code, provision AWS resources, or create commits. We will update its status, roadmap, and decisions after discussing the change and agreeing on it together. Before making code changes, the guide will explain the goal, affected files, relevant concepts, trade-offs, and validation plan, then wait for approval.

Roadmap items are proposals until we agree to start them. Completed means implemented and verified, not merely described in another document.

## Product goal

FinSight RAG is intended to help users compare the financial narrative in a company's earnings-call transcripts across quarters. For example: “How did revenue guidance change from Q1 to Q3, and what reasons did management give?”

The target is **temporal retrieval-augmented generation (RAG)**:

1. Filter transcript passages by company and quarter.
2. Retrieve passages relevant to the question.
3. Organize evidence across the selected quarters.
4. Generate a comparison grounded in that evidence.
5. Return citations so the user can verify the answer.

## Current architecture

```text
Authenticated upload
  -> PDF/TXT text extraction
  -> text normalization and overlapping chunks
  -> SQL records for company, transcript, and chunks

Target, not yet implemented:
Question
  -> company/quarter filters
  -> embeddings and vector retrieval
  -> cross-quarter evidence grouping
  -> language-model analysis with citations
```

### Concepts in plain language

- **Chunk:** a manageable passage from a long transcript. Overlap helps avoid losing context at chunk boundaries.
- **Embedding:** a numerical representation of text used to find passages with similar meaning, even when they use different words.
- **Vector retrieval:** finding the most relevant chunks by comparing embeddings.
- **Temporal filter:** constraining retrieval to a company and selected fiscal quarters, so comparisons use the intended periods.
- **RAG:** retrieve source evidence first, then ask a language model to answer using that evidence rather than relying only on its general knowledge.
- **Migration:** a versioned database change that can be applied safely to existing data as the schema evolves.

## Implemented and verified

- FastAPI application startup and a health endpoint in `main.py`.
- Registration, login, and current-user profile routes in `routes/auth.py`.
- Password hashing and access/refresh JWT creation and access-token authentication in `core/security.py`.
- SQLAlchemy models for users, companies, transcripts, chunks, sentiments, and vector-index metadata in `db/models.py`.
- CRUD helpers for those records in `db/crud.py`.
- PDF and text extraction, normalization, heuristic speaker/section detection, and word-based chunking in `services/parser.py`.
- An authenticated `/ingest` route that validates basic upload metadata, rejects duplicate company/quarter/year transcripts, and saves the transcript and its chunks in one database transaction in `routes/ingest.py`.
- Uploader-private access for transcripts, chunks, sentiments, and vector-index metadata. Legacy data remains unowned unless ownership is verified.
- The project virtual environment uses Python 3.13.5. The current test suite passes: **8 passed** with `.\venv\Scripts\python.exe -m pytest tests -q`.
- Local PostgreSQL 18 is configured in Docker Compose, bound to `127.0.0.1:5434`. On 2026-11-28, Compose validation and `pg_isready` succeeded.
- An initial pre-ownership schema migration chained before the uploader-ownership migration. A fresh PostgreSQL database was upgraded to head, and `alembic check` found no differences from ORM metadata.
- Application startup now requires all application tables and the current Alembic head; schema creation is no longer performed by startup. `scripts/init_db.py` applies Alembic migrations.

## Not implemented or not yet verified

These features appear in planning documents or configuration but are not part of the working application at this assessment:

- AWS Bedrock embedding or language-model calls.
- Embedding generation and a functioning vector store/search path.
- Query, cross-quarter comparison, sentiment, or trend-analysis endpoints.
- S3 transcript storage or a background ingestion worker.
- A token refresh endpoint, despite refresh-token issuance.
- A verified SQLite-to-PostgreSQL data transfer. The local PostgreSQL service has not yet been migrated or loaded with the SQLite data.
- A containerized application image: the repository's `Dockerfile` is empty; Compose currently defines the database service only.
- Automated PostgreSQL-specific migration tests and broader retrieval-quality or production tests. The migration chain is covered with SQLite tests and has also been manually verified against local PostgreSQL.

The README, legacy architecture/API sections in the setup guide, and `BUILD_INDEX.py` describe a more complete system than the code currently implements. Treat code plus passing tests as evidence of completion, and mark documentation-only capabilities as planned.

## Local database migration baseline

- `earnings_analyzer.db` contains 3 users, 5 companies, 1 transcript, and 1 chunk. It has no `alembic_version` table and its transcript schema predates the ownership columns.
- SQLite integrity check passed. A local backup exists at `earnings_analyzer_20261128_142438.db.backup`; keep it local and do not commit it.
- The Docker PostgreSQL service accepts connections on `127.0.0.1:5434`. Its application schema is at Alembic head; the SQLite data has not yet been transferred.
- `.env` is ignored by Git and contains local configuration. Do not copy its credentials into tracked files.

## Important decisions

1. **Transcript visibility:** Agreed: each user's uploaded transcripts are private to that uploader. Legacy transcripts without a recorded owner remain inaccessible until ownership is explicitly verified and assigned.
2. **Database direction:** Local development uses PostgreSQL in Docker. PostgreSQL with `pgvector` remains the proposed production database; use S3 for original transcript objects if/when object storage is implemented, not as the relational database.
3. **AWS scope:** RDS provisioning is deferred. The proposed target is a private PostgreSQL RDS instance in `ap-southeast-2`, with a USD 20/month target budget. A secure application-to-database connection plan and least-privilege IAM policy are required before provisioning.
4. **Ingestion processing:** Decide when upload volume warrants SQS and a separate worker; it is not required for the first local retrieval milestone.

## Proposed production direction on AWS

Subject to agreement:

```text
Client -> API on ECS Fargate -> RDS PostgreSQL + pgvector
                    |         -> S3 for original transcripts
                    |         -> Bedrock for embeddings and grounded answers
                    -> Secrets Manager and CloudWatch

Later, if needed:
Upload -> S3/SQS -> ingestion worker -> parse/embed -> RDS + pgvector
```

- Use an ECS task IAM role and AWS's default credential chain rather than committing or deploying long-lived AWS access keys.
- Keep S3 private and enable encryption; keep secrets in Secrets Manager.
- Use CloudWatch for application logs and operational metrics.
- Add SQS/background workers when processing must outlive an HTTP request or handle meaningful volume.
- Return source citations with generated answers and test that citations belong to the requested company and quarters.

## Proposed 10-working-day roadmap

This is a planning baseline, not a commitment to finish a stage without review. Dependencies and estimates can change after each stage.

| Day | Proposed focus | Learning goal / completion evidence |
| --- | --- | --- |
 | 1 | Agree on corpus visibility; make the test command/environment reproducible; record baseline | Understand authorization scope and repeatable testing |
| 2 | Design and add database migrations and the agreed ownership model | Understand schema evolution, tenant boundaries, and migration rollback |
| 3 | Harden upload validation and parser behavior; add focused ingestion tests | Understand request validation, transaction boundaries, and failure cases |
| 4 | Agree AWS development setup; add private S3 storage and IAM-role configuration | Understand object storage, IAM least privilege, and secret handling |
| 5 | Add a Bedrock client boundary with mocked provider tests | Understand embeddings versus text generation and how to test cloud dependencies |
| 6 | Add the agreed vector store and company/quarter-filtered retrieval | Understand similarity search, metadata filters, and retrieval evaluation |
| 7 | Build the comparison response with evidence citations | Understand grounding, temporal grouping, and unsupported-answer handling |
| 8 | Add evaluation cases for retrieval, citations, and cross-quarter answers | Understand measurable quality checks rather than relying on demos |
| 9 | Decide whether ingestion needs SQS/worker processing; add only if justified | Understand asynchronous jobs, retries, and idempotency |
| 10 | Add production checks, application container, CI, and a reviewed AWS development deployment | Understand deployment configuration, observability, and release safety |

### Commit rhythm

Aim for **2–4 useful commits on a working day**, usually two or three when the work naturally separates into implementation, tests, or documentation. Do not split changes artificially to hit a count. Each commit should be small, understandable, and validated; we will agree on any commit or push action before it happens.

## Completion standard

A roadmap item is done only when:

- The behavior matches the agreed requirement.
- Relevant tests pass, including failure and authorization cases where applicable.
- Configuration and secrets are handled appropriately for the target environment.
- Directly related documentation is updated.
- The result and any remaining limitations have been reviewed together.

## Agreed progress

### Completed

- Reviewed the current FinSight project structure, implementation, docs, and test baseline.
- Recorded the initial architecture, known gaps, AWS direction, and proposed roadmap in this document.
- Implemented uploader-scoped transcript, chunk, sentiment, and vector-index access, with a migration that leaves legacy records unassigned.
- Backed up the local SQLite database and verified its integrity.
- Configured and started the local PostgreSQL Docker service; verified it accepts connections.
- Added the initial schema migration and linked the uploader-ownership revision after it.
- Removed startup `create_all()` and added a fail-fast check for the current Alembic head and required tables. Updated the one-off database initialization script to run migrations.
- Applied the migration chain to local PostgreSQL and verified schema parity with `alembic check`.
- Verified the current test suite: **8 passed**.

### Next steps

- Transfer the SQLite data while preserving IDs and relationships; leave legacy ownership null.
- Verify imported counts, foreign keys, uniqueness, authorization behavior, and migration rollback protections.
- Revisit AWS only after the local migration and secure private-network connectivity plan are verified.
