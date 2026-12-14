import "../helpers/AcmSummary.spec";

/*
 * BoundValidator: config shape, revert conditions of `validatePriceWithAnchorPrice`, and access control.
 * The ratio arithmetic itself is in BoundValidatorMath.spec (nonlinear conf).
 */

methods {
    function owner() external returns (address) envfree;
    function pendingOwner() external returns (address) envfree;
    function accessControlManager() external returns (address) envfree;
}

definition cfgAsset(address a) returns address = currentContract.validateConfigs[a].asset;
definition cfgUpper(address a) returns uint256 = currentContract.validateConfigs[a].upperBoundRatio;
definition cfgLower(address a) returns uint256 = currentContract.validateConfigs[a].lowerBoundRatio;

/// A config is either empty or keyed by its asset with 0 < lowerBoundRatio < upperBoundRatio (BoundValidator.sol:74 to :77)
invariant boundConfigWellFormed(address a)
    (cfgAsset(a) == 0 && cfgUpper(a) == 0 && cfgLower(a) == 0)
        || (cfgAsset(a) == a && 0 < cfgLower(a) && cfgLower(a) < cfgUpper(a));

rule boundConfigWellFormedSatisfy(env e, BoundValidator.ValidateConfig cfg) {
    setValidateConfig(e, cfg);
    satisfy cfgAsset(cfg.asset) == cfg.asset && cfgUpper(cfg.asset) != 0;
}

/// Reverts exactly on a missing config, a zero anchor, or an overflow of anchorPrice * 1e18 (only computed for a
/// nonzero reported price), and returns false on a zero reported price (BoundValidator.sol:88 to :113)
rule validatePriceRevertsExactlyAndZeroReportedIsFalse(env e, address asset, uint256 reported, uint256 anchor) {
    uint256 upper = cfgUpper(asset);
    bool ok = validatePriceWithAnchorPrice@withrevert(e, asset, reported, anchor);
    bool reverted = lastReverted;
    // A nonpayable function reverts on any value sent
    assert reverted <=> (e.msg.value != 0 || upper == 0 || anchor == 0
        || (reported != 0 && anchor * 10^18 > max_uint256));
    assert !reverted && reported == 0 => !ok;
}

rule validatePriceRevertsExactlySatisfy(env e, address asset, uint256 reported, uint256 anchor) {
    bool ok = validatePriceWithAnchorPrice@withrevert(e, asset, reported, anchor);
    satisfy !lastReverted && ok;
}

definition isInitialize(method f) returns bool = f.selector == sig:initialize(address).selector;

/// Configs change only for an ACM allowed caller; the ACM changes only by the owner; ownership moves only by the owner
/// or the pending owner. `initialize` is filtered: it runs once on a fresh proxy and the constructor disables it on
/// the implementation. `setValidateConfigs` is covered for arrays of 3 items or fewer (the loop is unrolled 3 times).
rule boundValidatorStateChangesOnlyByAuthorizedCaller(env e, method f, calldataarg args, address a) filtered {
    f -> !f.isView && !isInitialize(f)
} {
    address sender = e.msg.sender;
    bool acl = aclAllowedG[sender];
    address owner0 = owner();
    address pending0 = pendingOwner();
    address acm0 = accessControlManager();
    address asset0 = cfgAsset(a);
    uint256 upper0 = cfgUpper(a);
    uint256 lower0 = cfgLower(a);

    f(e, args);

    assert (cfgAsset(a) != asset0 || cfgUpper(a) != upper0 || cfgLower(a) != lower0) => acl;
    assert accessControlManager() != acm0 => sender == owner0;
    // `transferOwnership` by the owner; `acceptOwnership` by the pending owner clears it
    assert pendingOwner() != pending0 => sender == owner0 || sender == pending0;
    // `acceptOwnership` by the pending owner or `renounceOwnership` by the owner
    assert owner() != owner0 => sender == owner0 || sender == pending0;
}

rule boundValidatorStateChangesSatisfy(env e, BoundValidator.ValidateConfig cfg) {
    uint256 upper0 = cfgUpper(cfg.asset);
    setValidateConfig(e, cfg);
    satisfy cfgUpper(cfg.asset) != upper0;
}
