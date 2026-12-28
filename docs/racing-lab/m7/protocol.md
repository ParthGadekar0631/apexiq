# M7 | Reliability and pace protocol

Fine-tune each of the five selected M6 PPO policies. Give the simulator and policy the same constant grip multiplier for each episode. Grip is known by assumption. The planner can use the current grip for calculating pedal force. Keep M6 and optimized unchanged for paired comparison. This tests the combined system, without attributing gains to any single mechanism.

Randomize grip (0.90–1.06), speed delta (±3 m/s) and leftward offset (±1.4 m) independently on reset. Oversample grip below 0.93 during training. Penalize proximity to estimated boundaries and taper residual authority at low grip. Keep the exact swept-body check for evaluation.

Choose checkpoints only on 16 development cases including the grip endpoints. Rank first by invalid count, then count below 0.03 m extra clearance, then median elapsed time. Validate every 5k steps and stop after four checks without a meaningful improvement (0.5 ms for time) or 60k additional steps. Freeze checkpoint hashes before evaluation.

Use 120 new uniform starts and 40 separate low-grip starts (0.90–0.93). Replay M6 case 105 and M4 case 97 as known regression examples only. All five seeds must finish every evaluation and regression start with positive extra clearance. Require a positive lower 95% scenario-bootstrap bound on time saved against optimized in both fresh groups and at least 80% of M6's median advantage on common uniform finishes. Report failures separately. These are engineering targets in the simulated domain only.
