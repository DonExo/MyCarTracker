from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("tracker", "0008_require_fuel_for_duplicate_candidates")]

    operations = [
        migrations.AlterField(
            model_name="priceobservation",
            name="run",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="observations",
                to="tracker.scraperun",
            ),
        ),
    ]
