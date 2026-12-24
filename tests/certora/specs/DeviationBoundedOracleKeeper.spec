import "../helpers/DeviationBoundedOracleCommon.spec";

/*
 * Keeper functions: window corrections and the protection exit
 * (DeviationBoundedOracle.sol:228 to :290, :604 to :649).
 */

/// `exitProtectionMode` succeeds exactly for an allowed caller, on an initialized asset with protection on, after the
/// cooldown, while the window range ratio is below the reset threshold
rule exitProtectionModeRevertConditions(env e, address asset) {
    requireLiveAcm();
    requireValidConfig(asset);
    bool allowed = aclAllowedG[e.msg.sender];
    bool initialized = configAsset(asset) != 0;
    bool protected0 = currentlyUsingProtectedPrice(asset);
    mathint cooldownEnd = to_mathint(lastTriggeredAt(asset)) + to_mathint(cooldownOf(asset));
    uint128 reset = resetThresholdOf(asset);
    uint256 ratio = 0;
    if (initialized) {
        ratio = computePriceBoundRatio(minPriceOf(asset), maxPriceOf(asset));
    }

    exitProtectionMode@withrevert(e, asset);

    bool expected = e.msg.value != 0 || !allowed || asset == 0 || !initialized || !protected0 ||
        to_mathint(e.block.timestamp) < cooldownEnd || ratio >= reset;
    assert lastReverted <=> expected;
}

rule exitProtectionModeRevertConditionsSatisfy(env e, address asset) {
    requireValidConfig(asset);
    exitProtectionMode@withrevert(e, asset);
    satisfy !lastReverted;
}

/// A successful exit turns protection off, clears the trigger time and leaves the window where it was
rule exitProtectionModeKeepsWindow(env e, address asset) {
    uint128 min0 = minPriceOf(asset);
    uint128 max0 = maxPriceOf(asset);
    exitProtectionMode(e, asset);
    assert !currentlyUsingProtectedPrice(asset) && lastTriggeredAt(asset) == 0;
    assert minPriceOf(asset) == min0 && maxPriceOf(asset) == max0;
}

rule exitProtectionModeKeepsWindowSatisfy(env e, address asset) {
    bool protected0 = currentlyUsingProtectedPrice(asset);
    exitProtectionMode(e, asset);
    satisfy protected0 && minPriceOf(asset) < maxPriceOf(asset);
}

/// The batch exit path ends protection only for an allowed caller and only after the cooldown. The batch can move
/// the window before its exit item, so `singleItemBatchExitMatchesExit` checks the range on a batch of one item.
/// Checked for batches of 3 items or fewer (loop_iter 3).
rule batchExitRequiresKeeperAndCooldown(env e, IDeviationBoundedOracle.KeeperActionItem[] actions, address asset) {
    requireValidConfig(asset);
    bool allowed = aclAllowedG[e.msg.sender];
    bool protected0 = currentlyUsingProtectedPrice(asset);
    mathint cooldownEnd = to_mathint(lastTriggeredAt(asset)) + to_mathint(cooldownOf(asset));

    syncPriceBoundsAndProtections(e, actions);

    assert (protected0 && !currentlyUsingProtectedPrice(asset)) => (allowed && to_mathint(e.block.timestamp) >= cooldownEnd);
}

rule batchExitRequiresKeeperAndCooldownSatisfy(env e, IDeviationBoundedOracle.KeeperActionItem[] actions, address asset) {
    bool protected0 = currentlyUsingProtectedPrice(asset);
    syncPriceBoundsAndProtections(e, actions);
    satisfy protected0 && !currentlyUsingProtectedPrice(asset);
}

/// A batch with one exit item succeeds exactly when `exitProtectionMode` does from the same state, and turns protection
/// off. With `exitProtectionModeRevertConditions` this covers the caller, cooldown and range checks of the batch path.
rule singleItemBatchExitMatchesExit(env e, IDeviationBoundedOracle.KeeperActionItem[] actions, address asset) {
    requireValidConfig(asset);
    // One exit item for `asset`
    require actions.length == 1;
    require actions[0].asset == asset;
    require actions[0].action == IDeviationBoundedOracle.KeeperAction.ExitProtectionMode;
    storage init = lastStorage;

    exitProtectionMode@withrevert(e, asset);
    bool exitReverted = lastReverted;
    syncPriceBoundsAndProtections@withrevert(e, actions) at init;
    bool batchReverted = lastReverted;

    assert batchReverted <=> exitReverted;
    assert !batchReverted => !currentlyUsingProtectedPrice(asset) && lastTriggeredAt(asset) == 0;
}

