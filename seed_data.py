"""
Skrip pengisian data awal (seed data) untuk GAMEZONE TOPUP:
- Kategori game
- 12 game awal beserta konfigurasi form ID
- Paket produk top-up dinamis untuk seluruh 12 game
- Contoh voucher promo aktif
- Pengaturan awal website
Catatan: Tidak membuat password admin plaintext di dalam kode. Gunakan `python init_db.py --create-admin`.
"""

from datetime import datetime, timedelta
from app import create_app
from models import db, Category, Game, Product, Voucher, Setting


CATEGORIES_SEED = [
    {"name": "MOBA", "slug": "moba", "icon": "swords"},
    {"name": "Battle Royale", "slug": "battle-royale", "icon": "crosshair"},
    {"name": "RPG", "slug": "rpg", "icon": "sparkles"},
    {"name": "FPS", "slug": "fps", "icon": "target"},
    {"name": "Sandbox", "slug": "sandbox", "icon": "blocks"},
    {"name": "Strategy", "slug": "strategy", "icon": "shield"},
    {"name": "Survival", "slug": "survival", "icon": "flame"},
]

GAMES_SEED = [
    {
        "name": "Mobile Legends",
        "slug": "mobile-legends",
        "category_slug": "moba",
        "publisher": "Moonton",
        "description": "Top up Diamonds Mobile Legends: Bang Bang resmi dengan harga transparan dan pilihan nominal lengkap untuk skin, Starlight, maupun event.",
        "id_guide": "Buka game Mobile Legends, klik ikon Profil di pojok kiri atas. User ID dan Zone ID (di dalam tanda kurung) tertera di bawah nickname Anda.",
        "user_id_label": "User ID",
        "user_id_placeholder": "Contoh: 123456789",
        "requires_server_id": True,
        "server_label": "Zone ID",
        "server_placeholder": "Contoh: 1234",
        "accent_gradient": "linear-gradient(135deg, #2563EB 0%, #7C3AED 100%)",
        "is_popular": True,
        "is_new": False,
        "is_bestseller": True,
        "rating": 4.9,
        "total_sales": 1420,
        "products": [
            ("86 Diamonds", "86", "Diamonds", 22000, 24000, "ML86", "Populer"),
            ("172 Diamonds", "172", "Diamonds", 43500, 47000, "ML172", ""),
            ("257 Diamonds", "257", "Diamonds", 65000, 70000, "ML257", "Hemat"),
            ("344 Diamonds", "344", "Diamonds", 86500, 92000, "ML344", ""),
            ("514 Diamonds", "514", "Diamonds", 129000, 138000, "ML514", "Best Seller"),
            ("706 Diamonds", "706", "Diamonds", 176000, None, "ML706", ""),
        ],
    },
    {
        "name": "Free Fire",
        "slug": "free-fire",
        "category_slug": "battle-royale",
        "publisher": "Garena",
        "description": "Isi ulang Diamonds Free Fire & Free Fire MAX untuk membeli Booyah Pass, bundle kolaborasi, dan skin senjata favorit.",
        "id_guide": "Masuk ke lobi Free Fire, klik banner Profil di pojok kiri atas. Salin angka Player ID di bawah nama karakter Anda.",
        "user_id_label": "Player ID",
        "user_id_placeholder": "Contoh: 1928374650",
        "requires_server_id": False,
        "server_label": "Server ID",
        "server_placeholder": "",
        "accent_gradient": "linear-gradient(135deg, #EA580C 0%, #DC2626 100%)",
        "is_popular": True,
        "is_new": False,
        "is_bestseller": True,
        "rating": 4.9,
        "total_sales": 1280,
        "products": [
            ("70 Diamonds", "70", "Diamonds", 10000, 12000, "FF70", "Populer"),
            ("140 Diamonds", "140", "Diamonds", 19500, 22000, "FF140", ""),
            ("355 Diamonds", "355", "Diamonds", 48500, 52000, "FF355", "Best Seller"),
            ("720 Diamonds", "720", "Diamonds", 96000, 102000, "FF720", "Hemat"),
            ("1450 Diamonds", "1450", "Diamonds", 192000, None, "FF1450", ""),
        ],
    },
    {
        "name": "PUBG Mobile",
        "slug": "pubg-mobile",
        "category_slug": "battle-royale",
        "publisher": "Tencent Games",
        "description": "Top up Unknown Cash (UC) PUBG Mobile Indonesia untuk membuka Royale Pass, peti eksklusif, dan upgrade senjata.",
        "id_guide": "Klik foto profil di pojok kiri atas layar lobi PUBG Mobile. Character ID berupa deretan angka berada tepat di bawah avatar Anda.",
        "user_id_label": "Character ID",
        "user_id_placeholder": "Contoh: 5123456789",
        "requires_server_id": False,
        "server_label": "Server",
        "server_placeholder": "",
        "accent_gradient": "linear-gradient(135deg, #D97706 0%, #B45309 100%)",
        "is_popular": True,
        "is_new": False,
        "is_bestseller": True,
        "rating": 4.8,
        "total_sales": 980,
        "products": [
            ("60 UC", "60", "UC", 14500, 16000, "PUBG60", "Populer"),
            ("325 UC", "325", "UC", 74000, 79000, "PUBG325", "Best Seller"),
            ("660 UC", "660", "UC", 148000, 155000, "PUBG660", "Hemat"),
            ("1800 UC", "1800", "UC", 370000, 390000, "PUBG1800", ""),
        ],
    },
    {
        "name": "Genshin Impact",
        "slug": "genshin-impact",
        "category_slug": "rpg",
        "publisher": "HoYoverse",
        "description": "Beli Genesis Crystals & Blessing of the Welkin Moon Genshin Impact untuk gacha karakter limited di server Asia, America, Europe, atau TW/HK/MO.",
        "id_guide": "Login ke Genshin Impact, UID selalu terlihat di pojok kanan bawah layar. Pastikan memasukkan Server sesuai region akun (misal: Asia).",
        "user_id_label": "UID",
        "user_id_placeholder": "Contoh: 801234567",
        "requires_server_id": True,
        "server_label": "Server Region",
        "server_placeholder": "Asia / America / Europe / TW-HK-MO",
        "accent_gradient": "linear-gradient(135deg, #4F46E5 0%, #0EA5E9 100%)",
        "is_popular": True,
        "is_new": False,
        "is_bestseller": True,
        "rating": 4.9,
        "total_sales": 910,
        "products": [
            ("60 Genesis Crystals", "60", "Genesis Crystals", 15000, 16500, "GI60", ""),
            ("300 Genesis Crystals", "300", "Genesis Crystals", 73000, 79000, "GI300", "Populer"),
            ("980 Genesis Crystals", "980", "Genesis Crystals", 225000, 245000, "GI980", "Hemat"),
            ("1980 Genesis Crystals", "1980", "Genesis Crystals", 445000, None, "GI1980", ""),
            ("Blessing of the Welkin Moon", "1", "Welkin", 72000, 79000, "GIWELKIN", "Best Seller"),
        ],
    },
    {
        "name": "Valorant",
        "slug": "valorant",
        "category_slug": "fps",
        "publisher": "Riot Games",
        "description": "Top up Valorant Points (VP) region Indonesia untuk membeli Battle Pass dan bundle skin senjata eksklusif di Night Market.",
        "id_guide": "Arahkan kursor ke profil kanan atas di client Valorant untuk melihat Riot ID lengkap beserta tag (Contoh: PlayerName#ID1).",
        "user_id_label": "Riot ID (Nama#Tag)",
        "user_id_placeholder": "Contoh: AgentID#2026",
        "requires_server_id": False,
        "server_label": "Server",
        "server_placeholder": "",
        "accent_gradient": "linear-gradient(135deg, #E11D48 0%, #9F1239 100%)",
        "is_popular": True,
        "is_new": False,
        "is_bestseller": True,
        "rating": 4.9,
        "total_sales": 860,
        "products": [
            ("475 VP", "475", "VP", 54000, 58000, "VAL475", ""),
            ("1000 VP", "1000", "VP", 108000, 115000, "VAL1000", "Populer"),
            ("2050 VP", "2050", "VP", 215000, 228000, "VAL2050", "Best Seller"),
            ("3650 VP", "3650", "VP", 375000, 395000, "VAL3650", "Hemat"),
            ("5350 VP", "5350", "VP", 540000, None, "VAL5350", ""),
        ],
    },
    {
        "name": "Call of Duty Mobile",
        "slug": "call-of-duty-mobile",
        "category_slug": "fps",
        "publisher": "Garena",
        "description": "Top up CP (COD Points) Call of Duty: Mobile Garena Indonesia untuk Battle Pass, Mythic Drop, dan Lucky Draw.",
        "id_guide": "Buka Pengaturan (ikon gerigi) > Lainnya (Legal & Privacy) lalu salin OpenID Anda.",
        "user_id_label": "OpenID",
        "user_id_placeholder": "Contoh: 678901234567890",
        "requires_server_id": False,
        "server_label": "Server",
        "server_placeholder": "",
        "accent_gradient": "linear-gradient(135deg, #334155 0%, #0F172A 100%)",
        "is_popular": True,
        "is_new": False,
        "is_bestseller": False,
        "rating": 4.8,
        "total_sales": 540,
        "products": [
            ("31 CP", "31", "CP", 5000, None, "CODM31", ""),
            ("127 CP", "127", "CP", 19500, 22000, "CODM127", "Populer"),
            ("320 CP", "320", "CP", 48000, 52000, "CODM320", "Best Seller"),
            ("645 CP", "645", "CP", 95000, 102000, "CODM645", ""),
        ],
    },
    {
        "name": "Honkai: Star Rail",
        "slug": "honkai-star-rail",
        "category_slug": "rpg",
        "publisher": "HoYoverse",
        "description": "Top up Oneiric Shard & Express Supply Pass Honkai: Star Rail untuk Warp karakter dan Light Cone favoritmu.",
        "id_guide": "UID berada di pojok kiri bawah layar saat masuk ke dalam game Honkai: Star Rail.",
        "user_id_label": "UID",
        "user_id_placeholder": "Contoh: 809876543",
        "requires_server_id": True,
        "server_label": "Server Region",
        "server_placeholder": "Asia / America / Europe",
        "accent_gradient": "linear-gradient(135deg, #6366F1 0%, #9333EA 100%)",
        "is_popular": False,
        "is_new": True,
        "is_bestseller": True,
        "rating": 4.9,
        "total_sales": 620,
        "products": [
            ("60 Oneiric Shards", "60", "Oneiric Shards", 15000, None, "HSR60", ""),
            ("300 Oneiric Shards", "300", "Oneiric Shards", 73000, 79000, "HSR300", "Populer"),
            ("980 Oneiric Shards", "980", "Oneiric Shards", 225000, 245000, "HSR980", ""),
            ("Express Supply Pass", "1", "Pass", 72000, 79000, "HSRPASS", "Best Seller"),
        ],
    },
    {
        "name": "Roblox",
        "slug": "roblox",
        "category_slug": "sandbox",
        "publisher": "Roblox Corporation",
        "description": "Voucher dan top-up Robux untuk membeli item avatar, gamepass, dan aksesoris di berbagai pengalaman Roblox.",
        "id_guide": "Masukkan Username akun Roblox Anda (tanpa tanda @).",
        "user_id_label": "Username Roblox",
        "user_id_placeholder": "Contoh: GamerKeren2026",
        "requires_server_id": False,
        "server_label": "Server",
        "server_placeholder": "",
        "accent_gradient": "linear-gradient(135deg, #0284C7 0%, #2563EB 100%)",
        "is_popular": False,
        "is_new": True,
        "is_bestseller": False,
        "rating": 4.8,
        "total_sales": 490,
        "products": [
            ("80 Robux", "80", "Robux", 16000, None, "RBX80", ""),
            ("400 Robux", "400", "Robux", 76000, 82000, "RBX400", "Populer"),
            ("800 Robux", "800", "Robux", 149000, 159000, "RBX800", "Best Seller"),
            ("1700 Robux", "1700", "Robux", 299000, None, "RBX1700", ""),
        ],
    },
    {
        "name": "Arena of Valor",
        "slug": "arena-of-valor",
        "category_slug": "moba",
        "publisher": "Garena",
        "description": "Isi Voucher Arena of Valor (AOV) untuk membuka Codex, hero baru, dan skin eksklusif.",
        "id_guide": "Buka menu Pengaturan > Umum, lalu klik tombol OpenID untuk menyalin nomor OpenID akun AOV Anda.",
        "user_id_label": "OpenID AOV",
        "user_id_placeholder": "Contoh: 123456789012",
        "requires_server_id": False,
        "server_label": "Server",
        "server_placeholder": "",
        "accent_gradient": "linear-gradient(135deg, #1D4ED8 0%, #0F766E 100%)",
        "is_popular": False,
        "is_new": False,
        "is_bestseller": False,
        "rating": 4.7,
        "total_sales": 280,
        "products": [
            ("40 Vouchers", "40", "Vouchers", 10000, None, "AOV40", ""),
            ("90 Vouchers", "90", "Vouchers", 21000, 23000, "AOV90", "Populer"),
            ("230 Vouchers", "230", "Vouchers", 52000, None, "AOV230", ""),
            ("470 Vouchers", "470", "Vouchers", 102000, None, "AOV470", ""),
        ],
    },
    {
        "name": "Clash of Clans",
        "slug": "clash-of-clans",
        "category_slug": "strategy",
        "publisher": "Supercell",
        "description": "Top up Gems dan Gold Pass Clash of Clans untuk mempercepat upgrade Town Hall dan pasukan desa Anda.",
        "id_guide": "Klik level XP di pojok kiri atas game Clash of Clans, lalu salin Player Tag (diawali tanda #).",
        "user_id_label": "Player Tag",
        "user_id_placeholder": "Contoh: #2PP8LQ9Y",
        "requires_server_id": False,
        "server_label": "Server",
        "server_placeholder": "",
        "accent_gradient": "linear-gradient(135deg, #16A34A 0%, #15803D 100%)",
        "is_popular": False,
        "is_new": True,
        "is_bestseller": False,
        "rating": 4.8,
        "total_sales": 340,
        "products": [
            ("80 Gems", "80", "Gems", 15500, None, "COC80", ""),
            ("500 Gems", "500", "Gems", 75000, 79000, "COC500", "Populer"),
            ("1200 Gems", "1200", "Gems", 149000, 159000, "COC1200", ""),
            ("Gold Pass", "1", "Gold Pass", 105000, 112000, "COCGP", "Best Seller"),
        ],
    },
    {
        "name": "Undawn",
        "slug": "undawn",
        "category_slug": "survival",
        "publisher": "Garena",
        "description": "Top up RC (Raven Credits) Undawn Garena untuk kebutuhan survival, outfit, dan perlengkapan tempur.",
        "id_guide": "Klik profil karakter di pojok kiri atas dalam game Undawn untuk melihat dan menyalin Player ID.",
        "user_id_label": "Player ID",
        "user_id_placeholder": "Contoh: 4001234567",
        "requires_server_id": False,
        "server_label": "Server",
        "server_placeholder": "",
        "accent_gradient": "linear-gradient(135deg, #0D9488 0%, #1E293B 100%)",
        "is_popular": False,
        "is_new": True,
        "is_bestseller": False,
        "rating": 4.7,
        "total_sales": 210,
        "products": [
            ("80 RC", "80", "RC", 15000, None, "UND80", ""),
            ("250 RC", "250", "RC", 45000, 49000, "UND250", "Populer"),
            ("450 RC", "450", "RC", 78000, None, "UND450", ""),
            ("920 RC", "920", "RC", 154000, None, "UND920", ""),
        ],
    },
    {
        "name": "Point Blank",
        "slug": "point-blank",
        "category_slug": "fps",
        "publisher": "Zepetto",
        "description": "Top up PB Cash Point Blank Zepetto Indonesia untuk membeli senjata, karakter, dan item kompetisi.",
        "id_guide": "Masukkan ID Login Point Blank Zepetto Anda dengan benar.",
        "user_id_label": "Zepetto ID",
        "user_id_placeholder": "Contoh: trooper_id",
        "requires_server_id": False,
        "server_label": "Server",
        "server_placeholder": "",
        "accent_gradient": "linear-gradient(135deg, #7C3AED 0%, #312E81 100%)",
        "is_popular": False,
        "is_new": False,
        "is_bestseller": False,
        "rating": 4.8,
        "total_sales": 395,
        "products": [
            ("1.200 PB Cash", "1200", "PB Cash", 11000, None, "PB1200", ""),
            ("2.400 PB Cash", "2400", "PB Cash", 21500, 23000, "PB2400", "Populer"),
            ("6.000 PB Cash", "6000", "PB Cash", 52500, 56000, "PB6000", "Best Seller"),
            ("12.000 PB Cash", "12000", "PB Cash", 103000, None, "PB12000", ""),
        ],
    },
]

