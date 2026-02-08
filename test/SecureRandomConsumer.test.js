const { expect } = require("chai");
const { ethers } = require("hardhat");

describe("SecureRandomConsumer", function () {
  it("deploys and sets owner", async function () {
    const [deployer, other] = await ethers.getSigners();
    const factory = await ethers.getContractFactory("SecureRandomConsumer");
    const contract = await factory.deploy(ethers.ZeroAddress);
    await contract.waitForDeployment();
    const owner = await contract.owner();
    expect(owner).to.equal(deployer.address);
  });

  it("allows owner to set coordinator", async function () {
    const [deployer, other] = await ethers.getSigners();
    const factory = await ethers.getContractFactory("SecureRandomConsumer");
    const contract = await factory.deploy(ethers.ZeroAddress);
    await contract.waitForDeployment();
    const tx = await contract.setCoordinator(other.address);
    await tx.wait();
    const coord = await contract.coordinator();
    expect(coord).to.equal(other.address);
  });
});
