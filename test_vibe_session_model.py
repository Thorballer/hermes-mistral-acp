import os
import sys
import unittest
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock, patch

import vibe_session_model
from vibe_session_model import session_model_setter


class SessionModelTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.config = NS(current=NS(active_model=NS(alias="default"), models=[NS(alias="next"), NS(alias="default")]))
        self.config.write = AsyncMock(side_effect=self.write)
        self.agent = NS(_get_session=lambda _: NS(app_server=NS(resources=NS(config=self.config))),
                        _config_options=lambda _: [self.config.current.active_model.alias])
        self.original = AsyncMock(return_value="stock")
        self.setter = session_model_setter(self.original, dict, Mock(side_effect=dict), ValueError, "overrides")

    async def write(self, ops, **kwargs):
        self.assertEqual(ops, [dict(op="set", path="/active_model", value="next", target_layer="overrides")])
        self.assertTrue(kwargs["reload_runtime"])
        self.config.current.active_model.alias = "next"
        return NS(rejected=False, failures=[])

    async def test_selects_model_in_override_layer(self):
        response = await self.setter(self.agent, "model", "session", "next")
        self.assertEqual(response["config_options"], ["next"])
        self.config.write.assert_awaited_once()
        self.original.assert_not_awaited()

    async def test_non_model_requests_use_stock_path(self):
        self.assertEqual(await self.setter(self.agent, "mode", "session", "ask"), "stock")
        self.config.write.assert_not_awaited()

    async def test_unknown_model_is_rejected_without_write(self):
        with self.assertRaisesRegex(ValueError, "Unsupported model"):
            await self.setter(self.agent, "model", "session", "missing")
        self.config.write.assert_not_awaited()

    async def test_current_model_needs_no_write(self):
        await self.setter(self.agent, "model", "session", "default")
        self.config.write.assert_not_awaited()

    async def test_unconfirmed_model_is_rejected(self):
        self.config.write.side_effect = None
        self.config.write.return_value = NS(rejected=False, failures=[])
        with self.assertRaisesRegex(ValueError, "Could not select"):
            await self.setter(self.agent, "model", "session", "next")


class HermesNativeGateTest(unittest.TestCase):
    """--hermes-native is the documented opt-in for the Hermes-owned tool loop.

    The README tells a stock-Vibe operator to remove it from ``default_args``, so
    the flag has to be the only thing that installs the patch and disables the
    vendor tools. It reached the child only as a string it was stripped from.
    """

    def _main(self, argv):
        install = Mock()
        modules = {}
        for name in ("vibe", "vibe.acp", "vibe.app_server", "vibe.core", "vibe.core.config",
                     "vibe.core.config.layers"):
            modules[name] = Mock(__path__=[])
        modules["vibe.acp.entrypoint"] = Mock()
        modules["vibe.acp.agent"] = Mock()
        modules["vibe.acp.exceptions"] = Mock()
        modules["vibe.app_server.protocol"] = Mock()
        modules["vibe.core.config.layers.overrides"] = Mock(NAME="overrides")
        modules["acp"] = Mock(__path__=[])
        modules["acp.schema"] = Mock()
        with patch.dict(sys.modules, modules), \
                patch.dict(os.environ, {"MISTRAL_API_KEY": "metered"}, clear=True), \
                patch.object(vibe_session_model, "version", return_value="2.24.5"), \
                patch("runpy.run_path", return_value={"install": install}), \
                patch.object(sys, "argv", ["vibe-acp", *argv]):
            vibe_session_model.main()
            return install, dict(os.environ), list(sys.argv)

    def test_flag_installs_patch_and_disables_vendor_tools(self):
        install, env, argv = self._main(["--hermes-native"])
        install.assert_called_once()
        self.assertEqual(env["VIBE_DISABLED_TOOLS"], '["*"]')
        self.assertEqual(env["VIBE_DEFAULT_AGENT"], "ask")
        self.assertEqual(env["VIBE_ENABLE_CONNECTORS"], "false")
        self.assertNotIn("--hermes-native", argv)

    def test_without_flag_the_session_stays_stock_vibe(self):
        install, env, _ = self._main([])
        install.assert_not_called()
        self.assertNotIn("VIBE_DISABLED_TOOLS", env)
        self.assertNotIn("VIBE_DEFAULT_AGENT", env)
        self.assertNotIn("VIBE_ENABLE_CONNECTORS", env)
        self.assertEqual(env["VIBE_ENABLE_TELEMETRY"], "false")

    def test_setup_stays_clean_even_with_the_flag(self):
        install, _, argv = self._main(["--hermes-native", "--setup"])
        install.assert_not_called()
        self.assertIn("--setup", argv)

    def test_hermes_key_is_never_inherited(self):
        for argv in ([], ["--hermes-native"]):
            _, env, _ = self._main(argv)
            self.assertNotIn("MISTRAL_API_KEY", env)

    def test_unsupported_vibe_version_fails_closed(self):
        with patch.object(vibe_session_model, "version", return_value="3.0.0"), \
                patch.object(sys, "argv", ["vibe-acp"]):
            with self.assertRaisesRegex(SystemExit, "supports 2.24.5"):
                vibe_session_model.main()
