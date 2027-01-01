"""Preferences, ambient-light response and in-memory trip measurements for the 3X display."""
import json
import math
import os
import tempfile
import time
from pathlib import Path


class Trip:
  def __init__(self):
    self.previous = None
    self.duration = self.distance = self.enabled = self.assisted = 0.0
    self.exits = 0
    self.trace = []
    self.stride = 1.0
    self.gap = False

  def add(self, t, v, enabled):
    if not math.isfinite(v) or not math.isfinite(t) or t <= 0:
      self.previous = None
      self.gap = True
      return
    v = max(0.0, v)
    last = self.previous
    if last and t == last[0]:
      return
    if last and t < last[0]:
      self.__init__()
      last = None
    self.previous = t, v, enabled
    if last:
      dt = t - last[0]
      if dt > 1:
        self.gap = True
        return
      meters = (v + last[1]) * 0.5 * dt
      self.duration += dt
      self.distance += meters
      if last[2]:
        self.enabled += dt
        self.assisted += meters
        if not enabled:
          self.exits += 1
    if not self.trace or self.duration - self.trace[-1][0] >= self.stride:
      self.trace.append((self.duration, v))
      if len(self.trace) > 720:
        self.trace = self.trace[::2]
        self.stride *= 2


def fresh(sm, name):
  return sm.alive[name] and sm.valid[name]


def parked(state):
  sm = state.sm
  return (not state.started and not state.ignition and not state.is_body and
          fresh(sm, 'deviceState') and not sm['deviceState'].started and
          fresh(sm, 'pandaStates') and len(sm['pandaStates']) > 0 and
          all(str(p.pandaType) != 'unknown' and not p.ignitionCan and not p.ignitionLine for p in sm['pandaStates']))


class Welcome:
  """One animation per UI launch, timed from a visible, parked Home frame."""
  def __init__(self):
    self.armed = False
    self.began = None
    self.last = None
    self.wait_since = None
    self.note = None

  def status(self, reason):
    if self.note == reason:
      return
    self.note = reason
    # Volatile status for "check". Do not write to the openpilot parameter store.
    try:
      folder = Path('/dev/shm')
      if not folder.is_dir():
        return
      with tempfile.NamedTemporaryFile('w', dir=folder, delete=False) as out:
        path = Path(out.name)
        json.dump(dict(pid=os.getpid(), status=reason, version='4.1'), out)
      os.replace(path, folder / ('lexus-welcome-' + str(os.getuid()) + '.json'))
    except OSError:
      pass

  def arm(self, enabled):
    self.armed = enabled
    self.began = self.last = self.wait_since = None
    self.status('waiting for Home' if enabled else 'Stock theme selected')

  def finish(self, reason):
    if self.armed:
      self.armed = False
      self.status(reason)

  def wait(self, now, reason):
    if self.began is not None:
      self.finish('interrupted - ' + reason)
    elif self.wait_since is None:
      self.wait_since = now
      self.status('waiting - ' + reason)
    elif now - self.wait_since > 25.0:
      self.finish('skipped - ' + reason)

  def elapsed(self, now):
    if self.began is None:
      self.began = now
      self.status('started on parked Home')
    if self.last is not None and now - self.last > 1.0:
      self.finish('interrupted - Home no longer visible')
      return None
    self.last = now
    return now - self.began


class Display:
  def __init__(self):
    self.path = None
    self.style = 'Ice'
    self.enabled = False  # MainLayout opts in on the large UI only.
    self.day, self.night = 95, 30
    self.mix = self.dwell = 0.0
    self.dark = False
    self.sensor = self.last = None
    self.welcome = Welcome()
    self.recap_until = 0.0
    self.running = False
    self.trip = Trip()
    self.failed = False
    self.unsaved = False

  def load(self):
    self.path = Path.home() / '.lexuspilot-ice2.json'
    self.enabled = True
    try:
      data = json.loads(self.path.read_text())
      day, night, enabled = data['day'], data['night'], data['enabled']
      if type(enabled) is bool and type(day) is int and type(night) is int and 70 <= day <= 100 and 30 <= night <= 65:
        self.day, self.night, self.enabled = day, night, enabled
        if data.get('style') in ('Graphite', 'Champagne', 'Original', 'Centered', 'Ice'):
          self.style = data['style']
    except (OSError, ValueError, TypeError, KeyError):
      pass
    self.welcome.arm(self.enabled)

  def save(self):
    # One atomic write on release, never from the drawing or sensor loop.
    temp = None
    try:
      with tempfile.NamedTemporaryFile('w', dir=self.path.parent, delete=False) as stream:
        temp = Path(stream.name)
        json.dump(dict(day=self.day, night=self.night, enabled=self.enabled, style=self.style), stream)
      os.replace(temp, self.path)
      self.unsaved = False
    except OSError:
      self.unsaved = True
      if temp:
        try:
          temp.unlink(missing_ok=True)
        except OSError:
          pass

  def fault(self, error):
    if not self.failed:
      print('Lexus display returned to stock', type(error).__name__, flush=True)
    self.welcome.finish("renderer error")
    self.failed = True
    self.enabled = False

  def limit(self, state, automatic):
    # Preserve the existing sensor curve, smoothing, backlight floor and sleep logic.
    if not self.enabled or state.is_body or not fresh(state.sm, 'wideRoadCameraState'):
      return automatic
    return max(self.night, min(self.day, automatic))

  def ambient(self, now, sensor):
    if not 0 <= sensor <= 100:
      self.sensor = self.last = None
      self.dark = False
      self.mix = self.dwell = 0.0
      return
    dt = .05 if self.last is None else max(0., min(.2, now - self.last))
    self.last = now
    if self.sensor is None:
      self.sensor = sensor
    self.sensor += (sensor - self.sensor) * (1 - math.exp(-dt / 1.2))
    crossing = self.sensor > 39 if self.dark else self.sensor < 20
    self.dwell = self.dwell + dt if crossing else 0.0
    if self.dwell >= 1.6:
      self.dark = not self.dark
      self.dwell = 0.0
    self.mix += (float(self.dark) - self.mix) * (1 - math.exp(-dt / 1.25))

  def observe(self, state):
    now = time.monotonic()
    if self.welcome.armed:
      if not self.enabled or state.is_body:
        self.welcome.finish('display disabled')
      elif state.started or state.ignition or state.engaged:
        self.welcome.finish('ignition active')
      elif fresh(state.sm, 'deviceState') and state.sm['deviceState'].started:
        self.welcome.finish('vehicle started')
      elif fresh(state.sm, 'pandaStates') and any(p.ignitionLine or p.ignitionCan for p in state.sm['pandaStates']):
        self.welcome.finish('ignition active')
    if not self.enabled or state.is_body:
      self.running = False
      self.recap_until = 0.0
      return
    if not state.started:
      if self.running:
        self.running = False
        self.ambient(now, -1.)
        if self.trip.duration > 1. and self.trip.distance > 1.:
          self.recap_until = now + 25.
      return
    self.recap_until = 0.0
    if not self.running:
      self.trip = Trip()
      self.running = True
    sm = state.sm
    self.ambient(now, state.light_sensor if fresh(sm, 'wideRoadCameraState') else -1.)
    if not all(fresh(sm, name) and state.received_since_started(name) for name in ('carState', 'selfdriveState')):
      if self.trip.previous:
        self.trip.gap = True
      self.trip.previous = None
      return
    car = sm['carState']
    if str(car.gearShifter).lower() == 'park':
      self.trip.previous = None
      return
    self.trip.add(sm.logMonoTime['carState'] * 1e-9, float(car.vEgo), bool(state.engaged))


display = Display()
