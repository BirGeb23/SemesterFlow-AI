# Engineering instructions for SemesterFlow AI

Build an intelligent academic execution and recovery agent that saves planning time and exposes unrealistic workloads. Academic Recovery Mode is the signature feature. Keep workflows useful across institutions, majors, term structures and assessment types.

## Before changing anything

1. Read [PLANS.md](PLANS.md) for the current phase, [requirements](docs/requirements.md) for acceptance tests and [architecture](docs/architecture.md) for responsibilities. Check local instructions and existing changes. Preserve unrelated work.
2. Work only in the phase the user explicitly authorized. Explain the proposed changes, important tradeoffs and tests. Stop at each phase boundary for review. A roadmap entry grants no permission to implement it.
3. Phase 0 permits only the five planning documents listed in PLANS.md. Do not scaffold, install application dependencies, configure services or begin implementation during planning. Apply the standing Git policy below to authorized documentation work.
4. Keep calendar and LMS integrations and advanced personalization outside the core MVP. Revisit scope conflicts with the user before changing commitments.

## Standing Git and GitHub policy

These permissions persist across sessions within an approved task or phase. They do not authorize work outside that scope.

- Without additional approval, inspect status, branches, history and diffs, fetch updates, create descriptive feature, documentation, bug-fix or testing branches, run relevant checks, stage verified project files, commit, push to non-main branches and create or update pull requests. Make corrective commits as needed for the approved requirements.
- Before each commit, inspect the working tree and staged diff, verify scope and preserve unrelated user changes. Run applicable tests, lint, type checks and validation. Exclude credentials, API keys, environment secrets, sensitive student data and unnecessary generated files. Never commit credentials or sensitive student data. Use meaningful Conventional Commit messages and atomic commits at meaningful milestones. Report skipped or unavailable checks and claim success only for checks actually run successfully.
- Before pushing, verify the remote and destination branch, review the outgoing commits for intended changes only and check for unexpected remote divergence. Stop and report conflicts that cannot be resolved safely within scope. Report network, authentication or permission barriers without attempting to bypass them.
- Obtain explicit approval before pushing directly to main, merging into main, force pushing, rewriting existing history, deleting remote branches, changing repository visibility, access permissions or branch protections, introducing paid services or infrastructure, deploying to production, making significant architectural changes outside scope or beginning another phase.

## Implementation rules for future phases

- Keep development local-first without paid infrastructure. Introduce migrations with their features. Keep business rules in FastAPI services and pure Python modules. Avoid unnecessary dependencies and duplicate logic in Next.js. Manual scheduling and recovery must survive Gemini outages.
- Test both useful placement and safety. A plan with feasible work must demonstrate placement on known fixtures. Time passing never establishes progress. Reserve planned minutes separately from recorded effort. Only student confirmation completes a task. Flag exhausted estimates for review.

- Keep the frontend responsible for presentation and review. Enforce ownership, validation and approvals in FastAPI services. Keep persistence in repositories and external calls in adapters.
- Keep deterministic Python workload, risk, scheduling and recovery calculations independent of HTTP, databases, wall-clock reads and model calls. Supply time and timezone explicitly. Use integer minutes and stable tie breaking. Prefer simple algorithms until tests demonstrate a need for optimization.
- Preserve sleep, required breaks, essential commitments, locked sessions, progress and workload limits. Surface conflicts and remaining minutes. Never silently relax constraints, grant extensions or drop work.
- Treat uploads and model responses as untrusted. Validate schemas and domain rules before use. Keep ambiguous items pending. Require student review of AI-generated changes. Never give the model direct database access, arbitrary tools or approval authority.
- Bind approvals to the authenticated owner and exact current proposal. An internal approval never authorizes external writes. Any future calendar mutation requires explicit, separate approval of its exact changes.
- Prefer server-managed sessions. Keep API keys, provider tokens and privileged credentials server-side. Never embed real secrets or session values in source, client assets, version control, fixtures, logs or prompts. Ignore local secret files and commit only placeholder configuration. Use local test identities only in isolated development and test environments. Use synthetic test data. Minimize data sent to providers and retained locally. Avoid institution-specific identity or grading assumptions.

## Evidence required at handoff

Use the phase's automated checks in [PLANS.md](PLANS.md). Test failure paths as well as successful flows. Mock external providers in routine tests. Update affected requirements, API descriptions, roadmap status and README together. Explain decisions in terms of student impact and engineering tradeoffs.

Report changed files, checks run, results, gaps and open decisions. Distinguish planned behavior from verified behavior. Never claim unrun tests, unmeasured time savings or unverified deployment status. Stop for approval before starting the next phase.
