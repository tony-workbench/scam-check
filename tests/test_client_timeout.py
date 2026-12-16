"""The transport owns message expiry. Keep the public client's old calling convention."""
import asyncio
from unittest.mock import AsyncMock

import pytest

from scam_check.client import check
from scam_check.protocol import CheckReply


@pytest.mark.parametrize("args, kwargs, seconds", [
    ((), {}, 120),
    ((None, None, 18), {}, 18),
    ((), {"timeout": 7}, 7),
    ((), {"request_timeout_s": 9}, 9),
])
def test_message_timeout(args, kwargs, seconds):
    ctx = AsyncMock()
    reply = CheckReply(ok=True)
    ctx.send_and_receive.return_value = (reply, "ok")
    assert asyncio.run(check(ctx, "hello", *args, **kwargs)) is reply
    ctx.send_and_receive.assert_awaited_once()
    assert ctx.send_and_receive.await_args.kwargs["timeout"] == seconds


@pytest.mark.parametrize("kwargs", [
    {"timeout": 5, "request_timeout_s": 10},
    {"timeuot": 9},
])
def test_invalid_options_do_not_send(kwargs):
    ctx = AsyncMock()
    with pytest.raises(TypeError):
        asyncio.run(check(ctx, "hello", **kwargs))
    ctx.send_and_receive.assert_not_awaited()
