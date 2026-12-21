"""1-GPU smoke test for the ViserDex / GoalDex custom image on TI-ONE (pro5k / N50p-72G)."""

import json
import os
import pathlib
import subprocess
import sys


def run_cmd(cmd: str, timeout: int = 30) -> dict:
    try:
        p = subprocess.run(cmd, shell=True, text=True, capture_output=True, timeout=timeout)
        return {"rc": p.returncode, "out": (p.stdout + p.stderr).strip()[:3000]}
    except Exception as e:
        return {"rc": -1, "out": str(e)}


def main() -> None:
    out_dir = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "checkpoints/1")
    out_dir.mkdir(parents=True, exist_ok=True)

    report = {
        "nvidia_smi": run_cmd(
            "nvidia-smi --query-gpu=name,driver_version,memory.total,compute_cap --format=csv,noheader"
        ),
        "nvidia_driver_caps": os.environ.get("NVIDIA_DRIVER_CAPABILITIES", ""),
        "vulkan_icd": run_cmd("ls -la /etc/vulkan/icd.d/ /usr/share/vulkan/icd.d/ 2>&1"),
        "vulkaninfo": run_cmd("vulkaninfo --summary 2>&1 | head -n 45"),
        "disk": run_cmd("df -h / /tmp /dev/shm"),
        "imports": {},
        "torch_cuda": {},
        "gsplat_test": {},
    }

    # 1. PyTorch + Blackwell sm_120 compute test
    try:
        import torch

        assert torch.cuda.is_available(), "CUDA unavailable"
        cap = torch.cuda.get_device_capability(0)
        x = torch.randn(256, 256, device="cuda")
        y = x @ x
        torch.cuda.synchronize()
        report["torch_cuda"] = {
            "ok": True,
            "torch": torch.__version__,
            "cuda": torch.version.cuda,
            "gpu_name": torch.cuda.get_device_name(0),
            "compute_cap": list(cap),
            "matmul_mean": float(y.mean().item()),
        }
    except Exception as e:
        report["torch_cuda"] = {"ok": False, "error": repr(e)}

    # 2. Core Python package imports
    for mod in (
        "numpy",
        "trimesh",
        "open3d",
        "plyfile",
        "kornia",
        "skimage",
        "sklearn",
        "cv2",
        "gsplat",
        "viser",
        "rsl_rl",
        "isaaclab",
    ):
        try:
            m = __import__(mod)
            report["imports"][mod] = {"ok": True, "version": getattr(m, "__version__", "unknown")}
        except Exception as e:
            report["imports"][mod] = {"ok": False, "error": repr(e)}

    # 3. Minimal gsplat CUDA rasterization test
    try:
        import torch
        from gsplat import rasterization

        device = torch.device("cuda:0")
        N = 16
        means = torch.zeros(N, 3, device=device)
        means[:, 2] = 2.0
        quats = torch.tensor([[1.0, 0.0, 0.0, 0.0]], device=device).repeat(N, 1)
        scales = torch.full((N, 3), 0.05, device=device)
        opacities = torch.full((N,), 0.8, device=device)
        colors = torch.rand(N, 3, device=device)
        viewmats = torch.eye(4, device=device).unsqueeze(0)
        Ks = torch.tensor([[[100.0, 0.0, 32.0], [0.0, 100.0, 32.0], [0.0, 0.0, 1.0]]], device=device)
        renders, alphas, _ = rasterization(
            means=means,
            quats=quats,
            scales=scales,
            opacities=opacities,
            colors=colors,
            viewmats=viewmats,
            Ks=Ks,
            width=64,
            height=64,
        )
        torch.cuda.synchronize()
        report["gsplat_test"] = {
            "ok": True,
            "render_shape": list(renders.shape),
            "alpha_mean": float(alphas.mean().item()),
        }
    except Exception as e:
        report["gsplat_test"] = {"ok": False, "error": repr(e)}

    # Save report & COMPLETE marker
    (out_dir / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / "COMPLETE").write_text("1\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
