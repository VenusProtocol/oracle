import "../helpers/AcmSummary.spec";
import "../helpers/SourceSummaries.spec";

/*
 * ResilientOracle access control and config setter preconditions.
 * Roles: owner (`setAccessControlManager`, `transferOwnership`, `renounceOwnership`), pending owner
 * (`acceptOwnership`), and ACM allowed callers (`_checkAccessAllowed`, answered by `aclAllowedG[caller]`).
 */

methods {
    function owner() external returns (address) envfree;
    function pendingOwner() external returns (address) envfree;
    function accessControlManager() external returns (address) envfree;
    function paused() external returns (bool) envfree;
    function configAsset(address) external returns (address) envfree;
    function configCachingEnabled(address) external returns (bool) envfree;
    function getOracle(address, ResilientOracle.OracleRole) external returns (address, bool) envfree;
}

definition isInitialize(method f) returns bool = f.selector == sig:initialize(address).selector;

definition isTokenConfigSetter(method f) returns bool =
    f.selector == sig:setTokenConfig(ResilientOracle.TokenConfig).selector
    || f.selector == sig:setTokenConfigs(ResilientOracle.TokenConfig[]).selector
    || f.selector == sig:setTokenConfigFlat(address, address, address, address, bool, bool, bool, bool).selector;

/// Configs, oracles, enable flags, the caching flag and the pause state change only for an ACM allowed caller; the
/// ACM changes only by the owner; ownership moves only by the owner or the pending owner. `initialize` is filtered:
/// it runs once on a fresh proxy and the constructor disables it on the implementation. The token config setters are
/// filtered: the prover cannot copy their `bool[3]` from memory to storage, so it finds no successful call to check.
/// `setTokenConfigRevertsForDeniedCaller` covers them.
rule resilientOracleStateChangesOnlyByAuthorizedCaller(
    env e, method f, calldataarg args, address a, ResilientOracle.OracleRole role
) filtered {
    f -> !f.isView && f.contract == currentContract && !isInitialize(f) && !isTokenConfigSetter(f)
} {
    address sender = e.msg.sender;
    bool acl = aclAllowedG[sender];
    address owner0 = owner();
    address pending0 = pendingOwner();
    address acm0 = accessControlManager();
    bool paused0 = paused();
    address asset0 = configAsset(a);
    address oracle0;
    bool enabled0;
    oracle0, enabled0 = getOracle(a, role);
    bool caching0 = configCachingEnabled(a);

    f(e, args);

    address oracle1;
    bool enabled1;
    oracle1, enabled1 = getOracle(a, role);
    assert configAsset(a) != asset0 => acl;
    assert oracle1 != oracle0 => acl;
    assert enabled1 != enabled0 => acl;
    assert configCachingEnabled(a) != caching0 => acl;
    assert paused() != paused0 => acl;
    assert accessControlManager() != acm0 => sender == owner0;
    // `transferOwnership` by the owner; `acceptOwnership` by the pending owner clears it
    assert pendingOwner() != pending0 => sender == owner0 || sender == pending0;
    // `acceptOwnership` by the pending owner or `renounceOwnership` by the owner
    assert owner() != owner0 => sender == owner0 || sender == pending0;
}

rule resilientOracleStateChangesSatisfy(env e) {
    bool paused0 = paused();
    pause(e);
    satisfy paused() != paused0;
}

/// `setOracle` reverts exactly on a zero asset, a missing config, a denied caller, or a zero main oracle
/// (ResilientOracle.sol:206 to :213)
rule setOracleRevertsExactly(env e, address asset, address oracle, ResilientOracle.OracleRole role) {
    // `initialize` and `setAccessControlManager` reject a zero ACM, so a live proxy always has one
    require accessControlManager() != 0;
    address cfg0 = configAsset(asset);
    bool acl = aclAllowedG[e.msg.sender];
    setOracle@withrevert(e, asset, oracle, role);
    // A nonpayable function reverts on any value sent
    assert lastReverted <=> (e.msg.value != 0 || asset == 0 || cfg0 == 0 || !acl
        || (oracle == 0 && role == ResilientOracle.OracleRole.MAIN));
}

rule setOracleRevertsExactlySatisfy(env e, address asset, address oracle, ResilientOracle.OracleRole role) {
    setOracle@withrevert(e, asset, oracle, role);
    satisfy !lastReverted && role == ResilientOracle.OracleRole.PIVOT;
}

/// `enableOracle` reverts exactly on a zero asset, a missing config or a denied caller (ResilientOracle.sol:228 to :234)
rule enableOracleRevertsExactly(env e, address asset, ResilientOracle.OracleRole role, bool enable) {
    // `initialize` and `setAccessControlManager` reject a zero ACM, so a live proxy always has one
    require accessControlManager() != 0;
    address cfg0 = configAsset(asset);
    bool acl = aclAllowedG[e.msg.sender];
    enableOracle@withrevert(e, asset, role, enable);
    // A nonpayable function reverts on any value sent
    assert lastReverted <=> (e.msg.value != 0 || asset == 0 || cfg0 == 0 || !acl);
}

rule enableOracleRevertsExactlySatisfy(env e, address asset, ResilientOracle.OracleRole role, bool enable) {
    enableOracle@withrevert(e, asset, role, enable);
    satisfy !lastReverted;
}

/// `setTokenConfig` reverts for a caller the ACM denies (ResilientOracle.sol:311)
rule setTokenConfigRevertsForDeniedCaller(
    env e, address asset, address main, address pivot, address fb, bool mainOn, bool pivotOn, bool fbOn, bool caching
) {
    bool acl = aclAllowedG[e.msg.sender];
    setTokenConfigFlat@withrevert(e, asset, main, pivot, fb, mainOn, pivotOn, fbOn, caching);
    assert !acl => lastReverted;
}

rule setTokenConfigRevertsForDeniedCallerSatisfy(
    env e, address asset, address main, address pivot, address fb, bool mainOn, bool pivotOn, bool fbOn, bool caching
) {
    // Witness for the denied caller case, past the zero address checks
    require asset != 0 && main != 0;
    require !aclAllowedG[e.msg.sender];
    setTokenConfigFlat@withrevert(e, asset, main, pivot, fb, mainOn, pivotOn, fbOn, caching);
    satisfy lastReverted;
}
