import time
import math
from openpilot.selfdrive.ui.lexus_display import display
import raylib_nb as rl
from dataclasses import dataclass
from openpilot.common.constants import CV
from openpilot.selfdrive.ui.ui_state import ui_state, UIStatus
from openpilot.system.ui.lib.application import gui_app, FontWeight
from openpilot.system.ui.lib.multilang import tr
from openpilot.system.ui.lib.text_measure import measure_text_cached
from openpilot.system.ui.widgets import Widget

# Constants
SET_SPEED_NA = 255
KM_TO_MILE = 0.621371
CRUISE_DISABLED_CHAR = '–'


@dataclass(frozen=True)
class UIConfig:
  header_height: int = 300
  set_speed_width_metric: int = 200
  set_speed_width_imperial: int = 172
  set_speed_height: int = 204


@dataclass(frozen=True)
class FontSizes:
  current_speed: int = 176
  speed_unit: int = 66
  max_speed: int = 40
  set_speed: int = 90


@dataclass(frozen=True)
class Colors:
  WHITE = rl.WHITE
  DISENGAGED = rl.Color(145, 155, 149, 255)
  OVERRIDE = rl.Color(145, 155, 149, 255)  # Added
  ENGAGED = rl.Color(128, 216, 166, 255)
  GREY = rl.Color(166, 166, 166, 255)
  DARK_GREY = rl.Color(114, 114, 114, 255)
  BLACK_TRANSLUCENT = rl.Color(0, 0, 0, 166)
  WHITE_TRANSLUCENT = rl.Color(255, 255, 255, 200)
  BORDER_TRANSLUCENT = rl.Color(255, 255, 255, 75)
  HEADER_GRADIENT_START = rl.Color(0, 0, 0, 114)
  HEADER_GRADIENT_END = rl.BLANK


UI_CONFIG = UIConfig()
FONT_SIZES = FontSizes()
COLORS = Colors()


# Normalized glyph outlines on the same 132-unit grid as the V10 lettering.
# Pairs are line endpoints. Six values specify two cubic handles and an endpoint.
# Interior corners and terminals are rounded in design coordinates before rasterizing.
_LETTERS = (
  ((-1.05,-7.05), (1.05,-7.05), (1.05,2.32), (1.05,4.25,2.30,4.95,4.85,4.95),
   (20,4.95), (20,7.05), (4.85,7.05), (1.06,7.05,-1.05,5.58,-1.05,2.32)),
  ((32.95,-7.05), (48,-7.05), (48,-4.95), (32.95,-4.95),
   (30.28,-4.95,29.05,-3.97,29.05,-1.70), (29.05,-1.02), (45,-1.02), (45,1.02), (29.05,1.02),
   (29.05,1.70), (29.05,3.97,30.28,4.95,32.95,4.95), (48,4.95), (48,7.05), (32.95,7.05),
   (29.12,7.05,26.95,5.15,26.95,1.70), (26.95,-1.70), (26.95,-5.15,29.12,-7.05,32.95,-7.05)),
  ((53.50,-7.05), (57.18,-7.05), (65,-1.31), (72.82,-7.05), (76.50,-7.05), (66.84,0),
   (76.50,7.05), (72.82,7.05), (65,1.31), (57.18,7.05), (53.50,7.05), (63.16,0)),
  ((81.95,-7.05), (84.05,-7.05), (84.05,1.30), (84.05,4.10,85.98,4.95,89.80,4.95),
   (96.20,4.95), (100.02,4.95,101.95,4.10,101.95,1.30), (101.95,-7.05), (104.05,-7.05),
   (104.05,1.30), (104.05,5.51,101.20,7.05,96.20,7.05), (89.80,7.05),
   (84.80,7.05,81.95,5.51,81.95,1.30)),
  ((116.65,-7.05), (132,-7.05), (132,-4.95), (116.65,-4.95),
   (114.45,-4.95,113.10,-4.37,113.10,-3.00), (113.10,-1.63,114.45,-1.04,116.65,-1.04),
   (127.35,-1.04), (131.00,-1.04,133.05,.43,133.05,3.00), (133.05,5.57,131.00,7.05,127.35,7.05),
   (112,7.05), (112,4.95), (127.35,4.95), (129.55,4.95,130.90,4.37,130.90,3.00),
   (130.90,1.63,129.55,1.04,127.35,1.04), (116.65,1.04),
   (113.00,1.04,110.95,-.43,110.95,-3.00), (110.95,-5.57,113.00,-7.05,116.65,-7.05)),
)


