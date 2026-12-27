# Amendment voting / AmendmentTable

Technical notes and a synthetic model of amendment voting in
`postfiatorg/postfiatd` at commit
`0085a1ff885d6a446369cf73a4430f75af22be55`: feature enablement,
validator majority thresholds (pre/post `fixAmendmentMajorityCalc`),
veto/un-veto, trusted-vote caching, `doVoting` pseudo-transaction
actions, and the `ltAMENDMENTS` ledger entry
(`sfAmendments`/`sfMajorities`).

Contents: `evidence/2026-12-27-amendments/` holds `REPORT.md`,
`INDEX.md`, `harness/model.py` (stdlib only, 58 synthetic cases, does
not execute postfiatd), unedited `logs/`, `scripts/verify-upstream-pin.sh`,
`clean-clone-transcript.txt`, and `MANIFEST.sha256`. Harness result:
58/58 passed, digest `2607ce6d396bda56d8befff90e3cae509a83646909e9b447314362b37797a481`.
CI record: `ci-evidence.md`; workflows in `.github/workflows/`.

Run: `python3 evidence/2026-12-27-amendments/harness/model.py
evidence/2026-12-27-amendments/logs/harness.json`
