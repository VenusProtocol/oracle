import "../helpers/AcmSummary.spec";
import "../helpers/FeedSummaries.spec";

/*
 * ChainlinkOracle: token configs, direct prices, feed scaling, revert conditions and access control.
 * Feeds and token metadata are free per contract and may revert (FeedSummaries). The ACM answers from `aclAllowedG`.
 */

methods {
    function prices(address) external returns (uint256) envfree;
    function owner() external returns (address) envfree;
    function pendingOwner() external returns (address) envfree;
    function accessControlManager() external returns (address) envfree;
    function NATIVE_TOKEN_ADDR() external returns (address) envfree;
}

definition NATIVE() returns address = 0xbBbBBBBbbBBBbbbBbbBbbbbBBbBbbbbBbBbbBBbB;

/// Decimals `getPrice` uses for `asset`: 18 for the native token, the token's own otherwise
function assetDecimals(address asset) returns mathint {
    return asset == NATIVE() ? 18 : to_mathint(decimalsG[asset]);
}

/// Every stored config is either empty, or has its own asset as key, a nonzero feed and a nonzero stale period
invariant tokenConfigSetIsComplete(address a)
    currentContract.tokenConfigs[a].asset == 0
        ? (currentContract.tokenConfigs[a].feed == 0 && currentContract.tokenConfigs[a].maxStalePeriod == 0)
        : (currentContract.tokenConfigs[a].asset == a
            && currentContract.tokenConfigs[a].feed != 0
            && currentContract.tokenConfigs[a].maxStalePeriod != 0);

rule tokenConfigSetIsCompleteSatisfy(env e, ChainlinkOracle.TokenConfig config) {
    setTokenConfig(e, config);
    satisfy currentContract.tokenConfigs[config.asset].asset != 0;
}

/// A successful `setTokenConfig` stores the asset, feed and stale period exactly as given
rule setTokenConfigStoresEveryField(env e, ChainlinkOracle.TokenConfig config) {
    setTokenConfig(e, config);

    assert currentContract.tokenConfigs[config.asset].asset == config.asset;
    assert currentContract.tokenConfigs[config.asset].feed == config.feed;
    assert currentContract.tokenConfigs[config.asset].maxStalePeriod == config.maxStalePeriod;
}

/// Replaces the feed and stale period of an asset that already has a config
rule setTokenConfigStoresEveryFieldSatisfy(env e, ChainlinkOracle.TokenConfig config) {
    address feed0 = currentContract.tokenConfigs[config.asset].feed;
    uint256 stale0 = currentContract.tokenConfigs[config.asset].maxStalePeriod;
    setTokenConfig(e, config);
    satisfy feed0 != 0 && stale0 != 0
        && currentContract.tokenConfigs[config.asset].feed != feed0
        && currentContract.tokenConfigs[config.asset].maxStalePeriod != stale0;
}

function storedMatches(ChainlinkOracle.TokenConfig config) returns bool {
    return currentContract.tokenConfigs[config.asset].asset == config.asset
        && currentContract.tokenConfigs[config.asset].feed == config.feed
        && currentContract.tokenConfigs[config.asset].maxStalePeriod == config.maxStalePeriod;
}

/// A `setTokenConfigs` call with two entries stores both in full. If both name the same asset, the second one stays
rule setTokenConfigsStoresEveryEntry(env e, ChainlinkOracle.TokenConfig[] configs) {
    require configs.length == 2; // two entries show that the loop reaches each one and that order matters
    setTokenConfigs(e, configs);
    assert storedMatches(configs[1]);
    assert configs[0].asset != configs[1].asset => storedMatches(configs[0]);
}

rule setTokenConfigsStoresEveryEntrySatisfy(env e, ChainlinkOracle.TokenConfig[] configs) {
    require configs.length == 2;
    setTokenConfigs(e, configs);
    satisfy configs[0].asset != configs[1].asset && configs[0].feed != configs[1].feed;
}

/// A set direct price is scaled by 10 ** (18 - decimals) and returned without reading the feed
rule directPriceScaledWithoutStalenessCheck(env e, address asset) {
    uint256 direct = prices(asset);
    // Only the direct price path is under test
    require direct != 0;
    // Token decimals at most 18, the revert above 18 is covered by `getPriceRevertConditions`
    require assetDecimals(asset) <= 18;

    uint256 price = getPrice(e, asset);

    assert to_mathint(price) == direct * 10^(18 - assetDecimals(asset));
}

/// A stored 1 for a 6 decimal token returns 1e12, even with a stale feed
rule directPriceScaledWithoutStalenessCheckSatisfy(env e, address asset) {
    // A 6 decimal token, so the scale factor is 1e12
    require asset != NATIVE();
    require decimalsG[asset] == 6;
    // The direct price path with a stored 1
    require prices(asset) == 1;
    address feed = currentContract.tokenConfigs[asset].feed;
    // A stale feed, to show the direct path skips the staleness check
    require e.block.timestamp > feedUpdatedAtG[feed] + currentContract.tokenConfigs[asset].maxStalePeriod;
    uint256 price = getPrice(e, asset);
    satisfy price == 10^12;
}