def _rounded_glyph(path, radius=.28):
  # Ease only the straight-line corners. Leave the existing curves and spacing intact.
  edges = []
  for j, vertex in enumerate(path):
    prev, nxt = path[j - 1], path[(j + 1) % len(path)]
    if len(vertex) != 2 or len(nxt) != 2:
      edges.append(vertex)
      continue
    def inset(p):
      x, y = p[-2] - vertex[0], p[-1] - vertex[1]
      k = min(.35, radius / max(1e-9, math.hypot(x, y)))
      return (vertex[0] + k * x, vertex[1] + k * y)
    edges.append(inset(prev))
    edges.append((*vertex, *inset(nxt)))
  return tuple(edges)


def _oval(rx, ry):
  # Each arc uses the ellipse equation directly. No polygon or stroked joins.
  return ((0, -ry), ('arc', rx, ry, 0, ry), ('arc', -rx, ry, 0, -ry))


def _badge_paths():
  # A single silhouette with two openings. The inner L meets the rim on a
  # tangent at all four junctions, including the tight inside bend on the right.
  rx, ry = 166.5, 116.91

  def top(x):
    return x, -ry * math.sqrt(1 - (x / rx)**2)

  def right(y):
    return rx * math.sqrt(1 - (y / ry)**2), y

  def slope_x(x):
    return -ry**2 * x / (rx**2 * top(x)[1])

  def slope_y(y):
    return -rx**2 * y / (ry**2 * right(y)[0])

  a, b = top(38), right(14)
  upper = (a, ('arc', rx, ry, *b),
           (b[0] + 4*slope_y(14), 18, 163, 19, 158, 19), (-42, 19),
           (-64, 19, -52 - 16*79/101, 9, -52, -7), (27, -108),
           (27 + 4.25*79/101, -112.25, 33, a[1] - 5*slope_x(38), *a))

  a, b = top(6), right(39)
  lower = (a, (12, a[1] + 6*slope_x(6), 8.3 + 5*76.3/97.65, -115.15, 8.3, -110.15),
           (-68, -12.5), (-68 - 28*76.3/97.65, 15.5, -78, 35, -45, 35), (152, 35),
           (157.6, 35, b[0] - 2.25*slope_y(39), 36.75, *b),
           ('arc', rx, ry, 0, ry), ('arc', -rx, ry, 0, -ry), ('arc', rx, ry, *a))
  return ((1, _oval(175.5, 125.91)), (-1, upper), (-1, lower))


_MARKS = {
  'word': tuple((1, _rounded_glyph(p)) for p in _LETTERS),
  'badge': _badge_paths(),
  'halo': ((1, _oval(182.5, 132.91)), (-1, _oval(159.5, 109.91))),
}