SETTINGS_SEED = [
    ("site_name", "GAMEZONE TOPUP", "general"),
    ("site_tagline", "Top Up All Game Lebih Mudah, Cepat & Aman", "general"),
    ("contact_whatsapp", "6281234567890", "contact"),
    ("contact_email", "support@gamezonetopup.id", "contact"),
    ("promo_banner_badge", "Diskon hingga 50%", "banner"),
    ("promo_banner_title", "TOP UP ALL GAME LEBIH MUDAH, CEPAT & AMAN", "banner"),
    ("promo_banner_subtitle", "Pilih dari 12+ game favorit dengan harga transparan, kode voucher spesial, dan pantauan transaksi real-time.", "banner"),
    ("payment_info_note", "Mode Simulasi & Verifikasi Manual: Pembayaran belum terhubung ke payment gateway eksternal.", "payment"),
    ("bank_bca", "1234567890 a.n. PT Gamezone Digital Nusantara", "payment"),
    ("bank_bri", "001201009988501 a.n. PT Gamezone Digital Nusantara", "payment"),
    ("bank_mandiri", "1330099887766 a.n. PT Gamezone Digital Nusantara", "payment"),
    ("ewallet_number", "0812-3456-7890 a.n. GAMEZONE TOPUP", "payment"),
]


