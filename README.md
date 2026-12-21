# ViserDex + GoalDex 自定义镜像构建与上机验证

这套文件基于 [leggedrobotics/ViserDex](https://github.com/leggedrobotics/ViserDex) 的 `setup.py`（`Isaac Sim 5.1.0` + `gsplat==1.5.3` + `numpy==1.26.4`）和腾讯云 TI-ONE 自定义镜像规范准备，适配 `pro5k`（`RTX PRO 5000 72GB Blackwell`, `sm_120`, 驱动 `580.126.20`）。

## 文件清单
- [Dockerfile](Dockerfile)：基于 `nvcr.io/nvidia/isaac-lab:2.3.0`，补齐 TI-ONE 必备系统工具和 `ViserDex` 依赖，预置 `TORCH_CUDA_ARCH_LIST="12.0"` 编译 `gsplat==1.5.3`。
- [build-and-push.sh](build-and-push.sh)：`linux/amd64` 构建、工具自检并推送到仓库。
- [smoke_test.py](smoke_test.py)：1 卡冒烟测试源码（GPU `sm_120` 算子 + `gsplat` 光栅化 + `vulkaninfo` + 关键库版本检查）。
- [viserdex-smoke-1gpu.json](viserdex-smoke-1gpu.json)：直接可导入 `trainctl` 的 1 卡冒烟测试配置。

## 使用步骤

### 1. 构建并推送镜像（在有 Docker 的 Linux AMD64 机器上）
推荐推到 **腾讯云上海区个人版 CCR 私有仓库**（拉取稳、适合大体积仿真镜像）：

```bash
chmod +x build-and-push.sh
docker login ccr.ccs.tencentyun.com --username <你的用户名>
REGISTRY_IMAGE="ccr.ccs.tencentyun.com/<你的命名空间>/viserdex-goaldex:v1" ./build-and-push.sh
```

> 如果改用公开 GHCR，将 `REGISTRY_IMAGE` 换成 `ghcr.io/<github-user>/viserdex-goaldex:v1`，并把 `viserdex-smoke-1gpu.json` 里的 `image_type` 改成 `"CUSTOM"`、`image_url` 改成 `ghcr.nju.edu.cn/<github-user>/viserdex-goaldex:v1`（国内代理）。

### 2. 修改任务配置并上机冒烟测试
把 `viserdex-smoke-1gpu.json` 中的 `image_url` 替换为刚推好的镜像地址，放到跳板机工作目录后执行：

```text
trainctl shell
preview viserdex-smoke-1gpu.json
new-id
start <UUID> viserdex-smoke-1gpu.json
refresh <UUID>
download <UUID> --file report.json --output ./report.json
```

### 3. 验收标准
打开下载的 `report.json` 核对：
- `torch_cuda.ok == true`，`compute_cap == [12, 0]`
- `gsplat_test.ok == true`，`render_shape == [1, 64, 64, 3]`
- `vulkaninfo.rc == 0` 且识别到 `NVIDIA RTX PRO 5000`
- `imports` 中 `numpy == "1.26.4"`、`isaaclab`、`rsl_rl`、`gsplat` 等均为 `ok: true`

### 4. 正式跑 ViserDex / GoalDex 训练
冒烟测试通过后，把 `ViserDex` / `GoalDex` 仓库代码和物体 `.ply` 3DGS / USD 资产放到 COS 目录挂载（例如 `/workspace/code`），在启动命令里执行 `pip install --no-deps -e /workspace/code/ViserDex` 后直接跑 `rsl_rl/train.py --headless`。
