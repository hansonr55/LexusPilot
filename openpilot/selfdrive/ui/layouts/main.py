import raylib_nb as rl
from enum import IntEnum
import openpilot.cereal.messaging as messaging
from openpilot.system.ui.lib.application import gui_app
from openpilot.system.ui.widgets import Widget
from openpilot.selfdrive.ui.layouts.sidebar import Sidebar, SIDEBAR_WIDTH
from openpilot.selfdrive.ui.layouts.home import HomeLayout
from openpilot.selfdrive.ui.layouts.settings.settings import SettingsLayout, PanelType
from openpilot.selfdrive.ui.onroad.augmented_road_view import AugmentedRoadView
from openpilot.selfdrive.ui.ui_state import device, ui_state
from openpilot.selfdrive.ui.layouts.onboarding import OnboardingWindow
from openpilot.selfdrive.ui.body.layouts.onroad import BodyLayout


class MainState(IntEnum):
  HOME = 0
  SETTINGS = 1
  ONROAD = 2


class MainLayout(Widget):
  def __init__(self):
    super().__init__()

    self._pm = messaging.PubMaster(['bookmarkButton', 'userBookmark'])

    self._sidebar = Sidebar()
    self._current_mode = MainState.HOME
    self._prev_onroad = False

    # Initialize layouts
    self._home_layout = HomeLayout()
    self._home_body_layout = BodyLayout()
    self._settings_layout = SettingsLayout()
    self._layouts: dict[MainState, Widget] = {
      MainState.HOME: self._home_layout,
      MainState.SETTINGS: self._settings_layout,
      MainState.ONROAD: AugmentedRoadView(),
    }

    self._sidebar_rect = rl.Rectangle(0, 0, 0, 0)
    self._content_rect = rl.Rectangle(0, 0, 0, 0)

    # Set callbacks
    self._setup_callbacks()

    gui_app.push_widget(self)

    # Start onboarding if terms or training not completed, make sure to push after self
    self._onboarding_window = OnboardingWindow()
    if not self._onboarding_window.completed:
      gui_app.push_widget(self._onboarding_window)

  def _render(self, _):
    self._handle_onroad_transition()
    # Consume an exit tap before any of the Home screen buttons can use it.
    if getattr(self, '_preview_visible', False):
      if self._current_mode == MainState.HOME and not ui_state.started and not ui_state.ignition:
        if any(ev.left_pressed for ev in gui_app.mouse_events):
          import os
          from pathlib import Path
          root = Path('/dev/shm') / ('lexus-parked-' + str(os.getuid()))
          try:
            if root.is_dir() and not root.is_symlink() and root.stat().st_uid == os.getuid():
              (root / 'cancel').touch()
          except OSError:
            pass
          self._preview_visible = False
          return
      self._preview_visible = False
    self._render_main_content()
    if self._current_mode == MainState.HOME and not ui_state.ignition and not ui_state.started:
      self._preview_visible = _parked_preview(self)

  def _setup_callbacks(self):
    self._sidebar.set_callbacks(on_settings=self._on_settings_clicked,
                                on_flag=self._on_bookmark_clicked,
                                open_settings=lambda: self.open_settings(PanelType.TOGGLES))
    self._home_layout._setup_widget.set_open_settings_callback(lambda: self.open_settings(PanelType.FIREHOSE))
    self._settings_layout.set_callbacks(on_close=self._set_mode_for_state)

    for layout in (self._layouts[MainState.ONROAD], self._home_body_layout):
      layout.set_click_callback(self._on_onroad_clicked)

    device.add_interactive_timeout_callback(self._set_mode_for_state)
    ui_state.add_on_body_changed_callbacks(self._on_body_changed)

  def _update_layout_rects(self):
    self._sidebar_rect = rl.Rectangle(self._rect.x, self._rect.y, SIDEBAR_WIDTH, self._rect.height)

    x_offset = SIDEBAR_WIDTH if self._sidebar.is_visible else 0
    self._content_rect = rl.Rectangle(self._rect.x + x_offset, self._rect.y, self._rect.width - x_offset, self._rect.height)

  def _handle_onroad_transition(self):
    if ui_state.started != self._prev_onroad:
      self._prev_onroad = ui_state.started

      self._set_mode_for_state()

  def _set_mode_for_state(self):
    # Don't go onroad if body, home is onroad
    if ui_state.is_body:
      self._set_current_layout(MainState.HOME)
      self._sidebar.set_visible(not ui_state.ignition)
      return

    if ui_state.started:
      # Don't hide sidebar from interactive timeout
      if self._current_mode != MainState.ONROAD:
        self._sidebar.set_visible(False)
      self._set_current_layout(MainState.ONROAD)
    else:
      self._set_current_layout(MainState.HOME)
      self._sidebar.set_visible(True)

  def _set_current_layout(self, layout: MainState):
    if layout != self._current_mode:
      self._layouts[self._current_mode].hide_event()
      self._current_mode = layout
      self._layouts[self._current_mode].show_event()

  def open_settings(self, panel_type: PanelType):
    self._settings_layout.set_current_panel(panel_type)
    self._set_current_layout(MainState.SETTINGS)
    self._sidebar.set_visible(False)

  def _on_settings_clicked(self):
    self.open_settings(PanelType.DEVICE)

  def _on_bookmark_clicked(self):
    for service in ('bookmarkButton', 'userBookmark'):
      msg = messaging.new_message(service, valid=True)
      self._pm.send(service, msg)

  def _on_onroad_clicked(self):
    self._sidebar.set_visible(not self._sidebar.is_visible)

  def _on_body_changed(self):
    self._layouts[MainState.HOME] = self._home_body_layout if ui_state.is_body else self._home_layout
    self._set_mode_for_state()

  def _render_main_content(self):
    # Render sidebar
    if self._sidebar.is_visible:
      self._sidebar.render(self._sidebar_rect)

    content_rect = self._content_rect if self._sidebar.is_visible else self._rect
    self._layouts[self._current_mode].render(content_rect)


