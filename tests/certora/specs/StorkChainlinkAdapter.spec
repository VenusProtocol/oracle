/*
 * StorkChainlinkAdapter, alone and as the feed of a ChainlinkOracle.
 *
 * Stork is trusted: `getTemporalNumericValueUnsafeV1(id)` returns a free value and nanosecond timestamp per ID, fixed
 * within one rule, and reverts only for an ID that was never pushed (`storkMissingG`). The ChainlinkOracle's calls to
 * its feed are dispatched to this adapter.
 */

using ChainlinkOracle as chainlink;

methods {
    function PRICE_ID() external returns (bytes32) envfree;
    function STORK() external returns (address) envfree;
    function _.getTemporalNumericValueUnsafeV1(bytes32 id) external => storkValueCVL(id) expect IStork.TemporalNumericValue;
    function _.latestRoundData() external => DISPATCHER(true);
    function _.decimals() external => DISPATCHER(true);
    function chainlink.prices(address) external returns (uint256) envfree;
}

persistent ghost mapping(bytes32 => uint64) storkTimestampNsG;
persistent ghost mapping(bytes32 => int192) storkValueG;
persistent ghost mapping(bytes32 => bool) storkMissingG;

function storkValueCVL(bytes32 id) returns IStork.TemporalNumericValue {
    if (storkMissingG[id]) {
        revert("NotFound");
    }
    IStork.TemporalNumericValue value;
    // Fill the returned struct with the stored timestamp and value
    require value.timestampNs == storkTimestampNsG[id];
    require value.quantizedValue == storkValueG[id];
    return value;
}

definition NATIVE() returns address = 0xbBbBBBBbbBBBbbbBbbBbbbbBBbBbbbbBbBbbBBbB;

/// `latestRoundData` returns the Stork value with the Stork time in whole seconds, and reverts only for a missing ID
rule latestRoundDataPassesStorkValue(env e) {
    // The constructor reads Stork, so it is a deployed contract
    require nativeCodesize[STORK()] > 0;
    bytes32 id = PRICE_ID();
    mathint seconds = storkTimestampNsG[id] / 10^9;

    uint80 roundId; int256 answer; uint256 startedAt; uint256 updatedAt; uint80 answeredInRound;
    roundId, answer, startedAt, updatedAt, answeredInRound = latestRoundData@withrevert(e);
    bool reverted = lastReverted;

    assert reverted <=> (storkMissingG[id] || e.msg.value != 0);
    assert !reverted => to_mathint(answer) == to_mathint(storkValueG[id])
        && to_mathint(updatedAt) == seconds
        && to_mathint(startedAt) == seconds
        && to_mathint(roundId) == seconds
        && to_mathint(answeredInRound) == seconds;
}

rule latestRoundDataPassesStorkValueSatisfy(env e) {
    bytes32 id = PRICE_ID();
    uint80 roundId; int256 answer; uint256 startedAt; uint256 updatedAt; uint80 answeredInRound;
    roundId, answer, startedAt, updatedAt, answeredInRound = latestRoundData(e);
    satisfy storkTimestampNsG[id] == 1700000000123456789 && updatedAt == 1700000000 && answer > 0;
}

/// A ChainlinkOracle reading this adapter (so a negative value reverts) for the native token reverts exactly on an unset config, a missing Stork
/// ID, a nonpositive value, or a Stork time in the future or older than `maxStalePeriod`; otherwise it returns the
/// value unchanged (18 decimals on both sides)
rule chainlinkAppliesStalenessAndSignToStorkValue(env e) {
    // The constructor reads Stork, so it is a deployed contract
    require nativeCodesize[STORK()] > 0;
    // `getPrice` is a view called without value by the protocol
    require e.msg.value == 0;
    // Only the feed path is under test
    require chainlink.prices(NATIVE()) == 0;
    // The config under test points at this adapter
    require chainlink.tokenConfigs[NATIVE()].feed == currentContract;

    bytes32 id = PRICE_ID();
    mathint seconds = storkTimestampNsG[id] / 10^9;
    mathint value = storkValueG[id];
    mathint maxStale = chainlink.tokenConfigs[NATIVE()].maxStalePeriod;

    uint256 price = chainlink.getPrice@withrevert(e, NATIVE());
    bool reverted = lastReverted;

    assert reverted <=> (chainlink.tokenConfigs[NATIVE()].asset == 0
        || storkMissingG[id]
        || value <= 0
        || e.block.timestamp < seconds
        || e.block.timestamp - seconds > maxStale);
    assert !reverted => to_mathint(price) == value;
}

rule chainlinkAppliesStalenessAndSignToStorkValueSatisfy(env e) {
    // The feed path
    require chainlink.prices(NATIVE()) == 0;
    // The config under test points at this adapter
    require chainlink.tokenConfigs[NATIVE()].feed == currentContract;
    uint256 price = chainlink.getPrice(e, NATIVE());
    satisfy price > 0 && e.block.timestamp > storkTimestampNsG[PRICE_ID()] / 10^9;
}

/// The adapter always reports 18 decimals
rule decimalsIsEighteen(env e) {
    assert decimals(e) == 18;
}

rule decimalsIsEighteenSatisfy(env e) {
    satisfy decimals(e) == 18;
}
