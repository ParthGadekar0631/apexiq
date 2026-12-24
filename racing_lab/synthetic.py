"""Fixed-speed notebook simulator in synthetic units."""

import numpy as np


class RaceTrack:
    """A smooth closed loop with generated curves; no downloaded assets."""

    def __init__(self, seed=21):
        r = np.random.default_rng(seed)
        self.phase = r.uniform(-np.pi, np.pi, 3)
        self.half_width = 6.0

    def center_radius(self, theta):
        p = self.phase
        return (
            35
            + 5 * np.sin(2 * theta + p[0])
            + 3 * np.cos(3 * theta + p[1])
            + 1.5 * np.sin(4 * theta + p[2])
        )

    def center(self, theta):
        radius = self.center_radius(theta)
        return radius * np.array([np.cos(theta), np.sin(theta)])

    def heading(self, theta):
        v = self.center(theta + 0.001) - self.center(theta - 0.001)
        return np.arctan2(v[1], v[0])

    def inside(self, xy, margin=0):
        x, y = np.moveaxis(np.asarray(xy), -1, 0)
        a = np.arctan2(y, x)
        offset = np.hypot(x, y) - self.center_radius(a)
        return np.abs(offset) <= self.half_width - margin


def wrap(angle):
    return (angle + np.pi) % (2 * np.pi) - np.pi


class RaceCar:
    ray_angles = np.deg2rad([-65, -32, 0, 32, 65])
    ray_length = 22.0
    distances = np.linspace(0, ray_length, 45)
    speed = 1.15
    steering = np.deg2rad(7.5)

    def __init__(self, track):
        self.track = track
        self.reset()

    def reset(self, theta=0.0):
        self.xy = self.track.center(theta)
        self.angle = self.track.heading(theta)
        self.theta = theta
        self.progress = 0.0
        self.laps = 0
        self.steps = 0
        self.crashed = False
        return self.observe()

    def sensors(self):
        angles = self.angle + self.ray_angles
        directions = np.stack([np.cos(angles), np.sin(angles)], axis=1)
        points = self.xy[None, None, :] + directions[:, None, :] * self.distances[None, :, None]
        exits = ~self.track.inside(points)
        first = np.argmax(exits, axis=1)
        lengths = np.where(exits.any(axis=1), self.distances[first], self.ray_length)
        return lengths, directions

    def observe(self):
        lengths, _ = self.sensors()
        offset = (
            np.linalg.norm(self.xy) - self.track.center_radius(self.theta)
        ) / self.track.half_width
        heading_error = wrap(self.angle - self.track.heading(self.theta)) / np.pi
        # 5 virtual range sensors and 2 simulated localization features.
        return np.array([*(lengths / self.ray_length), offset, heading_error], dtype=np.float32)

    def corners(self):
        body = np.array([[1.45, 0.73], [1.45, -0.73], [-1.45, -0.73], [-1.45, 0.73]])
        c, s = np.cos(self.angle), np.sin(self.angle)
        return body @ np.array([[c, s], [-s, c]]) + self.xy

    def step(self, action):
        self.angle = wrap(self.angle + (int(action) - 1) * self.steering)
        self.xy += self.speed * np.array([np.cos(self.angle), np.sin(self.angle)])
        theta = np.arctan2(self.xy[1], self.xy[0])
        delta = wrap(theta - self.theta)
        self.theta = theta
        self.steps += 1
        self.progress += delta
        # Positive angular progress along the loop earns reward.
        reward = 1.1 * delta * self.track.center_radius(theta) / self.speed
        offset = (
            abs(np.linalg.norm(self.xy) - self.track.center_radius(theta)) / self.track.half_width
        )
        reward -= 0.12 * offset**2 + 0.02 * abs(int(action) - 1)
        new_laps = max(self.laps, int(max(0, self.progress) / (2 * np.pi)))
        reward += 12.0 * (new_laps - self.laps)
        self.laps = new_laps
        self.crashed = not bool(np.all(self.track.inside(self.corners())))
        if self.crashed:
            reward -= 15.0
        terminated = self.crashed
        truncated = self.steps >= 1000
        return self.observe(), float(reward), terminated, truncated
