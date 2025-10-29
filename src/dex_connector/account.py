from __future__ import annotations

from dataclasses import dataclass
from threading import Lock
from typing import Any, Dict, Optional

from eth_account import Account
from eth_account.signers.local import LocalAccount
from web3 import Web3

from .config import ChainConfig


@dataclass
class SignedTransaction:
    raw_transaction: bytes
    hash: bytes
    tx: Dict[str, Any]


class NonceManager:
    """Lightweight nonce manager with optimistic local increments."""

    def __init__(self, web3: Web3, address: str) -> None:
        self._web3 = web3
        self._address = Web3.to_checksum_address(address)
        self._lock = Lock()
        self._next_nonce: Optional[int] = None

    def sync(self) -> int:
        with self._lock:
            nonce = self._web3.eth.get_transaction_count(self._address, "pending")
            self._next_nonce = nonce
            return nonce

    def peek(self) -> int:
        with self._lock:
            if self._next_nonce is None:
                return self.sync()
            return self._next_nonce

    def next(self) -> int:
        with self._lock:
            if self._next_nonce is None:
                self._next_nonce = self._web3.eth.get_transaction_count(self._address, "pending")
            nonce = self._next_nonce
            self._next_nonce += 1
            return nonce

    def mark_used(self, nonce: int) -> None:
        with self._lock:
            if self._next_nonce is None or nonce >= self._next_nonce:
                self._next_nonce = nonce + 1


class AccountManager:
    """Manages private key backed account operations and gas/nonce handling."""

    def __init__(self, web3: Web3, chain_config: ChainConfig, private_key: str) -> None:
        self.web3 = web3
        self.chain_config = chain_config
        self._account: LocalAccount = Account.from_key(private_key)
        self.address = self._account.address
        self.nonce_manager = NonceManager(web3, self.address)

    def base_transaction(self) -> Dict[str, Any]:
        nonce = self.nonce_manager.next()
        base: Dict[str, Any] = {
            "chainId": self.chain_config.chain_id,
            "from": self.address,
            "nonce": nonce,
        }

        if self.chain_config.is_eip1559:
            latest_block = self.web3.eth.get_block("latest")
            base_fee = latest_block.get("baseFeePerGas")
            if base_fee is None:
                raise RuntimeError("Latest block missing baseFeePerGas; cannot craft EIP-1559 transaction")

            try:
                priority_fee = int(self.web3.eth.max_priority_fee)
            except Exception:  # noqa: BLE001 - gracefully handle unsupported RPCs
                priority_fee = int(self.web3.to_wei(2, "gwei"))

            base["maxPriorityFeePerGas"] = priority_fee
            # Provide a simple heuristic: 2x base fee + priority
            base["maxFeePerGas"] = int(base_fee * 2 + priority_fee)
            base["type"] = 2
        else:
            gas_price = int(self.web3.eth.gas_price)
            base["gasPrice"] = gas_price

        return base

    def prepare_transaction(
        self,
        to: str,
        data: str,
        value: int = 0,
        gas_limit: Optional[int] = None,
        gas_buffer: float = 0.1,
        auto_gas: bool = True,
    ) -> Dict[str, Any]:
        tx: Dict[str, Any] = self.base_transaction()
        tx["to"] = Web3.to_checksum_address(to)
        tx["data"] = data
        tx["value"] = value

        if auto_gas:
            if gas_limit is None:
                estimation_payload = {**tx}
                estimation_payload.pop("type", None)  # some nodes reject type on estimation
                gas_estimate = self.web3.eth.estimate_gas(estimation_payload)
                buffered_gas = int(gas_estimate * (1 + gas_buffer))
                tx["gas"] = buffered_gas
            else:
                tx["gas"] = gas_limit
        elif gas_limit is not None:
            tx["gas"] = gas_limit

        return tx

    def sign_transaction(self, tx: Dict[str, Any]) -> SignedTransaction:
        signed = self._account.sign_transaction(tx)
        return SignedTransaction(raw_transaction=signed.rawTransaction, hash=signed.hash, tx=tx)

    def send_transaction(self, tx: Dict[str, Any]) -> bytes:
        signed = self.sign_transaction(tx)
        tx_hash = self.web3.eth.send_raw_transaction(signed.raw_transaction)
        self.nonce_manager.mark_used(tx["nonce"])
        return tx_hash

    def reset_nonce(self) -> int:
        return self.nonce_manager.sync()
