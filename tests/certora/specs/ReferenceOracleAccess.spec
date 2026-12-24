/*
 * Access control of ReferenceOracle. Roles: owner (`setOracle`, `transferOwnership`, `renounceOwnership`), pending
 * owner (`acceptOwnership`), and `initialize` (once, on an uninitialized contract).
 */

methods {
    function owner() external returns (address) envfree;
    function pendingOwner() external returns (address) envfree;
    function oracles(address) external returns (address) envfree;
    function initializedVersion() external returns (uint8) envfree;
    // Every outgoing call is a `getPrice` staticcall, which cannot write any storage
    function _.getPrice(address) external => NONDET;
}

definition isInitialize(method f) returns bool = f.selector == sig:initialize().selector;

/// The oracle config and ownership change only when the caller holds the role the changing function checks.
/// `initialize` is filtered: it sets the owner once, on an uninitialized contract (`initializeOnlyOnUninitialized`).
rule configAndOwnershipChangeOnlyByAuthorizedCaller(env e, method f, calldataarg args, address asset) filtered {
    f -> !f.isView && !isInitialize(f)
} {
    address sender = e.msg.sender;
    address owner0 = owner();
    address pending0 = pendingOwner();
    address oracle0 = oracles(asset);

    f(e, args);

    // `setOracle` (owner)
    assert oracles(asset) != oracle0 => sender == owner0;
    // `acceptOwnership` (pending owner) or `renounceOwnership` (owner)
    assert owner() != owner0 => sender == pending0 || sender == owner0;
    // `transferOwnership` (owner); `acceptOwnership` and `renounceOwnership` clear it
    assert pendingOwner() != pending0 => sender == owner0 || sender == pending0;
}

rule configAndOwnershipChangeSatisfy(env e, address asset, address oracle) {
    address oracle0 = oracles(asset);
    setOracle(e, asset, oracle);
    satisfy oracles(asset) != oracle0;
}

/// `initialize` succeeds only while the contract is uninitialized
rule initializeOnlyOnUninitialized(env e) {
    // A deployed proxy has code; with no code OZ Initializable lets `initialize` run again (constructor case)
    require nativeCodesize[currentContract] > 0;
    uint8 version0 = initializedVersion();
    initialize@withrevert(e);
    assert !lastReverted => version0 == 0;
}

rule initializeOnlyOnUninitializedSatisfy(env e) {
    // Same deployed proxy as the rule above
    require nativeCodesize[currentContract] > 0;
    initialize@withrevert(e);
    satisfy !lastReverted && owner() == e.msg.sender;
}

/// `setOracle` reverts exactly when value is sent, the caller is not the owner, or the asset is the zero address
rule setOracleRevertsExactly(env e, address asset, address oracle) {
    bool expectRevert = e.msg.value != 0 || e.msg.sender != owner() || asset == 0;
    setOracle@withrevert(e, asset, oracle);
    assert lastReverted <=> expectRevert;
    assert !lastReverted => oracles(asset) == oracle;
}

rule setOracleRevertsExactlySatisfy(env e, address asset, address oracle) {
    setOracle@withrevert(e, asset, oracle);
    satisfy !lastReverted && oracle != 0;
}
