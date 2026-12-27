# M6 | Pre-training decisions

Train no-reference residual PPO from scratch on the nominal M3 start with seeds 21, 42, 63, 84 and 105. Keep features, action limits, actor rate, noise schedule and updates fixed. This isolates reward at 25k. Defer changes to pedal authority and actor rate to a separate experiment.

Reward per 50 ms decision = 100 × (optimized nominal time to cover this station interval − elapsed seconds) − 0.01 × steering residual² − 0.04 × pedal residual². Use normalized squashed residuals. Interpolate the nominal time curve, clamping at finish. A finish adds zero, a failure or timeout subtracts 1000. Before discounting and regularization, a valid episode sums to 100 times the time saved. The stronger pedal cost follows the M4 intervention evidence.

Generate 12 development and 120 reserved cases with independent NumPy default_rng seeds 61001 and 61002. Use M4 uniform ranges and five-decimal rounding. Check disjointness against M4. No training or selection using the reserved or M5 cases.

Every 5k steps, rank deterministic checkpoints by fewer invalid development runs, then lower median paired loss against optimized on valid pairs. Require an improvement over 0.5 ms to replace an equally valid incumbent. Stop after four consecutive non-improvements once 25k is reached, or at 250k. Restore the selected checkpoint for replay. Freeze all five selections before scoring.

Compare selected and fixed 25k M6 to archived no-reference 25k and 250k and optimized on identical reserved starts. Report paired differences, wins, failures and minimum clearance. Positive loss means slower. Also compare selected to M6 25k to assess selection. Do not promote unless all runs are valid and the upper 95% scenario bootstrap bound of median loss against optimized is below zero. Keep seed 84 and the three existing M5 cases for illustration only.
