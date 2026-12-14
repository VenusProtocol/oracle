import "../helpers/AcmSummary.spec";
import "../helpers/SourceSummaries.spec";

/*
 * Pipeline check on the DeviationBoundedOracle harness: with caching on, its two transient cache slots hold the pair
 * a state changing read returns.
 */

methods {
    function cachedCollateralPrice(address) external returns (uint256) envfree;
    function cachedDebtPrice(address) external returns (uint256) envfree;
    function cachingEnabled(address) external returns (bool) envfree;
}

/// With caching on, `getBoundedPrices` caches the pair it returns
rule boundedPricesAreCached(env e, address vToken) {
    address asset = underlyingG[vToken];
    // Only a plain vToken: the native market and VAI map to fixed assets, not to `underlying()`
    require vToken != nativeMarket(e) && vToken != vai(e);
    // The property is about the caching on setting; with caching off nothing is written
    require cachingEnabled(asset);
    uint256 collateralPrice;
    uint256 debtPrice;
    collateralPrice, debtPrice = getBoundedPrices(e, vToken);
    assert cachedCollateralPrice(asset) == collateralPrice && cachedDebtPrice(asset) == debtPrice;
}

rule boundedPricesAreCachedSatisfy(env e, address vToken) {
    address asset = underlyingG[vToken];
    require vToken != nativeMarket(e) && vToken != vai(e); // plain vToken, as in the main rule
    require cachingEnabled(asset); // caching on, as in the main rule
    uint256 collateralPrice;
    uint256 debtPrice;
    collateralPrice, debtPrice = getBoundedPrices(e, vToken);
    satisfy collateralPrice != 0 && cachedCollateralPrice(asset) != 0;
}
