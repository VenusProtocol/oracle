/*
 * Summaries for the scene ReferenceOracle + ResilientOracle + DeviationBoundedOracle.
 *
 * The shared source summary replaces every `getPrice` call, including the linked calls into the real
 * ResilientOracle. Here the external summaries apply only to calls whose target the Prover cannot resolve, so
 * ReferenceOracle and DeviationBoundedOracle run the real ResilientOracle code.
 *
 * - `getPrice(asset)` on an unresolved oracle returns `refSourcePriceG[oracle][asset]` or reverts when
 *   `refSourceRevertsG[oracle][asset]` is set (feeds and oracles are trusted, fixed within one rule). When the
 *   target address is the ReferenceOracle itself, the real ReferenceOracle `getPrice` answers instead, so a
 *   ResilientOracle config that points at ReferenceOracle sees its transient prices, as on chain.
 * - A call through `oracles[asset]` is never resolved statically, so it takes this ghost price even when
 *   `oracles[asset]` holds the linked ResilientOracle address; only `RESILIENT_ORACLE` (an immutable) is linked.
 * - `validatePriceWithAnchorPrice` answers from a free flag per (validator, asset, reported, anchor).
 * - `underlying()` on a vToken returns `refUnderlyingG[vToken]`.
 */

methods {
    function _.getPrice(address asset) external => refSourcePriceCVL(calledContract, asset) expect uint256 UNRESOLVED;
    function _.validatePriceWithAnchorPrice(address asset, uint256 reported, uint256 anchor) external
        => refBoundValidG[calledContract][asset][reported][anchor] expect bool UNRESOLVED;
    function _.underlying() external => refUnderlyingG[calledContract] expect address UNRESOLVED;
}

persistent ghost mapping(address => mapping(address => uint256)) refSourcePriceG;
persistent ghost mapping(address => mapping(address => bool)) refSourceRevertsG;
persistent ghost mapping(address => mapping(address => mapping(uint256 => mapping(uint256 => bool)))) refBoundValidG;
persistent ghost mapping(address => address) refUnderlyingG;

function refSourcePriceCVL(address oracle, address asset) returns uint256 {
    if (oracle == currentContract) {
        // A source that points back at ReferenceOracle re-enters its real `getPrice`; a loop of such calls is cut
        // after one level by `optimistic_summary_recursion`, so a self-loop config has no modelled price
        env e;
        // A view call carries no value
        require e.msg.value == 0;
        return currentContract.getPrice(e, asset);
    }
    if (refSourceRevertsG[oracle][asset]) {
        revert("source price failed");
    }
    return refSourcePriceG[oracle][asset];
}
