# correttore-codice

![CI](https://github.com/mariagrazianuzzolese05-svg/correttore-codice/actions/workflows/ci.yaml/badge.svg)

A free code checker for people learning to program.
Paste Python code: it finds syntax errors with Python's own compiler (`compile`, which builds the code without running it) and tells you the line.
**It never runs your code.**

> Status: work in progress. Next release: v0.1 (syntax check, online).

## How it works (v0.1)
- `POST /correggi` receives code and checks it with `compile`: the same check Python does before running code, but the code is never run. No LLM.
- Code can be up to 100,000 characters (about 2,000 lines). Longer code gets 422; requests larger than 1,201,024 bytes are refused with 413 before being read.
- 16 common syntax errors (missing `:`, `=` instead of `==`, unclosed brackets or quotes, wrong indentation…) are explained in Italian. For 9 of them the answer also has the corrected line, given only if with it Python reads the code, or the next error is a real one further down; for the others, an example. Other errors come with Python's own message.
- All syntax errors come in one answer, not only the first one Python stops at. On a copy of the code each wrong line is fixed, or set aside when there is no safe fix, and the next error is kept only if it is real: Ruff also sees it, or Python finds it only when compiling (like `return` outside a function). So an error caused by the change is never shown. Tips and warnings are then given on that copy, with the lines as you wrote them. The check stops at 20 errors, or at an error that could come from the change: then the answer has the errors found so far and no tips. When a line was set aside, there are no tips on that line, and a tip about a name (for example an unused import) is left out if that name is written in that line.
- The answer is one ordered list (`voci`): syntax errors first, then what can break the program, then style tips (Ruff). Each tip has an Italian explanation (`perche`) and either Ruff's fix for the lines you wrote (`correzione`) or an example written by us (`esempio`).
- Python warnings on valid code (for example `assert (x, "msg")`, always true) come back in the same list: in Italian when a Ruff rule explains them, otherwise with Python's own English message (`messaggio_python`).
- A web page (`/`): paste the code, press **Correggi** and see the code with line numbers next to the list. Each item has **Vai alla riga** (go to the line), **Perché?** (why) and, when there is a safe fix, **Correggi la riga così**, which changes only those lines and checks the code again. Light and dark theme. The page loads nothing from other sites and its JavaScript cannot run code written into the page (Content-Security-Policy).
- Tested with pytest, Schemathesis and a real browser (Playwright): coverage 100% and mutation testing (mutmut for Python, Stryker for JavaScript) on every pull request with GitHub Actions.
- `main` is protected: changes go through pull requests with green CI.
- Runs in a Docker container: the server runs as a normal user (not root) that cannot change the app's files, the image holds only the app, Docker checks `/healthz`, and the server stops cleanly when asked. CI builds the image and tests all of this.

## Run it
```bash
docker build -t correttore .
docker run -p 8000:8000 correttore
```
Then open http://localhost:8000.

## Roadmap
- v0.1: syntax check, style tips (Ruff), web page, an LLM that explains the errors, online.
- Next: evaluations in CI, error history, exercises, AWS.

## AI disclosure
The code is written with AI assistance (Claude). I design the project, review every change and can explain every line.

## Author
Mariagrazia Nuzzolese · [LinkedIn](https://www.linkedin.com/in/mariagrazia-nuzzolese)

## License
AGPL-3.0
