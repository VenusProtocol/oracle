import "../helpers/AcmSummary.spec";
import "../helpers/SourceSummaries.spec";

/*
 * `setTokenConfig` and its batch version `setTokenConfigs`: when they revert, what they store and what they leave alone.
 * Its conf needs `loop_iter` 30. Storing the `bool[3]` flags fills 3 bytes of a 32 byte slot, then a compiler loop
 * clears the other 29 bytes one by one. With a smaller bound every successful call is cut off and the rules are empty.
 */

methods {
    function accessControlManager() external returns (address) envfree;
    function cachedPrice(address) external returns (uint256) envfree;
    function configAsset(address) external returns (address) envfree;
    function configCachingEnabled(address) external returns (bool) envfree;
    function getOracle(address, ResilientOracle.OracleRole) external returns (address, bool) envfree;
}

/// `setTokenConfig` reverts exactly on a zero asset, a zero main oracle or a denied caller (ResilientOracle.sol:308 to :311)
rule setTokenConfigRevertsExactly(
    env e, address asset, address main, address pivot, address fb, bool mainOn, bool pivotOn, bool fbOn, bool caching
) {
    // `initialize` and `setAccessControlManager` reject a zero ACM, so a live proxy always has one
    require accessControlManager() != 0;
    bool acl = aclAllowedG[e.msg.sender];
    setTokenConfigFlat@withrevert(e, asset, main, pivot, fb, mainOn, pivotOn, fbOn, caching);
    // A nonpayable function reverts on any value sent
    assert lastReverted <=> (e.msg.value != 0 || asset == 0 || main == 0 || !acl);
}

/// An allowed caller can set a config
rule setTokenConfigRevertsExactlySatisfy(
    env e, address asset, address main, address pivot, address fb, bool mainOn, bool pivotOn, bool fbOn, bool caching
) {
    require accessControlManager() != 0;
    setTokenConfigFlat@withrevert(e, asset, main, pivot, fb, mainOn, pivotOn, fbOn, caching);
    satisfy !lastReverted;
}

/// `setTokenConfig` stores every field it is given: asset, the three oracles, their flags and the caching flag
rule setTokenConfigStoresEveryField(
    env e, address asset, address main, address pivot, address fb, bool mainOn, bool pivotOn, bool fbOn, bool caching
) {
    setTokenConfigFlat(e, asset, main, pivot, fb, mainOn, pivotOn, fbOn, caching);
    address storedMain; bool storedMainOn;
    storedMain, storedMainOn = getOracle(asset, ResilientOracle.OracleRole.MAIN);
    address storedPivot; bool storedPivotOn;
    storedPivot, storedPivotOn = getOracle(asset, ResilientOracle.OracleRole.PIVOT);
    address storedFb; bool storedFbOn;
    storedFb, storedFbOn = getOracle(asset, ResilientOracle.OracleRole.FALLBACK);
    assert configAsset(asset) == asset && configCachingEnabled(asset) == caching;
    assert storedMain == main && storedMainOn == mainOn;
    assert storedPivot == pivot && storedPivotOn == pivotOn;
    assert storedFb == fb && storedFbOn == fbOn;
}

rule setTokenConfigStoresEveryFieldSatisfy(
    env e, address asset, address main, address pivot, address fb, bool mainOn, bool pivotOn, bool fbOn, bool caching
) {
    // Mixed flags, so the witness stores both values
    require mainOn && !pivotOn && fbOn && caching;
    setTokenConfigFlat(e, asset, main, pivot, fb, mainOn, pivotOn, fbOn, caching);
    satisfy configCachingEnabled(asset);
}

/// `setTokenConfig` changes no other asset's config and no cached price
rule setTokenConfigLeavesOthersUnchanged(
    env e, address asset, address main, address pivot, address fb, bool mainOn, bool pivotOn, bool fbOn, bool caching,
    address other, ResilientOracle.OracleRole role, address any
) {
    require other != asset;
    address asset0 = configAsset(other);
    bool caching0 = configCachingEnabled(other);
    address o0; bool on0;
    o0, on0 = getOracle(other, role);
    uint256 cache0 = cachedPrice(any);

    setTokenConfigFlat(e, asset, main, pivot, fb, mainOn, pivotOn, fbOn, caching);

    address o1; bool on1;
    o1, on1 = getOracle(other, role);
    assert configAsset(other) == asset0 && configCachingEnabled(other) == caching0;
    assert o1 == o0 && on1 == on0;
    assert cachedPrice(any) == cache0;
}

rule setTokenConfigLeavesOthersUnchangedSatisfy(
    env e, address asset, address main, address pivot, address fb, bool mainOn, bool pivotOn, bool fbOn, bool caching,
    address other
) {
    // Another asset already has a config
    require other != asset && configAsset(other) == other && other != 0;
    setTokenConfigFlat(e, asset, main, pivot, fb, mainOn, pivotOn, fbOn, caching);
    satisfy configAsset(other) == other;
}

