import random

import pytest
from stellar_sdk import Keypair

from orbit.muxed import MuxedAddressError, muxed_id_of, new_muxed_id, to_account_id, to_muxed
from tests.conftest import account


def test_round_trip():
    account = Keypair.random().public_key
    address = to_muxed(account, 42)
    assert address.startswith("M")
    assert to_account_id(address) == account
    assert muxed_id_of(address) == 42


def test_large_ids_survive():
    account = Keypair.random().public_key
    big = 2**63 - 1
    assert muxed_id_of(to_muxed(account, big)) == big


def test_plain_account_passes_through():
    account = Keypair.random().public_key
    assert to_account_id(account) == account
    assert muxed_id_of(account) is None


@pytest.mark.parametrize("bad", ["", "MNOTANADDRESS", "G" + "A" * 54])
def test_invalid_addresses_rejected(bad):
    with pytest.raises(MuxedAddressError):
        to_account_id(bad)


def test_new_id_avoids_taken_ids():
    taken = set(range(1, 6))
    ids = {new_muxed_id(taken, rng=random.Random(7)) for _ in range(20)}
    assert not (ids & taken)
    assert all(1 <= value < 2**63 for value in ids)
