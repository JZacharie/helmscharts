# Multi-stage Dockerfile for Caramel (https://github.com/Zouhairmaj/Caramel)
# Lightweight Jellyfin-compatible media server written in Rust (port 8096).
FROM rust:1-trixie AS builder

ARG CARAMEL_REF=main

WORKDIR /src

RUN apt-get update \
    && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN git clone --depth 1 --branch "${CARAMEL_REF}" https://github.com/Zouhairmaj/Caramel.git . \
    && CARGO_BUILD_JOBS=2 cargo build --release --locked -p caramel-server --bin caramel

FROM debian:trixie-slim

LABEL org.opencontainers.image.title="Caramel" \
      org.opencontainers.image.description="Lightweight, open-source Jellyfin-compatible media server written in Rust." \
      org.opencontainers.image.source="https://github.com/Zouhairmaj/Caramel" \
      org.opencontainers.image.licenses="MIT"

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates \
        libva2 \
        libva-drm2 \
        intel-media-va-driver \
        i965-va-driver \
    && groupadd --gid 10001 caramel \
    && useradd --uid 10001 --gid 10001 --home-dir /config --create-home --shell /usr/sbin/nologin caramel \
    && rm -rf /var/lib/apt/lists/* /var/cache/apt/archives/* /var/log/apt /var/log/dpkg.log

COPY --from=builder /src/target/release/caramel /usr/local/bin/caramel

USER 10001:10001

ENV CARAMEL_DATA_DIR=/config \
    CARAMEL_LISTEN_ADDR=0.0.0.0:8096 \
    NVIDIA_DRIVER_CAPABILITIES=compute,video,utility \
    TMPDIR=/tmp

VOLUME ["/config"]
WORKDIR /config

EXPOSE 8096/tcp 7359/udp

ENTRYPOINT ["/usr/local/bin/caramel"]
