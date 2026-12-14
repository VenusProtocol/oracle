import "../helpers/ReferenceOracleSummaries.spec";

/*
 * Source order of ReferenceOracle `getPrice`. Scene: ReferenceOracle alone, so the `RESILIENT_ORACLE` call and the
 * configured oracle call both take the ghost source price.
 */

methods {
    function priceSlot(address) external returns (bytes32) envfree;
    function transientAt(bytes32) external returns (uint256) envfree;
    function oracles(address) external returns (address) envfree;
    function RESILIENT_ORACLE() external returns (address) envfree;
}

/// `getPrice(asset)` returns a nonzero transient price first, else the price of `oracles[asset]` when set, else the
/// price of `RESILIENT_ORACLE`; it reverts exactly when value is sent or the source it picks reverts
rule getPriceFollowsSourceOrder(env e, address asset) {
    uint256 assumed = transientAt(priceSlot(asset));
    address configured = oracles(asset);
    address source = configured != 0 ? configured : RESILIENT_ORACLE();
    // A source pointing back at ReferenceOracle is a self-loop config, which the recursion bound cuts (see helper)
    require source != currentContract;
    // A configured source is a deployed oracle; a call to an address with no code reverts on the return decode,
    // which the summary does not model
    require nativeCodesize[source] > 0;

    uint256 price = getPrice@withrevert(e, asset);
    bool reverted = lastReverted;

    assert reverted <=> (e.msg.value != 0 || (assumed == 0 && refSourceRevertsG[source][asset]));
    assert !reverted && assumed != 0 => price == assumed;
    assert !reverted && assumed == 0 => price == refSourcePriceG[source][asset];
}

rule getPriceFollowsSourceOrderSatisfy(env e, address asset) {
    uint256 price = getPrice@withrevert(e, asset);
    satisfy !lastReverted && transientAt(priceSlot(asset)) == 0 && oracles(asset) != 0 && price != 0;
}
