# Lokale AI

*[English](README.md)*

Een kleine, snelle webinterface die alles toont wat op je lokale AI-machine draait: welke modellen
geladen zijn en wie ze gebruikt, de modelbibliotheek, GPU-geheugen en -belasting in de tijd,
requests en tokens per client, en de status van de AI-diensten eromheen. Elke functie is een plugin.

![Overzicht](docs/overview.png)

## Functies

| Plugin | Wat hij doet |
|---|---|
| **Actieve modellen** | Wat Ollama in het geheugen heeft (VRAM/CPU, vervaltijd), welke clients het recent gebruikten, laden op vraag, ontladen met getypte bevestiging. VRAM per model in de tijd. |
| **Modelbibliotheek** | Alle gedownloade modellen met grootte, familie, kwantisatie en laatste gebruiker. Nieuwe modellen downloaden met een schatting tegenover de vrije schijfruimte, verwijderen met getypte bevestiging (geweigerd zolang geladen). |
| **GPU** | VRAM, belasting, temperatuur en vermogen per GPU (nvidia-smi), processen op de GPU met eigenaar (systemd-unit, container of eigen label) en een optioneel tijdslotplan per klokuur. |
| **Gebruik** | Requests, tokens in/uit, gemiddelde en totale tijd per client over 1 uur tot 30 dagen. Alleen-lezen uit Ollama's requestlog, of exact (model + tokens) via de optionele meetproxy. |
| **Diensten** | Status van de AI-diensten op de machine (HTTP, systemd-unit of container, uptime, requests en modellen in de laatste 24 u), waarvoor elke dienst dient, automatisch zoeken, en starten/stoppen/herstarten met getypte bevestiging. Beschermde diensten blijven op slot. |
| **Plugins** | Elke dienst is een plugin: extra AI-diensten installeren (Docker Compose-stacks zoals Open WebUI, Whisper, Wyoming Whisper/Piper en de ModLab AI-worker, of Ollama met de officiële installer), instellingen en API-sleutels later aanpassen, bijwerken en verwijderen. Apps die al draaien worden herkend en beheerd. Sleutels staan alleen in de `.env` van de stack (0600, root) en worden nooit meer getoond. |

Kern: lokale login met TOTP-MFA (werkt altijd op zichzelf), optionele OIDC (bv. Authentik) die
alleen aan bestaande accounts koppelt, rollen beheerder/kijker, auditlog, interface in EN/NL (volgt
de browsertaal; wisselen op de aanmeldpagina of in het menu),
pagina Over & updates met zelfupdate (geblokkeerd als ClusterForge de installatie beheert).

### Veiligheid

* Alleen lezen tegenover andere diensten. Niets wordt ontladen, verwijderd of aangepast zonder
  expliciete actie van een beheerder met MFA; ontladen en verwijderen vragen de getypte modelnaam.
* De meetproxy staat standaard **uit**. Clients gaan er pas door als jij ze ernaar laat wijzen.
* Geen telemetrie. Draait als eigen gebruiker zonder rechten, met systemd-sandboxing.
* Acties die root nodig hebben gaan via een kleine root-helper (`lokale-ai-helper`) met een vaste
  lijst handelingen: systemd-units starten/stoppen (nooit ssh, docker, Proxmox, firewall of zichzelf)
  en alleen stacks uit de meegeleverde catalogus beheren.
* Stuurt zelf security-headers mee (CSP, frame-ancestors, nosniff, Referrer-Policy, Permissions-Policy),
  dus ook veilig zonder reverse proxy. HSTS staat standaard uit omdat een proxy dat meestal zet; zet
  het aan met `LAI_HSTS=1` als de app zelf via HTTPS bereikbaar is.

## Vereisten

Gemeten op een Debian 13-LXC: Lokale AI zelf gebruikt in rust ongeveer 80 MB RAM en 3 GB schijf
(met de Python-omgeving). De modellen bepalen de rest.

