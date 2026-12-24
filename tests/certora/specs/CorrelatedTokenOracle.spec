import "../helpers/AcmSummary.spec";
import "../helpers/SourceSummaries.spec";
import "../helpers/FeedSummaries.spec";
import "../helpers/RateSummaries.spec";
import "../helpers/CorrelatedSummaries.spec";

/*
 * CorrelatedTokenOracle base logic, verified on WBETHOracle: its `getUnderlyingAmount` is the free exchange rate
 * `rateG[CORRELATED_TOKEN][0]` (RateSummaries), so every rule here holds for any rate a subclass reads.
 * The underlying USD price is `sourcePriceG[RESILIENT_ORACLE][UNDERLYING_TOKEN]` and the correlated token decimals
 * are `decimalsG[CORRELATED_TOKEN]`.
 */

methods {
    function growthRatePerSecond() external returns (uint256) envfree;
    function snapshotInterval() external returns (uint256) envfree;
    function snapshotMaxExchangeRate() external returns (uint256) envfree;
    function snapshotTimestamp() external returns (uint256) envfree;
    function snapshotGap() external returns (uint256) envfree;
    function CORRELATED_TOKEN() external returns (address) envfree;
    function UNDERLYING_TOKEN() external returns (address) envfree;
    function RESILIENT_ORACLE() external returns (address) envfree;
    function ACCESS_CONTROL_MANAGER() external returns (address) envfree;
}

definition SECONDS_PER_YEAR() returns mathint = 31536000;

ghost bool snapshotWrittenG;

hook Sstore snapshotMaxExchangeRate uint256 newValue {
    snapshotWrittenG = true;
}

hook Sstore snapshotTimestamp uint256 newValue {
    snapshotWrittenG = true;
}

function rate() returns mathint {
    return rateG[CORRELATED_TOKEN()][0];
}

function underlyingPrice() returns mathint {
    return sourcePriceG[RESILIENT_ORACLE()][UNDERLYING_TOKEN()];
}

function oneToken() returns mathint {
    return 10^decimalsG[CORRELATED_TOKEN()];
}

/// The cap, as `getMaxAllowedExchangeRate` computes it at time `now`, in unbounded math
function maxAllowedAt(mathint now) returns mathint {
    mathint m = snapshotMaxExchangeRate();
    return m + (m * growthRatePerSecond() * (now - snapshotTimestamp())) / 10^18;
}

/// The snapshot interval is nonzero exactly when the growth rate is
invariant intervalNonzeroIffGrowthNonzero()
    snapshotInterval() != 0 <=> growthRatePerSecond() != 0;

rule intervalNonzeroIffGrowthNonzeroSatisfy(env e, uint256 annual, uint256 interval) {
    setGrowthRate(e, annual, interval);
    satisfy snapshotInterval() != 0 && growthRatePerSecond() != 0;
}

/// Any snapshot write with a nonzero interval leaves a nonzero cap and a nonzero timestamp not in the future
rule snapshotWriteIsValid(env e, method f, calldataarg args) filtered { f -> !f.isView } {
    // Chain time is positive
    require e.block.timestamp > 0;
    // Track only writes made by this call
    require !snapshotWrittenG;

    f(e, args);

    assert snapshotWrittenG && snapshotInterval() != 0 =>
        snapshotMaxExchangeRate() > 0 && snapshotTimestamp() > 0 && snapshotTimestamp() <= e.block.timestamp;
}

rule snapshotWriteIsValidSatisfy(env e) {
    // Track only writes made by this call
    require !snapshotWrittenG;
    updateSnapshot(e);
    satisfy snapshotWrittenG && snapshotInterval() != 0;
}

/// `getPrice` reverts for any asset other than the correlated token
rule getPriceRevertsForOtherAsset(env e, address asset) {
    // The case under test
    require asset != CORRELATED_TOKEN();
    getPrice@withrevert(e, asset);
    assert lastReverted;
}

rule getPriceRevertsForOtherAssetSatisfy(env e, address asset) {
    // The same call with the correlated token succeeds, so the revert comes from the asset
    getPrice(e, CORRELATED_TOKEN());
    require asset != CORRELATED_TOKEN(); // the case under test
    getPrice@withrevert(e, asset);
    satisfy lastReverted;
}

/// With interval 0 the price is the uncapped rate times the underlying price over one correlated token
rule getPriceUncappedWhenIntervalZero(env e) {
    // The uncapped branch is under test
    require snapshotInterval() == 0;
    uint256 price = getPrice(e, CORRELATED_TOKEN());
    assert to_mathint(price) == (rate() * underlyingPrice()) / oneToken();
}

