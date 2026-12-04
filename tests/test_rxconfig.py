import copy
import json
import re
from pathlib import Path

import pytest

import rxconfig


def test_reflex_sends_no_telemetry() -> None:
    """Reflex reports every run to PostHog unless told not to: the system, the CPU, the
    memory, the versions. A tool that runs on one person's computer keeps that there."""
    assert rxconfig.config.telemetry_enabled is False


def test_the_development_frontend_listens_only_on_this_computer() -> None:
    """Reflex starts Vite with a bare `--host`, every network interface: anyone on the same
    Wi-Fi reached the development server, which serves the project's source files."""
    from reflex_base.constants.installer import PackageJson

    assert rxconfig.config.backend_host == "127.0.0.1"
    assert PackageJson.Commands.DEV == "react-router dev --host 127.0.0.1"


def test_the_page_talks_to_the_backend_on_127_0_0_1() -> None:
    """`localhost` may resolve to ::1 first, where another account on this computer can
    listen on the same port and receive the page's websocket, with the profile in it."""
    config = rxconfig.config

    assert config.api_url.startswith("http://127.0.0.1:")
    assert config.deploy_url is not None
    assert config.deploy_url.startswith("http://127.0.0.1:")


def test_a_port_set_on_the_command_line_keeps_127_0_0_1() -> None:
    """`reflex run --backend-port` and the launcher's single port rewrite the URLs."""
    config = copy.copy(rxconfig.config)

    config._replace_defaults(backend_port=8100, frontend_port=3100)  # noqa: SLF001

    assert config.api_url == "http://127.0.0.1:8100"
    assert config.deploy_url == "http://127.0.0.1:3100"


def test_the_frontend_builds_its_routes_without_fs_routes() -> None:
    """@react-router/fs-routes needs minimatch 10, whose advisory is fixed only in 11, and 11
    drops what fs-routes imports. The route table is written from the app's own pages, so
    fs-routes is neither installed nor kept in the persisted package.json."""
    from reflex_base.constants.installer import PackageJson

    from cv_generator.app.route_table import RouteTablePlugin

    persisted = json.loads((Path(rxconfig.__file__).parent / "reflex.lock" / "package.json").read_text())

    assert any(isinstance(plugin, RouteTablePlugin) for plugin in rxconfig.config.plugins)
    assert "@react-router/fs-routes" not in PackageJson.DEV_DEPENDENCIES
    assert "@react-router/fs-routes" not in persisted["devDependencies"]


def _version(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in text.split("."))


def test_the_frontend_installs_a_react_router_without_its_advisories() -> None:
    """Reflex pins react-router 8.4.0, which has GHSA-2rq8-3rm6-2w8f and GHSA-qhgm-jj2j-75wj,
    both fixed in 8.5.1. The three packages move together, and what gets installed is what
    the persisted package.json and bun.lock say."""
    from reflex_base.constants.installer import PackageJson

    lock_dir = Path(rxconfig.__file__).parent / "reflex.lock"
    persisted = json.loads((lock_dir / "package.json").read_text())
    bun_lock = (lock_dir / "bun.lock").read_text()
    resolved = set(re.findall(r'"(react-router|@react-router/[a-z-]+)@(\d[^"]*)"', bun_lock))
    wanted = rxconfig.REACT_ROUTER_VERSION

    assert _version(wanted) >= (8, 5, 1)
    assert PackageJson.DEPENDENCIES["react-router"] == wanted
    assert PackageJson.DEPENDENCIES["@react-router/node"] == wanted
    assert PackageJson.DEV_DEPENDENCIES["@react-router/dev"] == wanted
    assert persisted["dependencies"]["react-router"] == wanted
    assert persisted["dependencies"]["@react-router/node"] == wanted
    assert persisted["devDependencies"]["@react-router/dev"] == wanted
    assert resolved == {("react-router", wanted), ("@react-router/node", wanted), ("@react-router/dev", wanted)}


def test_reflex_still_pins_an_older_react_router(monkeypatch: pytest.MonkeyPatch) -> None:
    """Once a Reflex upgrade pins a react-router at least as new, the override in rxconfig
    would hold it back: delete it then."""
    from reflex_base.constants.installer import _determine_react_router_version

    monkeypatch.delenv("REACT_ROUTER_VERSION", raising=False)

    assert _version(_determine_react_router_version()) < _version(rxconfig.REACT_ROUTER_VERSION)
