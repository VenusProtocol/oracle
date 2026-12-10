import { DeployFunction } from "hardhat-deploy/dist/types";
import { HardhatRuntimeEnvironment } from "hardhat/types";

// Stork's contract on BNB Chain, which stores every Stork feed
const STORK = "0x7D06cc8210228365896A3cc8Aac88c5551529112";

// keccak256("SUSNUSD_RR_NOON"): Stork's sUSN redemption-rate feed, pushed hourly. Its value is the USN per sUSN of
// the Ethereum sUSN vault, so USN counts as exactly $1 despite the USD in the name.
const SUSN_FEED_ID = "0x77003d6da8f95711efa901495c607c987dfaedd55d24c6f935286f2851ed915e";

const func: DeployFunction = async ({ getNamedAccounts, deployments }: HardhatRuntimeEnvironment) => {
  const { deploy } = deployments;
  const { deployer } = await getNamedAccounts();

  // The adapter reads the feed without Stork's 1-hour age check. It replaces the first build, which read with that
  // check and so reverted for the few seconds before each hourly push. That build stays recorded under the original
  // name; the ChainlinkOracle points at it until a VIP switches sUSN's feed.
  await deploy("sUSN_StorkChainlinkAdapter_Unsafe", {
    contract: "StorkChainlinkAdapter",
    from: deployer,
    log: true,
    deterministicDeployment: false,
    skipIfAlreadyDeployed: true,
    args: [STORK, SUSN_FEED_ID],
  });
};

export default func;
func.tags = ["sUSN-stork-adapter"];
func.skip = async (hre: HardhatRuntimeEnvironment) => hre.network.name !== "bscmainnet";