rule getPriceUncappedWhenIntervalZeroSatisfy(env e) {
    // The uncapped branch
    require snapshotInterval() == 0;
    uint256 price = getPrice(e, CORRELATED_TOKEN());
    satisfy price > 0;
}

/// From any state and for any rate, a capped oracle prices with min(rate, cap), or the rate when the cap is 0
rule getPriceCappedForAnyRate(env e) {
    havoc rateG;

    // The capped branch is under test
    require snapshotInterval() != 0;
    mathint cap = getMaxAllowedExchangeRate(e);
    mathint used = (rate() > cap && cap != 0) ? cap : rate();

    uint256 price = getPrice(e, CORRELATED_TOKEN());

    assert to_mathint(price) == (used * underlyingPrice()) / oneToken();
}

rule getPriceCappedForAnyRateSatisfy(env e) {
    // The capped branch
    require snapshotInterval() != 0;
    mathint cap = getMaxAllowedExchangeRate(e);
    uint256 price = getPrice(e, CORRELATED_TOKEN());
    satisfy cap != 0 && rate() > cap && price > 0;
}

/// Correlated price `exchangeRate * underlyingUSDPrice / 10 ** decimals` rounds down, by under 1 wei
rule correlatedPriceRoundsDownUnderOneWei(env e) {
    // The uncapped branch gives the plain formula input
    require snapshotInterval() == 0;
    uint256 price = getPrice(e, CORRELATED_TOKEN());
    mathint exact = rate() * underlyingPrice();
    assert price * oneToken() <= exact && exact < (price + 1) * oneToken();
}

rule correlatedPriceRoundsDownUnderOneWeiSatisfy(env e) {
    // The uncapped branch gives the plain formula input
    require snapshotInterval() == 0;
    uint256 price = getPrice(e, CORRELATED_TOKEN());
    satisfy price * oneToken() < rate() * underlyingPrice();
}

/// Growth per second is the annual rate over a year, rounded down by under 1 wei per second
rule growthRatePerSecondRoundsDown(env e, uint256 annual, uint256 interval) {
    setGrowthRate(e, annual, interval);
    mathint g = growthRatePerSecond();
    assert g * SECONDS_PER_YEAR() <= to_mathint(annual) && to_mathint(annual) < (g + 1) * SECONDS_PER_YEAR();
}

rule growthRatePerSecondRoundsDownSatisfy(env e, uint256 annual, uint256 interval) {
    setGrowthRate(e, annual, interval);
    satisfy growthRatePerSecond() * SECONDS_PER_YEAR() < to_mathint(annual);
}

/// The cap grows from the snapshot at the growth rate, rounded down by under 1 wei
rule maxAllowedRateRoundsDownUnderOneWei(env e) {
    mathint m = snapshotMaxExchangeRate();
    mathint growth = m * growthRatePerSecond() * (e.block.timestamp - snapshotTimestamp());
    uint256 cap = getMaxAllowedExchangeRate(e);
    assert (cap - m) * 10^18 <= growth && growth < (cap - m + 1) * 10^18;
}

rule maxAllowedRateRoundsDownUnderOneWeiSatisfy(env e) {
    mathint m = snapshotMaxExchangeRate();
    uint256 cap = getMaxAllowedExchangeRate(e);
    satisfy to_mathint(cap) > m && m > 0;
}

/// Once the interval has passed, `updateSnapshot` stores min(rate, cap) plus the gap at the current time, then
/// refreshes the underlying price on the Resilient Oracle
rule updateSnapshotSetsCappedRatePlusGap(env e) {
    // Track only refreshes made by this call
    require !updateAssetPriceCalledG;
    // Computed in unbounded math, so states where the cap would overflow are kept
    mathint cap = maxAllowedAt(e.block.timestamp);
    mathint r = rate();
    bool due = snapshotInterval() != 0 && e.block.timestamp - snapshotTimestamp() >= to_mathint(snapshotInterval());
    mathint gap = snapshotGap();
    mathint max0 = snapshotMaxExchangeRate();
    mathint ts0 = snapshotTimestamp();

    updateSnapshot(e);

    assert due => to_mathint(snapshotMaxExchangeRate()) == (r > cap ? cap : r) + gap
        && snapshotTimestamp() == e.block.timestamp
        && updateAssetPriceCalledG
        && updateAssetPriceOracleG == RESILIENT_ORACLE()
        && updateAssetPriceAssetG == UNDERLYING_TOKEN();
    assert !due => to_mathint(snapshotMaxExchangeRate()) == max0
        && to_mathint(snapshotTimestamp()) == ts0
        && !updateAssetPriceCalledG;
}

