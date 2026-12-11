# Initial domain TDD contracts

The initial suite is intentionally RED because production modules do not exist yet. It assumes these domain-facing interfaces:

```python
# app/domain/pricing.py
class PriceLevel(Enum): BRONZE, SILVER, GOLD
net_price_cents(list_price_cents: int, level: PriceLevel) -> int
format_ex_vat(cents: int) -> str  # e.g. "12.34 ex VAT"
stock_status(quantity: int) -> str

# app/domain/csv_import.py
parse_csv(csv_text: str) -> ImportPreview
resolve_duplicates(accepted_rows) -> DuplicateResolution
# ImportPreview.accepted_rows / rejected_rows; rejected rows have row_number/reason.
# DuplicateResolution.effective_rows is keyed by part_number; warnings have message.

# app/domain/snapshots.py
SnapshotCatalog(initial_parts: Mapping[str, Part])
# preview(parts), confirm(preview), rollback(), active_snapshot(),
# get_snapshot(id), snapshot_count(), active_snapshot_id, root_snapshot_id.
# Snapshots expose id, parent_id, parts; preview exposes status.
```

The tests cover pure/domain-observable contracts only. Flask routes, SQLite schema/transactions, authorization, CSRF, and browser projection tests belong to the use-case/integration agents. The snapshot contract must be backed by immutable retained snapshots, an active pointer, single-use confirmation, and parent rollback when production persistence is implemented.
