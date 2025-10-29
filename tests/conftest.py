from __future__ import annotations

import pytest
from web3 import Web3
from web3.providers.eth_tester import EthereumTesterProvider

from dex_connector import DexConnector


@pytest.fixture
def eth_web3() -> Web3:
    return Web3(EthereumTesterProvider())


@pytest.fixture
def bnb_web3() -> Web3:
    return Web3(EthereumTesterProvider())


@pytest.fixture
def eth_connector(eth_web3: Web3) -> DexConnector:
    return DexConnector(chain="ethereum", web3=eth_web3)


@pytest.fixture
def bnb_connector(bnb_web3: Web3) -> DexConnector:
    return DexConnector(chain="bnb", web3=bnb_web3)
