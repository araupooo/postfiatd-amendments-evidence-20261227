# Amendment voting and AmendmentTable

Upstream: `postfiatorg/postfiatd` commit
`0085a1ff885d6a446369cf73a4430f75af22be55`, read-only. Line citations
below were taken with `grep -n` / line reads on that pinned tree and are
rechecked by `scripts/verify-upstream-pin.sh` (file SHA-256 digests plus
anchor lines). The Python harness in `harness/model.py` is a synthetic,
stdlib-only model of the state transitions described here; it does not
execute postfiatd and imports no upstream code.

## Interface and state

- `AmendmentTable` is the abstract interface
  (`src/xrpld/app/misc/AmendmentTable.h:38`): `find`, `veto`/`unVeto`,
  `enable`, `isEnabled`, `isSupported`, `hasUnsupportedEnabled`,
  `firstUnsupportedExpected`, `needValidatedLedger`,
  `doValidatedLedger`, `trustChanged`, `doVoting`
  (`AmendmentTable.h:122`), `doValidation` (`AmendmentTable.h:132`) and
  `getDesired` (`AmendmentTable.h:139`). The header adapter builds the
  `ttAMENDMENT` pseudo-transaction from each `doVoting` action, setting
  `sfAmendment`, `sfLedgerSequence = seq + 1`, and `sfFlags` only when
  the action value is non-zero (`AmendmentTable.h:148-187`).
- Per-amendment state (`AmendmentState`,
  `src/xrpld/app/misc/detail/AmendmentTable.cpp:288-311`) is a vote
  (`AmendmentVote::down` by default), a one-way `enabled` flag, a
  `supported` flag, and a name. `AmendmentVote` is
  `{obsolete=-1, up=0, down=1}` (`src/xrpld/app/rdb/Wallet.h:150`);
  the compile-time default is `VoteBehavior`
  `{Obsolete=-1, DefaultNo=0, DefaultYes}`
  (`include/xrpl/protocol/Feature.h:87`), mapped to up/down/obsolete in
  the constructor (`AmendmentTable.cpp:562-575`). Config sections
  `[amendments]` / `[veto_amendments]` and the wallet-db
  `FeatureVotes` table override defaults, except an obsolete vote can
  never be changed (`AmendmentTable.cpp:600-673`); config lines must be
  a 64-hex amendment ID plus a name (`parseSection`,
  `AmendmentTable.cpp:42-73`).

## Veto, un-veto, enable

- `veto` (`AmendmentTable.cpp:736`) only transitions up -> down and
  persists the vote; vetoing a down, obsolete, or unknown amendment
  returns false (an unknown ID is inserted with the default down vote).
- `unVeto` (`AmendmentTable.cpp:749`) only transitions an existing
  down -> up; unknown, up, and obsolete return false.
- `enable` (`AmendmentTable.cpp:762`) is one-way: a second enable
  returns false. Enabling an unsupported amendment sets
  `unsupportedEnabled_`; `isEnabled`/`isSupported`
  (`AmendmentTable.cpp:783-797`) are false for unknown IDs.

## Validation votes and desired set

`doValidation` (`AmendmentTable.cpp:813`) returns, sorted, every
supported amendment voted up that is not already enabled; these are the
IDs placed in a validation's `sfAmendments`. `getDesired`
(`AmendmentTable.cpp:840`) is `doValidation` with an empty enabled set
(the genesis desired set). Down-voted, obsolete, unsupported, and
already-enabled amendments are excluded.

## Majority threshold

`AmendmentSet::computeThreshold` (`AmendmentTable.cpp:326`) and
`passes` (`AmendmentTable.cpp:360`) implement two regimes keyed on
whether `fixAmendmentMajorityCalc` is enabled in the ledger rules:

- Pre-fix: threshold `max(1, trusted * 204 / 256)` (integer division;
  `preFixAmendmentMajorityCalcThreshold`,
  `include/xrpl/protocol/SystemParameters.h:83`), and
  `votes >= threshold` passes. At 35 trusted validations the threshold
  is 27; at 100 it is 79, i.e. legacy activation slightly below 80%.
- Post-fix: threshold `max(1, trusted * 67 / 100)`
  (`postFixAmendmentMajorityCalcThreshold`, `SystemParameters.h:85`),
  and `votes > threshold` strictly, except a single trusted validation
  keeps `>=`. At 35 trusted the threshold is 23, so 23 fails and 24
  passes; at 100, 67 fails and 68 passes.
- An amendment with no recorded votes never passes. Only validations
  from trusted validators count, and `trustedValidations` counts
  validators whose recorded vote has not expired (see below).

## Trusted-vote cache

`TrustedVotes` (`AmendmentTable.cpp:93-286`) keeps each trusted
validator's last `sfAmendments` up-vote list to avoid flapping near a
flag ledger. A new validation replaces the list (absent `sfAmendments`
clears it) and sets a 24h timeout from close time; untrusted
validations are ignored. Records expire strictly after the timeout
(`closeTime > timeout` clears votes and unseats the timeout), so a
validator silent for over 24h reverts to voting no on everything.
`trustChanged` preserves kept validators' records, drops removed ones,
and starts new validators with no votes and no timeout.

