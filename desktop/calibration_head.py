"""A small 3D head model and the poses used in animated calibration."""
import math


def ease(value):
    value = max(0, min(1, value))
    return value * value * (3 - 2 * value)


def demonstration_pose(phase, step, elapsed):
    """Return yaw and pitch in degrees, in the learner's screen directions."""
    if phase == "countdown" and step == "down":
        return 9 * (1 - ease(elapsed / .45)), 0
    if phase == "capture":
        amount = ease((elapsed - .20) / .60)
        return (9 * amount if step == "right" else 0,
                9 * amount if step == "down" else 0)
    return 0, 0


def rotate(point, yaw, pitch):
    x, y, z = point
    y, z = y * math.cos(pitch) - z * math.sin(pitch), y * math.sin(pitch) + z * math.cos(pitch)
    return x * math.cos(yaw) + z * math.sin(yaw), y, z * math.cos(yaw) - x * math.sin(yaw)


def ellipsoid(center, radii, colour, *, hair=False, bands=14, segments=24):
    """Yield faces with outward normals for lighting."""
    def surface(latitude, longitude):
        return (math.cos(latitude) * math.sin(longitude), math.sin(latitude),
                math.cos(latitude) * math.cos(longitude))

    for row in range(bands):
        low, high = (math.pi * (index / bands - .5) for index in (row, row + 1))
        for column in range(segments):
            start, end = (math.tau * index / segments for index in (column, column + 1))
            normal = surface((low + high) / 2, (start + end) / 2)
            points = (surface(low, start), surface(low, end),
                      surface(high, end), surface(high, start))
            face = [tuple(c + r * n for c, r, n in zip(center, radii, point)) for point in points]
            tint = (47, 43, 61) if hair and normal[1] > .63 + .12 * normal[2] else colour
            yield face, normal, tint


def oval(cx, cy, z, width, height):
    return [(cx + width * math.cos(t), cy + height * math.sin(t), z)
            for t in (math.tau * index / 32 for index in range(33))]


class CalibrationHead:
    def __init__(self, canvas):
        self.canvas = canvas
        skin = (223, 157, 121)
        self.head = list(ellipsoid((0, .06, 0), (.75, 1.02, .66), skin, hair=True))
        for side in (-1, 1):
            self.head.extend(ellipsoid((side * .74, .01, -.02), (.10, .19, .13),
                                       skin, bands=8, segments=12))
        self.head.extend(ellipsoid((0, -.05, .64), (.115, .19, .18), skin, bands=8, segments=12))
        self.body = [
            *ellipsoid((0, -1.32, -.08), (1.29, .45, .55), (53, 117, 121), bands=8, segments=22),
            *ellipsoid((0, -.89, -.03), (.31, .48, .33), skin, bands=8, segments=16),
        ]
        self.details = [
            (oval(-.30, .15, .76, .25, .17), "#143744", 4),
            (oval(.30, .15, .76, .25, .17), "#143744", 4),
            ([(-.054, .15, .76), (0, .18, .79), (.054, .15, .76)], "#143744", 3),
            ([(-.55, .19, .76), (-.72, .18, .24)], "#143744", 4),
            ([(.55, .19, .76), (.72, .18, .24)], "#143744", 4),
            (oval(-.30, .15, .665, .040, .055), "#233041", 3),
            (oval(.30, .15, .665, .040, .055), "#233041", 3),
            ([(-.14, -.41, .588), (-.065, -.44, .607), (.065, -.44, .607), (.14, -.41, .588)],
             "#874c4e", 3),
        ]
        self.last_frame = None

    def draw(self, yaw, pitch, target):
        canvas = self.canvas
        width, height = canvas.winfo_width(), canvas.winfo_height()
        frame = width, height, round(yaw, 1), round(pitch, 1), target
        if width < 2 or height < 2 or frame == self.last_frame:
            return
        self.last_frame = frame
        yaw, pitch = map(math.radians, (yaw, pitch))
        scale = min(height / 3.25, width / 4.2)
        center_x, center_y = width / 2, height * .44

        def project(point):
            x, y, z = point
            perspective = 5 / (5 - z)
            return center_x + x * scale * perspective, center_y - y * scale * perspective

        scene = []
        for mesh, angles in ((self.body, (0, 0)), (self.head, (yaw, pitch))):
            for face, normal, colour in mesh:
                nx, ny, nz = rotate(normal, *angles)
                if nz <= -.08:
                    continue
                points = [rotate(point, *angles) for point in face]
                light = .64 + .36 * max(0, -.3 * nx + .55 * ny + .78 * nz)
                shade = "#%02x%02x%02x" % tuple(round(channel * light) for channel in colour)
                scene.append((sum(point[2] for point in points) / len(points), points, shade, 0))
        for path, colour, weight in self.details:
            points = [rotate(point, yaw, pitch) for point in path]
            scene.append((sum(point[2] for point in points) / len(points), points, colour, weight))

        canvas.delete("model")
        radius = min(height * .46, width * .23)
        canvas.create_oval(center_x - radius, height / 2 - radius, center_x + radius,
                           height / 2 + radius, fill="#204554", outline="#2e5663", tags="model")
        for _depth, points, shade, weight in sorted(scene, key=lambda item: item[0]):
            coords = [value for point in points for value in project(point)]
            if weight:
                canvas.create_line(coords, fill=shade, width=weight, capstyle="round",
                                   joinstyle="round", tags="model")
            else:
                canvas.create_polygon(coords, fill=shade, outline=shade, tags="model")
        if target == "right":
            x, y = center_x + scale * 1.10, center_y
            canvas.create_line(x, y, x + scale * .58, y, fill="#94e9dc", width=4,
                               arrow="last", tags="model")
        elif target == "down":
            x, y = center_x + scale * 1.27, center_y - scale * .18
            canvas.create_line(x, y, x, y + scale * .65, fill="#94e9dc", width=4,
                               arrow="last", tags="model")
