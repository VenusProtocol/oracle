import "../helpers/AcmSummary.spec";
import "../helpers/SourceSummaries.spec";

/*
 * Shared declarations for the DeviationBoundedOracle specs. Spot is the free value the price source summary returns
 * for (RESILIENT_ORACLE, asset); a vToken maps to its asset as `_getUnderlyingAsset` does (DeviationBoundedOracle.sol:895).
 */

methods {
    function RESILIENT_ORACLE() external returns (address) envfree;
    function nativeMarket() external returns (address) envfree;
    function vai() external returns (address) envfree;
    function NATIVE_TOKEN_ADDR() external returns (address) envfree;
    function owner() external returns (address) envfree;
    function pendingOwner() external returns (address) envfree;
    function accessControlManager() external returns (address) envfree;
    function isBoundedPricingEnabled(address) external returns (bool) envfree;
    function currentlyUsingProtectedPrice(address) external returns (bool) envfree;
    function cachedCollateralPrice(address) external returns (uint256) envfree;
    function cachedDebtPrice(address) external returns (uint256) envfree;
    function cachingEnabled(address) external returns (bool) envfree;
    function configAsset(address) external returns (address) envfree;
    function minPriceOf(address) external returns (uint128) envfree;
    function maxPriceOf(address) external returns (uint128) envfree;
    function lastTriggeredAt(address) external returns (uint64) envfree;
    function cooldownOf(address) external returns (uint64) envfree;
    function triggerThresholdOf(address) external returns (uint128) envfree;
    function resetThresholdOf(address) external returns (uint128) envfree;
    function allAssetsLength() external returns (uint256) envfree;
    function assetAt(uint256) external returns (address) envfree;
    function exceedsDeviationThreshold(uint256, uint128, uint128, uint256) external returns (bool) envfree;
    function computePriceBoundRatio(uint128, uint128) external returns (uint256) envfree;
}

definition isStatePricing(method f) returns bool =
    f.selector == sig:getBoundedCollateralPrice(address).selector ||
    f.selector == sig:getBoundedDebtPrice(address).selector ||
    f.selector == sig:getBoundedPrices(address).selector ||
    f.selector == sig:updateProtectionState(address).selector;

definition isKeeperExit(method f) returns bool =
    f.selector == sig:exitProtectionMode(address).selector ||
    f.selector == sig:syncPriceBoundsAndProtections(IDeviationBoundedOracle.KeeperActionItem[]).selector;

function assetOf(address vToken) returns address {
    if (vToken == nativeMarket()) {
        return NATIVE_TOKEN_ADDR();
    }
    if (vToken == vai()) {
        return vai();
    }
    return underlyingG[vToken];
}

function spotOf(address asset) returns uint256 {
    return sourcePriceG[RESILIENT_ORACLE()][asset];
}

/// Calls one of the four state changing price functions, picked by `kind`
function callStatePricing(env e, uint8 kind, address vToken) {
    if (kind == 0) {
        getBoundedCollateralPrice(e, vToken);
    } else if (kind == 1) {
        getBoundedDebtPrice(e, vToken);
    } else if (kind == 2) {
        getBoundedPrices(e, vToken);
    } else {
        updateProtectionState(e, vToken);
    }
}

function requireLiveSpot(address asset) {
    // ResilientOracle.getPrice never returns 0: it reverts with "invalid resilient oracle price" (ResilientOracle.sol:406)
    require spotOf(asset) != 0;
}

function requireEmptyCache(address asset) {
    // A transaction starts with empty transient storage (EIP-1153), and each rule models one transaction
    require cachedCollateralPrice(asset) == 0 && cachedDebtPrice(asset) == 0;
}

/// The state every asset keeps, proved as invariants in DeviationBoundedOracleConfig.spec
function requireValidConfig(address asset) {
    // initializedAssetConfigIsValid
    require configAsset(asset) != 0 => (
        configAsset(asset) == asset && asset != vai() &&
        minPriceOf(asset) > 0 && minPriceOf(asset) <= maxPriceOf(asset) &&
        triggerThresholdOf(asset) >= 5 * 10^16 && triggerThresholdOf(asset) <= 5 * 10^17 &&
        resetThresholdOf(asset) > 0 && resetThresholdOf(asset) < triggerThresholdOf(asset) &&
        cooldownOf(asset) > 0
    );
    // uninitializedAssetHasNoState
    require configAsset(asset) == 0 => (
        minPriceOf(asset) == 0 && maxPriceOf(asset) == 0 && !currentlyUsingProtectedPrice(asset) &&
        !isBoundedPricingEnabled(asset) && lastTriggeredAt(asset) == 0 && !cachingEnabled(asset) &&
        cooldownOf(asset) == 0 && triggerThresholdOf(asset) == 0 && resetThresholdOf(asset) == 0
    );
    // protectionRequiresBoundedPricing
    require currentlyUsingProtectedPrice(asset) => isBoundedPricingEnabled(asset);
    // triggerTimeClearedOutsideProtection
    require !currentlyUsingProtectedPrice(asset) => lastTriggeredAt(asset) == 0;
}

function requireLiveAcm() {
    // `initialize` and `setAccessControlManager` reject a zero ACM, so a live proxy always has one
    require accessControlManager() != 0;
}

function requireSpotSourceHasCode() {
    // The ResilientOracle is deployed; with no code the real read reverts on the return decode, which the summary does
    // not model
    require nativeCodesize[RESILIENT_ORACLE()] > 0;
}
