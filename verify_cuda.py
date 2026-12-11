import torch
import laya

print("Laya:", laya.__version__)
print("PyTorch:", torch.__version__)
print("CUDA runtime:", torch.version.cuda)
print("CUDA available:", torch.cuda.is_available())

if not torch.cuda.is_available():
    raise SystemExit("CUDA недоступна")

print("GPU:", torch.cuda.get_device_name(0))
print("Compute capability:", torch.cuda.get_device_capability(0))
print("Архітектури PyTorch:", torch.cuda.get_arch_list())

x = torch.randn((2048, 2048), device="cuda")
y = x @ x
torch.cuda.synchronize()

print("GPU calculation: PASS")
print("Результат:", y[0, 0].item())
print("VRAM:", round(torch.cuda.get_device_properties(0).total_memory / 1024**3, 2), "GiB")