/// Whether the asset, the three oracles and the caching flag of `cfg` are what the oracle now stores for its asset
function storedOraclesMatch(ResilientOracle.TokenConfig cfg) returns bool {
    address storedMain; address storedPivot; address storedFb;
    storedMain, _ = getOracle(cfg.asset, ResilientOracle.OracleRole.MAIN);
    storedPivot, _ = getOracle(cfg.asset, ResilientOracle.OracleRole.PIVOT);
    storedFb, _ = getOracle(cfg.asset, ResilientOracle.OracleRole.FALLBACK);
    return configAsset(cfg.asset) == cfg.asset && configCachingEnabled(cfg.asset) == cfg.cachingEnabled
        && storedMain == cfg.oracles[0] && storedPivot == cfg.oracles[1] && storedFb == cfg.oracles[2];
}

/// Whether the three enable flags of `cfg` are what the oracle now stores for its asset
function storedFlagsMatch(ResilientOracle.TokenConfig cfg) returns bool {
    bool storedMainOn; bool storedPivotOn; bool storedFbOn;
    _, storedMainOn = getOracle(cfg.asset, ResilientOracle.OracleRole.MAIN);
    _, storedPivotOn = getOracle(cfg.asset, ResilientOracle.OracleRole.PIVOT);
    _, storedFbOn = getOracle(cfg.asset, ResilientOracle.OracleRole.FALLBACK);
    return storedMainOn == cfg.enableFlagsForOracles[0] && storedPivotOn == cfg.enableFlagsForOracles[1]
        && storedFbOn == cfg.enableFlagsForOracles[2];
}

/*
 * A `setTokenConfigs` call with two entries stores both in full. If both name the same asset, the second one stays
 * (ResilientOracle.sol:189). Two entries show that the loop reaches each one and that order matters. One rule per
 * entry and field group keeps each solver query small.
 */

/// The second entry's asset, oracles and caching flag are stored
rule setTokenConfigsStoresSecondEntryOracles(env e, ResilientOracle.TokenConfig[] cfgs) {
    require cfgs.length == 2;
    setTokenConfigs(e, cfgs);
    assert storedOraclesMatch(cfgs[1]);
}

/// The second entry's enable flags are stored
rule setTokenConfigsStoresSecondEntryFlags(env e, ResilientOracle.TokenConfig[] cfgs) {
    require cfgs.length == 2;
    setTokenConfigs(e, cfgs);
    assert storedFlagsMatch(cfgs[1]);
}

/// The first entry's asset, oracles and caching flag are stored when the second entry names another asset
rule setTokenConfigsStoresFirstEntryOracles(env e, ResilientOracle.TokenConfig[] cfgs) {
    require cfgs.length == 2 && cfgs[0].asset != cfgs[1].asset;
    setTokenConfigs(e, cfgs);
    assert storedOraclesMatch(cfgs[0]);
}

/// The first entry's enable flags are stored when the second entry names another asset
rule setTokenConfigsStoresFirstEntryFlags(env e, ResilientOracle.TokenConfig[] cfgs) {
    require cfgs.length == 2 && cfgs[0].asset != cfgs[1].asset;
    setTokenConfigs(e, cfgs);
    assert storedFlagsMatch(cfgs[0]);
}

rule setTokenConfigsStoresEveryEntrySatisfy(env e, ResilientOracle.TokenConfig[] cfgs) {
    require cfgs.length == 2;
    setTokenConfigs(e, cfgs);
    satisfy cfgs[0].asset != cfgs[1].asset;
}

/// A `setTokenConfigs` call with two entries succeeds only for an allowed caller and only if no entry has a zero asset
/// or a zero main oracle, so one bad entry reverts the whole batch. It changes no asset outside the batch.
rule setTokenConfigsAllOrNothing(
    env e, ResilientOracle.TokenConfig[] cfgs, address other, ResilientOracle.OracleRole role
) {
    require cfgs.length == 2;
    require other != cfgs[0].asset && other != cfgs[1].asset;
    bool acl = aclAllowedG[e.msg.sender];
    address asset0 = configAsset(other);
    bool caching0 = configCachingEnabled(other);
    address o0; bool on0;
    o0, on0 = getOracle(other, role);

    setTokenConfigs(e, cfgs);

    address o1; bool on1;
    o1, on1 = getOracle(other, role);
    assert acl;
    assert cfgs[0].asset != 0 && cfgs[1].asset != 0;
    assert cfgs[0].oracles[0] != 0 && cfgs[1].oracles[0] != 0;
    assert configAsset(other) == asset0 && configCachingEnabled(other) == caching0;
    assert o1 == o0 && on1 == on0;
}

rule setTokenConfigsAllOrNothingSatisfy(env e, ResilientOracle.TokenConfig[] cfgs, address other) {
    require cfgs.length == 2;
    // An asset outside the batch already has a config
    require other != cfgs[0].asset && other != cfgs[1].asset && other != 0 && configAsset(other) == other;
    setTokenConfigs(e, cfgs);
    satisfy configAsset(other) == other;
}

/// `setTokenConfigs` reverts on an empty list (ResilientOracle.sol:187)
rule setTokenConfigsRevertsOnEmptyList(env e, ResilientOracle.TokenConfig[] cfgs) {
    require cfgs.length == 0;
    setTokenConfigs@withrevert(e, cfgs);
    assert lastReverted;
}
