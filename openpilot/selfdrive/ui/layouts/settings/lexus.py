"""Large-screen display settings and off-road Home content."""
import math
import time

import raylib_nb as rl
from openpilot.selfdrive.ui.lexus_display import display, parked
from openpilot.selfdrive.ui.onroad.hud_renderer import draw_signature, draw_emblem, draw_sweep
from openpilot.selfdrive.ui.ui_state import ui_state, device
from openpilot.selfdrive.ui.onroad import hud_renderer
from openpilot.system.ui.lib.application import gui_app, FontWeight
from openpilot.system.ui.lib.text_measure import measure_text_cached
from openpilot.system.ui.widgets import Widget

WHITE = rl.Color(241, 247, 255, 255)
GOLD = rl.Color(249, 224, 186, 255)
ICE = rl.Color(148, 226, 255, 255)
STEEL = rl.Color(170, 195, 213, 255)
EDGE = rl.Color(60, 82, 102, 255)
INK = rl.Color(7, 17, 30, 255)
TILE = rl.Color(22, 42, 60, 255)


class Canvas:
  def __init__(self, rect, w=1560, h=1030):
    self.s = min(rect.width / w, rect.height / h)
    self.x = rect.x + (rect.width - w * self.s) / 2
    self.y = rect.y + (rect.height - h * self.s) / 2

  def pt(self, x, y):
    return rl.Vector2(self.x + x * self.s, self.y + y * self.s)

  def title(self, t, x, y, size, color=WHITE, align=0, medium=False):
    f = gui_app.font(FontWeight.MEDIUM if medium else FontWeight.NORMAL)
    size = max(1, round(size * self.s))
    d = measure_text_cached(f, t, size)
    pos = self.pt(x, y)
    rl.draw_text_ex(f, t, rl.Vector2(pos.x - d.x * align, pos.y - d.y / 2), size, 0, color)

  def line(self, start, end, width, color):
    rl.draw_line_ex(self.pt(*start), self.pt(*end), self.s * width, color)

  def box(self, x, y, width, height, color, radius=.26):
    pos = self.pt(x, y)
    rl.draw_rectangle_rounded(rl.Rectangle(pos.x, pos.y, self.s * width, self.s * height), radius, 12, color)

  def signature(self, x, y, width):
    draw_signature(self.pt, x, y, width, self.s, GOLD)


def gradient(rect):
  rl.draw_rectangle_gradient_v(int(rect.x), int(rect.y), int(rect.width), int(rect.height), rl.Color(12, 32, 51, 255), INK)


