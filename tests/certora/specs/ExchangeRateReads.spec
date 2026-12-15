import "../helpers/SourceSummaries.spec";
import "../helpers/FeedSummaries.spec";
import "../helpers/RateSummaries.spec";

/*
 * `getUnderlyingAmount` of the oracles below returns the rate in the underlying token's units.
 * External rate sources are free per source and argument (RateSummaries); the intermediate oracle price is
 * `sourcePriceG` and token decimals are `decimalsG` (SourceSummaries, FeedSummaries).
 */

using PendleOracle as pendle;
using ERC4626Oracle as erc4626;
using SlisBNBOracle as slis;
using AsBNBOracle as asbnb;
using BNBxOracle as bnbx;
using AnkrBNBOracle as ankr;
using WBETHOracle as wbeth;

methods {
    function INTERMEDIATE_ORACLE() external returns (address) envfree;
    function CORRELATED_TOKEN() external returns (address) envfree;
    function UNDERLYING_TOKEN() external returns (address) envfree;
    function pendle.PT_ORACLE() external returns (address) envfree;
    function pendle.MARKET() external returns (address) envfree;
    function pendle.TWAP_DURATION() external returns (uint32) envfree;
    function pendle.RATE_KIND() external returns (PendleOracle.RateKind) envfree;
    function pendle.UNDERLYING_DECIMALS() external returns (uint8) envfree;
    function erc4626.CORRELATED_TOKEN() external returns (address) envfree;
    function erc4626.ONE_CORRELATED_TOKEN() external returns (uint256) envfree;
    function slis.STAKE_MANAGER() external returns (address) envfree;
    function asbnb.CORRELATED_TOKEN() external returns (address) envfree;
    function bnbx.STAKE_MANAGER() external returns (address) envfree;
    function ankr.CORRELATED_TOKEN() external returns (address) envfree;
    function wbeth.CORRELATED_TOKEN() external returns (address) envfree;
}

/// One jump amount `underlyingAmount * 10 ** correlatedDecimals / 10 ** (36 - underlyingDecimals)` rounds down,
/// by under 1 wei
rule oneJumpAmountRoundsDownUnderOneWei(env e) {
    mathint ud = decimalsG[UNDERLYING_TOKEN()];
    mathint cd = decimalsG[CORRELATED_TOKEN()];
    // Underlying decimals at most 36, otherwise the read reverts
    require ud <= 36;
    mathint exact = sourcePriceG[INTERMEDIATE_ORACLE()][CORRELATED_TOKEN()] * 10^cd;
    mathint divisor = 10^(36 - ud);

    uint256 amount = getUnderlyingAmount(e);

    assert amount * divisor <= exact && exact < (amount + 1) * divisor;
}

rule oneJumpAmountRoundsDownUnderOneWeiSatisfy(env e) {
    uint256 amount = getUnderlyingAmount(e);
    satisfy amount > 0 && decimalsG[UNDERLYING_TOKEN()] == 18 && decimalsG[CORRELATED_TOKEN()] == 18;
}

/// Pendle amount `10 ** UNDERLYING_DECIMALS * rate / 1e18` rounds down, by under 1 wei. The rate is the PT to SY rate
/// for a PT_TO_SY oracle and the PT to asset rate for a PT_TO_ASSET one
rule pendleAmountRoundsDownUnderOneWei(env e) {
    uint256 rate = pendle.RATE_KIND() == PendleOracle.RateKind.PT_TO_SY
        ? ptToSyRateG[pendle.PT_ORACLE()][pendle.MARKET()][pendle.TWAP_DURATION()]
        : ptToAssetRateG[pendle.PT_ORACLE()][pendle.MARKET()][pendle.TWAP_DURATION()];
    mathint exact = 10^pendle.UNDERLYING_DECIMALS() * rate;

    uint256 amount = pendle.getUnderlyingAmount(e);

    assert amount * 10^18 <= exact && exact < (amount + 1) * 10^18;
}

rule pendleAmountRoundsDownUnderOneWeiSatisfy(env e) {
    uint256 amount = pendle.getUnderlyingAmount(e);
    satisfy amount > 0 && pendle.UNDERLYING_DECIMALS() == 6;
}

/// ERC4626 reads the vault's assets for one share, unchanged
rule erc4626PassesRate(env e) {
    assert erc4626.getUnderlyingAmount(e) == rateG[erc4626.CORRELATED_TOKEN()][erc4626.ONE_CORRELATED_TOKEN()];
}

rule erc4626PassesRateSatisfy(env e) {
    satisfy erc4626.getUnderlyingAmount(e) > 0;
}

/// slisBNB reads the stake manager's BNB for 1e18 slisBNB, unchanged
rule slisBNBPassesRate(env e) {
    assert slis.getUnderlyingAmount(e) == rateG[slis.STAKE_MANAGER()][10^18];
}

rule slisBNBPassesRateSatisfy(env e) {
    satisfy slis.getUnderlyingAmount(e) > 0;
}

/// asBNB reads its minter's slisBNB for 1e18 asBNB, unchanged
rule asBNBPassesRate(env e) {
    assert asbnb.getUnderlyingAmount(e) == rateG[minterG[asbnb.CORRELATED_TOKEN()]][10^18];
}

rule asBNBPassesRateSatisfy(env e) {
    satisfy asbnb.getUnderlyingAmount(e) > 0;
}

/// BNBx reads the stake manager's BNB for 1e18 BNBx, unchanged
rule bnbxPassesRate(env e) {
    assert bnbx.getUnderlyingAmount(e) == rateG[bnbx.STAKE_MANAGER()][10^18];
}

rule bnbxPassesRateSatisfy(env e) {
    satisfy bnbx.getUnderlyingAmount(e) > 0;
}

/// ankrBNB reads the token's bonds for 1e18 shares, unchanged
rule ankrBNBPassesRate(env e) {
    assert ankr.getUnderlyingAmount(e) == rateG[ankr.CORRELATED_TOKEN()][10^18];
}

rule ankrBNBPassesRateSatisfy(env e) {
    satisfy ankr.getUnderlyingAmount(e) > 0;
}

/// WBETH reads the token's exchange rate, unchanged
rule wbethPassesRate(env e) {
    assert wbeth.getUnderlyingAmount(e) == rateG[wbeth.CORRELATED_TOKEN()][0];
}

rule wbethPassesRateSatisfy(env e) {
    satisfy wbeth.getUnderlyingAmount(e) > 0;
}
