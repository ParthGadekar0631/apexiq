# ApexIQ Racing Lab

Independent simulation for Parth Gadekar. See the [Monza plan](../docs/racing-lab/monza-plan.md).
Use Python 3.13 in a dedicated environment from the Lab worktree root.

```powershell
py -3.13 -m venv racing_lab/.venv
$py = "racing_lab/.venv/Scripts/python.exe"
& $py -m pip install -r racing_lab/requirements.txt
& $py -m pip check
```

Keep the notebook and checkpoint outside Git. No V1 database, credentials, GPU,
network data feeds or notebook kernel are needed to run M0.

## Reproduce M0

From the same root, point these paths to the original local files.

```powershell
$env:M0_WEIGHTS = "$HOME/Downloads/racer_weights.npz"
& $py -m ruff check racing_lab
& $py -m pytest -q -s racing_lab/tests
& $py -m racing_lab.evaluate --notebook "$HOME/Downloads/Autonomous_Racing_AI.ipynb" --weights $env:M0_WEIGHTS
```

The runner checks both SHA-256 hashes and never executes notebook cells.
Each invocation creates a UTC folder under racing_lab/runs with episodes.csv
and manifest.json. Compare CSV hashes for repeatability. The Git revision and
local file hashes identify the implementation. Run from a clean checkout with Git installed.
Without M0_WEIGHTS the offline tests skip the two checkpoint-dependent tests. See the [M0 results](../docs/racing-lab/m0-results.md).

## M1 · Monza Race

[Three-driver comparison](../docs/racing-lab/m1/README.md). Update only the Lab environment using its pinned requirements above. V1 context is read from data/raw/20261222T041430Z-73902bcf/9912 under the supplied checkout and verified against the tracked manifest.

For local replay from the Lab worktree root use PowerShell.

```powershell
$py = "racing_lab/.venv/Scripts/python.exe"
$env:M1_V1 = "../ApexIQ"
& $py -m racing_lab.m1 --v1 $env:M1_V1 20261224T064932.494610Z-1
& $py -m racing_lab.m1 --v1 $env:M1_V1 20261224T064932.494610Z-1 20261224T065011.204849Z-4 20261224T065017.459562Z-81
& $py -m pytest -q racing_lab/tests
```

For new captures run `& $py -m racing_lab.m1_source 1` followed by `& $py -m racing_lab.m1_source 4 81`. Pass the printed folder names in that order. The SQLite rate limiter is shared across processes in this worktree. Avoid running other clients against the same quota simultaneously. Only complete snapshots have ready.json. Open comparison.svg and lap-*.svg under the new racing_lab/runs folder.

The M1_V1 test expects the three original snapshots. New downloads may differ. Leave M1_V1 and M0_WEIGHTS unset for synthetic tests without local data. GitHub Actions runs V1 checks separately.

## M2 geometry