def _parked_preview(layout):
  """Draw only a fresh private frame while the standard off-road Home screen is awake."""
  # No filesystem access from the on-road layout.
  if layout._current_mode != MainState.HOME or ui_state.started or ui_state.ignition:
    return False
  import os
  import time
  from pathlib import Path

  root = Path('/dev/shm') / ('lexus-parked-' + str(os.getuid()))
  try:
    if not root.is_dir() or root.is_symlink() or root.stat().st_uid != os.getuid():
      return False
    sm = ui_state.sm
    if not device.awake or ui_state.is_body:
      return False
    if not all(sm.valid[k] and sm.alive[k] for k in ('deviceState', 'pandaStates')):
      return False
    if sm['deviceState'].started or not len(sm['pandaStates']):
      return False
    if any(str(p.pandaType) == 'unknown' or p.ignitionCan or p.ignitionLine for p in sm['pandaStates']):
      return False
    home = layout._home_layout
    if home.alert_count or home.current_state.name != 'HOME' or (root / 'cancel').exists():
      return False
    now = time.monotonic()
    if now - getattr(layout, '_preview_beat', -1) > 0.2:
      (root / 'ready').touch()
      layout._preview_beat = now
    frame = root / 'frame'
    if not frame.is_file() or frame.is_symlink():
      return False
    stamp = frame.stat().st_mtime_ns
    if not 0 <= time.time_ns() - stamp < 900000000:
      return False
    if any(ev.left_pressed for ev in gui_app.mouse_events):
      (root / 'cancel').touch()
      return False
    if stamp != getattr(layout, '_preview_stamp', None):
      import numpy as np
      with frame.open('rb') as f:
        data = f.read(960 * 480 * 4 + 1)
      if len(data) != 960 * 480 * 4:
        return False
      if not hasattr(layout, '_preview_tex'):
        image = rl.Image(None, 960, 480, 1, rl.PixelFormat.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8)
        layout._preview_tex = rl.load_texture_from_image(image)
        rl.set_texture_filter(layout._preview_tex, rl.TextureFilter.TEXTURE_FILTER_BILINEAR)
      rl.update_texture(layout._preview_tex, np.frombuffer(data, dtype=np.uint8).reshape(480, 960, 4).copy())
      layout._preview_stamp = stamp
    rl.draw_texture_pro(layout._preview_tex, rl.Rectangle(0, 0, 960, 480), layout._rect, rl.Vector2(0, 0), 0, rl.WHITE)
    if not (root / 'shown').exists():
      (root / 'shown').touch()
    return True
  except Exception as exc:
    try:
      (root / 'error').write_text(str(exc)[:200])
    except OSError:
      pass
    return False
