# This Dockerfile builds a Kairos Hadron image from ghcr.io/kairos-io/hadron + kairos-init,
# compiles the NVIDIA open kernel modules and gpu_unlock against the exact Hadron kernel version,
# and packages them along with the NVIDIA userspace components, qemu-guest-agent, and a glibc shim.

ARG HADRON_VERSION=v0.10.0
ARG KAIROS_VERSION=v4.9.3
ARG K3S_VERSION=v1.37.4+k3s1
ARG VERSION=v0.10.0-standard-amd64-generic-v4.9.3-k3s-v1.37.4-k3s1-gpu-unlock
ARG JOBS=4
ARG NVIDIA_VERSION=580.178.04
ARG GPU_UNLOCK_VERSION=3.0.0-beta
ARG TARGETARCH=amd64
# KERNEL_ARCH uses Linux kernel naming (x86_64, arm64) rather than Docker's (amd64, arm64)
ARG KERNEL_ARCH=x86_64

# Stage 1: Build kernel modules
FROM ghcr.io/kairos-io/hadron-toolchain:${HADRON_VERSION} AS modules-builder
ARG JOBS
ARG TARGETARCH
ARG KERNEL_ARCH
WORKDIR /build
# kernel version is stored under /usr/share/kernel-misc/kernel-version file
# Pull kernel sources so we can build the modules
RUN kver=$(cat /usr/share/kernel-misc/kernel-version) && tar_ver=${kver%.0} && major=$(echo "$kver" | cut -d. -f1) && curl -fL "https://cdn.kernel.org/pub/linux/kernel/v$major.x/linux-$tar_ver.tar.xz" -o linux.tar.xz && tar -xf linux.tar.xz && rm linux.tar.xz && mv linux-${tar_ver} linux
WORKDIR /build/linux
RUN cp /usr/share/kernel-misc/kernel-config .config
# Disable module signing cleanly
RUN ./scripts/config --disable MODULE_SIG
RUN ./scripts/config --disable MODULE_SIG_ALL
RUN ARCH=${KERNEL_ARCH} make -s olddefconfig
RUN ARCH=${KERNEL_ARCH} make -s -j${JOBS} modules_prepare
RUN cp /usr/share/kernel-misc/Module.symvers .
ARG NVIDIA_VERSION
WORKDIR /build
RUN curl -L https://github.com/NVIDIA/open-gpu-kernel-modules/archive/refs/tags/${NVIDIA_VERSION}.tar.gz --output nvidia.tar.gz
RUN tar -xf nvidia.tar.gz && rm nvidia.tar.gz && mv open-gpu-kernel-modules-${NVIDIA_VERSION} nvidia-modules
WORKDIR /build/nvidia-modules
# Patch NVIDIA R580 open-gpu-kernel-modules for Linux 7.4+ MM/DRM API changes
COPY patch-nvidia-linux74.py /build/patch-nvidia-linux74.py
RUN python3 /build/patch-nvidia-linux74.py /build/nvidia-modules
ENV CFLAGS="-Os -pipe"
ENV LDFLAGS="--gc-sections --as-needed"
RUN ARCH=${KERNEL_ARCH} KERNEL_UNAME="$(cat /usr/share/kernel-misc/kernel-release)" SYSSRC=/build/linux SYSOUT=/build/linux make -s -j${JOBS} modules
RUN ARCH=${KERNEL_ARCH} KERNEL_UNAME="$(cat /usr/share/kernel-misc/kernel-release)" SYSSRC=/build/linux SYSOUT=/build/linux ZSTD_CLEVEL=19 INSTALL_MOD_PATH="/output" INSTALL_MOD_STRIP=1 DEPMOD=true make -s -j${JOBS} modules_install

# Build gpu_unlock kernel module
ARG GPU_UNLOCK_VERSION
WORKDIR /build
RUN curl -fL "https://github.com/Zagitta/gpu-unlock/archive/refs/tags/${GPU_UNLOCK_VERSION}.tar.gz" -o gpu-unlock.tar.gz || \
    curl -fL "https://github.com/Zagitta/gpu-unlock/archive/refs/heads/${GPU_UNLOCK_VERSION}.tar.gz" -o gpu-unlock.tar.gz || \
    curl -fL "https://github.com/Zagitta/gpu-unlock/archive/refs/heads/main.tar.gz" -o gpu-unlock.tar.gz
