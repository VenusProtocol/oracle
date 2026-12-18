import "../helpers/AcmSummary.spec";
import "../helpers/SourceSummaries.spec";

/*
 * ResilientOracle transient price cache and the two permissionless updaters. The real BoundValidator is linked.
 * The Prover starts a rule with arbitrary transient storage. Rules that describe the first call of a transaction
 * require the cache slots they read to be zero; the other rules hold for any start value.
 * A caught revert inside a summary is kept only on a call made with @withrevert, so updater calls whose caught
 * snapshot or source reverts matter are made with @withrevert.
 * `_getPrice` never returns 0 (every exit returns the nonzero cache or a price checked to be nonzero, else reverts),
 * so the cache can only ever hold a nonzero price.
 */

methods {
    function cachedPrice(address) external returns (uint256) envfree;
    function configCachingEnabled(address) external returns (bool) envfree;
    function getOracle(address, ResilientOracle.OracleRole) external returns (address, bool) envfree;
    function paused() external returns (bool) envfree;
    function nativeMarket() external returns (address) envfree;
    function vai() external returns (address) envfree;
}

definition isUpdater(method f) returns bool =
    f.selector == sig:updateAssetPrice(address).selector || f.selector == sig:updatePrice(address).selector;

/// Asset `updatePrice` and `getUnderlyingPrice` resolve for a vToken, when `underlying()` does not revert
function assetOf(address vToken) returns address {
    if (vToken == nativeMarket()) {
        return 0xbBbBBBBbbBBBbbbBbbBbbbbBBbBbbbbBbBbbBBbB;
    }
    if (vToken == vai()) {
        return vai();
    }
    return underlyingG[vToken];
}

/// `updateSnapshot()` returns nothing, so solc checks the target has code before the `try` call, and that check is
/// not caught: an enabled main oracle with no code makes the updater revert
function snapshotTargetHasNoCode(address asset) returns bool {
    address main; bool mainEnabled;
    main, mainEnabled = getOracle(asset, ResilientOracle.OracleRole.MAIN);
    return mainEnabled && main != 0 && nativeCodesize[main] == 0;
}

/// `_getUnderlyingAsset` reverts on a zero vToken and on a reverting `underlying()`, which is not caught
function assetLookupReverts(address vToken) returns bool {
    return vToken == 0 || (vToken != nativeMarket() && vToken != vai() && underlyingRevertsG[vToken]);
}

/// A vToken whose `underlying()` the oracle calls has code
function vTokenHasCode(address vToken) returns bool {
    return vToken == 0 || vToken == nativeMarket() || vToken == vai() || nativeCodesize[vToken] > 0;
}

/// The pivot and fallback oracles the oracle would call have code
function pivotAndFallbackHaveCode(address asset) returns bool {
    address pivot; bool pivotEnabled;
    pivot, pivotEnabled = getOracle(asset, ResilientOracle.OracleRole.PIVOT);
    address fb; bool fbEnabled;
    fb, fbEnabled = getOracle(asset, ResilientOracle.OracleRole.FALLBACK);
    return sourceHasCode(pivot, pivotEnabled) && sourceHasCode(fb, fbEnabled);
}

/// The cache slot of an asset changes only through an updater, only from empty, only with caching on for that
/// asset, and only to a nonzero price. With caching off nothing is cached (ResilientOracle.sol:343, :353). `setTokenConfigFlat`
/// is filtered: it exists only in the harness and calls `setTokenConfig`, which is checked. The conf uses `loop_iter` 30,
/// see ResilientOracleTokenConfig.spec.
rule cacheWrittenOnlyByUpdaterWithCachingOn(env e0, env e, method f, calldataarg args, address a, address b, bool warm) filtered {
    f -> !f.isView && f.contract == currentContract
        && f.selector != sig:setTokenConfigFlat(address, address, address, address, bool, bool, bool, bool).selector
} {
    // Optionally fill some cache slot first, so overwrites of a warm slot are covered
    if (warm) {
        updateAssetPrice@withrevert(e0, b);
    }
    uint256 cache0 = cachedPrice(a);
    bool caching0 = configCachingEnabled(a);

    // `@withrevert` keeps the updater calls whose snapshot reverts and is caught (see the header)
    f@withrevert(e, args);

    uint256 cache1 = cachedPrice(a);
    assert cache1 != cache0 => isUpdater(f) && caching0 && cache0 == 0 && cache1 != 0;
}

