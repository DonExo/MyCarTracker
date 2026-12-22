from django.db import migrations, models


def count_movements(apps, schema_editor):
    """Best-effort backfill: attribute each advert's latest price change to the run that saw it."""
    ScrapeRun = apps.get_model("tracker", "ScrapeRun")
    Listing = apps.get_model("tracker", "Listing")
    database = schema_editor.connection.alias
    runs = list(
        ScrapeRun.objects.using(database).order_by("started_at").values(
            "pk", "started_at", "finished_at"
        )
    )
    totals = {}
    changed = (
        Listing.objects.using(database)
        .filter(price_changed_at__isnull=False, previous_price__isnull=False)
        .exclude(current_price=models.F("previous_price"))
        .values("pk", "price_changed_at", "current_price", "previous_price")
    )
    for listing in changed.iterator(chunk_size=500):
        for run in runs:
            if run["started_at"] and listing["price_changed_at"] < run["started_at"]:
                continue
            if run["finished_at"] and listing["price_changed_at"] > run["finished_at"]:
                continue
            counters = totals.setdefault(run["pk"], {"dropped": 0, "increased": 0})
            if listing["current_price"] < listing["previous_price"]:
                counters["dropped"] += 1
            else:
                counters["increased"] += 1
            break
    for pk, counters in totals.items():
        ScrapeRun.objects.using(database).filter(pk=pk).update(**counters)


class Migration(migrations.Migration):
    dependencies = [("tracker", "0006_listing_vendor")]

    operations = [
        migrations.AddField(
            model_name="scraperun",
            name="dropped",
            field=models.PositiveIntegerField(default=0),
        ),
        migrations.AddField(
            model_name="scraperun",
            name="increased",
            field=models.PositiveIntegerField(default=0),
        ),
        migrations.RunPython(count_movements, migrations.RunPython.noop),
    ]
