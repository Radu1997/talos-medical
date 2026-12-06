"""Injectable oracle adapters for the physics environment.

Adapters translate raw backend outputs into canonical oracle records. Backends
are injected callables so the environment can run with cached data, a mock, or
the real Boltz/xTB/FEP runners without changing the environment.
"""
from onkorag.integrations.oracle_records import normalize_boltz, normalize_fep, normalize_xtb


class BoltzOracle:
    def __init__(self, predict, source="boltz"):
        if not callable(predict):
            raise ValueError("predict must be callable")
        self.predict = predict
        self.source = source

    def cheap(self, smiles):
        payload = dict(self.predict(smiles))
        payload.setdefault("source", self.source)
        return normalize_boltz(payload)

    def expensive(self, smiles):
        return self.cheap(smiles)


class XtbOracle:
    def __init__(self, barrier, level="GFN2-xTB"):
        if not callable(barrier):
            raise ValueError("barrier must be callable")
        self.barrier = barrier
        self.level = level

    def expensive(self, smiles):
        payload = dict(self.barrier(smiles))
        payload.setdefault("level", self.level)
        return normalize_xtb(payload)


class FepOracle:
    def __init__(self, delta, method="MBAR"):
        if not callable(delta):
            raise ValueError("delta must be callable")
        self.delta = delta
        self.method = method

    def expensive(self, smiles):
        payload = dict(self.delta(smiles))
        payload.setdefault("method", self.method)
        return normalize_fep(payload)