rule singleItemBatchExitMatchesExitSatisfy(env e, IDeviationBoundedOracle.KeeperActionItem[] actions, address asset) {
    requireValidConfig(asset);
    // One exit item for `asset`, as in the main rule
    require actions.length == 1;
    require actions[0].asset == asset;
    require actions[0].action == IDeviationBoundedOracle.KeeperAction.ExitProtectionMode;
    syncPriceBoundsAndProtections@withrevert(e, actions);
    satisfy !lastReverted;
}

/// `updateMinPrice` accepts exactly a nonzero value at most maxPrice and at most spot, from an allowed caller, on an
/// initialized asset whose spot read succeeds
rule updateMinPriceRevertConditions(env e, address asset, uint128 newMin) {
    requireLiveAcm();
    requireSpotSourceHasCode();
    requireValidConfig(asset);
    bool allowed = aclAllowedG[e.msg.sender];
    bool initialized = configAsset(asset) != 0;
    bool spotReverts = sourceRevertsG[RESILIENT_ORACLE()][asset];
    uint256 spot = spotOf(asset);
    uint128 max0 = maxPriceOf(asset);

    updateMinPrice@withrevert(e, asset, newMin);

    bool expected = e.msg.value != 0 || !allowed || asset == 0 || newMin == 0 || !initialized || spotReverts ||
        newMin > max0 || to_mathint(newMin) > to_mathint(spot);
    assert lastReverted <=> expected;
}

rule updateMinPriceRevertConditionsSatisfy(env e, address asset, uint128 newMin) {
    uint128 min0 = minPriceOf(asset);
    updateMinPrice@withrevert(e, asset, newMin);
    satisfy !lastReverted && newMin != min0;
}

/// A successful `updateMinPrice` sets the min bound and leaves the max bound, protection flag and trigger time as they were
rule updateMinPriceSetsOnlyMin(env e, address asset, uint128 newMin) {
    uint128 max0 = maxPriceOf(asset);
    bool protected0 = currentlyUsingProtectedPrice(asset);
    uint64 last0 = lastTriggeredAt(asset);
    updateMinPrice(e, asset, newMin);
    assert minPriceOf(asset) == newMin && maxPriceOf(asset) == max0;
    assert currentlyUsingProtectedPrice(asset) == protected0 && lastTriggeredAt(asset) == last0;
}

rule updateMinPriceSetsOnlyMinSatisfy(env e, address asset, uint128 newMin) {
    bool protected0 = currentlyUsingProtectedPrice(asset);
    updateMinPrice(e, asset, newMin);
    satisfy protected0;
}

/// `updateMaxPrice` accepts exactly a nonzero value at least minPrice and at least spot, from an allowed caller, on an
/// initialized asset whose spot read succeeds
rule updateMaxPriceRevertConditions(env e, address asset, uint128 newMax) {
    requireLiveAcm();
    requireSpotSourceHasCode();
    requireValidConfig(asset);
    bool allowed = aclAllowedG[e.msg.sender];
    bool initialized = configAsset(asset) != 0;
    bool spotReverts = sourceRevertsG[RESILIENT_ORACLE()][asset];
    uint256 spot = spotOf(asset);
    uint128 min0 = minPriceOf(asset);

    updateMaxPrice@withrevert(e, asset, newMax);

    bool expected = e.msg.value != 0 || !allowed || asset == 0 || newMax == 0 || !initialized || spotReverts ||
        newMax < min0 || to_mathint(newMax) < to_mathint(spot);
    assert lastReverted <=> expected;
}

rule updateMaxPriceRevertConditionsSatisfy(env e, address asset, uint128 newMax) {
    uint128 max0 = maxPriceOf(asset);
    updateMaxPrice@withrevert(e, asset, newMax);
    satisfy !lastReverted && newMax != max0;
}

/// A successful `updateMaxPrice` sets the max bound and leaves the min bound, protection flag and trigger time as they were
rule updateMaxPriceSetsOnlyMax(env e, address asset, uint128 newMax) {
    uint128 min0 = minPriceOf(asset);
    bool protected0 = currentlyUsingProtectedPrice(asset);
    uint64 last0 = lastTriggeredAt(asset);
    updateMaxPrice(e, asset, newMax);
    assert maxPriceOf(asset) == newMax && minPriceOf(asset) == min0;
    assert currentlyUsingProtectedPrice(asset) == protected0 && lastTriggeredAt(asset) == last0;
}

