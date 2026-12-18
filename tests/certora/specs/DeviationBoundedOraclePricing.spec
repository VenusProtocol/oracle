import "../helpers/DeviationBoundedOracleCommon.spec";

/*
 * Bounded collateral and debt prices against the spot (DeviationBoundedOracle.sol:658 to :676, :747, :766 to :787).
 * Each property that depends on the transient cache is checked once with caching on and once with caching off.
 */

/// Collateral is at most spot and debt at least spot, for every state changing getter
function checkPairBracketsSpot(env e, address vToken, bool caching) {
    address asset = assetOf(vToken);
    require cachingEnabled(asset) == caching; // selects the caching setting this instance covers
    requireEmptyCache(asset);
    requireValidConfig(asset);
    uint256 spot = spotOf(asset);

    storage init = lastStorage;
    uint256 collateral;
    uint256 debt;
    collateral, debt = getBoundedPrices(e, vToken) at init;
    uint256 collateralOnly = getBoundedCollateralPrice(e, vToken) at init;
    uint256 debtOnly = getBoundedDebtPrice(e, vToken) at init;

    assert collateral <= spot && spot <= debt;
    assert collateralOnly <= spot && spot <= debtOnly;
}

rule boundedPairBracketsSpotCachingOn(env e, address vToken) {
    checkPairBracketsSpot(e, vToken, true);
}

rule boundedPairBracketsSpotCachingOff(env e, address vToken) {
    checkPairBracketsSpot(e, vToken, false);
}

function boundedPairBracketsSpotReach(env e, address vToken, bool caching) {
    address asset = assetOf(vToken);
    require cachingEnabled(asset) == caching; // selects the caching setting this instance covers
    requireEmptyCache(asset);
    requireValidConfig(asset);
    uint256 collateral;
    uint256 debt;
    collateral, debt = getBoundedPrices(e, vToken);
    satisfy collateral < spotOf(asset) || debt > spotOf(asset);
}

rule boundedPairBracketsSpotCachingOnSatisfy(env e, address vToken) {
    boundedPairBracketsSpotReach(e, vToken, true);
}

rule boundedPairBracketsSpotCachingOffSatisfy(env e, address vToken) {
    boundedPairBracketsSpotReach(e, vToken, false);
}

/// With caching on, a later call in the same transaction returns the cached pair even after spot moved
rule laterCallReturnsCachedPairCachingOn(env e1, env e2, address vToken, uint256 newSpot) {
    address asset = assetOf(vToken);
    require cachingEnabled(asset); // the caching on half of this property
    requireEmptyCache(asset);
    requireValidConfig(asset);
    requireLiveSpot(asset);

    uint256 collateral1;
    uint256 debt1;
    collateral1, debt1 = getBoundedPrices(e1, vToken);

    sourcePriceG[RESILIENT_ORACLE()][asset] = newSpot;

    uint256 collateral2;
    uint256 debt2;
    collateral2, debt2 = getBoundedPrices(e2, vToken);

    assert collateral2 == collateral1 && debt2 == debt1;
}

rule laterCallReturnsCachedPairCachingOnSatisfy(env e1, env e2, address vToken, uint256 newSpot) {
    address asset = assetOf(vToken);
    require cachingEnabled(asset); // the caching on half of this property
    requireEmptyCache(asset);
    requireValidConfig(asset);
    requireLiveSpot(asset);
    uint256 spot1 = spotOf(asset);
    uint256 collateral1;
    uint256 debt1;
    collateral1, debt1 = getBoundedPrices(e1, vToken);
    sourcePriceG[RESILIENT_ORACLE()][asset] = newSpot;
    uint256 collateral2;
    uint256 debt2;
    collateral2, debt2 = getBoundedPrices(e2, vToken);
    satisfy newSpot != spot1 && collateral2 > newSpot;
}

/// With caching off, a later call reads the new spot and brackets it
rule laterCallReadsNewSpotCachingOff(env e1, env e2, address vToken, uint256 newSpot) {
    address asset = assetOf(vToken);
    require !cachingEnabled(asset); // the caching off half of this property
    requireEmptyCache(asset);
    requireValidConfig(asset);
    requireLiveSpot(asset);

    getBoundedPrices(e1, vToken);
    sourcePriceG[RESILIENT_ORACLE()][asset] = newSpot;

    uint256 collateral2;
    uint256 debt2;
    collateral2, debt2 = getBoundedPrices(e2, vToken);

    assert collateral2 <= newSpot && newSpot <= debt2;
}

