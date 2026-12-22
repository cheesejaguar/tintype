# Tintype photo API

Use Tintype as a local HTTP service for another application. The container
loads both photo models into memory and accepts multipart uploads on port
8080. The client supplies the file, so Tintype needs no access to your
photo library. The [bundled weights](../../models/LICENSE.md) are licensed
for noncommercial use under CC BY-NC-SA 4.0.

| Get started | Choose this for |
| --- | --- |
| [Docker](../../README.md#run-a-local-photo-api) | One disposable service and a first request |
| [Docker Compose](#docker-compose) | An application stack or persistent server |
| [Unraid](#unraid) | A private API managed from the Docker tab |
| [Other images](../../docs/DISTRIBUTION.md#published-images) | Video detection or your own licensed weights |

The examples pin `ghcr.io/cheesejaguar/tintype-bundled:v0.6.0-photo.1`.
The suffix identifies the container release. The photo weights match
v0.6.0. Keep the default command, which runs `serve --photos-only`.

## Docker Compose

Save [compose.yaml](compose.yaml) in its own directory and run these
commands there. Use Docker Compose v2 with Linux containers. Create the
token in a private directory outside the project. Save the path for
future starts and upgrades.

```sh
token_dir=$(mktemp -d "$HOME/.tintype.XXXXXXXX") &&
  export TINTYPE_TOKEN_PATH="$token_dir/token" &&
  (umask 077 && openssl rand -hex 32 > "$TINTYPE_TOKEN_PATH" && chmod 0444 "$TINTYPE_TOKEN_PATH")
printf 'Keep this path: %s\n' "$TINTYPE_TOKEN_PATH"
docker compose up -d --wait
curl -fsS --retry 15 --retry-connrefused --retry-delay 1 http://127.0.0.1:8080/health
```

The owner-only parent directory protects the file on the host. Docker
[mounts the individual secret](https://docs.docker.com/compose/how-tos/use-secrets/)
inside the container, where UID 65532 must be able to read it. Keep the
parent at mode 0700. On a shared server you can instead use a dedicated
file owned by UID 65532 with mode 0400. Only mount the token into authorized
clients. The Compose variable `TINTYPE_TOKEN_PATH` holds the host path.
The server reads `TINTYPE_API_TOKEN_FILE` inside the container.

For a client in the same Compose project, use `http://tintype:8080` on
the project network. Grant the client the same secret under `secrets`.
If every client runs on that network, remove the service's `ports`
section to avoid exposing a host port. Run `docker compose down` to
stop the service. Keep the token file for the next start, or replace it
and recreate both services to rotate credentials.

## Unraid

The [Unraid template](unraid.xml) runs a private API. Use the Docker tab
to manage the service and an HTTP client to check images.

1. In the Unraid terminal, create a dedicated secrets directory on a
   private share. The example uses the default appdata location. Keep
   share exports and backups restricted. If the directory already exists,
   check its contents before proceeding. The commands create a new
   directory and leave an existing one untouched.

   ```sh
   export TINTYPE_TOKEN_PATH=/mnt/user/appdata/tintype-photo/secrets/token
   (
     set -eu
     umask 077
     mkdir -p /mnt/user/appdata/tintype-photo
     mkdir /mnt/user/appdata/tintype-photo/secrets
     openssl rand -hex 32 > "$TINTYPE_TOKEN_PATH"
     chmod 0400 "$TINTYPE_TOKEN_PATH"
     chown 65532:65532 "$TINTYPE_TOKEN_PATH" /mnt/user/appdata/tintype-photo/secrets
   )
   ```

2. Save the raw XML as
   `/boot/config/plugins/dockerMan/templates-user/my-tintype-photo.xml`
   on the Unraid host. Preserve any existing template. The XML contains
   only the secret path. Keep the token itself off the boot device.
3. In **Docker → Add Container**, select the **tintype-photo** user template.
   Check the read-only **Token directory** mapping. Use **Bridge** with
   **Privileged** off. The advanced parameters publish only
   `127.0.0.1:8080`. Leave the regular port list empty. If the host port
   is taken, change the first 8080 in the publish option and the host URLs.
4. Apply the template and run `curl -fsS http://127.0.0.1:8080/health`
   from the Unraid terminal. Enable **Autostart** after the first successful
   check. See [Unraid's template directory](https://docs.unraid.net/unraid-os/using-unraid-to/run-docker-containers/community-applications/)
   and [network settings](https://docs.unraid.net/unraid-os/using-unraid-to/run-docker-containers/managing-and-customizing-containers/).

To serve another container on the same host, create a dedicated
user-defined Docker bridge and select it for both services. Remove the
`--publish` option if host clients do not need access. Call
`http://tintype-photo:8080` from the other container. Its own
`127.0.0.1` points back to itself. Keep the bearer token requirement.

## Check a photo

Once `GET /health` reports `"status":"ok"`, replace `photo.jpg` with an
image on the client. This example reads the secret through the shell
and passes the header to curl on standard input. The API echoes the
supplied filename, so the example uses a generic one.

```sh
printf 'Authorization: Bearer %s\n' "$(cat "$TINTYPE_TOKEN_PATH")" | \
  curl -q --noproxy '*' --fail-with-body --max-time 120 -H @- \
    -F 'file=@photo.jpg;filename=photo.jpg' http://127.0.0.1:8080/v1/detect
```

For a Node.js 22 application, use the built-in HTTP client. This
example expects the token file path in the client environment.

```js
import { readFile } from 'node:fs/promises';

export async function checkPhoto(bytes) {
  const token = (await readFile(process.env.TINTYPE_TOKEN_PATH, 'utf8')).trim();
  const body = new FormData();
  body.append('file', new Blob([bytes]), 'photo.jpg');
  const response = await fetch('http://127.0.0.1:8080/v1/detect', {
    method: 'POST',
    headers: { Authorization: 'Bearer ' + token },
    body,
    redirect: 'error',
    signal: AbortSignal.timeout(120_000),
  });
  if (!response.ok) throw new Error('Tintype HTTP ' + response.status);
  const { score, verdict } = await response.json();
  if (!Number.isFinite(score) || score < 0 || score > 1 ||
      verdict !== (score > 0.5 ? 'ai-generated' : 'likely-real')) {
    throw new Error('Invalid Tintype result');
  }
  return { score, verdict };
}
```

The score is a model signal. A low score cannot establish authenticity.
For multiple files, repeat the `file` field at `POST /v1/batch` and
check each result for errors. See the [HTTP API](../../docs/API.md)
for thresholds, response fields, limits and examples.

## Operations

- **Sizing.** Start with two CPUs, two inference threads and 1 GiB of
  memory. Check peak memory under your own mix of large images and batches.
  Keep the filesystem read-only and all Linux capabilities dropped.
- **Health.** The runtime image has no shell. From the host, run
  `docker compose exec tintype /tintype-photo healthcheck` or, on Unraid,
  `docker exec tintype-photo /tintype-photo healthcheck`. The built-in
  probe uses port 8080 inside the container and exits zero when ready.
- **Authentication.** Set one of `TINTYPE_API_TOKEN_FILE` or
  `TINTYPE_API_TOKEN`. The latter is convenient for a disposable test but
  visible to Docker administrators. Never embed a bearer token in browser
  JavaScript, a template or an image. Avoid `--demo` for private services.
- **Network.** Use a current Docker Engine. [Versions before 28](https://docs.docker.com/engine/network/port-publishing/#publishing-ports)
  have a same-network caveat for localhost publishing. For remote clients,
  use a private network and a TLS proxy with request and rate limits.
  Keep request bodies and authorization headers out of proxy logs.
- **Failures.** For 401, check the token and file permissions. For 413,
  check the body limit. Treat 422 as unscored. On 503, honor
  `Retry-After` and bound retries. A lost connection can follow a
  completed check.
- **Upgrades.** Record the running image digest before changing the
  template or Compose tag. Recreate the container, check readiness, and
  compare known test files before switching clients. Restore the previous
  digest if checks fail.
