from django.db import migrations


def refresh_pending_candidates(apps, schema_editor):
    """Drop review tasks that no longer satisfy the four-fact rule."""
    Candidate = apps.get_model("tracker", "DuplicateCandidate")
    database = schema_editor.connection.alias
    # Materialize first: rows are deleted inside the loop.
    pending_ids = list(
        Candidate.objects.using(database)
        .filter(status="pending")
        .order_by("pk")
        .values_list("pk", flat=True)
    )

    for candidate in (
        Candidate.objects.using(database)
        .filter(pk__in=pending_ids, status="pending")
        .select_related("a", "b")
        .order_by("pk")
    ):
        a, b = candidate.a, candidate.b
        if a.vin and b.vin:
            if a.vin != b.vin:
                candidate.delete(using=database)
                continue
            candidate.score = 100
            candidate.reasons = ["Matching VIN"]
        else:
            checks = [
                (
                    a.mileage is not None
                    and b.mileage is not None
                    and abs(a.mileage - b.mileage) <= 3000,
                    "Mileage within 3,000 km",
                    30,
                ),
                (a.year is not None and b.year is not None and a.year == b.year, "Same year", 20),
                (
                    bool(a.colour and b.colour)
                    and a.colour.strip().casefold() == b.colour.strip().casefold(),
                    "Same colour",
                    20,
                ),
                (
                    bool(a.fuel and b.fuel)
                    and a.fuel.strip().casefold() == b.fuel.strip().casefold(),
                    "Same fuel",
                    20,
                ),
            ]
            if not all(is_match for is_match, _, _ in checks):
                candidate.delete(using=database)
                continue
            candidate.score = sum(weight for _, _, weight in checks)
            candidate.reasons = [reason for _, reason, _ in checks]
            if a.current_price == b.current_price:
                candidate.score += 10
                candidate.reasons.append("Same price")

        candidate.save(using=database, update_fields=["score", "reasons"])


class Migration(migrations.Migration):
    dependencies = [("tracker", "0007_scraperun_price_movements")]

    operations = [migrations.RunPython(refresh_pending_candidates, migrations.RunPython.noop)]
