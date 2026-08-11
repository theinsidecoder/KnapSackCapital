#!/usr/bin/env python3
"""
DynaFolio – Automated Portfolio Balancer using Dynamic Programming.
"""

import json
import argparse
import sys
import math
from typing import List, Dict, Tuple, Optional

# ----------------------------------------------------------------------
# Core Optimizer
# ----------------------------------------------------------------------

def optimize_portfolio(
    assets: List[Dict[str, float]],
    risk_tolerance: float,
    step: int = 5,
    risk_free: float = 0.02
) -> Tuple[Dict[str, float], Dict[str, float]]:
    """
    Find optimal allocation percentages via dynamic programming.

    Args:
        assets: List of dicts with keys 'name', 'return', 'volatility'.
        risk_tolerance: Maximum acceptable portfolio volatility (e.g., 0.15).
        step: Granularity of allocation percentages (e.g., 5 means 0,5,10,...,100).
        risk_free: Risk‑free rate for Sharpe ratio.

    Returns:
        (allocation_dict, stats_dict)
            allocation_dict: {asset_name: percentage}
            stats_dict: {'expected_return', 'volatility', 'sharpe_ratio'}
    """
    n = len(assets)
    # Discretization parameters
    max_pct = 100
    p_steps = max_pct // step + 1          # number of percentage levels
    SCALE = 10000                          # scale for integer risk units

    # Compute max risk (if 100% allocated to highest volatility asset)
    max_vol = max(a['volatility'] for a in assets)
    max_risk = int(max_vol * SCALE) + 1   # +1 for safety

    # DP table: dp[p_idx][r] = max return
    # p_idx corresponds to percentage = p_idx * step
    dp = [[-float('inf')] * (max_risk + 1) for _ in range(p_steps)]
    dp[0][0] = 0.0

    # choices[asset_idx][p_idx][r] = allocation for that asset at that state
    choices = []  # will store a list of 2D lists

    # Process each asset
    for idx, asset in enumerate(assets):
        ret = asset['return']
        vol = asset['volatility']
        # Pre‑compute risk contribution for each possible allocation (in scaled units)
        alloc_options = list(range(0, max_pct + 1, step))
        risk_options = [int((a / 100.0) * vol * SCALE) for a in alloc_options]
        ret_options = [(a / 100.0) * ret for a in alloc_options]

        # New DP for current asset
        new_dp = [[-float('inf')] * (max_risk + 1) for _ in range(p_steps)]
        # choices for this asset: store allocation that leads to each state
        choice_asset = [[None] * (max_risk + 1) for _ in range(p_steps)]

        for p_idx, pct in enumerate(alloc_options):
            for r in range(max_risk + 1):
                cur_ret = dp[p_idx][r]
                if cur_ret == -float('inf'):
                    continue
                # Try each possible allocation for this asset
                for alloc_idx, alloc in enumerate(alloc_options):
                    new_p_idx = p_idx + alloc_idx
                    if new_p_idx >= p_steps:
                        continue
                    new_r = r + risk_options[alloc_idx]
                    if new_r > max_risk:
                        continue
                    new_ret = cur_ret + ret_options[alloc_idx]
                    if new_ret > new_dp[new_p_idx][new_r]:
                        new_dp[new_p_idx][new_r] = new_ret
                        choice_asset[new_p_idx][new_r] = alloc

        dp = new_dp
        choices.append(choice_asset)

    # Find best state: percentage = 100 (p_idx = p_steps - 1) and risk <= tolerance
    risk_limit_scaled = int(risk_tolerance * SCALE)
    best_ret = -float('inf')
    best_r = None
    for r in range(min(risk_limit_scaled, max_risk) + 1):
        if dp[p_steps - 1][r] > best_ret:
            best_ret = dp[p_steps - 1][r]
            best_r = r

    if best_ret == -float('inf'):
        raise ValueError("No feasible allocation found. Increase risk tolerance or step size.")

    # Backtrack to recover allocations
    allocation_pct = {asset['name']: 0 for asset in assets}
    p_idx = p_steps - 1
    r = best_r
    for i in range(n - 1, -1, -1):
        alloc = choices[i][p_idx][r]
        allocation_pct[assets[i]['name']] = alloc
        # subtract this asset's contribution to go to previous state
        # we need to know previous p_idx and r
        # we can find previous p_idx by looking at the choices we made?
        # Since we didn't store previous p_idx and r, we can recompute using the allocation.
        # But we can also store prev pointers during DP. For simplicity, we'll recompute.
        # We can compute the risk contribution of this allocation:
        risk_contrib = int((alloc / 100.0) * assets[i]['volatility'] * SCALE)
        # The previous p_idx corresponds to percentage = (p_idx * step) - alloc
        prev_pct = p_idx * step - alloc
        prev_p_idx = prev_pct // step
        # previous r
        prev_r = r - risk_contrib
        # update for next iteration
        p_idx = prev_p_idx
        r = prev_r

    # Compute final portfolio statistics
    weights = {name: pct / 100.0 for name, pct in allocation_pct.items()}
    port_ret = sum(weights[name] * a['return'] for a in assets)
    port_var = sum((weights[name] ** 2) * (a['volatility'] ** 2) for a in assets)
    port_vol = math.sqrt(port_var)
    sharpe = (port_ret - risk_free) / port_vol if port_vol > 0 else 0.0

    stats = {
        'expected_return': port_ret,
        'volatility': port_vol,
        'sharpe_ratio': sharpe
    }

    return allocation_pct, stats


