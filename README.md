# correttore-codice

![CI](https://github.com/mariagrazianuzzolese05-svg/correttore-codice/actions/workflows/ci.yaml/badge.svg)

A free code checker for people learning to program.
Paste Python code: it finds syntax errors with Python's own compiler (`compile`, which builds the code without running it) and tells you the line.
**It never runs your code.**

> Status: work in progress. Next release: v0.1 (syntax check, online).

## How it works (v0.1)
- `POST /correggi` receives code and checks it with `compile`: the same check Python does before running code, but the code is never run. No LLM.
- Code can be up to 100,000 characters (about 2,000 lines). Longer code gets 422; requests larger than 1,201,024 bytes are refused with 413 before being read.
- 16 common syntax errors (missing `:`, `=` instead of `==`, unclosed brackets or quotes, wrong indentation…) are explained in Italian. For 9 of them the answer also has the corrected line, given only if Python then reads the whole code without errors; for the others, an example. Other errors come with Python's own message.
- The answer is one ordered list (`voci`): syntax errors first, then what can break the program, then style tips (Ruff). Each tip has an Italian explanation (`perche`) and either Ruff's fix for the lines you wrote (`correzione`) or an example written by us (`esempio`).
- Python warnings on valid code (for example `assert (x, "msg")`, always true) come back in the same list: in Italian when a Ruff rule explains them, otherwise with Python's own English message (`messaggio_python`).
- Tested with pytest and Schemathesis, checked by GitHub Actions on every pull request.
- `main` is protected: changes go through pull requests with green CI.

## Roadmap
- v0.1: syntax check, style tips (Ruff), web page, online.
- v0.2: an LLM explains the errors; evaluations in CI.
- Next: agent with tools, error history, exercises, AWS.

## AI disclosure
The code is written with AI assistance (Claude). I design the project, review every change and can explain every line.

## Author
Mariagrazia Nuzzolese · [LinkedIn](https://www.linkedin.com/in/mariagrazia-nuzzolese)

## License
AGPL-3.0
