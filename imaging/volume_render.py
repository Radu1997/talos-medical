"""Server-side volume raycaster for the segmented tissue volume.

Produces a dense, alpha-composited, gradient-shaded 3D projection of the
voxel-wise tissue segmentation — the COMSOL-style volume render — as a PNG.

The renderer is dependency-light (numpy + Pillow).  Each voxel carries a tissue
class; classes map to a colour and an extinction coefficient so opaque tissue
(tumour, vessel) reads solid while fat reads as a translucent haze.
"""
import io

import numpy as np
from PIL import Image, ImageDraw

# class id -> (r, g, b) 0..1, matching breast_tissue_properties.TISSUE_ORDER
CLASS_RGB = np.array([
    [240, 226, 190],   # 0 adipose
    [205, 200, 195],   # 1 fibrous
    [205, 180, 190],   # 2 glandular
    [230, 90, 60],     # 3 tumour
    [58, 42, 62],      # 4 necrotic
    [90, 160, 210],    # 5 immune
    [200, 60, 60],     # 6 vessel
], dtype=np.float32) / 255.0

# class id -> extinction coefficient (opaque tissue high, fat low)
CLASS_SIGMA = np.array([0.0015, 6.0, 5.0, 30.0, 22.0, 5.0, 10.0], dtype=np.float32)

BACKGROUND = np.array([0.04, 0.06, 0.08], dtype=np.float32)


def _rotation(yaw, pitch):
    cy, sy = np.cos(yaw), np.sin(yaw)
    cp, sp = np.cos(pitch), np.sin(pitch)
    ry = np.array([[cy, 0.0, sy], [0.0, 1.0, 0.0], [-sy, 0.0, cy]], dtype=np.float32)
    rx = np.array([[1.0, 0.0, 0.0], [0.0, cp, -sp], [0.0, sp, cp]], dtype=np.float32)
    return ry @ rx


def _sample(volume, ix, iy, iz):
    size = volume.shape[0]
    ix = np.clip(ix, 0, size - 1)
    iy = np.clip(iy, 0, size - 1)
    iz = np.clip(iz, 0, size - 1)
    return volume[iz, iy, ix]


def render_volume(classes, yaw=0.72, pitch=0.34, width=560, height=420, steps=88,
                  fov=1.05, zoom=1.0, hidden=None):
    """Raycast the class volume and return an (H, W, 3) float image in 0..1."""
    classes = np.asarray(classes)
    size = classes.shape[0]

    sig_lut = CLASS_SIGMA.copy()
    for h in (hidden or ()):
        if 0 <= int(h) < len(sig_lut):
            sig_lut[int(h)] = 0.0
    sigma_vol = sig_lut[classes]
    gz, gy, gx = np.gradient(sigma_vol)
    grad = np.stack([gx, gy, gz], axis=-1)
    grad_norm = np.linalg.norm(grad, axis=-1, keepdims=True) + 1e-6
    normal = -grad / grad_norm

    rot = _rotation(yaw, pitch)
    eye = rot @ np.array([0.0, 0.0, -2.4], dtype=np.float32)

    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    u = (xx - width * 0.5) / (height * 0.5) * fov / zoom
    v = -(yy - height * 0.5) / (height * 0.5) * fov / zoom
    rd = np.stack([u, v, np.full_like(u, 2.4)], axis=-1)
    rd /= np.linalg.norm(rd, axis=-1, keepdims=True)
    rd = rd @ rot.T

    inv = 1.0 / rd
    t0 = (-1.0 - eye) * inv
    t1 = (1.0 - eye) * inv
    t_near = np.maximum(np.max(np.minimum(t0, t1), axis=-1), 0.0)
    t_far = np.min(np.maximum(t0, t1), axis=-1)
    hit = (t_near < t_far).astype(np.float32)

    dt = (t_far - t_near) / steps
    # extinction is per voxel: dt is in world units, voxel size is 2/size
    dt_voxel = dt * (size * 0.5)

    acc = np.zeros((height, width, 3), dtype=np.float32)
    trans = np.ones((height, width), dtype=np.float32)
    light = np.array([0.35, 0.62, 0.70], dtype=np.float32)
    light /= np.linalg.norm(light)

    for i in range(steps):
        t = t_near + dt * (i + 0.5)
        px = eye[0] + rd[..., 0] * t
        py = eye[1] + rd[..., 1] * t
        pz = eye[2] + rd[..., 2] * t
        uvw = np.stack([px, py, pz], axis=-1) * 0.5 + 0.5
        ix = (uvw[..., 0] * size).astype(np.int32)
        iy = (uvw[..., 1] * size).astype(np.int32)
        iz = (uvw[..., 2] * size).astype(np.int32)

        cls = _sample(classes, ix, iy, iz)
        sig = CLASS_SIGMA[cls]
        col = CLASS_RGB[cls]
        nrm = _sample(normal, ix, iy, iz)
        shine = np.clip(nrm @ light, 0.0, 1.0)
        shade = 0.55 + 0.55 * shine
        # a light rim lift on high-curvature (edges) reads like an isosurface
        alpha = 1.0 - np.exp(-sig * np.maximum(dt_voxel, 1e-4))
        alpha = np.clip(alpha, 0.0, 1.0) * hit

        acc += (trans * alpha)[..., None] * (col * shade[..., None])
        trans *= (1.0 - alpha)
        if float(np.max(trans)) < 0.01:
            break

    img = acc + trans[..., None] * BACKGROUND
    img = np.clip(img, 0.0, 1.0)
    img = np.power(np.clip(img * 1.35, 0.0, 1.0), 1.0 / 1.25)  # brighten + gentle gamma
    return img


