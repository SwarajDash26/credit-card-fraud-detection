"""Normal (legitimate) spending, day by day from 2019 to 2025.

Each cardholder shops according to their habits, adjusted by that month's economy:
amount = base amount for the category x category price index x state price level x noise.
Includes the hard legitimate cases: trips, big one-off purchases, holiday spikes, new devices,
occasional declines.
"""


def simulate_legit(cardholders, merchants, economy, config, rng):
    raise NotImplementedError
