from flask import Blueprint, render_template, request, flash
from models import Transaction

transactions_bp = Blueprint("transactions", __name__)


@transactions_bp.route("/cek-transaksi", methods=["GET", "POST"])
def check_transaction():
    keyword = (
        request.form.get("keyword")
        if request.method == "POST"
        else request.args.get("keyword", "")
    )
    keyword = (keyword or "").strip()
    results = []
    searched = False

    if keyword:
        searched = True
        results = (
            Transaction.query.filter(
                (Transaction.invoice_number.ilike(f"%{keyword}%"))
                | (Transaction.buyer_email.ilike(f"%{keyword}%"))
            )
            .order_by(Transaction.created_at.desc())
            .limit(20)
            .all()
        )
        if not results:
            flash(
                "Transaksi tidak ditemukan. Pastikan nomor invoice atau alamat email sesuai.",
                "warning",
            )

    return render_template(
        "check_transaction.html",
        keyword=keyword,
        results=results,
        searched=searched,
    )


@transactions_bp.route("/transaksi/<invoice_number>")
def detail(invoice_number):
    tx = Transaction.query.filter_by(invoice_number=invoice_number).first_or_404()
    return render_template("transaction_detail.html", tx=tx)