import "../helpers/DeviationBoundedOracleCommon.spec";

/*
 * Access control (DeviationBoundedOracle.sol:228 to :435, AccessControlledV8, Ownable2StepUpgradeable).
 * The Access Control Manager summary ignores the signature string; each `_checkAccessAllowed` string matches its
 * function signature (checked by hand).
 */

definition isAclGated(method f) returns bool =
    f.selector == sig:updateMinPrice(address, uint128).selector ||
    f.selector == sig:updateMaxPrice(address, uint128).selector ||
    f.selector == sig:exitProtectionMode(address).selector ||
    f.selector == sig:syncPriceBoundsAndProtections(IDeviationBoundedOracle.KeeperActionItem[]).selector ||
    f.selector == sig:setTokenConfig(IDeviationBoundedOracle.TokenConfigInput).selector ||
    f.selector == sig:setTokenConfigs(IDeviationBoundedOracle.TokenConfigInput[]).selector ||
    f.selector == sig:setCooldownPeriod(address, uint64).selector ||
    f.selector == sig:setThresholds(address, uint256, uint256).selector ||
    f.selector == sig:setAssetBoundedPricingEnabled(address, bool).selector ||
    f.selector == sig:setCachingEnabled(address, bool).selector;

definition isOwnerOnly(method f) returns bool =
    f.selector == sig:setAccessControlManager(address).selector ||
    f.selector == sig:transferOwnership(address).selector ||
    f.selector == sig:renounceOwnership().selector;

definition isAcceptOwnership(method f) returns bool =
    f.selector == sig:acceptOwnership().selector;

definition isInitialize(method f) returns bool = f.selector == sig:initialize(address).selector;

definition isRestricted(method f) returns bool = isAclGated(f) || isOwnerOnly(f) || isAcceptOwnership(f);

/// Governance and keeper functions revert for a caller the ACM denies; owner functions revert for anyone but the
/// owner, and `acceptOwnership` for anyone but the pending owner
rule restrictedFunctionsRejectUnauthorizedCallers(env e, method f, calldataarg args) {
    bool allowed = aclAllowedG[e.msg.sender];
    address owner0 = owner();
    address pending0 = pendingOwner();

    f@withrevert(e, args);

    assert (isAclGated(f) && !allowed) => lastReverted;
    assert (isOwnerOnly(f) && e.msg.sender != owner0) => lastReverted;
    assert (isAcceptOwnership(f) && e.msg.sender != pending0) => lastReverted;
}

rule restrictedFunctionsRejectUnauthorizedCallersSatisfy(env e, method f, calldataarg args) filtered {
    f -> isRestricted(f)
} {
    f@withrevert(e, args);
    satisfy !lastReverted;
}

/// A permissionless call can only widen the window toward spot, turn protection on, restart the cooldown and write
/// the cache. Every other per-asset field, the asset list, the owner, the pending owner and the ACM address stay as they
/// were. `initialize` is filtered: it runs once on a fresh proxy and the constructor disables it on the implementation.
rule permissionlessCallsOnlyWidenTriggerOrCache(env e, method f, calldataarg args, address a) filtered {
    f -> !isRestricted(f) && !isInitialize(f)
} {
    requireValidConfig(a);
    // Block time fits in the 64 bit trigger time field
    require e.block.timestamp <= max_uint64;
    uint256 spot = spotOf(a);
    uint128 min0 = minPriceOf(a);
    uint128 max0 = maxPriceOf(a);
    bool protected0 = currentlyUsingProtectedPrice(a);
    uint64 last0 = lastTriggeredAt(a);
    address asset0 = configAsset(a);
    bool bounded0 = isBoundedPricingEnabled(a);
    bool caching0 = cachingEnabled(a);
    uint64 cooldown0 = cooldownOf(a);
    uint128 trigger0 = triggerThresholdOf(a);
    uint128 reset0 = resetThresholdOf(a);
    uint256 len0 = allAssetsLength();
    address owner0 = owner();
    address pending0 = pendingOwner();
    address acm0 = accessControlManager();

    f(e, args);

    uint128 min1 = minPriceOf(a);
    uint128 max1 = maxPriceOf(a);
    uint64 last1 = lastTriggeredAt(a);
    assert min1 != min0 => (to_mathint(min1) == to_mathint(spot) && min1 < min0);
    assert max1 != max0 => (to_mathint(max1) == to_mathint(spot) && max1 > max0);
    assert protected0 => currentlyUsingProtectedPrice(a);
    assert last1 != last0 => (to_mathint(last1) == to_mathint(e.block.timestamp) && currentlyUsingProtectedPrice(a));
    assert configAsset(a) == asset0 && isBoundedPricingEnabled(a) == bounded0 && cachingEnabled(a) == caching0;
    assert cooldownOf(a) == cooldown0 && triggerThresholdOf(a) == trigger0 && resetThresholdOf(a) == reset0;
    assert allAssetsLength() == len0;
    assert owner() == owner0 && pendingOwner() == pending0 && accessControlManager() == acm0;
}

rule permissionlessCallsOnlyWidenTriggerOrCacheSatisfy(env e, method f, calldataarg args, address a) filtered {
    f -> isStatePricing(f)
} {
    requireValidConfig(a);
    uint128 min0 = minPriceOf(a);
    f(e, args);
    satisfy minPriceOf(a) < min0;
}
