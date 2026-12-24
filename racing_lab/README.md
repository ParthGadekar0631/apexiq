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
