# obelisk_term.py
#
# Copyright 2026 simhof
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.
#
# SPDX-License-Identifier: GPL-3.0-or-later

import os
import json
import tempfile

import gi

gi.require_version("Vte", "3.91")

from gi.repository import Adw, GLib, Gdk, Gtk, Vte, Gio
from gi.repository import Pango


class ObTerm(Vte.Terminal):
    __gtype_name__ = "ObTerm"

    _settings = Gio.Settings(schema_id="io.github.srngh.obelisk")

    def __init__(self, db_handler=None, **kwargs):
        super().__init__(**kwargs)
        self.db_handler = db_handler
        # print(self.db_handler.db_path)
        self.style_manager = Adw.StyleManager.get_default()
        self._theme_signal_id = self.style_manager.connect(
            "notify::dark", self.__on_theme_changed
        )
        self.update_colors()
        self.connect("destroy", self.__on_destroy)

        key_controller = Gtk.EventControllerKey.new()
        key_controller.connect("key-pressed", self._on_key_press)
        self.add_controller(key_controller)

        self._settings.connect(
            "changed::terminal-scrollback-lines", self.on_scrollback_lines_changed
        )

        self._settings.connect("changed::terminal-font-size", self.on_font_size_changed)

        self.on_font_size_changed(self._settings, "terminal-font-size")
        self.on_scrollback_lines_changed(self._settings, "terminal-scrollback-lines")

    def __on_theme_changed(self, manager, param):
        self.update_colors()

    def update_colors(self):
        """callback for changing adwaita dark and light colors"""
        is_dark = self.style_manager.get_dark()
        if is_dark:
            bg = self._hex_to_rgba("#1d1d20")
            fg = self._hex_to_rgba("#ffffff")
            palette = [
                "#241f31",
                "#c01c28",
                "#2ec27e",
                "#f5c211",
                "#51a1ff",
                "#9841bb",
                "#0ab9dc",
                "#c0bfbc",
                "#5e5c64",
                "#ed333b",
                "#57e389",
                "#f8e45c",
                "#51a1ff",
                "#c061cb",
                "#4fd2fd",
                "#f6f5f4",
            ]
        else:
            bg = self._hex_to_rgba("#ffffff")
            fg = self._hex_to_rgba("#171421")
            palette = [
                "#241f31",
                "#c01c28",
                "#2ec27e",
                "#e8b504",
                "#1e78e4",
                "#9841bb",
                "#0ab9dc",
                "#c0bfbc",
                "#5e5c64",
                "#ed333b",
                "#4ad67c",
                "#d2be36",
                "#51a1ff",
                "#c061cb",
                "#4fd2fd",
                "#f6f5f4",
            ]
        palette_rgba = [self._hex_to_rgba(hex_color) for hex_color in palette]
        self.set_colors(foreground=fg, background=bg, palette=palette_rgba)

    def __on_destroy(self, widget):
        if self.style_manager and self._theme_signal_id:
            self.style_manager.disconnect(self._theme_signal_id)

    def _hex_to_rgba(self, hex_color):
        rgba = Gdk.RGBA()
        rgba.parse(hex_color)
        return rgba

    def on_scrollback_lines_changed(self, settings, key):
        """callback for changing terminal scrollback lines"""
        new_val = settings.get_int(key)
        self.set_scrollback_lines(new_val)

    def on_font_size_changed(self, settings, key):
        """callback for changing terminal font size"""
        font = self.get_font()
        if font is None:
            font = Pango.FontDescription()
        font_size = settings.get_int(key)
        font.set_size(font_size * Pango.SCALE)
        self.set_font(font)

    def _on_key_press(self, controller, keyval, keycode, state):
        has_ctrl = state & Gdk.ModifierType.CONTROL_MASK
        has_shift = state & Gdk.ModifierType.SHIFT_MASK

        if (
            has_ctrl
            and has_shift
            and keyval
            in [
                Gdk.KEY_V,
                Gdk.KEY_v,
            ]
        ):
            self.paste_clipboard()
            return True
        elif has_ctrl and keyval in [Gdk.KEY_plus]:
            font = self.get_font()
            font_size = font.get_size() / Pango.SCALE
            font_size += 1
            font.set_size(font_size * Pango.SCALE)
            self.set_font(font)
            return True
        elif has_ctrl and keyval in [Gdk.KEY_minus]:
            font = self.get_font()
            font_size = font.get_size() / Pango.SCALE
            font_size -= 1
            font.set_size(font_size * Pango.SCALE)
            self.set_font(font)
            return True
        return False

    def spawn_bash(self, tab_view):
        """
        Spawn a bash shell outside the Flatpak Sandbox

        :param tab_view: The TabView, where the terminal is spawned in
        :type tab_view: Adw.TabView
        """
        page = tab_view.add_page(self)
        page.set_title("local shell")
        self._page = page
        self._tab_view = tab_view

        self.spawn_async(
            Vte.PtyFlags.DEFAULT,
            os.environ["HOME"],
            ["/app/bin/host-spawn", "bash"],
            None,
            GLib.SpawnFlags.DO_NOT_REAP_CHILD,
            None,
            None,
            -1,
            None,
            self.on_terminal_spawn,
            None,
        )

    def spawn_sh(self, tab_view):
        """
        Spawn a shell inside the Flatpak Sandbox

        :param tab_view: The TabView, where the terminal is spawned in
        :type tab_view: Adw.TabView
        """
        page = tab_view.add_page(self)
        page.set_title("local shell")
        self._page = page
        self._tab_view = tab_view

        self.spawn_async(
            Vte.PtyFlags.DEFAULT,
            os.environ["HOME"],
            ["/bin/sh"],
            None,
            GLib.SpawnFlags.DO_NOT_REAP_CHILD,
            None,
            None,
            -1,
            None,
            self.on_terminal_spawn,
            None,
        )

    def spawn_go_ssh_session(self, item, tab_view):
        """
        Spawn a SSH Session with the obelisk SSH Client.

        :param item: The connection item
        :type item: ObTreeNode
        :param tab_view: The TabView, where the terminal is spawned in
        :type tab_view: Adw.TabView
        """
        page = tab_view.add_page(self)
        page.set_title(item.name)
        self._page = page
        self._tab_view = tab_view

        config = self.build_config(item_uuid=item.uuid)

        runtime_dir = os.environ.get("XDG_RUNTIME_DIR", "/tmp")

        fd, temp_path = tempfile.mkstemp(dir=runtime_dir, prefix="ssh_cfg_")

        with os.fdopen(fd, "w") as f:
            json.dump(config, f)

        env = GLib.get_environ()
        env.append(f"SSH_CONFIG_PATH={temp_path}")

        combined_flags = GLib.SpawnFlags.DO_NOT_REAP_CHILD

        self.spawn_async(
            Vte.PtyFlags.DEFAULT,
            None,
            [
                "/app/bin/chroma",
                "--config",
                "/app/bin/.chromaterm.yml",
                "/app/bin/ssh-client",
            ],
            env,
            combined_flags,
            None,
            None,
            -1,
            None,
            self.on_terminal_spawn,
            None,
        )

    def on_terminal_spawn(self, terminal, pid, error, *args):
        """
        Triggered on Terminal spawn.
        """
        if error:
            print(f"error: {error.message}")
        else:
            terminal.connect("child-exited", self.on_command_exited)

    def on_command_exited(self, terminal, exit_code):
        """
        Callback for when the child process exits.
        Closes the tab page where the terminal was spawnd, thus cleaning up the terminal as well.

        :param terminal: The terminal widget calling this method.
        :type terminal: ObTerm
        :param exit_code: Exit Code of the child process
        :type exit_code: int
        """
        if exit_code != 0:
            timeout = 5
            self.feed(f"Closing Terminal in {timeout}s".encode())
            GLib.timeout_add_seconds(timeout, self.close_parent_tab)
        else:
            self.close_parent_tab()

    def close_parent_tab(self):
        """
        Destroy the parent tab.
        Return false, as to not trigger the GLib timeout again.
        """
        self._tab_view.close_page(self._page)
        return False

    def build_config(self, item_uuid):
        """
        Builds the config json object with all recursive lookups.

        :param item: The connections UUID
        :type item: str
        """
        node = self.db_handler.get_item_data(item_uuid)
        auth = self.db_handler.get_matching_auth_data(node.uuid)

        jump_config = None

        # skips jumphost lookup, if parent inherit is checked
        if node.jumphost_uuid is not None and not node.use_parent_jumphost:
            jump_config = self.build_config(item_uuid=node.jumphost_uuid)

        if node.use_parent_jumphost:
            jump_config = self.build_config(item_uuid=node.parent_uuid)

        if not node.is_folder:
            config = {
                "username": auth.username,
                "address": f"{node.address}:{str(node.port)}",
                "password": auth.password,
                "private_key_path": auth.priv_key_file,
                "jump_host": jump_config,
            }
            return config
        else:
            return jump_config
