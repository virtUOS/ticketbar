from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('organizers', '0007_grants_to_rules'),
    ]

    operations = [
        migrations.DeleteModel(
            name='GroupGrant',
        ),
    ]
