<p align="center">
  <img src="docs/assets/logo.svg" alt="Lokale AI" width="96">
</p>

<h1 align="center">Lokale AI</h1>

<p align="center">
  <b>Een webinterface om lokale AI-modellen op je eigen hardware te draaien en te beheren: modellen, GPU, gebruik en de apps die ze gebruiken.</b><br>
  <a href="README.md">English</a> · Nederlands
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
  <a href="docs/install.nl.md"><b>📖 Documentatie</b></a> ·
  <a href="https://github.com/orgs/jbogaert-labs/discussions">💬 Vragen & ideeën</a> ·
  <a href="https://github.com/sponsors/Jonasz1996">💖 Sponsor</a> ·
  <a href="https://buymeacoffee.com/jbogaertlabs">☕ Trakteer me op een koffie</a>
</p>

<p align="center">
  <img src="docs/assets/screenshots/nl/overview.png" alt="Lokale AI overzicht" width="900">
</p>

<details>
<summary>Meer screenshots</summary>

| | |
|---|---|
| ![Actieve modellen](docs/assets/screenshots/nl/active-models.png) | ![Modelbibliotheek](docs/assets/screenshots/nl/model-library.png) |
| ![GPU](docs/assets/screenshots/nl/gpu.png) | ![Gebruik](docs/assets/screenshots/nl/usage.png) |
| ![Diensten](docs/assets/screenshots/nl/services.png) | ![Plugins](docs/assets/screenshots/nl/plugins.png) |

</details>

> [!WARNING]
> **Vroege fase.** Lokale AI bedient elke dag de AI-functies van mijn andere apps, maar het is jonge software. Verwacht ingrijpende wijzigingen vóór v1.0.

## Belangrijkste functies

- **Actieve modellen**: wat Ollama geladen heeft (VRAM/CPU), welke apps het gebruikten, laden op vraag, ontladen met getypte bevestiging.
- **Modelbibliotheek**: modellen downloaden met een controle van de schijfruimte, grootte en laatste gebruiker zien, verwijderen met bevestiging.
- **GPU-overzicht**: VRAM, belasting, temperatuur en vermogen, welk proces de GPU gebruikt, en een optioneel tijdslotplan.
- **Gebruik per app**: requests en tokens per client over 1 uur tot 30 dagen, zodat je ziet welke app je AI gebruikt.
- **Diensten**: status van de AI-diensten op de machine, waarvoor elke dienst dient en wie hem gebruikt, starten/stoppen/herstarten met bevestiging. Beschermde diensten blijven op slot.
- **Plugins**: AI-diensten installeren met één klik (Ollama, Open WebUI, Whisper, Wyoming Whisper/Piper, ModLab AI-worker), instellingen en API-sleutels later aanpassen. Sleutels blijven op de machine.
- **Alles blijft lokaal**: geen cloud-AI, geen telemetrie. Lokale login met MFA; SSO (OIDC, bv. Authentik) als optionele extra die alleen aan bestaande accounts koppelt.
- Interface in het Engels en het Nederlands, ingebouwde pagina **Over & updates**.

## Snel starten

**Linux** (Debian 12/13, Ubuntu 22.04+, Proxmox-LXC, … met systemd):
```bash
curl -fsSL https://raw.githubusercontent.com/jbogaert-labs/lokale-ai/main/deploy/get.sh | sudo bash
```

Zet `-s -- --with-ollama` na `sudo bash` om ook Ollama te installeren. Het script haalt de nieuwste release
op, controleert de checksum, installeert wat ontbreekt (`python3-venv`, `curl`) en start Lokale AI op poort 8095.
Hetzelfde commando opnieuw draaien werkt bij; je instellingen in `/etc/lokale-ai.env` blijven staan en de
database wordt eerst geback-upt. Open `http://<je-server>:8095`, meld aan met het eerste beheerderswachtwoord
uit `/root/lokale-ai-admin.txt` en stel MFA in onder Account.

## Vereisten

Gemeten op een Debian 13-LXC: Lokale AI zelf gebruikt in rust ongeveer 80 MB RAM en 3 GB schijf. De modellen bepalen de rest.

| | Minimum | Aanbevolen |
|---|---|---|
| CPU | 1 core (amd64 of arm64) | 4+ cores |
| RAM | 512 MB + grootte van het model | 8 GB+ (afhankelijk van het model) |
| Schijf | 5 GB + modellen | 50 GB+ voor meerdere modellen |
| Software | Linux met systemd, Python 3.11+, Ollama (of `--with-ollama`) | Docker voor de plugins in containers |
| GPU | niet nodig (kleine modellen draaien op de CPU) | NVIDIA-GPU met 8 GB+ VRAM |

Ter vergelijking: `qwen3:0.6b` ≈ 0,5 GB, een 8B-model ≈ 5-6 GB.

## Andere manieren om te installeren

- **Offline bundel**: download `lokale-ai-bundle-<versie>.tar.gz` uit de releases en draai `deploy/install.sh`; alle Python-pakketten zitten erin. Zie [Installatie](docs/install.nl.md).
- **Docker**: [`docker-compose.yml`](docker-compose.yml) draait het container-image naast een Ollama op de host.
- **Bestaande Ollama elders**: zet `LAI_OLLAMA_URL` naar die server.
- **ClusterForge**: rolspecificatie in [docs/clusterforge.nl.md](docs/clusterforge.nl.md).

## Documentatie

[Installatie en beheer](docs/install.nl.md) ·
[Een plugin schrijven](docs/plugins.nl.md) ·
[ClusterForge-rol](docs/clusterforge.nl.md) ·
[Changelog](CHANGELOG.md)

## Beveiliging

Een kwetsbaarheid gevonden? Open **geen** publieke issue. Meld het privé zoals beschreven in [SECURITY.md](SECURITY.md).

## Steun het project

Lokale AI is gratis. Heb je er iets aan, dan kan je me [💖 sponsoren op GitHub](https://github.com/sponsors/Jonasz1996) of [☕ trakteren op een koffie](https://buymeacoffee.com/jbogaertlabs). Zo blijven de updates komen.

## Over dit project

Gebouwd door een systeembeheerder als homelabhobby, ontwikkeld met hulp van AI (Claude) en dagelijks getest op een Proxmox-cluster met meerdere nodes.
De code is grotendeels "gevibecodet" met Claude: ik ontwerp, test en draai het, de AI schrijft het meeste van de code. Bekijk het zoals elk jong project voor je het belangrijke gegevens toevertrouwt.

## Licentie

[GNU AGPL-3.0](LICENSE). Je mag het gebruiken, aanpassen en delen; bied je een aangepaste versie aan als dienst, dan moet je je wijzigingen ook delen.
