# syntax=docker/dockerfile:1
# ViserDex + GoalDex (ETH RSL) custom training image for Tencent Cloud TI-ONE (pro5k / N50p-72G Blackwell)
#
# Base: NVIDIA Isaac Lab 2.3.0 (Isaac Sim 5.1.0, Python 3.11)
# Verified ViserDex deps from https://github.com/leggedrobotics/ViserDex/blob/main/setup.py
#
# Build:
#   docker build --platform linux/amd64 --provenance=false -t viserdex-goaldex:v1 .

ARG BASE_IMAGE=nvcr.io/nvidia/isaac-lab:2.3.0
FROM ${BASE_IMAGE}

SHELL ["/bin/bash", "-o", "pipefail", "-c"]

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    ACCEPT_EULA=Y \
    PRIVACY_CONSENT=Y \
    OMNI_KIT_ACCEPT_EULA=YES \
    XDG_CACHE_HOME=/tmp/xdg_cache \
    WARP_CACHE_DIR=/tmp/warp_cache \
    OMNI_SERVER_CACHE_DIR=/tmp/omni_cache \
    TORCH_CUDA_ARCH_LIST="12.0"

# 1. TI-ONE required system tools + build/graphics diagnostics
#    (custom-training-image.md requires bash, coreutils, mount, util-linux, openssh-server, ca-certificates)
RUN apt-get update && apt-get install -y --no-install-recommends \
        bash \
        coreutils \
        mount \
        util-linux \
        openssh-server \
        ca-certificates \
        python3 \
        git \
        curl \
        build-essential \
        ninja-build \
        vulkan-tools \
    && mkdir -p /run/sshd \
    && rm -f /etc/ssh/ssh_host_* \
    && rm -rf /var/lib/apt/lists/*

# 2. Locate Isaac Lab's Python environment (supports standard /workspace/isaaclab layouts)
ENV ISAACLAB_DIR=/workspace/isaaclab
RUN set -eux; \
    PYBIN=""; \
    for cand in \
        /workspace/isaaclab/_isaac_sim/python.sh \
        /isaac-sim/python.sh \
        "$(command -v python3 || true)"; do \
        if [ -n "$cand" ] && [ -x "$cand" ]; then \
            PYBIN="$cand"; \
            break; \
        fi; \
    done; \
    echo "Using Python runner: $PYBIN"; \
    "$PYBIN" -m pip --version || true

# 3. Install ViserDex + GoalDex Python dependencies
#    Keep numpy==1.26.4 pinned to avoid NumPy 2.x ABI breakage with Isaac Sim 5.1 / Open3D.
#    gsplat==1.5.3 compiles CUDA kernels using TORCH_CUDA_ARCH_LIST="12.0" for Blackwell (RTX PRO 5000).
#    If your build machine has no GPU, TORCH_CUDA_ARCH_LIST ensures sm_120 kernels are built ahead of time.
RUN set -eux; \
    if [ -x /workspace/isaaclab/isaaclab.sh ]; then \
        PIP_RUN="/workspace/isaaclab/isaaclab.sh -p -m pip"; \
    elif [ -x /isaac-sim/python.sh ]; then \
        PIP_RUN="/isaac-sim/python.sh -m pip"; \
    else \
        PIP_RUN="python3 -m pip"; \
    fi; \
    $PIP_RUN install --no-cache-dir --upgrade pip setuptools wheel; \
    $PIP_RUN install --no-cache-dir \
        "numpy==1.26.4" \
        "psutil" \
        "trimesh" \
        "pandas" \
        "scikit-image" \
        "scikit-learn" \
        "open3d" \
        "plyfile" \
        "kornia" \
        "lightning-bolts" \
        "ninja" \
        "viser" \
        "einops" \
        "tensorboard" \
        "wandb" \
        "toml" \
        "opencv-python-headless"; \
    # Build gsplat against the container's PyTorch/CUDA (no build isolation so it sees torch)
    $PIP_RUN install --no-cache-dir --no-build-isolation "gsplat==1.5.3"; \
    # Verify numpy stayed pinned at 1.26.4
    if [ -x /workspace/isaaclab/isaaclab.sh ]; then \
        /workspace/isaaclab/isaaclab.sh -p -c "import numpy as np; assert np.__version__ == '1.26.4', np.__version__; print('numpy OK:', np.__version__)"; \
    else \
        python3 -c "import numpy as np; assert np.__version__ == '1.26.4', np.__version__; print('numpy OK:', np.__version__)"; \
    fi

# 4. Create mount/cache directories
RUN mkdir -p /workspace/code /opt/ml/output /tmp/xdg_cache /tmp/warp_cache /tmp/omni_cache

WORKDIR /workspace

# 5. Clear Isaac Sim's default ENTRYPOINT ['/isaac-sim/runheadless.sh'] so TI-ONE can execute arbitrary bash commands
ENTRYPOINT []
CMD ["/bin/bash"]
