from django.apps import AppConfig


class WagtailAutoBlockPreviewAppConfig(AppConfig):
    name = "wagtail_auto_block_preview"
    verbose_name = "Wagtail Auto Block Preview"

    def ready(self) -> None:
        from . import patches

        patches.install()
