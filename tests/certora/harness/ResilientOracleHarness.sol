// SPDX-License-Identifier: BSD-3-Clause
pragma solidity 0.8.25;

import { ResilientOracle } from "../../../contracts/ResilientOracle.sol";
import { BoundValidatorInterface } from "../../../contracts/interfaces/OracleInterface.sol";
import { Transient } from "../../../contracts/lib/Transient.sol";

/// @dev Exposes the private token config fields and the transient price cache. No behaviour change.
contract ResilientOracleHarness is ResilientOracle {
    constructor(
        address nativeMarketAddress,
        address vaiAddress,
        BoundValidatorInterface boundValidator_
    ) ResilientOracle(nativeMarketAddress, vaiAddress, boundValidator_) {}

    function cachedPrice(address asset) external view returns (uint256) {
        return Transient.readCachedPrice(CACHE_SLOT, asset);
    }

    /// @dev `tokenConfigs` is private, so these read its slots directly. A `this.getTokenConfig` self-call is
    /// left unresolved by the Prover and returns unconstrained values. Slots from `solc --storage-layout`:
    /// `tokenConfigs` at slot 251; in the struct, `asset` at +0 and `cachingEnabled` at +5.
    function configAsset(address asset) external view returns (address value) {
        bytes32 base = _tokenConfigSlot(asset);
        assembly {
            value := and(sload(base), 0xffffffffffffffffffffffffffffffffffffffff)
        }
    }

    function configCachingEnabled(address asset) external view returns (bool value) {
        bytes32 base = _tokenConfigSlot(asset);
        assembly {
            value := and(sload(add(base, 5)), 0xff)
        }
    }

    /// @dev Flat-argument entry to `setTokenConfig`. The Prover mis-encodes a CVL struct that holds fixed-size arrays,
    /// so rules that need each field as a free variable call this instead.
    function setTokenConfigFlat(
        address asset,
        address mainOracle,
        address pivotOracle,
        address fallbackOracle,
        bool mainEnabled,
        bool pivotEnabled,
        bool fallbackEnabled,
        bool cachingEnabled
    ) external {
        setTokenConfig(
            TokenConfig(
                asset,
                [mainOracle, pivotOracle, fallbackOracle],
                [mainEnabled, pivotEnabled, fallbackEnabled],
                cachingEnabled
            )
        );
    }

    function _tokenConfigSlot(address asset) private pure returns (bytes32) {
        return keccak256(abi.encode(asset, uint256(251)));
    }
}
