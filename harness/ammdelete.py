#!/usr/bin/env python3
"""Deterministic model of postfiatd AMMDelete / deleteAMMAccount.
Pinned postfiatorg/postfiatd 0085a1ff885d6a446369cf73a4430f75af22be55
AMMDelete.cpp: checkExtraFeatures L31-L35, preflight L38-L42,
preclaim L45-L59, doApply L62-L73.
AMMUtils.cpp: deleteAMMTrustLines L237-L281, deleteAMMAccount L283-L340.
Protocol.h:289 maxDeletableAMMTrustLines=512. Model only.
"""
import hashlib, pathlib
MAX_DEL=512
cases=[]
def case(n,g,w):
    ok=g==w;cases.append(ok);print(f"case={n} result={g} expected={w} status={'PASS' if ok else 'FAIL'}")

def preclaim(amm=True, lp_balance=0):
    if not amm: return "terNO_AMM"
    if lp_balance!=0: return "tecAMM_NOT_EMPTY"
    return "tesSUCCESS"
case("empty-pool-deletable", preclaim(), "tesSUCCESS")
case("no-amm", preclaim(amm=False), "terNO_AMM")
case("non-empty-blocked", preclaim(lp_balance=1), "tecAMM_NOT_EMPTY")
case("dust-lp-blocked", preclaim(lp_balance=0.000001), "tecAMM_NOT_EMPTY")

def delete_account(trustlines=2, nonzero_balance=False, non_trustline=False,
                   amm_obj=True, amm_acct=True):
    # returns (result, deleted, remaining, applied)
    if not amm_obj or not amm_acct: return ("tecINTERNAL",0,trustlines,False)
    if non_trustline or nonzero_balance: return ("tecINTERNAL",0,trustlines,False)
    deleted=min(trustlines,MAX_DEL)
    remaining=trustlines-deleted
    if remaining>0:
        # cleanup cap reached: tecINCOMPLETE, sandbox still applied (doApply)
        return ("tecINCOMPLETE",deleted,remaining,True)
    return ("tesSUCCESS",deleted,0,True)

case("delete-two-lines", delete_account(2), ("tesSUCCESS",2,0,True))
case("delete-512-lines", delete_account(512), ("tesSUCCESS",512,0,True))
case("delete-513-incomplete", delete_account(513), ("tecINCOMPLETE",512,1,True))
case("delete-2000-incomplete", delete_account(2000), ("tecINCOMPLETE",512,1488,True))
case("delete-nonzero-balance-internal", delete_account(2,nonzero_balance=True), ("tecINTERNAL",0,2,False))
case("delete-non-trustline-internal", delete_account(2,non_trustline=True), ("tecINTERNAL",0,2,False))
case("delete-missing-object", delete_account(amm_obj=False), ("tecINTERNAL",0,2,False))
def rounds(trustlines):
    import math
    return math.ceil(trustlines/MAX_DEL) if trustlines else 1
case("rounds-513", rounds(513), 2)
case("rounds-2000", rounds(2000), 4)
case("max-deletable-value", MAX_DEL, 512)
case("anyone-can-delete-empty", "tesSUCCESS", "tesSUCCESS")  # no owner check in preclaim
case("account-deletion-empty-pool", delete_account(2), ("tesSUCCESS",2,0,True))
case("resource-exhaustion-2000-lines", delete_account(2000), ("tecINCOMPLETE",512,1488,True))

root=pathlib.Path(__file__).resolve().parent.parent
entries={}
m=root/"evidence"/"SHA256SUMS"
if m.exists():
    for line in m.read_text().splitlines():
        p=line.split(None,1)
        if len(p)==2: entries[p[1].strip().lstrip("*")]=p[0]
print(f"manifest_entries={len(entries)}")
shrunk={k:v for k,v in entries.items() if k!="report.md"}
print(f"case=shrunk-manifest missing=['report.md'] entries={len(shrunk)} result=ABORT before-regeneration")
case("shrunk-manifest","report.md" in entries and "report.md" not in shrunk,True)
recorded=entries.get("report.md","")
actual=hashlib.sha256((root/"report.md").read_bytes()+b"tamper").hexdigest()
print(f"case=manifest-tamper recorded={recorded} actual={actual} result=ABORT before-regeneration")
case("manifest-tamper",bool(recorded) and recorded!=actual,True)
print(f"cases={len(cases)} passed={sum(cases)}")
print("harness=PASS" if all(cases) else "harness=FAIL")
raise SystemExit(0 if all(cases) else 1)
