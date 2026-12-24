# Keep keys outside the database

Allocate a fresh 256-bit key per profile. Store only ciphertext, a slot digest, a key handle, an expiry and a state. Bind UID, namespace, slot, key ID, expiry and schema as authenticated data.

## Tradeoff

One vault-wide key simplifies loading but makes individual key retirement impossible. A separate platform item costs a key store round trip per profile. Slot hashes can still reveal guessed aliases to a local observer.

## Check

A ciphertext copied between slots fails authentication. The Keychain integration test confirms the key disappears after erasure.

[vault.py](../../src/duet/vault.py) · [keys.py](../../src/duet/keys.py) · [Diagram source](../diagrams/02-vault.dot)

![Keep keys outside the database](../diagrams/02-vault.svg)
