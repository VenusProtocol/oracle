import "../helpers/ReferenceOracleSummaries.spec";

/*
 * Source order of ReferenceOracle `getPrice` and `getPriceAssuming`. Scene: ReferenceOracle alone, so the `RESILIENT_ORACLE` call and the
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

/// `getPriceAssuming` returns the assumed price of `asset` when it is nonzero, else the price of `oracles[asset]` when
/// set, else the price of `RESILIENT_ORACLE`. The last entry for `asset` in the list wins; with no entry, a price
/// assumed earlier in the same transaction still applies. Checked for lists of 3 items or fewer (loop_iter 3).
rule getPriceAssumingReturnsAssumedPriceFirst(env e, address asset, ReferenceOracle.ExternalPrice[] prices) {
    uint256 n = prices.length;
    // The loop is unrolled `loop_iter` (3) times; longer arrays are cut by the optimistic loop bound
    require n <= 3;
    uint256 assumed0 = transientAt(priceSlot(asset));
    uint256 assumed1 = n > 0 && prices[0].asset == asset ? prices[0].price : assumed0;
    uint256 assumed2 = n > 1 && prices[1].asset == asset ? prices[1].price : assumed1;
    uint256 assumed = n > 2 && prices[2].asset == asset ? prices[2].price : assumed2;
    address configured = oracles(asset);
    address source = configured != 0 ? configured : RESILIENT_ORACLE();
    // A source pointing back at ReferenceOracle is a self-loop config, which the recursion bound cuts (see helper)
    require source != currentContract;

    uint256 price = getPriceAssuming(e, asset, prices);

    assert assumed != 0 => price == assumed;
    assert assumed == 0 => price == refSourcePriceG[source][asset];
}

/// The asset is listed twice with different prices and the second one is returned
rule getPriceAssumingReturnsAssumedPriceFirstSatisfy(
    env e, address asset, ReferenceOracle.ExternalPrice[] prices
) {
    uint256 price = getPriceAssuming(e, asset, prices);
    satisfy prices.length == 2 && prices[0].asset == asset && prices[1].asset == asset &&
        prices[0].price != prices[1].price && price != 0 && price == prices[1].price;
}
