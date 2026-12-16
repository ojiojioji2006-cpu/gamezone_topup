from flask import Blueprint, render_template, request
from models import Category, Game, Product

games_bp = Blueprint("games", __name__)


@games_bp.route("/games")
def catalog():
    q = request.args.get("q", "").strip()
    category_slug = request.args.get("category", "").strip()
    filter_type = request.args.get("filter", "all").strip()
    sort_by = request.args.get("sort", "popular").strip()

    query = Game.query.filter_by(is_active=True)

    if q:
        query = query.filter(
            (Game.name.ilike(f"%{q}%")) | (Game.publisher.ilike(f"%{q}%"))
        )

    selected_category = None
    if category_slug and category_slug != "semua":
        selected_category = Category.query.filter_by(slug=category_slug).first()
        if selected_category:
            query = query.filter(Game.category_id == selected_category.id)

    if filter_type == "popular":
        query = query.filter(Game.is_popular.is_(True))
    elif filter_type == "new":
        query = query.filter(Game.is_new.is_(True))
    elif filter_type == "bestseller":
        query = query.filter(Game.is_bestseller.is_(True))

    if sort_by == "name_asc":
        query = query.order_by(Game.name.asc())
    elif sort_by == "name_desc":
        query = query.order_by(Game.name.desc())
    elif sort_by == "newest":
        query = query.order_by(Game.created_at.desc())
    else:
        query = query.order_by(Game.is_popular.desc(), Game.total_sales.desc(), Game.name.asc())

    games = query.all()
    categories = Category.query.order_by(Category.name.asc()).all()

    return render_template(
        "games.html",
        games=games,
        categories=categories,
        q=q,
        category_slug=category_slug,
        selected_category=selected_category,
        filter_type=filter_type,
        sort_by=sort_by,
    )


@games_bp.route("/topup/<slug>")
def detail(slug):
    game = Game.query.filter_by(slug=slug, is_active=True).first_or_404()
    products = (
        Product.query.filter_by(game_id=game.id, is_active=True)
        .order_by(Product.sort_order.asc(), Product.price.asc())
        .all()
    )
    related_games = (
        Game.query.filter(
            Game.is_active.is_(True),
            Game.category_id == game.category_id,
            Game.id != game.id,
        )
        .limit(4)
        .all()
    )

    return render_template(
        "game_detail.html",
        game=game,
        products=products,
        related_games=related_games,
    )