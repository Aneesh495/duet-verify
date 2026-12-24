# Journal pending writes and deletion

A pending row precedes the key write. Only a committed active row permits a match. Erasure marks the slot deleting before retiring the key and removing the row.

## Tradeoff

A single transaction cannot cover two independent storage systems. Recovery retries deletion on startup, even if the key was already removed. A locked key store can block access until the operator unlocks it.

## Check

Interruptions after key creation, deletion marking and retirement leave no matchable profile after restart.

[vault.py](../../src/duet/vault.py) · [lab.py](../../src/duet/lab.py) · [Diagram source](../diagrams/03-recovery.dot)

![Journal pending writes and deletion](../diagrams/03-recovery.svg)
