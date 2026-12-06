// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// Registre d'ancrage des attestations W3C Verifiable Credential (Track 6).
/// Seule l'empreinte SHA-256 de la VC est stockée. Aucune donnée d'identité on-chain.
contract TuniSovereignLedger {
    struct Anchor {
        bytes32 credentialHash;   // SHA-256 de la VC canonique
        string credentialId;      // ex. "VC-001"
        uint256 timestamp;
        address issuer;
    }

    address public immutable owner;
    mapping(address => bool) public authorizedIssuers;
    mapping(bytes32 => Anchor) private anchors;        // credentialHash => Anchor
    mapping(bytes32 => bytes32) private hashById;      // keccak256(credentialId) => credentialHash

    event IssuerAuthorized(address indexed issuer);
    event CredentialAnchored(
        bytes32 indexed credentialHash,
        string credentialId,
        address indexed issuer,
        uint256 timestamp
    );

    modifier onlyOwner() {
        require(msg.sender == owner, "Only owner");
        _;
    }

    modifier onlyIssuer() {
        require(authorizedIssuers[msg.sender], "Unauthorized issuer");
        _;
    }

    constructor() {
        owner = msg.sender;
        authorizedIssuers[msg.sender] = true;
        emit IssuerAuthorized(msg.sender);
    }

    function authorizeIssuer(address issuer) external onlyOwner {
        authorizedIssuers[issuer] = true;
        emit IssuerAuthorized(issuer);
    }

    function anchorCredential(bytes32 credentialHash, string calldata credentialId)
        external
        onlyIssuer
    {
        require(credentialHash != bytes32(0), "Empty hash");
        require(anchors[credentialHash].timestamp == 0, "Hash already anchored");
        bytes32 idKey = keccak256(bytes(credentialId));
        require(hashById[idKey] == bytes32(0), "Credential id already anchored");

        anchors[credentialHash] = Anchor(credentialHash, credentialId, block.timestamp, msg.sender);
        hashById[idKey] = credentialHash;
        emit CredentialAnchored(credentialHash, credentialId, msg.sender, block.timestamp);
    }

    function isAnchored(bytes32 credentialHash) external view returns (bool) {
        return anchors[credentialHash].timestamp != 0;
    }

    function getAnchor(bytes32 credentialHash)
        external
        view
        returns (string memory credentialId, uint256 timestamp, address issuer)
    {
        Anchor storage a = anchors[credentialHash];
        require(a.timestamp != 0, "Not anchored");
        return (a.credentialId, a.timestamp, a.issuer);
    }

    function hashOfCredentialId(string calldata credentialId) external view returns (bytes32) {
        return hashById[keccak256(bytes(credentialId))];
    }
}