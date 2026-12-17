"""Python Data Seeder for ProMarket (India).

What it does:
- Populates realistic Indian service professionals (Role.EMPLOYEE) with skills,
  trust badges, portfolio images, and INR-priced services across major Indian cities.
- Populates Indian customer/employer accounts (Role.USER) so bookings, reviews, and
  marketplace flows have realistic Indian test accounts out of the box.

How it works:
- `seed_database(db)` idempotently upserts categories, Indian customers, and
  Indian professionals using email/name lookups so re-running never duplicates rows.

Connects to:
- `app/main.py` (auto-seeds on startup when `professionals` table is empty, and
  `/api/v1/system/seed` endpoint)
- `app/modules/users/models.py`, `app/modules/professionals/models.py`
"""

import asyncio
import logging
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import async_session_factory
# Import all ORM model modules so SQLAlchemy's mapper registry resolves every
# string-based relationship() target (e.g. Booking -> Review) even when
# `python -m app.seed` is executed standalone before `uvicorn app.main:app`.
import app.modules.availability.models  # noqa: F401
import app.modules.booking_lifecycle.models  # noqa: F401
import app.modules.bookings.models  # noqa: F401
import app.modules.contact.models  # noqa: F401
import app.modules.disputes.models  # noqa: F401
import app.modules.favorites.models  # noqa: F401
import app.modules.notifications.models  # noqa: F401
import app.modules.payments.models  # noqa: F401
import app.modules.push.models  # noqa: F401
import app.modules.reviews.models  # noqa: F401
import app.modules.verification.models  # noqa: F401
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

# Indian customer/employer accounts (Role.USER) who book professionals on ProMarket.
SEED_CUSTOMERS = [
    {
        "firebase_uid": "seed-cust-1",
        "email": "aarav.sharma@promarket.in",
        "name": "Aarav Sharma",
        "phone": "+919845011223",
    },
    {
        "firebase_uid": "seed-cust-2",
        "email": "ananya.iyer@promarket.in",
        "name": "Ananya Iyer",
        "phone": "+919820144556",
    },
    {
        "firebase_uid": "seed-cust-3",
        "email": "rohan.deshmukh@promarket.in",
        "name": "Rohan Deshmukh",
        "phone": "+919811277889",
    },
]

