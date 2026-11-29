# Priston Account Reader

Offline tools for preserving your own Priston Reloaded characters and recreating them on an authorized local [Etervale](https://github.com/GabrielAsafe/Etervale) server. The portable `priston.universal/1` backup is independent of Etervale; the C# adapter is optional.

The reader processes authorized, previously saved gameplay captures offline. It does not connect to the official server, collect original passwords, automate login, or bypass anti-cheat. Only use data you are authorized to preserve.

**Status: playable partial migration validated on Fedora.** The latest reference plan accepted 137 of 154 source item records (89 character, 48 warehouse), with 17 item blockers and two warehouse metadata blockers. The native engine reported weight 475/489, full vitals, level 122, internal tier 4 (display tier 5), 605 unallocated attribute points, 57 skill points, 32 elite skill points and 8,000,000 gold. The operator subsequently reported a successful in-game migration. This is not proof of exact original item rolls, complete warehouse recovery, or persistence of every item after relogin. The distributor is preserved as visual evidence only.

## 1. Requirements and setup

- Python 3.10+ (standard library only), Git, and Wireshark for authorized offline gameplay captures.
- For migration: a local Etervale checkout, .NET 10 SDK, installed game assets, and an initialized SQLite world/item catalog as described in Etervale's README. PostgreSQL is not supported by this adapter.
- Bash on Linux (tested on Fedora). The paths below use `$HOME/Transferências` as an example; adapt them to your installation.

```bash
cd "$HOME/Transferências"
git clone https://github.com/GabrielAsafe/priston-account-reader.git
cd priston-account-reader

READER="$PWD"
ETERVALE="$HOME/Transferências/Etervale-git"
SOURCE_DB="$ETERVALE/data/pristontale.db"
ACCOUNT='migration_test'

umask 077
mkdir -p private work
chmod 700 private work
python3 -m unittest discover -s tests -v
```

If Etervale is not installed yet, clone it separately and follow its own setup instructions, including asset installation and world import. Do not use an empty item catalog. The reader does not need the Etervale checkout to export a backup.

**Privacy:** Keep PCAPs, screenshots, evidence manifests, personal mappings, exported JSON, logs, passwords, and databases in `private/`, `work/`, or outside the repository. Never commit them. The repository is public; no redistribution license has been selected. Do not force-add ignored files. The source database is not edited by the staging wrapper. Never use an official or production database as a migration target.

## 2. Capture and export your data offline

Use only authorized gameplay captures of your own account. Preserve world-entry, inventory, status, skill and quest observations, and a separate warehouse observation if available. Do not capture authentication; original credentials are unnecessary. Use the client IPv4 address **recorded in the capture**, not its current address.

Save the captures in `private/`. Each output path must be new; the tools do not silently overwrite previous exports.

```bash
CLIENT_IP='192.0.2.10' # Replace with the actual client IPv4 in the capture.
python3 priston.py backup private/game.pcapng \
  --client "$CLIENT_IP" --out work/backup
python3 priston.py mostrar work/backup/account.json
python3 priston.py armazem private/warehouse.pcapng \
  --client "$CLIENT_IP" --out work/warehouse
```

The optional `--name` filter selects a recognized character name, not an account ID. The observed RC 3.00 profile and port are capture-specific; other versions may be unsupported. Warehouse decoding can be partial and its gold can be unknown. JSON/CSV exports retain provenance and file hashes rather than inventing missing fields. Partial records remain non-importable even if some fields can be recovered.

## 3. Build a portable account backup

Select the exact character name in the exported account data:

```bash
CHAR='YourCharacter'
python3 priston.py universal work/backup/account.json \
  --character "$CHAR" --out private/universal.json
```

If you have confirmed that the warehouse belongs to the same account, use this command **instead**:

```bash
python3 priston.py universal work/backup/account.json \
  --character "$CHAR" --warehouse work/warehouse/warehouse.json \
  --observation 0 --out private/universal.json
```

Repeat `--character` for additional characters of the same confirmed account (up to six). The operator explicitly selects the warehouse observation; this is not binary proof of account ownership. Never merge conflicting snapshots blindly. The universal backup preserves source data, including unimportable items, attributes, skills, and quests.

### Reuse an existing backup

If you already have a `priston.universal/1` JSON, copy it to `private/universal.json` instead of recapturing. Previously prepared mappings belong in `private/mapping.json`. For the historical v11 workflow, the original filenames were `minha-conta-com-armazem.json` and `mapping-etervale-teste-sem-spec.json`. Those files are personal and are not included in Git. Historical validated character and warehouse exports can also be used with the universal command (`validation-v7/account.json` and `validation-v10/warehouse.json`). Do not transfer visual confirmations to a different capture without checking the match.

## 4. Install or update the Etervale adapter

Run from the **Reader** repository root:

```bash
python3 integrations/etervale/install.py "$ETERVALE"
dotnet build "$ETERVALE/tools/PristonTale.DevAccounts" -c Release -m:1 -warnaserror
```

The installer adds `import-universal` to DevAccounts and copies `UniversalImport.cs`. It is idempotent for the same version, recognizes supported previous adapter hashes, keeps original/hash-named backups, and refuses unexpected local modifications. Always rebuild after updating. Review `git -C "$ETERVALE" diff`; changes to that separate checkout should not be published without review.

## 5. Review the destination catalog and mappings

Read the SQLite catalog without modifying it:

```bash
python3 integrations/etervale/catalog_review.py \
  --db "$SOURCE_DB" --backup private/universal.json \
  --out private/catalogo-etervale.json
# Only if you do not already have a personal mapping:
cp -n integrations/etervale/mapping.translations.json private/mapping.json
```

The translation map contains 14 previously reviewed legacy-code mappings. Check them against your catalog version. Alternatively, start from the empty `mapping.example.json`. Overrides can use a legacy code or a specific record ID (record IDs take precedence). Supported fields are `key` (Etervale catalog key), optional `count`, `aging`, and `specClass` (destination class enum 1–11, or 0 to request no specialization). A fixed native template may still impose its own specialization.

Example (illustrative only):

```json
{
  "0x01042A00": {"key": "WM126"},
  "YourCharacter:17": {"key": "OS108", "specClass": 0}
}
```

The second entry explicitly accepts a loss of source specialization. Do not apply such overrides indiscriminately. The old experimental mapping requested no specialization for 34 sheltoms; later review recovered some of these specializations. Keep unrecognized items in the backup rather than replacing them with arbitrary alternatives.

### Optional: attach visual evidence and recover specializations

This step is useful when tooltips or distributor pages have been transcribed from authorized screenshots. It is not required for a fresh binary-only migration. See [Visual evidence](#9-visual-evidence-and-coverage) for the manifest formats. Keep photographs alongside their manifests in `private/visual-review/`. If you received the historical private evidence ZIP, extract it into `private/` so that `private/visual-review/distributor-manifest.json` and its referenced photographs exist.

```bash
python3 src/observations.py \
  --backup private/universal.json \
  --manifest private/visual-review/distributor-manifest.json \
  --out private/universal-reviewed.json

python3 src/tooltip_evidence.py \
  --backup private/universal-reviewed.json \
  --manifest private/visual-review/tooltip-manifest.json \
  --out private/spec-evidence.json

python3 integrations/etervale/review_pending.py \
  --db "$SOURCE_DB" --backup private/universal-reviewed.json \
  --mapping private/mapping.json --spec-evidence private/spec-evidence.json \
  --out private/recovery-review.json

python3 integrations/etervale/prepare_approvals.py \
  --review private/recovery-review.json --out private/approvals-direct.json
```

Inspect the proposed approvals, checking each source identity, class, and destination catalog key. After accepting them, write a new mapping:

```bash
python3 integrations/etervale/review_pending.py \
  --db "$SOURCE_DB" --backup private/universal-reviewed.json \
  --mapping private/mapping.json --approvals private/approvals-direct.json \
  --out private/mapping-direct.json
```

The review report is not an approval. Direct proposals require a unique observed specialization and a supported item identity. `--include-mask-candidates` on `prepare_approvals.py` also proposes experimental changes to previously explicit no-spec overrides; a shared legacy mask does not prove the class of another item. Generate experimental approvals in a separate file and inspect them independently. Conflicting masks, nonzero overrides, aliases, partial records, and possible mirrors require separate review.

To review a backup without screenshots, run `review_pending.py` with the original backup and mapping, omitting `--spec-evidence`. For an explicit manually reviewed item approval, an illustrative JSON row is:

```json
[{"id":"YourCharacter:17","source_code":"0x02350800","mask":4,
  "reason":"Reviewed tooltip and catalog identity","mapping":{"key":"OS108","specClass":3}}]
```

The values must match the real backup. `previous_mapping` can also be supplied to guard against stale approvals. Applying approvals preserves unrelated overrides and rejects mismatched identities, duplicate IDs, partial/mirror records, and missing regular catalog keys. The native plan remains mandatory.

## 6. Plan the migration

Choose the input files. For a binary-only backup:

```bash
BACKUP="$READER/private/universal.json"
MAPPING="$READER/private/mapping.json"
```

For the optional reviewed workflow above, use instead:

```bash
BACKUP="$READER/private/universal-reviewed.json"
MAPPING="$READER/private/mapping-direct.json"
```

If you already have the private `mapping-direct-v3.json` from the successful reference run, you can use it with the corresponding `universal-reviewed.json`. Neither file is tracked in Git.

Create a plan in a fresh SQLite copy. The example uses Bash arrays so the same options can be reused for apply:

```bash
PLAN_DB="$ETERVALE/data/migration-plan-v3.db"
PLAY_DB="$ETERVALE/data/migration-playable-v3.db"
OPTIONS=(--overflow-to-warehouse)
# Optional: only after reviewing the source evidence, add:
# OPTIONS+=(--accept-raw-counts --accept-aging-candidates)

set -o pipefail
python3 integrations/etervale/stage.py plan \
  --repo "$ETERVALE" --db "$SOURCE_DB" --stage "$PLAN_DB" \
  --backup "$BACKUP" --account "$ACCOUNT" --mapping "$MAPPING" \
  "${OPTIONS[@]}" | tee private/plan-v3.log
```

For the previously validated partial v3 workflow, both optional acceptance flags were used. They allow uncertain raw stack counts and candidate aging, respectively; they do not make these source values proven. Review them before enabling. For repeated attempts, choose new staging and log paths rather than deleting a working migration. The wrapper uses the SQLite backup API (including WAL state), opens the source read-only, and requires a new staging path. The plan does not create the account.

Inspect `blocked`, `decisions`, `Destination`, requested class and actual destination `JobSpecMask`, character weight and vitals, and warehouse totals. The importer uses native catalog/aging/weight/grid rules. It reserves space for the original warehouse before trying overflow, never spends attribute points, and leaves complete records blocked if they cannot fit. `--overflow-to-warehouse` is optional; it attempts to store complete records that would exceed bag space or weight. The native warehouse may reject items or placements even when its item count and weight are below their limits.

## 7. Apply the reviewed plan and audit the result

Stop the local test server before applying and auditing. A successful apply creates a **new** normal-player account in a fresh copy; it refuses existing account/character names. It uses the same reviewed backup, mapping and options as the plan.

```bash
python3 integrations/etervale/stage.py apply \
  --repo "$ETERVALE" --db "$SOURCE_DB" --stage "$PLAY_DB" \
  --backup "$BACKUP" --account "$ACCOUNT" --mapping "$MAPPING" \
  "${OPTIONS[@]}" --accept-recreated-stats | tee private/apply-v3.log
```

If the plan has blockers and you consciously accept a **partial** migration, add `--allow-partial` to the apply command. This was required for the successful reference migration. Unknown warehouse gold is staged as zero only with explicit partial acceptance. Omitted items stay in the original backup. Do not proceed merely to increase the completion percentage.

Choose a new password at the hidden prompts. The client supports 1–20 ASCII letters, digits, dots, underscores or hyphens for the account ID; the wrapper requires 8–20 such characters for the password. No old password is required. Native account hashing and repositories are used. Level/tier are restored through native progression, attribute and skill points remain unallocated, and initial vitals are full. Gear is recreated using native perfect rolls and aging; exact original rolls, mixing, learned skills, quests, attribute distribution, premium expiry and variants are not faithfully restored. No automatic equip is performed.

Wait for `Imported into staging database only; account has normal player permissions.` A failed apply may leave partial writes in the staging copy; discard that copy and use a new path. Never promote a staging database to production.

Audit before entering the game, since legitimate gameplay changes the baseline:

```bash
python3 integrations/etervale/verify_import.py \
  --db "$PLAY_DB" --account "$ACCOUNT" \
  --apply-log private/apply-v3.log --out private/audit-v3.json
```

The read-only audit requires a successful **apply** log, not a plan. It checks account permissions, roster, progression, money, saved vitals, reported weight limits, unique item IDs, and aggregate item code/count/aging/native specialization mask by destination, plus warehouse totals. Native report v2 includes `RequestedSpecClass` and `JobSpecMask`; v1 remains readable but specialization checking is disabled. The auditor does not recompute native stats or prove original rolls or source specializations. Investigate any `FAIL` before running the migrated account.

## 8. Start the migrated server and client

**Run these scripts from the Priston Account Reader repository, not from Etervale.** Both projects have scripts named `run-server.sh` and `run-client.sh`, but their arguments and database selection differ. Stop any previous local server first (Ctrl+C). Define the variables again in each terminal; shell variables are not shared between terminals.

Terminal 1 — local server:

```bash
cd "$HOME/Transferências/priston-account-reader"
ETERVALE="$HOME/Transferências/Etervale-git"
PLAY_DB="$ETERVALE/data/migration-playable-v3.db"
bash scripts/run-server.sh "$ETERVALE" "$PLAY_DB"
```

Use the exact database path from your successful apply. The Reader launcher compiles and runs Etervale with an absolute staging path and `--Database:Provider=Sqlite`. It refuses the original default database. Wait for `Etervale TLS listening on port 10009`.

Terminal 2 — local client:

```bash
cd "$HOME/Transferências/priston-account-reader"
ETERVALE="$HOME/Transferências/Etervale-git"
bash scripts/run-client.sh "$ETERVALE"
```

The launcher uses a separate `data/client-migration.json` in the Etervale checkout, with `tcp://localhost:10009`. Log in with the **new account ID** (for example `migration_test`), not the character name, and the password chosen during apply. Select the imported character and enter the world.

### In-game validation

- Check level, displayed tier, free attribute/skill/elite points, gold, HP/MP/stamina, both bag pages, and warehouse contents.
- Check aging, specializations, and the ability to run. The native game forces walking when overweight; compare current/max weight and stamina if it happens. The new importer prevents overweight imports; older staging databases are not repaired automatically.
- Before allocating points, equipping items or moving inventory, compare against the import report. Then allocate attributes and skills manually as desired.
- Exit and log back in to verify persistence. Record any differences and keep the apply/audit logs privately. A successful login alone does not prove every saved field is correct.

### Troubleshooting

`Usage: bash scripts/run-server.sh` when passing two arguments usually means you ran Etervale's launcher instead of the Reader launcher. Change to the Reader root and run the exact terminal commands above.

For login diagnostics, stop repeated attempts and verify the database and account:

```bash
python3 integrations/etervale/account.py check --db "$PLAY_DB" --account migration_test
sudo lsof -nP -iTCP:10009 -sTCP:LISTEN
sudo lsof -nP "$PLAY_DB"
```

The same server process should own the port and the intended database. If `login throttled` appears, wait for the normal throttle window (the consulted defaults were five failures per account in 300 seconds); do not disable security controls. To reset the new local staging password, stop the server/client, back up the staging database, then run:

```bash
python3 integrations/etervale/account.py reset \
  --db "$PLAY_DB" --source-db "$ETERVALE/data/pristontale.db" \
  --account migration_test
```

Only use this on your authorized local staging account. The reset does not change characters. For temporary login diagnostics, `python3 integrations/etervale/login_debug.py install "$ETERVALE"` adds logging of lengths/booleans only; rebuild, then `python3 integrations/etervale/login_debug.py restore "$ETERVALE"` and rebuild after the diagnosis. The restore refuses unexpected local edits. Older manually installed debug backups may require manual review/restoration. Never log passwords or hashes.

## 9. Visual evidence and coverage

```bash
python3 src/coverage.py private/warehouse.pcapng private/distributor.pcapng \
  --client "$CLIENT_IP" --out private/coverage.json
```

The coverage tool reports known fragments, framing errors and following-packet metadata without exporting opaque payloads or merging sessions. The warehouse parser preserves fully available fields of a partial record as `partial_stats_candidate`; absent fields remain absent. Re-export into a new directory to get the additional fields.

### Distributor stack manifests

The `priston.visual-pages/2` schema is distributor-only. Transcribe pages from one snapshot, preserve absolute zero-based stack indices, and compute hashes with `sha256sum`. Example (replace every placeholder with observed values and the actual photo hash):

```json
{
  "schema": "priston.visual-pages/2",
  "kind": "distributor",
  "snapshot": "session-01",
  "character": "YourCharacter",
  "total": 2,
  "capacity": 800,
  "expected_stacks": 1,
  "operator_confirmed_end": true,
  "pages": [{
    "photo": "page-01.jpg", "sha256": "ACTUAL_SHA256", "start_index": 0,
    "displayed_total": 2, "capacity": 800,
    "items": [{"name": "Observed item", "quantity": 2, "expires_in_days_at_capture": 34}]
  }]
}
```

Identical overlapping rows are merged, not added. The same name at another index is not automatically merged. The displayed counter, number of stacks and sum of quantities are independent; their semantics must not be guessed. A cropped counter may be `null` if at least one page shows the full counter. Only a confirmed end and all expected indices establish complete visual coverage, not binary recovery. If the number of rows is unknown, leave `expected_stacks` unset. Expiry is relative to the source observation, not a new duration at destination. For warehouse visual pages, use `priston.visual-pages/1` with `kind: warehouse`, known total/capacity and actual indices. The older v1 distributor format is supported for historical data but assumes the counter is the row count; use v2 for stacked lists.

### Tooltip fingerprints

`priston.tooltip-fingerprints/1` manifests contain an `observations` array with each photograph's relative `photo` path, `sha256`, `owner` (character name or `warehouse`), `name`, visible class `label`, and `fields` object with at least three decoded source fields. Field names must match `source.stats_candidate.fields` in the backup. Integer/list values are exact comparisons; `{"truncated_tenth": 2.1}` matches positive values displayed truncated to one decimal. Only a unique complete non-mirror record with a nonzero source mask yields per-record evidence. Hash checks verify files, not manual transcription accuracy. Ambiguous matches do not change the backup. `review_pending.py --spec-evidence` also accepts manually reviewed evidence rows with `id`, `code`, `mask`, `label`, and `reference`; verify their provenance.

### Known recovery limits

The reference warehouse capture contains 50 complete records and one partial record; subsequent opaque data remains undecoded. Gold is unknown for that binary snapshot. The later distributor visual observation contains 17 distinct stacks with a displayed counter of 48/800 and a transcribed quantity sum of 102. The operator confirmed the list was complete, but the counter semantics remain unresolved. The review report provides only two destination candidates for these 17 stacks. Distributor observations are kept separate from owned items; they are **not imported** into the native game. Faithful reward migration requires a verified native pending-reward mechanism, item equivalence and expiry rules. Do not claim rewards, restart timers, or substitute starter gifts/GM commands automatically.

## 10. Development and contributing

| Path | Purpose |
| --- | --- |
| `priston.py`, `src/` | Offline CLI, capture decoding, warehouse, universal format and visual evidence |
| `integrations/etervale/` | Optional native adapter, installer, staging, catalog review, approvals and audit |
| `scripts/` | Local server/client launchers |
| `tests/` | Synthetic unit tests and optional private historical regression tests |
| `docs/` | Technical notes and [roadmap](docs/ROADMAP.md) |

```bash
python3 -m unittest discover -s tests -v
git status --short
git diff --check
```

A clean checkout runs 95 test cases (58 pass, 37 explicitly skip absent private historical fixtures). With all historical fixtures installed locally, the latest regression run passed 95/95. To reproduce the historical regression, copy the private v11 `results/`, `evidence/`, `validation-v5/`, `validation-v6/`, `validation-v7/`, and `validation-v10/` directories locally. They are ignored by Git; never publish them. `python3 priston.py historico --help` documents the historical workflow and requires the explicit capture IPv4. CI uses synthetic/public tests; native C# integration must also be built and tested against the local Etervale checkout.

Use short-lived branches and pull requests, review only intended source changes, and add regression tests for each decoding or import change. For example:

```bash
git switch -c feat/my-change
# Edit and test the intended source files.
git add README.md # Replace with the actual reviewed paths.
git diff --cached --check
git diff --cached --stat
git commit -m "Describe the change"
git push -u origin feat/my-change
```

See [binary profiles](docs/FORMATOS.md), [Summit references](docs/REFERENCIAS.md), and [adapter notes](docs/ADAPTADOR.md) (historical notes may be in Portuguese). Summit and Reloaded protocols are not assumed identical. This README is the current migration procedure.
