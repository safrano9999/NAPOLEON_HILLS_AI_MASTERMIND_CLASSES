# Oracle deployment

The repository belongs at `/home/ubuntu/safrano9999/NAPOLEON_HILLS_AI_MASTERMIND_CLASSES`.
Run `python3 deploy/oracle/setup.py` as `ubuntu` to create missing runtime files,
persistent directories and a Quadlet symlink under `~/.config/containers/systemd`.
Existing `.env` and `config.conf` files are preserved. The Quadlet is rendered
from `deployment.json`; `container.conf` records its image/network/port settings.

Builds and container checks run only on GitHub Actions, using recipes from
`SCRIPTS/githubactions/NAPOLEON_HILLS_AI_MASTERMIND_CLASSES`. Pull the published image explicitly with
`podman pull ghcr.io/safrano9999/napoleon-hills-ai-mastermind-classes:latest` on Oracle, then run
`systemctl --user daemon-reload` and `systemctl --user start napoleon.service`.
The Quadlet uses `Pull=never` and does not publish a backend port on the host.

Connect the included Caddy block to the existing `litellm-free-caddy` container
on `litellm-free_default`. Publish only `127.0.0.1:6010:6010`
on Caddy. Register that frontend in Citadel with the existing email Access policy.
The intended hostname is `napoleon.f24-sales.com` and the Tailscale URL is
`https://litellm.tailbab54f.ts.net:6010`.

The generated Quadlet declares the LLM settings as `Environment=` entries from
`quadlet_env` in `deployment.json`: `http://litellm-free-litellm:4000/v1` on the
shared `litellm-free_default` network and the explicit model name `default`.
These entries take precedence over values in its `EnvironmentFile=` files. Configure
its real provider/model centrally in LiteLLM. Each application receives a separate
LiteLLM virtual key restricted to `default` in its private `.env`; upstream
provider keys and the gateway master key do not belong in application files.
An unconfigured `default` route is intentionally not replaced with another model.

NaturalGrounding's setup generates its Django secret and bootstrap admin password
only when `.env` is absent. Credentials stay in that private file on Oracle.

`NAPOLEON_OPENAI_V1_FORCE_MODEL=default` also overrides per-persona model
choices, so all Oracle personas use the centrally managed LiteLLM route.

Updating these deployment files and running `setup.py` only prepares the Quadlet.
It does not reload systemd, pull images or restart a running service. Activation
requires a separately requested reload/restart.
