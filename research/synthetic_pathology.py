"""Deterministic toy pathology illustrations; no tissue is inferred from DNA."""

import base64, hashlib, random


def _data(svg):
    return 'data:image/svg+xml;base64,' + base64.b64encode(svg.encode()).decode()


def generate(seed):
    rng = random.Random(int.from_bytes(hashlib.sha256(str(seed).encode()).digest()[:8], 'big'))
    cells = [
        (rng.randrange(12, 244), rng.randrange(12, 244), rng.randrange(12, 244), rng.randrange(4, 9))
        for _ in range(220)
    ]
    header = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256">'

    def section(z):
        marks = []
        for x, y, cz, r in cells:
            if abs(cz - z) > r:
                continue
            radius = max(2, (r * r - (cz - z) ** 2) ** 0.5)
            marks.append(f'<circle cx="{x}" cy="{y}" r="{radius:.1f}" fill="#714178" opacity=".8"/>')
        return header + '<rect width="256" height="256" fill="#f4d3dd"/>' + ''.join(marks) + '</svg>'

    layers = []
    for z in (32, 80, 128, 176, 224):
        circles = []
        for x, y, cz, r in cells:
            if abs(cz - z) <= r:
                circles.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="#743b79" opacity=".55"/>')
        layers.append(
            f'<g transform="translate({z * 0.22:.1f} {255 - z * 0.28:.1f}) scale(.65 .32)"><rect width="256" height="256" fill="#f4cbd6" stroke="#915b86" opacity=".65"/>{"".join(circles)}</g>'
        )
    volume = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 300">' + ''.join(layers) + '</svg>'
    return {
        'status': 'synthetic_illustration',
        'section_images': [_data(section(z)) for z in (32, 80, 128, 176, 224)],
        'volume_image': _data(volume),
        'positions': [32, 80, 128, 176, 224],
        'note': 'Procedural toy illustration; not a whole-slide scan, patient-derived tissue, physical reconstruction, or diagnostic image.',
    }
