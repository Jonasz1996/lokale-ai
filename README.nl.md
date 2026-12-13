# Lokale AI

*[English](README.md)*

Een kleine, snelle webinterface die alles toont wat op je lokale AI-machine draait: welke modellen
geladen zijn en wie ze gebruikt, de modelbibliotheek, GPU-geheugen en -belasting in de tijd,
requests en tokens per client, en de status van de AI-diensten eromheen. Elke functie is een plugin.

## Functies

| Plugin | Wat hij doet |
|---|---|
| **Actieve modellen** | Wat Ollama in het geheugen heeft (VRAM/CPU, vervaltijd), welke clients het recent gebruikten, laden op vraag, ontladen met getypte bevestiging. VRAM per model in de tijd. |
| **Modelbibliotheek** | Alle gedownloade modellen met grootte, familie, kwantisatie en laatste gebruiker. Nieuwe modellen downloaden met een schatting tegenover de vrije schijfruimte, verwijderen met getypte bevestiging (geweigerd zolang geladen). |
| **GPU** | VRAM, belasting, temperatuur en vermogen per GPU (nvidia-smi), processen op de GPU met eigenaar (systemd-unit, container of eigen label) en een optioneel tijdslotplan per klokuur. |
| **Gebruik** | Requests, tokens in/uit, gemiddelde en totale tijd per client over 1 uur tot 30 dagen. Alleen-lezen uit Ollama's requestlog, of exact (model + tokens) via de optionele meetproxy. |
| **Diensten** | Status van de AI-diensten op de machine (HTTP, systemd-unit of container, uptime, requests en modellen in de laatste 24 u), waarvoor elke dienst dient, automatisch zoeken, en starten/stoppen/herstarten met getypte bevestiging. Beschermde diensten blijven op slot. |
| **Catalogus** | Extra AI-diensten installeren als Docker Compose-stack (Open WebUI, Whisper, Wyoming Whisper/Piper), instellingen en API-sleutels later aanpassen, weer verwijderen. Sleutels staan alleen in de `.env` van de stack (0600, root) en worden nooit meer getoond. |

Kern: lokale login met TOTP-MFA (werkt altijd op zichzelf), optionele OIDC (bv. Authentik) die
alleen aan bestaande accounts koppelt, rollen beheerder/kijker, auditlog, interface in EN/NL,
pagina Over & updates met zelfupdate (geblokkeerd als ClusterForge de installatie beheert).

### Veiligheid

* Alleen lezen tegenover andere diensten. Niets wordt ontladen, verwijderd of aangepast zonder
  expliciete actie van een beheerder met MFA; ontladen en verwijderen vragen de getypte modelnaam.
* De meetproxy staat standaard **uit**. Clients gaan er pas door als jij ze ernaar laat wijzen.
* Geen telemetrie. Draait als eigen gebruiker zonder rechten, met systemd-sandboxing.
* Acties die root nodig hebben gaan via een kleine root-helper (`lokale-ai-helper`) met een vaste
  lijst handelingen: systemd-units starten/stoppen (nooit ssh, docker, Proxmox, firewall of zichzelf)
  en alleen stacks uit de meegeleverde catalogus beheren.

## Installeren (bare metal / LXC)

Nodig: Debian 12/13 of Ubuntu 22.04+ met systemd, `python3` >= 3.11 + `python3-venv`, `curl`, en
Ollama op dezelfde machine. In één regel, met internet:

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
sudo ./deploy/install.sh
```

Alle Python-wheels zitten in de bundel, dus de machine heeft geen internet nodig. Het eerste
beheerderswachtwoord staat in `/root/lokale-ai-admin.txt`. Meld aan, stel MFA in onder Account en
wijzig het wachtwoord. Instellingen staan in `/etc/lokale-ai.env`.

Terug naar de vorige versie (met database): `sudo /opt/lokale-ai/current/deploy/install.sh --terug`.
Verwijderen: `sudo /opt/lokale-ai/current/deploy/install.sh --verwijder` (gegevens blijven; `--purge` wist ze ook).
Instellingen zonder het bestand te bewerken: `--set LAI_PUBLIC_URL=https://...` (meermaals te gebruiken).

Beheerd door ClusterForge: zie [docs/clusterforge.md](docs/clusterforge.md).

## Meetproxy

Zet `LAI_PROXY_ENABLED=1`. De proxy luistert op `LAI_PROXY_PORT` (standaard 11435) en stuurt alles
door naar Ollama. Laat een client naar die poort wijzen in plaats van 11434 en zijn requests worden
geteld met model en tokens. Benoem clients per IP onder Beheer > Plugins > Gebruik, of laat ze een
`X-Client-Name`-header meesturen. Zet clients één voor één over.

## Licentie

[AGPL-3.0](LICENSE)
