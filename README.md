# soloist-docker

Dockerized Spotify Soloist for Servers (e.g. Raspberry Pi), with automatic binary updates every day

This application requires a [Spotify Soloist API-key](https://developer.spotify.com/personal/documentation/soloist/tutorials/getting-started).

## Quickstart

```sh
# Clone the repository
git clone https://github.com/emillantz/soloist-docker.git
cd soloist-docker

# Populate .env (Spotify API-key not included)
cat > .env <<EOF
PUID=$(id -u)
PGID=$(id -g)
XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR}

SOLOIST_API_KEY=<your key>
SOLOIST_DEVICE_NAME=Raspberry Pi Stereo
EOF

# Create directories
mkdir bin cache data

# Build the docker image
docker compose build

# Start the docker image
docker compose up -d
```