/// The cache is filled from empty on a call whose snapshot reverts and is caught
rule cacheWrittenOnlyByUpdaterWithCachingOnSatisfy(env e, address a) {
    address main; bool mainEnabled;
    main, mainEnabled = getOracle(a, ResilientOracle.OracleRole.MAIN);
    uint256 cache0 = cachedPrice(a);
    updateAssetPrice@withrevert(e, a);
    satisfy !lastReverted && cache0 == 0 && cachedPrice(a) != 0 && mainEnabled && main != 0 && snapshotRevertsG[main];
}

/// With caching on, after `updateAssetPrice` later `getPrice` calls in the transaction return the cached price,
/// and revert only while paused or on sent value (ResilientOracle.sol:353, :369)
rule getPriceReturnsCachedAfterUpdateAssetPrice(env e0, env e, address asset) {
    require configCachingEnabled(asset); // the property is about assets with caching on
    updateAssetPrice@withrevert(e0, asset);
    // The property is about the calls after a successful update
    require !lastReverted;
    uint256 cached = cachedPrice(asset);
    uint256 price = getPrice@withrevert(e, asset);
    bool reverted = lastReverted;
    assert cached != 0;
    assert reverted <=> (paused() || e.msg.value != 0);
    assert !reverted => price == cached;
}

rule getPriceReturnsCachedAfterUpdateAssetPriceSatisfy(env e0, env e, address asset) {
    require configCachingEnabled(asset); // the property is about assets with caching on
    updateAssetPrice(e0, asset);
    getPrice@withrevert(e, asset);
    satisfy !lastReverted;
}

/// With caching on, after `updatePrice` later `getUnderlyingPrice` calls in the transaction return the cached price,
/// and revert only while paused or on sent value (ResilientOracle.sol:243, :369)
rule getUnderlyingPriceReturnsCachedAfterUpdatePrice(env e0, env e, address vToken) {
    address asset = assetOf(vToken);
    require configCachingEnabled(asset); // the property is about assets with caching on
    updatePrice@withrevert(e0, vToken);
    // The property is about the calls after a successful update
    require !lastReverted;
    uint256 cached = cachedPrice(asset);
    uint256 price = getUnderlyingPrice@withrevert(e, vToken);
    bool reverted = lastReverted;
    assert cached != 0;
    assert reverted <=> (paused() || e.msg.value != 0);
    assert !reverted => price == cached;
}

rule getUnderlyingPriceReturnsCachedAfterUpdatePriceSatisfy(env e0, env e, address vToken) {
    address asset = assetOf(vToken);
    require configCachingEnabled(asset); // the property is about assets with caching on
    updatePrice(e0, vToken);
    getUnderlyingPrice@withrevert(e, vToken);
    satisfy !lastReverted && vToken != nativeMarket() && vToken != vai();
}

/// `updateAssetPrice` has no access or pause check and ignores a reverting snapshot: from an empty cache it reverts
/// exactly when value is sent, the main oracle has no code, or caching is on and pricing the asset after the snapshot
/// (as unpaused `getPrice` would) reverts
/// (ResilientOracle.sol:253, :342)
rule updateAssetPriceRevertsOnlyWhenPricingReverts(env e, env eAdmin, address asset) {
    // A source with no code makes the real price read revert on the return decode, which the summary cannot
    // model; deployed pivot and fallback oracles have code (a main with no code is covered by `noCode` below)
    require pivotAndFallbackHaveCode(asset);
    // Transient storage is zero at the start of every transaction, so the update takes the uncached path
    require cachedPrice(asset) == 0;
    storage init = lastStorage;
    bool caching = configCachingEnabled(asset);
    bool noCode = snapshotTargetHasNoCode(asset);
    bool paused0 = paused();

    updateAssetPrice@withrevert(e, asset);
    bool updateReverted = lastReverted;

    // Price the asset on an unpaused copy of the start state; `sourcePriceG` keeps any prices the snapshot moved
    if (paused0) {
        unpause(eAdmin) at init;
        getPrice@withrevert(e, asset);
    } else {
        getPrice@withrevert(e, asset) at init;
    }
    bool pricingReverts = lastReverted;

    assert updateReverted <=> (e.msg.value != 0 || noCode || (caching && pricingReverts));
}

