# Postfiatd AMM deletion safety assessment

Pinned upstream: postfiatorg/postfiatd `0085a1ff885d6a446369cf73a4430f75af22be55`. All file:line citations are at this commit, verified in a local checkout of the pinned commit.

Labels: [source-derived] = read directly from pinned source; [modelled] = deterministic harness model of that source, not a live node run; [unsupported] = not established by this pack.

## Source inventory [source-derived]
- `include/xrpl/protocol/Protocol.h#L289` maxDeletableAMMTrustLines=512.
- `src/xrpld/app/tx/detail/AMMDelete.cpp#L31-L42` checkExtraFeatures requires ammEnabled; preflight always tesSUCCESS.
- `AMMDelete.cpp#L45-L59` preclaim: missing AMM terNO_AMM; non-zero LP balance tecAMM_NOT_EMPTY; no owner/creator check — anyone may delete an empty pool.
- `AMMDelete.cpp#L62-L73` doApply via Sandbox; sandbox applied on tesSUCCESS or tecINCOMPLETE (partial cleanup persists).
- `src/xrpld/app/misc/detail/AMMUtils.cpp#L237-L281` deleteAMMTrustLines via cleanupOnAccountDelete capped at maxTrustlinesToDelete; skips ltAMM, non-trustline or non-zero-balance line tecINTERNAL.
- `AMMUtils.cpp#L283-L340` deleteAMMAccount: missing AMM object/account tecINTERNAL; trustline cleanup first; owner-dir link removal; erases AMM object and pseudo-account root.
- `src/xrpld/app/tx/detail/InvariantCheck.cpp#L2214-L2216` delete may return tecINCOMPLETE if there are too many entries.

## Harness cases [modelled]
Deterministic model in `harness/ammdelete.py`, unedited output in `evidence/harness.log`, fresh-clone transcript in `evidence/transcript.txt`. Cases cover empty/non-empty gate, trustline cleanup cap arithmetic (512/513/2000 lines, rounds needed), internal-error paths, and manifest guards (full SHA-256 digests printed).

Key modelled numbers: 512 lines delete in one pass tesSUCCESS; 513 returns tecINCOMPLETE with 512 deleted, 1 remaining, sandbox applied; 2000 lines need 4 rounds.

## Findings
1. **HIGH** [modelled] Empty pools are permissionlessly deletable and deletion can be partial: tecINCOMPLETE persists progress, so repeated calls are needed for pools with >512 trustlines. Remediation: cleanup bots loop until tesSUCCESS; indexers handle intermediate states.
2. **MEDIUM** [source-derived] Dust LP balance blocks deletion indefinitely (tecAMM_NOT_EMPTY) until last LP withdraws/burns. Remediation: pool retirement requires coordinating final LP exit.
3. **MEDIUM** [source-derived] Non-zero-balance or non-trustline entries in the AMM owner directory abort with tecINTERNAL rather than a claimable error. Remediation: none in-protocol; such states indicate corruption/other features.
4. **LOW** [source-derived] Missing pool terNO_AMM fails closed. Remediation: none.
5. **INFO** [unsupported] Live ammEnabled activation, cleanupOnAccountDelete paging internals, and reserve refunds are not measured here.

## Claim-to-evidence index
- Amendments: [source-derived] AMMDelete.cpp#L31-L35; case empty-pool-deletable.
- Preclaim gate: [source-derived] AMMDelete.cpp#L45-L59; cases no-amm, non-empty-blocked, dust-lp-blocked, anyone-can-delete-empty.
- Cleanup cap / resource exhaustion: [source-derived] AMMUtils.cpp#L237-L281, Protocol.h#L289; cases delete-512-lines, delete-513-incomplete, resource-exhaustion-2000-lines, rounds-2000, max-deletable-value.
- Partial-apply semantics: [source-derived] AMMDelete.cpp#L62-L73, InvariantCheck.cpp#L2214-L2216; case delete-513-incomplete.
- Account-deletion interaction: [source-derived] AMMUtils.cpp#L283-L340; cases account-deletion-empty-pool, delete-two-lines, delete-missing-object, delete-nonzero-balance-internal.
- Manifest guards: [modelled] cases shrunk-manifest, manifest-tamper, full digests in evidence/harness.log. Live CI tamper-abort: the `tamper-abort` job in `.github/workflows/ci.yml` tampers report.md, expects `sha256sum -c evidence/SHA256SUMS` to fail with output "ABORT before regeneration: manifest verification failed as expected", then restores and re-verifies; the `verify` job step "Verify committed manifest before regeneration" gates harness/regeneration the same way.

## Reproduction
`git clone <repo> && cd <repo> && sha256sum -c evidence/SHA256SUMS && bash run_all.sh; echo exit=$?` — see `evidence/transcript.txt`. CI verifies the committed manifest before regeneration and runs a live tamper-abort job. Exit 0, `harness=PASS`.
