/*
 * Price source summaries (external feeds and oracles are trusted and free).
 *
 * - `getPrice(asset)` on any oracle the verified code calls returns `sourcePriceG[oracle][asset]`, any value
 *   including 0, or reverts when `sourceRevertsG[oracle][asset]` is set. The value is fixed within one rule, so two
 *   reads in one call agree; a rule that needs the price to move between calls changes the ghost itself.
 * - `updateSnapshot()` reverts when `snapshotRevertsG[oracle]` is set, since the real call reverts on any oracle
 *   that is not a correlated one. `snapshotCallsG` counts its calls per oracle, so a rule can tell whether it ran.
 *   When it does not revert, every `sourcePriceG[oracle][*]` of that oracle takes a new value: the real
 *   CorrelatedTokenOracle.updateSnapshot rewrites `snapshotMaxExchangeRate`, which its `getPrice` reads.
 * - `underlying()` on a vToken returns `underlyingG[vToken]`, any address, or reverts when
 *   `underlyingRevertsG[vToken]` is set, since the real call is not wrapped in `try`.
 *
 * A summary always returns data that decodes. The real `getPrice` and `underlying()` calls revert on the return
 * decode when the target has no code, so a rule that states exactly when a call reverts requires every source
 * oracle and vToken it reaches to have code, as every deployed one does.
 */

methods {
    function _.getPrice(address asset) external => sourcePriceCVL(calledContract, asset) expect uint256;
    function _.updateSnapshot() external => updateSnapshotCVL(calledContract) expect void;
    function _.underlying() external => underlyingCVL(calledContract) expect address;
}

persistent ghost mapping(address => mapping(address => uint256)) sourcePriceG;
persistent ghost mapping(address => mapping(address => bool)) sourceRevertsG;
persistent ghost mapping(address => bool) snapshotRevertsG;
persistent ghost mapping(address => mathint) snapshotCallsG;
persistent ghost mapping(address => address) underlyingG;
persistent ghost mapping(address => bool) underlyingRevertsG;

function sourcePriceCVL(address oracle, address asset) returns uint256 {
    if (sourceRevertsG[oracle][asset]) {
        revert("source price failed");
    }
    return sourcePriceG[oracle][asset];
}

function updateSnapshotCVL(address oracle) {
    snapshotCallsG[oracle] = snapshotCallsG[oracle] + 1;
    if (snapshotRevertsG[oracle]) {
        revert("snapshot update failed");
    }
    havoc sourcePriceG assuming forall address o. forall address a.
        o != oracle => sourcePriceG@new[o][a] == sourcePriceG@old[o][a];
}

function underlyingCVL(address vToken) returns address {
    if (underlyingRevertsG[vToken]) {
        revert("underlying failed");
    }
    return underlyingG[vToken];
}

/// An oracle the verified code would call (enabled and set) has code
function sourceHasCode(address oracle, bool enabled) returns bool {
    return !enabled || oracle == 0 || nativeCodesize[oracle] > 0;
}