/// A due update that stores a capped rate
rule updateSnapshotSetsCappedRatePlusGapSatisfy(env e) {
    bool due = snapshotInterval() != 0 && e.block.timestamp - snapshotTimestamp() >= to_mathint(snapshotInterval());
    mathint cap = getMaxAllowedExchangeRate(e);
    updateSnapshot(e);
    satisfy due && rate() > cap;
}

/// `updateSnapshot` is permissionless: it reverts exactly with value sent, a snapshot time in the future, or, when
/// due, an overflowing cap or new snapshot, a zero new snapshot or a reverting underlying price refresh. No condition
/// depends on the caller. The exchange rate read is modelled as answering (RateSummaries).
rule updateSnapshotRevertConditions(env e) {
    // Both are deployed contracts; with no code the real calls revert, which the summaries do not model
    require nativeCodesize[RESILIENT_ORACLE()] > 0 && nativeCodesize[CORRELATED_TOKEN()] > 0;
    mathint now = e.block.timestamp;
    mathint m = snapshotMaxExchangeRate();
    mathint g = growthRatePerSecond();
    mathint ts = snapshotTimestamp();
    mathint interval = snapshotInterval();
    bool due = interval != 0 && now >= ts && now - ts >= interval;

    mathint cap = maxAllowedAt(now);
    bool capOverflows = m * g > max_uint256 || m * g * (now - ts) > max_uint256 || cap > max_uint256;
    mathint next = (rate() > cap ? cap : rate()) + snapshotGap();
    bool refreshReverts = updateAssetPriceRevertsG[RESILIENT_ORACLE()];

    updateSnapshot@withrevert(e);

    assert lastReverted <=> (e.msg.value != 0
        || now < ts
        || (due && (capOverflows || next > max_uint256 || next == 0 || refreshReverts)));
}

/// A due update by a caller the ACM denies succeeds
rule updateSnapshotRevertConditionsSatisfy(env e) {
    bool due = snapshotInterval() != 0 && e.block.timestamp - snapshotTimestamp() >= to_mathint(snapshotInterval());
    updateSnapshot@withrevert(e);
    satisfy !lastReverted && due && e.msg.sender != 0 && !aclAllowedG[e.msg.sender];
}

/// `setSnapshot` reverts exactly with value sent, a caller the ACM denies, or, with a nonzero interval, a zero rate
/// or a zero or future timestamp
rule setSnapshotRevertConditions(env e, uint256 newMax, uint256 newTimestamp) {
    // The constructor rejects a zero ACM
    require ACCESS_CONTROL_MANAGER() != 0;
    bool active = snapshotInterval() != 0;

    setSnapshot@withrevert(e, newMax, newTimestamp);
    bool reverted = lastReverted;

    assert reverted <=> (e.msg.value != 0
        || !aclAllowedG[e.msg.sender]
        || (active && (newMax == 0 || newTimestamp == 0 || newTimestamp > e.block.timestamp)));
    assert !reverted => snapshotMaxExchangeRate() == newMax && snapshotTimestamp() == newTimestamp;
}

rule setSnapshotRevertConditionsSatisfy(env e, uint256 newMax, uint256 newTimestamp) {
    // An active cap, where the new snapshot is checked
    require snapshotInterval() != 0;
    setSnapshot(e, newMax, newTimestamp);
    satisfy newMax > 0;
}

/// Growth rate, interval and gap change only for a caller the oracle's own ACM allows; the snapshot also changes
/// through the permissionless `updateSnapshot`
rule onlyAcmChangesSettings(env e, method f, calldataarg args) filtered { f -> !f.isView } {
    bool acl = aclAllowedG[e.msg.sender];
    uint256 growth0 = growthRatePerSecond();
    uint256 interval0 = snapshotInterval();
    uint256 gap0 = snapshotGap();
    uint256 max0 = snapshotMaxExchangeRate();
    uint256 ts0 = snapshotTimestamp();

    f(e, args);

    assert growthRatePerSecond() != growth0 => acl;
    assert snapshotInterval() != interval0 => acl;
    assert snapshotGap() != gap0 => acl;
    assert (snapshotMaxExchangeRate() != max0 || snapshotTimestamp() != ts0) =>
        acl || f.selector == sig:updateSnapshot().selector;
}

rule onlyAcmChangesSettingsSatisfy(env e, uint256 gap) {
    uint256 gap0 = snapshotGap();
    setSnapshotGap(e, gap);
    satisfy snapshotGap() != gap0;
}
