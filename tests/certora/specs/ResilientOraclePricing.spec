import "../helpers/AcmSummary.spec";
import "../helpers/SourceSummaries.spec";

/*
 * ResilientOracle price selection. The real BoundValidator is linked as `boundValidator`, so its reverts reach the
 * oracle exactly as on chain. The Prover starts each rule with arbitrary transient storage, so a rule that models a
 * single uncached call requires the asset's cached price to be 0, as it is at the start of every transaction.
 */

using BoundValidator as bv;

methods {
    function cachedPrice(address) external returns (uint256) envfree;
    function getOracle(address, ResilientOracle.OracleRole) external returns (address, bool) envfree;
    function paused() external returns (bool) envfree;
    function nativeMarket() external returns (address) envfree;
    function vai() external returns (address) envfree;
    function bv.validatePriceWithAnchorPrice(address, uint256, uint256) external returns (bool) envfree;
}

definition EXIT_REVERT() returns uint8 = 0;
definition EXIT_MAIN_PIVOT() returns uint8 = 1;
definition EXIT_FALLBACK_PIVOT() returns uint8 = 2;
definition EXIT_MAIN_FALLBACK() returns uint8 = 3;

/// Price a source reports to the oracle: 0 when it is off (disabled or unset) or its `getPrice` reverts
function sourceAnswer(address oracle, bool enabled, address asset) returns uint256 {
    if (!enabled || oracle == 0 || sourceRevertsG[oracle][asset]) {
        return 0;
    }
    return sourcePriceG[oracle][asset];
}

/// BoundValidator check as the oracle sees it: (reverted, accepted)
function boundCheck(address asset, uint256 reported, uint256 anchor) returns (bool, bool) {
    bool accepted = bv.validatePriceWithAnchorPrice@withrevert(asset, reported, anchor);
    bool reverted = lastReverted;
    return (reverted, accepted);
}

/// Outcome of the uncached path (ResilientOracle.sol:375 to :406), in the order the code runs it.
/// Returns (exit, price); exit EXIT_REVERT means the call reverts, from a BoundValidator revert or no valid price.
function expectedUncachedPrice(address asset) returns (uint8, uint256) {
    address pivot; bool pivotEnabled;
    pivot, pivotEnabled = getOracle(asset, ResilientOracle.OracleRole.PIVOT);
    address main; bool mainEnabled;
    main, mainEnabled = getOracle(asset, ResilientOracle.OracleRole.MAIN);
    address fb; bool fbEnabled;
    fb, fbEnabled = getOracle(asset, ResilientOracle.OracleRole.FALLBACK);

    bool pivotOn = pivotEnabled && pivot != 0;
    uint256 pivotPrice = sourceAnswer(pivot, pivotEnabled, asset);

    // Main against pivot. A disabled pivot accepts main as is; an enabled pivot that answered 0 or reverted rejects
    // it; otherwise the validator decides, and is called even when main answered 0.
    bool mainAnswered = mainEnabled && main != 0 && !sourceRevertsG[main][asset];
    uint256 mainPrice = sourceAnswer(main, mainEnabled, asset);
    bool mainRev; bool mainValid;
    if (mainAnswered && pivotOn && pivotPrice != 0) {
        mainRev, mainValid = boundCheck(asset, mainPrice, pivotPrice);
    } else {
        mainRev = false;
        mainValid = !pivotOn;
    }
    if (mainRev) {
        return (EXIT_REVERT(), 0);
    }
    if (mainPrice != 0 && mainValid) {
        return (EXIT_MAIN_PIVOT(), mainPrice);
    }

    // Fallback against pivot. A zero pivot price (pivot off, zero or reverting) rejects fallback; the validator is
    // called even when fallback answered 0.
    bool fbAnswered = fbEnabled && fb != 0 && !sourceRevertsG[fb][asset];
    uint256 fbPrice = sourceAnswer(fb, fbEnabled, asset);
    bool fbRev; bool fbValid;
    if (fbAnswered && pivotPrice != 0) {
        fbRev, fbValid = boundCheck(asset, fbPrice, pivotPrice);
    } else {
        fbRev = false;
        fbValid = false;
    }
    if (fbRev) {
        return (EXIT_REVERT(), 0);
    }
    if (fbPrice != 0 && fbValid) {
        return (EXIT_FALLBACK_PIVOT(), fbPrice);
    }

    // Main against fallback, only when both are nonzero
    bool mfRev; bool mfValid;
    if (mainPrice != 0 && fbPrice != 0) {
        mfRev, mfValid = boundCheck(asset, mainPrice, fbPrice);
    } else {
        mfRev = false;
        mfValid = false;
    }
    if (!mfRev && mfValid) {
        return (EXIT_MAIN_FALLBACK(), mainPrice);
    }
    return (EXIT_REVERT(), 0);
}

