# 🌐 ChainNode: Enterprise-Grade Blockchain & AI Fraud System

<div align="center">

**Air University · Cryptography Final Project**

[![Python Version](https://img.shields.io/badge/Python-3.11+-3776AB.svg?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Cryptography](https://img.shields.io/badge/Security-ECDSA_SECP256K1-success.svg?style=for-the-badge&logo=security&logoColor=white)](https://en.wikipedia.org/wiki/Elliptic_Curve_Digital_Signature_Algorithm)
[![Framework](https://img.shields.io/badge/Framework-Flask-000000.svg?style=for-the-badge&logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![Machine Learning](https://img.shields.io/badge/AI-Isolation_Forest-F7931E.svg?style=for-the-badge&logo=scikit-learn&logoColor=white)](https://scikit-learn.org/)

A real, working multi-node blockchain featuring cryptographic transactions, Proof-of-Work mining, two-layer AI fraud detection, database persistence, and an analytics dashboard with explainable ML. **Every component is genuinely functional—not a static simulation.**

---

### 👥 Development Team
**Syed Ahtsham Hussain Shah** (242364) · **Huzaifah Bin Naeem** (242298) · **Ahmed Najam** (242320) · **Hanzala Khan** (242302)

**Supervisor:** Ms. Maila Zahra

</div>

---

## 🗺️ Table of Contents
1. [What It Does](#-what-it-does)
2. [Setup & Installation](#%EF%B8%8F-setup--installation)
3. [Running the System](#%EF%B8%8F-running-the-system)
4. [Walkthrough & Testing](#-walkthrough--try-it-yourself)
5. [Architecture](#-architecture)
6. [How Fraud Detection Works](#-how-fraud-detection-works-your-novelty)
7. [Test Suite Status](#%EF%B8%8F-test-cases-from-report-section-5)
8. [REST API Endpoints](#-rest-api-endpoints)
9. [Tech Stack](#-tech-stack)
10. [Blockchain Realness Check](#-why-this-is-a-real-blockchain-not-a-simulation)
11. [Known Limitations](#-known-limitations-honest)

---

## ⚡ What It Does

### ⛓️ Core Blockchain
* **Real ECDSA Wallets**: Generates SECP256K1 key pairs (the same curve Bitcoin uses) with PEM file export/import.
* **Cryptographic Signatures**: Transactions are signed with private keys and verified via public keys.
* **Block Hashing & Merkle Trees**: Blocks are hashed using SHA-256 and linked sequentially. Transactions inside each block are compiled into a Merkle root for tamper-proofing.
* **Proof-of-Work Mining**: Miners brute-force a nonce to satisfy the target difficulty (leading zeros).
* **SQLite Persistence**: Complete blockchain ledger, state, and wallet balances survive system restarts.

### 🛡️ Fraud Detection (Two-Layer Engine)
* **Layer 1 (Rules)**: Validates cryptographic signatures, blacklists, transaction amount caps, burst-rate limits, and double-spend attempts.
* **Layer 2 (Isolation Forest ML)**: Features a scikit-learn anomaly detection model trained on confirmed blockchain history.
* **Explainable AI (XAI)**: Displays a feature-level Z-score breakdown to detail *why* an anomalous transaction was flagged.

### 📡 P2P Gossip & Consensus
* **Node Gossip**: Nodes broadcast and receive transactions and blocks over HTTP network requests.
* **Nakamoto Consensus**: Resolves network forks automatically by adopting the longest valid chain from peers.
* **Health Monitoring**: Nodes monitor peer status using `/api/peer_health` endpoints.

### 📊 Dashboard & Web UI
* **Live Dashboard**: Auto-refreshing status dashboard (pings node state every 3 seconds).
* **Interactive Explorer**: Allows users to drill down into block headers, transactions, and Merkle proofs.
* **Interactive Analytics**: Displays 5 live charts using Chart.js (cumulative tx, blocks, volume, risk, nonces).
* **API Documentation**: Interactive documentation page listing all active HTTP endpoints.

---

## ⚙️ Setup & Installation

Requires **Python 3.11+**.

```bash
# 1. Install dependencies
pip install -r requirements.txt
pip install pytest

# 2. Run test suite (20 tests should pass)
python -m pytest tests/ -v
```

---

## 🕹️ Running the System

### A. Run a Single Node
```bash
python run_node.py --port 5001
```
Open your browser to: [http://127.0.0.1:5001](http://127.0.0.1:5001)

### B. Run a 3-Node Network
```bash
python bootstrap_network.py
```
This script boots up three independent nodes on ports **5001, 5002, and 5003**, and automatically registers them as peers. 

> [!NOTE]
> Press **Ctrl+C** in the terminal to stop all nodes and clean up background processes.

---

## 🚶 Walkthrough — Try It Yourself

1. **Create Identities**: Go to [http://127.0.0.1:5001](http://127.0.0.1:5001) ➔ **Wallets** tab ➔ create wallets for *Alice*, *Bob*, and *Miner*.
2. **Inspect Wallets**: Click any wallet card to view its history, transaction stats, and private key export options.
3. **Execute Transaction**: Go to **Send** ➔ choose *Alice* as sender, *Bob* as receiver ➔ enter `25` ➔ click *Sign & Broadcast*.
4. **Verify Gossip**: Open Node 2 ([http://127.0.0.1:5002](http://127.0.0.1:5002)) ➔ the transaction appears in the **Mempool** tab as pending.
5. **Mine a Block**: On Node 1 ➔ Go to **Mine** tab ➔ select *Miner* ➔ click *Start Mining*.
6. **Consensus Sync**: All nodes (5001, 5002, 5003) now sync and show a chain length of `2`.
7. **Charts & Explorer**: Open the **Analytics** tab to view charts populating, or browse block contents in the **Explorer** tab.
8. **Inspect Endpoints**: View the **API** tab to see documentation for all endpoints.

### 💾 Test Persistence
* Terminate the network using **Ctrl+C**.
* Restart it: `python bootstrap_network.py`.
* All balances, wallet histories, and block states are fully reloaded from SQLite database files.

### 🛡️ Test Fraud Detection
* **Layer 1**: Try to send `15000` coins ➔ The system displays a red banner: *"amount exceeds max"* (blocked by Layer 1 rules).
* **Layer 2 (ML)**: Conduct 20+ transactions to automatically train the ML model. Once trained, anomalous transaction profiles will be highlighted in the **Fraud** tab with a detailed explanation of their outlier features.

---

## 🏗️ Architecture

```text
blockchain_cys_project/
├── core/         # Cryptographic engine (wallet, transaction, block, blockchain, mempool)
├── fraud/        # Two-layer fraud detection (rules + Isolation Forest + explainability)
├── network/      # P2P gossip + Nakamoto consensus
├── storage/      # SQLite persistence layer
├── api/          # Flask routes + server factory
├── web/          # Jinja2 templates (8 pages) + CSS styles + Javascript
├── tests/        # Pytest test suite (TC01-TC05 + integration tests)
└── data/         # SQLite databases and PEM keys (isolated per port)
```

### Dashboard Pages

| Page | Purpose |
| :--- | :--- |
| **Dashboard** | Node status overview with auto-refresh telemetry |
| **Wallets** | Keypair generator, database registration, and PEM export/import |
| **Wallet Detail** | Address-specific history, balances, and transaction logs |
| **Send** | Transaction form featuring cryptographic signing and network broadcast |
| **Mine** | Proof-of-work block miner trigger |
| **Explorer** | Ledger explorer showing headers, transactions, and Merkle tree roots |
| **Fraud** | ML engine dashboard showing rules status, blacklist stats, and XAI |
| **Analytics** | Live data visualizations using Chart.js |
| **Peers** | Gossip peer management, health status, and consensus trigger |
| **API** | Interactive REST API endpoint documentation |

---

## 🧠 How Fraud Detection Works (Your Novelty)

### Layer 1: Rule-Based Logic (Immediate)
* **ECDSA Validation**: Cryptographic signature must match the transaction data.
* **Address Check**: Reject self-sends and invalid wallet structures.
* **Ledger Constraints**: Double-spend checks against the mempool and chain, and an amount cap of `10,000` CRY.
* **Burst-Rate Limiter**: Blocks accounts sending more than `5` transactions within a `10`-second window.

### Layer 2: Isolation Forest Anomaly Detection (Statistical)
Each transaction is converted into a 7-dimensional behavioral feature vector:
$$\mathbf{x} = [\text{amount}, \text{sender\_tx\_count}, \text{sender\_avg\_amount}, \text{hour\_of\_day}, \text{sender\_total\_sent}, \text{time\_since\_last\_tx}, \text{receiver\_age}]$$

* **Training Loop**: Fits on all confirmed block transactions once the chain contains $\ge 20$ transactions, retraining automatically every $50$ transactions.
* **Outlier Rating**: Returns a scaled risk score $[0, 100]$.

### Explainability (XAI)
When a transaction is flagged, the `/api/explain/<tx_id>` endpoint calculates the Z-score deviation of each feature relative to the training distribution:
$$Z = \frac{|x_i - \mu_i|}{\sigma_i}$$
This isolates the specific metrics (e.g. unusually high transaction volume or time-of-day mismatch) that triggered the anomaly flag.

### Decision Policy
* **Score $\ge 75$**: **REJECT** transaction + blacklist the sender's wallet.
* **Score $40 - 75$**: **ACCEPT** transaction but flag it as suspicious in the Fraud panel.
* **Score $< 40$**: **ACCEPT** transaction (marked clean).

---

## 🧪 Test Cases (From Report Section 5)

| Case ID | Test Scenario | Status |
| :--- | :--- | :---: |
| **TC01** | Valid transaction acceptance and balance debit/credit | 🟢 **PASSED** |
| **TC02** | Invalid or tampered signature rejection | 🟢 **PASSED** |
| **TC03** | Insufficient balance (overdraft) mempool rejection | 🟢 **PASSED** |
| **TC04** | Double spending transaction rejection | 🟢 **PASSED** |
| **TC05** | Blacklisted wallet transaction blocking | 🟢 **PASSED** |

> [!TIP]
> **Total Test Coverage (20 tests)**: Includes ECDSA wallet generation, Proof-of-Work nonce mining, full-chain verification, SQLite backup/restore consistency, PEM file import/export key matching, ML explanation Z-scores, path traversal security, and block overdraft checks.

---

## web_app REST API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| **GET** | `/stats` | Returns node statistics (chain length, mempool length, peers) |
| **GET** | `/chain` | Returns the complete serialized blockchain |
| **GET** | `/mempool` | Returns the list of unconfirmed transactions |
| **GET** | `/api/analytics` | Returns aggregated time-series data for frontend charts |
| **GET** | `/api/explain/<tx_id>` | Returns the Z-score explanation data for flagged transactions |
| **GET** | `/api/peer_health` | Triggers a status check ping on all registered peers |
| **POST** | `/tx/receive` | Receives gossiped transactions from peer nodes |
| **POST** | `/block/receive` | Receives gossiped blocks and triggers consensus resolutions |
| **POST** | `/peers/register` | Registers a new peer node's URL into the database |
| **GET** | `/wallet/export/<addr>` | Downloads the wallet's private key `.pem` file |
| **POST** | `/wallet/import` | Restores a wallet from an uploaded `.pem` key file |

---

## 🛠️ Tech Stack

* **Language**: Python 3.11+
* **Cryptography**: `cryptography` library (ECDSA SECP256K1 + SHA-256)
* **Web Server**: Flask
* **Machine Learning**: `scikit-learn` (Isolation Forest) + NumPy & SciPy
* **Persistence**: SQLite (thread-safe native interface)
* **P2P Gossip**: HTTP transport layer (`requests`)
* **Frontend**: Jinja2 + Vanilla HTML5/CSS3/JS, Chart.js graphs
* **Typography**: JetBrains Mono + Space Grotesk
* **Testing**: pytest

---

## 🔍 Why This Is a Real Blockchain (Not a Simulation)

| Blockchain Attribute | System Implementation |
| :--- | :--- |
| **SHA-256 Block Hashes** | ✅ **Yes** — Every block hash is computed over block headers. |
| **Sequential Cryptographic Linkage** | ✅ **Yes** — Modifying a transaction invalidates all subsequent block hashes. |
| **Proof-of-Work Nonce Mining** | ✅ **Yes** — Mining requires CPU cycles to meet the zero-prefix requirement. |
| **Real Private/Public Key Cryptography** | ✅ **Yes** — Wallet identity uses asymmetric ECDSA SECP256K1 key pairs. |
| **Signature Verification** | ✅ **Yes** — Senders sign transaction payloads; nodes verify signatures before accepting. |
| **P2P Gossip Protocol** | ✅ **Yes** — Multiple independent Flask instances communicate state via HTTP APIs. |
| **Longest Valid Chain Consensus** | ✅ **Yes** — Nodes resolve forks by adopting the longest valid chain from peers. |
| **State Persistence** | ✅ **Yes** — Wallet keys, peers, mempools, and block registries survive server reboots. |

---

## ⚠️ Known Limitations (Honest)

* **Difficulty Target**: Fixed at `3` leading hex zeros to enable quick mining demonstrations.
* **Account-Based State**: Uses an account-based balance ledger rather than a UTXO model.
* **Initial Token Grants**: Automatically credits new wallets with `100` CRY to facilitate immediate testing.
* **Transaction Fees**: Transaction gas fees are not implemented.
* **Network Encryption**: Communication between nodes is sent over standard HTTP without TLS encryption (suitable for localhost demonstrations).
* **Smart Contracts**: Scoped out of consensus execution (limited to simple transaction time-locks).

---

## 📄 License

Academic Project — Air University. Free for educational use.
