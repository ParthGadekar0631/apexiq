# M9 | Frozen transfer protocol

Simulate 1,200–2,400 m in one run. Start at 72 m/s (approximately M2 exit speed) plus a uniform ±3 m/s and ±1.4 m lateral offset. No T1–2 history, reset or true grip preview for the estimator. Check Curva Grande exit at 1,800 m and the left and right curvature peaks at 2,147.5 and 2,192 m. These are approximate model stations.

Translate the M3 line optimizer to the second chicane, use the centerline through Curva Grande and normalize progress over the new segment. Preserve lookahead distances, orientation signs, actuator limits, M7 weights and M8 filter settings. Do not train or select weights on this segment.

Use 60 new seed-91002 starts in five groups of 12. Compare the conventional planner, five frozen M7 seeds with live grip and the same seeds with clean, noisy or stressed M8 sensors. Reuse M8 noise and dropout timing. The planner has nominal grip and no PPO correction. Separate the PPO effect under perfect grip knowledge from estimation cost by including a calibrated planner control as well. Evaluate speed only on common finishes. Report failure locations, clearance, turn splits and average absolute estimation errors separately in Curva Grande (1,200–1,800 m) and the Roggia approach and chicane (1,950–2,250 m).

Require all noisy runs valid, a positive median paired time saving versus the calibrated planner and lower mean error than holding entry grip across changing profiles in the Roggia window before calling transfer successful. Report any failure without retuning. The M8 first-chicane comparison is descriptive because the geometry and starts differ.
