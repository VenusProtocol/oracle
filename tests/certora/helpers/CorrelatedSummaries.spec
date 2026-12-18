/*
 * `updateAssetPrice(asset)` on the Resilient Oracle, called by `CorrelatedTokenOracle.updateSnapshot` with no `try`.
 * It may revert (`updateAssetPriceRevertsG[oracle]`) and changes no state of the correlated oracle. Each call records
 * the oracle and asset it was made with, so rules can check the underlying price was refreshed.
 */

methods {
    function _.updateAssetPrice(address asset) external => updateAssetPriceCVL(calledContract, asset) expect void;
}

persistent ghost mapping(address => bool) updateAssetPriceRevertsG;
ghost bool updateAssetPriceCalledG;
ghost address updateAssetPriceOracleG;
ghost address updateAssetPriceAssetG;

function updateAssetPriceCVL(address oracle, address asset) {
    if (updateAssetPriceRevertsG[oracle]) {
        revert("update asset price failed");
    }
    updateAssetPriceCalledG = true;
    updateAssetPriceOracleG = oracle;
    updateAssetPriceAssetG = asset;
}