Install the updated Lab requirements, then run `& $py -m racing_lab.m2_track`.
This caches the pinned [TUMFTM Monza data](https://github.com/TUMFTM/racetrack-database/tree/e59595d1f3573b30d1ded6a08984935b957688e0) locally. TUM lists LGPL-3.0 and credits [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). No third-party geometry is bundled. The smoothed centerline and image-derived widths support a Monza-inspired experiment only. They are not verified 2025 boundaries.

### Run the first chicane

Use the original archived inputs from M1, then run from the Lab worktree root.

```powershell
$py = "racing_lab/.venv/Scripts/python.exe"
& $py -m pip install -r racing_lab/requirements.txt
& $py -m racing_lab.m2_track
$env:M2_V1 = "../ApexIQ"
& $py -m racing_lab.m2 --v1 $env:M2_V1
& $py -m pytest -q racing_lab/tests -k m2
```

The first geometry fetch requires network access. Subsequent simulations are offline. Set M2_V1 only for a local integration test with archived data. Open chicane.svg in the printed run folder for the local track and speed view. See [M2 results and assumptions](../docs/racing-lab/m2/README.md).

## M3 · Racing-line optimization and residual PPO

[Read the results](../docs/racing-lab/m3/README.md). From the Lab worktree root use the dedicated Python 3.13 environment. The M2 geometry command fetches the pinned file only if absent. The checked-in M2 speed summary supplies the training reference. No V1 database or raw telemetry is required for M3.

```powershell
$py = "racing_lab/.venv/Scripts/python.exe"
& $py -m pip install -r racing_lab/requirements.txt
& $py -m racing_lab.m2_track
& $py -m racing_lab.m3_train
& $py -m racing_lab.m3_train --full
```

Use the folder printed by the full run in place of the recorded local folder below. Omit the weights option to skip the private notebook diagnostic. Scoring replays 60 PPO checkpoints, then includes 5 ms checks for the final policies and optimized baseline.

```powershell
$env:M3_RUN = "racing_lab/runs/M3-20261226T222325.107207Z"
& $py -m racing_lab.m3_evaluate $env:M3_RUN --weights "$HOME/Downloads/racer_weights.npz"
& $py -m racing_lab.m3_probe
& $py -m pytest -q racing_lab/tests -k m3
```

Generate history.svg by passing the printed score folder to `& $py -m racing_lab.m3_chart`. The chart requires all three seeds to finish at every checkpoint. Use scores.csv to inspect failures. Unset M3_RUN when testing without checkpoints. Full trajectories and trained weights stay in ignored run folders.

## M4 · Paired evaluation

[Results and diagnosis](../docs/racing-lab/m4/README.md). Reproduce the aggregate tables and figure offline from published simulated scores with the Lab requirements installed. Choose a fresh output folder because CSV writers preserve existing files.

```powershell
$py = "racing_lab/.venv/Scripts/python.exe"
$out = "racing_lab/runs/review-$(Get-Date -Format yyyyMMddHHmmss)"
& $py -m racing_lab.m4_summary docs/racing-lab/m4 $out
Copy-Item docs/racing-lab/m4/controls.csv $out
& $py -m racing_lab.m4_chart $out
```

Full simulation requires the local M2 geometry cache and original M3 checkpoint files matching the published hashes. Use the new M4 folder printed by the design command for a fresh evaluation.

```powershell
& $py -m racing_lab.m4_design $env:M3_RUN
# Set M4_RUN to the newly printed folder before running the next commands.
& $py -m racing_lab.m4_replay $env:M4_RUN
& $py -m racing_lab.m4_diagnose $env:M4_RUN
& $py -m pytest -q racing_lab/tests -k m4
```

The serial replay can resume interrupted cases in its original folder. Keep that folder tied to its input lock and code version. For local parity tests alone set M4_RUN to racing_lab/runs/M4-20261226T223653.185891Z. Leave it unset without the archived checkpoints.

## M5 · Interactive 3D replay

See the [offline viewer guide, model card and test log](../docs/racing-lab/m5/README.md). Generated HTML and replay JSON stay local.

## M6 · Pace-relative PPO and early stopping

[Protocol, results and replay guide](../docs/racing-lab/m6/README.md). Use the same pinned Lab Python environment, M4 archive with its M3 checkpoints and M2 geometry cache, and Node setup as M5. Keep weights, data and generated viewer files local.

```powershell
$py = "racing_lab/.venv/Scripts/python.exe"
$env:M4_RUN = "racing_lab/runs/M4-20261226T223653.185891Z"
$env:M6_RUN = "racing_lab/runs/M6-20261227T052628.093923Z"
$env:M0_WEIGHTS = "$HOME/Downloads/racer_weights.npz"

# For a fresh experiment run the following and set M6_RUN to its printed folder.
# & $py -m racing_lab.m6_train
# & $py -m racing_lab.m6_score $env:M6_RUN $env:M4_RUN --workers 6
# & $py -m racing_lab.m6_report $env:M6_RUN

# For the archived experiment use its existing scores and private checkpoints.
& $py -m racing_lab.m6_export $env:M6_RUN $env:M4_RUN --weights $env:M0_WEIGHTS
& $py -m pytest -q racing_lab/tests -k m6
Push-Location racing_lab/viewer
npm ci
npm run build:m6
npm run test:m6
Pop-Location
```

Open racing_lab/viewer/dist/m6.html. Omit --weights to exclude the separate DQN diagnostic. Use the M5 commands to rebuild the original index.html. A source checkout alone lacks the local models and geometry. The scorer defaults to one process. More workers use separate GEOS trees and preserve case order. Score files are created once per experiment.

## M7 · Grip-aware PPO

[Decision, methods and replay guide](../docs/racing-lab/m7/README.md). Use the pinned Lab environment and the private M4 and M6 archives described above. Run from the Lab worktree root. Keep generated HTML, geometry, JSON replay and weights local.

```powershell
$py = "racing_lab/.venv/Scripts/python.exe"
$env:M4_RUN = "racing_lab/runs/M4-20261226T223653.185891Z"
$env:M6_RUN = "racing_lab/runs/M6-20261227T052628.093923Z"
$env:M7_RUN = "racing_lab/runs/M7-20261228T063517.093905Z"

# For a new experiment, use the printed M7 folder instead of the archive.
# & $py -m racing_lab.m7_train $env:M6_RUN --workers 5
# & $py -m racing_lab.m7_score $env:M7_RUN $env:M6_RUN --workers 6
# & $py -m racing_lab.m7_report $env:M7_RUN

# The archived folder already has its own scores and model selection.
& $py -m racing_lab.m7_export $env:M7_RUN $env:M6_RUN $env:M4_RUN
& $py -m pytest -q racing_lab/tests -k m7
Push-Location racing_lab/viewer
npm ci
npm run build:m7
npm run test:m7
Pop-Location
```

Open racing_lab/viewer/dist/m7.html. Without private files the committed scores still support offline report verification. Leave M7_RUN unset to skip the archived checkpoint test. The replay examples and regression test are specific to the archived experiment.

## M8 · Changing surfaces and estimated grip

[Results, sensor assumptions and viewer guide](../docs/racing-lab/m8/README.md). Use the pinned Lab environment, private geometry and archived checkpoints. Run from the Lab worktree root. A source checkout can independently verify the committed result tables without private files.

```powershell
$py = "racing_lab/.venv/Scripts/python.exe"
$env:M4_RUN = "racing_lab/runs/M4-20261226T223653.185891Z"
$env:M6_RUN = "racing_lab/runs/M6-20261227T052628.093923Z"
$env:M7_RUN = "racing_lab/runs/M7-20261228T063517.093905Z"
$eight = "racing_lab/runs/M8-20261228T065711.633757Z"

# To rerun scoring, use the printed folder for $eight and generate its reports once.
# & $py -m racing_lab.m8_score $env:M7_RUN $env:M6_RUN --workers 6
# & $py -m racing_lab.m8_report $eight

& $py -m racing_lab.m8_export $eight $env:M7_RUN $env:M6_RUN $env:M4_RUN
& $py -m pytest -q racing_lab/tests -k m8
Push-Location racing_lab/viewer
npm ci
npm run build:m8
npm run test:m8
Pop-Location
```

Open racing_lab/viewer/dist/m8.html offline. Keep the generated HTML, replay JSON, geometry and weights local. Unset M6_RUN and M7_RUN to skip the optional local parity test on a source-only checkout.

## M9 · Curva Grande and Roggia

[Results and limitations](../docs/racing-lab/m9/README.md). Use the Lab environment and local M2 geometry. The archived folder already has scores, bands and reports. For a fresh run, uncomment scoring first, set $nine to the resulting folder, then generate its bands and reports once.

```powershell
$py = "racing_lab/.venv/Scripts/python.exe"
$env:M6_RUN = "racing_lab/runs/M6-20261227T052628.093923Z"
$env:M7_RUN = "racing_lab/runs/M7-20261228T063517.093905Z"
$env:M1_V1 = "../ApexIQ"
$nine = "racing_lab/runs/M9-20261228T075250.271641Z"
# & $py -m racing_lab.m9_score $env:M7_RUN $env:M6_RUN --workers 6
# & $py -m racing_lab.m9_bands $env:M1_V1 $nine
# & $py -m racing_lab.m9_report $nine
& $py -m racing_lab.m9_export $nine $env:M7_RUN $env:M6_RUN
& $py -m pytest -q racing_lab/tests -k m9
Push-Location racing_lab/viewer
npm ci
npm run build:m9
npm run test:m9
Pop-Location
```

Open racing_lab/viewer/dist/m9.html offline. Keep weights, geometry, race snapshots and generated viewer artifacts local. To verify the published summaries without those inputs, run `python -m pytest -q racing_lab/tests/test_m9_report.py -k archived_transfer` in the Lab environment.

## M10 · Continuous T1–T5

[Protocol, comparison and viewer guide](../docs/racing-lab/m10/README.md). Start from the Lab worktree root with the M2 geometry, M6/M7 checkpoints, M1 snapshots and the pinned environment. Keep generated files under the ignored dist and runs directories. The Blender builder uses a separate Python 3.13 environment. Run it as a standalone script in that environment because it initializes an empty Blender scene and writes formula.blend and formula.json.

```powershell
$py = "racing_lab/.venv/Scripts/python.exe"
$env:M6_RUN = "racing_lab/runs/M6-20261227T052628.093923Z"
$env:M7_RUN = "racing_lab/runs/M7-20261228T063517.093905Z"
$env:M1_V1 = "../ApexIQ"
$ten = "racing_lab/runs/M10-20261228T080953.754785Z"
$env:M10_JSON = "racing_lab/viewer/dist/m10.json"

# Fresh evaluation only. Set $ten to the new printed folder before generating tables.
# & $py -m racing_lab.m10_score $env:M7_RUN $env:M6_RUN --workers 6
# & $py -m racing_lab.m10_report $ten
# & $py -m racing_lab.m10_telemetry $ten --v1 $env:M1_V1

& $py -m racing_lab.m10_export $ten $env:M7_RUN $env:M6_RUN
# Fresh evaluation only, after export
# & $py -m racing_lab.m10_telemetry $ten --replay $env:M10_JSON

py -3.13 -m venv racing_lab/.venv/art
$art = "racing_lab/.venv/art/Scripts/python.exe"
& $art -m pip install bpy==5.3.1
& $art racing_lab/viewer/formula.py
& $py -m pytest -q racing_lab/tests -k m10
Push-Location racing_lab/viewer
npm ci
npm run build:m10
npm run test:m10
Pop-Location
```

Open racing_lab/viewer/dist/m10.html offline with WebGL 2 and floating-point render targets. The editable car is in the same directory. For a source-only audit of the score tables use `python -m pytest -q racing_lab/tests/test_m10_report.py -k archived_transfer` in the Lab environment.

## M11 · Tyres and braking

[Results and modelling limits](../docs/racing-lab/m11/README.md). Use the M10 prerequisites and the same private geometry and checkpoints. The archived run already contains score and validation tables. The standalone Blender builder writes formula11.blend and formula11.json into the ignored dist directory. The earlier formula model stays available.

```powershell
$py = "racing_lab/.venv/Scripts/python.exe"
$art = "racing_lab/.venv/art/Scripts/python.exe"
$env:M6_RUN = "racing_lab/runs/M6-20261227T052628.093923Z"
$env:M7_RUN = "racing_lab/runs/M7-20261228T063517.093905Z"
$env:M1_V1 = "../ApexIQ"
$env:M11_JSON = "racing_lab/viewer/dist/m11.json"
$eleven = "racing_lab/runs/M11-20261228T204245.906931Z"

# Optional calibration audit. Use an empty folder and compare fit.csv and bands.csv with docs/racing-lab/m11.
# New-Item -ItemType Directory racing_lab/runs/fit-audit
# & $py -m racing_lab.m11_fit $env:M1_V1 $env:M7_RUN $env:M6_RUN racing_lab/runs/fit-audit
# For a fresh evaluation run the next command and set $eleven to the printed directory.
# & $py -m racing_lab.m11_score $env:M7_RUN $env:M6_RUN --workers 6
& $py -m racing_lab.m11_export $eleven $env:M7_RUN $env:M6_RUN
# Fresh runs only
# & $py -m racing_lab.m11_report $eleven $env:M1_V1 $env:M11_JSON
& $art racing_lab/viewer/formula.py --m11
& $py -m pytest -q racing_lab/tests -k m11
Push-Location racing_lab/viewer
npm ci
npm run build:m11
npm run test:m11
Pop-Location
```

Open racing_lab/viewer/dist/m11.html offline. To audit the published tables without private files, unset M1_V1 and M11_JSON and run `python -m pytest -q racing_lab/tests/test_m11_report.py` from the Lab environment.

## M12 · Lesmo and tyres

[Evaluation and assumptions](../docs/racing-lab/m12/README.md). Use the M11 setup including its Blender asset, pinned Lab environment, local track, snapshots and checkpoints. The archived run already has scores and race bands. For new training set $twelve to the printed output folder and generate tables once. The scripts preserve existing experiment files.

```powershell
$py = "racing_lab/.venv/Scripts/python.exe"
$env:M6_RUN = "racing_lab/runs/M6-20261227T052628.093923Z"
$env:M7_RUN = "racing_lab/runs/M7-20261228T063517.093905Z"
$env:M1_V1 = "../ApexIQ"
$twelve = "racing_lab/runs/M12-20261228T205910.418724Z"

# & $py -m racing_lab.m12_train $env:M7_RUN $env:M6_RUN
# Set $twelve to the new folder before the next three commands.
# & $py -m racing_lab.m12_score $twelve $env:M7_RUN $env:M6_RUN --workers 5
# & $py -m racing_lab.m12_report $twelve
# & $py -m racing_lab.m12_bands $env:M1_V1 $twelve

$env:M12_RUN = $twelve
& $py -m racing_lab.m12_export $twelve $env:M7_RUN $env:M6_RUN
& $py -m pytest -q racing_lab/tests -k m12
Push-Location racing_lab/viewer
npm ci
npm run build:m12
npm run test:m12
Pop-Location
```

Open racing_lab/viewer/dist/m12.html. For a source-only audit run `python -m pytest -q racing_lab/tests/test_m12_evidence.py -k pairing` in the Lab environment. The published summary includes the additional 10 ms timing sensitivity check derived from the archived scores.

## M13 | Full Monza

See [assumptions and results](../docs/racing-lab/m13/README.md). Use the M12 local setup and verified M6, M7 and M12 archives, pinned M2 geometry and M11 formula11.json asset. Run from the Racing Lab worktree root. The scorer regenerates the two evidence CSVs and local replay data. Geometry, models and the bundled viewer stay local.

```powershell
$py = "racing_lab/.venv/Scripts/python.exe"
$twelve = "racing_lab/runs/M12-20261228T205910.418724Z"
$seven = "racing_lab/runs/M7-20261228T063517.093905Z"
$six = "racing_lab/runs/M6-20261227T052628.093923Z"
& $py -m racing_lab.m13_score $twelve $seven $six
& $py -m pytest -q racing_lab/tests/test_m13.py
Push-Location racing_lab/viewer
npm ci
npm run build:m13
npm run test:m13
Pop-Location
```

Open racing_lab/viewer/dist/m13.html. Choose two strategies, select a lap bar and jump to Ascari or Parabolica. Adjust pit loss to see where the outcome changes. For an archive-free evidence check use the same pytest command with `-k matched_evidence`.

## M14 | 53-lap Monza

Use the M13 prerequisites and the same local archive paths. See the [decision log and results](../docs/racing-lab/m14/README.md). From the Racing Lab root run the following commands. The scorer regenerates the evidence CSVs and local viewer data.

```powershell
$py = "racing_lab/.venv/Scripts/python.exe"
$twelve = "racing_lab/runs/M12-20261228T205910.418724Z"
$seven = "racing_lab/runs/M7-20261228T063517.093905Z"
$six = "racing_lab/runs/M6-20261227T052628.093923Z"
& $py -m racing_lab.m14_score $twelve $seven $six
& $py -m pytest -q racing_lab/tests/test_m14.py
Push-Location racing_lab/viewer
npm ci
npm run build:m14
npm run test:m14
Pop-Location
```

Open racing_lab/viewer/dist/m14.html locally. Select a ranked strategy and press Play. The compound badge and tyre markings change after service. For the two-stop comparison select S13 M32 H. The ledger test can run independently with `-k race_ledger` in the Lab environment.
