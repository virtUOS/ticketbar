# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from basicbar_auth import conf as auth_conf
from django.db import migrations


def grants_to_rules(apps, schema_editor):
    GroupGrant = apps.get_model("organizers", "GroupGrant")
    LoginRule = apps.get_model("organizers", "LoginRule")
    key = auth_conf.get("OIDC_GROUPS_CLAIM")
    for grant in GroupGrant.objects.all():
        group = (grant.group or "").strip()
        if group == "*":
            LoginRule.objects.create(organizer_id=grant.organizer_id, all_accounts=True)
            continue
        group = group.strip("/").strip()
        if group:
            LoginRule.objects.create(
                organizer_id=grant.organizer_id, claim_key=key, claim_values=[group]
            )


def rules_to_grants(apps, schema_editor):
    GroupGrant = apps.get_model("organizers", "GroupGrant")
    LoginRule = apps.get_model("organizers", "LoginRule")
    key = auth_conf.get("OIDC_GROUPS_CLAIM")
    for rule in LoginRule.objects.all():
        if rule.all_accounts:
            groups = ["*"]
        elif rule.claim_key == key:
            groups = [str(v).strip().strip("/").strip() for v in rule.claim_values]
        else:  # other claims have no grant equivalent
            continue
        for group in groups:
            if group:
                GroupGrant.objects.get_or_create(
                    organizer_id=rule.organizer_id, group=group
                )


class Migration(migrations.Migration):

    dependencies = [
        ('organizers', '0006_loginrule'),
    ]

    operations = [
        migrations.RunPython(grants_to_rules, rules_to_grants),
    ]
