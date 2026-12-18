/*
 * Chainlink shaped feed and token metadata summaries (feeds are trusted).
 *
 * - `latestRoundData()` returns a free answer and `updatedAt` per feed, fixed within one rule, or reverts when
 *   `feedRevertsG[feed]` is set (a paused or removed feed reverts, and ChainlinkOracle does not catch it). Round ids
 *   and `startedAt` are free as well; the verified code reads only the answer and `updatedAt`.
 * - `decimals()` returns `decimalsG[contract]` for any feed or token, any uint8, or reverts when
 *   `decimalsRevertsG[contract]` is set. Rules that rely on decimals at most 18 require it themselves, so the revert
 *   above 18 stays provable.
 */

methods {
    function _.latestRoundData() external => feedRoundCVL(calledContract) expect (uint80, int256, uint256, uint256, uint80);
    function _.decimals() external => decimalsCVL(calledContract) expect uint8;
}

persistent ghost mapping(address => int256) feedAnswerG;
persistent ghost mapping(address => uint256) feedUpdatedAtG;
persistent ghost mapping(address => uint80) feedRoundIdG;
persistent ghost mapping(address => uint256) feedStartedAtG;
persistent ghost mapping(address => uint80) feedAnsweredInRoundG;
persistent ghost mapping(address => bool) feedRevertsG;
persistent ghost mapping(address => uint8) decimalsG;
persistent ghost mapping(address => bool) decimalsRevertsG;

function feedRoundCVL(address feed) returns (uint80, int256, uint256, uint256, uint80) {
    if (feedRevertsG[feed]) {
        revert("feed read failed");
    }
    return (feedRoundIdG[feed], feedAnswerG[feed], feedStartedAtG[feed], feedUpdatedAtG[feed], feedAnsweredInRoundG[feed]);
}

function decimalsCVL(address token) returns uint8 {
    if (decimalsRevertsG[token]) {
        revert("decimals read failed");
    }
    return decimalsG[token];
}
