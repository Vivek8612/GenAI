# Your repository: the layout to use

Your GitLab repository already has eight folders, `Assignment 1` to `Assignment 8`. Keep
them. They hold each week's **write-up**. Your **code** lives in two folders beside them,
one per system, and each one keeps growing from week to week.

    your-gitlab-repo/
    ├── .env                  your key and model settings, never committed
    ├── .env.example
    ├── .gitignore
    ├── pyproject.toml        copied from student-environment/, unchanged
    ├── uv.lock               copied from student-environment/, unchanged
    ├── .python-version       copied from student-environment/, unchanged
    ├── verify_environment.py copied from student-environment/
    ├── check_models.py       copied from student-environment/
    ├── knowledge-assistant/  the code for weeks 1 to 3
    │   ├── app/              your package: import it as `app`
    │   │   └── llm.py        reads your model settings from .env
    │   ├── prompts/          week 1's prompt template, in its own file
    │   └── tests/
    ├── support-agent/        the code for weeks 4 to 8 and the capstone
    │   ├── app/
    │   │   └── llm.py
    │   └── tests/
    ├── Assignment 1/         week 1's write-up: README, results, evidence
    ├── ...
    └── Assignment 8/

If the folders in your GitLab repository have different names, keep their names and use
them the same way.

## Why the code isn't inside the assignment folders

Each week builds on the one before. Week 2 gives your week 1 application documents to
answer from, and week 3 improves the same retriever. If you copy the code into a new
folder every week, you end up with eight copies that drift apart, and a fix in one never
reaches the others.

Later weeks also compare your system against an earlier version of itself: week 3
against your week 2 baseline, and week 6 against week 5. That earlier version is a git
tag, `week-2` for example, not a folder. One codebase plus a tag per week gives you
every earlier version for free.

## What goes where

| Folder | What goes in it |
|---|---|
| `knowledge-assistant/` | All code for weeks 1, 2 and 3: the chat application, then ingestion and retrieval, then the improved retriever |
| `support-agent/` | All code for weeks 4 to 8 and the capstone. At week 4, copy your retrieval module in from `knowledge-assistant/` and own it from then on. Don't import across the two folders: both have a package called `app`, so the import finds the wrong one |
| `Assignment 1/` to `Assignment 8/` | That week's write-up only: what you built, how to run it, results tables, demonstration evidence, diagrams, screenshots and notes. No code. Week 4's folder holds both 4A and 4B |
| `common/`, from the bundle | The price table and spend ledger. Copy it into each codebase that prices tokens: `knowledge-assistant/common/` in week 2, and `support-agent/common/` from week 4. Then `from common.ledger import cost` works from inside the codebase, and the ledger writes to that codebase's `logs/`, which `.gitignore` keeps out |

Each assignment folder has a `README.md` with headings to fill in.

## Setting it up

1. Clone your GitLab repository.
2. Copy everything in this `repo-skeleton/` folder into the root of your repository,
   including the two files whose names start with a dot, `.gitignore` and
   `.env.example`. Finder and `cp repo-skeleton/*` both skip those two, and without
   `.gitignore` your key gets committed. From the root of your repository, where
   `<bundle>` is wherever you unzipped the bundle:

        cp -Rn <bundle>/repo-skeleton/. .                         # macOS or Linux
        Copy-Item -Recurse -Force <bundle>\repo-skeleton\* .     # PowerShell

   `-n` keeps any file you already have, including your own `README.md`. When it skips
   a file it exits with status 1 and prints nothing; that's expected. `Copy-Item -Force`
   replaces files with the same name, so in PowerShell first rename your own `README.md`
   and any assignment `README.md` you've already written, and merge them back after.
   Then check that `.gitignore` is there.
3. Copy `pyproject.toml`, `uv.lock`, `.python-version`, `verify_environment.py` and
   `check_models.py` from the bundle's `student-environment/` into the root of your
   repository.
4. Copy `.env.example` to `.env`, then open `.env` and fill in your provider, model and
   key. On macOS or Linux: `cp .env.example .env`. In PowerShell: `Copy-Item .env.example .env`.
5. From the root of your repository:

        uv sync --locked
        uv run python verify_environment.py
        uv run python check_models.py

   The verifier must end with `ALL 40 CHECKS PASSED` and the model check with
   `ALL 5 CHECKS PASSED`.
6. Commit everything except `.env`, which `.gitignore` already keeps out.

## Running your code and tests

Run from inside the codebase folder, so that `app` is importable:

    cd knowledge-assistant
    uv run python -m app.main          # or whatever your entry point is called
    uv run python -m pytest

Use `uv run python -m pytest`, not plain `pytest`, which can't find `app`.
`tests/test_setup.py` passes as soon as your `.env` is in place, without calling a model.

## Branches and tags, every week

1. Work on a branch for the week: `git switch -c assignment/week-2`.
2. When the week is done, merge it into `main` without squashing. Week 3 checks commit
   dates, and a squash merge replaces them.
3. Tag the merge commit and push the tag: `git tag week-2`, then `git push origin week-2`.

If you've already done week 1 in another layout, move your code into
`knowledge-assistant/` with `git mv`, and tag the commit you submitted:
`git tag week-1 <commit>`.

## Your model settings

`app/llm.py` reads `.env`, so the rest of your code asks it for a model rather than
naming one:

    from app.llm import chat_model, structured, embeddings

    llm = chat_model(max_tokens=500)       # ChatOpenAI or ChatAnthropic, from .env
    parser = structured(MyPydanticModel)   # the provider's structured output mode
    emb = embeddings()                     # BAAI/bge-small-en-v1.5, on your machine

Week 1 still asks you to call your provider's SDK directly as well, so write that part
yourself. `llm.py` is yours to change.
