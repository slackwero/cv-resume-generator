import os
from typing import Any

import reflex as rx
from reflex_base.constants.installer import PackageJson
from reflex_base.plugins.sitemap import SitemapPlugin
from reflex_components_radix.plugin import RadixThemesPlugin

from cv_generator.app.route_table import RouteTablePlugin

# In development, Reflex restarts the backend when a file changes in the project
# folders, except for extensions it knows to ignore. It ignores `.json`, but not the
# `.profile.json.tmp` used for atomic saves nor the PDFs in output/, so every save made
# by the app itself restarted it: the running event died halfway (the "Generate" button
# got stuck) and the wizard open in another tab went back to step 1. What the app
# writes is not code, so those folders are not watched. It is set here because Reflex
# reads the variable after loading this file.
os.environ.setdefault("REFLEX_HOT_RELOAD_EXCLUDE_PATHS", "data:output")

# In development the frontend is Vite, which Reflex starts with a bare `--host`: every
# network interface, so anyone on the same Wi-Fi reached the development server, which
# serves the project's source files. Reflex writes this command into .web/package.json on
# every run, after reading this file, and has no option for it. The production mode (the
# launcher) serves the frontend through the backend, which already listens only on
# 127.0.0.1.
PackageJson.Commands.DEV = "react-router dev --host 127.0.0.1"

# Reflex installs @react-router/fs-routes only to read the route table from the compiled
# pages, and it needs minimatch 10, with an advisory fixed only in 11. RouteTablePlugin,
# below, writes the table instead (cv_generator/app/route_table.py).
PackageJson.DEV_DEPENDENCIES.pop("@react-router/fs-routes", None)

# Reflex pins react-router 8.4.0 (Reflex 0.11.0 too), which has two advisories fixed in
# 8.5.1: GHSA-2rq8-3rm6-2w8f and GHSA-qhgm-jj2j-75wj. @react-router/node and
# @react-router/dev go with the same version. Reflex's REACT_ROUTER_VERSION variable is read
# before this file, so the version is set on its constants, as above. Delete this once
# Reflex pins a version at least this new: tests/test_rxconfig.py fails to say so.
REACT_ROUTER_VERSION = "8.5.3"
PackageJson._react_router_version = REACT_ROUTER_VERSION  # noqa: SLF001 - Reflex has no option for it
PackageJson.DEV_DEPENDENCIES["@react-router/dev"] = REACT_ROUTER_VERSION

# socket.io-client reaches ws through engine.io-client, which asks for ws ~8.21.0 (6.6.8,
# the latest, too), and ws before 8.23.0 has GHSA-37g9-w4hg-h9qr. The browser build uses
# the browser's own WebSocket, not ws, but the lock carried it. Reflex keeps an override in
# reflex.lock/package.json after it leaves this file: once engine.io-client asks for 8.23,
# delete it in both places (tests/test_rxconfig.py fails to say so).
PackageJson.OVERRIDES["ws"] = "^8.23.1"


class LoopbackConfig(rx.Config):
    """The config, with the app's own URLs on 127.0.0.1, never on `localhost`.

    `localhost` may resolve to ::1 first, and another account on this computer can listen
    on ::1 at the same port: the page would load from it, or send it the websocket with the
    profile in it. Reflex writes `localhost` into the default URLs and rewrites them
    whenever a port is set (`reflex run --backend-port`, the launcher's single port), so
    the name is swapped there, after Reflex. Since Reflex 0.11 the frontend's address is
    no longer a default `deploy_url` but the `frontend_url` property, which falls back to
    `localhost`: it gets the same swap.
    """

    def _replace_defaults(self, **kwargs: Any) -> None:  # noqa: ANN401 - Reflex's own signature
        super()._replace_defaults(**kwargs)
        self.api_url = self.api_url.replace("://localhost:", "://127.0.0.1:")
        if self.deploy_url:
            self.deploy_url = self.deploy_url.replace("://localhost:", "://127.0.0.1:")

    @property
    def frontend_url(self) -> str:
        return super().frontend_url.replace("://localhost:", "://127.0.0.1:")


config = LoopbackConfig(
    app_name="cv_generator",
    app_module_import="cv_generator.app.app",
    # The world is black glass: light mode was dropped by explicit decision on
    # 2026-09-20. Keeping it that way takes THREE pieces, and none is enough alone:
    #
    #   1. `default_color_mode` (here). It is Reflex's own system and what writes the
    #      class Radix reads to choose a palette. It came as "system", so the interface
    #      followed the operating system no matter what the theme asked for.
    #
    #   2. The theme's `appearance` (further down). It fixes the Radix palette.
    #
    #   3. The <head> script, in cv_generator/app/app.py. It is what wins over a value
    #      already saved in `localStorage`, because Reflex's own reset lives inside
    #      `if (isDevMode)` and NEVER runs in production.
    #
    # With only the second one, everything without an explicit background was drawn light:
    # the bar and the rows came out black because they have their own background, and the rest white.
    default_color_mode="dark",
    # Reflex listens on every network interface by default, and this app has no login:
    # anyone on the same Wi-Fi could read and change the profile. It is a one-person tool,
    # so the backend answers only this computer.
    backend_host="127.0.0.1",
    # It is a personal tool, not a Reflex showcase.
    show_built_with_reflex=False,
    # Reflex reports every run to PostHog by default: the system, the CPU, the memory, the
    # versions. What runs on this computer stays on it.
    telemetry_enabled=False,
    plugins=[
        RadixThemesPlugin(
            # The amber accent and zero radius align what is still Radix's (checkboxes,
            # radios, dialogs) with the rest of the scheme.
            #
            # `has_background=False` lets `html` paint the floor from style.css, not Radix.
            # It is the dark mode safety net: if the theme class ever resolved to light, the
            # worst that happens is that a Radix control keeps its light palette, not that a
            # white layer covers the whole black glass.
            #
            # The floor is painted by `html` and NOT `body`, on purpose: a `body` with its own
            # background covered its `::before`, and with it the silkscreen pattern. It is
            # explained in assets/style.css, where it is decided.
            theme=rx.theme(
                appearance="dark",
                accent_color="amber",
                gray_color="sand",
                radius="none",
                has_background=False,
            ),
        ),
        RouteTablePlugin(),
    ],
    # Single-user local app: it does not need a sitemap.
    disable_plugins=[SitemapPlugin],
)
