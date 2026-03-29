#!/usr/bin/env python3
"""CLI entry point for the OSRS data ingestion pipeline.

Usage:
    python ingest.py                   # full ingest (quests + training + money)
    python ingest.py --quests          # only quests
    python ingest.py --training        # only training methods
    python ingest.py --money           # only money-making methods
    python ingest.py --skill Attack    # one skill's training methods
    python ingest.py --gp-rates        # scrape GP/hr for money-making methods
    python ingest.py --rate 0.5        # custom rate limit (seconds between requests)
"""
import argparse
import sys
from pathlib import Path

# Ensure backend package is importable when run from project root
sys.path.insert(0, str(Path(__file__).parent))

from backend.scraper.orchestrator import run_ingestion


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest OSRS wiki data into local database")
    parser.add_argument("--quests", action="store_true", help="Ingest quests only")
    parser.add_argument("--training", action="store_true", help="Ingest training methods only")
    parser.add_argument("--money", action="store_true", help="Ingest money-making methods only")
    parser.add_argument("--skill", metavar="SKILL", help="Ingest one skill's training methods")
    parser.add_argument("--gp-rates", action="store_true",
                        help="Scrape GP/hr profit for all money-making methods from the wiki")
    parser.add_argument("--train-gp-rates", action="store_true",
                        help="Scrape GP/hr cost/profit for training methods from the wiki")
    parser.add_argument("--rate", type=float, default=None,
                        help="Seconds between wiki API requests (default: 1.0)")
    args = parser.parse_args()

    # If no flags given, do everything (but not gp-rates — that's always explicit)
    run_all = not (args.quests or args.training or args.money or args.skill
                   or args.gp_rates or args.train_gp_rates)

    if args.gp_rates:
        import json
        import logging

        from backend.database import SessionLocal, init_db
        from backend.logic.gp_rates import fetch_hourly_profit
        from backend.models.orm import ContentMethod
        from backend.scraper.wiki_client import WikiClient

        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        )
        init_db()
        client = WikiClient(rate_limit=args.rate or 1.0)
        db = SessionLocal()
        try:
            methods = db.query(ContentMethod).filter_by(content_type="money_making").all()
            total   = len(methods)
            updated = skipped = failed = 0

            for i, m in enumerate(methods, 1):
                raw  = json.loads(m.raw_wiki_data) if m.raw_wiki_data else {}
                page = raw.get("page")
                if not page:
                    skipped += 1
                    continue
                gp = fetch_hourly_profit(page, client)
                if gp is not None:
                    m.gp_per_hour = gp
                    updated += 1
                else:
                    failed += 1
                if i % 50 == 0:
                    db.commit()
                    print(f"  {i}/{total} processed ({updated} updated, {failed} no data)…")

            db.commit()
            print(
                f"\nDone. {updated} GP/hr values updated, "
                f"{failed} pages returned no profit data, "
                f"{skipped} skipped (no page title stored)."
            )
        finally:
            db.close()
        return

    if args.train_gp_rates:
        import logging
        from backend.database import SessionLocal, init_db
        from backend.logic.gp_rates import fetch_training_gp
        from backend.models.orm import ContentMethod
        from backend.scraper.wiki_client import WikiClient

        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        )
        init_db()
        client = WikiClient(rate_limit=args.rate or 1.0)
        db = SessionLocal()
        try:
            methods = db.query(ContentMethod).filter_by(content_type="training").all()
            total   = len(methods)
            updated = skipped = failed = 0

            for i, m in enumerate(methods, 1):
                if not m.wiki_url:
                    skipped += 1
                    continue
                gp = fetch_training_gp(m.wiki_url, client)
                if gp is not None:
                    m.gp_per_hour = gp
                    updated += 1
                else:
                    failed += 1
                if i % 20 == 0:
                    db.commit()
                    print(f"  {i}/{total} processed ({updated} updated)…")

            db.commit()
            print(
                f"\nDone. {updated} training GP/hr values updated, "
                f"{failed} pages returned no data, {skipped} skipped (no URL)."
            )
        finally:
            db.close()
        return

    if args.skill:
        # Partial run: just one skill
        from backend.database import SessionLocal, init_db
        from backend.parsers.training import SkillTrainingParser
        from backend.scraper.orchestrator import _insert_content_methods, seed_skills
        from backend.scraper.wiki_client import WikiClient
        import logging
        logging.basicConfig(level=logging.INFO,
                            format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
        init_db()
        client = WikiClient(rate_limit=args.rate)
        db = SessionLocal()
        try:
            skill_map = seed_skills(db)
            parser = SkillTrainingParser(client)
            page = f"{args.skill} training"
            methods = parser._parse_skill_page(args.skill, page)
            print(f"Found {len(methods)} methods for {args.skill}")
            _insert_content_methods(db, methods, skill_map, "training")
        finally:
            db.close()
        return

    run_ingestion(
        do_quests=run_all or args.quests,
        do_training=run_all or args.training,
        do_money=run_all or args.money,
        rate_limit=args.rate,
    )


if __name__ == "__main__":
    main()