## doVoting actions

`doVoting` (`AmendmentTable.cpp:847`) records the parent validations,
tallies them, then for each known amendment not already enabled
compares validator majority (`vote->passes`) with ledger majority
(presence in `majorityAmendments`, id -> majority close time):

1. Validator majority, no ledger majority, local vote up ->
   `tfGotMajority` (`0x00010000`, `include/xrpl/protocol/TxFlags.h:128`;
   `AmendmentTable.cpp:908`).
2. No validator majority but ledger majority -> `tfLostMajority`
   (`0x00020000`, `TxFlags.h:129`; `AmendmentTable.cpp:914`),
   regardless of the local vote. This branch precedes the held-time
   branch, so losing validator majority at/after the enable time still
   emits lost-majority, not enable.
3. Ledger majority held for `majorityTime_` (default two weeks,
   `defaultAmendmentMajorityTime`, `SystemParameters.h:88`) with
   `majorityTime + majorityTime_ <= closeTime` and local vote up ->
   action `0`, the enable pseudo-transaction
   (`AmendmentTable.cpp:916-925`). Exactly at the boundary enables;
   one second short does not.
4. Otherwise no action: holding majority but waiting, no majority, or
   a down/obsolete local vote suppressing got-majority and enable.

Already-enabled amendments are skipped before any of these checks.

## Amendment ledger entry

Amendments live in the singleton `ltAMENDMENTS` ledger entry
(`keylet::amendments`, `src/libxrpl/protocol/Indexes.cpp:216-220`) with
`sfAmendments` (enabled IDs) and `sfMajorities` (array of
`{sfAmendment, sfCloseTime}`). `Change::applyAmendment`
(`src/xrpld/app/tx/detail/Change.cpp:286`) creates the entry if absent
and applies the pseudo-transaction flags:

- Already in `sfAmendments` -> `tefALREADY`, checked before flag
  validation, so even both-flags on an enabled amendment is
  `tefALREADY`, not `temINVALID_FLAG`.
- `tfGotMajority | tfLostMajority` together -> `temINVALID_FLAG`
  (`Change.cpp:312`).
- Got-majority when a majority entry already exists -> `tefALREADY`;
  otherwise appends `{amendment, parentCloseTime}` and warns if the
  amendment is unsupported (`Change.cpp:340-354`).
- Lost-majority with no recorded majority -> `tefALREADY`; otherwise
  the entry is removed. Other amendments' majority entries pass
  through unchanged in all branches.
- No flags -> enable: appends to `sfAmendments`, drops its majority
  entry, calls `AmendmentTable::enable`, and if unsupported logs an
  error and sets amendment-blocked on the server
  (`Change.cpp:355-372`).
- `sfMajorities` is made absent when the resulting list is empty,
  rather than stored as an empty array (`Change.cpp:375-377`).

Readers: `getEnabledAmendments` (`src/libxrpl/ledger/View.cpp:1000`)
and `getMajorityAmendments` (`View.cpp:1017`) return empty results for
a missing entry or absent field; majority close times become
`NetClock` time points. Ledger rules are built from `sfAmendments`
plus presets in `makeRulesGivenLedger`
(`src/libxrpl/ledger/ReadView.cpp:75-88`), which is how an enabled
amendment (including `fixAmendmentMajorityCalc`) changes rule checks.

## Validated-ledger bookkeeping

`needValidatedLedger` (`AmendmentTable.cpp:944`) is true only when
`(seq-1)/256` differs from `(lastUpdateSeq-1)/256`, i.e. when crossing
a 256-ledger (flag-ledger) boundary. `doValidatedLedger`
(`AmendmentTable.cpp:955`) enables every enabled amendment, records
the sequence, resets `firstUnsupportedExpected_`, then sets it to the
earliest majority time among unsupported, not-yet-enabled amendments
plus `majorityTime_`; supported or already-enabled majorities do not
contribute, and it resets to unset when no unsupported majority
remains.

## Harness results

`harness/model.py` (stdlib only, synthetic; does not execute
postfiatd) checks 58 cases: threshold arithmetic and strict/non-strict
passing in both regimes, veto/un-veto/enable transitions including
unknown and obsolete IDs, validation/desired sets, all `doVoting`
branches and precedence, the 256-boundary and unsupported-expectation
bookkeeping, trusted-vote caching/expiry/trust changes, every
`applyAmendment` result code and ledger-entry mutation, the entry
readers, and config-line parsing.

- Passed: 58/58, exit 0. Unedited output: `logs/harness.log`,
  `logs/harness.json`.
- Full digest (SHA-256 over the canonical result list):
  `2607ce6d396bda56d8befff90e3cae509a83646909e9b447314362b37797a481`.
- Reproduce: `python3 harness/model.py logs/harness.json` from this
  directory; stdout is byte-identical to `logs/harness.log`.
- Pin: `scripts/verify-upstream-pin.sh <upstream-dir>` verifies ten
  file digests and 25 anchor lines against the pinned commit.
- `MANIFEST.sha256` covers the seven other files in this directory;
  `clean-clone-transcript.txt` records the fresh-clone rerun.