rule updateAssetPriceRevertsOnlyWhenPricingRevertsSatisfy(env e, address asset) {
    // Transient storage is zero at the start of every transaction, so the update takes the uncached path
    require cachedPrice(asset) == 0;
    address main; bool mainEnabled;
    main, mainEnabled = getOracle(asset, ResilientOracle.OracleRole.MAIN);
    updateAssetPrice@withrevert(e, asset);
    satisfy !lastReverted && paused() && !aclAllowedG[e.msg.sender] && mainEnabled && main != 0 && snapshotRevertsG[main];
}

/// `updatePrice` has no access or pause check and ignores a reverting snapshot: from an empty cache it reverts
/// exactly when value is sent, the vToken lookup reverts, the main oracle has no code, or caching is on and pricing
/// the asset after the snapshot reverts
/// (ResilientOracle.sol:243, :342)
rule updatePriceRevertsOnlyWhenPricingReverts(env e, env eAdmin, address vToken) {
    // A vToken or source with no code makes the real call revert on the return decode, which the summary cannot
    // model; deployed vTokens and pivot and fallback oracles have code (a main with no code is covered by `noCode`)
    require vTokenHasCode(vToken) && pivotAndFallbackHaveCode(assetOf(vToken));
    // Transient storage is zero at the start of every transaction, so the update takes the uncached path
    require cachedPrice(assetOf(vToken)) == 0;
    storage init = lastStorage;
    bool lookupReverts = assetLookupReverts(vToken);
    bool caching = configCachingEnabled(assetOf(vToken));
    bool noCode = snapshotTargetHasNoCode(assetOf(vToken));
    bool paused0 = paused();

    updatePrice@withrevert(e, vToken);
    bool updateReverted = lastReverted;

    // Price the asset on an unpaused copy of the start state; `sourcePriceG` keeps any prices the snapshot moved
    if (paused0) {
        unpause(eAdmin) at init;
        getUnderlyingPrice@withrevert(e, vToken);
    } else {
        getUnderlyingPrice@withrevert(e, vToken) at init;
    }
    bool pricingReverts = lastReverted;

    assert updateReverted <=> (e.msg.value != 0 || lookupReverts || noCode || (caching && pricingReverts));
}

rule updatePriceRevertsOnlyWhenPricingRevertsSatisfy(env e, address vToken) {
    // Transient storage is zero at the start of every transaction, so the update takes the uncached path
    require cachedPrice(assetOf(vToken)) == 0;
    updatePrice@withrevert(e, vToken);
    satisfy !lastReverted && paused() && !aclAllowedG[e.msg.sender];
}

/// An updater itself calls `updateSnapshot` once on the asset's main oracle when it is set and enabled and nothing is
/// cached yet, and on no other address (ResilientOracle.sol:343 to :351). On chain, a correlated main oracle then calls
/// `updateAssetPrice` for its underlying asset, which can update that asset's main oracle in turn; the summary stands
/// for that nested call.
rule updaterCallsSnapshotOnlyWhenMainEnabledAndNotCached(env e0, env e, address asset, address o, bool warm, bool viaVToken, address vToken) {
    // Optionally fill the cache first, so the cached case is covered
    if (warm) {
        updateAssetPrice@withrevert(e0, asset);
    }
    address target = viaVToken ? assetOf(vToken) : asset;
    address main; bool mainEnabled;
    main, mainEnabled = getOracle(target, ResilientOracle.OracleRole.MAIN);
    uint256 cache0 = cachedPrice(target);
    mathint calls0 = snapshotCallsG[o];

    if (viaVToken) {
        updatePrice@withrevert(e, vToken);
    } else {
        updateAssetPrice@withrevert(e, asset);
    }

    assert !lastReverted => snapshotCallsG[o] - calls0 == ((o == main && main != 0 && mainEnabled && cache0 == 0) ? 1 : 0);
}

rule updaterCallsSnapshotOnlyWhenMainEnabledAndNotCachedSatisfy(env e, address asset) {
    address main; bool mainEnabled;
    main, mainEnabled = getOracle(asset, ResilientOracle.OracleRole.MAIN);
    mathint calls0 = snapshotCallsG[main];
    updateAssetPrice@withrevert(e, asset);
    satisfy !lastReverted && snapshotCallsG[main] == calls0 + 1 && snapshotRevertsG[main];
}
