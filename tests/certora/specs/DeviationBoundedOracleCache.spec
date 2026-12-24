import "../helpers/DeviationBoundedOracleCommon.spec";

/*
 * The per-asset transient cache of the bounded pair (DeviationBoundedOracle.sol:662, :870 to :888).
 */

/// The cache slots change only through a state changing price call on an asset with caching on, and the pair written
/// has collateral at most debt
rule cacheWrittenOnlyByPricingWithCachingOn(env e, method f, calldataarg args, address asset) {
    requireValidConfig(asset);
    uint256 collateral0 = cachedCollateralPrice(asset);
    uint256 debt0 = cachedDebtPrice(asset);
    bool caching0 = cachingEnabled(asset);

    f(e, args);

    uint256 collateral1 = cachedCollateralPrice(asset);
    uint256 debt1 = cachedDebtPrice(asset);
    assert (collateral1 != collateral0 || debt1 != debt0) => (isStatePricing(f) && caching0 && collateral1 <= debt1);
}

rule cacheWrittenOnlyByPricingWithCachingOnSatisfy(env e, method f, calldataarg args, address asset) filtered {
    f -> isStatePricing(f)
} {
    requireValidConfig(asset);
    requireEmptyCache(asset);
    f(e, args);
    satisfy cachedCollateralPrice(asset) != 0 && cachedCollateralPrice(asset) < cachedDebtPrice(asset);
}

/// With caching on, the first pair a state changing call resolves is what every later read in the transaction returns,
/// even after spot moves, and later state changing calls neither widen the window nor trigger protection
rule firstResolvedPairIsFinalCachingOn(env e1, env e2, uint8 kind, address vToken, uint256 newSpot) {
    address asset = assetOf(vToken);
    require cachingEnabled(asset); // the caching on half of this property
    requireEmptyCache(asset);
    requireValidConfig(asset);
    requireLiveSpot(asset);

    callStatePricing(e1, kind, vToken);
    uint256 collateral = cachedCollateralPrice(asset);
    uint256 debt = cachedDebtPrice(asset);

    sourcePriceG[RESILIENT_ORACLE()][asset] = newSpot;
    uint128 min1 = minPriceOf(asset);
    uint128 max1 = maxPriceOf(asset);
    bool protected1 = currentlyUsingProtectedPrice(asset);
    uint64 last1 = lastTriggeredAt(asset);

    uint256 c;
    uint256 d;
    c, d = getBoundedPricesView(e2, vToken);
    assert c == collateral && d == debt;
    assert getBoundedCollateralPriceView(e2, vToken) == collateral;
    assert getBoundedDebtPriceView(e2, vToken) == debt;
    assert getBoundedCollateralPrice(e2, vToken) == collateral;
    assert getBoundedDebtPrice(e2, vToken) == debt;
    updateProtectionState(e2, vToken);
    uint256 c2;
    uint256 d2;
    c2, d2 = getBoundedPrices(e2, vToken);
    assert c2 == collateral && d2 == debt;

    assert minPriceOf(asset) == min1 && maxPriceOf(asset) == max1;
    assert currentlyUsingProtectedPrice(asset) == protected1 && lastTriggeredAt(asset) == last1;
}

rule firstResolvedPairIsFinalCachingOnSatisfy(env e1, env e2, uint8 kind, address vToken, uint256 newSpot) {
    address asset = assetOf(vToken);
    require cachingEnabled(asset); // the caching on half of this property
    requireEmptyCache(asset);
    requireValidConfig(asset);
    requireLiveSpot(asset);
    callStatePricing(e1, kind, vToken);
    uint256 collateral = cachedCollateralPrice(asset);
    uint128 min1 = minPriceOf(asset);
    sourcePriceG[RESILIENT_ORACLE()][asset] = newSpot;
    uint256 c;
    uint256 d;
    c, d = getBoundedPrices(e2, vToken);
    satisfy c == collateral && to_mathint(newSpot) < to_mathint(min1);
}

/// With caching off, no call writes the cache
rule nothingCachedCachingOff(env e, method f, calldataarg args, address asset) {
    require !cachingEnabled(asset); // the caching off half of this property
    requireEmptyCache(asset);
    f(e, args);
    assert cachedCollateralPrice(asset) == 0 && cachedDebtPrice(asset) == 0;
}

rule nothingCachedCachingOffSatisfy(env e, address vToken) {
    address asset = assetOf(vToken);
    require !cachingEnabled(asset); // the caching off half of this property
    requireEmptyCache(asset);
    uint256 c;
    uint256 d;
    c, d = getBoundedPrices(e, vToken);
    satisfy c != 0 && cachedCollateralPrice(asset) == 0;
}

/// With caching off, a later state changing call after spot moves still widens the window to the new spot
rule laterCallWidensCachingOff(env e1, env e2, uint8 kind, address vToken, uint256 newSpot) {
    address asset = assetOf(vToken);
    require !cachingEnabled(asset); // the caching off half of this property
    requireEmptyCache(asset);
    requireValidConfig(asset);
    requireLiveSpot(asset);
    require isBoundedPricingEnabled(asset); // widening happens only with bounding on

    callStatePricing(e1, kind, vToken);
    sourcePriceG[RESILIENT_ORACLE()][asset] = newSpot;
    getBoundedPrices(e2, vToken);

    assert to_mathint(minPriceOf(asset)) <= to_mathint(newSpot) && to_mathint(newSpot) <= to_mathint(maxPriceOf(asset));
}

rule laterCallWidensCachingOffSatisfy(env e1, env e2, uint8 kind, address vToken, uint256 newSpot) {
    address asset = assetOf(vToken);
    require !cachingEnabled(asset); // the caching off half of this property
    requireEmptyCache(asset);
    requireValidConfig(asset);
    requireLiveSpot(asset);
    require isBoundedPricingEnabled(asset); // widening happens only with bounding on
    callStatePricing(e1, kind, vToken);
    uint128 min1 = minPriceOf(asset);
    sourcePriceG[RESILIENT_ORACLE()][asset] = newSpot;
    getBoundedPrices(e2, vToken);
    satisfy minPriceOf(asset) < min1;
}
