import "../helpers/DeviationBoundedOracleCommon.spec";

/*
 * Window widening, protection trigger and cooldown restart on state changing price calls
 * (DeviationBoundedOracle.sol:684 to :734, :815). Checked with caching on and with caching off.
 */

/// With bounding on, a state changing call first widens the window to spot, then turns protection on when spot is
/// past the trigger bounds of the widened window. The trigger time restarts only on entry or on a widening.
function checkWidenThenTrigger(env e, uint8 kind, address vToken, bool caching) {
    address asset = assetOf(vToken);
    require cachingEnabled(asset) == caching; // selects the caching setting this instance covers
    requireEmptyCache(asset);
    requireValidConfig(asset);
    requireLiveSpot(asset);
    require isBoundedPricingEnabled(asset); // the rule is about assets with bounding on
    // Block time fits in the 64 bit trigger time field
    require e.block.timestamp <= max_uint64;

    uint256 spot = spotOf(asset);
    uint128 min0 = minPriceOf(asset);
    uint128 max0 = maxPriceOf(asset);
    bool protected0 = currentlyUsingProtectedPrice(asset);
    uint64 last0 = lastTriggeredAt(asset);
    uint128 threshold = triggerThresholdOf(asset);

    callStatePricing(e, kind, vToken);

    uint128 min1 = minPriceOf(asset);
    uint128 max1 = maxPriceOf(asset);
    bool widened = min1 != min0 || max1 != max0;
    bool exceeds = exceedsDeviationThreshold(spot, min1, max1, threshold);

    assert to_mathint(min1) == (spot < to_mathint(min0) ? to_mathint(spot) : to_mathint(min0));
    assert to_mathint(max1) == (spot > to_mathint(max0) ? to_mathint(spot) : to_mathint(max0));
    assert currentlyUsingProtectedPrice(asset) == (protected0 || exceeds);
    assert to_mathint(lastTriggeredAt(asset)) ==
        ((exceeds && (!protected0 || widened)) ? to_mathint(e.block.timestamp) : to_mathint(last0));
}

rule widenThenTriggerCachingOn(env e, uint8 kind, address vToken) {
    checkWidenThenTrigger(e, kind, vToken, true);
}

rule widenThenTriggerCachingOff(env e, uint8 kind, address vToken) {
    checkWidenThenTrigger(e, kind, vToken, false);
}

/// A widening while protection is already on restarts the cooldown
rule widenThenTriggerSatisfy(env e, uint8 kind, address vToken, bool caching) {
    address asset = assetOf(vToken);
    require cachingEnabled(asset) == caching; // selects the caching setting this instance covers
    requireEmptyCache(asset);
    requireValidConfig(asset);
    requireLiveSpot(asset);
    require e.block.timestamp <= max_uint64; // block time fits in the 64 bit trigger time field
    uint64 last0 = lastTriggeredAt(asset);
    bool protected0 = currentlyUsingProtectedPrice(asset);
    callStatePricing(e, kind, vToken);
    satisfy protected0 && lastTriggeredAt(asset) != last0;
}

/// Only the keeper exit paths end protection: every other function, permissionless or not, leaves it on
rule onlyKeeperExitEndsProtection(env e, method f, calldataarg args, address asset) filtered { f -> !isKeeperExit(f) } {
    requireValidConfig(asset);
    require currentlyUsingProtectedPrice(asset); // the property is about protection already on
    f(e, args);
    assert currentlyUsingProtectedPrice(asset);
}

rule onlyKeeperExitEndsProtectionSatisfy(env e, address vToken) {
    address asset = assetOf(vToken);
    requireValidConfig(asset);
    require currentlyUsingProtectedPrice(asset); // the property is about protection already on
    uint256 collateral;
    uint256 debt;
    collateral, debt = getBoundedPrices(e, vToken);
    satisfy currentlyUsingProtectedPrice(asset) && collateral < debt;
}
