<p align="center">
  <img src="docs/assets/logo.svg" alt="Lokale AI" width="96">
</p>

<h1 align="center">Lokale AI</h1>

<p align="center">
  <b>A web interface to run and manage local AI models on your own hardware: models, GPU, usage and the apps that use them.</b><br>
  English · <a href="README.nl.md">Nederlands</a>
</p>

<p align="center">
  <a href="https://github.com/jbogaert-labs/lokale-ai/releases"><img src="https://img.shields.io/github/v/release/jbogaert-labs/lokale-ai?include_prereleases" alt="Release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/jbogaert-labs/lokale-ai" alt="License"></a>
  <!-- Activated after the security test round:
  <a href="https://scorecard.dev/viewer/?uri=github.com/jbogaert-labs/lokale-ai"><img src="https://api.scorecard.dev/projects/github.com/jbogaert-labs/lokale-ai/badge" alt="OpenSSF Scorecard"></a>
  <a href="https://github.com/jbogaert-labs/lokale-ai/actions/workflows/codeql.yml"><img src="https://github.com/jbogaert-labs/lokale-ai/actions/workflows/codeql.yml/badge.svg" alt="CodeQL"></a>
  <a href="https://www.bestpractices.dev/projects/PROJECT_ID"><img src="https://www.bestpractices.dev/projects/PROJECT_ID/badge" alt="OpenSSF Best Practices"></a>
  -->
</p>

<p align="center">
  <a href="docs/install.md"><b>📖 Documentation</b></a> ·
  <a href="https://github.com/orgs/jbogaert-labs/discussions">💬 Questions & ideas</a> ·
  <a href="https://github.com/sponsors/Jonasz1996">💖 Sponsor</a> ·
  <a href="https://buymeacoffee.com/jbogaertlabs">☕ Buy me a coffee</a>
</p>

<p align="center">
  <img src="docs/assets/screenshots/overview.png" alt="Lokale AI overview" width="900">
</p>

<details>
<summary>More screenshots</summary>

| | |
|---|---|
| ![Active models](docs/assets/screenshots/active-models.png) | ![Model library](docs/assets/screenshots/model-library.png) |
| ![GPU](docs/assets/screenshots/gpu.png) | ![Usage](docs/assets/screenshots/usage.png) |
| ![Services](docs/assets/screenshots/services.png) | ![Plugins](docs/assets/screenshots/plugins.png) |

</details>

> [!WARNING]
> **Early stage.** Lokale AI serves the AI features of my other apps every day, but it is young software. Expect breaking changes before v1.0.

## Key features

- **Running models**: what Ollama has loaded (VRAM/CPU), which apps used it, load on demand, unload with typed confirmation.
- **Model library**: download models with a disk-space check, see size and who used them last, delete with confirmation.
- **GPU view**: VRAM, load, temperature and power, which process uses the GPU, and an optional time-slot plan.
- **Usage per app**: requests and tokens per client from 1 hour to 30 days, so you see which app uses your AI.
- **Services**: health of the AI services on the box, what each one is for and who uses it, start/stop/restart with confirmation. Protected services stay locked.
- **Plugins**: install AI services in one click (Ollama, Open WebUI, Whisper, Wyoming Whisper/Piper, ModLab AI worker), change settings and API keys later. Keys stay on the box.
- **Everything stays local**: no cloud AI, no telemetry. Local login with MFA; SSO (OIDC, e.g. Authentik) as an optional extra that only links to existing accounts.
- English and Dutch interface, built-in **About & updates**.

## Quick start

**Linux** (Debian 12/13, Ubuntu 22.04+, Proxmox LXC, … with systemd):
```bash
curl -fsSL https://raw.githubusercontent.com/jbogaert-labs/lokale-ai/main/deploy/get.sh | sudo bash
```

Add `-s -- --with-ollama` after `sudo bash` to install Ollama too. The script downloads the latest release,
checks its checksum, installs what is missing (`python3-venv`, `curl`) and starts Lokale AI on port 8095.
Running the same command again updates it; your settings in `/etc/lokale-ai.env` are kept and the database is
backed up first. Open `http://<your-server>:8095`, log in with the first admin password from
`/root/lokale-ai-admin.txt` and set up MFA under Account.

## Requirements

Measured on a Debian 13 LXC: Lokale AI itself uses about 80 MB RAM at rest and 3 GB of disk. The models are what count.

| | Minimum | Recommended |
|---|---|---|
| CPU | 1 core (amd64 or arm64) | 4+ cores |
| RAM | 512 MB + model size | 8 GB+ (depends on the model) |
| Disk | 5 GB + models | 50 GB+ for several models |
| Software | Linux with systemd, Python 3.11+, Ollama (or `--with-ollama`) | Docker for the container-based plugins |
| GPU | not needed (small models run on CPU) | NVIDIA GPU with 8 GB+ VRAM |

For reference: `qwen3:0.6b` ≈ 0.5 GB, an 8B model ≈ 5-6 GB.

## Other ways to install

- **Offline bundle**: download `lokale-ai-bundle-<version>.tar.gz` from the releases and run `deploy/install.sh`; all Python packages are inside. See [Installation](docs/install.md).
- **Docker**: [`docker-compose.yml`](docker-compose.yml) runs the container image next to an Ollama on the host.
- **Existing Ollama elsewhere**: set `LAI_OLLAMA_URL` to that server.
- **ClusterForge**: role specification in [docs/clusterforge.md](docs/clusterforge.md).

## Documentation

[Installation and operation](docs/install.md) ·
[Writing a plugin](docs/plugins.md) ·
[ClusterForge role](docs/clusterforge.md) ·
[Changelog](CHANGELOG.md)

## Security

Found a vulnerability? Please **do not** open a public issue. Report it privately as described in [SECURITY.md](SECURITY.md).

## Support the project

Lokale AI is free. If it helps you, you can [💖 sponsor me on GitHub](https://github.com/sponsors/Jonasz1996) or [☕ buy me a coffee](https://buymeacoffee.com/jbogaertlabs). It keeps the updates coming.

## About this project

Built by a sysadmin as a homelab hobby, developed with the help of AI (Claude) and tested daily on a multi-node Proxmox cluster.
The code is largely "vibe-coded" with Claude: I design, test and run it, the AI writes most of the code. Review it like you would any young project before trusting it with important data.

## License

[GNU AGPL-3.0](LICENSE). You may use, change and share it; if you offer a modified version as a service, you must share your changes too.
