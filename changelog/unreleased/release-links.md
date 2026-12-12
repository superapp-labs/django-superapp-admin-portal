## Security
- The release workflow reads and writes the changelog only as regular files: a fragment, `CHANGELOG.md`, a
  `changelog/v*.md` file or a `changelog/` folder reached through a symbolic link stops the release before it
  commits or pushes. A merged fragment linked to `/proc/self/environ` used to put the job's write token into the
  release commit, the tag and the release notes. Its scripts also run as `python3 -I`, so no module in the checkout
  stands in for one of Python's; only the steps that call `gh` hold the token; and a pull request that adds a
  symbolic link outside `example/` fails its checks.
