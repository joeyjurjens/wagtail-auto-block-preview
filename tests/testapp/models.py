from django.db import models

from wagtail.models import Page


class Widget(models.Model):
    name = models.CharField(max_length=255)

    class Meta:
        app_label = "testapp"


class AlphaPage(Page):
    pass


class BetaPage(Page):
    pass


class GammaPage(Page):
    pass
