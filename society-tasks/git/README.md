# Git exercises

The five exercises from the Developers' Society Git workshop of April 2023 ([brief](https://github.com/ParthGupta2510/git-tasks)), written in December 2026 as one script that also checks the result of each step.

| Task | Skill | Check |
|---|---|---|
| 1 | Branch and a single clean commit | One commit, one file changed |
| 2 | Sync a fork with upstream and resolve a merge conflict | Both entries kept in order, merge commit made |
| 3 | Undo a pushed commit with `git revert` | Change gone, history kept |
| 4 | Remove a pushed commit with `git reset` and `--force-with-lease` | Commit gone locally and on the fork |
| 5 | Drop commits 2 and 4 of six with an interactive rebase | Commits 1, 3, 5 and 6 remain |

```bash
bash society-tasks/git/run.sh
```

It works in a temporary folder with local stand-ins for the original repository and the fork, so it does not touch GitHub.