rule laterCallReadsNewSpotCachingOffSatisfy(env e1, env e2, address vToken, uint256 newSpot) {
    address asset = assetOf(vToken);
    require !cachingEnabled(asset); // the caching off half of this property
    requireEmptyCache(asset);
    requireValidConfig(asset);
    requireLiveSpot(asset);
    uint256 collateral1;
    uint256 debt1;
    collateral1, debt1 = getBoundedPrices(e1, vToken);
    sourcePriceG[RESILIENT_ORACLE()][asset] = newSpot;
    uint256 collateral2;
    uint256 debt2;
    collateral2, debt2 = getBoundedPrices(e2, vToken);
    satisfy collateral2 != collateral1;
}

/// Both prices equal spot when the asset is uninitialized, bounding is off, or protection is neither on nor
/// triggered by this call. Checked in every protection state.
function checkSpotWhenUnprotected(env e, address vToken, bool caching) {
    address asset = assetOf(vToken);
    require cachingEnabled(asset) == caching; // selects the caching setting this instance covers
    requireEmptyCache(asset);
    requireValidConfig(asset);
    uint256 spot = spotOf(asset);
    bool initialized = configAsset(asset) != 0;
    bool bounded = isBoundedPricingEnabled(asset);
    bool protected0 = currentlyUsingProtectedPrice(asset);

    uint256 collateral;
    uint256 debt;
    collateral, debt = getBoundedPrices(e, vToken);
    bool protected1 = currentlyUsingProtectedPrice(asset);

    assert (!initialized || !bounded || (!protected0 && !protected1)) => (collateral == spot && debt == spot);
}

rule spotWhenUnprotectedCachingOn(env e, address vToken) {
    checkSpotWhenUnprotected(e, vToken, true);
}

rule spotWhenUnprotectedCachingOff(env e, address vToken) {
    checkSpotWhenUnprotected(e, vToken, false);
}

/// Protection already on: the bounded price differs from spot
function spotWhenUnprotectedProtectedReach(env e, address vToken, bool caching) {
    address asset = assetOf(vToken);
    require cachingEnabled(asset) == caching; // selects the caching setting this instance covers
    requireEmptyCache(asset);
    requireValidConfig(asset);
    require currentlyUsingProtectedPrice(asset); // selects the protection state this instance covers
    uint256 collateral;
    uint256 debt;
    collateral, debt = getBoundedPrices(e, vToken);
    satisfy collateral < spotOf(asset);
}

rule spotWhenUnprotectedCachingOnProtectedSatisfy(env e, address vToken) {
    spotWhenUnprotectedProtectedReach(e, vToken, true);
}

rule spotWhenUnprotectedCachingOffProtectedSatisfy(env e, address vToken) {
    spotWhenUnprotectedProtectedReach(e, vToken, false);
}

/// Protection off and not triggered: both prices equal spot
function spotWhenUnprotectedUnprotectedReach(env e, address vToken, bool caching) {
    address asset = assetOf(vToken);
    require cachingEnabled(asset) == caching; // selects the caching setting this instance covers
    requireEmptyCache(asset);
    requireValidConfig(asset);
    require isBoundedPricingEnabled(asset) && !currentlyUsingProtectedPrice(asset); // selects the protection state
    uint256 collateral;
    uint256 debt;
    collateral, debt = getBoundedPrices(e, vToken);
    satisfy !currentlyUsingProtectedPrice(asset) && collateral == spotOf(asset) && spotOf(asset) != 0;
}

rule spotWhenUnprotectedCachingOnSatisfy(env e, address vToken) {
    spotWhenUnprotectedUnprotectedReach(e, vToken, true);
}

rule spotWhenUnprotectedCachingOffSatisfy(env e, address vToken) {
    spotWhenUnprotectedUnprotectedReach(e, vToken, false);
}

