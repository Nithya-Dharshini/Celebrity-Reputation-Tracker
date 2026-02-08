const { ethers } = require("hardhat");

async function main() {
  const [deployer] = await ethers.getSigners();
  const factory = await ethers.getContractFactory("SecureRandomConsumer");
  const arg = process.argv.find((a) => a && /^0x[0-9a-fA-F]{40}$/.test(a));
  const envAddr = process.env.COORDINATOR;
  const coordinator = arg || envAddr || ethers.ZeroAddress;
  const contract = await factory.deploy(coordinator);
  await contract.waitForDeployment();
  const addr = await contract.getAddress();
  console.log(addr);
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
