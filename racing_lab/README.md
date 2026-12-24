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
