import asyncio
import threading
from unittest import mock

from django.contrib.auth import get_user_model
from django.db import connection, transaction
from django.db.models.signals import ModelSignal, post_init, post_save, pre_save
from django.dispatch import Signal
from django.urls import reverse

from wagtail import blocks
from wagtail_auto_block_preview import fake, render_in_sandbox
from wagtail_auto_block_preview.blocks import StructBlock
from wagtail_auto_block_preview.sandbox import SandboxError

import pytest

from tests.testapp.models import Widget


@pytest.fixture
def listen():
    """Connects a receiver, and returns who heard the signal."""
    connected = []

    def listen(signal):
        heard = []

        def receiver(sender, **kwargs):
            heard.append(threading.current_thread().name)

        signal.connect(receiver)
        connected.append((signal, receiver))
        return heard

    yield listen
    for signal, receiver in connected:
        signal.disconnect(receiver)


def row_counts():
    tables = connection.introspection.table_names()
    with connection.cursor() as cursor:
        return {
            table: cursor.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
            for table in tables
        }


@pytest.mark.django_db
class TestLeavesNoTrace:
    def test_what_is_created_can_be_used(self):
        def render():
            Widget.objects.create(name="sample")
            return Widget.objects.get().name

        assert render_in_sandbox(render) == "sample"

    def test_no_table_has_changed(self):
        kept = Widget.objects.create(name="kept")
        before = row_counts()

        def render():
            get_user_model().objects.create_user("sample")
            Widget.objects.bulk_create([Widget(name="a"), Widget(name="b")])
            Widget.objects.filter(pk=kept.pk).update(name="changed")
            Widget.objects.all().delete()

        render_in_sandbox(render)

        assert row_counts() == before
        kept.refresh_from_db()
        assert kept.name == "kept"

    def test_nor_when_it_fails(self):
        def render():
            Widget.objects.create(name="sample")
            raise ValueError

        with pytest.raises(ValueError):
            render_in_sandbox(render)
        assert not Widget.objects.exists()

    def test_nothing_runs_on_commit(self, django_capture_on_commit_callbacks):
        with django_capture_on_commit_callbacks() as callbacks:
            render_in_sandbox(lambda: transaction.on_commit(lambda: None))
        assert callbacks == []

    def test_one_inside_another(self, listen):
        heard = listen(post_save)

        def render():
            render_in_sandbox(lambda: Widget.objects.create(name="inner"))
            Widget.objects.create(name="outer")
            return list(Widget.objects.values_list("name", flat=True))

        assert render_in_sandbox(render) == ["outer"]
        assert heard == []

    def test_a_database_it_cannot_undo_is_refused(self, listen):
        heard = listen(pre_save)
        with pytest.raises(SandboxError, match="'other'"):
            render_in_sandbox(lambda: pre_save.send(Widget, instance=None, using="other"))
        assert heard == []

    def test_a_database_without_savepoints_is_refused(self):
        with mock.patch("wagtail_auto_block_preview.sandbox.connection") as database:
            database.features.uses_savepoints = False
            with pytest.raises(SandboxError):
                render_in_sandbox(lambda: None)


@pytest.mark.django_db
class TestSignals:
    @pytest.mark.parametrize("signal", [Signal(), ModelSignal()], ids=["own", "model"])
    def test_none_is_heard_and_nothing_has_to_be_registered(self, signal, listen):
        heard = listen(signal)

        async def send_async():
            await signal.asend(None)
            await signal.asend_robust(None)

        def render():
            signal.send(None)
            signal.send_robust(None)

        render_in_sandbox(render)
        render_in_sandbox(lambda: asyncio.run(send_async()))
        assert heard == []

        signal.send(None)
        signal.send_robust(None)
        asyncio.run(send_async())
        assert len(heard) == 4

    def test_they_are_heard_again_after_a_failure(self, listen):
        heard = listen(post_save)
        with pytest.raises(ZeroDivisionError):
            render_in_sandbox(lambda: 1 / 0)
        Widget.objects.create(name="kept")
        assert len(heard) == 1

    def test_other_threads_go_on_hearing(self, listen):
        signal = Signal()
        heard = listen(signal)

        def render():
            other = threading.Thread(target=signal.send, args=(None,), name="other")
            signal.send(None)
            other.start()
            other.join()

        render_in_sandbox(render)
        assert heard == ["other"]

    def test_objects_are_still_set_up(self, listen):
        heard = listen(post_init)
        render_in_sandbox(lambda: Widget(name="sample"))
        assert heard


@pytest.mark.django_db
def test_a_new_row_in_wagtails_preview_page(client):
    class WidgetBlock(StructBlock):
        widget = blocks.CharBlock(
            preview_value=fake.new_row(lambda: Widget.objects.create(name="sample"))
        )

        class Meta:
            template = "testapp/widget_preview.html"

    user = get_user_model().objects.create_superuser("admin", "admin@example.com", "x")
    client.force_login(user)
    block = WidgetBlock()

    response = client.get(reverse("wagtailadmin_block_preview"), {"id": block.definition_prefix})

    assert response.status_code == 200
    assert "sample" in response.content.decode()
    assert not Widget.objects.exists()
