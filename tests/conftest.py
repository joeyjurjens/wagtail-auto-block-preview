from wagtail_auto_block_preview.registry import registry

import pytest


@pytest.fixture(autouse=True)
def forget_what_hooks_registered():
    registry.reset()
    yield
    registry.reset()
