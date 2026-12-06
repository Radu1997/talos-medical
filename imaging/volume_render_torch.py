"""CUDA volume raycaster (PyTorch) for the remote render daemon.

Same projection as volume_render.render_volume, implemented with torch tensors so
the daemon can run it on the GPU instance when CUDA is available.
"""
from __future__ import annotations

import numpy as np
import torch

CLASS_RGB = torch.tensor([
    [240, 226, 190], [205, 200, 195], [205, 180, 190], [230, 90, 60],
    [58, 42, 62], [90, 160, 210], [200, 60, 60],
], dtype=torch.float32) / 255.0
CLASS_SIGMA = torch.tensor([0.0015, 6.0, 5.0, 30.0, 22.0, 5.0, 10.0], dtype=torch.float32)
BACKGROUND = torch.tensor([0.04, 0.06, 0.08], dtype=torch.float32)


def _rotation(yaw, pitch, device, dtype):
    cy, sy = torch.cos(torch.tensor(yaw, device=device, dtype=dtype)), torch.sin(torch.tensor(yaw, device=device, dtype=dtype))
    cp, sp = torch.cos(torch.tensor(pitch, device=device, dtype=dtype)), torch.sin(torch.tensor(pitch, device=device, dtype=dtype))
    ry = torch.stack([torch.stack([cy, torch.zeros_like(cy), sy]),
                      torch.stack([torch.zeros_like(cy), torch.ones_like(cy), torch.zeros_like(cy)]),
                      torch.stack([-sy, torch.zeros_like(cy), cy])])
    rx = torch.stack([torch.stack([torch.ones_like(cp), torch.zeros_like(cp), torch.zeros_like(cp)]),
                      torch.stack([torch.zeros_like(cp), cp, -sp]),
                      torch.stack([torch.zeros_like(cp), sp, cp])])
    return ry @ rx


def render_volume_torch(classes, yaw=0.72, pitch=0.34, width=560, height=420, steps=44,
                        fov=1.05, zoom=1.0, hidden=None, device=None):
    device = device or ("cuda" if torch.cuda.is_available() else "cpu")
    dtype = torch.float32
    volume = torch.as_tensor(np.asarray(classes), device=device).long()
    size = int(volume.shape[0])
    rgb = CLASS_RGB.to(device)
    sigma_lut = CLASS_SIGMA.to(device).clone()
    for value in (hidden or ()):
        if 0 <= int(value) < sigma_lut.numel():
            sigma_lut[int(value)] = 0.0
    sigma_vol = sigma_lut[volume]
    gz, gy, gx = torch.gradient(sigma_vol)
    grad = torch.stack([gx, gy, gz], dim=-1)
    normal = -grad / (torch.linalg.norm(grad, dim=-1, keepdim=True) + 1e-6)

    rot = _rotation(yaw, pitch, device, dtype)
    eye = rot @ torch.tensor([0.0, 0.0, -2.4], device=device, dtype=dtype)
    yy, xx = torch.meshgrid(torch.arange(height, device=device, dtype=dtype),
                            torch.arange(width, device=device, dtype=dtype), indexing="ij")
    u = (xx - width * 0.5) / (height * 0.5) * fov / zoom
    v = -(yy - height * 0.5) / (height * 0.5) * fov / zoom
    rd = torch.stack([u, v, torch.full_like(u, 2.4)], dim=-1)
    rd = rd / torch.linalg.norm(rd, dim=-1, keepdim=True)
    rd = rd @ rot.T

    inv = 1.0 / rd
    t0 = (-1.0 - eye) * inv
    t1 = (1.0 - eye) * inv
    t_near = torch.clamp(torch.minimum(t0, t1).max(dim=-1).values, min=0.0)
    t_far = torch.maximum(t0, t1).min(dim=-1).values
    hit = (t_near < t_far).to(dtype)
    dt = (t_far - t_near) / steps
    dt_voxel = dt * (size * 0.5)

    acc = torch.zeros((height, width, 3), device=device, dtype=dtype)
    trans = torch.ones((height, width), device=device, dtype=dtype)
    light = torch.tensor([0.35, 0.62, 0.70], device=device, dtype=dtype)
    light = light / torch.linalg.norm(light)

    for index in range(steps):
        t = t_near + dt * (index + 0.5)
        uvw = torch.stack([eye[0] + rd[..., 0] * t, eye[1] + rd[..., 1] * t,
                           eye[2] + rd[..., 2] * t], dim=-1) * 0.5 + 0.5
        ix = (uvw[..., 0] * size).long().clamp(0, size - 1)
        iy = (uvw[..., 1] * size).long().clamp(0, size - 1)
        iz = (uvw[..., 2] * size).long().clamp(0, size - 1)
        cls = volume[iz, iy, ix]
        sig = sigma_lut[cls]
        col = rgb[cls]
        nrm = normal[iz, iy, ix]
        shine = torch.clamp((nrm * light).sum(dim=-1), 0.0, 1.0)
        shade = 0.55 + 0.55 * shine
        alpha = torch.clamp(1.0 - torch.exp(-sig * torch.clamp(dt_voxel, min=1e-4)), 0.0, 1.0) * hit
        acc = acc + (trans * alpha).unsqueeze(-1) * (col * shade.unsqueeze(-1))
        trans = trans * (1.0 - alpha)

    image = acc + trans.unsqueeze(-1) * BACKGROUND.to(device)
    image = torch.clamp(image, 0.0, 1.0)
    image = torch.clamp(image * 1.35, 0.0, 1.0) ** (1.0 / 1.25)
    return image.detach().cpu().numpy()
