#!/usr/bin/env bash
# The five Git exercises of the Developers' Society (github.com/ParthGupta2510/git-tasks), done in a scratch
# folder with local stand-ins for the original repository and the fork. Every step is checked.
#   bash society-tasks/git/run.sh
set -euo pipefail
dir=$(mktemp -d); trap 'rm -rf "$dir"' EXIT; cd "$dir"
export GIT_AUTHOR_NAME="Shrey Singh" GIT_AUTHOR_EMAIL=practice@example.com GIT_COMMITTER_NAME="Shrey Singh" GIT_COMMITTER_EMAIL=practice@example.com
ok()    { printf 'ok   %s\n' "$1"; }
check() { if eval "$2"; then ok "$1"; else printf 'FAIL %s\n' "$1"; exit 1; fi; }
save()  { git add -A && git commit -qm "$1"; }

git init -q --bare -b main upstream.git
git clone -q upstream.git maintainer 2>/dev/null; cd maintainer; git checkout -q -B main
printf '# Git tasks\n\n### Entries\n' > README.md; save "Initial commit"; git push -q origin main; cd ..
git clone -q --bare upstream.git fork.git; git clone -q fork.git work; cd work; git remote add upstream ../upstream.git

# Task 1: add my name on a branch, one commit, one file
git checkout -q -b Task1; printf ' * Shrey Singh [S-blip-hub](http://github.com/S-blip-hub)\n' >> README.md
save "Add name to README (Shrey Singh)"; git push -q origin Task1
check "Task 1: one commit, one file changed" '[ "$(git rev-list --count main..Task1)" = 1 ] && [ "$(git diff --name-only main Task1)" = README.md ]'

# Task 2: upstream moves on, sync the fork and resolve the conflict
(cd ../maintainer && printf ' * Parth Gupta [ParthGupta2510](http://github.com/ParthGupta2510)\n' >> README.md && save "Add maintainer to entries" && git push -q origin main)
git fetch -q upstream; git checkout -q -b Task2 Task1
if git merge -q upstream/main >/dev/null 2>&1; then echo "FAIL expected a conflict"; exit 1; fi
check "Task 2: the merge stopped on a conflict" 'grep -q "^<<<<<<<" README.md'
sed -i.bak -e '/^<<<<<<<\|^=======\|^>>>>>>>/d' README.md; rm README.md.bak
{ sed '/^ \* /d' README.md; grep '^ \* ' README.md | sort; } > sorted && mv sorted README.md
save "Merge upstream and keep both entries"
check "Task 2: both names kept in alphabetical order" '[ "$(grep -c "^ \* " README.md)" = 2 ] && [ "$(grep "^ \* " README.md | head -1 | cut -c4-8)" = Parth ]'
check "Task 2: the result is a merge commit" '[ "$(git rev-list --merges --count main..Task2)" = 1 ]'

# Task 3: undo a pushed commit without rewriting history
git checkout -q -b Task3 main; echo 'print("wrong")' > dummy.py; save "Add dummy script"; git push -q origin Task3
git revert --no-edit HEAD >/dev/null; git push -q origin Task3
check "Task 3: change undone, both commits still in history" '[ ! -e dummy.py ] && [ "$(git rev-list --count main..Task3)" = 2 ]'

# Task 4: make a pushed commit disappear
git checkout -q -b Task4 main; echo 'print("worse")' > dummy.py; save "Add worse script"; git push -q origin Task4
git reset -q --hard HEAD~1; git push -q --force-with-lease origin Task4
check "Task 4: the commit is gone locally and on the fork" '[ "$(git rev-list --count main..Task4)" = 0 ] && [ "$(git rev-parse Task4)" = "$(git rev-parse origin/Task4)" ]'

# Task 5: drop commits 2 and 4 of six with an interactive rebase
git checkout -q -b Task5 main; for i in 1 2 3 4 5 6; do echo "$i" > "step$i.txt"; save "Step $i"; done
GIT_SEQUENCE_EDITOR="sed -i.bak -e '/Step 2\$/s/^pick/drop/' -e '/Step 4\$/s/^pick/drop/'" git rebase -q -i main
git push -q origin Task5
check "Task 5: commits 1, 3, 5 and 6 remain" '[ "$(git log --reverse --format=%s main..Task5 | tr "\n" " ")" = "Step 1 Step 3 Step 5 Step 6 " ]'
echo "All five tasks pass."