/// Asset `getUnderlyingPrice` and `updatePrice` resolve for a vToken, when `underlying()` does not revert
function assetOf(address vToken) returns address {
    if (vToken == nativeMarket()) {
        return 0xbBbBBBBbbBBBbbbBbbBbbbbBBbBbbbbBbBbbBBbB;
    }
    if (vToken == vai()) {
        return vai();
    }
    return underlyingG[vToken];
}

/// `_getUnderlyingAsset` reverts on a zero vToken and on a reverting `underlying()`, which is not caught
function assetLookupReverts(address vToken) returns bool {
    return vToken == 0 || (vToken != nativeMarket() && vToken != vai() && underlyingRevertsG[vToken]);
}

/// A vToken whose `underlying()` the oracle calls has code
function vTokenHasCode(address vToken) returns bool {
    return vToken == 0 || vToken == nativeMarket() || vToken == vai() || nativeCodesize[vToken] > 0;
}

/// The main, pivot and fallback oracles the oracle would call have code
function sourcesHaveCode(address asset) returns bool {
    address main; bool mainEnabled;
    main, mainEnabled = getOracle(asset, ResilientOracle.OracleRole.MAIN);
    address pivot; bool pivotEnabled;
    pivot, pivotEnabled = getOracle(asset, ResilientOracle.OracleRole.PIVOT);
    address fb; bool fbEnabled;
    fb, fbEnabled = getOracle(asset, ResilientOracle.OracleRole.FALLBACK);
    return sourceHasCode(main, mainEnabled) && sourceHasCode(pivot, pivotEnabled) && sourceHasCode(fb, fbEnabled);
}

/// Uncached `getPrice` follows the source selection: main if nonzero and the pivot is off or main is within bounds
/// of a nonzero pivot; else fallback if within bounds of a nonzero pivot; else main if within bounds of fallback;
/// else revert. It also reverts while paused and on a BoundValidator revert.
rule getPriceFollowsSourceSelection(env e, address asset) {
    // A source with no code makes the real price read revert on the return decode, which the summary cannot model;
    // deployed oracles have code
    require sourcesHaveCode(asset);
    // Transient storage is zero at the start of every transaction, so the first read takes the uncached path
    require cachedPrice(asset) == 0;
    uint8 exit; uint256 expected;
    exit, expected = expectedUncachedPrice(asset);
    bool paused0 = paused();
    uint256 price = getPrice@withrevert(e, asset);
    bool reverted = lastReverted;
    // A nonpayable function reverts on any value sent
    assert reverted <=> (e.msg.value != 0 || paused0 || exit == EXIT_REVERT());
    assert !reverted => price == expected;
}

rule getPriceFollowsSourceSelectionSatisfyMainPivot(env e, address asset) {
    // Transient storage is zero at the start of every transaction, so the first read takes the uncached path
    require cachedPrice(asset) == 0;
    uint8 exit; uint256 expected;
    exit, expected = expectedUncachedPrice(asset);
    getPrice@withrevert(e, asset);
    satisfy !lastReverted && exit == EXIT_MAIN_PIVOT();
}

rule getPriceFollowsSourceSelectionSatisfyFallbackPivot(env e, address asset) {
    // Transient storage is zero at the start of every transaction, so the first read takes the uncached path
    require cachedPrice(asset) == 0;
    uint8 exit; uint256 expected;
    exit, expected = expectedUncachedPrice(asset);
    getPrice@withrevert(e, asset);
    satisfy !lastReverted && exit == EXIT_FALLBACK_PIVOT();
}

