from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash
from models import db, Category, Game, Voucher, Testimonial
from utils.helpers import get_current_user

main_bp = Blueprint("main", __name__)

DEFAULT_TESTIMONIALS = [
    {
        "name": "Raka Pratama",
        "game_name": "Mobile Legends",
        "rating": 5,
        "comment": "Tampilan simpel, gampang pilih nominal diamond, dan status transaksinya jelas banget dipantau.",
    },
    {
        "name": "Nadia Putri",
        "game_name": "Genshin Impact",
        "rating": 5,
        "comment": "Harga Genesis Crystals bersahabat, kode voucher langsung kepotong otomatis pas checkout.",
    },
    {
        "name": "Dimas Saputra",
        "game_name": "Valorant",
        "rating": 5,
        "comment": "Admin fast response saat verifikasi pembayaran dan riwayat transaksi tersimpan rapi di akun.",
    },
    {
        "name": "Fajar Hidayat",
        "game_name": "Free Fire",
        "rating": 5,
        "comment": "Top up 355 diamond buat Booyah Pass lancar jaya, pakai QRIS praktis banget tinggal scan.",
    },
    {
        "name": "Aulia Rahma",
        "game_name": "Honkai: Star Rail",
        "rating": 5,
        "comment": "Suka banget sama halaman cek transaksinya, ada timeline jadi tahu pesanan lagi di tahap mana.",
    },
    {
        "name": "Bagas Kurniawan",
        "game_name": "PUBG Mobile",
        "rating": 5,
        "comment": "Sudah langganan beli UC di sini tiap musim Royale Pass, harga transparan tanpa biaya aneh-aneh.",
    },
    {
        "name": "Siti Aisyah",
        "game_name": "Roblox",
        "rating": 4,
        "comment": "Beli Robux buat adik gampang banget dari HP, tampilannya ringan dan tidak ribet.",
    },
    {
        "name": "Reza Mahendra",
        "game_name": "Call of Duty Mobile",
        "rating": 5,
        "comment": "Voucher GAMEZONE10 beneran kepakai dan langsung mengurangi total tagihan. Recommended!",
    },
]

DEFAULT_FAQS = [
    {
        "q": "Bagaimana cara melakukan top-up di GAMEZONE TOPUP?",
        "a": "Pilih game favorit Anda, masukkan User ID (dan Server/Zone ID jika diminta), pilih nominal produk, masukkan kode voucher bila ada, lalu lanjutkan ke halaman checkout dan pembayaran.",
    },
    {
        "q": "Apakah produk langsung terkirim otomatis setelah menekan tombol bayar?",
        "a": "Pada versi saat ini, pembayaran menggunakan simulasi dan verifikasi manual oleh admin. Setelah admin memverifikasi pembayaran dan memproses pesanan, status pengiriman akan diperbarui di halaman Cek Transaksi.",
    },
    {
        "q": "Metode pembayaran apa saja yang tersedia?",
        "a": "Tersedia pilihan QRIS, DANA, OVO, GoPay, ShopeePay, Transfer BCA, Transfer BRI, dan Transfer Mandiri.",
    },
    {
        "q": "Bagaimana cara mengecek status pesanan saya?",
        "a": "Buka menu Cek Transaksi di navbar, lalu masukkan nomor invoice atau alamat email yang digunakan saat checkout untuk melihat timeline status pesanan.",
    },
]


def _ensure_initial_testimonials():
    if Testimonial.query.count() == 0:
        for item in DEFAULT_TESTIMONIALS:
            db.session.add(Testimonial(**item, is_approved=True))
        db.session.commit()


@main_bp.route("/")
def index():
    _ensure_initial_testimonials()

    categories = Category.query.order_by(Category.name.asc()).all()
    all_games = Game.query.filter_by(is_active=True).order_by(Game.name.asc()).all()
    popular_games = (
        Game.query.filter_by(is_active=True, is_popular=True)
        .order_by(Game.total_sales.desc(), Game.name.asc())
        .limit(6)
        .all()
    )
    new_games = (
        Game.query.filter_by(is_active=True, is_new=True)
        .order_by(Game.created_at.desc())
        .limit(6)
        .all()
    )
    bestseller_games = (
        Game.query.filter_by(is_active=True, is_bestseller=True)
        .order_by(Game.total_sales.desc())
        .limit(6)
        .all()
    )
    featured_games = (
        Game.query.filter_by(is_active=True)
        .order_by(Game.total_sales.desc())
        .limit(6)
        .all()
    )

    now = datetime.now()
    active_vouchers = (
        Voucher.query.filter(
            Voucher.is_active.is_(True),
            Voucher.start_date <= now,
            Voucher.end_date >= now,
        )
        .order_by(Voucher.created_at.desc())
        .limit(3)
        .all()
    )

    testimonials = (
        Testimonial.query.filter_by(is_approved=True)
        .order_by(Testimonial.created_at.desc(), Testimonial.id.desc())
        .limit(20)
        .all()
    )

    return render_template(
        "index.html",
        categories=categories,
        all_games=all_games,
        featured_games=featured_games,
        popular_games=popular_games,
        new_games=new_games,
        bestseller_games=bestseller_games,
        active_vouchers=active_vouchers,
        testimonials=testimonials,
        faqs=DEFAULT_FAQS,
    )


@main_bp.route("/testimoni", methods=["POST"])
def add_testimonial():
    current_user = get_current_user()
    name = (request.form.get("name") or "").strip()
    game_name = (request.form.get("game_name") or "").strip()
    rating = request.form.get("rating", 5, type=int)
    comment = (request.form.get("comment") or "").strip()

    if current_user and not name:
        name = current_user.full_name

    if len(name) < 2 or len(name) > 80:
        flash("Nama harus diisi antara 2 sampai 80 karakter.", "danger")
        return redirect(url_for("main.index") + "#testimoni")

    if not game_name or len(game_name) > 80:
        flash("Pilih nama game terlebih dahulu.", "danger")
        return redirect(url_for("main.index") + "#testimoni")

    if rating < 1 or rating > 5:
        rating = 5

    if len(comment) < 6 or len(comment) > 300:
        flash("Komentar testimoni minimal 6 karakter dan maksimal 300 karakter.", "danger")
        return redirect(url_for("main.index") + "#testimoni")

    new_review = Testimonial(
        user_id=current_user.id if current_user else None,
        name=name,
        game_name=game_name,
        rating=rating,
        comment=comment,
        is_approved=True,
    )
    db.session.add(new_review)
    db.session.commit()

    flash("Terima kasih! Testimoni kamu berhasil ditambahkan.", "success")
    return redirect(url_for("main.index") + "#testimoni")


@main_bp.route("/promo")
def promo():
    vouchers = Voucher.query.order_by(Voucher.is_active.desc(), Voucher.end_date.desc()).all()
    return render_template("promo.html", vouchers=vouchers)