/// While protection is on after the call, whether it was on before or this call turned it on, collateral is exactly the
/// stored min price and debt exactly the stored max price. Both are read after the call, once the window has widened
/// to spot. In any protection state, the two single getters return the same values from the same start state.
function checkProtectedPairIsWindow(env e, address vToken, bool caching) {
    address asset = assetOf(vToken);
    require cachingEnabled(asset) == caching; // selects the caching setting this instance covers
    requireEmptyCache(asset);
    requireValidConfig(asset);

    storage init = lastStorage;
    uint256 collateral;
    uint256 debt;
    collateral, debt = getBoundedPrices(e, vToken);
    bool protected1 = currentlyUsingProtectedPrice(asset);
    uint128 min1 = minPriceOf(asset);
    uint128 max1 = maxPriceOf(asset);
    uint256 collateralOnly = getBoundedCollateralPrice(e, vToken) at init;
    uint256 debtOnly = getBoundedDebtPrice(e, vToken) at init;

    assert protected1 => to_mathint(collateral) == to_mathint(min1) && to_mathint(debt) == to_mathint(max1);
    assert collateralOnly == collateral && debtOnly == debt;
}

rule protectedPairIsWindowCachingOn(env e, address vToken) {
    checkProtectedPairIsWindow(e, vToken, true);
}

rule protectedPairIsWindowCachingOff(env e, address vToken) {
    checkProtectedPairIsWindow(e, vToken, false);
}

/// Protection on with spot strictly inside the window, where both prices differ from spot
function protectedPairIsWindowReach(env e, address vToken, bool caching) {
    address asset = assetOf(vToken);
    require cachingEnabled(asset) == caching; // selects the caching setting this instance covers
    requireEmptyCache(asset);
    requireValidConfig(asset);
    uint256 collateral;
    uint256 debt;
    collateral, debt = getBoundedPrices(e, vToken);
    satisfy currentlyUsingProtectedPrice(asset) && collateral < spotOf(asset) && spotOf(asset) < debt;
}

rule protectedPairIsWindowCachingOnSatisfy(env e, address vToken) {
    protectedPairIsWindowReach(e, vToken, true);
}

rule protectedPairIsWindowCachingOffSatisfy(env e, address vToken) {
    protectedPairIsWindowReach(e, vToken, false);
}

/// In the same state, `getBoundedPricesView` returns what `getBoundedPrices` returns, and the two single view getters
/// return the matching half. `checkProtectedPairIsWindow` shows the same for the two single state changing getters.
function checkViewMatchesState(env e, address vToken, bool caching) {
    address asset = assetOf(vToken);
    require cachingEnabled(asset) == caching; // selects the caching setting this instance covers
    requireEmptyCache(asset);
    requireValidConfig(asset);
    requireLiveSpot(asset);

    uint256 collateralView;
    uint256 debtView;
    collateralView, debtView = getBoundedPricesView(e, vToken);
    uint256 collateralOnlyView = getBoundedCollateralPriceView(e, vToken);
    uint256 debtOnlyView = getBoundedDebtPriceView(e, vToken);
    uint256 collateralState;
    uint256 debtState;
    collateralState, debtState = getBoundedPrices(e, vToken);

    assert collateralView == collateralState && debtView == debtState;
    assert collateralOnlyView == collateralState && debtOnlyView == debtState;
}

function viewMatchesStateReach(env e, address vToken, bool caching) {
    address asset = assetOf(vToken);
    require cachingEnabled(asset) == caching; // selects the caching setting this instance covers
    requireEmptyCache(asset);
    requireValidConfig(asset);
    requireLiveSpot(asset);
    uint256 collateralView;
    uint256 debtView;
    collateralView, debtView = getBoundedPricesView(e, vToken);
    uint256 collateralState;
    uint256 debtState;
    collateralState, debtState = getBoundedPrices(e, vToken);
    satisfy collateralView == collateralState && collateralView < debtView;
}

rule viewMatchesStateChangingCachingOn(env e, address vToken) {
    checkViewMatchesState(e, vToken, true);
}

rule viewMatchesStateChangingCachingOnSatisfy(env e, address vToken) {
    viewMatchesStateReach(e, vToken, true);
}

rule viewMatchesStateChangingCachingOff(env e, address vToken) {
    checkViewMatchesState(e, vToken, false);
}

rule viewMatchesStateChangingCachingOffSatisfy(env e, address vToken) {
    viewMatchesStateReach(e, vToken, false);
}