rule getPriceFollowsSourceSelectionSatisfyMainFallback(env e, address asset) {
    // Transient storage is zero at the start of every transaction, so the first read takes the uncached path
    require cachedPrice(asset) == 0;
    uint8 exit; uint256 expected;
    exit, expected = expectedUncachedPrice(asset);
    getPrice@withrevert(e, asset);
    satisfy !lastReverted && exit == EXIT_MAIN_FALLBACK();
}

/// Same selection for `getUnderlyingPrice`, after resolving the vToken's asset
rule getUnderlyingPriceFollowsSourceSelection(env e, address vToken) {
    // A vToken or source with no code makes the real call revert on the return decode, which the summary cannot
    // model; deployed vTokens and oracles have code
    require vTokenHasCode(vToken) && sourcesHaveCode(assetOf(vToken));
    // Transient storage is zero at the start of every transaction, so the first read takes the uncached path
    require cachedPrice(assetOf(vToken)) == 0;
    bool lookupReverts = assetLookupReverts(vToken);
    address asset = assetOf(vToken);
    uint8 exit; uint256 expected;
    exit, expected = expectedUncachedPrice(asset);
    bool paused0 = paused();
    uint256 price = getUnderlyingPrice@withrevert(e, vToken);
    bool reverted = lastReverted;
    // A nonpayable function reverts on any value sent
    assert reverted <=> (e.msg.value != 0 || paused0 || lookupReverts || exit == EXIT_REVERT());
    assert !reverted => price == expected;
}

rule getUnderlyingPriceFollowsSourceSelectionSatisfy(env e, address vToken) {
    // Transient storage is zero at the start of every transaction, so the first read takes the uncached path
    require cachedPrice(assetOf(vToken)) == 0;
    getUnderlyingPrice@withrevert(e, vToken);
    satisfy !lastReverted && vToken != nativeMarket() && vToken != vai();
}

/// `getPrice` returns a nonzero price or reverts, and always reverts while paused, cached or not (ResilientOracle.sol:293, :365)
rule getPriceNonzeroAndRevertsWhenPaused(env e0, env e, address asset, bool warm) {
    if (warm) {
        // `@withrevert` keeps the updates whose snapshot reverts and is caught
        updateAssetPrice@withrevert(e0, asset);
    }
    uint256 price = getPrice@withrevert(e, asset);
    bool reverted = lastReverted;
    assert !reverted => price != 0;
    assert paused() => reverted;
}

rule getPriceNonzeroAndRevertsWhenPausedSatisfy(env e0, env e, address asset) {
    updateAssetPrice(e0, asset);
    getPrice@withrevert(e, asset);
    satisfy !lastReverted && cachedPrice(asset) != 0;
}

/// `getUnderlyingPrice` returns a nonzero price or reverts, and always reverts while paused, cached or not
/// (ResilientOracle.sol:279, :365)
rule getUnderlyingPriceNonzeroAndRevertsWhenPaused(env e0, env e, address vToken, bool warm) {
    if (warm) {
        // `@withrevert` keeps the updates whose snapshot reverts and is caught
        updatePrice@withrevert(e0, vToken);
    }
    uint256 price = getUnderlyingPrice@withrevert(e, vToken);
    bool reverted = lastReverted;
    assert !reverted => price != 0;
    assert paused() => reverted;
}

rule getUnderlyingPriceNonzeroAndRevertsWhenPausedSatisfy(env e0, env e, address vToken) {
    updatePrice(e0, vToken);
    getUnderlyingPrice@withrevert(e, vToken);
    satisfy !lastReverted && cachedPrice(assetOf(vToken)) != 0;
}

/// A nonzero pivot price with no BoundValidator config makes `getPrice` revert: either a validator call reverts, or
/// neither main nor fallback is ever validated (ResilientOracle.sol:440, :469, BoundValidator.sol:93)
rule missingBoundConfigWithNonzeroPivotReverts(env e, address asset) {
    address pivot; bool pivotEnabled;
    pivot, pivotEnabled = getOracle(asset, ResilientOracle.OracleRole.PIVOT);
    bool noConfig = bv.validateConfigs[asset].upperBoundRatio == 0;
    uint256 pivotPrice = sourceAnswer(pivot, pivotEnabled, asset);
    // Transient storage is zero at the start of every transaction, so the first read takes the uncached path
    require cachedPrice(asset) == 0;
    getPrice@withrevert(e, asset);
    assert noConfig && pivotPrice != 0 => lastReverted;
}

