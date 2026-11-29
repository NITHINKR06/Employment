"""Python Data Seeder for ProMarket.

Populates realistic human profiles (7 professionals, services, skills, badges, portfolio images)
into the ProMarket database.
"""

import asyncio
import logging
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import async_session_factory
import app.modules.bookings.models  # noqa: F401
import app.modules.contact.models  # noqa: F401
import app.modules.notifications.models  # noqa: F401
import app.modules.payments.models  # noqa: F401
from app.modules.categories.models import Category
from app.modules.professionals.models import (
    PortfolioImage,
    Professional,
    ProfessionalSkill,
    Service,
    Skill,
    TrustBadge,
)
from app.modules.users.models import Role, User

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("seed")

STANDARD_CATEGORIES = [
    "Plumbing",
    "Electrical",
    "Painting",
    "Cleaning",
    "Handyman",
    "HVAC",
]

SEED_PROFESSIONALS = [
    {
        "email": "marcus.vance@promarket.dev",
        "name": "Marcus Vance",
        "title": "Master Plumber & Pipe Specialist",
        "trade": "Plumbing",
        "category": "Plumbing",
        "yearsExperience": 14,
        "ratingAvg": 4.96,
        "reviewCount": 248,
        "hourlyRate": 65.0,
        "verified": True,
        "location": "Seattle, WA",
        "latitude": 47.6062,
        "longitude": -122.3321,
        "availability": "Available Today",
        "avatar": "https://images.unsplash.com/photo-1540569014015-19a7be504e3a?w=400&auto=format&fit=crop&q=80",
        "skills": ["Leak Detection", "Pipe Replacement", "Water Heaters", "Sewer Line Scoping", "Emergency Plumbing"],
        "bio": "With over 14 years of commercial and residential plumbing experience across Greater Seattle, Marcus is known for pinpoint leak detection, rapid water heater replacements, and clean, transparent work without hidden fees.",
        "trustBadges": ["Master Licensed", "Background Checked", "Emergency 24/7", "Insured & Bonded"],
        "portfolioImages": [
            "https://images.unsplash.com/photo-1584622650111-993a426fbf0a?w=800&auto=format&fit=crop&q=80",
            "https://images.unsplash.com/photo-1507652313519-d4e9174996dd?w=800&auto=format&fit=crop&q=80",
            "https://images.unsplash.com/photo-1620626011761-996317b8d101?w=800&auto=format&fit=crop&q=80",
        ],
        "servicesOffered": [
            {"title": "Comprehensive Leak Repair", "subtext": "Thermal imaging detection and copper/PEX pipe repair", "price": 120.00},
            {"title": "Tankless Water Heater Installation", "subtext": "Removal of old unit and high-efficiency installation", "price": 450.00},
            {"title": "Clogged Drain Hydro-Jetting", "subtext": "High-pressure clearing of main lines and tree root blockages", "price": 220.00},
        ],
    },
    {
        "email": "sarah.jenkins@promarket.dev",
        "name": "Sarah Jenkins",
        "title": "Licensed Master Electrician",
        "trade": "Electrical",
        "category": "Electrical",
        "yearsExperience": 11,
        "ratingAvg": 4.92,
        "reviewCount": 185,
        "hourlyRate": 75.0,
        "verified": True,
        "location": "Austin, TX",
        "latitude": 30.2672,
        "longitude": -97.7431,
        "availability": "Available Today",
        "avatar": "https://images.unsplash.com/photo-1573496359142-b8d87734a5a2?w=400&auto=format&fit=crop&q=80",
        "skills": ["Panel Upgrades", "EV Charger Install", "Smart Lighting", "Rewiring", "Code Inspection"],
        "bio": "Certified Master Electrician specializing in 200A main service panel upgrades, Level 2 EV charging station installations, and whole-home smart automation wiring with strict safety standards.",
        "trustBadges": ["Master Electrician", "Tesla Certified Installer", "Background Checked", "Fully Insured"],
        "portfolioImages": [
            "https://images.unsplash.com/photo-1621905251189-08b45d6a269e?w=800&auto=format&fit=crop&q=80",
            "https://images.unsplash.com/photo-1558494949-ef010cbdcc31?w=800&auto=format&fit=crop&q=80",
            "https://images.unsplash.com/photo-1544725176-7c40e5a71c5e?w=800&auto=format&fit=crop&q=80",
        ],
        "servicesOffered": [
            {"title": "200A Electrical Panel Replacement", "subtext": "Full breaker upgrade with city permit inspection support", "price": 950.00},
            {"title": "Level 2 EV Charger Installation", "subtext": "Dedicated 50A circuit and charger hardwiring", "price": 380.00},
            {"title": "Smart Home Switch & Lighting Setup", "subtext": "Lutron/Hue integration and fixture mounting", "price": 150.00},
        ],
    },
    {
        "email": "david.rodriguez@promarket.dev",
        "name": "David Rodriguez",
        "title": "Architectural Interior & Exterior Painter",
        "trade": "Painting",
        "category": "Painting",
        "yearsExperience": 9,
        "ratingAvg": 4.88,
        "reviewCount": 142,
        "hourlyRate": 48.0,
        "verified": True,
        "location": "Denver, CO",
        "latitude": 39.7392,
        "longitude": -104.9903,
        "availability": "Available Tomorrow",
        "avatar": "https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=400&auto=format&fit=crop&q=80",
        "skills": ["Interior Painting", "Cabinet Refinishing", "Drywall Repair", "Color Matching", "Staining"],
        "bio": "David pairs meticulous drywall preparation with premium zero-VOC paints to transform residential living spaces. Renowned for crisp tape lines, thorough dust protection, and flawless cabinet transformations.",
        "trustBadges": ["Lead-Safe Certified", "Background Checked", "100% Satisfaction Guarantee"],
        "portfolioImages": [
            "https://images.unsplash.com/photo-1589939705384-5185137a7f0f?w=800&auto=format&fit=crop&q=80",
            "https://images.unsplash.com/photo-1562259949-e8e7689d7828?w=800&auto=format&fit=crop&q=80",
            "https://images.unsplash.com/photo-1513694203232-719a280e022f?w=800&auto=format&fit=crop&q=80",
        ],
        "servicesOffered": [
            {"title": "Full Room Interior Painting", "subtext": "Two coats of premium matte/eggshell including trim and baseboards", "price": 320.00},
            {"title": "Kitchen Cabinet Spray Finish", "subtext": "Factory-smooth lacquer finish on doors, drawers, and frame", "price": 850.00},
            {"title": "Drywall Patch & Texture Matching", "subtext": "Seamless blending for holes, water marks, and settlement cracks", "price": 140.00},
        ],
    },
    {
        "email": "elena.rostova@promarket.dev",
        "name": "Elena Rostova",
        "title": "Eco-Friendly Deep Cleaning Specialist",
        "trade": "Cleaning",
        "category": "Cleaning",
        "yearsExperience": 7,
        "ratingAvg": 4.95,
        "reviewCount": 219,
        "hourlyRate": 40.0,
        "verified": True,
        "location": "Chicago, IL",
        "latitude": 41.8781,
        "longitude": -87.6298,
        "availability": "Available Today",
        "avatar": "https://images.unsplash.com/photo-1580489944761-15a19d654956?w=400&auto=format&fit=crop&q=80",
        "skills": ["Deep Cleaning", "Move-Out Sanitization", "Eco Products", "Post-Construction", "Window Detailing"],
        "bio": "Leading a vetted 3-person team, Elena delivers clinical-grade home sanitization using plant-based, pet-safe formulations. Perfect for move-ins, seasonal deep refreshes, and recurring executive upkeep.",
        "trustBadges": ["Bonded & Insured", "Green Cleaning Certified", "Background Checked"],
        "portfolioImages": [
            "https://images.unsplash.com/photo-1581578731548-c64695cc6952?w=800&auto=format&fit=crop&q=80",
            "https://images.unsplash.com/photo-1527515637462-cff94eecc1ac?w=800&auto=format&fit=crop&q=80",
            "https://images.unsplash.com/photo-1600585154340-be6161a56a0c?w=800&auto=format&fit=crop&q=80",
        ],
        "servicesOffered": [
            {"title": "Comprehensive Deep Clean", "subtext": "Baseboards, behind appliances, inside oven & fridge, grout scrub", "price": 240.00},
            {"title": "End-of-Lease Move-Out Sanitization", "subtext": "Complete security deposit turnaround cleaning", "price": 290.00},
            {"title": "Bi-Weekly Home Maintenance", "subtext": "Routine sanitization, dusting, vacuuming, and kitchen detailing", "price": 130.00},
        ],
    },
    {
        "email": "james.miller@promarket.dev",
        "name": "James \"Jimmy\" Miller",
        "title": "Master Finish Carpenter & Handyman",
        "trade": "Handyman",
        "category": "Handyman",
        "yearsExperience": 16,
        "ratingAvg": 4.91,
        "reviewCount": 310,
        "hourlyRate": 55.0,
        "verified": True,
        "location": "Brooklyn, NY",
        "latitude": 40.6782,
        "longitude": -73.9442,
        "availability": "Available Today",
        "avatar": "https://images.unsplash.com/photo-1500648767791-00dcc994a43e?w=400&auto=format&fit=crop&q=80",
        "skills": ["Custom Shelving", "Door Hanging", "TV Mounting", "Crown Molding", "Drywall Repair"],
        "bio": "From custom built-in bookshelves to stubborn door realignments, Jimmy solves complex honey-do lists and high-end finish carpentry projects with precision German tools and old-school craftsmanship.",
        "trustBadges": ["Master Craftsman", "Background Checked", "Emergency Service", "5-Star Rated"],
        "portfolioImages": [
            "https://images.unsplash.com/photo-1538688525198-9b88f6f53126?w=800&auto=format&fit=crop&q=80",
            "https://images.unsplash.com/photo-1513694203232-719a280e022f?w=800&auto=format&fit=crop&q=80",
            "https://images.unsplash.com/photo-1505798577917-a65157d3320a?w=800&auto=format&fit=crop&q=80",
        ],
        "servicesOffered": [
            {"title": "Custom Built-in Floating Shelves", "subtext": "Hardwood fabrication, stud anchoring, and concealed mounting", "price": 280.00},
            {"title": "Interior & Exterior Door Re-hanging", "subtext": "Planing, weatherstripping, and smart lock deadbolt installation", "price": 160.00},
            {"title": "Heavy TV & Art Wall Mounting", "subtext": "In-wall wire concealment and masonry/metal stud anchoring", "price": 95.00},
        ],
    },
    {
        "email": "amina.patel@promarket.dev",
        "name": "Amina Patel",
        "title": "Certified HVAC & Heat Pump Specialist",
        "trade": "HVAC",
        "category": "HVAC",
        "yearsExperience": 10,
        "ratingAvg": 4.94,
        "reviewCount": 164,
        "hourlyRate": 70.0,
        "verified": True,
        "location": "Atlanta, GA",
        "latitude": 33.7490,
        "longitude": -84.3880,
        "availability": "Available Tomorrow",
        "avatar": "https://images.unsplash.com/photo-1567532939604-b6b5b0db2604?w=400&auto=format&fit=crop&q=80",
        "skills": ["AC Repair", "Heat Pumps", "Ductless Mini-Splits", "Air Filtration", "Thermostat Integration"],
        "bio": "EPA Universal certified technician specializing in mini-split ductless heat pump installations, seasonal AC tune-ups, refrigerant leak isolation, and ecobee/Nest smart zoning systems.",
        "trustBadges": ["EPA Universal Certified", "NATE Certified", "Emergency Same-Day", "Licensed & Insured"],
        "portfolioImages": [
            "https://images.unsplash.com/photo-1621905252507-b35492cc74b4?w=800&auto=format&fit=crop&q=80",
            "https://images.unsplash.com/photo-1581094288338-2314dddb7ece?w=800&auto=format&fit=crop&q=80",
            "https://images.unsplash.com/photo-1504384308090-c894fdcc538d?w=800&auto=format&fit=crop&q=80",
        ],
        "servicesOffered": [
            {"title": "Seasonal AC Performance Tune-Up", "subtext": "Coil cleaning, 21-point safety inspection, and Freon pressure test", "price": 110.00},
            {"title": "Ductless Mini-Split Installation", "subtext": "High-efficiency multi-zone inverter heat pump installation", "price": 1150.00},
            {"title": "Smart Thermostat Conversion", "subtext": "C-wire power installation and zone balancing calibration", "price": 135.00},
        ],
    },
    {
        "email": "robert.taylor@promarket.dev",
        "name": "Robert Taylor",
        "title": "Deck Builder & Outdoor Renovation Pro",
        "trade": "Handyman",
        "category": "Handyman",
        "yearsExperience": 13,
        "ratingAvg": 4.89,
        "reviewCount": 198,
        "hourlyRate": 52.0,
        "verified": True,
        "location": "Portland, OR",
        "latitude": 45.5152,
        "longitude": -122.6784,
        "availability": "Available This Week",
        "avatar": "https://images.unsplash.com/photo-1472099645785-5658abf4ff4e?w=400&auto=format&fit=crop&q=80",
        "skills": ["Composite Decking", "Fence Installation", "Pressure Washing", "Siding Repair", "Patio Pavers"],
        "bio": "Robert creates durable Pacific Northwest outdoor spaces, from Trex composite deck rebuilds and cedar privacy fencing to structural pergolas built to withstand wet seasons.",
        "trustBadges": ["Licensed Contractor", "Background Checked", "10-Year Craftsmanship Warranty"],
        "portfolioImages": [
            "https://images.unsplash.com/photo-1590381105924-c72589b9ef3f?w=800&auto=format&fit=crop&q=80",
            "https://images.unsplash.com/photo-1513694203232-719a280e022f?w=800&auto=format&fit=crop&q=80",
            "https://images.unsplash.com/photo-1507652313519-d4e9174996dd?w=800&auto=format&fit=crop&q=80",
        ],
        "servicesOffered": [
            {"title": "Cedar Privacy Fence Installation", "subtext": "Post-hole concrete footings and galvanized gate hardware", "price": 620.00},
            {"title": "High-Pressure Deck & Siding Wash", "subtext": "Eco-friendly moss removal, deep clean, and protective sealant", "price": 210.00},
            {"title": "Deck Board Replacement & Re-staining", "subtext": "Rot mitigation and UV-resistant outdoor penetration stain", "price": 390.00},
        ],
    },
]


