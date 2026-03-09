# OpenClaw Task System (plugin)

This repository packages the OpenClaw **task-system** plugin for distribution via GitHub Releases.

## Install (no git clone)

1) Download the latest release asset `task-system-<version>.tgz`.

2) Install from the local file:

```bash
openclaw plugins install ./task-system-<version>.tgz
openclaw gateway restart
openclaw plugins list
```

> Tip: `openclaw plugins install` supports local `.tgz` and `.zip` files.

## Release

Create and push a tag:

```bash
git tag v0.1.0
git push origin v0.1.0
```

GitHub Actions will attach `.tgz` / `.zip` + `SHA256SUMS.txt` to the Release.
