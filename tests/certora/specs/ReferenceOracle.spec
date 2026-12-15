import "../helpers/ReferenceOracleSummaries.spec";

using ResilientOracleHarness as resilientOracle;
using DeviationBoundedOracleHarness as boundedOracle;

/*
 * `getPriceAssuming` is a state changing read for price monitoring. These rules show it writes only its own
 * transient price slots, never touches ResilientOracle or DeviationBoundedOracle storage, and changes no live price
 * while the ResilientOracle config does not route the asset to ReferenceOracle, directly or through a source that
 * reads it.
 * Scene: ReferenceOracle and DeviationBoundedOracle are both linked to the real ResilientOracle.
 * The `externalPrices` loop is unrolled 3 times (`loop_iter`), so these rules hold for arrays of 3 items or fewer.
 */

methods {
    function priceSlot(address) external returns (bytes32) envfree;
    function transientAt(bytes32) external returns (uint256) envfree;
    function owner() external returns (address) envfree;
    function pendingOwner() external returns (address) envfree;
    function oracles(address) external returns (address) envfree;

    function resilientOracle.cachedPrice(address) external returns (uint256) envfree;
    function resilientOracle.configAsset(address) external returns (address) envfree;
    function resilientOracle.configCachingEnabled(address) external returns (bool) envfree;
    function resilientOracle.getOracle(address, ResilientOracle.OracleRole) external returns (address, bool) envfree;
    function resilientOracle.getTokenConfig(address) external returns (ResilientOracle.TokenConfig) envfree;
    function resilientOracle.paused() external returns (bool) envfree;
    function resilientOracle.owner() external returns (address) envfree;
    function resilientOracle.pendingOwner() external returns (address) envfree;
    function resilientOracle.accessControlManager() external returns (address) envfree;

    function boundedOracle.cachedCollateralPrice(address) external returns (uint256) envfree;
    function boundedOracle.cachedDebtPrice(address) external returns (uint256) envfree;
    function boundedOracle.cachingEnabled(address) external returns (bool) envfree;
    function boundedOracle.isBoundedPricingEnabled(address) external returns (bool) envfree;
    function boundedOracle.currentlyUsingProtectedPrice(address) external returns (bool) envfree;
    function boundedOracle.owner() external returns (address) envfree;
    function boundedOracle.pendingOwner() external returns (address) envfree;
    function boundedOracle.accessControlManager() external returns (address) envfree;
    function boundedOracle.nativeMarket() external returns (address) envfree;
    function boundedOracle.vai() external returns (address) envfree;
    function boundedOracle.NATIVE_TOKEN_ADDR() external returns (address) envfree;
}

/// None of the three ResilientOracle sources (main, pivot, fallback) for `asset` is ReferenceOracle (the production
/// wiring)
function resilientAvoidsReference(address asset) returns bool {
    ResilientOracle.TokenConfig config = resilientOracle.getTokenConfig(asset);
    return config.oracles[0] != currentContract && config.oracles[1] != currentContract &&
        config.oracles[2] != currentContract;
}

/// Asset DeviationBoundedOracle prices for `vToken`, as its `_getUnderlyingAsset` resolves it
function boundedAssetOf(address vToken) returns address {
    if (vToken == boundedOracle.nativeMarket()) {
        return boundedOracle.NATIVE_TOKEN_ADDR();
    }
    if (vToken == boundedOracle.vai()) {
        return boundedOracle.vai();
    }
    return refUnderlyingG[vToken];
}

/// `getPriceAssuming` leaves every ResilientOracle and DeviationBoundedOracle storage slot, persistent and transient,
/// as it was, and leaves ReferenceOracle's own persistent config as it was
rule getPriceAssumingLeavesOracleStorage(
    env e,
    address asset,
    ReferenceOracle.ExternalPrice[] prices,
    address other,
    ResilientOracle.OracleRole role
) {
    storage init = lastStorage;

    uint256 roCache0 = resilientOracle.cachedPrice(other);
    address roAsset0 = resilientOracle.configAsset(other);
    bool roCaching0 = resilientOracle.configCachingEnabled(other);
    address roSource0;
    bool roEnabled0;
    roSource0, roEnabled0 = resilientOracle.getOracle(other, role);
    bool roPaused0 = resilientOracle.paused();
    address roOwner0 = resilientOracle.owner();
    address roPending0 = resilientOracle.pendingOwner();
    address roAcm0 = resilientOracle.accessControlManager();

    uint256 dboCollateral0 = boundedOracle.cachedCollateralPrice(other);
    uint256 dboDebt0 = boundedOracle.cachedDebtPrice(other);
    bool dboCaching0 = boundedOracle.cachingEnabled(other);
    bool dboBounded0 = boundedOracle.isBoundedPricingEnabled(other);
    bool dboProtected0 = boundedOracle.currentlyUsingProtectedPrice(other);
    address dboOwner0 = boundedOracle.owner();
    address dboPending0 = boundedOracle.pendingOwner();
    address dboAcm0 = boundedOracle.accessControlManager();

    address owner0 = owner();
    address pending0 = pendingOwner();
    address configured0 = oracles(other);

    getPriceAssuming(e, asset, prices);

    assert lastStorage[resilientOracle] == init[resilientOracle];
    assert lastStorage[boundedOracle] == init[boundedOracle];

    assert resilientOracle.cachedPrice(other) == roCache0;
    assert resilientOracle.configAsset(other) == roAsset0;
    assert resilientOracle.configCachingEnabled(other) == roCaching0;
    address roSource1;
    bool roEnabled1;
    roSource1, roEnabled1 = resilientOracle.getOracle(other, role);
    assert roSource1 == roSource0 && roEnabled1 == roEnabled0;
    assert resilientOracle.paused() == roPaused0;
    assert resilientOracle.owner() == roOwner0;
    assert resilientOracle.pendingOwner() == roPending0;
    assert resilientOracle.accessControlManager() == roAcm0;

    assert boundedOracle.cachedCollateralPrice(other) == dboCollateral0;
    assert boundedOracle.cachedDebtPrice(other) == dboDebt0;
    assert boundedOracle.cachingEnabled(other) == dboCaching0;
    assert boundedOracle.isBoundedPricingEnabled(other) == dboBounded0;
    assert boundedOracle.currentlyUsingProtectedPrice(other) == dboProtected0;
    assert boundedOracle.owner() == dboOwner0;
    assert boundedOracle.pendingOwner() == dboPending0;
    assert boundedOracle.accessControlManager() == dboAcm0;

    assert owner() == owner0;
    assert pendingOwner() == pending0;
    assert oracles(other) == configured0;
}

