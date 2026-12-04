# Fix Concurrent SQLite Worker Deadlocks and Partial-Batch Corruption

The CLI ingestion worker in `worker.py` writes JSONL event batches into an SQLite database (`events.db` by default, or passed via `--db`).

Currently, the worker fails in three production scenarios:
1. **Concurrent Writer Lockups:** Running multiple `worker.py` processes concurrently triggers `sqlite3.OperationalError: database is locked` because the connection uses SQLite's default rollback journal and minimal lock wait. Configure SQLite `WAL` journal mode and a `busy_timeout` of at least `5000` ms on every connection.
2. **Partial-Batch Corruption:** `ingest_batch` commits after each individual line. If line 3 in a 5-line batch is invalid JSON or missing required keys (`id`, `payload`), lines 1 and 2 remain permanently committed. Wrap the entire batch in a single atomic transaction so any malformed line rolls back the entire batch cleanly.
3. **Swallowed Exit Codes:** On validation or database errors, `main()` prints the error and still returns `0`. Return a non-zero exit code (`1`) whenever ingestion fails while keeping `0` on success.

Do not change CLI flags (`--db`, `--input`). Keep all behavior backward-compatible for valid JSONL batches.
