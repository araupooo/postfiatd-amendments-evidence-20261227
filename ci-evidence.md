# CI evidence

## Local record (2026-12-27)

- Harness: `python3 evidence/2026-12-27-amendments/harness/model.py
  evidence/2026-12-27-amendments/logs/harness.json` — passed 58/58,
  exit 0. Full digest (SHA-256):
  `2607ce6d396bda56d8befff90e3cae509a83646909e9b447314362b37797a481`.
  Unedited output: `evidence/2026-12-27-amendments/logs/harness.log`
  and `logs/harness.json`. The harness is a stdlib-only synthetic
  model; it does not execute postfiatd.
- Upstream pin: `scripts/verify-upstream-pin.sh` against the local
  read-only checkout of `postfiatorg/postfiatd`
  `0085a1ff885d6a446369cf73a4430f75af22be55` — all ten file digests
  and 25 anchor lines PASS, exit 0 (`PIN VERIFICATION PASSED`).
- Manifest: `sha256sum -c MANIFEST.sha256` in
  `evidence/2026-12-27-amendments` — all 7 files OK, exit 0, in the
  working tree and in fresh clean clones.
- Tamper: one byte appended to a copy of `REPORT.md`; `sha256sum -c
  MANIFEST.sha256` reported `REPORT.md: FAILED` and exited 1, as
  required.
- Clean clone: fresh clone reran the harness with exit 0 and output
  byte-identical to the recorded `logs/harness.json` and
  `logs/harness.log` (see `clean-clone-transcript.txt`); a second
  fresh clone after the transcript/manifest commit reproduced the
  same result and passed the manifest check.
- Workflow YAML parses cleanly locally; hosted execution is still
  pending (placeholder below).

## Hosted CI

Placeholder: hosted workflow runs (`.github/workflows/ci.yml`,
`.github/workflows/tamper-abort.yml`) have not been executed yet; no
hosted run URL or status is claimed here. The workflows rerun the
harness with byte-identical output and full-digest assertions, check
the manifest, verify tamper detection, fresh-fetch the pinned
upstream commit and verify its anchors, and rerun from a clean clone.
