# Agent Resources

This repository provides customization examples for Google Antigravity.

---

## 🛠️ Available Skills

*Extend this list as new skills are introduced to help the agent automate tasks:*

- **[cloud-foundation-fabric](skills/cloud-foundation-fabric/SKILL.md)** - Best practices and automation scripts for deploying GCP infrastructure using CFF modules.

---

## ⚓ Automated Hooks

*Extend this list as new pre-tool/post-tool execution checks are registered:*

- **gitleaks-secret-gate** (PreToolUse) - Scans modified/created files for secrets before writing them using Gitleaks. Configured via `hooks.json` and executed by `./hooks-scripts/gitleaks-hook.sh`.
- *(Add new hooks here)*

---

## 📋 Prerequisites

### Gitleaks Installation

To support secret scanning hooks, install Gitleaks. You can download, extract, and install the `amd64` distribution tarball:

```bash
LATEST_TAG=$(curl -s https://api.github.com/repos/gitleaks/gitleaks/releases/latest | grep -oP '"tag_name":\s*"\K[^"]+') && \
VERSION_NUM=${LATEST_TAG#v} && \
wget -qO- "https://github.com/gitleaks/gitleaks/releases/download/${LATEST_TAG}/gitleaks_${VERSION_NUM}_linux_x64.tar.gz" | tar -xz gitleaks && \
sudo mv gitleaks /usr/local/bin/gitleaks && \
gitleaks version
```

