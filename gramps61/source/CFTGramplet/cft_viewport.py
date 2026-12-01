"""GTK-independent zoom and pan geometry for a single CFT viewport.

Coordinates are in canvas pixels. The view transform never affects the
underlying scene, genealogical data or export settings.
"""
from dataclasses import dataclass


@ dataclass
class Viewport:
    """Track the fitted canvas, zoom factor and clamped pan offsets."""
    aspect: float = 1.618
    zoom: float = 1.0
    x: float = 0.0
    y: float = 0.0
    width: float = 0.0
    height: float = 0.0
    MAX_ZOOM = 12.0
    STEP = 1.25

    def fitted_width(self):
        """Return the width of the largest aspect-preserving fitted canvas."""
        return min(self.width, self.height * self.aspect)

    def resize(self, width, height):
        """Preserve the relative pan position when the drawing area is resized."""
        old = self.fitted_width()
        self.width, self.height = max(0, width), max(0, height)
        new = self.fitted_width()
        if old > 0 and new > 0:
            self.x *= new / old
            self.y *= new / old
        self._clamp()

    def _clamp(self):
        """Keep the viewport within the bounds of the enlarged drawing."""
        w = self.fitted_width() * self.zoom
        h = w / self.aspect
        mx = max(0, (w - self.width) / 2)
        my = max(0, (h - self.height) / 2)
        self.x = max(-mx, min(mx, self.x))
        self.y = max(-my, min(my, self.y))

    def fit(self):
        """Restore the initial full-tree view."""
        self.zoom = 1.0
        self.x = self.y = 0.0

    def capture(self):
        """Store view offsets relative to the fitted canvas, not window pixels."""
        w = self.fitted_width()
        return (self.zoom, self.x / w if w else 0., self.y / w if w else 0.)

    def restore(self, state):
        """Restore a saved zoom and relative pan offset after a scene rebuild."""
        zoom, x, y = state
        self.zoom = max(1., min(self.MAX_ZOOM, zoom))
        w = self.fitted_width()
        self.x, self.y = x * w, y * w
        self._clamp()

    def zoom_by(self, steps, x=None, y=None):
        """Zoom around the chosen canvas point, subject to viewport limits."""
        target = max(1.0, min(self.MAX_ZOOM, self.zoom * self.STEP ** max(-20, min(20, steps))))
        if target == self.zoom:
            return
        if target <= 1.0:
            self.fit()
            return
        cx, cy = self.width / 2, self.height / 2
        x = cx if x is None else x
        y = cy if y is None else y
        ratio = target / self.zoom
        self.x = (x - cx) * (1 - ratio) + ratio * self.x
        self.y = (y - cy) * (1 - ratio) + ratio * self.y
        self.zoom = target
        self._clamp()

    def pan(self, dx, dy):
        """Translate the view by the requested canvas-pixel displacement."""
        self.x += dx
        self.y += dy
        self._clamp()

    def to_canvas(self, x, y):
        """Invert the view transform, returning unzoomed canvas coordinates."""
        cx, cy = self.width / 2, self.height / 2
        return cx + (x - cx - self.x) / self.zoom, cy + (y - cy - self.y) / self.zoom

    def apply(self, cr):
        """Apply the viewport transform to the current Cairo context."""
        cx, cy = self.width / 2, self.height / 2
        cr.translate(cx + self.x, cy + self.y)
        cr.scale(self.zoom, self.zoom)
        cr.translate(-cx, -cy)
