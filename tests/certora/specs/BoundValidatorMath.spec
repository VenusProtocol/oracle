import "../helpers/AcmSummary.spec";

/*
 * BoundValidator ratio arithmetic. The zero reported price and revert cases are in BoundValidator.spec, so these
 * rules start from a call that does not revert and a nonzero reported price.
 */

definition cfgUpper(address a) returns uint256 = currentContract.validateConfigs[a].upperBoundRatio;
definition cfgLower(address a) returns uint256 = currentContract.validateConfigs[a].lowerBoundRatio;

/// With a nonzero reported price the result is true exactly when anchorPrice * 1e18 / reportedPrice (rounded down)
/// lies in [lowerBoundRatio, upperBoundRatio] (BoundValidator.sol:107 to :110)
rule validatePriceTrueExactlyWithinBounds(env e, address asset, uint256 reported, uint256 anchor) {
    // The zero reported price is covered in BoundValidator.spec
    require reported != 0;
    uint256 upper = cfgUpper(asset);
    uint256 lower = cfgLower(asset);
    bool ok = validatePriceWithAnchorPrice(e, asset, reported, anchor);
    mathint ratio = (anchor * 10^18) / reported;
    assert ok <=> (ratio >= lower && ratio <= upper);
}

rule validatePriceTrueExactlyWithinBoundsSatisfy(env e, address asset, uint256 reported, uint256 anchor) {
    bool ok = validatePriceWithAnchorPrice(e, asset, reported, anchor);
    satisfy ok && anchor != reported;
}

/// The ratio rounds down. Against the exact ratio q = anchorPrice * 1e18 / reportedPrice, the lower bound check is
/// exact (q >= lower), and the upper check accepts an exact ratio below upperBoundRatio + 1 (1e-18 in 18-decimal
/// terms) (BoundValidator.sol:107)
rule boundRatioRoundsDown(env e, address asset, uint256 reported, uint256 anchor) {
    // The zero reported price is covered in BoundValidator.spec
    require reported != 0;
    uint256 upper = cfgUpper(asset);
    uint256 lower = cfgLower(asset);
    bool ok = validatePriceWithAnchorPrice(e, asset, reported, anchor);
    mathint scaled = anchor * 10^18;
    assert ok <=> (scaled >= lower * reported && scaled < (upper + 1) * reported);
}

/// A price whose exact ratio is above the upper bound by less than one unit is accepted
rule boundRatioRoundsDownSatisfy(env e, address asset, uint256 reported, uint256 anchor) {
    uint256 upper = cfgUpper(asset);
    bool ok = validatePriceWithAnchorPrice(e, asset, reported, anchor);
    satisfy ok && anchor * 10^18 > upper * reported;
}
