## Concurrency Audit: SearchableMixin

Summary:
- The original `SearchableMixin` attached a single mutable `_changes` attribute directly to the SQLAlchemy session object in `before_commit` and read it in `after_commit`.
- When multiple transactions commit concurrently, this attribute could be overwritten by another commit before the first commit's `after_commit` handler completed, causing missing or stale index updates.

Root Cause:
- The session state is shared by the session object; writing a single mutable object attribute that represents the last commit's change set is not safe under concurrency. Even if the application uses scoped sessions, some frameworks or tests may share the session across threads, and event callbacks must not rely on a single shared field.

Fix Strategy:
- Track change sets per SQLAlchemy SessionTransaction object, not per session object. Use a `WeakKeyDictionary` keyed by the `SessionTransaction` instance to hold per-transaction change sets.
- Collect changes in `before_commit` and store them in the mapping keyed by the active `SessionTransaction`.
- Listen to `after_transaction_end(session, transaction)` to know when that transaction completes and then process the change sets for that transaction (indexing), removing entries from the mapping.
- Protect the mapping with a global lock (`_STRUCTURE_LOCK`) to ensure thread-safety when multiple threads access the mapping concurrently.
- Avoid relying on shared or ephemeral session attributes like `session._changes` that can be overwritten.

Compatibility Notes:
- This redesign maintains compatible behavior for models: models can keep inheriting from `SearchableMixin`.
- The same event registration that previously used `db.event.listen` is preserved by registering the `before_commit`, `after_commit` (no-op), and `after_transaction_end` event handlers on the Session class created by the Session factory.

Testing:
- Added multi-threaded tests `tests/test_concurrency.py` that simulate two threads updating the same post concurrently and assert that both updates are indexed.
- A runner script `run_tests.py` runs the tests and writes `raw_results.json` and `output.json` summarizing the results.

Caveats & Recommendations:
- Best practice is still to avoid sharing a Session instance across threads. Use scoped sessions or create independent sessions for each thread/request.
- This implementation handles transactions correctly even if nested or when using savepoints by only processing top-level transactions in `after_transaction_end`.
- The indexing operations are mocked by a thread-safe in-memory list; in production replace `add_to_index`/`remove_from_index` with calls to the real search index client, considering non-blocking or queued indexing if necessary.
