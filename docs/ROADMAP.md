# Development roadmap

Use small branches, reviewed pull requests, and synthetic fixtures. Keep private captures, account exports, mappings, screenshots, logs and databases out of Git.

## Validated milestone: playable partial migration

- [x] Offline export and portable account format; explicit warehouse association.
- [x] Native account/character creation in an isolated SQLite copy; unallocated progression, native aging, weight limits and full initial vitals.
- [x] Catalog review, explicit per-record mapping approvals and evidence-scoped specialization proposals.
- [x] Native report v2 and read-only audit of saved item code, quantity, aging and native specialization mask; synthetic audit tests.
- [x] Visual distributor stack coverage with overlap deduplication, distinct counter/stack/unit totals and provenance; tooltip fingerprint matching.
- [x] Reference native plan: 137/154 accepted, 17 item blockers plus two warehouse metadata blockers; weight 475/489 and full vitals. Operator reported successful in-game migration.

The reference test does not independently establish an audit PASS, exact source rolls or a full relogin/persistence check. The previous weight hypothesis is not proven as the sole cause of walking.

## P1 — improve fidelity and reliability

- [ ] Confirm fresh apply audit and item-by-item persistence after relogin; add automated native integration tests for weight, both bag pages, full warehouse, rollback, aging and unallocated points.
- [ ] Resolve 17 item blockers: eight name discrepancies, six missing regular definitions, two partial/possible mirror records and one placement/weight blocker (Wyvern Armor). Review the catalog rather than silently substituting items.
- [ ] Improve deterministic bag/warehouse packing without bypassing native storage rules or spending points.
- [ ] Test the separately prepared experimental mapping: nine mask-inferred specialization corrections and three equipment aliases. Confirm additional source masks with direct evidence; do not equate legacy and destination masks.
- [ ] Preserve exact variants, mixing, rolls, counts, learned skills, quests and premium expiry where supported. Explicitly document any accepted loss.

## P2 — coverage and safety

- [ ] Recover more binary warehouse data (50 full records and one partial currently), resolve gold for the same snapshot, and recognize the following opaque fragment only with evidence.
- [ ] Distributor: visual list complete by operator confirmation, 17 stacks, counter 48/800, quantity sum 102; reconcile counter semantics and decode binary records. Only two catalog suggestions so far. Verify or implement a native pending-reward mechanism in Etervale with expiry and idempotency tests before importing rewards; do not substitute starter gifts.
- [ ] Test independent accounts and multiple characters, including explicit warehouse association.
- [ ] Strengthen universal schema validation, field coverage, and atomic/idempotent staging import. Keep the reader independent from the destination adapter and document version compatibility.

## P3 — usability

- [ ] Graphical backup review, mapping approval and plan/apply interface (no automated source login).
- [ ] Packaging, public synthetic CI fixtures, releases and changelog.

The current reference migration used the conservative private mapping; experimental candidates and remaining blockers are not treated as imported. Existing staging databases are never automatically modified by a new adapter version.