/// A read that succeeds for a configured asset reverts for one with a nonzero pivot, a nonzero main and no config
rule missingBoundConfigWithNonzeroPivotRevertsSatisfy(env e, address asset, address configured) {
    // Transient storage is zero at the start of every transaction, so both reads take the uncached path
    require cachedPrice(asset) == 0 && cachedPrice(configured) == 0;
    address pivot; bool pivotEnabled;
    pivot, pivotEnabled = getOracle(asset, ResilientOracle.OracleRole.PIVOT);
    address main; bool mainEnabled;
    main, mainEnabled = getOracle(asset, ResilientOracle.OracleRole.MAIN);
    getPrice(e, configured);
    getPrice@withrevert(e, asset);
    satisfy lastReverted && bv.validateConfigs[asset].upperBoundRatio == 0 &&
        sourceAnswer(pivot, pivotEnabled, asset) != 0 && sourceAnswer(main, mainEnabled, asset) != 0;
}

/// A reverting main source is caught: with a nonzero pivot and a fallback within its bounds, `getPrice` returns the
/// fallback price (ResilientOracle.sol:431, :442)
rule revertingMainSourceIsCaught(env e, address asset) {
    address pivot; bool pivotEnabled;
    pivot, pivotEnabled = getOracle(asset, ResilientOracle.OracleRole.PIVOT);
    address main; bool mainEnabled;
    main, mainEnabled = getOracle(asset, ResilientOracle.OracleRole.MAIN);
    address fb; bool fbEnabled;
    fb, fbEnabled = getOracle(asset, ResilientOracle.OracleRole.FALLBACK);
    uint256 pivotPrice = sourceAnswer(pivot, pivotEnabled, asset);
    uint256 fbPrice = sourceAnswer(fb, fbEnabled, asset);

    // Scenario under test: main is enabled and reverts, pivot and fallback answer nonzero
    require mainEnabled && main != 0 && sourceRevertsG[main][asset];
    require pivotPrice != 0 && fbPrice != 0;
    bool fbRev; bool fbInBounds;
    fbRev, fbInBounds = boundCheck(asset, fbPrice, pivotPrice);
    // Scenario under test: the validator accepts the fallback against the pivot
    require !fbRev && fbInBounds;
    // Scenario under test: an unpaused call that sends no value
    require !paused() && e.msg.value == 0;
    // Transient storage is zero at the start of every transaction, so the first read takes the uncached path
    require cachedPrice(asset) == 0;

    uint256 price = getPrice@withrevert(e, asset);
    assert !lastReverted && price == fbPrice;
}

rule revertingMainSourceIsCaughtSatisfy(env e, address asset) {
    // Transient storage is zero at the start of every transaction, so the first read takes the uncached path
    require cachedPrice(asset) == 0;
    address main; bool mainEnabled;
    main, mainEnabled = getOracle(asset, ResilientOracle.OracleRole.MAIN);
    getPrice@withrevert(e, asset);
    satisfy !lastReverted && mainEnabled && main != 0 && sourceRevertsG[main][asset];
}

/// A reverting `underlying()` is not caught: `getUnderlyingPrice` reverts (ResilientOracle.sol:490)
rule revertingUnderlyingIsNotCaught(env e, address vToken) {
    bool reverts = vToken != nativeMarket() && vToken != vai() && underlyingRevertsG[vToken];
    getUnderlyingPrice@withrevert(e, vToken);
    assert reverts => lastReverted;
}

/// A read that succeeds for one vToken reverts for another whose `underlying()` reverts
rule revertingUnderlyingIsNotCaughtSatisfy(env e, address vToken, address working) {
    getUnderlyingPrice(e, working);
    getUnderlyingPrice@withrevert(e, vToken);
    satisfy lastReverted && vToken != 0 && vToken != nativeMarket() && vToken != vai() && underlyingRevertsG[vToken];
}