RUN tar -xf gpu-unlock.tar.gz && rm gpu-unlock.tar.gz && mv gpu-unlock-* gpu-unlock
WORKDIR /build/gpu-unlock/kernel/gpu_unlock
# Linux 7.4 no longer transitively includes <linux/umh.h> for call_usermodehelper / UMH_WAIT_PROC
RUN sed -i '1i #include <linux/umh.h>' overrides.c
RUN ARCH=${KERNEL_ARCH} KDIR=/build/linux make -s -j${JOBS}
RUN kver="$(cat /usr/share/kernel-misc/kernel-release)" && \
    mkdir -p /output/lib/modules/${kver}/kernel/drivers/video && \
    strip --strip-debug gpu_unlock.ko && \
    if command -v zstd >/dev/null; then \
        zstd -19 -T0 --rm gpu_unlock.ko -o /output/lib/modules/${kver}/kernel/drivers/video/gpu_unlock.ko.zst; \
    else \
        cp gpu_unlock.ko /output/lib/modules/${kver}/kernel/drivers/video/; \
    fi

# Stage 2: Extract NVIDIA userspace tools and glibc shim
# As the nvidia userspace components are linked against glibc, we also need to copy the glibc runtime libraries to ensure they can run properly in the musl-based Hadron image.
# We can do this by copying the necessary .so files from the builder stage, which is based on Ubuntu and has glibc, to a separate output directory.
# We can then add this directory to the Hadron image as well as the libc components.
# Then we create a libc wrapper that sets the library path to point to the glibc libraries we copied,
# and use the glibc dynamic linker to run the NVIDIA userspace binaries with the correct library path.
FROM ubuntu:24.04 AS nvidia-builder
ARG NVIDIA_VERSION
ARG OUTPUT=/output
ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && \
    apt-get install -y \
        ca-certificates \
        curl \
        xz-utils \
        libstdc++6 \
        libgcc-s1 \
        gnupg \
        make \
        python3 \
        zstd \
        nvtop \
        nvidia-modprobe \
        qemu-guest-agent && \
    curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey | gpg --dearmor -o /usr/share/keyrings/nvidia-container-toolkit-keyring.gpg && \
    curl -s -L https://nvidia.github.io/libnvidia-container/stable/deb/nvidia-container-toolkit.list | \
      sed 's#deb https://#deb [signed-by=/usr/share/keyrings/nvidia-container-toolkit-keyring.gpg] https://#g' | \
      tee /etc/apt/sources.list.d/nvidia-container-toolkit.list && \
    apt-get update && \
    apt-get install -y nvidia-container-toolkit && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /work

# Download NVIDIA redistributable driver archive
ARG TARGETARCH
RUN if [ "$TARGETARCH" = "amd64" ]; then \
    curl -L https://developer.download.nvidia.com/compute/nvidia-driver/redist/nvidia_driver/linux-x86_64/nvidia_driver-linux-x86_64-${NVIDIA_VERSION}-archive.tar.xz -o nvidia.tar.xz; \
    elif [ "$TARGETARCH" = "arm64" ]; then \
    curl -L https://developer.download.nvidia.com/compute/nvidia-driver/redist/nvidia_driver/linux-sbsa/nvidia_driver-linux-sbsa-${NVIDIA_VERSION}-archive.tar.xz -o nvidia.tar.xz; \
    else echo "Unsupported architecture: $TARGETARCH" && exit 1; \
    fi

RUN tar -xf nvidia.tar.xz --strip-components=1 && rm nvidia.tar.xz

# Prepare output layout
RUN mkdir -p ${OUTPUT}/usr/libc/lib \
             ${OUTPUT}/usr/bin \
             ${OUTPUT}/usr/lib/firmware/nvidia/${NVIDIA_VERSION} \
             ${OUTPUT}/etc/modprobe.d/

