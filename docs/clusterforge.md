# ClusterForge package notes

What a ClusterForge role/package needs to deploy and update Lokale AI.

* **Artifact**: release asset `lokale-ai-bundle-<version>.tar.gz` + `.sha256` (offline, wheels for
  Python 3.11-3.13, x86_64 and aarch64). No internet needed on the target.
* **Install / update**: `deploy/install.sh --managed-by clusterforge [--port N]`. Idempotent; backs up
  the SQLite database (online backup) before every update, keeps 5 backups and 3 releases, and rolls
  back automatically when `/healthz` does not answer within 30 s.
* **Rollback**: `/opt/lokale-ai/current/deploy/install.sh --terug`.
* **Health**: `GET /healthz` returns `{"ok": true, "version": "x.y.z"}`.
* **Config**: `/etc/lokale-ai.env` (root:lokaleai 0640), kept across updates. `LAI_MANAGED_BY=clusterforge`
  blocks the self-update button and shows the ClusterForge steps instead.
* **Data**: `/var/lib/lokale-ai/lokaleai.db` (SQLite, WAL). Back up with `sqlite3 .backup` or by
  stopping the service.
* **Service**: `lokale-ai.service` (user `lokaleai`, group `systemd-journal` for the Ollama request log).
* **Ports**: web `LAI_PORT` (8095), optional metering proxy `LAI_PROXY_PORT` (11435).
* **Requirements**: python3 >= 3.11 with venv, curl, systemd; nvidia-smi for GPU data; Ollama local.
