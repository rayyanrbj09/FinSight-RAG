-- Corpus Visibilty Set to private to the uploader
-- VENV set 3.13.5 

Implemented uploader-private corpus access:

New uploads save the authenticated user’s ID on each transcript. Transcript reads, edits, deletes, chunks, sentiments, and vector-index metadata are scoped to that owner in models.py and crud.py.
Two users can each upload the same company and quarter; duplicates are prevented per user, not globally. Company names remain shared metadata.
Legacy transcripts and vector indexes are preserved but left unowned and inaccessible until ownership is verified. The Alembic migration is in migrations/versions/20261126_add_private_corpus_ownership.py.
I added cross-user and legacy-data tests in test_ingest_authorization.py and documented the migration in SETUP.md. I also added the missing pinned auth dependencies to requirements.txt.


Recommended implementation order - Migration 
Finalize and backup the local database.
Add an initial-schema migration.
Rebase ownership migration after it.
Decide and document existing-database adoption.
Remove or restrict startup create_all().
Add migration tests.
Apply migration locally.
Verify application tests and database constraints.
Update setup/status documentation.
Commit only after migration and test validation.
The next practical step is to implement an initial migration and chain it before the ownership migration.