# Indian professional/employee accounts (Role.EMPLOYEE) across Bengaluru, Mumbai,
# Delhi NCR, Hyderabad, Chennai, Pune, and Kochi.
SEED_PROFESSIONALS = [
    {
        "email": "rajesh.nair@promarket.in",
        "name": "Rajesh Nair",
        "phone": "+919845123401",
        "title": "Master Plumber & Borewell Pipe Specialist",
        "trade": "Plumbing",
        "category": "Plumbing",
        "yearsExperience": 14,
        "ratingAvg": 4.95,
        "reviewCount": 248,
        "hourlyRate": 550.0,
        "verified": True,
        "location": "Bengaluru, KA",
        "latitude": 12.9716,
        "longitude": 77.5946,
        "availability": "Available Today",
        "avatar": "https://images.unsplash.com/photo-1540569014015-19a7be504e3a?w=400&auto=format&fit=crop&q=80",
        "skills": ["Leak Detection", "CPVC/UPVC Piping", "Geyser Install", "Overhead Tank Cleaning", "Emergency Plumbing"],
        "bio": "With 14+ years serving Indiranagar, Koramangala, and Whitefield in Bengaluru, Rajesh specializes in concealed leak detection, solar/electric geyser installations, and apartment plumbing maintenance with transparent INR pricing.",
        "trustBadges": ["Aadhaar Verified", "Background Checked", "Emergency 24/7", "Top Rated Bengaluru"],
        "portfolioImages": [
            "https://images.unsplash.com/photo-1584622650111-993a426fbf0a?w=800&auto=format&fit=crop&q=80",
            "https://images.unsplash.com/photo-1507652313519-d4e9174996dd?w=800&auto=format&fit=crop&q=80",
            "https://images.unsplash.com/photo-1620626011761-996317b8d101?w=800&auto=format&fit=crop&q=80",
        ],
        "servicesOffered": [
            {"title": "Concealed Pipe Leak Detection", "subtext": "Non-destructive moisture & pressure testing", "price": 799.00},
            {"title": "Instant & Storage Geyser Installation", "subtext": "Complete mounting, inlet/outlet valves, and safety check", "price": 650.00},
            {"title": "Blocked Drain & Kitchen Sink Clearing", "subtext": "High-pressure jetting and trap cleaning", "price": 499.00},
        ],
    },
    {
        "email": "priya.kulkarni@promarket.in",
        "name": "Priya Kulkarni",
        "phone": "+919820456702",
        "title": "Licensed Electrician & Inverter/EV Specialist",
        "trade": "Electrical",
        "category": "Electrical",
        "yearsExperience": 11,
        "ratingAvg": 4.92,
        "reviewCount": 185,
        "hourlyRate": 600.0,
        "verified": True,
        "location": "Mumbai, MH",
        "latitude": 19.0760,
        "longitude": 72.8777,
        "availability": "Available Today",
        "avatar": "https://images.unsplash.com/photo-1573496359142-b8d87734a5a2?w=400&auto=format&fit=crop&q=80",
        "skills": ["MCB & DB Upgrades", "EV Charger Install", "Inverter & UPS Wiring", "Smart Switches", "Earthing Check"],
        "bio": "PWD-licensed electrical contractor in Mumbai (Bandra, Andheri, Powai) specializing in 3-phase MCB distribution boards, home inverter/UPS backup wiring, and EV home charger setups.",
        "trustBadges": ["PWD Licensed", "Aadhaar Verified", "Background Checked", "Insured"],
        "portfolioImages": [
            "https://images.unsplash.com/photo-1621905251189-08b45d6a269e?w=800&auto=format&fit=crop&q=80",
            "https://images.unsplash.com/photo-1558494949-ef010cbdcc31?w=800&auto=format&fit=crop&q=80",
            "https://images.unsplash.com/photo-1544725176-7c40e5a71c5e?w=800&auto=format&fit=crop&q=80",
        ],
        "servicesOffered": [
            {"title": "MCB Distribution Board Replacement", "subtext": "Complete 3-phase/single-phase DB upgrade with RCCB protection", "price": 1800.00},
            {"title": "Home EV Charger Installation", "subtext": "Dedicated 16A/32A socket and earthing verification", "price": 2499.00},
            {"title": "Inverter & Battery Backup Wiring", "subtext": "Clean changeover wiring for apartments", "price": 999.00},
        ],
    },
    {
        "email": "vikram.singh@promarket.in",
        "name": "Vikram Singh",
        "phone": "+919811789003",
        "title": "Interior, Exterior & Waterproofing Painter",
        "trade": "Painting",
        "category": "Painting",
        "yearsExperience": 9,
        "ratingAvg": 4.88,
        "reviewCount": 142,
        "hourlyRate": 450.0,
        "verified": True,
        "location": "Gurugram, HR",
        "latitude": 28.4595,
        "longitude": 77.0266,
        "availability": "Available Tomorrow",
        "avatar": "https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=400&auto=format&fit=crop&q=80",
        "skills": ["Asian Paints Royale", "Monsoon Waterproofing", "Wall Putty & Primer", "Texture Painting", "Wood Polish"],
        "bio": "Delivering dust-free apartment painting and damp-proof monsoon coatings across Delhi NCR and Gurugram. Known for crisp masking, Birla White putty finish, and on-time handover.",
        "trustBadges": ["Aadhaar Verified", "Background Checked", "Zero-VOC Specialist"],
        "portfolioImages": [
            "https://images.unsplash.com/photo-1589939705384-5185137a7f0f?w=800&auto=format&fit=crop&q=80",
            "https://images.unsplash.com/photo-1562259949-e8e7689d7828?w=800&auto=format&fit=crop&q=80",
        ],
        "servicesOffered": [
            {"title": "2BHK Full Interior Repainting", "subtext": "2 coats putty, 1 coat primer, 2 coats emulsion", "price": 12500.00},
            {"title": "Terrace & Wall Waterproofing", "subtext": "Crack filling and elastomeric damp-proof coat", "price": 3200.00},
        ],
    },
    {
        "email": "lakshmi.venkatesh@promarket.in",
        "name": "Lakshmi Venkatesh",
        "phone": "+919840234504",
        "title": "Deep Home & Kitchen Sanitization Expert",
        "trade": "Cleaning",
        "category": "Cleaning",
        "yearsExperience": 8,
        "ratingAvg": 4.94,
        "reviewCount": 210,
        "hourlyRate": 400.0,
        "verified": True,
        "location": "Chennai, TN",
        "latitude": 13.0827,
        "longitude": 80.2707,
        "availability": "Available Today",
        "avatar": "https://images.unsplash.com/photo-1580489944761-15a19d654956?w=400&auto=format&fit=crop&q=80",
        "skills": ["Kitchen Chimney Degreasing", "Bathroom Descaling", "Sofa & Mattress Steam", "Move-In Deep Clean"],
        "bio": "Eco-friendly deep cleaning specialist serving Adyar, Anna Nagar, and OMR in Chennai. Uses hospital-grade steam sanitization and non-toxic descalers for spotless kitchens and bathrooms.",
        "trustBadges": ["Aadhaar Verified", "Eco-Safe Chemicals", "Top Rated Chennai"],
        "portfolioImages": [
            "https://images.unsplash.com/photo-1581578731548-c646400cc692?w=800&auto=format&fit=crop&q=80",
        ],
        "servicesOffered": [
            {"title": "Full 3BHK Deep Cleaning", "subtext": "Floor scrubbing, bathroom descaling, and balcony wash", "price": 3499.00},
            {"title": "Modular Kitchen & Chimney Degreasing", "subtext": "Filter soak, hob detailing, and cabinet sanitization", "price": 1299.00},
        ],
    },
    {
        "email": "arjun.reddy@promarket.in",
        "name": "Arjun Reddy",
        "phone": "+919849567805",
        "title": "Split AC & HVAC Technician",
        "trade": "HVAC",
        "category": "HVAC",
        "yearsExperience": 10,
        "ratingAvg": 4.90,
        "reviewCount": 164,
        "hourlyRate": 550.0,
        "verified": True,
        "location": "Hyderabad, TS",
        "latitude": 17.3850,
        "longitude": 78.4867,
        "availability": "Available Today",
        "avatar": "https://images.unsplash.com/photo-1500648767791-00dcc994a43e?w=400&auto=format&fit=crop&q=80",
        "skills": ["Split AC Foam Jet", "Gas Refilling (R32/R410A)", "PCB Repair", "AC Uninstallation & Shifting"],
        "bio": "Certified HVAC technician in Hyderabad (Jubilee Hills, Gachibowli, Madhapur) handling inverter split AC foam-jet servicing, refrigerant leak brazing, and seasonal maintenance.",
        "trustBadges": ["Aadhaar Verified", "Inverter AC Specialist", "90-Day Service Warranty"],
        "portfolioImages": [
            "https://images.unsplash.com/photo-1621905252507-b35492cc74b4?w=800&auto=format&fit=crop&q=80",
        ],
        "servicesOffered": [
            {"title": "Foam-Jet Split AC Service", "subtext": "Indoor coil jet wash, drain line flush, and cooling check", "price": 599.00},
            {"title": "AC Gas Refill & Leak Test", "subtext": "Nitrogen pressure test + R32/R410A top-up", "price": 2400.00},
        ],
    },
    {
        "email": "suresh.patil@promarket.in",
        "name": "Suresh Patil",
        "phone": "+919822345606",
        "title": "Carpentry, Modular Fitting & Handyman",
        "trade": "Handyman",
        "category": "Handyman",
        "yearsExperience": 12,
        "ratingAvg": 4.86,
        "reviewCount": 131,
        "hourlyRate": 450.0,
        "verified": True,
        "location": "Pune, MH",
        "latitude": 18.5204,
        "longitude": 73.8567,
        "availability": "Available Tomorrow",
        "avatar": "https://images.unsplash.com/photo-1506794778202-cad84cf45f1d?w=400&auto=format&fit=crop&q=80",
        "skills": ["Modular Wardrobe Repair", "Door Lock & Hinge Fix", "TV Wall Mounting", "Curtain & Drill Work"],
        "bio": "Precision carpenter and handyman across Kothrud, Baner, and Viman Nagar in Pune. Handles Hettich/Ebco soft-close hinges, TV wall mounts, and custom wooden shelving.",
        "trustBadges": ["Aadhaar Verified", "Background Checked"],
        "portfolioImages": [
            "https://images.unsplash.com/photo-1504148455328-c376907d081c?w=800&auto=format&fit=crop&q=80",
        ],
        "servicesOffered": [
            {"title": "TV Wall Mount & Cable Concealment", "subtext": "Laser-leveled bracket installation up to 65-inch TVs", "price": 699.00},
            {"title": "Cupboard Hinge & Channel Replacement", "subtext": "Soft-close hydraulic hinge & drawer slider fitting", "price": 499.00},
        ],
    },
    {
        "email": "meera.menon@promarket.in",
        "name": "Meera Menon",
        "phone": "+919847678907",
        "title": "Solar & Smart Home Electrical Specialist",
        "trade": "Electrical",
        "category": "Electrical",
        "yearsExperience": 7,
        "ratingAvg": 4.91,
        "reviewCount": 98,
        "hourlyRate": 550.0,
        "verified": True,
        "location": "Kochi, KL",
        "latitude": 9.9312,
        "longitude": 76.2673,
        "availability": "Available Today",
        "avatar": "https://images.unsplash.com/photo-1544005313-94ddf0286df2?w=400&auto=format&fit=crop&q=80",
        "skills": ["Rooftop Solar Tie-In", "Smart Home Automation", "Surge Protection", "Ceiling Fan & Chandelier"],
        "bio": "Serving Ernakulam and Kakkanad in Kochi with KSEB-compliant rooftop solar inverter wiring, lightning surge protection, and smart home switch retrofits.",
        "trustBadges": ["KSEB Wireman Permit", "Aadhaar Verified", "Solar Certified"],
        "portfolioImages": [
            "https://images.unsplash.com/photo-1509391366360-2e959784a276?w=800&auto=format&fit=crop&q=80",
        ],
        "servicesOffered": [
            {"title": "Whole-Home Surge Protector Install", "subtext": "Type-2 SPD installation at main DB for monsoon safety", "price": 1499.00},
            {"title": "BLDC Ceiling Fan Installation", "subtext": "Energy-efficient fan mounting and regulator setup", "price": 399.00},
        ],
    },
]


