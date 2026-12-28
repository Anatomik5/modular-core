"""Inspect the selected writer or run it with local model files."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path

from ..runtime import LocalModels
from . import QualifiedPipeline, Profile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question")
    parser.add_argument("--profile", type=Path, required=True, help="Frozen qualification JSON")
    parser.add_argument("--models", type=Path, help="Local model configuration (Windows)")
    args = parser.parse_args()
    try:
        profile = Profile.from_dict(json.loads(args.profile.read_bytes()))
        if args.models:
            with LocalModels.from_toml(args.models) as pool:
                result = QualifiedPipeline(profile, pool).answer(args.question)
        else:
            decision = QualifiedPipeline(profile).route(args.question)
            result = dict(decision=asdict(decision), winners=profile.winners, pinned=profile.pinned)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, RuntimeError, MemoryError, OSError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
