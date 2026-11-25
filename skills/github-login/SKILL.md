---
name: github-login
description: Log the participant in to GitHub on this server with the gh CLI (device code, no token in the chat), connect git to it and set the git identity. Use when gh auth status fails, when git push asks for a password, or when the participant says to connect or log in to GitHub.
---

# GitHub login

Goal: `gh` and `git` on this server act as the participant's GitHub account. The participant approves in their own browser; you never see a password or token.

## 1. Already logged in?

```bash
gh auth status
```

If it shows a logged-in account, skip to step 3.

## 2. Device login, driven by you

`gh auth login --web` without a terminal prints a one-time code and the URL, then waits until the participant approves. Run it in the background and read the code from its log:

```bash
mkdir -p ~/.cache
nohup gh auth login --hostname github.com --git-protocol https --web </dev/null >~/.cache/gh-login.log 2>&1 &
sleep 3; cat ~/.cache/gh-login.log
```

The log shows `First copy your one-time code: XXXX-XXXX` and `https://github.com/login/device`. Tell the participant, in their language:

1. open https://github.com/login/device on their laptop and log in to GitHub if asked;
2. type the code `XXXX-XXXX`;
3. click Continue and then Authorize GitHub CLI.

Then wait for it, checking every 10 seconds for at most 15 minutes (the code expires):

```bash
for i in $(seq 1 90); do gh auth status >/dev/null 2>&1 && break; sleep 10; done; gh auth status
```

If the code expired, kill the background `gh` and start step 2 again. A participant can also run `gh auth login` themselves in a terminal on the server and answer: GitHub.com, HTTPS, Yes, Login with a web browser.

## 3. Connect git and set the identity

```bash
gh auth setup-git
login=$(gh api user -q .login)
id=$(gh api user -q .id)
name=$(gh api user -q '.name // .login')
git config --global user.name "$name"
git config --global user.email "$id+$login@users.noreply.github.com"
git config --global init.defaultBranch main
```

The noreply address keeps the participant's own e-mail out of public commits. Show them what you set and that they can change the name.

## Course repository invitation

The course repository is private; the instructor invites each participant's GitHub account. Accept a pending invitation for them:

```bash
gh api user/repository_invitations --jq '.[] | "\(.id) \(.repository.full_name)"'
gh api -X PATCH user/repository_invitations/<id>
```

No invitation and no access? Invitations expire after seven days. Give the participant their username (`gh api user -q .login`) to pass on to the instructor.

## 4. Check

```bash
gh api user -q .login && git config --global --get user.email
```

Write the GitHub username under "Mijn werkplek" in `~/work/AGENTS.md` (outside the courseware block).

The default `gh` scopes (repo, read:org, gist) let you create private repositories and push. They do not allow deleting repositories; that stays a manual step on github.com, on purpose.