async def seed_database(db: AsyncSession) -> int:
    """Idempotently seed categories, Indian customers (Role.USER), and Indian professionals (Role.EMPLOYEE)."""
    logger.info("Starting Indian market database seeding...")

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

    # 1b. Upsert Indian Customer / Employer Accounts (Role.USER)
    for cust in SEED_CUSTOMERS:
        stmt = select(User).where(User.email == cust["email"])
        res = await db.execute(stmt)
        cust_user = res.scalar_one_or_none()
        if cust_user is None:
            cust_user = User(
                firebase_uid=cust["firebase_uid"],
                email=cust["email"],
                name=cust["name"],
                phone=cust["phone"],
                role=Role.USER,
            )
            db.add(cust_user)
            await db.commit()
        else:
            cust_user.name = cust["name"]
            cust_user.phone = cust["phone"]
            await db.commit()

    # 2. Upsert Each Indian Professional (Role.EMPLOYEE)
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
                phone=entry.get("phone"),
                role=Role.EMPLOYEE,
            )
            db.add(user)
            await db.commit()
            await db.refresh(user)
        else:
            user.name = entry["name"]
            user.phone = entry.get("phone")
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

        logger.info("Successfully seeded Indian professional: %s (%s)", entry["name"], entry["location"])
        seeded_count += 1

    logger.info("Indian database seeding complete! Total professionals seeded: %d", seeded_count)
    return seeded_count


async def main():
    async with async_session_factory() as db:
        await seed_database(db)


if __name__ == "__main__":
    asyncio.run(main())
