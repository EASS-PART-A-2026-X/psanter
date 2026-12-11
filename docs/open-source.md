# How I chose the open-source projects

[Back to the README](../README.md)

My merged pull requests are in the README: [Open-source evidence](../README.md#open-source-evidence).

Before contributing, the course asks for two or three candidate projects, checked for stars, license and contribution rules, and notes from reading one reviewed pull request.

| Repository | Stars (date checked) | License | CONTRIBUTING | Why it fits me |
|---|---|---|---|---|
| [reflex-dev/reflex][reflex] | 28,977 (23 Oct 2026) | [Apache-2.0][reflex-license] | [CONTRIBUTING.md][reflex-contrib] | Python, clear AI policy, merges small tested fixes from outsiders |
| [CopilotKit/CopilotKit][copilotkit] | 38,187 (23 Oct 2026) | [MIT][copilotkit-license] | [CONTRIBUTING.md][copilotkit-contrib] | Very active, has open "good first issue" items |
| [Anil-matcha/Open-Generative-AI][oga] | 31,286 (23 Oct 2026) | [MIT][oga-license] | None in the repo | Small fixes merge fast, but review is selective. Used for [#388][pr4] |

**reflex: review notes** (read on 26 Oct 2026, from [#7614][reflex-7614], an outside contributor's merged PR)
- Reviewers asked for the changelog fragment to be classified as `breaking` instead of `bugfix`, because the change altered existing behaviour.
- Reviewers asked for tests of every invalid input (strings, booleans, `None`), not only `-1`, so the checks can't be removed without a test failing.
- Tests: required. "Any feature or significant change added should be accompanied with unit tests."
- Changelog: required. Every PR that changes a published package adds a news fragment under `news/` (test-only or CI-only PRs use the `skip-changelog` label).
- Commit message or sign-off: CONTRIBUTING has no DCO and no commit-message rule.

**Issues worked on:** [reflex#3189][reflex-3189], [reflex#7250][reflex-7250] and [Open-Generative-AI#379][oga-379]. The results are in the README's [Open-source evidence](../README.md#open-source-evidence).

[reflex]: https://github.com/reflex-dev/reflex
[reflex-license]: https://github.com/reflex-dev/reflex/blob/main/LICENSE
[reflex-contrib]: https://github.com/reflex-dev/reflex/blob/main/CONTRIBUTING.md
[reflex-7614]: https://github.com/reflex-dev/reflex/pull/7614
[reflex-3189]: https://github.com/reflex-dev/reflex/issues/3189
[reflex-7250]: https://github.com/reflex-dev/reflex/issues/7250
[copilotkit]: https://github.com/CopilotKit/CopilotKit
[copilotkit-license]: https://github.com/CopilotKit/CopilotKit/blob/main/LICENSE
[copilotkit-contrib]: https://github.com/CopilotKit/CopilotKit/blob/main/CONTRIBUTING.md
[oga]: https://github.com/Anil-matcha/Open-Generative-AI
[oga-license]: https://github.com/Anil-matcha/Open-Generative-AI/blob/main/LICENSE
[oga-379]: https://github.com/Anil-matcha/Open-Generative-AI/issues/379
[pr4]: https://github.com/Anil-matcha/Open-Generative-AI/pull/388
