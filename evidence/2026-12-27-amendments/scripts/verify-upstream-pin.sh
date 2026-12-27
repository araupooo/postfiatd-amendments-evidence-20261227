#!/bin/sh
# Verify a read-only upstream checkout matches the pinned commit
# 0085a1ff885d6a446369cf73a4430f75af22be55 (postfiatorg/postfiatd)
# by file digest and by the exact anchor lines cited in REPORT.md.
# Usage: verify-upstream-pin.sh [upstream-dir]   (or UPSTREAM_DIR env)
# Reads text files only; never executes upstream code and never runs
# git inside the upstream tree.
set -eu
UP="${1:-${UPSTREAM_DIR:-}}"
if [ -z "$UP" ] || [ ! -d "$UP" ]; then
  echo "FAIL upstream dir not given or missing: '$UP'" >&2; exit 1
fi
fail=0
check_hash() {
  actual=$(sha256sum "$UP/$2" | awk '{print $1}')
  if [ "$actual" = "$1" ]; then echo "PASS sha256 $2 $actual"
  else echo "FAIL sha256 $2 expected $1 got $actual"; fail=1; fi
}
check_line() {
  text=$(sed -n "${2}p" "$UP/$1")
  case "$text" in
    *"$3"*) echo "PASS anchor $1:$2 $3" ;;
    *) echo "FAIL anchor $1:$2 expected containing '$3' got '$text'"; fail=1 ;;
  esac
}
check_hash d894f30165ac115c5e3f5855ca9901ca01c8869fcf173ea455e7af9c0cd76260 src/xrpld/app/misc/AmendmentTable.h
check_hash 17442288c19bbf1cf0da1a85e596e3add6218757ec91a22f353cd03e2edbaf33 src/xrpld/app/misc/detail/AmendmentTable.cpp
check_hash 0adcc813ae9cf1d915d77e45b5e2c7e8f780b44a2daea91ef3a06f87706a0150 src/xrpld/app/tx/detail/Change.cpp
check_hash 1ddb7af3e76708103ed5a43320fbeceeaa9b95ed06a436020790a12c55226fcc include/xrpl/protocol/SystemParameters.h
check_hash 71d6184a9804c5deb7a4aa39bbc682e4f23f16d3c7cdeede59ea3ea8d2c74196 include/xrpl/protocol/TxFlags.h
check_hash a2457d6e70129bf87e9b4fc27b96ba121302d3954609a9de7c496b22fe415b70 src/libxrpl/ledger/View.cpp
check_hash 5ff836957787718007ecb643ee08bd9b552aeaebd179853a79236293380bb17b src/libxrpl/ledger/ReadView.cpp
check_hash df70bf427cfe58c41794cc95c87713d9ed70bbf185339ae3e8ebf1f496eb92ea include/xrpl/protocol/Feature.h
check_hash 8e51fa879ef1bfedc043d45a196672c7463fe26a18b1ecf3674b915046022c78 src/xrpld/app/rdb/Wallet.h
check_hash d47d6908a488111b3fc0009ebfa5d11cec958526b76141b2866b9c35f3b4f8cf src/libxrpl/protocol/Indexes.cpp
check_line src/xrpld/app/misc/AmendmentTable.h 38 "class AmendmentTable"
check_line src/xrpld/app/misc/AmendmentTable.h 122 "doVoting("
check_line src/xrpld/app/misc/detail/AmendmentTable.cpp 326 "computeThreshold"
check_line src/xrpld/app/misc/detail/AmendmentTable.cpp 360 "passes(uint256"
check_line src/xrpld/app/misc/detail/AmendmentTable.cpp 736 "AmendmentTableImpl::veto"
check_line src/xrpld/app/misc/detail/AmendmentTable.cpp 762 "AmendmentTableImpl::enable"
check_line src/xrpld/app/misc/detail/AmendmentTable.cpp 813 "AmendmentTableImpl::doValidation"
check_line src/xrpld/app/misc/detail/AmendmentTable.cpp 847 "AmendmentTableImpl::doVoting"
check_line src/xrpld/app/misc/detail/AmendmentTable.cpp 908 "tfGotMajority"
check_line src/xrpld/app/misc/detail/AmendmentTable.cpp 914 "tfLostMajority"
check_line src/xrpld/app/misc/detail/AmendmentTable.cpp 944 "needValidatedLedger"
check_line src/xrpld/app/misc/detail/AmendmentTable.cpp 955 "doValidatedLedger"
check_line src/xrpld/app/tx/detail/Change.cpp 286 "Change::applyAmendment"
check_line src/xrpld/app/tx/detail/Change.cpp 312 "temINVALID_FLAG"
check_line include/xrpl/protocol/SystemParameters.h 83 "ratio<204, 256>"
check_line include/xrpl/protocol/SystemParameters.h 85 "ratio<67, 100>"
check_line include/xrpl/protocol/SystemParameters.h 88 "weeks{2}"
check_line include/xrpl/protocol/TxFlags.h 128 "tfGotMajority"
check_line include/xrpl/protocol/TxFlags.h 129 "tfLostMajority"
check_line src/libxrpl/ledger/View.cpp 1000 "getEnabledAmendments"
check_line src/libxrpl/ledger/View.cpp 1017 "getMajorityAmendments"
check_line src/libxrpl/ledger/ReadView.cpp 85 "sfAmendments"
check_line include/xrpl/protocol/Feature.h 87 "enum class VoteBehavior"
check_line src/xrpld/app/rdb/Wallet.h 150 "enum class AmendmentVote"
check_line src/libxrpl/protocol/Indexes.cpp 219 "ltAMENDMENTS"
if [ "$fail" -ne 0 ]; then echo "PIN VERIFICATION FAILED"; exit 1; fi
echo "PIN VERIFICATION PASSED commit 0085a1ff885d6a446369cf73a4430f75af22be55"