| | Minimum | Aanbevolen |
|---|---|---|
| CPU | 1 core | een GPU (NVIDIA) of 4+ cores |
| RAM | 512 MB + de grootte van het model | 8 GB of meer, afhankelijk van het model |
| Schijf | 5 GB + je modellen | 5 GB + je modellen |

Modelgroottes ter vergelijking: `qwen3:0.6b` ≈ 0,5 GB, een 8B-model ≈ 5-6 GB (in RAM of VRAM als het
geladen is, en op schijf).

## Installeren (bare metal / LXC)

Nodig: Debian 12/13 of Ubuntu 22.04+ met systemd en `python3` >= 3.11 (de installer zet
`python3-venv` en `curl` zelf met apt als ze ontbreken). Ollama draait op dezelfde machine: installeer
het zelf, voeg `--with-ollama` toe, of installeer het later onder Plugins. In één regel, met internet:

```bash
curl -fsSL https://raw.githubusercontent.com/Jonasz1996/lokale-ai/main/deploy/get.sh | sudo bash
```

Dat haalt de nieuwste release op, controleert de checksum en start de installer (opties zoals
`--port 8095` of `--version 0.2.2` komen na `sudo bash -s --`).

### Offline bundel

Download `lokale-ai-bundle-<versie>.tar.gz` uit de releases, controleer de `.sha256` en:

```bash
tar xzf lokale-ai-bundle-<versie>.tar.gz
cd lokale-ai-<versie>
sudo ./deploy/install.sh            # voeg --port 8095 toe om de poort te wijzigen
```

Alle Python-wheels zitten in de bundel, dus de machine heeft geen internet nodig. Het eerste
beheerderswachtwoord staat in `/root/lokale-ai-admin.txt`. Meld aan, stel MFA in onder Account en
wijzig het wachtwoord (`--admin-user NAAM` kiest de naam bij een nieuwe installatie). Instellingen
staan in `/etc/lokale-ai.env` (zie [deploy/lokale-ai.env.example](deploy/lokale-ai.env.example)).

Terug naar de vorige versie (met database): `sudo /opt/lokale-ai/current/deploy/install.sh --terug`.
Verwijderen: `sudo /opt/lokale-ai/current/deploy/install.sh --verwijder` (gegevens blijven; `--purge` wist ze ook).
Instellingen zonder het bestand te bewerken: `--set LAI_PUBLIC_URL=https://...` (meermaals te gebruiken).

Beheerd door ClusterForge: zie [docs/clusterforge.nl.md](docs/clusterforge.nl.md).

### Docker

```bash
docker run -d --name lokale-ai --network host --gpus all -v lokale-ai:/data \
  -e LAI_PROXY_ENABLED=1 ghcr.io/jonasz1996/lokale-ai:v<versie>
```

## Meetproxy

Zet `LAI_PROXY_ENABLED=1`. De proxy luistert op `LAI_PROXY_PORT` (standaard 11435) en stuurt alles
door naar Ollama. Laat een client naar die poort wijzen in plaats van 11434 en zijn requests worden
geteld met model en tokens. Benoem clients per IP onder Beheer > Plugins > Gebruik, of laat ze een
`X-Client-Name`-header meesturen. Zet clients één voor één over.

## Plugins

Ingebouwde plugins zet je aan en uit en stel je in onder Beheer > Plugins. Externe plugins (zip met
`manifest.json`, `plugin.py`, `ui.js`) kan je vanuit het dashboard installeren als
`LAI_ALLOW_EXTERNAL_PLUGINS=1`. Zie [docs/plugins.nl.md](docs/plugins.nl.md).

## Ontwikkelen

```bash
python3 -m venv .venv && . .venv/bin/activate && pip install -e '.[dev]'
pytest && ruff check .
python -m tests.fake_ollama 11999 &      # nep-Ollama om lokaal te testen
LAI_DATA_DIR=./data LAI_OLLAMA_URL=http://127.0.0.1:11999 LAI_NVIDIA_SMI=tests/fixtures/nvidia-smi lokale-ai
```

## Licentie

[AGPL-3.0](LICENSE)
