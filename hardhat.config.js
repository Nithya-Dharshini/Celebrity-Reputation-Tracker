require("@nomicfoundation/hardhat-toolbox");

module.exports = {
  solidity: {
    version: "0.8.20",
    settings: {
      optimizer: { enabled: true, runs: 200 }
    }
  },
  networks: (() => {
    const n = {
      hardhat: {},
      localhost: { url: "http://127.0.0.1:8545" }
    };
    if (process.env.SEPOLIA_RPC_URL) {
      n.sepolia = {
        url: process.env.SEPOLIA_RPC_URL,
        accounts: process.env.PRIVATE_KEY ? [process.env.PRIVATE_KEY] : []
      };
    }
    return n;
  })(),
  paths: {
    sources: "./contracts",
    tests: "./test",
    cache: "./cache",
    artifacts: "./artifacts"
  }
};