class DisplayLayout(Widget):
  def __init__(self):
    super().__init__()
    self.pressed = None

  def _render(self, rect):
    try:
      self._draw_controls(rect)
    except Exception as error:
      display.fault(error)
      rl.draw_rectangle_rec(rect, INK)
      Canvas(rect).title('Display options unavailable. Using stock UI.', 80, 200, 44)

  def _draw_controls(self, rect):
    c = Canvas(rect)
    c.box(0, 0, 1560, 1030, INK, .06)
    c.title('Display', 76, 102, 68, WHITE, medium=True)
    c.signature(1315, 102, 320)
    c.line((76, 188), (1484, 188), 2, EDGE)
    for i, name in enumerate(('Ice', 'Graphite', 'Champagne', 'Original', 'Centered', 'Stock')):
      active = display.style == name if display.enabled else name == 'Stock'
      x = 76 + (i % 3) * 477
      y = 206 + (i // 3) * 112
      c.box(x, y, 454, 96, ICE if active else TILE, .55)
      c.title(name, x + 227, y + 48, 41, INK if active else WHITE, .5, True)
    c.title('Automatic brightness', 76, 459, 46, GOLD)
    for index, (name, value, low, high) in enumerate((('Day ceiling', display.day, 70, 100), ('Night floor', display.night, 30, 65))):
      y = 600 + index * 184
      color = ICE if display.enabled else STEEL
      c.title(name, 76, y, 43, WHITE)
      c.title(f'{value}%', 579, y, 52, color, 1, True)
      c.line((845, y), (1255, y), 8, EDGE)
      end = 845 + 410 * (value - low) / (high - low)
      if end > 845:
        c.line((845, y), (end, y), 8, color)
      rl.draw_circle_v(c.pt(end, y), 15 * c.s, color)
      for x, sign in ((702, -1), (1352, 1)):
        c.box(x, y - 65, 132, 130, TILE, .55)
        c.line((x + 42, y), (x + 90, y), 5, WHITE)
        if sign == 1:
          c.line((x + 66, y - 24), (x + 66, y + 24), 5, WHITE)
    c.line((76, 900), (1484, 900), 2, EDGE)
    note = 'Auto adjusts between these limits while driving.' if display.enabled else 'Stock uses openpilot brightness.'
    if not parked(ui_state):
      note = 'Turn the ignition off to change the display.'
    if display.unsaved:
      note = 'Could not save settings. Changes apply to this session only.'
    if display.failed:
      note = 'Using stock UI after a display error.'
    c.title(note, 76, 960, 36, STEEL)

  def _hit(self, pos):
    if display.failed or not parked(ui_state):
      return None
    c = Canvas(self._rect)
    x, y = (pos.x - c.x) / c.s, (pos.y - c.y) / c.s
    for i, name in enumerate(('Ice', 'Graphite', 'Champagne', 'Original', 'Centered', 'Stock')):
      x0 = 76 + (i % 3) * 477
      y0 = 206 + (i // 3) * 112
      if x0 <= x <= x0 + 454 and y0 <= y <= y0 + 96:
        return 'style', name
    if display.enabled:
      for key, center in (('day', 600), ('night', 784)):
        if abs(y - center) <= 65:
          if 702 <= x <= 834:
            return key, -5
          if 1352 <= x <= 1484:
            return key, 5
          if 845 <= x <= 1255:
            return key, 'track'
    return None

  def _handle_mouse_press(self, pos):
    self.pressed = self._hit(pos)

  def _handle_mouse_release(self, pos):
    hit, self.pressed = self.pressed, None
    if hit is None or hit != self._hit(pos):
      return
    key, change = hit
    if key == 'style':
      display.enabled = change != 'Stock'
      if display.enabled:
        display.style = change
    else:
      low, high = (70, 100) if key == 'day' else (30, 65)
      if change == 'track':
        c = Canvas(self._rect)
        target = low + 5 * round((((pos.x - c.x) / c.s - 845) / 410) * (high - low) / 5)
      else:
        target = getattr(display, key) + change
      setattr(display, key, max(low, min(high, target)))
    display.save()


def _smooth(a, b, t):
  x = min(1., max(0., (t - a) / (b - a)))
  return x*x*(3 - 2*x)


def _tint(color, amount):
  return rl.Color(color.r, color.g, color.b, round(color.a * amount))


def draw_welcome(rect, elapsed, background):
  # Introduce the badge, then champagne type and one light sweep.
  # The completed mark holds for exactly three seconds before the crossfade.
  reveal_end = 1.65
  hold_end = reveal_end + 3.0
  if elapsed >= hold_end + .65:
    return False
  opacity = 1. - _smooth(hold_end, hold_end + .65, elapsed)
  if opacity < 1.:
    background()
  c = Canvas(rect, 2160, 1080)
  rl.draw_rectangle_gradient_v(int(rect.x), int(rect.y), int(rect.width), int(rect.height),
                               _tint(rl.Color(12, 32, 51, 255), opacity), _tint(INK, opacity))
  badge = _smooth(0., .68, elapsed) * opacity
  text = _smooth(.42, 1.14, elapsed) * opacity
  draw_emblem(c.pt, 1080, 450, c.s, _tint(GOLD, badge), _tint(rl.Color(43, 120, 182, 55), badge))
  draw_signature(c.pt, 1080, 691, 615, c.s, _tint(GOLD, text))
  pos = 1080 + 560 * (_smooth(.60, reveal_end, elapsed) - .5)
  strength = _smooth(.60, .91, elapsed) * (1. - _smooth(1.24, reveal_end, elapsed))
  draw_sweep(c.pt, pos, 785, c.s, rl.Color(127, 207, 250, round(195 * strength * opacity)))
  return True


def _underlay(home):
  # The two real Home columns may contain buttons. Only paint them during the
  # crossfade. Let the parent receive the original tap to dismiss the card.
  events = gui_app._mouse_events
  try:
    gui_app._mouse_events = []
    home._render_left_column()
    home._render_right_column()
  finally:
    gui_app._mouse_events = events


def home_page(home):
  now = time.monotonic()
  welcome = display.welcome
  if not display.enabled or display.failed or ui_state.is_body or ui_state.ignition or ui_state.started:
    welcome.finish('disabled or ignition active')
    return False
  if not welcome.armed and now >= display.recap_until:
    return False
  if home.alert_count or home.update_available or home._notification_image is not None:
    welcome.finish('alert, update or notification')
    return False
  r = home.content_rect
  if not device.awake or r.width <= 0 or r.height <= 0:
    if welcome.armed:
      welcome.wait(now, 'screen not ready')
    return False
  if not parked(ui_state):
    if welcome.armed:
      welcome.wait(now, 'waiting for parked data')
    return False
  if now < display.recap_until:
    welcome.finish('trip summary')
    gradient(r)
    summary(Canvas(r, 2160, 1080), display.trip)
    return True
  if not welcome.armed:
    return False
  if not all(0 <= now - ui_state.sm.recv_time[name] < 1.5 for name in ('deviceState', 'pandaStates')):
    welcome.wait(now, 'vehicle data stale')
    return False
  if welcome.began is None and any(e.left_down or e.left_pressed or e.left_released for e in gui_app.mouse_events):
    welcome.finish('touch before intro')
    return False
  elapsed = welcome.elapsed(now)
  if elapsed is None:
    return False
  if not draw_welcome(r, elapsed, lambda: _underlay(home)):
    welcome.finish('completed')
    return False
  if hud_renderer._signature_disabled:
    welcome.finish('artwork unavailable')
    return False
  return True


def summary(c, trip):
  c.signature(245, 96, 254)
  c.title('TRIP SUMMARY', 1080, 96, 42, STEEL, .5, True)
  c.title('PARKED', 2040, 96, 38, ICE, 1, True)
  c.line((120, 171), (2040, 171), 2, EDGE)
  unit, factor, velocity = ('km', 1000, 'km/h') if ui_state.is_metric else ('mi', 1609.344, 'mph')
  duration = int(trip.duration)
  dist = trip.distance / factor
  elapsed = f'{duration // 3600:d}:{duration // 60 % 60:02d}:{duration % 60:02d}'
  share = f'{trip.enabled / trip.duration * 100:.1f}%'
  for i, (name, value) in enumerate(((f'Distance  /  {unit}', f'{dist:,.1f}'), ('Drive time', elapsed), ('Time engaged', share))):
    x = 120 + i * 666
    c.title(name, x, 261, 45, STEEL)
    c.title(value, x, 391, min(136, 870 // len(value)), ICE if i == 2 else WHITE)
  if len(trip.trace) > 1:
    points = trip.trace[::max(1, math.ceil(len(trip.trace) / 205))]
    if points[-1] != trip.trace[-1]:
      points.append(trip.trace[-1])
    peak = max(4., max(v for _, v in points))
    path = [c.pt(121 + 1917 * t / trip.duration, 687 - 144 * v / peak) for t, v in points]
    for width, alpha in ((22, 13), (11, 25), (4, 242)):
      rl.draw_spline_linear(path, len(path), width * c.s, rl.Color(109, 211, 255, alpha))
    rl.draw_circle_v(path[-1], 8 * c.s, ICE)
  c.line((120, 697), (2040, 697), 2, EDGE)
  c.title('Speed over time', 120, 510, 33, STEEL)
  avg = f'{dist * 3600 / trip.duration:.1f} {velocity}'
  values = (('Average speed', avg), ('Assisted distance', f'{trip.assisted / factor:.1f} {unit}'), ('Disengagements', str(trip.exits)))
  for i, (name, value) in enumerate(values):
    x = 120 + i * 666
    c.title(name, x, 782, 42, STEEL)
    c.title(value, x, 866, 70)
  c.line((120, 948), (2040, 948), 2, EDGE)
  c.title('Sampled intervals only' if trip.gap else 'This trip', 120, 1007, 37, STEEL)
  c.title('Tap to close', 2040, 1007, 38, ICE, 1, True)
