import unittest
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock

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
