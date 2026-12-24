"""Inference only. The public reference identifies the reviewed local inputs."""

import hashlib
from io import BytesIO
from pathlib import Path

import numpy as np

NOTEBOOK_SHA = "6d493d49b904848c35b4a0f4b0d698e29f62f17de18276b2ff1191b9327234b5"
WEIGHTS_SHA = "2d2d9756d8130f6fa041b68120bfa9920b6b5b86df1a32cebebafcaf290b03d5"
SHAPES = ((7, 48), (48,), (48, 48), (48,), (48, 3), (3,))


def checked_bytes(path: Path, expected: str) -> bytes:
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"{path.name} differs from the reviewed M0 input")
    return data


class FrozenDQN:
    def __init__(self, data: bytes):
        with np.load(BytesIO(data), allow_pickle=False) as archive:
            keys = [f"arr_{i}" for i in range(len(SHAPES))]
            if sorted(archive.files) != keys:
                raise ValueError("Expected exactly arr_0 through arr_5")
            self.params = tuple(archive[key] for key in keys)
        for key, value, shape in zip(keys, self.params, SHAPES, strict=True):
            if value.shape != shape or value.dtype != np.float32 or not np.isfinite(value).all():
                raise ValueError(f"{key} must be finite float32 with shape {shape}")
            value.setflags(write=False)

    def forward(self, state):
        x = np.asarray(state, dtype=np.float32)
        if x.shape != (7,) or not np.isfinite(x).all():
            raise ValueError("Expected seven finite observations")
        w1, b1, w2, b2, w3, b3 = self.params
        h1 = np.maximum(x @ w1 + b1, 0)
        h2 = np.maximum(h1 @ w2 + b2, 0)
        return h2 @ w3 + b3

    def __call__(self, state):
        return int(self.forward(state).argmax())