# ----------------------------------------------------------------------
# CLI and Helpers
# ----------------------------------------------------------------------

def generate_random_assets(num: int) -> List[Dict[str, float]]:
    """Generate random asset data for demonstration."""
    import random
    assets = []
    for i in range(num):
        name = f"Asset_{i+1}"
        ret = round(random.uniform(0.05, 0.25), 4)
        vol = round(random.uniform(0.10, 0.40), 4)
        assets.append({"name": name, "return": ret, "volatility": vol})
    return assets


def load_assets(filename: str) -> List[Dict[str, float]]:
    """Load asset list from JSON file."""
    with open(filename, 'r') as f:
        data = json.load(f)
    # validate
    for item in data:
        if not all(k in item for k in ('name', 'return', 'volatility')):
            raise ValueError("Each asset must have 'name', 'return', 'volatility'")
    return data


def main():
    parser = argparse.ArgumentParser(
        description="DynaFolio – Automated Portfolio Balancer using DP"
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--assets', type=str, help='JSON file with asset list')
    group.add_argument('--num_assets', type=int, help='Generate N random assets')
    parser.add_argument('--budget', type=float, required=True, help='Total investment amount')
    parser.add_argument('--risk_tolerance', type=float, required=True,
                        help='Maximum acceptable volatility (e.g., 0.15)')
    parser.add_argument('--step', type=int, default=5,
                        help='Allocation granularity in percent (default: 5)')
    parser.add_argument('--risk_free', type=float, default=0.02,
                        help='Risk‑free rate (default: 0.02)')
    args = parser.parse_args()

    if args.assets:
        assets = load_assets(args.assets)
    else:
        assets = generate_random_assets(args.num_assets)

    try:
        alloc, stats = optimize_portfolio(
            assets, args.risk_tolerance, args.step, args.risk_free
        )
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    # Output results
    print("\n" + "=" * 50)
    print("Optimal Allocation:")
    for name, pct in alloc.items():
        if pct > 0:
            print(f"  {name:8}  {pct:6.1f}%")
    print("\nPortfolio Statistics:")
    print(f"  Expected Return: {stats['expected_return']*100:.2f}%")
    print(f"  Volatility:      {stats['volatility']*100:.2f}%")
    print(f"  Sharpe Ratio:    {stats['sharpe_ratio']:.2f}  (risk‑free = {args.risk_free*100:.1f}%)")
    print(f"  Total Investment: ${args.budget:,.2f}")
    # Dollar amounts
    print("\nAllocation in Dollars:")
    for name, pct in alloc.items():
        if pct > 0:
            dollars = (pct / 100.0) * args.budget
            print(f"  {name:8}  ${dollars:,.2f}")
    print("=" * 50 + "\n")


if __name__ == "__main__":
    main()