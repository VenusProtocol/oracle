import { ethers } from "hardhat";
import { DeployFunction } from "hardhat-deploy/dist/types";
import { HardhatRuntimeEnvironment } from "hardhat/types";

import { ADDRESSES, assets } from "../helpers/deploymentConfig";

// RedStone-based fallback oracles for wBETH, slisBNB and asBNB on BNB Chain Core (VPD-3163).
//
// Each one is the same contract as the asset's main oracle (WBETHOracle, SlisBNBOracle, AsBNBOracle), with the
// RedStoneOracle instead of the ResilientOracle as the USD source:
// - wBETH:   wBETH.exchangeRate() × RedStone ETH/USD
// - slisBNB: StakeManager.convertSnBnbToBnb(1e18) × RedStone BNB/USD
// - asBNB:   asBNB minter.convertToTokens(1e18) × the slisBNB fallback above, i.e. × slisBNB rate × RedStone BNB/USD
//
// The RedStoneOracle already holds the ETH and BNB feeds it uses as the ETH and BNB fallbacks, so it needs no change.
// Like the live main oracles, these have no growth-rate cap (snapshot interval 0): updateSnapshot() is a no-op and
// never calls RedStoneOracle.updateAssetPrice, which the RedStoneOracle does not implement.
//
// A VIP sets each one as the asset's FALLBACK oracle on the ResilientOracle.
// Deploy order matters only for asBNB, which takes the slisBNB fallback's address.
const func: DeployFunction = async ({ getNamedAccounts, deployments, network }: HardhatRuntimeEnvironment) => {
  const { deploy } = deployments;
  const { deployer } = await getNamedAccounts();

  const { wBETH, slisBNBStakeManager, slisBNB, asBNB, acm } = ADDRESSES[network.name];
  const ETH = assets[network.name].find(asset => asset.token === "ETH");
  const redStoneOracle = await ethers.getContract("RedStoneOracle");

  // No growth-rate cap, as for the main oracles deployed in 5-deploy-bnb-lst-oracles.ts and 21-deploy-asBNB-oracle.ts:
  // [usdOracle, annualGrowthRate, snapshotInterval, initialSnapshotMaxExchangeRate, initialSnapshotTimestamp, acm, snapshotGap]
  const uncapped = (usdOracle: string) => [usdOracle, 0, 0, 0, 0, acm, 0];

  await deploy("WBETHRedStoneOracle", {
    contract: "WBETHOracle",
    from: deployer,
    log: true,
    deterministicDeployment: false,
    skipIfAlreadyDeployed: true,
    args: [wBETH, ETH?.address, ...uncapped(redStoneOracle.address)],
  });

  const slisBNBFallback = await deploy("SlisBNBRedStoneOracle", {
    contract: "SlisBNBOracle",
    from: deployer,
    log: true,
    deterministicDeployment: false,
    skipIfAlreadyDeployed: true,
    args: [slisBNBStakeManager, slisBNB, ...uncapped(redStoneOracle.address)],
  });

  await deploy("AsBNBRedStoneOracle", {
    contract: "AsBNBOracle",
    from: deployer,
    log: true,
    deterministicDeployment: false,
    skipIfAlreadyDeployed: true,
    args: [asBNB, slisBNB, ...uncapped(slisBNBFallback.address)],
  });
};

export default func;
func.tags = ["bnb-lst-redstone-fallback-oracles"];
func.skip = async (hre: HardhatRuntimeEnvironment) => hre.network.name !== "bscmainnet";
