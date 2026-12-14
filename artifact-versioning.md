# Outer artifact versioning

This outer workspace repository versions the implementation and qualification artifacts that live outside the nested `src/onkorag` package repository. It is an explicit-allowlist repository: new files remain untracked unless the final allowlist block in `.gitignore` deliberately includes them.

## Included

- The four outer M0/M1 test modules under `tests/`.
- Authored scenario metadata and text/JSON receipts under `experiments/protein-tissue-bridge/`.
- Assay acquisition/validation code, factual metadata ledgers, qualification reports, acquisition contracts, and Q2 preflight artifacts under `experiments/protein-tissue-assays/zabransky-2015-erbb2-q0q1/`.

## Excluded

- Credentials, local configuration, environments, caches, patient data, and the nested `src/onkorag` repository.
- Article/supplement bytes and other files under `sources/`.
- Extracted article/supplement text and other files under `derived/`.
- Dense arrays, images, structures, and other binary payloads.
- `validation-receipt.json`, because it embeds retrieved article text. Its immutable SHA-256 and non-content totals are retained in `validation-summary.json` instead.

Ignoring a payload does not delete, modify, or invalidate it. Existing sealed artifacts remain in place with their original hashes. No open redistribution or derivative-model right is claimed by putting factual metadata or code in this repository.

## Maintenance

Run `git status --short` before staging. Add new artifacts only by updating the final `.gitignore` allowlist after checking provenance, rights, privacy, size, and embedded source content. Never use `git add .` as a substitute for that review. Commit package code separately inside `src/onkorag`.

The initial outer repository commit records the current artifact inventory; it does not start Q2/Q3, fit or train models, promote M1, or change scientific qualification.
