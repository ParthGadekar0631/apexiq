# ApexIQ | Business requirements and review process

**Owner** Parth Gadekar · **Baseline** [v1.0, 21 December 2026](../../ApexIQ_Requirements.md) · **Engagement** Independent portfolio simulation

The roles and authority below are simulated. Formula 1 and its teams have no affiliation with the project. No team supplied internal information, reviewed the findings or granted approval.

## Business requirements document

The team principal has one post-race review slot. The analyst must recommend how to use it, identify the evidence that could overturn the recommendation and name the person responsible for the next check.

| Decision | Evidence to bring to the review | Follow-up |
|---|---|---|
| Investigate inconsistent stops | Show where slow stationary stops recur, how many stops could be compared, and how sensitive the pattern is to documented exceptions. | Operations inspects the flagged events. Track the proportion explained by verifiable records. |
| Review tyre-change timing | Show one feasible alternative, actual and modeled timings, sample sizes, baseline error and whether the direction survives the sensitivity test. | Strategy checks traffic, pit exit and warm-up assumptions. Record whether the direction holds with that evidence. |
| Collect evidence first | Identify missing observations, inconsistent keys, unverified exceptions or assumptions that could reverse the decision. | The analyst names the missing evidence, owner and next review point. Measure usable coverage before reconsidering. |

These are prompts for judgment. A positive model estimate and accumulated excess seconds describe different comparisons. Ranking them as competing savings would mislead the principal.

**BR1 · Coverage.** Use publicly available OpenF1 Grand Prix races for all participating teams in 2025. Start with one fully checked race. Identify missing races and gaps by feed before interpreting season summaries. Exclude sprints, practice, qualifying, future seasons, paid feeds and invented team telemetry.

**BR2 · Decision quality.** Separate lane travel from stationary work. Preserve outliers and inspect plausible alternative explanations. Test one dry, stable period with the same driver and compounds. Avoid claims about blame, guaranteed time recovery, points or changes in finishing position.

**BR3 · Accountability.** A reviewer must be able to reconstruct a flag, challenge the strategy assumptions and reproduce the figures in the memo. Require an auditable source run, repeatable warehouse build, verified three-page report, independent Excel comparison and actual execution evidence. The original 34 hours are a planning estimate.

## Stakeholder matrix

| Role | Responsibility | Decision right in the simulation | Evidence received |
|---|---|---|---|
| Team principal | Allocate one review slot | Choose one action and record why | Memo and Race Overview |
| Pit operations lead | Inspect slow events | Confirm or dispute exception tags using evidence | Pit Operations and event references |
| Race strategist | Evaluate an earlier tyre change | Reject an infeasible or unsupported case | Strategy Review and lap exclusions |
| Analyst and data engineer | Prepare the release candidate | Hold a failed refresh and investigate gaps | Manifests, quarantine and SQL checks |
| Independent reviewer | Rebuild and reconcile | Withhold release for unresolved mandatory tests | Test log, Excel and report evidence |
| Project owner | Maintain scope and release record | Decide change requests and portfolio publication | Change register, review findings and status |

## AS-IS | Simulated manual workflow

```mermaid
flowchart LR
    A[Analyst reads results] --> B[Compare separate pit timing sheets]
    B --> C{Timing definition clear?}
    C -->|No| D[Lane travel may be attributed to tyre work]
    C -->|Yes| E[Pick a long stop to discuss]
    D --> F[Principal allocates review slot]
    E --> F
```

## TO-BE | Proposed review workflow

```mermaid
flowchart TD
    A[Analyst captures OpenF1 feeds] --> B{Keys and feeds valid?}
    B -->|No| C[Keep last valid race and investigate]
    C --> A
    B -->|Yes| D[Load race and freeze field benchmark]
    D --> E[Operations reviews flags and evidence]
    D --> F[Strategist tests earlier stop or records limitation]
    E --> G[Analyst drafts recommendation]
    F --> G
    G --> H{Reviewer reproduces claims and checks release gates?}
    H -->|No| I[Log defect and hold release]
    I --> J[Correct affected stage and rerun checks]
    J --> B
    H -->|Yes| K[Principal records action, rationale, owner and follow-up metric]
```

## Evidence index

- [Functional requirements, user stories, traceability, KPI and rule catalogs](functional.md)
- [UAT procedure, change requests and risk register](controls.md)
- [UAT execution evidence and defect log](../testing/) · [Decisions](../decision_log.md) · [Release status](../../PROJECT_STATUS.md)
- [Source fields and warehouse grain](../../ApexIQ_Requirements.md#03--data-sources-and-model) · [Executive memo](../executive_memo.md)
