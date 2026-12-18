// SPDX-License-Identifier: BSD-3-Clause
pragma solidity 0.8.25;

import { ReferenceOracle } from "../../../contracts/ReferenceOracle.sol";
import { ResilientOracleInterface } from "../../../contracts/interfaces/OracleInterface.sol";

/// @dev Exposes the external price slot key and raw transient storage reads. No behaviour change.
contract ReferenceOracleHarness is ReferenceOracle {
    constructor(ResilientOracleInterface resilientOracle) ReferenceOracle(resilientOracle) {}

    /// @dev Transient key that `getPriceAssuming` uses for `asset`
    function priceSlot(address asset) external pure returns (bytes32) {
        return keccak256(abi.encode(PRICES_SLOT, asset));
    }

    /// @dev Initializable version, 0 before `initialize` runs
    function initializedVersion() external view returns (uint8) {
        return _getInitializedVersion();
    }

    /// @dev Transient word of this contract at any key
    function transientAt(bytes32 slot) external view returns (uint256 value) {
        // solhint-disable-next-line no-inline-assembly
        assembly ("memory-safe") {
            value := tload(slot)
        }
    }
}
