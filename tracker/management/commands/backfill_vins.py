import logging

from django.core.management.base import BaseCommand
from django.db import transaction

from tracker.matching import match_listing, refresh_same_vin_candidates
from tracker.models import Listing, PriceObservation
from tracker.scrapers import REGISTRY
from tracker.scrapers.base import ScrapeError

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Refetch stored adverts and backfill VINs learned from their detail pages."

    def add_arguments(self, parser):
        parser.add_argument("--adapter", default="mobile_bg")
        parser.add_argument("--limit", type=int)
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        adapter = options["adapter"]
        if adapter not in REGISTRY:
            raise ValueError(f"Unknown scraper adapter: {adapter}")
        limit = options["limit"]
        if limit is not None and limit < 1:
            raise ValueError("--limit must be positive")

        listings = (
            Listing.objects.filter(adapter=adapter, vin="")
            .exclude(identity_locked=True)
            .order_by("pk")
            .select_related("vehicle")
        )
        if limit is not None:
            listings = listings[:limit]

        scraper = REGISTRY[adapter]()
        try:
            refreshed = recovered = 0
            for listing in listings:
                self.stdout.write(f"Refetching listing {listing.pk}: {listing.url}")
                try:
                    data = scraper.enrich(listing, scraper.fetch(listing.url))
                except (ScrapeError, ValueError) as exc:
                    self.stderr.write(f"Listing {listing.pk}: {exc}")
                    continue
                if not data.vin:
                    continue
                recovered += 1
                if options["dry_run"]:
                    self.stdout.write(f"Listing {listing.pk}: recovered VIN {data.vin}")
                    continue
                previous_vehicle_id = listing.vehicle_id
                with transaction.atomic():
                    listing.vin = data.vin
                    listing.description = data.description
                    listing.colour = data.colour or listing.colour
                    listing.phone = data.phone or listing.phone
                    listing.save(update_fields=["vin", "description", "colour", "phone"])
                    PriceObservation.objects.create(
                        listing=listing,
                        run=None,
                        observed_at=listing.last_seen,
                        price_eur=listing.current_price,
                        original_price=listing.original_price,
                        currency=listing.currency,
                        snapshot={
                            "backfilled": True,
                            "description": data.description,
                            "enriched": True,
                            "phone": data.phone,
                            "vin": data.vin,
                        },
                    )
                match_listing(listing)
                refresh_same_vin_candidates()
                listing.refresh_from_db(fields=["vehicle_id"])
                if listing.vehicle_id != previous_vehicle_id:
                    self.stdout.write(
                        f"Listing {listing.pk}: grouped with vehicle {listing.vehicle_id}"
                    )
                refreshed += 1
                self.stdout.write(f"Listing {listing.pk}: backfilled VIN {data.vin}")
        finally:
            scraper.close()

        self.stdout.write(
            self.style.SUCCESS(f"Backfilled {refreshed} listing(s); {recovered} VIN(s) recovered.")
        )
