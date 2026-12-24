# Pull request labelling guide

Two people each give every pull request one main type, judged from the code change and without seeing the other person's answer. There are 24 practice items and 300 pilot items.

## How to label one pull request

1. Read the changed files first, then the title and description.
2. Ask what the change is for. If only one part could be merged, which part would the author keep?
3. Choose the type of that part. If the description and the code disagree, follow the code.
4. Add a second type only if a careful colleague could defend it equally well. Most items should have none.
5. Tick "Contains unrelated changes" when the pull request does two or more separate jobs.
6. Choose "unclear" only when the change cannot be understood from what is shown. If you understand it but hesitate between types, choose one and tick "I am not confident".

Expect two to three minutes per item. Do not open the pull request on GitHub, because that shows who wrote it.

## Types

The definitions are the ones used to create the AIDev labels. The last column is our reading of them.

| Type | AIDev definition | What counts here |
| --- | --- | --- |
| feat | A new feature | Users or calling code can do something they could not do before |
| fix | A bug fix | Behaviour that was wrong is now right |
| docs | Documentation only changes | Only documentation, comments or examples change |
| style | Changes that do not affect the meaning of the code | Formatting of the code, not the look of an interface |
| refactor | Neither fixes a bug nor adds a feature | Code is reorganised and behaviour stays the same |
| perf | A code change that improves performance | The purpose is less time, memory or cost |
| test | Adding missing tests or correcting existing tests | Only tests or test helpers change |
| build | Changes to the build system or external dependencies | Packaging, compilation or dependency versions |
| ci | Changes to CI configuration files and scripts | Workflows that run automatically on the repository |
| chore | Changes to the build process or auxiliary tools | Upkeep that fits no type above, such as ignore files or tool settings |
| other | Fits none of the above | Use rarely, and write a note |
| revert | Reverts a previous commit | Undoes an earlier change as a whole |

## Close calls

| Choice | Rule | Invented example |
| --- | --- | --- |
| feat or fix | Was the old behaviour a mistake, or simply missing? A mistake is fix. | Export crashes on empty tables: fix. Export to a new format: feat. |
| feat or refactor | Can anyone do something new from outside the code? If so, feat. | Splitting a class in two: refactor. |
| fix or refactor | Does any result change for the user? If so, fix. | Removing duplicate code with equal results: refactor. |
| fix or perf | Slow but correct is perf. A timeout or a crash from memory use is fix. | Caching a slow query: perf. |
| docs or fix | A mistake in documentation is docs. | A typo in the README: docs. |
| docs or feat | Code with its documentation takes the type of the code. | A new command and its manual page: feat. |
| test or fix | A fix with its test is fix. A repaired test alone is test. | Correcting an unstable test: test. |
| style or feat | A new look of an interface is feat, because style covers code format only. | Adding a dark theme: feat. |
| style or fix | A visual fault that is repaired is fix. | A button hidden on small screens: fix. |
| build or chore | Dependencies, packaging or compilation are build. | Raising a library version: build. |
| build or fix | A version raised to remove a named fault or security hole is fix, with build as second type. | Updating a library with a known hole: fix. |
| ci or build | If it runs only in the automatic checks, ci. | Adding a Python version to the test workflow: ci. |

## Working rules

- **Practice first.** Both label the 24 practice items alone, then compare them together and agree on how to read the rules. Practice items are never used in results.
- **Fix the guide before the pilot.** Write any new rule here after practice. Do not change the guide during the 300 pilot items.
- **Work alone.** Do not discuss pilot items until both have finished all 300.
- **Do not use an AI assistant to choose or check a type.** The study measures errors made by one.
- **Do not guess the author.** If you can tell whether a tool or a person wrote the change, tick the box and label as usual.
- **Save the CSV after every session.** Answers are also kept in your browser, but clearing it deletes them.
- **Settle disagreements last.** Both look at each one again together and agree on a final type. Agreement is always reported from the first, separate answers.
