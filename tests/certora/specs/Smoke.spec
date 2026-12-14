import "../helpers/AcmSummary.spec";
import "../helpers/SourceSummaries.spec";

/*
 * Pipeline check on the ResilientOracle harness: the summaries can both pass and fail, a summarized revert is caught
 * by `try`, and transient storage keeps what is written in it.
 */

methods {
    function cachedPrice(address) external returns (uint256) envfree;
    function configAsset(address) external returns (address) envfree;
    function configCachingEnabled(address) external returns (bool) envfree;
    function getOracle(address, ResilientOracle.OracleRole) external returns (address, bool) envfree;
    function paused() external returns (bool) envfree;
}

/// With caching on, `updateAssetPrice` stores the price that later reads in the transaction return
rule updateAssetPriceCachesPrice(env e, env e2, address asset) {
    // The property is about assets with caching on
    require configCachingEnabled(asset);
    updateAssetPrice(e, asset);
    // Paused reads revert before the cache is consulted
    require !paused();
    // Nonpayable function: a nonzero value reverts for an unrelated reason
    require e2.msg.value == 0;
    uint256 price = getPrice@withrevert(e2, asset);
    assert !lastReverted && price == cachedPrice(asset);
}

rule updateAssetPriceCachesPriceSatisfy(env e, address asset) {
    // The property is about assets with caching on
    require configCachingEnabled(asset);
    updateAssetPrice(e, asset);
    satisfy cachedPrice(asset) != 0;
}

/// A reverting `updateSnapshot` summary is swallowed by the `try` in `updateAssetPrice`
rule snapshotRevertIsCaught(env e, address asset) {
    address main;
    bool mainEnabled;
    main, mainEnabled = getOracle(asset, ResilientOracle.OracleRole.MAIN);
    // Nonpayable function: a nonzero value reverts for an unrelated reason
    require e.msg.value == 0;
    // With caching off the updater prices nothing, so only the snapshot call can revert
    require !configCachingEnabled(asset);
    // Scenario under test: an enabled main oracle whose snapshot reverts
    require mainEnabled && main != 0 && snapshotRevertsG[main];
    // A main oracle with no code fails solc's has-code check before the try, which is not caught; deployed oracles have code
    require nativeCodesize[main] > 0;
    updateAssetPrice@withrevert(e, asset);
    assert !lastReverted;
}

rule snapshotRevertIsCaughtSatisfy(env e, address asset) {
    address main;
    bool mainEnabled;
    main, mainEnabled = getOracle(asset, ResilientOracle.OracleRole.MAIN);
    updateAssetPrice@withrevert(e, asset);
    satisfy !lastReverted && mainEnabled && main != 0 && snapshotRevertsG[main];
}

/// The ACM summary rejects a denied caller
rule deniedCallerCannotPause(env e) {
    // Scenario under test: the ACM denies the caller
    require !aclAllowedG[e.msg.sender];
    pause@withrevert(e);
    assert lastReverted;
}

/// An allowed caller can pause, so the denied case is not the only one the summary allows
rule deniedCallerCannotPauseSatisfy(env e) {
    // Scenario under test: the ACM allows the caller
    require aclAllowedG[e.msg.sender];
    pause@withrevert(e);
    satisfy !lastReverted;
}

/// The source summary can return a price that `getPrice` passes on
rule sourceCanPrice(env e, address asset) {
    getPrice@withrevert(e, asset);
    satisfy !lastReverted;
}

/// The source summary can revert, and with no other source configured `getPrice` reverts with it
rule sourceCanRevert(env e, address asset) {
    address main; bool mainEnabled;
    main, mainEnabled = getOracle(asset, ResilientOracle.OracleRole.MAIN);
    address pivot; bool pivotEnabled;
    pivot, pivotEnabled = getOracle(asset, ResilientOracle.OracleRole.PIVOT);
    address fb; bool fbEnabled;
    fb, fbEnabled = getOracle(asset, ResilientOracle.OracleRole.FALLBACK);
    // Rule out the unrelated reverts: paused, and value sent to a nonpayable function
    require !paused() && e.msg.value == 0;
    // Scenario under test: only the main oracle is configured, and its source reverts
    require mainEnabled && main != 0 && sourceRevertsG[main][asset];
    // Scenario under test: no pivot or fallback that could price the asset instead
    require (!pivotEnabled || pivot == 0) && (!fbEnabled || fb == 0);
    getPrice@withrevert(e, asset);
    satisfy lastReverted;
}
