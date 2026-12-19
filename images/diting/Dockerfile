# Multi-stage Dockerfile for Diting (https://github.com/yinnho/diting)
# HTTP / Firecrawl v1/v2 / CDP / WebMCP server on port 8089 (zero Chromium).
FROM rust:1-bookworm AS builder

ARG DITING_REF=main

WORKDIR /src

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        git \
        ca-certificates \
        cmake \
        clang \
        libclang-dev \
        pkg-config \
        libfontconfig1-dev \
    && rm -rf /var/lib/apt/lists/*

RUN git clone --depth 1 --branch "${DITING_REF}" https://github.com/yinnho/diting.git . \
    && CARGO_BUILD_JOBS=2 cargo build --release --locked -p diting-browser --features stealth,screenshot

FROM debian:bookworm-slim

LABEL org.opencontainers.image.title="Diting" \
      org.opencontainers.image.description="Single-binary Rust + V8 web & information engine (zero Chromium) serving Firecrawl v1/v2, HTTP, CDP & WebMCP on :8089." \
      org.opencontainers.image.source="https://github.com/yinnho/diting" \
      org.opencontainers.image.licenses="Apache-2.0"

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates libfontconfig1 libstdc++6 \
    && groupadd --gid 10001 diting \
    && useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin diting \
    && rm -rf /var/lib/apt/lists/*

COPY --from=builder /src/target/release/diting /usr/local/bin/diting

USER 10001:10001

ENV DITING_BIND=0.0.0.0:8089 \
    DITING_NO_PLUGINS=1 \
    DITING_STORE=0

EXPOSE 8089/tcp

ENTRYPOINT ["/usr/local/bin/diting"]
