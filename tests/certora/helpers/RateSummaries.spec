/*
 * Exchange rate source summaries: staking managers, ERC4626 vaults, liquidity pools, accountants, the Pendle PT
 * oracle and the asBNB minter return a free value per source and argument, fixed within one rule. A rule that needs
 * the rate to jump between calls changes the ghost itself.
 *
 * None of these calls is modelled as reverting. A rule that states when a call reverts therefore holds for rate
 * sources that answer; a reverting rate source reverts the caller as well, since no caller wraps it in `try`.
 */

methods {
    function _.convertToAssets(uint256 shares) external => rateG[calledContract][shares] expect uint256;
    function _.convertSnBnbToBnb(uint256 amount) external => rateG[calledContract][amount] expect uint256;
    function _.convertBnbXToBnb(uint256 amount) external => rateG[calledContract][amount] expect uint256;
    function _.sharesToBonds(uint256 amount) external => rateG[calledContract][amount] expect uint256;
    function _.convertToTokens(uint256 amount) external => rateG[calledContract][amount] expect uint256;
    function _.exchangeRate() external => rateG[calledContract][0] expect uint256;
    function _.amountForShare(uint256 share) external => rateG[calledContract][share] expect uint256;
    function _.getPooledEthByShares(uint256 shares) external => rateG[calledContract][shares] expect uint256;
    function _.getRateSafe() external => rateG[calledContract][0] expect uint256;
    function _.LSTPerToken() external => rateG[calledContract][0] expect uint256;
    function _.minter() external => minterG[calledContract] expect address;
    function _.getPtToSyRate(address market, uint32 duration) external => ptRateG[calledContract][market][duration] expect uint256;
    function _.getPtToAssetRate(address market, uint32 duration) external => ptRateG[calledContract][market][duration] expect uint256;
}

persistent ghost mapping(address => mapping(uint256 => uint256)) rateG;
persistent ghost mapping(address => address) minterG;
persistent ghost mapping(address => mapping(address => mapping(uint32 => uint256))) ptRateG;
