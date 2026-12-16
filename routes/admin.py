import os
from datetime import datetime, timedelta
from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from sqlalchemy import func
from models import (
    db,
    User,
    Category,
    Game,
    Product,
    Transaction,
    Voucher,
    SupportMessage,
    Setting,
)
from models.transaction import PAYMENT_STATUSES, DELIVERY_STATUSES
from services.supplier_service import SupplierService
from services.notification_service import NotificationService
from utils.helpers import (
    admin_required,
    get_current_user,
    slugify,
    save_uploaded_image,
    create_notification,
)

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/")
@admin_required
def dashboard():
    total_users = User.query.count()
    total_games = Game.query.count()
    total_products = Product.query.count()
    total_transactions = Transaction.query.count()
    success_transactions = Transaction.query.filter_by(payment_status="Berhasil").count()
    pending_transactions = Transaction.query.filter(
        Transaction.payment_status.in_(["Menunggu Pembayaran", "Menunggu Konfirmasi", "Diproses"])
    ).count()

    total_revenue = (
        db.session.query(func.coalesce(func.sum(Transaction.total_amount), 0))
        .filter(Transaction.payment_status.in_(["Dibayar", "Diproses", "Berhasil"]))
        .scalar()
    )

    today = datetime.now().date()
    daily_labels = []
    daily_counts = []
    daily_revenues = []
    for i in range(6, -1, -1):
        day = today - timedelta(days=i)
        start_dt = datetime.combine(day, datetime.min.time())
        end_dt = datetime.combine(day, datetime.max.time())
        count = Transaction.query.filter(
            Transaction.created_at >= start_dt, Transaction.created_at <= end_dt
        ).count()
        rev = (
            db.session.query(func.coalesce(func.sum(Transaction.total_amount), 0))
            .filter(
                Transaction.created_at >= start_dt,
                Transaction.created_at <= end_dt,
                Transaction.payment_status.in_(["Dibayar", "Diproses", "Berhasil"]),
            )
            .scalar()
        )
        daily_labels.append(day.strftime("%d/%m"))
        daily_counts.append(int(count))
        daily_revenues.append(int(rev))

    monthly_labels = []
    monthly_counts = []
    monthly_revenues = []
    cur_year, cur_month = today.year, today.month
    months_list = []
    for _ in range(6):
        months_list.append((cur_year, cur_month))
        cur_month -= 1
        if cur_month == 0:
            cur_month = 12
            cur_year -= 1
    months_list.reverse()

    bulan_short = ["", "Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]
    for yr, mo in months_list:
        start_dt = datetime(yr, mo, 1)
        if mo == 12:
            end_dt = datetime(yr + 1, 1, 1)
        else:
            end_dt = datetime(yr, mo + 1, 1)
        count = Transaction.query.filter(
            Transaction.created_at >= start_dt, Transaction.created_at < end_dt
        ).count()
        rev = (
            db.session.query(func.coalesce(func.sum(Transaction.total_amount), 0))
            .filter(
                Transaction.created_at >= start_dt,
                Transaction.created_at < end_dt,
                Transaction.payment_status.in_(["Dibayar", "Diproses", "Berhasil"]),
            )
            .scalar()
        )
        monthly_labels.append(f"{bulan_short[mo]} {yr}")
        monthly_counts.append(int(count))
        monthly_revenues.append(int(rev))

    recent_transactions = (
        Transaction.query.order_by(Transaction.created_at.desc()).limit(6).all()
    )
    open_support_count = SupportMessage.query.filter_by(status="Baru").count()

    return render_template(
        "admin/dashboard.html",
        total_users=total_users,
        total_games=total_games,
        total_products=total_products,
        total_transactions=total_transactions,
        success_transactions=success_transactions,
        pending_transactions=pending_transactions,
        total_revenue=total_revenue,
        recent_transactions=recent_transactions,
        open_support_count=open_support_count,
        chart_data={
            "daily": {
                "labels": daily_labels,
                "counts": daily_counts,
                "revenues": daily_revenues,
            },
            "monthly": {
                "labels": monthly_labels,
                "counts": monthly_counts,
                "revenues": monthly_revenues,
            },
        },
    )


# ==================== MANAJEMEN GAME ====================
@admin_bp.route("/games")
@admin_required
def games_list():
    q = request.args.get("q", "").strip()
    page = request.args.get("page", 1, type=int)

    query = Game.query
    if q:
        query = query.filter(Game.name.ilike(f"%{q}%"))

    pagination = query.order_by(Game.created_at.desc()).paginate(
        page=page, per_page=current_app.config["ITEMS_PER_PAGE"], error_out=False
    )
    categories = Category.query.order_by(Category.name.asc()).all()
    return render_template(
        "admin/games.html",
        games=pagination.items,
        pagination=pagination,
        categories=categories,
        q=q,
    )


@admin_bp.route("/categories/add", methods=["POST"])
@admin_required
def category_add():
    name = request.form.get("name", "").strip()
    if len(name) < 2:
        flash("Nama kategori minimal 2 karakter.", "danger")
        return redirect(url_for("admin.games_list"))
    slug = slugify(name)
    if Category.query.filter((Category.name.ilike(name)) | (Category.slug == slug)).first():
        flash("Kategori tersebut sudah ada.", "warning")
        return redirect(url_for("admin.games_list"))

    db.session.add(Category(name=name, slug=slug))
    db.session.commit()
    flash(f"Kategori '{name}' berhasil ditambahkan.", "success")
    return redirect(url_for("admin.games_list"))


@admin_bp.route("/games/add", methods=["GET", "POST"])
@admin_required
def game_add():
    categories = Category.query.order_by(Category.name.asc()).all()
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        category_id = request.form.get("category_id", type=int)
        publisher = request.form.get("publisher", "").strip()
        description = request.form.get("description", "").strip()
        id_guide = request.form.get("id_guide", "").strip()
        user_id_label = request.form.get("user_id_label", "User ID").strip() or "User ID"
        user_id_placeholder = (
            request.form.get("user_id_placeholder", "Masukkan User ID").strip()
            or "Masukkan User ID"
        )
        requires_server_id = request.form.get("requires_server_id") == "on"
        server_label = (
            request.form.get("server_label", "Server ID / Zone ID").strip()
            or "Server ID / Zone ID"
        )
        server_placeholder = (
            request.form.get("server_placeholder", "Contoh: 1234").strip() or "Contoh: 1234"
        )
        accent_gradient = (
            request.form.get("accent_gradient", "").strip()
            or "linear-gradient(135deg, #2563EB 0%, #7C3AED 100%)"
        )

        if not name or not category_id:
            flash("Nama game dan kategori wajib diisi.", "danger")
            return render_template("admin/game_form.html", game=None, categories=categories)

        slug = slugify(request.form.get("slug") or name)
        if Game.query.filter_by(slug=slug).first():
            slug = f"{slug}-{int(datetime.now().timestamp())}"

        image_filename = None
        if "image" in request.files and request.files["image"].filename:
            saved_name, err = save_uploaded_image(request.files["image"], "games")
            if err:
                flash(err, "danger")
                return render_template("admin/game_form.html", game=None, categories=categories)
            image_filename = saved_name

        game = Game(
            name=name,
            slug=slug,
            category_id=category_id,
            publisher=publisher,
            description=description,
            id_guide=id_guide,
            user_id_label=user_id_label,
            user_id_placeholder=user_id_placeholder,
            requires_server_id=requires_server_id,
            server_label=server_label,
            server_placeholder=server_placeholder,
            accent_gradient=accent_gradient,
            image=image_filename,
            is_popular=request.form.get("is_popular") == "on",
            is_new=request.form.get("is_new") == "on",
            is_bestseller=request.form.get("is_bestseller") == "on",
            is_active=request.form.get("is_active") == "on",
        )
        db.session.add(game)
        db.session.commit()
        flash(f"Game '{game.name}' berhasil ditambahkan.", "success")
        return redirect(url_for("admin.games_list"))

    return render_template("admin/game_form.html", game=None, categories=categories)


@admin_bp.route("/games/<int:game_id>/edit", methods=["GET", "POST"])
@admin_required
def game_edit(game_id):
    game = db.get_or_404(Game, game_id)
    categories = Category.query.order_by(Category.name.asc()).all()

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        category_id = request.form.get("category_id", type=int)
        if not name or not category_id:
            flash("Nama game dan kategori wajib diisi.", "danger")
            return render_template("admin/game_form.html", game=game, categories=categories)

        new_slug = slugify(request.form.get("slug") or name)
        existing_slug = Game.query.filter(Game.slug == new_slug, Game.id != game.id).first()
        if existing_slug:
            flash("Slug game sudah digunakan oleh game lain.", "danger")
            return render_template("admin/game_form.html", game=game, categories=categories)

        if "image" in request.files and request.files["image"].filename:
            saved_name, err = save_uploaded_image(request.files["image"], "games")
            if err:
                flash(err, "danger")
                return render_template("admin/game_form.html", game=game, categories=categories)
            game.image = saved_name

        game.name = name
        game.slug = new_slug
        game.category_id = category_id
        game.publisher = request.form.get("publisher", "").strip()
        game.description = request.form.get("description", "").strip()
        game.id_guide = request.form.get("id_guide", "").strip()
        game.user_id_label = request.form.get("user_id_label", "User ID").strip() or "User ID"
        game.user_id_placeholder = (
            request.form.get("user_id_placeholder", "Masukkan User ID").strip()
            or "Masukkan User ID"
        )
        game.requires_server_id = request.form.get("requires_server_id") == "on"
        game.server_label = (
            request.form.get("server_label", "Server ID / Zone ID").strip()
            or "Server ID / Zone ID"
        )
        game.server_placeholder = (
            request.form.get("server_placeholder", "Contoh: 1234").strip() or "Contoh: 1234"
        )
        game.accent_gradient = (
            request.form.get("accent_gradient", "").strip() or game.accent_gradient
        )
        game.is_popular = request.form.get("is_popular") == "on"
        game.is_new = request.form.get("is_new") == "on"
        game.is_bestseller = request.form.get("is_bestseller") == "on"
        game.is_active = request.form.get("is_active") == "on"

        db.session.commit()
        flash(f"Perubahan pada game '{game.name}' berhasil disimpan.", "success")
        return redirect(url_for("admin.games_list"))

    return render_template("admin/game_form.html", game=game, categories=categories)


@admin_bp.route("/games/<int:game_id>/toggle", methods=["POST"])
@admin_required
def game_toggle(game_id):
    game = db.get_or_404(Game, game_id)
    game.is_active = not game.is_active
    db.session.commit()
    status_txt = "diaktifkan" if game.is_active else "dinonaktifkan"
    flash(f"Game '{game.name}' berhasil {status_txt}.", "success")
    return redirect(url_for("admin.games_list"))


@admin_bp.route("/games/<int:game_id>/delete", methods=["POST"])
@admin_required
def game_delete(game_id):
    game = db.get_or_404(Game, game_id)
    if Transaction.query.filter_by(game_id=game.id).first():
        flash(
            f"Game '{game.name}' memiliki riwayat transaksi sehingga tidak dapat dihapus. Nonaktifkan saja statusnya.",
            "warning",
        )
        return redirect(url_for("admin.games_list"))
    db.session.delete(game)
    db.session.commit()
    flash(f"Game '{game.name}' berhasil dihapus.", "success")
    return redirect(url_for("admin.games_list"))


# ==================== MANAJEMEN PRODUK ====================
@admin_bp.route("/products")
@admin_required
def products_list():
    game_id = request.args.get("game_id", type=int)
    q = request.args.get("q", "").strip()
    page = request.args.get("page", 1, type=int)

    query = Product.query.join(Game)
    if game_id:
        query = query.filter(Product.game_id == game_id)
    if q:
        query = query.filter(
            (Product.name.ilike(f"%{q}%")) | (Game.name.ilike(f"%{q}%"))
        )

    pagination = query.order_by(Game.name.asc(), Product.sort_order.asc(), Product.price.asc()).paginate(
        page=page, per_page=15, error_out=False
    )
    games = Game.query.order_by(Game.name.asc()).all()

    return render_template(
        "admin/products.html",
        products=pagination.items,
        pagination=pagination,
        games=games,
        selected_game_id=game_id,
        q=q,
    )


@admin_bp.route("/products/add", methods=["GET", "POST"])
@admin_required
def product_add():
    games = Game.query.order_by(Game.name.asc()).all()
    if request.method == "POST":
        game_id = request.form.get("game_id", type=int)
        name = request.form.get("name", "").strip()
        nominal = request.form.get("nominal", "").strip()
        unit = request.form.get("unit", "Diamonds").strip() or "Diamonds"
        price = request.form.get("price", type=int)
        original_price = request.form.get("original_price", type=int)
        sku_code = request.form.get("sku_code", "").strip()
        badge = request.form.get("badge", "").strip()
        sort_order = request.form.get("sort_order", 0, type=int)

        if not game_id or not name or not nominal or not price or price <= 0:
            flash("Game, nama produk, nominal, dan harga valid wajib diisi.", "danger")
            return render_template("admin/product_form.html", product=None, games=games)

        product = Product(
            game_id=game_id,
            name=name,
            nominal=nominal,
            unit=unit,
            price=price,
            original_price=original_price if original_price and original_price > price else None,
            sku_code=sku_code or None,
            badge=badge or None,
            sort_order=sort_order,
            is_active=request.form.get("is_active") == "on",
        )
        db.session.add(product)
        db.session.commit()
        flash(f"Produk '{product.name}' berhasil ditambahkan.", "success")
        return redirect(url_for("admin.products_list", game_id=game_id))

    return render_template("admin/product_form.html", product=None, games=games)


@admin_bp.route("/products/<int:product_id>/edit", methods=["GET", "POST"])
@admin_required
def product_edit(product_id):
    product = db.get_or_404(Product, product_id)
    games = Game.query.order_by(Game.name.asc()).all()

    if request.method == "POST":
        game_id = request.form.get("game_id", type=int)
        name = request.form.get("name", "").strip()
        nominal = request.form.get("nominal", "").strip()
        price = request.form.get("price", type=int)
        original_price = request.form.get("original_price", type=int)

        if not game_id or not name or not nominal or not price or price <= 0:
            flash("Game, nama produk, nominal, dan harga valid wajib diisi.", "danger")
            return render_template("admin/product_form.html", product=product, games=games)

        product.game_id = game_id
        product.name = name
        product.nominal = nominal
        product.unit = request.form.get("unit", "Diamonds").strip() or "Diamonds"
        product.price = price
        product.original_price = (
            original_price if original_price and original_price > price else None
        )
        product.sku_code = request.form.get("sku_code", "").strip() or None
        product.badge = request.form.get("badge", "").strip() or None
        product.sort_order = request.form.get("sort_order", 0, type=int)
        product.is_active = request.form.get("is_active") == "on"

        db.session.commit()
        flash(f"Produk '{product.name}' berhasil diperbarui.", "success")
        return redirect(url_for("admin.products_list", game_id=product.game_id))

    return render_template("admin/product_form.html", product=product, games=games)


@admin_bp.route("/products/<int:product_id>/toggle", methods=["POST"])
@admin_required
def product_toggle(product_id):
    product = db.get_or_404(Product, product_id)
    product.is_active = not product.is_active
    db.session.commit()
    flash(f"Status produk '{product.name}' diperbarui.", "success")
    return redirect(url_for("admin.products_list"))


@admin_bp.route("/products/<int:product_id>/delete", methods=["POST"])
@admin_required
def product_delete(product_id):
    product = db.get_or_404(Product, product_id)
    db.session.delete(product)
    db.session.commit()
    flash(f"Produk '{product.name}' berhasil dihapus.", "success")
    return redirect(url_for("admin.products_list"))


@admin_bp.route("/products/sync-prices", methods=["POST"])
@admin_required
def products_sync_prices():
    margin_percent = request.form.get("margin_percent", 5.0, type=float)
    margin_flat = request.form.get("margin_flat", 0, type=int)
    rounding = request.form.get("rounding", 500, type=int)
    update_sell = request.form.get("update_selling_price") == "on"
    auto_import = request.form.get("auto_import") == "on"
    game_id = request.form.get("game_id", type=int)

    if margin_percent < 0 or margin_percent > 100:
        margin_percent = 5.0
    if margin_flat < 0:
        margin_flat = 0

    result = SupplierService().sync_prices(
        margin_percent=margin_percent,
        margin_flat=margin_flat,
        rounding=rounding,
        update_selling_price=update_sell,
        auto_import=auto_import,
        game_id=game_id,
    )
    flash(result.get("message", "Sinkronisasi selesai."), "success" if result.get("ok") else "warning")
    return redirect(url_for("admin.products_list", game_id=game_id))


@admin_bp.route("/products/import-template")
@admin_required
def products_import_template():
    import io
    from flask import send_file
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    wb = Workbook()
    ws = wb.active
    ws.title = "Template_Produk"

    headers = [
        "game",
        "name",
        "nominal",
        "unit",
        "price",
        "cost_price",
        "original_price",
        "sku_code",
        "badge",
        "sort_order",
        "is_active",
    ]
    ws.append(headers)

    header_fill = PatternFill(start_color="1F2937", end_color="1F2937", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font

    games = Game.query.order_by(Game.name.asc()).all()
    sample_game = games[0].name if games else "Free Fire"

    ws.append([sample_game, "70 Diamonds", "70", "Diamonds", 10000, 9200, 11000, "FF70", "Populer", 1, 1])
    ws.append([sample_game, "140 Diamonds", "140", "Diamonds", 19500, 18400, "", "FF140", "", 2, 1])

    for col in ws.columns:
        max_len = max(len(str(c.value or "")) for c in col)
        ws.column_dimensions[col[0].column_letter].width = max(max_len + 4, 14)

    ws_games = wb.create_sheet("Daftar_Game")
    ws_games.append(["id", "nama_game", "slug"])
    for cell in ws_games[1]:
        cell.fill = header_fill
        cell.font = header_font
    for g in games:
        ws_games.append([g.id, g.name, g.slug])

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    return send_file(
        output,
        as_attachment=True,
        download_name="template_produk_gamezone.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@admin_bp.route("/products/import-excel", methods=["POST"])
@admin_required
def products_import_excel():
    import csv
    import io
    import re
    from openpyxl import load_workbook

    file = request.files.get("excel_file")
    if not file or not file.filename:
        flash("Pilih file .xlsx atau .csv terlebih dahulu.", "warning")
        return redirect(url_for("admin.products_list"))

    filename = file.filename.lower()
    if not (filename.endswith(".xlsx") or filename.endswith(".csv")):
        flash("Format file harus .xlsx (Excel) atau .csv.", "danger")
        return redirect(url_for("admin.products_list"))

    def _norm(text):
        return re.sub(r"[^a-z0-9]", "", str(text or "").lower())

    def _to_int(val, default=0):
        if val is None or str(val).strip() == "":
            return default
        if isinstance(val, (int, float)):
            return int(round(val))
        s = str(val).strip().lower().replace("rp", "").replace(" ", "")
        if re.fullmatch(r"\d+\.\d{1,2}", s):
            return int(round(float(s)))
        s = re.sub(r"[^0-9]", "", s)
        return int(s) if s else default

    def _clean_str(val):
        if val is None:
            return ""
        if isinstance(val, float) and val.is_integer():
            return str(int(val))
        return str(val).strip()

    try:
        rows = []
        if filename.endswith(".xlsx"):
            wb = load_workbook(file, data_only=True)
            ws = wb.active
            all_rows = list(ws.iter_rows(values_only=True))
            if not all_rows:
                flash("File Excel kosong.", "warning")
                return redirect(url_for("admin.products_list"))
            headers = [str(h or "").strip().lower() for h in all_rows[0]]
            for r in all_rows[1:]:
                if any(v is not None and str(v).strip() != "" for v in r):
                    rows.append(dict(zip(headers, r)))
        else:
            raw_text = file.read().decode("utf-8-sig")
            reader = csv.DictReader(io.StringIO(raw_text))
            for r in reader:
                cleaned_row = {(k or "").strip().lower(): v for k, v in r.items()}
                if any(str(v or "").strip() != "" for v in cleaned_row.values()):
                    rows.append(cleaned_row)
    except Exception as exc:
        flash(f"Gagal membaca file: {exc}", "danger")
        return redirect(url_for("admin.products_list"))

    games = Game.query.all()
    game_lookup = {}
    for g in games:
        game_lookup[str(g.id)] = g
        game_lookup[_norm(g.name)] = g
        game_lookup[_norm(g.slug)] = g

    existing_by_sku = {
        (p.sku_code or "").strip().upper(): p
        for p in Product.query.filter(Product.sku_code.isnot(None)).all()
        if (p.sku_code or "").strip()
    }

    created = 0
    updated = 0
    skipped = 0

    for row in rows:
        game_raw = _clean_str(row.get("game") or row.get("game_id"))
        game_obj = game_lookup.get(game_raw) or game_lookup.get(_norm(game_raw))

        name = _clean_str(row.get("name") or row.get("nama_produk"))
        nominal = _clean_str(row.get("nominal"))
        unit = _clean_str(row.get("unit")) or "Diamonds"
        price = _to_int(row.get("price") or row.get("harga_jual"), 0)
        cost_price = _to_int(row.get("cost_price") or row.get("harga_modal"), 0)
        orig_raw = row.get("original_price") or row.get("harga_coret")
        original_price = _to_int(orig_raw, 0) or None
        sku_code = _clean_str(row.get("sku_code") or row.get("sku"))
        badge = _clean_str(row.get("badge"))
        sort_order = _to_int(row.get("sort_order"), 0)
        active_raw = _clean_str(row.get("is_active")).lower()
        is_active = active_raw not in ("0", "false", "nonaktif", "tidak", "no")

        if not game_obj or not name or not nominal or price <= 0:
            skipped += 1
            continue

        sku_key = sku_code.upper()
        if sku_key and sku_key in existing_by_sku:
            prod = existing_by_sku[sku_key]
            prod.game_id = game_obj.id
            prod.name = name
            prod.nominal = nominal
            prod.unit = unit
            prod.price = price
            if cost_price > 0:
                prod.cost_price = cost_price
            prod.original_price = original_price
            prod.badge = badge
            prod.sort_order = sort_order
            prod.is_active = is_active
            updated += 1
        else:
            prod = Product(
                game_id=game_obj.id,
                name=name,
                nominal=nominal,
                unit=unit,
                price=price,
                cost_price=cost_price,
                original_price=original_price,
                sku_code=sku_code or None,
                badge=badge,
                sort_order=sort_order,
                is_active=is_active,
            )
            db.session.add(prod)
            if sku_key:
                existing_by_sku[sku_key] = prod
            created += 1

    db.session.commit()
    flash(
        f"Import selesai: {created} produk ditambahkan, {updated} diperbarui, {skipped} dilewati.",
        "success" if (created + updated) > 0 else "warning",
    )
    return redirect(url_for("admin.products_list"))




# ==================== MANAJEMEN PESANAN ====================
@admin_bp.route("/transactions")
@admin_required
def transactions_list():
    status_filter = request.args.get("status", "").strip()
    q = request.args.get("q", "").strip()
    page = request.args.get("page", 1, type=int)

    query = Transaction.query.join(Game)
    if status_filter:
        query = query.filter(Transaction.payment_status == status_filter)
    if q:
        query = query.filter(
            (Transaction.invoice_number.ilike(f"%{q}%"))
            | (Transaction.buyer_email.ilike(f"%{q}%"))
            | (Transaction.game_user_id.ilike(f"%{q}%"))
            | (Game.name.ilike(f"%{q}%"))
        )

    pagination = query.order_by(Transaction.created_at.desc()).paginate(
        page=page, per_page=current_app.config["ITEMS_PER_PAGE"], error_out=False
    )

    return render_template(
        "admin/transactions.html",
        transactions=pagination.items,
        pagination=pagination,
        payment_statuses=PAYMENT_STATUSES,
        delivery_statuses=DELIVERY_STATUSES,
        status_filter=status_filter,
        q=q,
    )


@admin_bp.route("/transactions/<int:tx_id>/update", methods=["POST"])
@admin_required
def transaction_update(tx_id):
    tx = db.get_or_404(Transaction, tx_id)
    old_payment_status = tx.payment_status

    new_payment_status = request.form.get("payment_status", "").strip()
    new_delivery_status = request.form.get("delivery_status", "").strip()
    admin_note = request.form.get("admin_note", "").strip()

    if new_payment_status not in PAYMENT_STATUSES or new_delivery_status not in DELIVERY_STATUSES:
        flash("Status pembayaran atau status pengiriman tidak valid.", "danger")
        return redirect(url_for("admin.transactions_list"))

    tx.payment_status = new_payment_status
    tx.delivery_status = new_delivery_status
    tx.admin_note = admin_note or None

    if tx.payment:
        tx.payment.status = new_payment_status
        if new_payment_status in ("Dibayar", "Diproses", "Berhasil") and not tx.payment.verified_at:
            tx.payment.verified_at = datetime.now()

    if old_payment_status != "Berhasil" and new_payment_status == "Berhasil":
        tx.game.total_sales = (tx.game.total_sales or 0) + 1

    if tx.user_id:
        create_notification(
            tx.user_id,
            f"Update Pesanan {tx.invoice_number}",
            f"Status pembayaran: {new_payment_status} | Status pengiriman: {new_delivery_status}."
            + (f" Catatan admin: {admin_note}" if admin_note else ""),
            "success" if new_payment_status == "Berhasil" else "info",
        )

    db.session.commit()

    if old_payment_status != "Berhasil" and new_payment_status == "Berhasil":
        NotificationService().notify_order_completed(tx)

    flash(f"Transaksi {tx.invoice_number} berhasil diperbarui.", "success")
    return redirect(url_for("admin.transactions_list"))


@admin_bp.route("/transactions/<int:tx_id>/dispatch", methods=["POST"])
@admin_required
def transaction_dispatch_supplier(tx_id):
    tx = db.get_or_404(Transaction, tx_id)
    if tx.payment_status not in ("Dibayar", "Diproses"):
        flash(
            "Pengiriman ke supplier hanya bisa dilakukan untuk pesanan berstatus Dibayar atau Diproses.",
            "warning",
        )
        return redirect(url_for("admin.transactions_list"))

    force_retry = tx.delivery_status == "Gagal"
    result = SupplierService().queue_fulfillment(tx, force_retry=force_retry)
    flash(result.get("message", "Permintaan diteruskan ke supplier."), "success" if result.get("ok") else "warning")
    return redirect(url_for("admin.transactions_list"))
@admin_bp.route("/transactions/<int:tx_id>/check-status", methods=["POST"])
@admin_required
def transaction_check_status(tx_id):
    tx = db.get_or_404(Transaction, tx_id)
    if not tx.is_dispatched or tx.delivery_status != "Sedang Diproses":
        flash(
            "Cek status hanya berlaku untuk pesanan yang sudah dikirim ke supplier dan masih Sedang Diproses.",
            "warning",
        )
        return redirect(url_for("admin.transactions_list"))

    # Standar Digiflazz: kirim ulang transaksi dengan ref_id yang sama untuk menarik status terbaru
    result = SupplierService().queue_fulfillment(tx, force_retry=True)
    flash(
        result.get("message", "Status transaksi berhasil diperiksa."),
        "success" if result.get("ok") else "warning",
    )
    return redirect(url_for("admin.transactions_list"))


# ==================== MANAJEMEN PENGGUNA ====================
@admin_bp.route("/users")
@admin_required
def users_list():
    q = request.args.get("q", "").strip()
    page = request.args.get("page", 1, type=int)

    query = User.query
    if q:
        query = query.filter(
            (User.full_name.ilike(f"%{q}%"))
            | (User.username.ilike(f"%{q}%"))
            | (User.email.ilike(f"%{q}%"))
        )

    pagination = query.order_by(User.created_at.desc()).paginate(
        page=page, per_page=current_app.config["ITEMS_PER_PAGE"], error_out=False
    )
    return render_template(
        "admin/users.html",
        users=pagination.items,
        pagination=pagination,
        q=q,
    )


@admin_bp.route("/users/<int:user_id>/update", methods=["POST"])
@admin_required
def user_update(user_id):
    user = db.get_or_404(User, user_id)
    current_admin = get_current_user()

    full_name = request.form.get("full_name", "").strip()
    whatsapp = request.form.get("whatsapp", "").strip()
    role = request.form.get("role", "user").strip()

    if len(full_name) < 2:
        flash("Nama pengguna tidak valid.", "danger")
        return redirect(url_for("admin.users_list"))

    if role not in ("user", "admin"):
        flash("Role tidak valid.", "danger")
        return redirect(url_for("admin.users_list"))

    if user.id == current_admin.id and role != "admin":
        flash("Anda tidak dapat menurunkan role akun admin Anda sendiri.", "warning")
        return redirect(url_for("admin.users_list"))

    user.full_name = full_name
    user.whatsapp = whatsapp
    user.role = role
    db.session.commit()
    flash(f"Data pengguna '{user.username}' berhasil diperbarui.", "success")
    return redirect(url_for("admin.users_list"))


@admin_bp.route("/users/<int:user_id>/toggle", methods=["POST"])
@admin_required
def user_toggle(user_id):
    user = db.get_or_404(User, user_id)
    current_admin = get_current_user()
    if user.id == current_admin.id:
        flash("Anda tidak dapat menonaktifkan akun Anda sendiri.", "warning")
        return redirect(url_for("admin.users_list"))

    user.is_active = not user.is_active
    db.session.commit()
    flash(f"Status akun '{user.username}' diperbarui.", "success")
    return redirect(url_for("admin.users_list"))


# ==================== MANAJEMEN VOUCHER ====================
@admin_bp.route("/vouchers")
@admin_required
def vouchers_list():
    vouchers = Voucher.query.order_by(Voucher.created_at.desc()).all()
    return render_template("admin/vouchers.html", vouchers=vouchers)


@admin_bp.route("/vouchers/save", methods=["POST"])
@admin_required
def voucher_save():
    voucher_id = request.form.get("voucher_id", type=int)
    code = request.form.get("code", "").strip().upper()
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    discount_type = request.form.get("discount_type", "percent").strip()
    discount_value = request.form.get("discount_value", type=int)
    min_purchase = request.form.get("min_purchase", 0, type=int) or 0
    max_discount = request.form.get("max_discount", type=int)
    usage_limit = request.form.get("usage_limit", type=int)
    start_date_str = request.form.get("start_date", "").strip()
    end_date_str = request.form.get("end_date", "").strip()
    is_active = request.form.get("is_active") == "on"

    if not code or not title or not discount_value or discount_value <= 0:
        flash("Kode, judul, dan nilai diskon voucher wajib diisi dengan benar.", "danger")
        return redirect(url_for("admin.vouchers_list"))

    if discount_type not in ("percent", "fixed"):
        flash("Tipe diskon tidak valid.", "danger")
        return redirect(url_for("admin.vouchers_list"))

    if discount_type == "percent" and discount_value > 100:
        flash("Diskon persentase maksimal 100%.", "danger")
        return redirect(url_for("admin.vouchers_list"))

    try:
        start_dt = (
            datetime.strptime(start_date_str, "%Y-%m-%d")
            if start_date_str
            else datetime.now()
        )
        end_dt = (
            datetime.strptime(end_date_str, "%Y-%m-%d").replace(hour=23, minute=59, second=59)
            if end_date_str
            else datetime.now() + timedelta(days=30)
        )
    except ValueError:
        flash("Format tanggal mulai atau kedaluwarsa tidak valid.", "danger")
        return redirect(url_for("admin.vouchers_list"))

    if end_dt < start_dt:
        flash("Tanggal kedaluwarsa harus lebih besar dari tanggal mulai.", "danger")
        return redirect(url_for("admin.vouchers_list"))

    if voucher_id:
        voucher = db.get_or_404(Voucher, voucher_id)
        duplicate = Voucher.query.filter(Voucher.code == code, Voucher.id != voucher.id).first()
        if duplicate:
            flash("Kode voucher sudah dipakai oleh voucher lain.", "danger")
            return redirect(url_for("admin.vouchers_list"))
    else:
        if Voucher.query.filter_by(code=code).first():
            flash("Kode voucher sudah ada.", "danger")
            return redirect(url_for("admin.vouchers_list"))
        voucher = Voucher()
        db.session.add(voucher)

    voucher.code = code
    voucher.title = title
    voucher.description = description
    voucher.discount_type = discount_type
    voucher.discount_value = discount_value
    voucher.min_purchase = min_purchase
    voucher.max_discount = max_discount if max_discount and max_discount > 0 else None
    voucher.usage_limit = usage_limit if usage_limit and usage_limit > 0 else None
    voucher.start_date = start_dt
    voucher.end_date = end_dt
    voucher.is_active = is_active

    db.session.commit()
    flash(f"Voucher '{voucher.code}' berhasil disimpan.", "success")
    return redirect(url_for("admin.vouchers_list"))


@admin_bp.route("/vouchers/<int:voucher_id>/toggle", methods=["POST"])
@admin_required
def voucher_toggle(voucher_id):
    voucher = db.get_or_404(Voucher, voucher_id)
    voucher.is_active = not voucher.is_active
    db.session.commit()
    flash(f"Status voucher '{voucher.code}' diperbarui.", "success")
    return redirect(url_for("admin.vouchers_list"))


@admin_bp.route("/vouchers/<int:voucher_id>/delete", methods=["POST"])
@admin_required
def voucher_delete(voucher_id):
    voucher = db.get_or_404(Voucher, voucher_id)
    db.session.delete(voucher)
    db.session.commit()
    flash(f"Voucher '{voucher.code}' berhasil dihapus.", "success")
    return redirect(url_for("admin.vouchers_list"))


# ==================== PENGATURAN & PESAN BANTUAN ====================
def _upsert_setting(key: str, value: str, group_name: str = "general"):
    row = Setting.query.filter_by(key=key).first()
    if row:
        row.value = value
        row.group_name = group_name
    else:
        db.session.add(Setting(key=key, value=value, group_name=group_name))


def _delete_uploaded_media(setting_key: str, group_name: str):
    row = Setting.query.filter_by(key=setting_key).first()
    if row and row.value and row.value.startswith("/uploads/banners/"):
        fname = os.path.basename(row.value)
        fpath = os.path.join(current_app.config["UPLOAD_BANNERS_FOLDER"], fname)
        if os.path.isfile(fpath):
            try:
                os.remove(fpath)
            except OSError:
                pass
    _upsert_setting(setting_key, "", group_name)


@admin_bp.route("/settings", methods=["GET", "POST"])
@admin_required
def settings():
    if request.method == "POST":
        action = request.form.get("action", "").strip()

        if action == "remove_banner":
            _delete_uploaded_media("promo_banner_image", "banner")
            db.session.commit()
            flash("Gambar banner dihapus dan dikembalikan ke tampilan default.", "success")
            return redirect(url_for("admin.settings"))

        if action == "remove_logo":
            _delete_uploaded_media("site_logo", "general")
            db.session.commit()
            flash("Logo website dihapus dan dikembalikan ke tampilan default.", "success")
            return redirect(url_for("admin.settings"))

        fields = [
            ("site_name", "general"),
            ("site_tagline", "general"),
            ("contact_whatsapp", "contact"),
            ("contact_email", "contact"),
            ("promo_banner_title", "banner"),
            ("promo_banner_subtitle", "banner"),
            ("promo_banner_badge", "banner"),
            ("payment_info_note", "payment"),
            ("bank_bca", "payment"),
            ("bank_bri", "payment"),
            ("bank_mandiri", "payment"),
            ("ewallet_number", "payment"),
        ]
        for key, group in fields:
            val = request.form.get(key, "").strip()
            _upsert_setting(key, val, group)

        if "site_logo" in request.files and request.files["site_logo"].filename:
            saved_logo, err = save_uploaded_image(request.files["site_logo"], "banners")
            if err:
                flash(err, "danger")
                return redirect(url_for("admin.settings"))
            _delete_uploaded_media("site_logo", "general")
            _upsert_setting("site_logo", f"/uploads/banners/{saved_logo}", "general")

        if "promo_banner_image" in request.files and request.files["promo_banner_image"].filename:
            saved_banner, err = save_uploaded_image(request.files["promo_banner_image"], "banners")
            if err:
                flash(err, "danger")
                return redirect(url_for("admin.settings"))
            _delete_uploaded_media("promo_banner_image", "banner")
            _upsert_setting("promo_banner_image", f"/uploads/banners/{saved_banner}", "banner")

        db.session.commit()
        flash("Pengaturan website berhasil disimpan.", "success")
        return redirect(url_for("admin.settings"))

    support_messages = SupportMessage.query.order_by(SupportMessage.created_at.desc()).limit(30).all()
    return render_template("admin/settings.html", support_messages=support_messages)


@admin_bp.route("/support/<int:msg_id>/update", methods=["POST"])
@admin_required
def support_update(msg_id):
    msg = db.get_or_404(SupportMessage, msg_id)
    status = request.form.get("status", "Diproses").strip()
    admin_reply = request.form.get("admin_reply", "").strip()

    if status in ("Baru", "Diproses", "Selesai"):
        msg.status = status
    msg.admin_reply = admin_reply or msg.admin_reply

    if msg.user_id and admin_reply:
        create_notification(
            msg.user_id,
            f"Balasan Customer Service ({msg.category})",
            admin_reply,
            "info",
        )

    db.session.commit()
    flash("Tiket bantuan pelanggan berhasil diperbarui.", "success")
    return redirect(url_for("admin.settings") + "#support-tickets")


# ==================== PANEL MONITORING INTEGRASI & API ====================
@admin_bp.route("/integrations")
@admin_required
def integrations():
    cfg = current_app.config
    base_url = cfg.get("BASE_URL", "http://127.0.0.1:5000").rstrip("/")

    supplier_service = SupplierService()
    balance_info = supplier_service.check_balance()
    notif_service = NotificationService()

    status_cards = {
        "nickname": {
            "provider": cfg.get("NICKNAME_PROVIDER", "mock"),
            "ready": (
                True
                if cfg.get("NICKNAME_PROVIDER") == "mock"
                else bool(cfg.get("APIGAMES_MERCHANT_ID") and cfg.get("APIGAMES_SECRET_KEY"))
            ),
        },
        "payment": {
            "provider": cfg.get("PAYMENT_PROVIDER", "manual"),
            "mode": cfg.get("TRIPAY_MODE", "sandbox"),
            "ready": (
                True
                if cfg.get("PAYMENT_PROVIDER") != "tripay"
                else bool(
                    cfg.get("TRIPAY_API_KEY")
                    and cfg.get("TRIPAY_PRIVATE_KEY")
                    and cfg.get("TRIPAY_MERCHANT_CODE")
                )
            ),
        },
        "supplier": {
            "provider": cfg.get("SUPPLIER_PROVIDER", "manual"),
            "testing": cfg.get("DIGIFLAZZ_TESTING", True),
            "ready": (
                True
                if cfg.get("SUPPLIER_PROVIDER") != "digiflazz"
                else bool(cfg.get("DIGIFLAZZ_USERNAME") and cfg.get("DIGIFLAZZ_API_KEY"))
            ),
        },
        "whatsapp": {
            "provider": cfg.get("WA_PROVIDER", "none"),
            "ready": notif_service.wa_enabled,
        },
        "smtp": {
            "host": cfg.get("SMTP_HOST") or "-",
            "ready": notif_service.smtp_enabled,
        },
    }

    webhooks = {
        "tripay": f"{base_url}/webhook/tripay",
        "digiflazz": f"{base_url}/webhook/digiflazz",
    }

    return render_template(
        "admin/integrations.html",
        status_cards=status_cards,
        balance_info=balance_info,
        webhooks=webhooks,
        base_url=base_url,
    )


@admin_bp.route("/integrations/test-notification", methods=["POST"])
@admin_required
def test_notification():
    target_wa = request.form.get("target_wa", "").strip()
    target_email = request.form.get("target_email", "").strip()

    if not target_wa and not target_email:
        flash("Isi minimal nomor WhatsApp atau alamat email untuk pengujian.", "warning")
        return redirect(url_for("admin.integrations"))

    notif = NotificationService()
    sample_msg = (
        "Halo! Ini adalah pesan uji coba otomatis dari Dashboard Admin GAMEZONE TOPUP. "
        "Konfigurasi notifikasi Anda berjalan dengan baik."
    )

    if target_wa:
        res_wa = notif.send_whatsapp_sync(target_wa, sample_msg)
        flash(f"[WhatsApp] {res_wa.get('message')}", "success" if res_wa.get("ok") else "warning")

    if target_email:
        res_mail = notif.send_email_sync(
            target_email, "[GAMEZONE TOPUP] Tes Koneksi Email SMTP", sample_msg
        )
        flash(f"[Email] {res_mail.get('message')}", "success" if res_mail.get("ok") else "warning")

    return redirect(url_for("admin.integrations"))