"""Generate a synthetic LOBSTER-format message file for replay testing.

Usage:
    uv run python scripts/generate_sample_data.py --out data/lobster_sample.txt --n 10000
"""

from __future__ import annotations

import argparse
import random


def generate(path: str, n: int, seed: int = 42) -> None:
    rng = random.Random(seed)
    price = 10000  # in 1e-4 units -> $100.00
    with open(path, "w") as fh:
        for i in range(n):
            t = i * 0.01
            direction = 1 if rng.random() < 0.5 else -1
            msg_type = rng.choice([1, 2, 3, 4, 5, 7])
            size = rng.randint(1, 500)
            if rng.random() < 0.1:
                price += rng.choice([-1, 1])
            price = max(5000, price)
            oid = f"{i:08d}"
            fh.write(f"{t:.2f} {msg_type} {oid} {size} {price} {direction}\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate sample LOBSTER data")
    parser.add_argument("--out", default="data/lobster_sample.txt")
    parser.add_argument("--n", type=int, default=10000)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    generate(args.out, args.n, args.seed)
    print(f"Wrote {args.n} messages to {args.out}")


if __name__ == "__main__":
    main()