# ---- Copy NVIDIA compute userspace ----
RUN set -eux; \
  for f in \
    libcuda.so* \
    libnvidia-ml.so* \
    libnvidia-ptxjitcompiler.so* \
    libnvidia-nvvm.so* \
    libnvidia-nvvm70.so* \
    libnvidia-gpucomp.so* \
    libnvidia-rtcore.so* \
    libnvoptix.so* \
    libcudadebugger.so* \
    libnvcuvid.so* \
    libnvidia-opencl.so* \
    libOpenCL.so* \
    libnvidia-sandboxutils.so* \
    libnvidia-tls.so* \
    libnvidia-api.so* \
    libnvidia-allocator.so* \
  ; do \
    cp -L lib/$f ${OUTPUT}/usr/libc/lib/ 2>/dev/null || true; \
  done

# Create symlinks for .so.1 versions
RUN cd ${OUTPUT}/usr/libc/lib && \
  for real in lib*.so.*.*; do \
    base=$(echo "$real" | sed -E 's/\.so\..*/.so.1/'); \
    ln -sf "$real" "$base"; \
  done

# Tools
RUN cp -a sbin/nvidia-smi ${OUTPUT}/usr/bin/
RUN cp -a sbin/nvidia-cuda-mps-server ${OUTPUT}/usr/bin/
RUN cp -a sbin/nvidia-cuda-mps-control ${OUTPUT}/usr/bin/

# NVIDIA Container Toolkit
RUN cp -a /usr/bin/nvidia-container-toolkit ${OUTPUT}/usr/bin/ && \
    cp -a /usr/bin/nvidia-container-runtime ${OUTPUT}/usr/bin/ && \
    cp -a /usr/bin/nvidia-container-cli ${OUTPUT}/usr/bin/ && \
    cp -a /usr/bin/nvidia-ctk ${OUTPUT}/usr/bin/

# nvtop
RUN cp -a /usr/bin/nvtop ${OUTPUT}/usr/bin/

