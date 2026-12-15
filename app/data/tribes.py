"""Approved Kenyan tribes/communities.

This list is deliberately separate from story logic. On startup it is seeded into
the `tribes` collection (existing entries are never overwritten), so administrators
can later add entries or descriptions in the database without touching story code.
Extend or correct this list as the platform's cultural advisors see fit.
"""

APPROVED_TRIBES: list[dict[str, str | None]] = [
    {"name": name, "description": None}
    for name in [
        "Aweer (Boni)",
        "Bajuni",
        "Borana",
        "Burji",
        "Dasenach",
        "El Molo",
        "Embu",
        "Gabra",
        "Gosha",
        "Kalenjin",
        "Kamba",
        "Kikuyu",
        "Kisii",
        "Kuria",
        "Luhya",
        "Luo",
        "Maasai",
        "Malakote",
        "Mbeere",
        "Meru",
        "Mijikenda",
        "Njemps",
        "Nubi",
        "Ogiek",
        "Orma",
        "Pokomo",
        "Pokot",
        "Rendille",
        "Sakuye",
        "Samburu",
        "Sengwer",
        "Somali",
        "Suba",
        "Swahili",
        "Taita",
        "Taveta",
        "Teso",
        "Tharaka",
        "Turkana",
    ]
]