def render_volume_png(classes, **kwargs):
    img = render_volume(classes, **kwargs)
    buf = io.BytesIO()
    Image.fromarray((img * 255.0).astype(np.uint8), 'RGB').save(buf, format='PNG')
    return buf.getvalue()


def render_turntable(classes, frames=16, pitch=0.34, **kwargs):
    """Return a list of PNG bytes around a full yaw revolution."""
    out = []
    for i in range(frames):
        yaw = (2.0 * np.pi * i) / frames
        out.append(render_volume_png(classes, yaw=yaw, pitch=pitch, **kwargs))
    return out


# class labels for the legend (must match CLASS_RGB order)
CLASS_LABELS = ['adipose', 'fibrous', 'glandular', 'tumour', 'necrotic', 'immune', 'vessel']


def _font(size):
    from PIL import ImageFont
    for name in ('segoeui.ttf', 'arial.ttf', 'DejaVuSans.ttf'):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def compose_figure(img, title='TUMOUR MICROENVIRONMENT', subtitle='', step_label='',
                   fov_um=11200.0, scale_um=2000.0, hidden=None):
    """Wrap a (H,W,3) float render with a header, a legend and a scale bar."""
    from PIL import Image, ImageDraw
    h, w = img.shape[:2]
    header = 66
    footer = 64
    canvas = Image.new('RGB', (w, h + header + footer), (16, 21, 25))
    canvas.paste(Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)), (0, header))
    d = ImageDraw.Draw(canvas)
    d.text((14, 8), title, font=_font(20), fill=(232, 240, 242))
    if subtitle:
        d.text((14, 34), subtitle, font=_font(13), fill=(148, 178, 184))
    if step_label:
        d.text((w - 150, 10), step_label, font=_font(15), fill=(255, 220, 70))

    hidden = set(int(x) for x in (hidden or ()))
    # legend in the footer
    x = 14
    ly = h + header + 8
    for i, label in enumerate(CLASS_LABELS):
        if i in hidden:
            continue
        r, g, b = (CLASS_RGB[i] * 255).astype(int)
        d.rectangle([x, ly, x + 14, ly + 14], fill=(int(r), int(g), int(b)), outline=(80, 90, 96))
        d.text((x + 18, ly - 1), label, font=_font(12), fill=(200, 216, 220))
        x += 24 + 7 * len(label)
    # scale bar (approximate: the render spans fov_um across the width)
    bar_px = max(20, int(scale_um / fov_um * w))
    sy = h + header + 40
    d.line([14, sy, 14 + bar_px, sy], fill=(245, 250, 250), width=3)
    d.line([14, sy - 5, 14, sy + 5], fill=(245, 250, 250), width=2)
    d.line([14 + bar_px, sy - 5, 14 + bar_px, sy + 5], fill=(245, 250, 250), width=2)
    d.text((14 + bar_px + 8, sy - 8), f'{scale_um/1000:g} mm  (FOV {fov_um/1000:.1f} mm)', font=_font(12), fill=(200, 216, 220))
    return canvas


def render_section(classes, orientation='axial', position=None, hidden=None, size_px=420):
    """Render one orthogonal tissue slice (axial/coronal/sagittal) as RGB."""
    size = classes.shape[0]
    if position is None:
        position = size // 2
    position = int(np.clip(position, 0, size - 1))
    if orientation == 'axial':
        plane = classes[position, :, :]
    elif orientation == 'coronal':
        plane = classes[:, position, :]
    else:
        plane = classes[:, :, position]
    rgb = np.zeros((*plane.shape, 3), dtype=np.uint8)
    hidden = set(int(x) for x in (hidden or ()))
    for i in range(len(CLASS_RGB)):
        if i in hidden:
            continue
        mask = plane == i
        rgb[mask] = (CLASS_RGB[i] * 255).astype(np.uint8)
    img = Image.fromarray(rgb, 'RGB').resize((size_px, size_px), Image.NEAREST)
    # annotate
    canvas = Image.new('RGB', (size_px + 20, size_px + 70), (16, 21, 25))
    canvas.paste(img, (10, 50))
    d = ImageDraw.Draw(canvas)
    d.text((10, 10), f'{orientation.upper()} slice  ·  index {position}/{size-1}', font=_font(18), fill=(232, 240, 242))
    d.text((10, 34), f'{size}×{size} · 175 µm/voxel', font=_font(12), fill=(148, 178, 184))
    return canvas