/// With caching on and the cache filled by an earlier `updateProtectionState` in the same transaction, the three view
/// getters and the state changing pair getter all return the cached prices
rule viewMatchesStateChangingWarmCache(env e1, env e2, address vToken) {
    address asset = assetOf(vToken);
    require cachingEnabled(asset); // the warm cache case exists only with caching on
    requireEmptyCache(asset);
    requireValidConfig(asset);
    requireLiveSpot(asset);

    updateProtectionState(e1, vToken);
    uint256 collateral = cachedCollateralPrice(asset);
    uint256 debt = cachedDebtPrice(asset);

    uint256 collateralView;
    uint256 debtView;
    collateralView, debtView = getBoundedPricesView(e2, vToken);
    uint256 collateralOnlyView = getBoundedCollateralPriceView(e2, vToken);
    uint256 debtOnlyView = getBoundedDebtPriceView(e2, vToken);
    uint256 collateralState;
    uint256 debtState;
    collateralState, debtState = getBoundedPrices(e2, vToken);

    assert collateralView == collateral && debtView == debt;
    assert collateralOnlyView == collateral && debtOnlyView == debt;
    assert collateralState == collateral && debtState == debt;
}

rule viewMatchesStateChangingWarmCacheSatisfy(env e1, env e2, address vToken) {
    address asset = assetOf(vToken);
    require cachingEnabled(asset); // the warm cache case exists only with caching on
    requireEmptyCache(asset);
    requireValidConfig(asset);
    requireLiveSpot(asset);
    updateProtectionState(e1, vToken);
    uint256 collateralView;
    uint256 debtView;
    collateralView, debtView = getBoundedPricesView(e2, vToken);
    satisfy collateralView != 0 && collateralView < debtView;
}

/// Reverts of the three state changing getters and the three view getters (:122 to :154, :188 to :215). With caching on
/// and both cached prices nonzero, they return the cache. Otherwise they revert exactly when the call carries value,
/// vToken is zero, a plain vToken's `underlying()` reverts, the spot read reverts, or bounding is on and spot exceeds
/// uint128.
/// `kind` picks the getter: 0 `getBoundedPrices`, 1 `getBoundedPricesView`, 2 `getBoundedCollateralPriceView`,
/// 3 `getBoundedCollateralPrice`, 4 `getBoundedDebtPrice`, any other value `getBoundedDebtPriceView`.
function callGetterWithRevert(env e, uint8 kind, address vToken) returns bool {
    if (kind == 0) {
        getBoundedPrices@withrevert(e, vToken);
        return lastReverted;
    } else if (kind == 1) {
        getBoundedPricesView@withrevert(e, vToken);
        return lastReverted;
    } else if (kind == 2) {
        getBoundedCollateralPriceView@withrevert(e, vToken);
        return lastReverted;
    } else if (kind == 3) {
        getBoundedCollateralPrice@withrevert(e, vToken);
        return lastReverted;
    } else if (kind == 4) {
        getBoundedDebtPrice@withrevert(e, vToken);
        return lastReverted;
    }
    getBoundedDebtPriceView@withrevert(e, vToken);
    return lastReverted;
}

rule boundedPriceGettersRevertExactly(env e, uint8 kind, address vToken) {
    address asset = assetOf(vToken);
    requireValidConfig(asset);
    requireSpotSourceHasCode();
    bool plainVToken = vToken != nativeMarket() && vToken != vai();
    // Listed vTokens are deployed; with no code the real `underlying()` read reverts, which the summary does not model
    require plainVToken && vToken != 0 => nativeCodesize[vToken] > 0;
    bool underlyingReverts = plainVToken && underlyingRevertsG[vToken];
    bool cacheHit = cachingEnabled(asset) && cachedCollateralPrice(asset) != 0 && cachedDebtPrice(asset) != 0;
    bool spotReverts = sourceRevertsG[RESILIENT_ORACLE()][asset];
    bool tooLarge = isBoundedPricingEnabled(asset) && spotOf(asset) > max_uint128;

    bool reverted = callGetterWithRevert(e, kind, vToken);

    assert reverted <=> (
        e.msg.value != 0 || vToken == 0 || underlyingReverts || (!cacheHit && (spotReverts || tooLarge))
    );
}

rule boundedPriceGettersRevertExactlySatisfy(env e, uint8 kind, address vToken) {
    address asset = assetOf(vToken);
    requireValidConfig(asset);
    bool reverted = callGetterWithRevert(e, kind, vToken);
    satisfy !reverted && isBoundedPricingEnabled(asset);
}
