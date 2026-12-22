from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("tracker", "0010_vehicle_archived_at"),
    ]

    operations = [
        migrations.AddField(
            model_name="vehicle",
            name="sold_or_removed_at",
            field=models.DateTimeField(null=True, blank=True),
        ),
    ]
