# SemesterFlow AI

SemesterFlow AI is an intelligent academic execution and recovery agent for university students across institutions and majors. It aims to save planning time, show when coursework exceeds available hours, and help students recover when life interrupts their plans.

**Status** — [Phase 0 planning](https://github.com/BirGeb23/SemesterFlow-AI/pull/1) is complete. The product, tests and integrations described here are proposed. No application is available to run. Phase 1 requires separate approval.

[Project repository on GitHub](https://github.com/BirGeb23/SemesterFlow-AI)

## Academic Recovery Mode

A student planned six hours of work, finished two, then lost the weekend to illness. Only three eligible hours remain before the deadline. **Academic Recovery Mode**, the signature feature, should preserve the two hours of progress, propose where to spend the remaining three available hours, and flag the one-hour shortfall. The student can compare changes, correct estimates, or ask for an extension. The deadline stays fixed until the student confirms a change. Sleep, essential commitments and required breaks stay protected.

Students can reject a proposal without disturbing their active schedule. Accepting a revised plan changes only SemesterFlow's internal schedule.

## Core MVP

| Capability | What the student can do |
| --- | --- |
| Academic records | Manage terms, courses, assignments, estimates, availability and progress manually. |
| Syllabus analysis | Review source excerpts, correct dates and confirm selected items before import. |
| Task decomposition | Turn an assignment into editable, ordered steps and check the total effort. |
| Constraint scheduling | Preview and activate study sessions that fit real availability. |
| Workload and risk | See competing deadlines, unallocated minutes and the reasons for warnings. |
| Academic Recovery Mode | Replan unfinished work after a disruption and compare the proposed changes. |
| Function-calling agent | Ask about workload and request proposals through authorized application functions. |

**Deferred** — Google Calendar and learning management system integrations, advanced personalization, OCR for scans, grade prediction, collaboration, institutional dashboards, native mobile apps and billing. Future calendar writes require separate, explicit student approval of the exact changes.

## How it will work

A Next.js and TypeScript interface will call a modular Python FastAPI backend backed by PostgreSQL. Firebase Authentication will establish identity. Gemini will interpret documents and suggest steps or effort estimates. Validated, student-confirmed inputs will feed deterministic Python calculations for workload, feasibility, scheduling and recovery. Manual planning will remain available during model outages.

The first evaluation will compare ordinary planning and recovery time against manual workflows, check extraction and scheduling against labeled examples, and measure satisfaction and repeat use with consent. These are proposed measures with no results yet.

## Prototype milestones

| By the end of | Student experience |
| --- | --- |
| Phase 4 | Enter coursework and availability, activate a useful schedule and reopen it after reload. |
| Phase 6 | Record progress, miss a session and compare a revised plan with the original, without Gemini. |
| Phase 8 | Review syllabus imports, edit suggested steps and request recovery through the agent. |

Local development will use local PostgreSQL, isolated test identities and simulated provider responses. Early prototypes require no paid infrastructure. A planned session reserves time. Only recorded work counts as progress, and the student confirms completion. A schedule cannot guarantee an academic outcome.

## Project guide

- [Roadmap and phase gates](PLANS.md) — what to build, in what order, and how to verify it.
- [Architecture](docs/architecture.md) — component responsibilities, data model, APIs and trust boundaries.
- [Requirements](docs/requirements.md) — acceptance scenarios, security rules and evaluation methods.
- [Engineering instructions](AGENTS.md) — scope controls and working practices for contributors and coding agents.

## License

SemesterFlow AI is licensed under the [MIT License](LICENSE).
