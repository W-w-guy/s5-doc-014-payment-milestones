# -*- coding: utf-8 -*-
import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = os.path.join(HERE, "pkg")
if PKG not in sys.path:
    sys.path.insert(0, PKG)

DATA = os.path.join(HERE, "data")
CONTRACTS = os.path.join(DATA, "contracts")


@pytest.fixture(scope="session")
def expected():
    with open(os.path.join(DATA, "expected.json"), encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture(scope="session")
def contracts():
    """读磁盘上的合同正文（不是内存里的字面量）——这样夹具被人改过也能发现。"""
    out = {}
    for name in sorted(os.listdir(CONTRACTS)):
        if name.endswith(".txt"):
            with open(os.path.join(CONTRACTS, name), encoding="utf-8") as f:
                out[name[:-4]] = f.read()
    return out
