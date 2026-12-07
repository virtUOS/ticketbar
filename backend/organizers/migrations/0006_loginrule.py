import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('organizers', '0005_organizerfolder_organizer_folder'),
    ]

    operations = [
        migrations.CreateModel(
            name='LoginRule',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('all_accounts', models.BooleanField(default=False)),
                ('claim_key', models.CharField(blank=True, max_length=255)),
                ('claim_values', models.JSONField(blank=True, default=list)),
                ('organizer', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='login_rules', to='organizers.organizer')),
            ],
        ),
    ]
