# State-of-the-art OpenCode 2026 Environment
# Includes Go, Rust, Python (uv), Node (Bun), Buildah, and productivity tools
FROM ubuntu:24.04

# --- Build Arguments for Cache Invalidation & Versioning ---
ARG GO_VERSION=1.27.4
ARG OPENCODE_VERSION=2.4.4
ARG EZA_VERSION=v0.23.5
ARG BAT_VERSION=v0.27.0
ARG FZF_VERSION=0.75.0
ARG KUBECTL_VERSION=v1.31.0
ARG GH_VERSION=2.67.0
ARG HELM_VERSION=v3.17.1

# Avoid prompts
ENV DEBIAN_FRONTEND=noninteractive
# Setup locale & common ENVs
ENV LANG=en_US.UTF-8 \
    LANGUAGE=en_US:en \
    LC_ALL=en_US.UTF-8

# --- 1. System Dependencies (Heavy Layer) ---
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    wget \
    git \
    build-essential \
    ca-certificates \
    unzip \
    xz-utils \
    jq \
    pkg-config \
    libssl-dev \
    zsh \
    bash \
    procps \
    locales \
    uidmap \
    buildah \
    fuse-overlayfs \
    openssh-client \
    python3 \
    python3-pip \
    python3-venv \
    python-is-python3 \
    && locale-gen en_US.UTF-8 \
    && rm -rf /var/lib/apt/lists/*

# --- 1b. Node.js LTS (v22), npm, npx, Skills CLI & uv (System-wide) ---
RUN curl -fsSL https://deb.nodesource.com/setup_22.x | bash - && \
    apt-get install -y --no-install-recommends nodejs && \
    npm install -g npm@latest skills && \
    curl -LsSf https://astral.sh/uv/install.sh | env CARGO_DIST_FORCE_INSTALL_DIR=/usr/local/bin sh && \
    rm -rf /var/lib/apt/lists/*

# --- 2. Buildah Storage Config (Rootless) ---
RUN mkdir -p /etc/containers && \
    echo '[storage]\ndriver = "overlay"\nrunroot = "/run/user/1000"\ngraphroot = "/home/developer/.local/share/containers/storage"\n[storage.options.overlay]\nmount_program = "/usr/bin/fuse-overlayfs"' > /etc/containers/storage.conf

# --- 3. User & Permissions ---
# Remove default ubuntu user if present, then create developer
RUN if id -u 1000 >/dev/null 2>&1; then userdel -r $(id -un 1000); fi && \
    if getent group 1000 >/dev/null 2>&1; then groupdel $(getent group 1000 | cut -d: -f1); fi && \
    groupadd -g 1000 developer && \
    useradd -m -u 1000 -g developer -s /bin/bash developer && \
    echo "developer:10000:65536" > /etc/subuid && \
    echo "developer:10000:65536" > /etc/subgid

# OpenCode CLI v2 (standalone Linux x64 binary)
RUN curl -fsSL -o /tmp/opencode.tgz "https://registry.npmjs.org/@opencode/cli-linux-x64/-/cli-linux-x64-${OPENCODE_VERSION}.tgz" && \
    tar -xzf /tmp/opencode.tgz -C /tmp/ && \
    mv /tmp/package/bin/opencode /usr/local/bin/opencode && \
    chmod +x /usr/local/bin/opencode && \
    rm -rf /tmp/opencode.tgz /tmp/package

# VS Code (code-server)
RUN curl -fsSL https://code-server.dev/install.sh | sh -s -- --version 4.146.0

# --- 4. Amaraki Runtime CLIs (kubectl, gh, helm) ---
RUN ARCH=$(dpkg --print-architecture) && \
    curl -fsSL -o /usr/local/bin/kubectl "https://dl.k8s.io/release/${KUBECTL_VERSION}/bin/linux/${ARCH}/kubectl" && \
    chmod +x /usr/local/bin/kubectl && \
    curl -fsSL "https://github.com/cli/cli/releases/download/v${GH_VERSION}/gh_${GH_VERSION}_linux_${ARCH}.tar.gz" -o /tmp/gh.tar.gz && \
    tar -xzf /tmp/gh.tar.gz -C /tmp && \
    mv "/tmp/gh_${GH_VERSION}_linux_${ARCH}/bin/gh" /usr/local/bin/gh && \
    chmod +x /usr/local/bin/gh && \
    rm -rf /tmp/gh.tar.gz "/tmp/gh_${GH_VERSION}_linux_${ARCH}" && \
    curl -fsSL "https://get.helm.sh/helm-${HELM_VERSION}-linux-${ARCH}.tar.gz" -o /tmp/helm.tar.gz && \
    tar -xzf /tmp/helm.tar.gz -C /tmp && \
    mv "/tmp/linux-${ARCH}/helm" /usr/local/bin/helm && \
    chmod +x /usr/local/bin/helm && \
    rm -rf /tmp/helm.tar.gz "/tmp/linux-${ARCH}"

# --- 5. Switch to Developer User for Toolchains ---
USER developer
WORKDIR /home/developer
ENV HOME=/home/developer \
    PATH="/home/developer/.local/bin:/home/developer/bin:${PATH}"

# --- 6. Toolchains (Parallelifiable conceptually, but distinct layers) ---

# Rust
RUN curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --default-toolchain stable && \
    . "$HOME/.cargo/env" && \
    cargo install bacon && \
    cargo install cargo-nextest --locked
ENV PATH="/home/developer/.cargo/bin:${PATH}"

# Go
ENV GOROOT="/home/developer/go" \
    GOPATH="/home/developer/go-workspace"
ENV PATH="${GOROOT}/bin:${GOPATH}/bin:${PATH}"
RUN curl -fsSL "https://go.dev/dl/go${GO_VERSION}.linux-amd64.tar.gz" | tar -xz -C /tmp && \
    mkdir -p "$HOME/bin" && mv /tmp/go "$HOME/go" && \
    ln -s "$HOME/go/bin/go" "$HOME/bin/go" && \
    ln -s "$HOME/go/bin/gofmt" "$HOME/bin/gofmt" && \
    go install github.com/air-verse/air@latest && \
    go install github.com/go-delve/delve/cmd/dlv@latest && \
    rm -rf /tmp/go

# Python tooling & Node (Bun, pnpm)
ENV PATH="/home/developer/.bun/bin:${PATH}"
RUN uv tool install ruff && \
    curl -fsSL https://bun.sh/install | bash && \
    export SHELL=/bin/bash && curl -fsSL https://get.pnpm.io/install.sh | sh - && \
    ~/.bun/bin/bun add -g @biomejs/biome

# VS Code (code-server) config cache directories
RUN mkdir -p ~/.local/share/code-server ~/.config/code-server

# --- 7. Productivity CLI (Precompiled binaries when possible) ---
RUN mkdir -p /home/developer/bin && \
    curl -sS https://starship.rs/install.sh | sh -s -- -y -b /home/developer/bin && \
    curl -sS https://raw.githubusercontent.com/ajeetdsouza/zoxide/main/install.sh | sh && \
    curl -fsSL "https://github.com/eza-community/eza/releases/download/${EZA_VERSION}/eza_x86_64-unknown-linux-gnu.tar.gz" | tar -xz -C /home/developer/bin && \
    mv /home/developer/bin/eza /home/developer/bin/ls-eza && \
    curl -fsSL "https://github.com/sharkdp/bat/releases/download/${BAT_VERSION}/bat-${BAT_VERSION}-x86_64-unknown-linux-gnu.tar.gz" | tar -xz --strip-components=1 -C /home/developer/bin && \
    curl -fsSL "https://github.com/junegunn/fzf/releases/download/v${FZF_VERSION}/fzf-${FZF_VERSION}-linux_amd64.tar.gz" | tar -xz -C /home/developer/bin

# Shell setup
RUN echo 'eval "$(/home/developer/bin/starship init bash)"' >> ~/.bashrc && \
    echo 'eval "$(/home/developer/.local/bin/zoxide init bash)"' >> ~/.bashrc && \
    echo 'alias ls="ls-eza"' >> ~/.bashrc && \
    echo 'alias cat="bat"' >> ~/.bashrc

# Pre-install shared skills (targeting supported global agents only, avoiding PromptScript) and silence npm update notices
ENV NPM_CONFIG_UPDATE_NOTIFIER=false
RUN mkdir -p ~/.agents/skills ~/.config/opencode/skills && \
    skills add vercel-labs/skills@find-skills -y -g -a antigravity -a gemini-cli -a opencode && \
    skills add addyosmani/agent-skills -y -g -a antigravity -a gemini-cli -a opencode \
      -s frontend-ui-engineering \
      -s api-and-interface-design \
      -s test-driven-development \
      -s security-and-hardening \
      -s code-review-and-quality \
      -s planning-and-task-breakdown \
      -s spec-driven-development \
      -s observability-and-instrumentation \
      -s browser-testing-with-devtools \
      -s using-agent-skills \
      -s incremental-implementation && \
    skills add addyosmani/web-quality-skills@accessibility -y -g -a antigravity -a gemini-cli -a opencode && \
    skills add cloudflare/skills -y -g -a antigravity -a gemini-cli -a opencode \
      -s cloudflare \
      -s cloudflare-one

# Antigravity CLI (agy)
RUN curl -fsSL https://antigravity.google/cli/install.sh | bash && \
    test -x /home/developer/.local/bin/agy

# Verify all required CLIs and pre-installed skills are present in PATH
RUN for bin in opencode agy kubectl gh helm skills node npm uv git; do \
      command -v "$bin" >/dev/null 2>&1 || { echo "Missing required binary: $bin" >&2; exit 1; }; \
    done && \
    for skill in find-skills frontend-ui-engineering api-and-interface-design test-driven-development security-and-hardening code-review-and-quality planning-and-task-breakdown spec-driven-development observability-and-instrumentation browser-testing-with-devtools using-agent-skills incremental-implementation accessibility cloudflare cloudflare-one; do \
      test -d "$HOME/.agents/skills/$skill" && test -f "$HOME/.agents/skills/$skill/SKILL.md" || { echo "Missing required skill: $skill" >&2; exit 1; }; \
    done

# --- 8. Final Config ---
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
USER root
RUN chmod +x /usr/local/bin/entrypoint.sh
USER developer

EXPOSE 7681 8080
ENTRYPOINT ["entrypoint.sh"]
CMD ["opencode", "web", "--hostname", "0.0.0.0", "--port", "7681"]
