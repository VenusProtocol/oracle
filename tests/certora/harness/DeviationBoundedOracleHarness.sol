// SPDX-License-Identifier: BSD-3-Clause
pragma solidity 0.8.25;

import { DeviationBoundedOracle } from "../../../contracts/DeviationBoundedOracle.sol";
import { ResilientOracleInterface } from "../../../contracts/interfaces/OracleInterface.sol";
import { Transient } from "../../../contracts/lib/Transient.sol";

/// @dev Exposes the raw transient price cache, whatever the caching flag. No behaviour change.
contract DeviationBoundedOracleHarness is DeviationBoundedOracle {
    constructor(
        ResilientOracleInterface resilientOracle_,
        address nativeMarketAddress,
        address vaiAddress
    ) DeviationBoundedOracle(resilientOracle_, nativeMarketAddress, vaiAddress) {}

    function cachedCollateralPrice(address asset) external view returns (uint256) {
        return Transient.readCachedPrice(COLLATERAL_PRICE_CACHE_SLOT, asset);
    }

    function cachedDebtPrice(address asset) external view returns (uint256) {
        return Transient.readCachedPrice(DEBT_PRICE_CACHE_SLOT, asset);
    }

    function cachingEnabled(address asset) external view returns (bool) {
        return assetProtectionConfig[asset].cachingEnabled;
    }
}
