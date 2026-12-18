# Installatie en beheer

*[English](install.md)* · [Terug naar README](https://github.com/jbogaert-labs/lokale-ai/blob/main/README.nl.md)

## Veiligheid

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

## Installeren (bare metal / LXC)

Nodig: Debian 12/13 of Ubuntu 22.04+ met systemd en `python3` >= 3.11 (de installer zet
`python3-venv` en `curl` zelf met apt als ze ontbreken). Ollama draait op dezelfde machine: installeer
het zelf, voeg `--with-ollama` toe, of installeer het later onder Plugins. In één regel, met internet:

```bash
curl -fsSL https://docs.jbogaert.be/lokale-ai/install.sh | sudo bash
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
staan in `/etc/lokale-ai.env` (zie [deploy/lokale-ai.env.example](https://github.com/jbogaert-labs/lokale-ai/blob/main/deploy/lokale-ai.env.example)).

Terug naar de vorige versie (met database): `sudo /opt/lokale-ai/current/deploy/install.sh --terug`.
Verwijderen: `sudo /opt/lokale-ai/current/deploy/install.sh --verwijder` (gegevens blijven; `--purge` wist ze ook).

De installer spreekt Nederlands of Engels: hij volgt `LAI_LANG` of de systeemtaal (`nl_*` geeft Nederlands), en `--lang en|nl` (alias `--taal`) kiest er een, ook bij de installatie in één regel (`sudo bash -s -- --lang nl`).
Instellingen zonder het bestand te bewerken: `--set LAI_PUBLIC_URL=https://...` (meermaals te gebruiken).

Beheerd door ClusterForge: zie [docs/clusterforge.nl.md](clusterforge.nl.md).

### Docker

```bash
docker run -d --name lokale-ai --network host --gpus all -v lokale-ai:/data \
  -e LAI_PROXY_ENABLED=1 ghcr.io/jbogaert-labs/lokale-ai:v<versie>
```

## Meetproxy

Zet `LAI_PROXY_ENABLED=1`. De proxy luistert op `LAI_PROXY_PORT` (standaard 11435) en stuurt alles
door naar Ollama. Laat een client naar die poort wijzen in plaats van 11434 en zijn requests worden
geteld met model en tokens. Benoem clients per IP onder Beheer > Plugins > Gebruik, of laat ze een
`X-Client-Name`-header meesturen. Zet clients één voor één over.

## Plugins

Ingebouwde plugins zet je aan en uit en stel je in onder Beheer > Plugins. Externe plugins (zip met
`manifest.json`, `plugin.py`, `ui.js`) kan je vanuit het dashboard installeren als
`LAI_ALLOW_EXTERNAL_PLUGINS=1`. Zie [docs/plugins.nl.md](plugins.nl.md).

## Ontwikkelen

```bash
python3 -m venv .venv && . .venv/bin/activate && pip install -e '.[dev]'
pytest && ruff check .
python -m tests.fake_ollama 11999 &      # nep-Ollama om lokaal te testen
LAI_DATA_DIR=./data LAI_OLLAMA_URL=http://127.0.0.1:11999 LAI_NVIDIA_SMI=tests/fixtures/nvidia-smi lokale-ai
```
