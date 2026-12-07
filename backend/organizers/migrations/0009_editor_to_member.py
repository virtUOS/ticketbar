# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from django.db import migrations


def editor_to_member(apps, schema_editor):
    for name in ("Membership", "OrganizerInvitation"):
        apps.get_model("organizers", name).objects.filter(role="editor").update(role="member")


class Migration(migrations.Migration):

    dependencies = [
        ("organizers", "0008_delete_groupgrant"),
    ]

    operations = [
        migrations.RunPython(editor_to_member, migrations.RunPython.noop),
    ]
