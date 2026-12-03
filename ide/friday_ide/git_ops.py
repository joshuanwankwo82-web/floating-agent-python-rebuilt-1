"""Source Control for the QML IDE (GitMixin): changes list, init, clone,
commit / push / pull, Publish to GitHub, Open Pull Request and the fork
-> feature branch -> PR flow. Network/git work runs on daemon threads via
git_bridge (token is env-scoped, never shown); dialogs are chained async
non-blocking _ask() calls (QML popups), never blocking modals."""
import os
import re
import shutil
import sys
import threading

from .models import RowsModel


def _bridge_module():
    try:
        root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        if root not in sys.path:
            sys.path.insert(0, root)
        import git_bridge
        return git_bridge
    except Exception:  # noqa: BLE001
        return None


class GitMixin:
    def _init_git(self):
        self.changesModel = RowsModel(["path", "rel", "name", "dir", "code"], self)
        self._more_models["changesModel"] = self.changesModel
        self._set(gitRepo=False, gitRemote="", gitIdentity="", gitIsGithub=False,
                  gitHasRemote=False, gitBusy="", gitChanges=0)

    # ---- view state ---------------------------------------------------------
    def _on_show_git(self):
        self.refresh_git_view()

    def refresh_git_view(self):
        repo = os.path.isdir(os.path.join(self.root_dir, ".git"))
        rows = []
        if repo:
            for path, code in sorted(self._raw_git_status().items()):
                rel = os.path.relpath(path, self.root_dir)
                rows.append({"path": path, "rel": rel, "name": os.path.basename(path),
                             "dir": os.path.dirname(rel), "code": "U" if code == "C" else "M"})
        self.changesModel.set_rows(rows)
        remote, identity, github = "", "commit author: you pick on each commit/push", False
        bridge = _bridge_module()
        if repo and bridge is not None:
            try:
                remote = bridge.remote_url(self.root_dir) or ""
                github = bool(bridge.parse_github_url(remote))
                sug = bridge.suggested_author(remote, bridge.authors())
                if sug:
                    identity = (f"commit author: {sug['username']} automatically "
                                "(this clone is yours — no asking)")
            except Exception:  # noqa: BLE001
                pass
        self._set(gitRepo=repo, gitRemote=remote, gitIdentity=identity, gitIsGithub=github,
                  gitHasRemote=bool(remote), gitChanges=len(rows))

    # ---- helpers --------------------------------------------------------------
    def _git_bridge(self):
        return _bridge_module()

    def _git_bridge_or_warn(self):
        bridge = _bridge_module()
        if bridge is None:
            self.panel_error("The git bridge module (git_bridge.py) is missing -- keep the "
                             "Friday project folder together and reopen the IDE.")
            return None
        if not bridge.git_available():
            self.panel_error("git is not installed or not on PATH -- install git to use "
                             "Source Control actions.")
            return None
        return bridge

    def _git_repo_guard(self, bridge):
        if not bridge.is_repo(self.root_dir):
            self.panel_error("This workspace isn't a git repository yet -- Initialize it (or "
                             "Publish Workspace to GitHub...) from the Source Control view.")
            return False
        return True

    def _git_authors_or_warn(self, bridge):
        authors = bridge.authors()
        if not authors:
            self.panel_error("No GitHub authors yet -- add one in Friday's Settings > Profile > "
                             "GitHub authors; the IDE asks which one to commit/push as.")
            return None
        return authors

    def _git_token_or_warn(self, bridge, remote, author=None):
        if not bridge.parse_github_url(remote):
            return ""
        token = bridge.resolve_token(author)
        if not token:
            self.panel_error("Push needs that account's token -- set it on the selected "
                             "author's row in Settings > Profile > GitHub authors. GitHub "
                             "actions use only that row; Web passwords is not a fallback.")
            return None
        return token

    def _ask_author(self, heading, authors, then, suggested=None):
        """Author picker (auto-picks the clone owner)."""
        if suggested:
            then(suggested)
            return
        labels = [a["username"] + (f"   <{a['email']}>" if a.get("email") else "")
                  for a in authors]
        sel = 0 if len(authors) == 1 else -1

        def got(i):
            if isinstance(i, (int, float)) and 0 <= int(i) < len(authors):
                then(authors[int(i)])
        self._ask("choice", got, title="Choose GitHub Author", label=heading + "\nCommits go "
                  "out under this identity; push auth comes from that author's token "
                  "(never shown).", options=labels, selected=sel, accept="Use this author")

    def _git_report(self, title, res):
        ok = isinstance(res, dict) and res.get("ok")
        text = "[%s] %s" % (title, (res.get("out") or res.get("error")
                                    or ("done" if ok else "failed")) if isinstance(res, dict)
                            else res)
        self._set(gitBusy="")
        if not ok:
            self.panel_error(text)
        else:
            self.show_panel("terminal")
            self.terminal_write(text + "\n", "ok")
        self.log_output("Run", text)
        self.refresh_explorer()
        self.refresh_git_view()
        self._refresh_branch()

    def _run_git_op(self, title, work):
        self.terminal_note(f"[{title}] working...")
        self._set(gitBusy=title)

        def worker():
            try:
                res = work()
            except Exception as exc:  # noqa: BLE001
                res = {"ok": False, "out": f"{title} died: {exc}"}
            self._post("call", lambda: self._git_report(title, res))
        threading.Thread(target=worker, daemon=True, name="FridayGitOp").start()

    def _off_thread(self, work, then):
        def worker():
            try:
                res = work()
            except Exception as exc:  # noqa: BLE001
                res = exc
            self._post("call", lambda: then(res))
        threading.Thread(target=worker, daemon=True, name="FridayGitLookup").start()

    # ---- init / clone -----------------------------------------------------------
    def git_init_repository(self):
        """Source Control > Initialize Repository: a real `git init`, echoed
        in the terminal (fast, so it runs inline on any thread)."""
        if not shutil.which("git"):
            self.panel_error("Git isn't installed, so a repository can't be initialized here.")
            return False
        import subprocess
        try:
            res = subprocess.run(["git", "init", self.root_dir], capture_output=True, text=True,
                                 timeout=15)
            out = (res.stdout + res.stderr).strip()
        except Exception as exc:  # noqa: BLE001
            self.panel_error(f"git init failed: {exc}")
            return False

        def report():
            self.terminal_write(f"{self._shell_prompt()}git init\n{out}\n", "out")
            return self._after_git_init()
        if threading.current_thread() is self._gui_thread:
            return report()
        self._post("call", report)
        return os.path.isdir(os.path.join(self.root_dir, ".git"))

    def _after_git_init(self):
        ok = os.path.isdir(os.path.join(self.root_dir, ".git"))
        if not ok:
            self.panel_error("git init did not complete successfully -- check the Terminal "
                             "panel for details.")
        self.refresh_explorer()
        self.refresh_git_view()
        self._refresh_branch()
        return ok

    def clone_repository_dialog(self, url=None):
        def got_url(u):
            u = (u or "").strip()
            if not u:
                return
            if not shutil.which("git"):
                self.panel_error("Git isn't installed on this PC (or not on PATH) -- install "
                                 "Git first.")
                return
            def got_dest(d):
                if not d:
                    # never a dead click: a cancelled pick explains itself
                    self.toast("Pick a folder to clone into -- nothing was cloned.")
                    self.terminal_note(f"[clone] cancelled: no destination folder picked for {u}")
                    return
                self.clone_repository(u, d)
            # the picker is a window-transient QML FolderDialog, so it can't
            # stack behind a topmost IDE window
            self._ask("openFolder", got_dest,
                      folder=os.path.expanduser("~"), title="Choose where to clone into")
        if url:
            got_url(url)
        else:
            self._ask("prompt", got_url, title="Clone Repository", label="Repository URL "
                      "— you'll be asked where to clone it into; it opens automatically "
                      "once done.", text="", accept="Clone")

    def clone_repository(self, url, dest_parent):
        name = url.rstrip("/").rsplit("/", 1)[-1]
        name = (name[:-4] if name.endswith(".git") else name) or "repository"
        dest = os.path.join(dest_parent, name)
        if os.path.exists(dest):
            self.panel_error(f"'{name}' already exists in {dest_parent}.")
            return
        self.show_panel("terminal")
        self.terminal_note(f"[clone] {url} -> {dest}")
        self._set(gitBusy="Clone")
        bridge = _bridge_module()

        def worker():
            cred = bridge.github_credential() if bridge else None
            msgs = []
            if cred and bridge.parse_github_url(url):
                msgs.append(("[clone] github.com URL -- authenticating with your stored token "
                             "(never shown)", "info"))
                res = bridge.clone(url, dest, token=cred["token"], timeout=600,
                                   username=cred.get("username"))
                ok = res["ok"]
                if res.get("retried_anonymous"):
                    msgs.append(("[clone] succeeded WITHOUT the rejected token -- refresh the "
                                 "github.com row in Settings > Profile > Web passwords.", "info"))
                if not ok:
                    msgs.append((res["out"], "err"))
            else:
                self.run_terminal_command(f'git clone "{url}" "{dest}"', timeout=600)
                ok = os.path.isdir(os.path.join(dest, ".git"))

            def finish():
                self._set(gitBusy="")
                for text, tag in msgs:
                    self.terminal_write(text + "\n", tag)
                if ok:
                    self.set_root(dest)
                    self.toast(f"Cloned {name}")
                else:
                    hint = ""
                    if bridge and bridge.parse_github_url(url) and not bridge.github_credential():
                        hint = (" If that repo is PRIVATE, add your github.com token in "
                                "Friday's Settings > Profile > Web passwords.")
                    self.panel_error("Clone failed — see the terminal panel for details." + hint)
            self._post("call", finish)
        threading.Thread(target=worker, daemon=True, name="FridayCloneRepo").start()

    # ---- commit / push / pull ---------------------------------------------------
    def github_commit_dialog(self, then_push=False):
        bridge = self._git_bridge_or_warn()
        if not bridge or not self._git_repo_guard(bridge):
            return
        authors = self._git_authors_or_warn(bridge)
        if not authors:
            return
        remote = bridge.remote_url(self.root_dir)
        suggested = bridge.suggested_author(remote, authors)

        def got_message(message):
            message = (message or "").strip()
            if not message:
                return
            heading = "Commit & push as which author?" if then_push else "Commit as which author?"
            self._ask_author(heading, authors, lambda a: got_author(message, a), suggested)

        def got_author(message, author):
            token = ""
            if then_push:
                if not remote:
                    self.panel_error("No origin remote yet -- use Publish to GitHub... first.")
                    return
                token = self._git_token_or_warn(bridge, remote, author)
                if token is None:
                    return

            def work():
                res = bridge.commit_all(self.root_dir, message, author)
                line = "committed as %s <%s>\n%s" % (author["username"],
                                                     author.get("email", ""), res["out"])
                if not (then_push and res["ok"]):
                    return {"ok": res["ok"], "out": line}
                pushed = bridge.note_bad_token(
                    bridge.push(self.root_dir, token=token, username=author["username"]), token)
                return {"ok": pushed["ok"], "out": line + "\n" + pushed["out"]}
            if then_push and bridge.parse_github_url(remote):
                self._commit_push_fork_flow(bridge, remote, message, author, token, work)
            else:
                self._run_git_op("Commit & Push" if then_push else "Commit", work)
        self._ask("prompt", got_message, title="Commit Changes", label="Commit message",
                  text="", accept="Commit")

    def github_commit_push_dialog(self):
        self.github_commit_dialog(then_push=True)

    def _commit_push_fork_flow(self, bridge, remote, message, author, token, standard_work):
        parsed = bridge.parse_github_url(remote)
        self.terminal_note("[Fork check] checking repository and upstream…")

        def discover():
            info = bridge.repo_info(parsed["owner"], parsed["repo"], token=token)
            parent = None
            if info.get("ok") and info.get("fork") and info.get("parent_full_name"):
                owner, _, repo = info["parent_full_name"].partition("/")
                if owner and repo:
                    parent = bridge.repo_info(owner, repo, token=token)
            return info, parent

        def after(result):
            if isinstance(result, Exception):
                result = ({"ok": False, "error": str(result)}, None)
            info, parent = result
            if not info.get("ok"):
                self.panel_error("Friday couldn't verify whether this GitHub repository is a "
                                 "fork, so it did not commit or push. Check the token/network "
                                 "and retry.\n" + info.get("error", ""))
                return
            if not info.get("fork"):
                self._run_git_op("Commit & Push", standard_work)
                return
            if not info.get("parent_full_name") or not parent or not parent.get("ok"):
                self.panel_error("Friday found the fork, but couldn't read its upstream "
                                 "repository details. Nothing was committed.\n"
                                 + ((parent or {}).get("error", "")))
                return
            slug = re.sub(r"[^a-z0-9]+", "-", message.lower()).strip("-")[:36] or "work"
            base_repo = parent.get("full_name") or info["parent_full_name"]
            base_branch = parent.get("default_branch") or "main"

            def got_branch(branch):
                branch = (branch or "").strip()
                if branch:
                    self._ask("prompt", lambda t: got_title(branch, (t or "").strip()),
                              title="Pull Request Title", label="PR title", text=message)

            def got_title(branch, title):
                if title:
                    self._ask("prompt", lambda b: got_body(branch, title, b),
                              title="Pull Request Description",
                              label="Describe what this change does and why:", text="",
                              multiline=True)

            def got_body(branch, title, body):
                if body is None:
                    return
                head = "%s:%s" % (parsed["owner"], branch)
                summary = ("Create branch: %s\nPush to: %s\nOpen PR: %s → %s:%s\n\nTitle: %s\n\n"
                           "Description:\n%s" % (branch, parsed["owner"], head, base_repo,
                                                  base_branch, title, body or "(empty)"))
                self._ask("confirm", lambda yes: yes and go(branch, title, body, head),
                          title="Commit, Push & Open Pull Request?", text=summary,
                          accept="Commit, Push & Open PR")

            def go(branch, title, body, head):
                def fork_work():
                    status = bridge.run_git(["status", "--porcelain"], cwd=self.root_dir)
                    if not status.get("ok"):
                        return status
                    if not status.get("out", "").strip():
                        return {"ok": False, "out": "No changes to commit; no branch or PR "
                                                    "was created."}
                    made = bridge.run_git(["checkout", "-b", branch], cwd=self.root_dir)
                    if not made.get("ok"):
                        return {"ok": False, "out": "Could not create branch %s:\n%s"
                                % (branch, made.get("out", ""))}
                    committed = bridge.commit_all(self.root_dir, message, author)
                    if not committed.get("ok"):
                        return {"ok": False, "out": "Created branch %s, but commit failed:\n%s"
                                % (branch, committed.get("out", ""))}
                    pushed = bridge.note_bad_token(
                        bridge.push(self.root_dir, token=token, branch=branch,
                                    username=author["username"]), token)
                    if not pushed.get("ok"):
                        return {"ok": False, "out": "Committed as %s <%s> on %s, but push "
                                "failed:\n%s" % (author["username"], author.get("email", ""),
                                                 branch, pushed.get("out", ""))}
                    pr = bridge.note_bad_token(bridge.create_pull(
                        base_repo, base_branch, head, title, body=body, token=token), token)
                    if not pr.get("ok"):
                        return {"ok": False, "out": "Committed and pushed branch %s, but PR "
                                "creation failed:\n%s" % (branch, pr.get("error") or pr.get("out", ""))}
                    return {"ok": True, "out": "Committed as %s <%s>\n%s\n%s\nPR opened: %s\n%s -> %s:%s"
                            % (author["username"], author.get("email", ""),
                               committed.get("out", ""), pushed.get("out", ""),
                               pr.get("html_url", ""), head, base_repo, base_branch)}
                self._run_git_op("Commit, Push & Open PR", fork_work)
            self._ask("prompt", got_branch, title="New Branch for Pull Request",
                      label="Feature branch name", text="feature/" + slug)
        self._off_thread(discover, after)

    def github_push(self):
        bridge = self._git_bridge_or_warn()
        if not bridge or not self._git_repo_guard(bridge):
            return
        authors = self._git_authors_or_warn(bridge)
        if not authors:
            return
        remote = bridge.remote_url(self.root_dir)
        if not remote:
            self.panel_error("No origin remote yet -- clone a repository or Publish to "
                             "GitHub... first.")
            return

        def got_author(author):
            token = self._git_token_or_warn(bridge, remote, author)
            if token is None:
                return
            branch = bridge.current_branch(self.root_dir)

            def work():
                res = bridge.note_bad_token(
                    bridge.push(self.root_dir, token=token, username=author["username"]), token)
                res["out"] = "pushing %s -> origin; outgoing commits by %s <%s>\n%s" % (
                    branch or "HEAD", author["username"], author.get("email", ""), res["out"])
                return res
            self._run_git_op("Push", work)
        self._ask_author("Push commits by which author?", authors, got_author,
                         bridge.suggested_author(remote, authors))

    def github_pull(self):
        bridge = self._git_bridge_or_warn()
        if not bridge or not self._git_repo_guard(bridge):
            return
        remote = bridge.remote_url(self.root_dir)
        if not remote:
            self.panel_error("No origin remote yet -- clone a repository or Publish to "
                             "GitHub... first.")
            return
        cred = bridge.github_credential()
        token = cred["token"] if cred and bridge.parse_github_url(remote) else ""
        self._run_git_op("Pull", lambda: bridge.pull(
            self.root_dir, token=token, username=cred.get("username") if cred else None))

    # ---- publish / PR -----------------------------------------------------------
    def github_publish_dialog(self):
        bridge = self._git_bridge_or_warn()
        if not bridge:
            return
        authors = self._git_authors_or_warn(bridge)
        if not authors:
            return
        if bridge.is_repo(self.root_dir) and bridge.has_remote(self.root_dir):
            self.panel_error("origin already points to " + bridge.remote_url(self.root_dir)
                             + " -- use Push / Commit & Push instead.")
            return

        def got_name(name):
            name = (name or "").strip()
            if not name:
                return
            if not re.fullmatch(r"[A-Za-z0-9._-]+", name):
                self.panel_error("Repository names may use letters, digits, '.', '_' and '-'.")
                return
            self._ask("choice", lambda i: i is not None and int(i) >= 0 and got_vis(name, int(i) == 0),
                      title="Repository visibility", label=f"Who can see '{name}'?",
                      options=["Private", "Public"], selected=0, accept="Continue")

        def got_vis(name, private):
            self._ask("prompt", lambda m: (m or "").strip() and self._ask_author(
                "Publish to GitHub as which author?", authors,
                lambda a: publish(name, private, m.strip(), a)),
                title="Initial Commit", label="Message for the first commit",
                text="Initial commit")

        def publish(name, private, message, author):
            token = bridge.resolve_token(author)
            if not token:
                self.panel_error("Publishing as %s needs that account's token -- set it on the "
                                 "author's row in Settings > Profile > GitHub authors."
                                 % author["username"])
                return

            def work():
                steps = []

                def ok_of(res):
                    steps.append(res.get("out") or res.get("error", ""))
                    return res.get("ok")
                if not bridge.is_repo(self.root_dir):
                    if not ok_of(bridge.run_git(["init"], cwd=self.root_dir)):
                        return {"ok": False, "out": "\n".join(steps)}
                created = bridge.create_repo(name, token, private=private)
                steps.append("created %s (%s)" % (created.get("full_name", name) if created.get("ok")
                                                  else name, "private" if private else "public"))
                if not created.get("ok"):
                    return {"ok": False, "out": created.get("error", "create failed")}
                clone_url = created.get("clone_url") or (
                    "https://github.com/%s/%s.git" % (author["username"], name))
                if not ok_of(bridge.add_remote(self.root_dir, clone_url)):
                    return {"ok": False, "out": "\n".join(steps)}
                committed = bridge.commit_all(self.root_dir, message, author)
                steps.append("committed as %s <%s>\n%s" % (author["username"],
                                                           author.get("email", ""), committed["out"]))
                if not committed.get("ok"):
                    return {"ok": False, "out": "\n".join(steps)}
                pushed = bridge.note_bad_token(
                    bridge.push(self.root_dir, token=token, username=author["username"]), token)
                steps.append(pushed["out"])
                if created.get("html_url"):
                    steps.append("Repository: " + created["html_url"])
                return {"ok": pushed.get("ok"), "out": "\n".join(steps)}
            self._run_git_op("Publish to GitHub", work)
        self._ask("prompt", got_name, title="New GitHub Repository", label="Repository name",
                  text=os.path.basename(self.root_dir) or "new-project", accept="Next")

    def github_pr_dialog(self):
        bridge = self._git_bridge_or_warn()
        if not bridge or not self._git_repo_guard(bridge):
            return
        remote = bridge.remote_url(self.root_dir)
        parsed = bridge.parse_github_url(remote)
        if not parsed:
            self.panel_error("Pull requests need a github.com origin -- this workspace's origin "
                             "points elsewhere.")
            return
        token = bridge.resolve_token(bridge.suggested_author(remote, bridge.authors()))
        if not token:
            self.panel_error("Opening a PR needs that account's token -- set it on the "
                             "author's row in Settings > Profile > GitHub authors.")
            return
        branch = bridge.current_branch(self.root_dir)
        if not branch:
            self.panel_error("Detached HEAD -- check out a branch first.")
            return
        self.terminal_note("[PR] checking the repository + any upstream fork parent...")

        def discover():
            info = bridge.repo_info(parsed["owner"], parsed["repo"], token=token)
            parent = None
            if info.get("ok") and info.get("fork") and info.get("parent_full_name"):
                p_owner, _, p_repo = info["parent_full_name"].partition("/")
                if p_owner and p_repo:
                    parent = bridge.repo_info(p_owner, p_repo, token=token)
            subject = bridge.run_git(["log", "-1", "--format=%s"], cwd=self.root_dir)
            return info, parent, subject

        def after(data):
            if isinstance(data, Exception):
                self._git_report("PR lookup", {"ok": False, "out": str(data)})
                return
            info, parent, subject = data
            if not info.get("ok"):
                self._git_report("PR lookup", {"ok": False, "out": info.get("error", "")})
                return
            if parent and parent.get("ok"):
                base_repo = parent.get("full_name") or info["parent_full_name"]
                base_branch = parent.get("default_branch") or "main"
                head, route = "%s:%s" % (parsed["owner"], branch), "fork -> upstream"
            else:
                base_repo = info.get("full_name") or "%s/%s" % (parsed["owner"], parsed["repo"])
                base_branch = info.get("default_branch") or "main"
                head, route = branch, "same repository"
            initial = (subject["out"].splitlines()[0] if subject.get("ok") and subject.get("out")
                       else "%s work on %s" % (parsed["repo"], branch))

            def got_title(title):
                title = (title or "").strip()
                if not title:
                    return
                summary = "%s  ->  %s:%s\n(%s)\n\nTitle: %s" % (head, base_repo, base_branch,
                                                              route, title)

                def work():
                    res = bridge.create_pull(base_repo, base_branch, head, title, token=token)
                    if res.get("ok"):
                        res["out"] = "PR opened: %s\n%s -> %s:%s" % (
                            res.get("html_url", ""), head, base_repo, base_branch)
                    return bridge.note_bad_token(res, token)
                self._ask("confirm", lambda yes: yes and self._run_git_op("Pull Request", work),
                          title="Create this pull request?", text=summary, accept="Create PR")
            self._ask("prompt", got_title, title="Open Pull Request", label="PR title",
                      text=initial, accept="Next")
        self._off_thread(discover, after)

    # ---- per-file actions -------------------------------------------------------
    def git_open_diff(self, path):
        """Open the file; the diff itself goes to the Output (Run) channel."""
        self.open_file(path)
        try:
            import subprocess
            out = subprocess.run(["git", "diff", "--", path], cwd=self.root_dir,
                                 capture_output=True, text=True, timeout=10).stdout
        except Exception as exc:  # noqa: BLE001
            out = str(exc)
        if out.strip():
            self.log_output("Run", f"$ git diff -- {os.path.relpath(path, self.root_dir)}\n{out}")
            self.set_output_channel("Run")
            self.show_panel("output")

    def git_discard(self, path):
        rel = os.path.relpath(path, self.root_dir)

        def go(yes):
            if not yes:
                return
            import subprocess
            tracked = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=self.root_dir,
                                     capture_output=True, text=True).returncode == 0
            if tracked:
                subprocess.run(["git", "checkout", "--", rel], cwd=self.root_dir,
                               capture_output=True, text=True)
            else:
                try:
                    self.fs.trash(rel)
                except Exception as exc:  # noqa: BLE001
                    self.panel_error(f"Couldn't discard {rel}: {exc}")
            try:
                import ide_build_notes
                ide_build_notes.record_change_or_revert(
                    self.root_dir, "revert", f"Reverted / discarded changes to '{rel}'."
                )
            except Exception:  # noqa: BLE001
                pass
            self.refresh_explorer()
            self.refresh_git_view()
        self._ask("confirm", go, title="Discard changes?",
                  text=f"Discard all changes to {rel}? Untracked files go to the recoverable "
                       "trash folder.", accept="Discard")
