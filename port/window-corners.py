# SPDX-License-Identifier: MIT
"""Check a real window's circular silhouette and continuous corner border."""
import math


def check_corners(rgb, screen_width, origin, extent, ratio, desktop, radius=10):
    x0, y0 = map(int, origin)
    width, height = (int(v * ratio) for v in extent)
    right, bottom = x0 + width - 1, y0 + height - 1
    r = radius * ratio

    def at(x, y):
        return tuple(rgb[(y * screen_width + x) * 3:(y * screen_width + x) * 3 + 3])

    def near(a, b):
        return max(abs(c - d) for c, d in zip(a, b)) <= 3

    # Sample the standard frame away from the curved region. No game pixel
    # should be allowed to erase this colour along the bottom arcs.
    border = at(x0, bottom - int((radius + 5) * ratio))
    assert min(border) >= 100 and max(border) - min(border) <= 3, border
    result = {}
    for name, xx, yy, sx, sy in [
        ('top_left', x0, y0, 1, 1), ('top_right', right, y0, -1, 1),
        ('bottom_left', x0, bottom, 1, -1), ('bottom_right', right, bottom, -1, -1),
    ]:
        silhouette, border_rows = [], []
        for row in range(int(r)):
            expected = r - math.sqrt(max(0, r*r - (r - row - .5)**2))
            pixels = [at(xx + sx*col, yy + sy*row) for col in range(int(r + 3*ratio))]
            visible = next((col for col, colour in enumerate(pixels) if not near(colour, desktop)), None)
            assert visible is not None and abs(visible - expected) <= 1.5*ratio + 1, (name, row, visible, expected)
            silhouette.append(visible)
            if name.startswith('bottom') and row >= int(ratio):
                matches = [col for col, colour in enumerate(pixels) if near(colour, border)]
                assert matches and min(abs(col - expected) for col in matches) <= 2*ratio + 1, (
                    f'{name} border overwritten or disconnected', row, matches, expected)
                border_rows.append(row)
        result[name] = {'silhouette_inset_pixels': silhouette,
                        'continuous_border_rows': border_rows}
    assert result['bottom_left']['silhouette_inset_pixels'] == result['bottom_right']['silhouette_inset_pixels'], result
    return {'radius_logical': radius, 'capture_scale': ratio, 'border_rgb': border, 'corners': result}
