#!/usr/bin/env python3
"""Standalone usage example for brain_client."""

from brain_client import BrainClient


def main() -> None:
    # Interactive prompt if no credentials are configured.
    client = BrainClient.login()

    sim = client.simulate("close / ts_mean(close, 20) - 1")
    sim.wait(verbose=True)  # blocks until done

    alpha = sim.get_alpha()
    print(f"Alpha ID : {sim.alpha_id}")
    print(f"Sharpe   : {alpha['is']['sharpe']}")
    print(f"Fitness  : {alpha['is']['fitness']}")

    pnl = sim.get_pnl()
    print(f"PnL records: {len(pnl.get('records', []))}")


if __name__ == "__main__":
    main()
