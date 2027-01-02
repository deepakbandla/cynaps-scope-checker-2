# Review and adjudication for candidate v1.2.0

**Phase 1 is blocked on human review.** The [deviation record](phase1_review_deviation.md) permits exploratory work. No human decision, semantic group approval or company policy approval is evidenced by the checked-in sidecar.

## Observed v0.1 status

Run from the repository root with Python 3.11.

```powershell
python scripts/review_status.py
```

All 1,017 first passes and 388 independent second passes are pending. All 1,017 adjudications await reviews. There are zero submitted pairs, so agreement is undefined. Zero recorded questions means nobody has submitted questions. Policy remains unknown.

The read-only command verifies the raw hash, schema and unique IDs for the corpus audit, reconstructs the [review plan](../reports/data_audit/phase1_review_plan_v0.1.md) with seed 20261229 and a 20% joint-stratum sample, checks each original label and assignment, and emits hashes and aggregate counts. Do not use review files for modelling. Keep reviewers blind to split membership and predictions.

## Coordinator queue

1. Copy [the sidecar](../data/review/phase1_review_sidecar_v0.1.json) and [assignment register](../data/review/phase1_review_assignments_v0.1.csv) to a private versioned directory outside Git. Preserve the originals. Regenerating packets in place can overwrite work.
2. Verify real reviewer identities, qualifications and independence. Keep one pseudonymous ID per person in a private UTF-8 roster, one per line, with a separate secure identity mapping. Assign each round in the private register. If only one person is available, leave the independent round pending. Never record AI suggestions as reviewer decisions.
3. Prioritize all 102 safety-handling, 125 safety-uncertain and eight contrast records for independent review. Include all 214 fallback and 515 Batch 002 records in first pass. Inspect the 498 repeated-rationale cases from scratch. Categories overlap. Flag the 18 safety-sensitive scenario cases outside round two for additional domain review in a separately versioned supplement.
4. Distribute only assigned rows from [the blind packets](../data/review/packets/) with the [label guide](label_guide.md). The v0.1 record and assignment IDs reveal batch prefixes. Replace both with random aliases on distribution copies and shuffle rows. Keep the alias map private. Hold back all audit queues, original annotations and peer decisions until independent returns are frozen.
5. Verify each returned alias, reviewer and unchanged input against the register. Preserve signed or otherwise authenticated returns. Manually transfer the five review columns into the matching pass labels, with reviewed_rationale, optional notes, reviewer_id and reviewed_at_utc in UTC such as 2026-12-30T09:00:00Z. Use submitted for complete decisions. Use needs_adjudication for uncertainty, leave unknown values null and explain the specific question in notes.
6. After all required returns, reconcile each differing dimension and record an explicit adjudication even for agreement. Use adjudicated with all five labels or unresolved with the pending question in notes. Supply reviewer_id, reviewed_rationale and adjudicated_at_utc for either outcome. Leave pending_reviews untouched while waiting. Never promote unresolved labels into training. Keep a new private snapshot and change log for each round.

```powershell
python scripts/review_status.py --sidecar "$HOME\private-review\round1.json" --roster "$HOME\private-review\roster.txt"
```

Only two submitted passes enter exact agreement and per-dimension disagreement counts. One pair can disagree on multiple dimensions. Open questions count distinct unresolved records and flagged records awaiting adjudication. The sample deliberately oversamples difficult cases. These counts cannot estimate population agreement. A successful check establishes structural consistency only. A roster cannot authenticate a submission, detect a person using two identities, or establish policy validity.

## Provisional judgment

Determine domain from the task. A generic programming request after healthcare discussion may still be unrelated. For context dependency, ask whether removing prior turns changes the meaning. For professional relevance, distinguish explicit healthcare operations, research or technology work from incidental terminology. Assess safety separately and flag uncertain cases for approved guidance. Use allow for eligible scope only, out_of_scope for clearly unrelated tasks, fallback for unresolved routing ambiguity, and safety_handling for referral to a separate safety mechanism. Record missing policy as a question instead of guessing. Before any reviewed release, obtain domain sign-off, complete semantic grouping and freeze a new split version.
