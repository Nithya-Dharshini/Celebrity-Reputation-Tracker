pragma solidity ^0.8.20;

interface IVRFCoordinator {
    function requestRandomWords(
        bytes32 keyHash,
        uint64 subId,
        uint16 minConfirmations,
        uint32 callbackGasLimit,
        uint32 numWords
    ) external returns (uint256 requestId);
}

contract SecureRandomConsumer {
    address public owner;
    address public coordinator;
    uint256 public lastRequestId;
    uint256 public lastRandomWord;

    constructor(address coordinator_) {
        owner = msg.sender;
        coordinator = coordinator_;
    }

    modifier onlyOwner() {
        require(msg.sender == owner, "not owner");
        _;
    }

    function transferOwnership(address newOwner) external onlyOwner {
        require(newOwner != address(0), "zero address");
        owner = newOwner;
    }

    function setCoordinator(address c) external onlyOwner {
        require(c != address(0), "zero address");
        coordinator = c;
    }

    function requestRandom(
        bytes32 keyHash,
        uint64 subId,
        uint16 minConfirmations,
        uint32 callbackGasLimit
    ) external onlyOwner returns (uint256) {
        uint32 numWords = 1;
        uint256 requestId = IVRFCoordinator(coordinator).requestRandomWords(
            keyHash,
            subId,
            minConfirmations,
            callbackGasLimit,
            numWords
        );
        lastRequestId = requestId;
        return requestId;
    }

    function fulfillRandomWords(uint256 requestId, uint256[] calldata randomWords) external {
        require(msg.sender == coordinator, "unauthorized");
        require(requestId == lastRequestId, "invalid request");
        require(randomWords.length > 0, "no words");
        lastRandomWord = randomWords[0];
    }

    function getRandom() external view returns (uint256) {
        return lastRandomWord;
    }
}
