# Eval AI

Eval AI interviews a domain expert about what good work looks like, then gives a forward-deployed engineering (FDE) team a starter agent and the evals to measure it.

> **Status:** design stage. The [spec](SPEC.md) is written and nothing is built yet. This README describes the planned product.

## Why

The person who knows what "good" looks like is rarely the person building the agent. Asked directly, experts tend to give criteria like "accurate and professional", which can't be tested. Eval AI has them judge concrete examples as well, and turns those verdicts into tests.

## How it works

1. **Upload.** The FDE creates a project and sends the expert a link. The expert adds a policy, a work example or a sample input.
2. **Interview.** The expert answers up to 10 plain-language questions about good and bad outputs, key considerations and risks.
3. **Judge.** The expert marks 12 sample outputs as pass or fail and says why.
4. **Generate.** Eval AI creates criteria, ranked risks, test cases, graders and a starter agent. The expert confirms the criteria and risks.
5. **Export.** The FDE reviews the result and downloads it as a zip to run on their own machine.

The expert's part is designed to take about 30 minutes.

## What the FDE gets

- **A starter agent:** a prompt, the policy text and model settings, ready to run
- **An eval suite:** 24 test cases with graders, where failing a critical risk blocks a pass
- **A benchmark:** the agent compared with a typical chat prompt to the same model, with and without the documents attached
- **An agent brief:** the task, rules, risks and escalation cases in plain language

Planned commands in the exported kit:

```bash
python -m evalkit run       # test the starter agent
python -m evalkit compare   # benchmark it against a typical chat
```

## Planned stack

| Part | Technology |
|---|---|
| Web app | Next.js, TypeScript |
| API and background worker | FastAPI, Python |
| Database | Postgres |
| Eval runner (`evalkit`) | Python |
| Models | Claude API |

## Roadmap

- [ ] 1. An eval package that works, from hand-written content
- [ ] 2. Prove the agent beats a typical chat (go/no-go point)
- [ ] 3. Upload and understand documents
- [ ] 4. The adaptive interview
- [ ] 5. Judge samples
- [ ] 6. Generate the real package
- [ ] 7. FDE edits and expert sign-off
- [ ] 8. Ready to show

Each step has acceptance tests in [section 11 of the spec](SPEC.md#11-vertical-slices).

## Limits

- Use synthetic or public documents only. Content is sent to a third-party model provider.
- Results reflect one expert's judgment and a small set of mostly synthetic cases. Add real cases before relying on them.
- The first version covers agents that produce text or structured data, not agents that use tools or take multiple steps.
