# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from django.db import migrations, models
from django.db.models import Count


def set_day_count(apps, schema_editor):
    """The high-water mark starts at each event's current number of days."""
    Event = apps.get_model("events", "Event")
    for event in Event.objects.annotate(n=Count("days")).filter(n__gt=0):
        Event.objects.filter(pk=event.pk).update(ics_day_count=event.n)


class Migration(migrations.Migration):

    dependencies = [
        ("events", "0007_eventday_location_text"),
    ]

    operations = [
        migrations.AddField(
            model_name="event",
            name="ics_day_count",
            field=models.PositiveIntegerField(default=0),
        ),
        migrations.RunPython(set_day_count, migrations.RunPython.noop),
    ]
