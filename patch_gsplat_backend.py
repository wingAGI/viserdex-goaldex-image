from pathlib import Path
import gsplat

p = Path(gsplat.__file__).parent / "cuda" / "_backend.py"
src = p.read_text(encoding="utf-8")
marker = "# [TI-ONE prebuilt gsplat_cuda]"
if marker not in src:
    header = (
        f"{marker}\n"
        "try:\n"
        "    import gsplat_cuda as _PREBUILT_GSPLAT_CUDA\n"
        "except Exception:\n"
        "    _PREBUILT_GSPLAT_CUDA = None\n"
    )
    footer = (
        f"\n{marker}\n"
        "if _C is None and _PREBUILT_GSPLAT_CUDA is not None:\n"
        "    _C = _PREBUILT_GSPLAT_CUDA\n"
    )
    p.write_text(header + src + footer, encoding="utf-8")
print("Patched:", p)
