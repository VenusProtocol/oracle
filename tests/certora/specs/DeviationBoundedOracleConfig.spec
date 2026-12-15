import "../helpers/DeviationBoundedOracleCommon.spec";

/*
 * Per-asset configuration, protection flags and the asset list.
 * An asset is initialized when its stored `asset` field is nonzero (`_ensureInitialized`, DeviationBoundedOracle.sol:911).
 * Calls to `setTokenConfigs` and `syncPriceBoundsAndProtections` are checked with arrays of 3 items or fewer (loop_iter 3).
 */

/// Number of assets whose stored `asset` field is nonzero
ghost mathint initializedCountG {
    init_state axiom initializedCountG == 0;
}

hook Sstore assetProtectionConfig[KEY address a].asset address newAsset (address oldAsset) {
    initializedCountG = initializedCountG + (newAsset != 0 ? 1 : 0) - (oldAsset != 0 ? 1 : 0);
}

/// Every initialized asset keeps its own address as key, is not VAI, and has a valid window and valid parameters
/// (DeviationBoundedOracle.sol:563 to :586, :368 to :375)
invariant initializedAssetConfigIsValid(address a)
    configAsset(a) != 0 => (
        configAsset(a) == a && a != vai() &&
        minPriceOf(a) > 0 && minPriceOf(a) <= maxPriceOf(a) &&
        triggerThresholdOf(a) >= 5 * 10^16 && triggerThresholdOf(a) <= 5 * 10^17 &&
        resetThresholdOf(a) > 0 && resetThresholdOf(a) < triggerThresholdOf(a) &&
        cooldownOf(a) > 0
    )
    filtered { f -> !f.isView }
    {
        preserved {
            requireLiveSpot(a);
        }
    }

/// An asset that was never initialized holds no state, so no price call can act on it
invariant uninitializedAssetHasNoState(address a)
    configAsset(a) == 0 => (
        minPriceOf(a) == 0 && maxPriceOf(a) == 0 && !currentlyUsingProtectedPrice(a) &&
        !isBoundedPricingEnabled(a) && lastTriggeredAt(a) == 0 && !cachingEnabled(a) &&
        cooldownOf(a) == 0 && triggerThresholdOf(a) == 0 && resetThresholdOf(a) == 0
    )
    filtered { f -> !f.isView }

/// Protection is only on for an asset with bounded pricing on (:724, :402)
invariant protectionRequiresBoundedPricing(address a)
    currentlyUsingProtectedPrice(a) => isBoundedPricingEnabled(a)
    filtered { f -> !f.isView }

/// The trigger time is cleared whenever protection is off (:646, :647)
invariant triggerTimeClearedOutsideProtection(address a)
    !currentlyUsingProtectedPrice(a) => lastTriggeredAt(a) == 0
    filtered { f -> !f.isView }

/// The trigger time is never later than the current block time (:725)
invariant triggerTimeNotInFuture(uint256 nowTs, address a)
    to_mathint(lastTriggeredAt(a)) <= to_mathint(nowTs)
    filtered { f -> !f.isView }
    {
        preserved with (env e) {
            // Block time never decreases, so every call happens at or before the time the invariant is read at
            require e.block.timestamp <= nowTs;
        }
    }

/// Every listed asset is nonzero and initialized under its own key (:567, :588)
invariant listedAssetsAreInitialized(uint256 i)
    i < allAssetsLength() => (assetAt(i) != 0 && configAsset(assetAt(i)) == assetAt(i))
    filtered { f -> !f.isView }

/// No asset is listed twice
invariant listedAssetsAreDistinct(uint256 i, uint256 j)
    (i < j && j < allAssetsLength()) => assetAt(i) != assetAt(j)
    filtered { f -> !f.isView }
    {
        preserved {
            requireInvariant listedAssetsAreInitialized(i);
            requireInvariant listedAssetsAreInitialized(j);
        }
    }

/// The list is as long as the number of initialized assets. With the two invariants above, the list holds exactly the
/// initialized assets.
invariant listedCountMatchesInitialized()
    to_mathint(allAssetsLength()) == initializedCountG
    filtered { f -> !f.isView }

