"""Two local observations, provided only when the host selects the corresponding inputs."""

import json
from modular_core import Pipeline, Result
from modular_core.experts.finger import State, step


def grayscale(frame: bytes):
    if type(frame) is not bytes or not 0 < len(frame) <= 65536:
        raise ValueError("Expected 1 to 65536 grayscale pixels")
    mean = sum(frame) / (255 * len(frame))

    def read(_):
        return Result(
            "observation",
            "image.mean",
            f"{mean:.3f}",
            f"Mean of {len(frame)} grayscale samples divided by 255",
        )

    return read


def contact(state, surface, duration, force):
    next_state, signals = step(state, surface, duration, force)

    def read(_):
        return Result(
            "observation",
            "finger.contact",
            f"intensity={signals['intensity']:.3f}, delta_t={signals['delta_t']:.3f}",
            "Simulated finger, dimensionless. Unpleasantness and pain unknown.",
        )

    return next_state, read


if __name__ == "__main__":
    app = Pipeline(tools=False)
    app.hub.mount("image", grayscale(bytes([0, 64, 191, 255])))
    state, sensor = contact(State(), surface=-0.5, duration=1, force=0.4)
    app.hub.mount("touch", sensor)
    for row in app.inspect("Summarize these two observations.").packet.records:
        print(json.loads(row))
    app.hub.remove("touch")
    print(app.inspect("How bright is this sample?").prompt)