# QEMU Guest Agent (Proxmox VE integration)
# Placed in /usr/bin/qemu-ga; on Hadron v0.6.3+ where /usr/sbin is a real directory,
# /usr/sbin/qemu-ga -> ../bin/qemu-ga is created in the final hadron-extension stage so
# qemu-guest-agent.service (ExecStart=/usr/sbin/qemu-ga) can launch it.
# Service unit, udev rule, and multi-user target symlink enable automatic start when virtio-serial is detected.
RUN cp -a /usr/sbin/qemu-ga ${OUTPUT}/usr/bin/qemu-ga && \
    mkdir -p ${OUTPUT}/usr/lib/systemd/system \
             ${OUTPUT}/etc/systemd/system/multi-user.target.wants \
             ${OUTPUT}/etc/udev/rules.d && \
    cp -a /usr/lib/systemd/system/qemu-guest-agent.service ${OUTPUT}/usr/lib/systemd/system/ && \
    cp -a /usr/lib/udev/rules.d/60-qemu-guest-agent.rules ${OUTPUT}/etc/udev/rules.d/ && \
    ln -sf /usr/lib/systemd/system/qemu-guest-agent.service ${OUTPUT}/etc/systemd/system/multi-user.target.wants/qemu-guest-agent.service && \
    if [ -d /etc/qemu ]; then \
      mkdir -p ${OUTPUT}/etc/qemu && cp -a /etc/qemu/* ${OUTPUT}/etc/qemu/ 2>/dev/null || true; \
    fi

# NVIDIA Container Toolkit Configuration
RUN if [ -d /etc/nvidia-container-runtime ]; then \
      mkdir -p ${OUTPUT}/etc/nvidia-container-runtime && \
      cp -a /etc/nvidia-container-runtime/* ${OUTPUT}/etc/nvidia-container-runtime/; \
    fi

# nvidia-modprobe: creates /dev/nvidia* device nodes when the kernel module loads.
# Without it the modules load at boot but udev never creates the device files,
# so nvidia-smi fails with "couldn't communicate with the NVIDIA driver".
# nvidia-modprobe is version-independent (reads major numbers from /proc/devices),
# so the apt package version does not need to match the driver version.
RUN cp -a /usr/bin/nvidia-modprobe ${OUTPUT}/usr/bin/nvidia-modprobe

# udev rules: create /dev/nvidia0 when nvidia module loads, /dev/nvidia-uvm when nvidia_uvm loads.
# -c 0 creates the GPU character device; -u (without -c) creates the UVM device.
# Do NOT combine -c 0 -u in one call — -u means "UVM mode instead of GPU mode",
# which suppresses /dev/nvidia0 creation and leaves the GPU inaccessible.
RUN mkdir -p ${OUTPUT}/etc/udev/rules.d && \
    printf 'SUBSYSTEM=="module", ACTION=="add", KERNEL=="nvidia", RUN+="/usr/bin/nvidia-modprobe -c 0"\nSUBSYSTEM=="module", ACTION=="add", KERNEL=="nvidia_uvm", RUN+="/usr/bin/nvidia-modprobe -u"\n' \
    > ${OUTPUT}/etc/udev/rules.d/71-nvidia.rules

# ---- Copy glibc runtime ----
# DIR_ARCH: multiarch directory name (x86_64, aarch64)
# FILE_ARCH: ld-linux filename suffix (x86-64, aarch64)
RUN set -eux; \
    if [ "$TARGETARCH" = "amd64" ]; then \
        DIR_ARCH="x86_64"; FILE_ARCH="x86-64"; \
    elif [ "$TARGETARCH" = "arm64" ]; then \
        DIR_ARCH="aarch64"; FILE_ARCH="aarch64"; \
    else echo "Unsupported architecture: $TARGETARCH" && exit 1; \
    fi; \
    GLIBC=/lib/${DIR_ARCH}-linux-gnu; \
    cp -L $GLIBC/ld-linux-${FILE_ARCH}.so* ${OUTPUT}/usr/lib/; \
    cp -L $GLIBC/libc.so.6 ${OUTPUT}/usr/libc/lib/; \
    cp -L $GLIBC/libpthread.so.0 ${OUTPUT}/usr/libc/lib/; \
    cp -L $GLIBC/libm.so.6 ${OUTPUT}/usr/libc/lib/; \
    cp -L $GLIBC/libdl.so.2 ${OUTPUT}/usr/libc/lib/; \
    cp -L $GLIBC/librt.so.1 ${OUTPUT}/usr/libc/lib/; \
    cp -L $GLIBC/libresolv.so.2 ${OUTPUT}/usr/libc/lib/; \
    cp -L $GLIBC/libstdc++.so.6 ${OUTPUT}/usr/libc/lib/; \
    cp -L $GLIBC/libgcc_s.so.1 ${OUTPUT}/usr/libc/lib/; \
    cp -L $GLIBC/libnsl.so.1 ${OUTPUT}/usr/libc/lib/; \
    cp -L $GLIBC/libcrypt.so.1 ${OUTPUT}/usr/libc/lib/; \
    # Copy libnvidia-container libraries explicitly \
    cp -P /usr/lib/${DIR_ARCH}-linux-gnu/libnvidia-container*.so* ${OUTPUT}/usr/libc/lib/ || true; \
    # Resolve all dynamic dependencies for our binaries and copy them \
    for bin in nvidia-smi nvidia-modprobe nvidia-container-toolkit nvidia-container-runtime nvidia-container-cli nvidia-ctk nvtop qemu-ga; do \
      binary_path=$(which $bin || echo "${OUTPUT}/usr/bin/$bin"); \
      if [ -f "$binary_path" ]; then \
        ldd "$binary_path" | grep "=>" | awk '{print $3}' | while read lib; do \
          if [ -f "$lib" ]; then \
            libdir=$(dirname "$lib"); \
            libname=$(basename "$lib" | cut -d. -f1-2); \
            cp -P "$libdir"/"$libname"* ${OUTPUT}/usr/libc/lib/ 2>/dev/null || true; \
          fi; \
        done; \
      fi; \
    done

# Copy a ld.so.conf that only glibc reads to know where its libs are so it can find them when running the NVIDIA userspace binaries.
# This way we have a transparent layer of glibc runtime libraries that only the glibc-linked binaries use,
# and we can keep the rest of the Hadron image musl-based and lightweight, while still being able to run the NVIDIA userspace components properly.
# we create the conf file and with that create the cache with ldconfig which is what libc reads.
RUN echo "/usr/libc/lib" > ${OUTPUT}/etc/ld.so.conf
RUN ldconfig -r ${OUTPUT} -f /etc/ld.so.conf

# Copy the firmware, this needs the version as each version stores it in a separated folder
RUN cp -a firmware/* ${OUTPUT}/usr/lib/firmware/nvidia/${NVIDIA_VERSION}/

# ---- Build gpu-unlock firmware & modprobe config ----
WORKDIR /work/gpu-unlock
ARG GPU_UNLOCK_VERSION
RUN curl -fL "https://github.com/Zagitta/gpu-unlock/archive/refs/tags/${GPU_UNLOCK_VERSION}.tar.gz" -o gpu-unlock.tar.gz || \
    curl -fL "https://github.com/Zagitta/gpu-unlock/archive/refs/heads/main.tar.gz" -o gpu-unlock.tar.gz && \
    tar -xf gpu-unlock.tar.gz --strip-components=1 && rm gpu-unlock.tar.gz && \
    make ASSETS="/work/gpu-unlock/assets" INPUTS="/work/gpu-unlock/inputs" assets && \
    mkdir -p ${OUTPUT}/usr/lib/firmware/gpu-unlock/610.43.03 && \
    cp /work/gpu-unlock/assets/*.bin ${OUTPUT}/usr/lib/firmware/gpu-unlock/610.43.03/ && \
    mkdir -p ${OUTPUT}/etc/modprobe.d && \
    echo "options gpu_unlock targets=all" > ${OUTPUT}/etc/modprobe.d/gpu-unlock.conf

# blacklist nouveau driver by adding a conf file to modprobe.d,
# this way the modules will autoload and not collide with nouveau
RUN echo "blacklist nouveau" > ${OUTPUT}/etc/modprobe.d/blacklist-nouveau.conf

# The NVIDIA container runtime hook mounts the host's /sbin/ldconfig into GPU
# containers so they can rebuild their ld.so cache. Hadron (musl) ships no ldconfig;
# without it the hook fails with "stat /sbin/ldconfig: no such file or directory"
# and GPU pods cannot start.
#
# On Hadron the layout is: /sbin -> usr/sbin, and /usr/sbin may be either a real
# directory or a symlink to bin depending on the Hadron version.
#
# CRITICAL: do NOT create ${OUTPUT}/usr/sbin/ in this stage. Because we COPY this
# stage with `--link`, BuildKit overlays the directory entry — and if the base
# image has /usr/sbin as a symlink, a real directory in our layer would replace
# it with an (almost empty) real directory, hiding every binary normally
# reachable via /usr/sbin (modprobe, init, systemctl, iptables, ...). That in
# turn breaks the kernel's request_module() auto-loading (kernel reads
# /proc/sys/kernel/modprobe = /usr/sbin/modprobe), so Cilium fails with
# "operation not supported" when creating veth/vxlan devices.
#
# Place the binary at /usr/bin/ldconfig (base /usr/bin is always a real
# directory and a normal merge), and create /usr/sbin/ldconfig -> ../bin/ldconfig
# in the final hadron-extension stage when /usr/sbin is a real directory.
# On Ubuntu 24.04 /sbin/ldconfig is a 387-byte wrapper script that delegates to
# /sbin/ldconfig.real — copy the real glibc binary directly, not the wrapper.
RUN cp -a /sbin/ldconfig.real ${OUTPUT}/usr/bin/ldconfig

# Stage 3: Build Kairos Hadron base image using kairos-init
FROM quay.io/kairos/kairos-init:${KAIROS_VERSION} AS kairos-init

FROM ghcr.io/kairos-io/hadron:${HADRON_VERSION} AS hadron-base
ARG KAIROS_VERSION
ARG K3S_VERSION
RUN --mount=type=bind,from=kairos-init,src=/kairos-init,dst=/kairos-init \
    /kairos-init -l debug -s install -m generic -t false -p k3s --provider-k3s-version "${K3S_VERSION}" --version "${KAIROS_VERSION}" && \
    /kairos-init -l debug -s init -m generic -t false -p k3s --provider-k3s-version "${K3S_VERSION}" --version "${KAIROS_VERSION}"

# Lightweight CPU-only Hadron stage (~500MB, no NVIDIA userspace layer) for non-GPU nodes with small COS_STATE partitions (2.4G)
FROM nvidia-builder AS cpu-tools-builder
RUN cp -a /output /output-cpu && \
    rm -rf \
      /output-cpu/usr/libc/lib/libcuda* \
      /output-cpu/usr/libc/lib/libnvidia* \
      /output-cpu/usr/libc/lib/libnvoptix* \
      /output-cpu/usr/libc/lib/libnvcuvid* \
      /output-cpu/usr/libc/lib/libOpenCL* \
      /output-cpu/usr/lib/firmware/nvidia \
      /output-cpu/usr/lib/firmware/gpu-unlock \
      /output-cpu/usr/bin/nvidia-* \
      /output-cpu/usr/bin/nvtop \
      /output-cpu/etc/udev/rules.d/71-nvidia.rules \
      /output-cpu/etc/modprobe.d/gpu-unlock.conf \
      /output-cpu/etc/modprobe.d/blacklist-nouveau.conf \
      /output-cpu/etc/nvidia-container-runtime && \
    ldconfig -r /output-cpu -f /etc/ld.so.conf

FROM hadron-base AS hadron-cpu
COPY --link --from=cpu-tools-builder /output-cpu/ /
RUN if [ -d /usr/sbin ] && [ ! -L /usr/sbin ]; then \
      ln -sf ../bin/ldconfig /usr/sbin/ldconfig; \
      ln -sf ../bin/qemu-ga /usr/sbin/qemu-ga; \
    fi && \
    if [ -L /boot/vmlinuz ]; then \
      target=$(readlink /boot/vmlinuz); \
      cd /boot && ln -sf $(basename "$target") vmlinuz; \
    fi

# Final Stage: Merge onto Kairos Hadron base image
FROM hadron-base AS hadron-extension
COPY --link --from=modules-builder /output/ /usr/
COPY --link --from=nvidia-builder /output/ /
# Expose /sbin/ldconfig -> /usr/bin/ldconfig and /usr/sbin/qemu-ga -> /usr/bin/qemu-ga
# when /usr/sbin is a real directory (on Hadron v0.6.3+, /sbin -> usr/sbin and /usr/sbin is not a symlink to bin).
RUN if [ -d /usr/sbin ] && [ ! -L /usr/sbin ]; then \
      ln -sf ../bin/ldconfig /usr/sbin/ldconfig; \
      ln -sf ../bin/qemu-ga /usr/sbin/qemu-ga; \
    fi
# Ensure /boot/vmlinuz is a relative symlink to avoid GRUB loopback resolution failure
RUN if [ -L /boot/vmlinuz ]; then \
      target=$(readlink /boot/vmlinuz); \
      cd /boot && ln -sf $(basename "$target") vmlinuz; \
    fi
# Load gpu_unlock at boot
RUN mkdir -p /etc/modules-load.d && \
    echo "gpu_unlock" > /etc/modules-load.d/gpu-unlock.conf
# Regenerate modules.dep with the full module tree (base kernel + nvidia + gpu_unlock).
# The modules-builder depmod only saw nvidia modules, overwriting the base image's modules.dep.
RUN depmod -a $(ls /usr/lib/modules/ | head -1)
# Inject gpu_unlock.targets=all into default cos bootargs
RUN if [ -f /etc/cos/bootargs.cfg ]; then \
      sed -i 's/baseExtraArgs=""/baseExtraArgs="gpu_unlock.targets=all"/g' /etc/cos/bootargs.cfg; \
    fi