/// The asset list only grows, and entries already listed never change
rule assetListNeverShrinks(env e, method f, calldataarg args, uint256 i) {
    uint256 len0 = allAssetsLength();
    address entry0 = assetAt(i);
    f(e, args);
    assert allAssetsLength() >= len0;
    assert i < len0 => assetAt(i) == entry0;
}

/// The list grows while an entry already listed stays
rule assetListNeverShrinksSatisfy(env e, IDeviationBoundedOracle.TokenConfigInput cfg, uint256 i) {
    uint256 len0 = allAssetsLength();
    address entry0 = assetAt(i);
    setTokenConfig(e, cfg);
    satisfy allAssetsLength() > len0 && i < len0 && entry0 != 0 && assetAt(i) == entry0;
}

/// `setTokenConfig` runs once per asset, rejects VAI, seeds both bounds at spot with protection off, and stores every
/// value it is given (:555 to :592)
rule setTokenConfigInitializesOnce(env e, IDeviationBoundedOracle.TokenConfigInput cfg) {
    address a = cfg.asset;
    bool initialized0 = configAsset(a) != 0;
    uint256 spot = spotOf(a);

    setTokenConfig@withrevert(e, cfg);
    bool reverted = lastReverted;

    assert initialized0 => reverted;
    assert a == vai() => reverted;
    assert !reverted => (
        configAsset(a) == a &&
        to_mathint(minPriceOf(a)) == to_mathint(spot) && to_mathint(maxPriceOf(a)) == to_mathint(spot) &&
        !currentlyUsingProtectedPrice(a) && lastTriggeredAt(a) == 0
    );
    assert !reverted => (
        cooldownOf(a) == cfg.cooldownPeriod &&
        to_mathint(triggerThresholdOf(a)) == to_mathint(cfg.triggerThreshold) &&
        to_mathint(resetThresholdOf(a)) == to_mathint(cfg.resetThreshold) &&
        isBoundedPricingEnabled(a) == cfg.enableBoundedPricing && cachingEnabled(a) == cfg.enableCaching
    );
}

rule setTokenConfigInitializesOnceSatisfy(env e, IDeviationBoundedOracle.TokenConfigInput cfg) {
    setTokenConfig@withrevert(e, cfg);
    satisfy !lastReverted;
}

function storedMatches(IDeviationBoundedOracle.TokenConfigInput cfg) returns bool {
    address a = cfg.asset;
    return configAsset(a) == a
        && cooldownOf(a) == cfg.cooldownPeriod
        && to_mathint(triggerThresholdOf(a)) == to_mathint(cfg.triggerThreshold)
        && to_mathint(resetThresholdOf(a)) == to_mathint(cfg.resetThreshold)
        && isBoundedPricingEnabled(a) == cfg.enableBoundedPricing
        && cachingEnabled(a) == cfg.enableCaching;
}

/// A `setTokenConfigs` call with two entries stores every value of both, and succeeds only for two different assets
/// because each asset is set up once (:321 to :337)
rule setTokenConfigsStoresEveryEntry(env e, IDeviationBoundedOracle.TokenConfigInput[] cfgs) {
    require cfgs.length == 2; // two entries show that the loop reaches each one
    setTokenConfigs(e, cfgs);
    assert cfgs[0].asset != cfgs[1].asset;
    assert storedMatches(cfgs[0]);
    assert storedMatches(cfgs[1]);
}

rule setTokenConfigsStoresEveryEntrySatisfy(env e, IDeviationBoundedOracle.TokenConfigInput[] cfgs) {
    require cfgs.length == 2;
    setTokenConfigs(e, cfgs);
    satisfy cfgs[0].triggerThreshold != cfgs[1].triggerThreshold
        && cfgs[0].enableBoundedPricing != cfgs[1].enableBoundedPricing;
}

/// Turning bounded pricing off reverts while protection is on (:402)
rule disablingBoundedPricingRevertsWhileProtected(env e, address a) {
    bool protected0 = currentlyUsingProtectedPrice(a);
    setAssetBoundedPricingEnabled@withrevert(e, a, false);
    assert protected0 => lastReverted;
}