rule updateMaxPriceSetsOnlyMaxSatisfy(env e, address asset, uint128 newMax) {
    bool protected0 = currentlyUsingProtectedPrice(asset);
    updateMaxPrice(e, asset, newMax);
    satisfy protected0;
}

/// `canExitProtection` is true exactly when `exitProtectionMode` succeeds for an allowed caller (:495 to :501, :631 to :649)
rule canExitProtectionMatchesExit(env e, address asset) {
    requireLiveAcm();
    requireValidConfig(asset);
    // The check is for an allowed caller, as the property states
    require aclAllowedG[e.msg.sender];
    // Neither function is payable, so a call with value reverts in both; the property compares calls without value
    require e.msg.value == 0;
    bool canExit = canExitProtection(e, asset);
    exitProtectionMode@withrevert(e, asset);
    assert !lastReverted <=> canExit;
}

rule canExitProtectionMatchesExitSatisfy(env e, address asset) {
    requireValidConfig(asset);
    require aclAllowedG[e.msg.sender]; // allowed caller, as in the main rule
    require e.msg.value == 0; // call without value, as in the main rule
    bool canExit = canExitProtection(e, asset);
    exitProtectionMode@withrevert(e, asset);
    satisfy canExit && !lastReverted;
}

/// True when |current - proposed| * WAD / current > KEEPER_DEADBAND (5 * 10^16), as `_exceedsCorrectionDeadband` (:832)
/// computes it, written without division: floor(x / c) > k exactly when x >= (k + 1) * c
function driftExceedsDeadband(uint128 current, uint128 proposed) returns bool {
    if (current == 0 || proposed == 0) {
        return false;
    }
    mathint diff = current > proposed ? current - proposed : proposed - current;
    return diff * 10^18 >= (5 * 10^16 + 1) * current;
}

/// `checkAndGetWindowDrift` reverts exactly on mismatched array lengths or a call with value, and otherwise flags each
/// asset whose stored min or max drifts from the proposed value by more than the deadband (:515 to :531).
/// Checked for arrays of 3 items or fewer (loop_iter 3).
rule checkAndGetWindowDriftFlagsDeadband(env e, address[] assets, uint128[] mins, uint128[] maxs, uint256 i) {
    // ABI encoded addresses and uint128 values never have their unused top bits set; the calldata decoder
    // rejects such input on read. Only the first 3 items are read (`loop_iter` 3), so only those are constrained.
    require assets.length > 0 => to_mathint(assets[0]) <= max_uint160;
    require assets.length > 1 => to_mathint(assets[1]) <= max_uint160;
    require assets.length > 2 => to_mathint(assets[2]) <= max_uint160;
    require mins.length > 0 => to_mathint(mins[0]) <= max_uint128;
    require mins.length > 1 => to_mathint(mins[1]) <= max_uint128;
    require mins.length > 2 => to_mathint(mins[2]) <= max_uint128;
    require maxs.length > 0 => to_mathint(maxs[0]) <= max_uint128;
    require maxs.length > 1 => to_mathint(maxs[1]) <= max_uint128;
    require maxs.length > 2 => to_mathint(maxs[2]) <= max_uint128;
    bool[] needsMin;
    bool[] needsMax;
    needsMin, needsMax = checkAndGetWindowDrift@withrevert(e, assets, mins, maxs);
    bool reverted = lastReverted;

    assert reverted <=> (e.msg.value != 0 || assets.length != mins.length || assets.length != maxs.length);
    assert (!reverted && i < assets.length) => (
        needsMin.length == assets.length && needsMax.length == assets.length &&
        needsMin[i] == driftExceedsDeadband(minPriceOf(assets[i]), mins[i]) &&
        needsMax[i] == driftExceedsDeadband(maxPriceOf(assets[i]), maxs[i])
    );
}

rule checkAndGetWindowDriftFlagsDeadbandSatisfy(env e, address[] assets, uint128[] mins, uint128[] maxs) {
    bool[] needsMin;
    bool[] needsMax;
    needsMin, needsMax = checkAndGetWindowDrift@withrevert(e, assets, mins, maxs);
    satisfy !lastReverted && assets.length > 0 && needsMin[0] && !needsMax[0];
}
