from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("tracker", "0009_allow_backfill_observation"),
    ]

    operations = [
        migrations.AddField(
            model_name="vehicle",
            name="archived_at",
            field=models.DateTimeField(null=True, blank=True),
        ),
    ]