/// The same caller turns bounding off for an unprotected asset, then reverts on a protected one
rule disablingBoundedPricingRevertsWhileProtectedSatisfy(env e, address a, address unprotected) {
    bool bounded0 = isBoundedPricingEnabled(unprotected);
    setAssetBoundedPricingEnabled(e, unprotected, false);
    bool protected0 = currentlyUsingProtectedPrice(a);
    setAssetBoundedPricingEnabled@withrevert(e, a, false);
    satisfy lastReverted && bounded0 && protected0 && a != 0 && configAsset(a) == a;
}

/// Turning bounded pricing on resets both bounds to spot (:409 to :413)
rule enablingBoundedPricingResetsWindowToSpot(env e, address a) {
    require !isBoundedPricingEnabled(a); // the rule is about turning it on from off
    uint256 spot = spotOf(a);
    setAssetBoundedPricingEnabled(e, a, true);
    assert to_mathint(minPriceOf(a)) == to_mathint(spot) && to_mathint(maxPriceOf(a)) == to_mathint(spot);
    assert isBoundedPricingEnabled(a);
}

rule enablingBoundedPricingResetsWindowToSpotSatisfy(env e, address a) {
    require !isBoundedPricingEnabled(a); // the rule is about turning it on from off
    uint128 min0 = minPriceOf(a);
    setAssetBoundedPricingEnabled(e, a, true);
    satisfy minPriceOf(a) != min0;
}

/// Reachability of each invariant's constrained state for a nonzero asset, one companion per invariant

rule initializedAssetConfigIsValidSatisfy(env e, IDeviationBoundedOracle.TokenConfigInput cfg) {
    address a = cfg.asset;
    setTokenConfig(e, cfg);
    satisfy a != 0 && configAsset(a) == a && minPriceOf(a) > 0 && cooldownOf(a) > 0;
}

rule uninitializedAssetHasNoStateSatisfy(env e, IDeviationBoundedOracle.TokenConfigInput cfg, address a) {
    setTokenConfig(e, cfg);
    satisfy a != 0 && a != cfg.asset && configAsset(a) == 0 && minPriceOf(a) == 0 && !isBoundedPricingEnabled(a);
}

rule protectionRequiresBoundedPricingSatisfy(env e, uint8 kind, address vToken) {
    address a = assetOf(vToken);
    bool protected0 = currentlyUsingProtectedPrice(a);
    callStatePricing(e, kind, vToken);
    satisfy a != 0 && !protected0 && currentlyUsingProtectedPrice(a) && isBoundedPricingEnabled(a);
}

rule triggerTimeClearedOutsideProtectionSatisfy(env e, address a) {
    bool protected0 = currentlyUsingProtectedPrice(a);
    exitProtectionMode(e, a);
    satisfy a != 0 && protected0 && !currentlyUsingProtectedPrice(a) && lastTriggeredAt(a) == 0;
}

rule triggerTimeNotInFutureSatisfy(env e, uint8 kind, address vToken) {
    address a = assetOf(vToken);
    callStatePricing(e, kind, vToken);
    satisfy a != 0 && lastTriggeredAt(a) != 0 && to_mathint(lastTriggeredAt(a)) <= to_mathint(e.block.timestamp);
}

rule listedAssetsAreInitializedSatisfy(env e, IDeviationBoundedOracle.TokenConfigInput cfg, uint256 i) {
    setTokenConfig(e, cfg);
    satisfy i < allAssetsLength() && assetAt(i) == cfg.asset && cfg.asset != 0 && configAsset(cfg.asset) == cfg.asset;
}

rule listedAssetsAreDistinctSatisfy(env e, IDeviationBoundedOracle.TokenConfigInput cfg) {
    setTokenConfig(e, cfg);
    uint256 len = allAssetsLength();
    satisfy len >= 2 && assetAt(assert_uint256(len - 1)) == cfg.asset && cfg.asset != 0 &&
        assetAt(assert_uint256(len - 2)) != 0 && assetAt(assert_uint256(len - 2)) != cfg.asset;
}

rule listedCountMatchesInitializedSatisfy(env e, IDeviationBoundedOracle.TokenConfigInput cfg) {
    setTokenConfig(e, cfg);
    satisfy cfg.asset != 0 && allAssetsLength() > 0 && to_mathint(allAssetsLength()) == initializedCountG;
}