def run_seed():
    app = create_app()
    with app.app_context():
        db.create_all()

        # 1. Seed Kategori
        cat_map = {}
        for cat_data in CATEGORIES_SEED:
            cat = Category.query.filter_by(slug=cat_data["slug"]).first()
            if not cat:
                cat = Category(**cat_data)
                db.session.add(cat)
                db.session.flush()
            cat_map[cat.slug] = cat

        # 2. Seed 12 Game & Produk Top Up
        games_created = 0
        products_created = 0
        for g_data in GAMES_SEED:
            game = Game.query.filter_by(slug=g_data["slug"]).first()
            if not game:
                game = Game(
                    category_id=cat_map[g_data["category_slug"]].id,
                    name=g_data["name"],
                    slug=g_data["slug"],
                    publisher=g_data["publisher"],
                    description=g_data["description"],
                    id_guide=g_data["id_guide"],
                    user_id_label=g_data["user_id_label"],
                    user_id_placeholder=g_data["user_id_placeholder"],
                    requires_server_id=g_data["requires_server_id"],
                    server_label=g_data["server_label"],
                    server_placeholder=g_data["server_placeholder"],
                    accent_gradient=g_data["accent_gradient"],
                    is_popular=g_data["is_popular"],
                    is_new=g_data["is_new"],
                    is_bestseller=g_data["is_bestseller"],
                    is_active=True,
                    rating=g_data["rating"],
                    total_sales=g_data["total_sales"],
                )
                db.session.add(game)
                db.session.flush()
                games_created += 1

            # Seed produk jika belum ada untuk game tersebut
            if game.products.count() == 0:
                for idx, prod in enumerate(g_data["products"], start=1):
                    p_name, nominal, unit, price, orig_price, sku, badge = prod
                    db.session.add(
                        Product(
                            game_id=game.id,
                            name=p_name,
                            nominal=nominal,
                            unit=unit,
                            price=price,
                            original_price=orig_price,
                            sku_code=sku,
                            badge=badge or None,
                            sort_order=idx,
                            is_active=True,
                        )
                    )
                    products_created += 1

        # 3. Seed Voucher Contoh
        now = datetime.now()
        vouchers_seed = [
            {
                "code": "GAMEZONE10",
                "title": "Diskon Member Baru 10%",
                "description": "Potongan 10% hingga Rp 15.000 untuk semua game dengan minimal belanja Rp 20.000.",
                "discount_type": "percent",
                "discount_value": 10,
                "min_purchase": 20000,
                "max_discount": 15000,
                "usage_limit": 500,
                "start_date": now - timedelta(days=1),
                "end_date": now + timedelta(days=90),
                "is_active": True,
            },
            {
                "code": "HEMAT5000",
                "title": "Potongan Langsung Rp 5.000",
                "description": "Hemat langsung Rp 5.000 untuk transaksi minimal Rp 40.000.",
                "discount_type": "fixed",
                "discount_value": 5000,
                "min_purchase": 40000,
                "max_discount": None,
                "usage_limit": 300,
                "start_date": now - timedelta(days=1),
                "end_date": now + timedelta(days=60),
                "is_active": True,
            },
            {
                "code": "GAMEZONE50",
                "title": "Flash Promo Diskon 50%",
                "description": "Diskon spesial 50% (maksimal potongan Rp 25.000) dengan minimal pembelian Rp 50.000.",
                "discount_type": "percent",
                "discount_value": 50,
                "min_purchase": 50000,
                "max_discount": 25000,
                "usage_limit": 100,
                "start_date": now - timedelta(days=1),
                "end_date": now + timedelta(days=45),
                "is_active": True,
            },
        ]

        vouchers_created = 0
        for v_data in vouchers_seed:
            if not Voucher.query.filter_by(code=v_data["code"]).first():
                db.session.add(Voucher(**v_data))
                vouchers_created += 1

        # 4. Seed Pengaturan Website
        for key, value, group_name in SETTINGS_SEED:
            if not Setting.query.filter_by(key=key).first():
                db.session.add(Setting(key=key, value=value, group_name=group_name))

        db.session.commit()
        print("[OK] Seed data berhasil dijalankan!")
        print(f"     - Kategori        : {len(CATEGORIES_SEED)}")
        print(f"     - Game baru       : {games_created} (Total di DB: {Game.query.count()})")
        print(f"     - Produk baru     : {products_created} (Total di DB: {Product.query.count()})")
        print(f"     - Voucher baru    : {vouchers_created} (Total di DB: {Voucher.query.count()})")
        print("     - Selanjutnya buat akun Admin dengan: python init_db.py --create-admin")


if __name__ == "__main__":
    run_seed()