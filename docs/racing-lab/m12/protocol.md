# M12 | Lesmo and tyre-state transfer

Extend the M11 vehicle through both right-hand Lesmos to 3,150 m. Keep the controller, tyre state, brake pressure, sensor queue and grip estimate continuous. Use the same route, thermal dynamics and delayed measurements for the M11 controller (frozen M7 residuals) and M12 (PPO fine-tuned from each matching checkpoint). Preserve the original progress feature up to 2,400 m, then clamp it for M11. M12 adds tyre and route features.

Train on stream 12001, select using 12 development starts from 12002 and evaluate once on 60 reserved starts from 12003. Five seeds, each in six conditions. Keep every invalid outcome. Compare paired finishes and clearance before considering deployment. Require no extra failures and a positive median paired time saving to recommend M12. Report heat and wear costs and separate the Lesmo split. Reuse M11 held-out telemetry only as a display reference. Temperatures, wear and associated parameters are hypotheses.