rule getPriceAssumingLeavesOracleStorageSatisfy(env e, address asset, ReferenceOracle.ExternalPrice[] prices) {
    uint256 price = getPriceAssuming(e, asset, prices);
    satisfy prices.length > 0 && price != 0;
}

/// `getPriceAssuming` writes transient storage only at `keccak256(abi.encode(PRICES_SLOT, a))` for an asset `a` in
/// its `externalPrices` argument
rule getPriceAssumingWritesOnlyPriceSlots(
    env e,
    address asset,
    ReferenceOracle.ExternalPrice[] prices,
    bytes32 slot
) {
    uint256 n = prices.length;
    // The loop is unrolled `loop_iter` (3) times; longer arrays are cut by the optimistic loop bound
    require n <= 3;
    bool isPriceKey = false;
    if (n > 0 && slot == priceSlot(prices[0].asset)) {
        isPriceKey = true;
    }
    if (n > 1 && slot == priceSlot(prices[1].asset)) {
        isPriceKey = true;
    }
    if (n > 2 && slot == priceSlot(prices[2].asset)) {
        isPriceKey = true;
    }
    uint256 value0 = transientAt(slot);

    getPriceAssuming(e, asset, prices);

    assert transientAt(slot) != value0 => isPriceKey;
}

rule getPriceAssumingWritesOnlyPriceSlotsSatisfy(env e, address asset, ReferenceOracle.ExternalPrice[] prices) {
    getPriceAssuming(e, asset, prices);
    satisfy prices.length == 1 && prices[0].price != 0 &&
        transientAt(priceSlot(prices[0].asset)) == prices[0].price;
}

/// While no ResilientOracle source for the read asset is ReferenceOracle, `getPriceAssuming` changes neither the
/// ResilientOracle `getPrice` result nor the DeviationBoundedOracle view prices in the same transaction (revert
/// status and value). Assumption: no live source reads ReferenceOracle indirectly either, as the `_Reference` Pendle
/// oracles do. The summary gives every other source a price that does not depend on ReferenceOracle.
rule getPriceAssumingLeavesLivePrices(
    env e,
    env eRead,
    address asset,
    ReferenceOracle.ExternalPrice[] prices,
    address other,
    address vToken
) {
    // Production wiring: ResilientOracle never routes these assets to ReferenceOracle
    require resilientAvoidsReference(other);
    require resilientAvoidsReference(boundedAssetOf(vToken));

    uint256 roPrice0 = resilientOracle.getPrice@withrevert(eRead, other);
    bool roReverted0 = lastReverted;
    uint256 collateral0;
    uint256 debt0;
    collateral0, debt0 = boundedOracle.getBoundedPricesView@withrevert(eRead, vToken);
    bool dboReverted0 = lastReverted;

    getPriceAssuming(e, asset, prices);

    uint256 roPrice1 = resilientOracle.getPrice@withrevert(eRead, other);
    bool roReverted1 = lastReverted;
    uint256 collateral1;
    uint256 debt1;
    collateral1, debt1 = boundedOracle.getBoundedPricesView@withrevert(eRead, vToken);
    bool dboReverted1 = lastReverted;

    assert roReverted1 == roReverted0;
    assert !roReverted0 => roPrice1 == roPrice0;
    assert dboReverted1 == dboReverted0;
    assert !dboReverted0 => collateral1 == collateral0 && debt1 == debt0;
}

rule getPriceAssumingLeavesLivePricesSatisfy(
    env e,
    env eRead,
    address asset,
    ReferenceOracle.ExternalPrice[] prices,
    address other
) {
    // Same production wiring as the rule above
    require resilientAvoidsReference(other);
    uint256 roPrice0 = resilientOracle.getPrice(eRead, other);
    getPriceAssuming(e, asset, prices);
    uint256 roPrice1 = resilientOracle.getPrice(eRead, other);
    satisfy prices.length > 0 && prices[0].asset == other && roPrice0 != 0 && roPrice1 == roPrice0;
}

/// The wiring condition above is needed: with ReferenceOracle as the ResilientOracle main source, an assumed price
/// does reach the live ResilientOracle result in the same transaction
rule resilientPointingAtReferenceSeesAssumedPrice(
    env e,
    env eRead,
    ReferenceOracle.ExternalPrice[] prices,
    address other
) {
    ResilientOracle.TokenConfig config = resilientOracle.getTokenConfig(other);
    // ReferenceOracle is the enabled main source for `other`
    require config.oracles[0] == currentContract && config.enableFlagsForOracles[0];
    uint256 roPrice0 = resilientOracle.getPrice(eRead, other);
    getPriceAssuming(e, other, prices);
    uint256 roPrice1 = resilientOracle.getPrice(eRead, other);
    satisfy roPrice1 != roPrice0;
}