async def seed_database(db: AsyncSession) -> int:
    """Idempotently seed categories and 7 realistic human professional profiles."""
    logger.info("Starting database seeding...")

    # 1. Ensure Standard Categories Exist
    category_map: dict[str, Category] = {}
    for cat_name in STANDARD_CATEGORIES:
        stmt = select(Category).where(Category.name == cat_name)
        res = await db.execute(stmt)
        cat = res.scalar_one_or_none()
        if cat is None:
            cat = Category(name=cat_name)
            db.add(cat)
            await db.commit()
            await db.refresh(cat)
        category_map[cat_name] = cat

    # 2. Upsert Each Professional
    seeded_count = 0
    for index, entry in enumerate(SEED_PROFESSIONALS):
        firebase_uid = f"seed-pro-{index + 1}"

        # 2a. Upsert User
        stmt = select(User).where(User.email == entry["email"])
        res = await db.execute(stmt)
        user = res.scalar_one_or_none()

        if user is None:
            user = User(
                firebase_uid=firebase_uid,
                email=entry["email"],
                name=entry["name"],
                role=Role.EMPLOYEE,
            )
            db.add(user)
            await db.commit()
            await db.refresh(user)
        else:
            user.name = entry["name"]
            user.role = Role.EMPLOYEE
            await db.commit()

        # 2b. Upsert Professional
        stmt = select(Professional).where(Professional.user_id == user.id)
        res = await db.execute(stmt)
        professional = res.scalar_one_or_none()

        matched_category = category_map.get(entry["category"])
        category_id = matched_category.id if matched_category else None

        if professional is None:
            professional = Professional(
                user_id=user.id,
                category_id=category_id,
                title=entry["title"],
                trade=entry["trade"],
                years_experience=entry["yearsExperience"],
                hourly_rate=Decimal(str(entry["hourlyRate"])),
                bio=entry["bio"],
                location=entry["location"],
                latitude=Decimal(str(entry["latitude"])),
                longitude=Decimal(str(entry["longitude"])),
                avatar=entry["avatar"],
                verified=entry["verified"],
                availability=entry["availability"],
                rating_avg=Decimal(str(entry["ratingAvg"])),
                review_count=entry["reviewCount"],
            )
            db.add(professional)
            await db.commit()
            await db.refresh(professional)
        else:
            professional.category_id = category_id
            professional.title = entry["title"]
            professional.trade = entry["trade"]
            professional.years_experience = entry["yearsExperience"]
            professional.hourly_rate = Decimal(str(entry["hourlyRate"]))
            professional.bio = entry["bio"]
            professional.location = entry["location"]
            professional.latitude = Decimal(str(entry["latitude"]))
            professional.longitude = Decimal(str(entry["longitude"]))
            professional.avatar = entry["avatar"]
            professional.verified = entry["verified"]
            professional.availability = entry["availability"]
            professional.rating_avg = Decimal(str(entry["ratingAvg"]))
            professional.review_count = entry["reviewCount"]
            await db.commit()

        # 2c. Skills
        for skill_name in entry["skills"]:
            stmt = select(Skill).where(Skill.name == skill_name)
            res = await db.execute(stmt)
            skill = res.scalar_one_or_none()
            if skill is None:
                skill = Skill(name=skill_name)
                db.add(skill)
                await db.commit()
                await db.refresh(skill)

            stmt = select(ProfessionalSkill).where(
                ProfessionalSkill.professional_id == professional.id,
                ProfessionalSkill.skill_id == skill.id,
            )
            res = await db.execute(stmt)
            if res.scalar_one_or_none() is None:
                db.add(ProfessionalSkill(professional_id=professional.id, skill_id=skill.id))
                await db.commit()

        # 2d. Trust Badges
        for label in entry["trustBadges"]:
            stmt = select(TrustBadge).where(
                TrustBadge.professional_id == professional.id,
                TrustBadge.label == label,
            )
            res = await db.execute(stmt)
            if res.scalar_one_or_none() is None:
                db.add(TrustBadge(professional_id=professional.id, label=label))
                await db.commit()

        # 2e. Portfolio Images
        for idx, url in enumerate(entry["portfolioImages"]):
            stmt = select(PortfolioImage).where(
                PortfolioImage.professional_id == professional.id,
                PortfolioImage.url == url,
            )
            res = await db.execute(stmt)
            if res.scalar_one_or_none() is None:
                db.add(PortfolioImage(professional_id=professional.id, url=url, position=idx))
                await db.commit()

        # 2f. Services Offered
        for s in entry["servicesOffered"]:
            stmt = select(Service).where(
                Service.professional_id == professional.id,
                Service.title == s["title"],
            )
            res = await db.execute(stmt)
            if res.scalar_one_or_none() is None:
                db.add(
                    Service(
                        professional_id=professional.id,
                        title=s["title"],
                        subtext=s.get("subtext"),
                        price=Decimal(str(s["price"])) if "price" in s else None,
                    )
                )
                await db.commit()

        logger.info("Successfully seeded professional: %s (%s)", entry["name"], entry["trade"])
        seeded_count += 1

    logger.info("Database seeding complete! Total seeded: %d", seeded_count)
    return seeded_count


async def main():
    async with async_session_factory() as db:
        await seed_database(db)


if __name__ == "__main__":
    asyncio.run(main())
