# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from django.db import migrations


def breaks_plenary(apps, schema_editor):
    Item = apps.get_model("program", "Item")
    Item.objects.filter(kind="break").update(plenary=True)


class Migration(migrations.Migration):
    dependencies = [("program", "0003_item_changed_at_item_date_item_notified_placement_and_more")]

    operations = [migrations.RunPython(breaks_plenary, migrations.RunPython.noop)]