/// A successful `setThresholds` stores both thresholds and changes no other field of the asset (:368 to :386)
rule setThresholdsSetsOnlyThresholds(env e, address a, uint256 trigger, uint256 reset) {
    uint128 min0 = minPriceOf(a);
    uint128 max0 = maxPriceOf(a);
    bool protected0 = currentlyUsingProtectedPrice(a);
    bool bounded0 = isBoundedPricingEnabled(a);
    bool caching0 = cachingEnabled(a);
    uint64 last0 = lastTriggeredAt(a);
    uint64 cooldown0 = cooldownOf(a);

    setThresholds(e, a, trigger, reset);

    assert to_mathint(triggerThresholdOf(a)) == to_mathint(trigger) && to_mathint(resetThresholdOf(a)) == to_mathint(reset);
    assert minPriceOf(a) == min0 && maxPriceOf(a) == max0 && cooldownOf(a) == cooldown0;
    assert currentlyUsingProtectedPrice(a) == protected0 && lastTriggeredAt(a) == last0;
    assert isBoundedPricingEnabled(a) == bounded0 && cachingEnabled(a) == caching0;
}

rule setThresholdsSetsOnlyThresholdsSatisfy(env e, address a, uint256 trigger, uint256 reset) {
    uint128 trigger0 = triggerThresholdOf(a);
    setThresholds(e, a, trigger, reset);
    satisfy to_mathint(trigger) != to_mathint(trigger0);
}

/// A successful `setCooldownPeriod` stores the new cooldown and changes no other field of the asset (:346 to :354)
rule setCooldownPeriodSetsOnlyCooldown(env e, address a, uint64 cooldown) {
    uint128 min0 = minPriceOf(a);
    uint128 max0 = maxPriceOf(a);
    bool protected0 = currentlyUsingProtectedPrice(a);
    bool bounded0 = isBoundedPricingEnabled(a);
    bool caching0 = cachingEnabled(a);
    uint64 last0 = lastTriggeredAt(a);
    uint128 trigger0 = triggerThresholdOf(a);
    uint128 reset0 = resetThresholdOf(a);

    setCooldownPeriod(e, a, cooldown);

    assert cooldownOf(a) == cooldown;
    assert minPriceOf(a) == min0 && maxPriceOf(a) == max0;
    assert triggerThresholdOf(a) == trigger0 && resetThresholdOf(a) == reset0;
    assert currentlyUsingProtectedPrice(a) == protected0 && lastTriggeredAt(a) == last0;
    assert isBoundedPricingEnabled(a) == bounded0 && cachingEnabled(a) == caching0;
}

rule setCooldownPeriodSetsOnlyCooldownSatisfy(env e, address a, uint64 cooldown) {
    uint64 cooldown0 = cooldownOf(a);
    setCooldownPeriod(e, a, cooldown);
    satisfy cooldown != cooldown0;
}

/// A successful `setCachingEnabled` stores the flag and changes no other field of the asset (:430 to :435)
rule setCachingEnabledSetsOnlyFlag(env e, address a, bool enabled) {
    uint128 min0 = minPriceOf(a);
    uint128 max0 = maxPriceOf(a);
    bool protected0 = currentlyUsingProtectedPrice(a);
    bool bounded0 = isBoundedPricingEnabled(a);
    uint64 last0 = lastTriggeredAt(a);
    uint64 cooldown0 = cooldownOf(a);
    uint128 trigger0 = triggerThresholdOf(a);
    uint128 reset0 = resetThresholdOf(a);

    setCachingEnabled(e, a, enabled);

    assert cachingEnabled(a) == enabled;
    assert minPriceOf(a) == min0 && maxPriceOf(a) == max0 && cooldownOf(a) == cooldown0;
    assert triggerThresholdOf(a) == trigger0 && resetThresholdOf(a) == reset0;
    assert currentlyUsingProtectedPrice(a) == protected0 && lastTriggeredAt(a) == last0;
    assert isBoundedPricingEnabled(a) == bounded0;
}

rule setCachingEnabledSetsOnlyFlagSatisfy(env e, address a, bool enabled) {
    bool caching0 = cachingEnabled(a);
    setCachingEnabled(e, a, enabled);
    satisfy enabled != caching0;
}