def _signature_mask(kind, width, height, scale):
  """Compute one continuous coverage mask per size before applying color or fade."""
  import numpy as np
  steps = 32
  sample_y = ((np.arange(height * steps) + .5) / steps - height / 2) / scale
  indices, weights = [], []
  t = np.linspace(0., 1., 129)
  u = 1 - t
  basis = {4: np.stack((u*u, 2*t*u, t*t), axis=1),
           6: np.stack((u**3, 3*t*u*u, 3*t*t*u, t**3), axis=1)}

  def scan(xs, ys, winding, arc=None):
    if ys[0] == ys[-1]:
      return
    if ys[0] > ys[-1]:
      xs, ys = xs[::-1], ys[::-1]
    else:
      winding = -winding
    low, high = np.searchsorted(sample_y, (ys[0], ys[-1]))
    if high <= low:
      return
    yy = sample_y[low:high]
    if arc is not None:
      rx, ry = arc
      x = rx * np.sqrt(np.maximum(0., 1 - (yy / ry)**2))
    else:
      x = np.interp(yy, ys, xs)
    if kind == 'word':
      x -= 66. + .17 * yy
    x = np.clip(width / 2 + scale * x, 0., width - 1.001)
    col = x.astype(np.int32)
    frac = x - col
    idx = (np.arange(low, high) // steps) * width + col
    indices.extend((idx, idx + 1))
    weights.extend((winding * (1 - frac), winding * frac))

  for polarity, path in _MARKS[kind]:
    start = path[-1][-2:]
    for edge in path:
      end = edge[-2:]
      if len(edge) in (4, 6):
        points = np.asarray(start + edge).reshape(-1, 2)
        xs, ys = (basis[len(edge)] @ points).T
        # Split only at vertical extrema so the inverse y -> x is single-valued.
        cuts = np.flatnonzero(np.diff(np.sign(np.diff(ys)))) + 1
        j = 0
        for k in (*cuts, len(ys) - 1):
          scan(xs[j:k+1], ys[j:k+1], polarity)
          j = k
      elif start[1] != end[1]:
        scan((start[0], end[0]), (start[1], end[1]), polarity, edge[1:3] if edge[0] == 'arc' else None)
      start = end

  delta = np.bincount(np.concatenate(indices), np.concatenate(weights), minlength=width * height)
  a = np.cumsum(delta.reshape(height, width), axis=1) / steps
  # A narrow reconstruction filter softens the last pixel without blurring the counters.
  soften = .055 if kind != 'word' else min(.055, max(0., (scale * 132 - 100) * .00022))
  if soften:
    for axis in (0, 1):
      a = (1 - 2*soften)*a + soften*(np.roll(a, 1, axis) + np.roll(a, -1, axis))
  return np.clip(np.rint(a * 255), 0, 255).astype(np.uint8)


_SIGNATURE_BOUNDS = {
  # Nominal pixel width and padded half extents in design space
  'word': (132, 69, 7.1), 'badge': (342, 183, 133), 'halo': (342, 183, 133),
  'sweep': (260, 130, 6), 'left': (96, 48, 2), 'right': (96, 48, 2),
  'active-left': (132, 66, 19), 'active-right': (132, 66, 19), 'active-rule': (270, 135, 18)
}


def _accent_mask(kind, width, height, scale):
  """Sample the full intensity ramp so there are no seams along the light strips."""
  import numpy as np
  x = (np.arange(width) + .5 - width / 2) / scale
  y = np.abs(np.arange(height) + .5 - height / 2)[:, None]
  if kind.startswith('active-'):
    # Density is calculated once per resolution. Only the tint changes at night.
    v = y / scale
    if kind == 'active-rule':
      reach = np.clip((135. - np.abs(x)) / 19., 0., 1.)
      weight = 2.15
    else:
      u = np.clip(.5 + (x if kind == 'active-left' else -x) / 132., 0., 1.)
      reach = (1. - (1. - u)**1.6) * np.clip((1. - u) * 28., 0., 1.)
      weight = 1.35 + 2.45 * u
    core = np.clip((weight - v) * scale + .5, 0., 1.)
    shoulder = .46 * np.exp(-.5 * (v / (weight + 1.5))**2)
    return np.clip(np.rint(255. * reach * (core + (1. - core) * shoulder)), 0, 255).astype(np.uint8)
  if kind == 'sweep':
    # Moving blue highlight below the introductory wordmark.
    u = np.minimum(1., np.abs(x) / 130.)
    v = y / scale
    core = np.exp(-3.9*u*u - .38*v*v)
    glow = np.exp(-1.9*u*u - .11*v*v)
    a = (.67*core + .33*glow) * (1 - u*u)
  else:
    # Champagne lines extend from the wordmark with a soft outer fade.
    taper = np.clip(.5 + (x if kind == 'left' else -x) / 96., 0., 1.)
    h = np.clip(1.25*scale + .5 - y, 0., 1.)
    a = h * taper * np.clip((48 - np.abs(x))*scale + .5, 0., 1.)
  return np.clip(np.rint(255 * a), 0, 255).astype(np.uint8)


def _pixel_ratio():
  # Use the actual framebuffer when the window spans multiple pixels per point.
  ratio = float(getattr(gui_app, '_scale', 1.0))
  if not .05 <= ratio <= 4:
    ratio = 1.
  try:
    sw, sh = rl.get_screen_width(), rl.get_screen_height()
    rw, rh = rl.get_render_width(), rl.get_render_height()
    if all(isinstance(n, int) and n > 0 for n in (sw, sh, rw, rh)):
      if 1.01 < rw / sw <= 4 and abs(rw / sw - rh / sh) < .01:
        ratio *= rw / sw
  except (AttributeError, TypeError, RuntimeError):
    pass
  return min(ratio, 4.)


_signature_disabled = False


def _signature_draw(kind, center, logical_scale, color):
  # A failed graphics upload must not interrupt the speed, monitoring or alert layers.
  global _signature_disabled
  if _signature_disabled:
    return
  try:
    _draw_tinted_texture(kind, center, logical_scale, color)
  except Exception as error:
    _signature_disabled = True
    print('Lexus lettering unavailable', type(error).__name__, str(error), flush=True)


def _draw_tinted_texture(kind, center, logical_scale, color):
  # Share the app's texture lifetime. Color and fade are applied only at draw time.
  if logical_scale <= 0 or color.a == 0:
    return
  ratio = _pixel_ratio()
  units, half_w, half_h = _SIGNATURE_BOUNDS[kind]
  pixels = max(1, round(logical_scale * ratio * units))
  scale = pixels / units
  w = 2 * (math.ceil(half_w * scale) + 2)
  h = 2 * (math.ceil(half_h * scale) + 2)
  key = f'lexuspilot/ice4/{kind}/{pixels}'
  cache = gui_app._textures
  texture = cache.get(key)
  if texture is None:
    import numpy as np
    rgba = np.full((h, w, 4), 255, dtype=np.uint8)
    mask = _signature_mask if kind in _MARKS else _accent_mask
    rgba[:, :, 3] = mask(kind, w, h, scale)
    texture = rl.load_texture_from_image(rl.Image(None, w, h, 1, rl.PixelFormat.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8))
    if getattr(texture, 'id', None) == 0:
      raise RuntimeError('Could not allocate a logo texture')
    try:
      rl.update_texture(texture, rgba)
      rl.set_texture_filter(texture, rl.TextureFilter.TEXTURE_FILTER_BILINEAR)
      rl.set_texture_wrap(texture, rl.TextureWrap.TEXTURE_WRAP_CLAMP)
    except Exception:
      rl.unload_texture(texture)
      raise
    cache[key] = texture
  # A 1:1 source-to-display mapping prevents a second resample on fractional Mac scales.
  left = (round(center.x * ratio) - w // 2) / ratio
  top = (round(center.y * ratio) - h // 2) / ratio
  rl.draw_texture_pro(texture, rl.Rectangle(0, 0, w, h), rl.Rectangle(left, top, w / ratio, h / ratio),
                      rl.Vector2(0, 0), 0., color)
  return w, h, ratio


def draw_signature(point, x, y, width, scale, color):
  _signature_draw('word', point(x, y), width * scale / 132, color)


def draw_emblem(point, x, y, scale, color, halo):
  center = point(x, y)
  _signature_draw('halo', center, scale, halo)
  _signature_draw('badge', center, scale, color)



def draw_sweep(point, x, y, scale, color):
  _signature_draw('sweep', point(x, y), scale, color)


def draw_side_accents(point, cx, y, scale, night):
  tint = rl.Color(249, 211, 155, round(200 - 108 * night))
  _signature_draw('left', point(cx - 211, y), scale, tint)
  _signature_draw('right', point(cx + 211, y), scale, tint)


def draw_active_accents(cx, cy, width, scale, night):
  """Stationary tapered light strips and a fine rule beneath the mark."""
  gap = 24. * scale
  reach = 132. * scale
  offset = width * .5 + gap + reach * .5
  baseline = cy + 35. * scale
  tint = rl.Color(74, 200, 251, round(255 - 64 * night))
  for direction, kind in ((-1, 'active-left'), (1, 'active-right')):
    _signature_draw(kind, rl.Vector2(cx + direction * offset, cy), scale, tint)
  _signature_draw('active-rule', rl.Vector2(cx, baseline), width / 270., tint)
  # A failed texture upload must not suppress the engagement signal.
  if _signature_disabled:
    for direction in (-1, 1):
      left = cx + direction * (width * .5 + gap)
      rl.draw_line_ex(rl.Vector2(left, cy), rl.Vector2(left + direction * reach, cy), 6. * scale, tint)
    rl.draw_line_ex(rl.Vector2(cx - width * .5, baseline), rl.Vector2(cx + width * .5, baseline), 4. * scale, tint)


class HudRenderer(Widget):
  def __init__(self):
    super().__init__()
    """Initialize the HUD renderer."""
    self.is_cruise_set: bool = False
    self.is_cruise_available: bool = True
    self.set_speed: float = SET_SPEED_NA
    self.speed: float = 0.0
    self.lexus_active = False
    self._shown_speed = None
    self._speed_time = 0.
    self._last_metric = None
    self.v_ego_cluster_seen: bool = False

    self._font_semi_bold: rl.Font = gui_app.font(FontWeight.SEMI_BOLD)
    self._font_bold: rl.Font = gui_app.font(FontWeight.BOLD)
    self._font_medium: rl.Font = gui_app.font(FontWeight.MEDIUM)

  def _update_state(self) -> None:
    """Update HUD state based on car state and controls state."""
    sm = ui_state.sm
    if not ui_state.received_since_started("carState"):
      self.is_cruise_set = False
      self.set_speed = SET_SPEED_NA
      self.speed = 0.0
      return

    car_state = sm['carState']

    self.set_speed = car_state.vCruiseCluster
    self.is_cruise_set = 0 < self.set_speed < SET_SPEED_NA
    self.is_cruise_available = self.set_speed != -1

    if self.is_cruise_set and not ui_state.is_metric:
      self.set_speed *= KM_TO_MILE

    v_ego_cluster = car_state.vEgoCluster
    self.v_ego_cluster_seen = self.v_ego_cluster_seen or v_ego_cluster != 0.0
    v_ego = v_ego_cluster if self.v_ego_cluster_seen else car_state.vEgo
    speed_conversion = CV.MS_TO_KPH if ui_state.is_metric else CV.MS_TO_MPH
    self.speed = max(0.0, v_ego * speed_conversion)

  def _render(self, rect: rl.Rectangle) -> None:
    if display.enabled and rect.width > 0 and rect.height > 0:
      try:
        self._render_ice(rect)
        return
      except Exception as error:
        display.fault(error)
    self._shown_speed = None
    self._render_stock(rect)

  def _read_speed(self, now):
    # Hysteresis applies only to the drawn number, never to the vehicle data.
    speed = self.speed
    if (self._shown_speed is None or self._last_metric != ui_state.is_metric or
        not 0 <= now - self._speed_time <= .5 or speed < 2 or abs(speed - self._shown_speed) >= .70):
      self._shown_speed = math.floor(speed + .5)
    self._last_metric, self._speed_time = ui_state.is_metric, now
    return str(self._shown_speed)

  def _render_ice(self, r):
    s = min(r.width / 2100, r.height / 1020)
    style = getattr(display, 'style', 'Ice')
    medium = self._font_medium
    normal = gui_app.font(FontWeight.NORMAL)
    unit = 'KM/H' if ui_state.is_metric else 'MPH'
    digits = self._read_speed(time.monotonic())
    val = str(round(self.set_speed)) if self.is_cruise_set else CRUISE_DISABLED_CHAR
    if s <= 0:
      return
    night = display.mix
    scale = s
    def brand(x, y, nominal, color):
      # Same 2160 x 1080 design grid as the V10 wordmark, including when the sidebar is open.
      k = min(r.width / 2160, r.height / 1080)
      ox = r.x + (r.width - 2160 * k) / 2
      oy = r.y + (r.height - 1080 * k) / 2
      draw_signature(lambda a, b: rl.Vector2(ox + k * a, oy + k * b), x, y, nominal, k, color)
      if self.lexus_active:
        draw_active_accents(ox + k * x, oy + k * y, nominal * k, k, night)

    white = rl.Color(round(255-49*night),round(255-36*night),round(255-22*night),255)
    muted = rl.Color(200,219,234,255)
    width = r.width/scale
    def pt(x,y):
      return rl.Vector2(r.x+x*scale,r.y+y*scale)
    def rect(x,y,a,b):
      return rl.Rectangle(r.x+x*scale,r.y+y*scale,a*scale,b*scale)
    def box(x,y,a,b,c,rad=1):
      rl.draw_rectangle_rounded(rect(x,y,a,b),rad,16,c)
    def line(x,y,u,v,t,c):
      rl.draw_line_ex(pt(x,y),pt(u,v),t*scale,c)
    def label(text,x,y,size,font=normal,color=white,align=.5):
      size=round(size*scale)
      dim=measure_text_cached(font,text,size)
      pos=pt(x,y)
      if (size>=60*scale or text=="S E T"):
        rl.draw_text_ex(font,text,rl.Vector2(pos.x-dim.x*align+2*scale,pos.y-dim.y/2+4*scale),size,0,rl.Color(0,4,10,156))
      rl.draw_text_ex(font,text,rl.Vector2(pos.x-dim.x*align,pos.y-dim.y/2),size,0,color)
      return dim.x/scale
    rl.draw_rectangle_gradient_v(int(r.x),int(r.y),int(r.width),int(390*scale),
                                 rl.Color(3,12,24,233),rl.BLANK)

    if style != 'Centered':
      # Two fixed columns. Fit longer values into the same width without truncation.
      def number(text,cx,pitch,y,size,font):
        factor=min(1.,2/len(text))
        for i,char in enumerate(reversed(text)):
          label(char,cx+pitch*(1-(i+.5)*factor),y,round(size*factor),font)
      accent=rl.Color(151,228,255,round(250-72*night))
      silver=rl.Color(222,239,251,round(224-110*night))
      warm=rl.Color(252,219,166,round(250-70*night))
      if style=='Ice':
        number(digits,151,94,126,150,medium)
        label(unit,261,166,33,medium,muted,0)
        if self.is_cruise_available:
          line(393,89,377,183,2.5,silver)
          label('SET',474,91,30,medium,accent)
          number(val,474,48,155,73,normal)
        # Tapered light signature, independent of vehicle speed.
        for j in range(20):
          a=round((1-j/20)**1.65*(205-115*night))
          line(66+22*j,217,88+22*j,217,3,rl.Color(116,222,255,a))
        # Ice: champagne signature and fine tapered side accents.
        brand(1080,89,270,rl.Color(249,224,186,round(249-112*night)))
        if not self.lexus_active:
          draw_side_accents(pt, width/2, 86, scale, night)
      elif style=='Graphite':
        box(45,43,397,184,rl.Color(169,212,239,99),.36)
        box(47,45,393,180,rl.Color(6,17,30,239),.35)
        number(digits,164,89,115,134,medium)
        label(' '.join(unit),164,193,28,medium,muted)
        line(281,77,281,191,2,rl.Color(144,185,218,112))
        if self.is_cruise_available:
          label('S E T',359,96,25,medium,accent)
          number(val,359,49,159,74,medium)
        brand(1080,85,208,silver)
      elif style=='Champagne':
        number(digits,145,90,109,142,normal)
        label(unit,249,147,32,medium,muted,0)
        if self.is_cruise_available:
          line(69,189,331,189,2,rl.Color(238,207,154,150))
          label('S E T',72,236,30,medium,warm,0)
          number(val,221,43,234,64,medium)
        brand(1080,86,235,warm)
        if not self.lexus_active:
          for sign in (-1,1):
            line(width/2+sign*152,83,width/2+sign*232,83,2,rl.Color(255,221,166,120))
      else:
        number(digits,157,96,128,150,medium)
        label(unit,275,171,34,medium,muted,0)
        if self.is_cruise_available:
          line(413,74,413,185,2,rl.Color(205,229,255,120))
          label('S E T',507,88,28,medium,rl.Color(146,224,255,255))
          number(val,507,46,154,70,normal)
        brand(1080,92,230,rl.Color(228,241,253,round(245-146*night)))
        if not self.lexus_active:
          for sign in (-1,1):
            line(width/2+sign*129,90,width/2+sign*198,90,2,rl.Color(164,206,238,round(160-124*night)))
    else:
      label(digits,width/2,125,175,medium)
      label(' '.join(unit),width/2,252,34,medium,muted)
      if self.lexus_active:
        # Centered has no wordmark. Frame its units instead.
        draw_active_accents(r.x + r.width / 2., r.y + 252 * scale, 185. * scale, scale, night)
      else:
        for sign in (-1,1):
          line(width/2+sign*102,252,width/2+sign*182,252,3,rl.Color(146,224,255,255))
      if self.is_cruise_available:
        label('S E T',77,84,32,medium,rl.Color(146,224,255,255),0)
        label(val,73,178,94,normal,white,0)

  def _render_stock(self, rect: rl.Rectangle) -> None:
    """Render HUD elements to the screen."""
    # Draw the header background
    rl.draw_rectangle_gradient_v(
      int(rect.x),
      int(rect.y),
      int(rect.width),
      UI_CONFIG.header_height,
      COLORS.HEADER_GRADIENT_START,
      COLORS.HEADER_GRADIENT_END,
    )

    if self.is_cruise_available:
      self._draw_set_speed(rect)

    self._draw_current_speed(rect)

  def _draw_set_speed(self, rect: rl.Rectangle) -> None:
    """Draw the MAX speed indicator box."""
    set_speed_width = UI_CONFIG.set_speed_width_metric if ui_state.is_metric else UI_CONFIG.set_speed_width_imperial
    x = rect.x + 60 + (UI_CONFIG.set_speed_width_imperial - set_speed_width) // 2
    y = rect.y + 45

    set_speed_rect = rl.Rectangle(x, y, set_speed_width, UI_CONFIG.set_speed_height)
    rl.draw_rectangle_rounded(set_speed_rect, 0.35, 10, COLORS.BLACK_TRANSLUCENT)
    rl.draw_rectangle_rounded_lines_ex(set_speed_rect, 0.35, 10, 6, COLORS.BORDER_TRANSLUCENT)

    max_color = COLORS.GREY
    set_speed_color = COLORS.DARK_GREY
    if self.is_cruise_set:
      set_speed_color = COLORS.WHITE
      if ui_state.status == UIStatus.ENGAGED:
        max_color = COLORS.ENGAGED
      elif ui_state.status == UIStatus.DISENGAGED:
        max_color = COLORS.DISENGAGED
      elif ui_state.status == UIStatus.OVERRIDE:
        max_color = COLORS.OVERRIDE

    max_text = tr("MAX")
    max_text_width = measure_text_cached(self._font_semi_bold, max_text, FONT_SIZES.max_speed).x
    rl.draw_text_ex(
      self._font_semi_bold,
      max_text,
      rl.Vector2(x + (set_speed_width - max_text_width) / 2, y + 27),
      FONT_SIZES.max_speed,
      0,
      max_color,
    )

    set_speed_text = CRUISE_DISABLED_CHAR if not self.is_cruise_set else str(round(self.set_speed))
    speed_text_width = measure_text_cached(self._font_bold, set_speed_text, FONT_SIZES.set_speed).x
    rl.draw_text_ex(
      self._font_bold,
      set_speed_text,
      rl.Vector2(x + (set_speed_width - speed_text_width) / 2, y + 77),
      FONT_SIZES.set_speed,
      0,
      set_speed_color,
    )

  def _draw_current_speed(self, rect: rl.Rectangle) -> None:
    """Draw the current vehicle speed and unit."""
    speed_text = str(round(self.speed))
    speed_text_size = measure_text_cached(self._font_bold, speed_text, FONT_SIZES.current_speed)
    speed_pos = rl.Vector2(rect.x + rect.width / 2 - speed_text_size.x / 2, 180 - speed_text_size.y / 2)
    rl.draw_text_ex(self._font_bold, speed_text, speed_pos, FONT_SIZES.current_speed, 0, COLORS.WHITE)

    unit_text = tr("km/h") if ui_state.is_metric else tr("mph")
    unit_text_size = measure_text_cached(self._font_medium, unit_text, FONT_SIZES.speed_unit)
    unit_pos = rl.Vector2(rect.x + rect.width / 2 - unit_text_size.x / 2, 290 - unit_text_size.y / 2)
    rl.draw_text_ex(self._font_medium, unit_text, unit_pos, FONT_SIZES.speed_unit, 0, COLORS.WHITE_TRANSLUCENT)
