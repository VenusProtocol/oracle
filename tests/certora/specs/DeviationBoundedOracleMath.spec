import "../helpers/DeviationBoundedOracleCommon.spec";

/*
 * Rounding of the trigger bounds (DeviationBoundedOracle.sol:821, :822) and of the exit range ratio (:800).
 * WAD is 10^18, the contract's EXP_SCALE.
 */

/// Both trigger bounds round down. Checked for any spot: below, inside or above the window. The pump side is exact: it
/// fires exactly when spot > minPrice * (WAD + t) / WAD, because spot is an integer. The crash side fires when
/// spot < maxPrice * (WAD - t) / WAD, at most 1 wei late. The trigger fires in no other case.
rule triggerBoundsRounding(uint256 spot, uint128 minP, uint128 maxP, uint256 t) {
    // Window and threshold as every initialized asset keeps them (initializedAssetConfigIsValid)
    require minP > 0 && minP <= maxP && t >= 5 * 10^16 && t <= 5 * 10^17;
    bool hit = exceedsDeviationThreshold(spot, minP, maxP, t);
    mathint pumpBoundWad = minP * (10^18 + t);
    mathint crashBoundWad = maxP * (10^18 - t);

    assert spot * 10^18 > pumpBoundWad => hit;
    assert (spot + 1) * 10^18 <= crashBoundWad => hit;
    assert hit => spot * 10^18 > pumpBoundWad || spot * 10^18 < crashBoundWad;
}

/// The trigger can fire for a spot strictly inside the window
rule triggerInsideWindowSatisfy(uint256 spot, uint128 minP, uint128 maxP, uint256 t) {
    require minP > 0 && minP <= maxP && t >= 5 * 10^16 && t <= 5 * 10^17; // valid window and threshold
    require to_mathint(spot) > to_mathint(minP) && to_mathint(spot) < to_mathint(maxP); // strictly inside
    satisfy exceedsDeviationThreshold(spot, minP, maxP, t);
}

/// The crash side can fire 1 wei late: spot is below the exact bound but not below the rounded one
rule triggerBoundsRoundingSatisfy(uint256 spot, uint128 minP, uint128 maxP, uint256 t) {
    require minP > 0 && minP <= maxP && t >= 5 * 10^16 && t <= 5 * 10^17; // valid window and threshold
    require to_mathint(spot) <= to_mathint(minP); // crash side only
    bool hit = exceedsDeviationThreshold(spot, minP, maxP, t);
    satisfy !hit && spot * 10^18 < maxP * (10^18 - t);
}

/// The exit range ratio (maxPrice - minPrice) * WAD / minPrice rounds down, but the exit check against the integer
/// reset threshold is exact: ratio < reset exactly when (maxPrice - minPrice) * WAD < reset * minPrice
rule exitRangeCheckIsExact(uint128 minP, uint128 maxP, uint256 reset) {
    // Window as every initialized asset keeps it (initializedAssetConfigIsValid)
    require minP > 0 && minP <= maxP;
    uint256 ratio = computePriceBoundRatio(minP, maxP);
    mathint scaledRange = (maxP - minP) * 10^18;

    assert ratio * minP <= scaledRange && scaledRange < (ratio + 1) * minP;
    assert ratio < reset <=> scaledRange < reset * minP;
}

/// Exit allowed on a window whose ratio was rounded down
rule exitRangeCheckIsExactSatisfy(uint128 minP, uint128 maxP, uint256 reset) {
    require minP > 0 && minP <= maxP; // valid window
    uint256 ratio = computePriceBoundRatio(minP, maxP);
    satisfy ratio < reset && ratio * minP < (maxP - minP) * 10^18;
}