/// Without a direct price the feed answer is scaled to 36 minus the token decimals, exactly
rule feedPriceScaledExactly(env e, address asset) {
    // Only the feed path is under test
    require prices(asset) == 0;
    address feed = currentContract.tokenConfigs[asset].feed;
    mathint feedDecimals = decimalsG[feed];
    // Both decimals at most 18, the revert above 18 is covered by `getPriceRevertConditions`
    require feedDecimals <= 18 && assetDecimals(asset) <= 18;

    uint256 price = getPrice(e, asset);

    assert to_mathint(price) == feedAnswerG[feed] * 10^(18 - feedDecimals) * 10^(18 - assetDecimals(asset));
}

rule feedPriceScaledExactlySatisfy(env e, address asset) {
    // The feed path
    require prices(asset) == 0;
    address feed = currentContract.tokenConfigs[asset].feed;
    // A common USD feed has 8 decimals
    require decimalsG[feed] == 8;
    // A 6 decimal token, so the answer is scaled by 1e10 * 1e12
    require asset != NATIVE() && decimalsG[asset] == 6;
    uint256 price = getPrice(e, asset);
    satisfy to_mathint(price) == feedAnswerG[feed] * 10^22;
}

/// `getPrice` reverts exactly on: a failing token `decimals()` read, decimals above 18, and on the feed path an unset
/// config, a failing feed `decimals()` or `latestRoundData()` read, a nonpositive answer, a future or stale
/// `updatedAt`; or overflow of the scaled price
rule getPriceRevertConditions(env e, address asset) {
    // `getPrice` is a view called without value by the protocol
    require e.msg.value == 0;

    bool tokenDecimalsFails = asset != NATIVE() && decimalsRevertsG[asset];
    mathint d = assetDecimals(asset);
    uint256 direct = prices(asset);
    address cfgAsset = currentContract.tokenConfigs[asset].asset;
    address feed = currentContract.tokenConfigs[asset].feed;
    // Tokens and configured feeds are deployed; with no code the real reads revert on the return decode, which the
    // summaries do not model
    require asset != NATIVE() => nativeCodesize[asset] > 0;
    require direct == 0 && cfgAsset != 0 => nativeCodesize[feed] > 0;
    mathint maxStale = currentContract.tokenConfigs[asset].maxStalePeriod;
    mathint fd = decimalsG[feed];
    mathint answer = feedAnswerG[feed];
    mathint updatedAt = feedUpdatedAtG[feed];

    mathint feedPrice = fd <= 18 ? answer * 10^(18 - fd) : 0;
    bool feedFails = cfgAsset == 0
        || decimalsRevertsG[feed]
        || fd > 18
        || feedRevertsG[feed]
        || answer <= 0
        || e.block.timestamp < updatedAt
        || e.block.timestamp - updatedAt > maxStale
        || feedPrice > max_uint256;
    mathint raw = direct != 0 ? to_mathint(direct) : feedPrice;
    bool scaleOverflows = d <= 18 && raw * 10^(18 - d) > max_uint256;

    getPrice@withrevert(e, asset);

    assert lastReverted <=> (tokenDecimalsFails || d > 18 || (direct == 0 && feedFails) || scaleOverflows);
}

rule getPriceRevertConditionsSatisfy(env e, address asset) {
    // The feed path, where a negative answer reverts
    require prices(asset) == 0;
    address feed = currentContract.tokenConfigs[asset].feed;
    getPrice@withrevert(e, asset);
    satisfy lastReverted && feedAnswerG[feed] < 0 && decimalsG[feed] <= 18 && asset == NATIVE();
}

/// Direct prices and configs change only for an ACM approved caller; owner, pending owner and ACM address only
/// through the owner (or the pending owner accepting)
/// `initialize` is filtered out: with the proxy initialized it always reverts, so its case could only pass vacuously
rule onlyAuthorizedCallerChangesState(env e, method f, calldataarg args, address a) filtered {
    f -> !f.isView && f.contract == currentContract && f.selector != sig:initialize(address).selector
} {
    address sender = e.msg.sender;
    // The proxy is initialized at deployment, so `initialize` cannot run again
    require currentContract._initialized != 0;

    bool acl = aclAllowedG[sender];
    address owner0 = owner();
    address pending0 = pendingOwner();
    address acm0 = accessControlManager();
    uint256 price0 = prices(a);
    address cfgAsset0 = currentContract.tokenConfigs[a].asset;
    address feed0 = currentContract.tokenConfigs[a].feed;
    uint256 stale0 = currentContract.tokenConfigs[a].maxStalePeriod;

    f(e, args);

    assert prices(a) != price0 => acl;
    assert currentContract.tokenConfigs[a].asset != cfgAsset0 => acl;
    assert currentContract.tokenConfigs[a].feed != feed0 => acl;
    assert currentContract.tokenConfigs[a].maxStalePeriod != stale0 => acl;
    // `acceptOwnership` (pending owner) or `renounceOwnership` (owner)
    assert owner() != owner0 => sender == pending0 || sender == owner0;
    // `transferOwnership` (owner); `acceptOwnership` and `renounceOwnership` clear it
    assert pendingOwner() != pending0 => sender == owner0 || sender == pending0;
    assert accessControlManager() != acm0 => sender == owner0;
}

rule onlyAuthorizedCallerChangesStateSatisfy(env e, address asset, uint256 price) {
    uint256 price0 = prices(asset);
    setDirectPrice(e, asset, price);
    satisfy prices(asset) != price0;
}
