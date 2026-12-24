// SPDX-License-Identifier: BSD-3-Clause
pragma solidity 0.8.25;

import { DeviationBoundedOracleHarness } from "./DeviationBoundedOracleHarness.sol";
import { ResilientOracleInterface } from "../../../contracts/interfaces/OracleInterface.sol";

/// @dev Per-field state getters and the two pure formulas of DeviationBoundedOracle. No behaviour change.
contract DeviationBoundedOracleStateHarness is DeviationBoundedOracleHarness {
    constructor(
        ResilientOracleInterface resilientOracle_,
        address nativeMarketAddress,
        address vaiAddress
    ) DeviationBoundedOracleHarness(resilientOracle_, nativeMarketAddress, vaiAddress) {}

    function configAsset(address asset) external view returns (address) {
        return assetProtectionConfig[asset].asset;
    }

    function minPriceOf(address asset) external view returns (uint128) {
        return assetProtectionConfig[asset].minPrice;
    }

    function maxPriceOf(address asset) external view returns (uint128) {
        return assetProtectionConfig[asset].maxPrice;
    }

    function lastTriggeredAt(address asset) external view returns (uint64) {
        return assetProtectionConfig[asset].lastProtectionTriggeredAt;
    }

    function cooldownOf(address asset) external view returns (uint64) {
        return assetProtectionConfig[asset].cooldownPeriod;
    }

    function triggerThresholdOf(address asset) external view returns (uint128) {
        return assetProtectionConfig[asset].triggerThreshold;
    }

    function resetThresholdOf(address asset) external view returns (uint128) {
        return assetProtectionConfig[asset].resetThreshold;
    }

    function allAssetsLength() external view returns (uint256) {
        return allAssets.length;
    }

    /// @dev Returns address(0) past the end instead of reverting, so specs can read any index
    function assetAt(uint256 index) external view returns (address) {
        return index < allAssets.length ? allAssets[index] : address(0);
    }

    function exceedsDeviationThreshold(
        uint256 spot,
        uint128 minPrice,
        uint128 maxPrice,
        uint256 threshold
    ) external pure returns (bool) {
        return _exceedsDeviationThreshold(spot, minPrice, maxPrice, threshold);
    }

    function computePriceBoundRatio(uint128 minPrice, uint128 maxPrice) external pure returns (uint256) {
        return _computePriceBoundRatio(minPrice, maxPrice);
    }
}
