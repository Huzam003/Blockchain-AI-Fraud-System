"""
Flask Application - REST API + Web UI server.

Every node runs an instance of this app on its own port.
Routes are grouped:
    /                       - Web UI pages (Jinja templates)
    /wallet/*               - Wallet management
    /tx/*                   - Transactions
    /chain, /block/*        - Chain inspection
    /mine                   - Trigger mining
    /peers/*                - P2P registration
    /fraud/*                - Fraud stats + flagged wallets
"""

import os
import time
from flask import Flask, request, jsonify, render_template, redirect, url_for, flash

from core.wallet import Wallet
from core.transaction import Transaction
from core.block import Block
from core.blockchain import Blockchain
from storage.db import Database
from storage.persistence import Persistence
from fraud.risk_scorer import RiskScorer
from network.peer import PeerNetwork
from network.consensus import resolve_conflicts


def create_app(port: int, data_dir: str = "data") -> Flask:
    """
    Build a fully wired Flask app for one node.
    Each node is identified by its port.
    """
    # Resolve dirs
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    template_dir = os.path.join(base_dir, "web", "templates")
    static_dir = os.path.join(base_dir, "web", "static")
    db_path = os.path.join(base_dir, data_dir, f"node_{port}.db")

    app = Flask(
        __name__,
        template_folder=template_dir,
        static_folder=static_dir,
    )
    app.secret_key = f"node-{port}-secret"

    # ---------- Wire up node state ----------

    db = Database(db_path)
    persistence = Persistence(db)
    blockchain = Blockchain(difficulty=3)
    scorer = RiskScorer(persistence=persistence)
    blockchain.fraud_checker = scorer
    my_url = f"http://127.0.0.1:{port}"
    network = PeerNetwork(persistence, my_url)

    # Load any existing chain + mempool from previous runs
    saved_chain = persistence.load_chain()
    if len(saved_chain) > 1:
        blockchain.load_persisted_chain(saved_chain)
    for tx in persistence.load_mempool():
        if tx.is_valid():
            blockchain.mempool.add(tx)

    # Stash on app for routes
    app.config["NODE"] = {
        "port": port,
        "url": my_url,
        "blockchain": blockchain,
        "persistence": persistence,
        "scorer": scorer,
        "network": network,
    }

    # ============================================================
    # Web UI Pages
    # ============================================================

    @app.route("/")
    def dashboard():
        bc = app.config["NODE"]["blockchain"]
        recent_blocks = list(reversed(bc.chain[-5:]))
        scorer = app.config["NODE"]["scorer"]
        return render_template(
            "dashboard.html",
            node_url=my_url,
            port=port,
            chain_length=bc.length(),
            mempool_size=bc.mempool.size(),
            peer_count=len(network.get_peers()),
            recent_blocks=recent_blocks,
            fraud_stats=scorer.stats(),
            difficulty=bc.difficulty,
        )

    @app.route("/wallet")
    def wallet_page():
        wallets = persistence.list_wallets()
        # Attach balance to each
        for w in wallets:
            w["balance"] = blockchain.get_balance(w["public_key"])
        return render_template("wallet.html", wallets=wallets, port=port)

    @app.route("/wallet/create", methods=["POST"])
    def wallet_create():
        label = request.form.get("label", "").strip() or f"Wallet-{int(time.time())}"
        w = Wallet()
        pem = w.public_key_pem()
        addr = w.address()
        persistence.save_wallet(pem, addr, label)
        blockchain.register_wallet(pem)
        # Save private key to local node-secure file (NOT shared with peers)
        priv_dir = os.path.join(base_dir, "data", f"keys_{port}")
        os.makedirs(priv_dir, exist_ok=True)
        with open(os.path.join(priv_dir, f"{addr}.pem"), "w") as f:
            f.write(w.private_key_pem())
        flash(f"Wallet '{label}' created with address {addr[:16]}...", "success")
        return redirect(url_for("wallet_page"))

    @app.route("/wallet/export/<address>")
    def wallet_export(address):
        """Download the private key file so user can back it up."""
        from flask import send_file, abort
        import re
        if not re.match(r"^[a-f0-9]{40}$", address):
            abort(400, "Invalid address format")
        priv_path = os.path.join(base_dir, "data", f"keys_{port}", f"{address}.pem")
        if not os.path.exists(priv_path):
            abort(404)
        return send_file(priv_path, as_attachment=True,
                         download_name=f"wallet_{address[:8]}.pem",
                         mimetype="application/x-pem-file")

    @app.route("/wallet/import", methods=["POST"])
    def wallet_import():
        """Restore a wallet from a previously-exported PEM file."""
        label = request.form.get("label", "").strip() or f"Imported-{int(time.time())}"
        pem_file = request.files.get("keyfile")
        if not pem_file:
            flash("No file provided", "error")
            return redirect(url_for("wallet_page"))
        pem_text = pem_file.read().decode("utf-8")
        try:
            w = Wallet.from_private_pem(pem_text)
        except Exception as e:
            flash(f"Invalid key file: {e}", "error")
            return redirect(url_for("wallet_page"))
        pem = w.public_key_pem()
        addr = w.address()
        persistence.save_wallet(pem, addr, label)
        blockchain.register_wallet(pem)
        priv_dir = os.path.join(base_dir, "data", f"keys_{port}")
        os.makedirs(priv_dir, exist_ok=True)
        with open(os.path.join(priv_dir, f"{addr}.pem"), "w") as f:
            f.write(pem_text)
        flash(f"Wallet '{label}' imported. Balance: {blockchain.get_balance(pem):.2f}", "success")
        return redirect(url_for("wallet_page"))

    @app.route("/wallet/<address>")
    def wallet_detail(address):
        """Per-wallet page: full transaction history + balance."""
        row = persistence.get_wallet_by_address(address)
        if not row:
            return "Wallet not found", 404
        pem = row["public_key"]
        history = []
        for block in blockchain.chain:
            for tx in block.transactions:
                if tx.sender == pem or tx.receiver == pem:
                    direction = "OUT" if tx.sender == pem else "IN"
                    other = tx.receiver if direction == "OUT" else (tx.sender or "COINBASE")
                    other_row = persistence.get_wallet_by_address(
                        # We don't have address-from-pem lookup, just show partial pem
                        ""
                    )
                    history.append({
                        "block": block.index,
                        "tx_id": tx.tx_id,
                        "direction": direction,
                        "other": other,
                        "amount": tx.amount,
                        "timestamp": tx.timestamp,
                        "risk": getattr(tx, "risk_score", 0),
                    })
        history.reverse()  # newest first
        return render_template(
            "wallet_detail.html",
            wallet=row,
            balance=blockchain.get_balance(pem),
            history=history,
            port=port,
        )

    @app.route("/send")
    def send_page():
        wallets = persistence.list_wallets()
        for w in wallets:
            w["balance"] = blockchain.get_balance(w["public_key"])
        return render_template("send.html", wallets=wallets, port=port)

    @app.route("/send", methods=["POST"])
    def send_submit():
        sender_addr = request.form["sender"]
        receiver_addr = request.form["receiver"]
        amount = float(request.form["amount"])

        sender_row = persistence.get_wallet_by_address(sender_addr)
        receiver_row = persistence.get_wallet_by_address(receiver_addr)
        if not sender_row or not receiver_row:
            flash("Invalid sender or receiver address", "error")
            return redirect(url_for("send_page"))

        # Load sender's private key
        priv_path = os.path.join(base_dir, "data", f"keys_{port}", f"{sender_addr}.pem")
        if not os.path.exists(priv_path):
            flash("Private key for sender not found on this node", "error")
            return redirect(url_for("send_page"))
        with open(priv_path) as f:
            sender_wallet = Wallet.from_private_pem(f.read())

        tx = Transaction(sender_row["public_key"], receiver_row["public_key"], amount)
        tx.sign(sender_wallet)
        ok, reason = blockchain.add_transaction(tx)
        if ok:
            persistence.save_mempool_tx(tx)
            network.broadcast_transaction(tx.to_dict())
            flash(f"Transaction broadcast! ID: {tx.tx_id[:12]}... (risk: {getattr(tx,'risk_score',0)})", "success")
        else:
            flash(f"Rejected: {reason}", "error")
        return redirect(url_for("send_page"))

    @app.route("/explorer")
    def explorer_page():
        return render_template(
            "explorer.html",
            chain=list(reversed(blockchain.chain)),
            port=port,
        )

    @app.route("/mining")
    def mining_page():
        wallets = persistence.list_wallets()
        return render_template(
            "mining.html",
            wallets=wallets,
            mempool=blockchain.mempool.all(),
            mempool_size=blockchain.mempool.size(),
            port=port,
        )

    @app.route("/mine", methods=["POST"])
    def mine_submit():
        miner_addr = request.form.get("miner")
        if not miner_addr:
            flash("Pick a miner wallet", "error")
            return redirect(url_for("mining_page"))
        row = persistence.get_wallet_by_address(miner_addr)
        if not row:
            flash("Unknown miner address", "error")
            return redirect(url_for("mining_page"))
        block = blockchain.mine_pending(row["public_key"])
        persistence.save_block(block)
        persistence.remove_mempool_txs([t.tx_id for t in block.transactions])
        network.broadcast_block(block.to_dict())
        flash(f"Mined block #{block.index} (nonce={block.nonce}, {len(block.transactions)} tx)", "success")
        return redirect(url_for("mining_page"))

    @app.route("/fraud")
    def fraud_page():
        flagged = persistence.list_flagged()
        # Build list of recent flagged tx from chain
        flagged_tx = []
        for block in reversed(blockchain.chain):
            for tx in block.transactions:
                if getattr(tx, "risk_score", 0) and tx.risk_score >= 40:
                    flagged_tx.append({
                        "tx_id": tx.tx_id,
                        "sender": tx.sender[:30] + "..." if tx.sender else "COINBASE",
                        "receiver": tx.receiver[:30] + "...",
                        "amount": tx.amount,
                        "risk": tx.risk_score,
                        "block": block.index,
                    })
                    if len(flagged_tx) >= 20:
                        break
        return render_template(
            "fraud.html",
            stats=scorer.stats(),
            flagged_wallets=flagged,
            flagged_tx=flagged_tx,
            port=port,
        )

    @app.route("/peers")
    def peers_page():
        return render_template(
            "peers.html",
            peers=network.get_peers(),
            my_url=my_url,
            port=port,
        )

    @app.route("/peers/add", methods=["POST"])
    def peers_add():
        url = request.form.get("url", "").strip()
        if network.add_peer(url):
            network.announce_self()
            flash(f"Peer added: {url}", "success")
        else:
            flash("Invalid peer URL", "error")
        return redirect(url_for("peers_page"))

    @app.route("/peers/sync", methods=["POST"])
    def peers_sync():
        replaced, msg = resolve_conflicts(blockchain, network)
        if replaced:
            # Clear old blocks and transactions to avoid orphaned/dangling transactions
            persistence.db.execute("DELETE FROM blocks")
            persistence.db.execute("DELETE FROM transactions")
            # Persist the whole new chain
            for block in blockchain.chain:
                persistence.save_block(block)
        flash(msg, "success" if replaced else "info")
        return redirect(url_for("peers_page"))

    @app.route("/api/docs")
    def api_docs_page():
        return render_template("api_docs.html", port=port)

    @app.route("/analytics")
    def analytics_page():
        return render_template("analytics.html", port=port)

    # ============================================================
    # JSON API (used by peers + JS polling)
    # ============================================================

    @app.route("/chain")
    def api_chain():
        return jsonify({"length": blockchain.length(), "chain": blockchain.to_dict_list()})

    @app.route("/mempool")
    def api_mempool():
        return jsonify({"count": blockchain.mempool.size(),
                        "transactions": [t.to_dict() for t in blockchain.mempool.all()]})

    @app.route("/stats")
    def api_stats():
        return jsonify({
            "port": port,
            "chain_length": blockchain.length(),
            "mempool_size": blockchain.mempool.size(),
            "peer_count": len(network.get_peers()),
            "fraud": scorer.stats(),
            "difficulty": blockchain.difficulty,
        })

    @app.route("/api/analytics")
    def api_analytics():
        """Time-series + aggregate data for the charts dashboard."""
        # Block-by-block series
        blocks_series = []
        cumulative_tx = 0
        for block in blockchain.chain:
            user_tx = sum(1 for tx in block.transactions if tx.sender)
            cumulative_tx += user_tx
            blocks_series.append({
                "index": block.index,
                "tx_count": user_tx,
                "cumulative_tx": cumulative_tx,
                "nonce": block.nonce,
                "timestamp": block.timestamp,
            })
        # Tx volume per block
        tx_volume = [
            {"block": b.index,
             "volume": sum(tx.amount for tx in b.transactions if tx.sender)}
            for b in blockchain.chain
        ]
        # Risk distribution
        risk_buckets = {"low (<40)": 0, "medium (40-75)": 0, "high (>=75)": 0}
        for b in blockchain.chain:
            for tx in b.transactions:
                if not tx.sender:
                    continue
                r = getattr(tx, "risk_score", 0) or 0
                if r >= 75: risk_buckets["high (>=75)"] += 1
                elif r >= 40: risk_buckets["medium (40-75)"] += 1
                else: risk_buckets["low (<40)"] += 1
        return jsonify({
            "blocks_series": blocks_series,
            "tx_volume": tx_volume,
            "risk_buckets": risk_buckets,
            "fraud_stats": scorer.stats(),
        })

    @app.route("/api/explain/<tx_id>")
    def api_explain_tx(tx_id):
        """Return ML feature breakdown for a transaction in the chain."""
        for block in blockchain.chain:
            for tx in block.transactions:
                if tx.tx_id == tx_id:
                    breakdown = scorer.explain(tx, blockchain)
                    return jsonify({
                        "tx_id": tx_id,
                        "risk_score": getattr(tx, "risk_score", 0),
                        "explanation": breakdown,
                    })
        return jsonify({"error": "tx not found"}), 404

    @app.route("/api/peer_health")
    def api_peer_health():
        """Check which peers are reachable right now."""
        import requests as rq
        peers = network.get_peers()
        results = []
        for peer in peers:
            try:
                r = rq.get(peer + "/stats", timeout=1.5)
                results.append({
                    "url": peer,
                    "online": r.status_code == 200,
                    "chain_length": r.json().get("chain_length") if r.status_code == 200 else None,
                })
            except Exception:
                results.append({"url": peer, "online": False, "chain_length": None})
        return jsonify({"peers": results})

    @app.route("/tx/receive", methods=["POST"])
    def api_tx_receive():
        """Peer gossiped a transaction to us."""
        data = request.get_json()
        if not data:
            return jsonify({"ok": False, "reason": "no data"}), 400
        tx = Transaction.from_dict(data)
        if blockchain.mempool.has(tx.tx_id):
            return jsonify({"ok": True, "reason": "already have it"})
        ok, reason = blockchain.add_transaction(tx)
        if ok:
            persistence.save_mempool_tx(tx)
            # Re-broadcast so the news spreads
            network.broadcast_transaction(tx.to_dict())
        return jsonify({"ok": ok, "reason": reason})

    @app.route("/block/receive", methods=["POST"])
    def api_block_receive():
        """Peer gossiped a newly-mined block."""
        data = request.get_json()
        if not data:
            return jsonify({"ok": False, "reason": "no data"}), 400
        block = Block.from_dict(data)
        # If it builds on our tip, accept directly
        if block.index == blockchain.length() and block.previous_hash == blockchain.chain[-1].hash:
            ok, reason = blockchain.add_block(block)
            if ok:
                persistence.save_block(block)
                persistence.remove_mempool_txs([t.tx_id for t in block.transactions])
                network.broadcast_block(block.to_dict())
            return jsonify({"ok": ok, "reason": reason})
        # Otherwise we may be behind - try to sync from peers
        if block.index >= blockchain.length():
            replaced, msg = resolve_conflicts(blockchain, network)
            if replaced:
                # Clear old blocks and transactions to avoid orphaned/dangling transactions
                persistence.db.execute("DELETE FROM blocks")
                persistence.db.execute("DELETE FROM transactions")
                for b in blockchain.chain:
                    persistence.save_block(b)
                return jsonify({"ok": True, "reason": f"synced: {msg}"})
        return jsonify({"ok": False, "reason": "block does not extend our chain"})

    @app.route("/peers/register", methods=["POST"])
    def api_peers_register():
        data = request.get_json()
        if not data or "url" not in data:
            return jsonify({"ok": False}), 400
        network.add_peer(data["url"])
        return jsonify({"ok": True, "peers": network.get_peers()})

    @app.route("/peers/list")
    def api_peers_list():
        return jsonify({"peers": network.get_peers(), "self": my_url})

    return app
