import hashlib
import hmac
import math
import os
import re
from abc import ABC, abstractmethod
from datetime import datetime

import requests
from flask import current_app

from models import db, Transaction, Product, Game
from services.notification_service import NotificationService
from utils.helpers import create_notification


class BaseSupplierAdapter(ABC):
    @abstractmethod
    def dispatch_order(self, transaction: Transaction) -> dict:
        pass

    @abstractmethod
    def check_balance(self) -> dict:
        pass

    @abstractmethod
    def fetch_price_list(self) -> dict:
        pass


class ManualAdminSupplierAdapter(BaseSupplierAdapter):
    """Mode lokal / semi-otomatis: pesanan masuk antrean proses manual oleh admin."""

    def dispatch_order(self, transaction: Transaction) -> dict:
        return {
            "ok": True,
            "auto_delivered": False,
            "provider": "manual",
            "status": "Antrian Proses",
            "supplier_ref": transaction.invoice_number,
            "sn": None,
            "message": (
                "Mode Supplier Manual aktif. Pesanan masuk antrean admin "
                "(ganti SUPPLIER_PROVIDER=digiflazz di .env untuk pengiriman otomatis)."
            ),
        }

    def check_balance(self) -> dict:
        return {
            "ok": True,
            "provider": "manual",
            "balance": 0,
            "message": "Mode manual tidak terhubung ke saldo deposit supplier eksternal.",
        }

    def fetch_price_list(self) -> dict:
        return {
            "ok": False,
            "provider": "manual",
            "items": [],
            "message": "Aktifkan SUPPLIER_PROVIDER=digiflazz di .env untuk sinkronisasi daftar harga.",
        }


class DigiflazzSupplierAdapter(BaseSupplierAdapter):
    """Adapter resmi ke Digiflazz H2H API (https://api.digiflazz.com/v1)."""

    BASE_URL = "https://api.digiflazz.com/v1"

    def __init__(self, username: str, api_key: str, testing: bool = True, prod_key: str = ""):
        self.username = (username or "").strip()
        self.api_key = (api_key or "").strip()
        self.prod_key = (prod_key or "").strip() or self.api_key
        self.testing = testing

    def _sign(self, suffix: str, key: str | None = None) -> str:
        active_key = (key or self.api_key).strip()
        raw = f"{self.username}{active_key}{suffix}".encode("utf-8")
        return hashlib.md5(raw).hexdigest()

    @staticmethod
    def verify_webhook_signature(raw_body: bytes, received_header: str, webhook_secret: str) -> bool:
        """Digiflazz mengirim header: X-Hub-Signature: sha1=<hex_hmac_sha1>"""
        if not webhook_secret or not received_header:
            return False
        expected = "sha1=" + hmac.new(
            webhook_secret.encode("utf-8"), raw_body, hashlib.sha1
        ).hexdigest()
        return hmac.compare_digest(expected, received_header.strip())

    @staticmethod
    def _build_customer_no(tx: Transaction) -> str:
        uid = (tx.game_user_id or "").strip()
        sid = (tx.game_server_id or "").strip()
        return f"{uid}{sid}" if sid else uid

    def dispatch_order(self, transaction: Transaction) -> dict:
        if not (self.username and self.api_key):
            return {
                "ok": False,
                "auto_delivered": False,
                "provider": "digiflazz",
                "status": "Gagal",
                "message": "Kredensial DIGIFLAZZ_USERNAME / DIGIFLAZZ_API_KEY belum diisi di .env.",
            }

        sku_code = None
        if transaction.items and transaction.items[0].product:
            sku_code = transaction.items[0].product.sku_code

        if not sku_code:
            return {
                "ok": False,
                "auto_delivered": False,
                "provider": "digiflazz",
                "status": "Gagal",
                "message": "Produk tidak memiliki Kode SKU Supplier (sku_code). Lengkapi di menu Kelola Produk.",
            }

        ref_id = transaction.invoice_number
        customer_no = self._build_customer_no(transaction)

        payload = {
            "username": self.username,
            "buyer_sku_code": sku_code,
            "customer_no": customer_no,
            "ref_id": ref_id,
            "sign": self._sign(ref_id),
        }
        if self.testing:
            payload["testing"] = True

        try:
            resp = requests.post(f"{self.BASE_URL}/transaction", json=payload, timeout=20)
            body = resp.json()
        except (requests.RequestException, ValueError) as exc:
            return {
                "ok": False,
                "auto_delivered": False,
                "provider": "digiflazz",
                "status": "Pending",
                "supplier_ref": ref_id,
                "message": f"Koneksi ke Digiflazz timeout/error (cek dashboard Digiflazz sebelum kirim ulang): {exc}",
            }

        data = body.get("data") or {}
        df_status = (data.get("status") or "Pending").strip()
        sn = data.get("sn") or None
        msg = data.get("message") or "Respons diterima dari Digiflazz."
        rc = data.get("rc") or ""

        return {
            "ok": df_status in ("Sukses", "Pending"),
            "auto_delivered": df_status == "Sukses",
            "provider": "digiflazz",
            "status": df_status,
            "supplier_ref": data.get("ref_id") or ref_id,
            "sn": sn,
            "rc": rc,
            "message": f"[{rc}] {msg}" if rc else msg,
        }

    def check_balance(self) -> dict:
        if not (self.username and self.api_key):
            return {
                "ok": False,
                "provider": "digiflazz",
                "balance": 0,
                "message": "Kredensial Digiflazz belum lengkap di .env.",
            }

        payload = {
            "cmd": "deposit",
            "username": self.username,
            "sign": self._sign("depo"),
        }
        try:
            resp = requests.post(f"{self.BASE_URL}/cek-saldo", json=payload, timeout=12)
            body = resp.json()
            data = body.get("data") or {}
            if "deposit" in data:
                return {
                    "ok": True,
                    "provider": "digiflazz",
                    "balance": int(data["deposit"]),
                    "message": "Saldo deposit Digiflazz berhasil diambil.",
                }
            return {
                "ok": False,
                "provider": "digiflazz",
                "balance": 0,
                "message": data.get("message") or "Gagal membaca saldo Digiflazz.",
            }
        except (requests.RequestException, ValueError) as exc:
            return {
                "ok": False,
                "provider": "digiflazz",
                "balance": 0,
                "message": f"Error koneksi cek saldo Digiflazz: {exc}",
            }

    def fetch_price_list(self) -> dict:
        if not (self.username and self.prod_key):
            return {
                "ok": False,
                "provider": "digiflazz",
                "items": [],
                "message": "Kredensial Digiflazz belum lengkap di .env.",
            }

        payload = {
            "cmd": "prepaid",
            "username": self.username,
            "sign": self._sign("pricelist", key=self.prod_key),
        }
        try:
            resp = requests.post(f"{self.BASE_URL}/price-list", json=payload, timeout=20)
            body = resp.json()
            data = body.get("data")
            if isinstance(data, list):
                return {
                    "ok": True,
                    "provider": "digiflazz",
                    "items": data,
                    "message": f"Berhasil mengambil {len(data)} daftar produk dari Digiflazz.",
                }
            err_msg = data.get("message") if isinstance(data, dict) else "Respons daftar harga tidak valid."
            return {"ok": False, "provider": "digiflazz", "items": [], "message": err_msg}
        except (requests.RequestException, ValueError) as exc:
            return {
                "ok": False,
                "provider": "digiflazz",
                "items": [],
                "message": f"Gagal mengambil daftar harga Digiflazz: {exc}",
            }


class SupplierService:
    """Facade utama pengiriman produk top-up dengan proteksi Anti Double-Order."""

    # Pemetaan alias brand Digiflazz -> slug game di database
    BRAND_SLUG_ALIASES = {
        "mlbb": "mobile-legends",
        "mobilelegends": "mobile-legends",
        "mobilelegendsbangbang": "mobile-legends",
        "ff": "free-fire",
        "freefire": "free-fire",
        "freefiremax": "free-fire",
        "pubg": "pubg-mobile",
        "pubgm": "pubg-mobile",
        "pubgmobile": "pubg-mobile",
        "genshin": "genshin-impact",
        "genshinimpact": "genshin-impact",
        "valorant": "valorant",
        "codm": "call-of-duty-mobile",
        "codmobile": "call-of-duty-mobile",
        "callofdutymobile": "call-of-duty-mobile",
        "hsr": "honkai-star-rail",
        "honkaistarrail": "honkai-star-rail",
        "roblox": "roblox",
        "aov": "arena-of-valor",
        "arenaofvalor": "arena-of-valor",
        "coc": "clash-of-clans",
        "clashofclans": "clash-of-clans",
        "undawn": "undawn",
        "garenaundawn": "undawn",
        "pb": "point-blank",
        "pointblank": "point-blank",
        "pointblankbeyondlimits": "point-blank",
    }

    ALLOWED_SYNC_CATEGORIES = {"games", "voucher"}

    def __init__(self, adapter: BaseSupplierAdapter | None = None):
        if adapter is not None:
            self.adapter = adapter
            return

        provider = current_app.config.get("SUPPLIER_PROVIDER", "manual")
        if provider == "digiflazz":
            self.adapter = DigiflazzSupplierAdapter(
                username=current_app.config.get("DIGIFLAZZ_USERNAME", ""),
                api_key=current_app.config.get("DIGIFLAZZ_API_KEY", ""),
                testing=current_app.config.get("DIGIFLAZZ_TESTING", True),
                prod_key=current_app.config.get("DIGIFLAZZ_PROD_KEY") or os.getenv("DIGIFLAZZ_PROD_KEY", ""),
            )
        else:
            self.adapter = ManualAdminSupplierAdapter()

    def queue_fulfillment(self, tx: Transaction, force_retry: bool = False) -> dict:
        provider = current_app.config.get("SUPPLIER_PROVIDER", "manual")

        if provider != "digiflazz":
            result = self.adapter.dispatch_order(tx)
            tx.supplier_ref = result.get("supplier_ref")
            tx.supplier_message = result.get("message")
            db.session.commit()
            return result

        # Atomic lock check sebelum tembak API supplier
        if not force_retry:
            locked_rows = (
                db.session.query(Transaction)
                .filter(Transaction.id == tx.id, Transaction.is_dispatched.is_(False))
                .update(
                    {
                        "is_dispatched": True,
                        "payment_status": "Diproses",
                        "delivery_status": "Sedang Diproses",
                        "updated_at": datetime.now(),
                    },
                    synchronize_session=False,
                )
            )
            db.session.commit()
            if locked_rows == 0:
                return {
                    "ok": False,
                    "already_dispatched": True,
                    "message": "Pesanan sudah pernah diteruskan ke supplier (proteksi anti double-order).",
                }
        else:
            tx.is_dispatched = True
            tx.payment_status = "Diproses"
            tx.delivery_status = "Sedang Diproses"
            db.session.commit()

        tx = db.session.get(Transaction, tx.id)
        result = self.adapter.dispatch_order(tx)

        tx.supplier_ref = result.get("supplier_ref") or tx.invoice_number
        tx.supplier_message = result.get("message")

        df_status = result.get("status")
        if df_status == "Sukses":
            self.apply_supplier_result(
                tx,
                supplier_status="Sukses",
                sn=result.get("sn"),
                message=result.get("message"),
            )
        elif df_status == "Gagal":
            self.apply_supplier_result(
                tx,
                supplier_status="Gagal",
                sn=None,
                message=result.get("message"),
            )
        else:
            tx.payment_status = "Diproses"
            tx.delivery_status = "Sedang Diproses"
            db.session.commit()

        return result

    @staticmethod
    def apply_supplier_result(
        tx: Transaction, supplier_status: str, sn: str | None = None, message: str | None = None
    ) -> dict:
        old_payment_status = tx.payment_status
        status_norm = (supplier_status or "").strip().lower()

        if message:
            tx.supplier_message = message
        if sn:
            tx.supplier_sn = sn

        if status_norm == "sukses":
            tx.payment_status = "Berhasil"
            tx.delivery_status = "Terkirim"
            if tx.payment:
                tx.payment.status = "Berhasil"
            if old_payment_status != "Berhasil" and tx.game:
                tx.game.total_sales = (tx.game.total_sales or 0) + 1
            if tx.user_id:
                sn_text = f" SN: {sn}." if sn else ""
                create_notification(
                    tx.user_id,
                    f"Top Up Berhasil ({tx.invoice_number})",
                    f"Pesanan {tx.game.name} - {tx.primary_item_name} telah terkirim ke akun Anda.{sn_text}",
                    "success",
                )
        elif status_norm == "gagal":
            tx.delivery_status = "Gagal"
            if tx.payment_status == "Diproses":
                tx.payment_status = "Dibayar"
            if tx.user_id:
                create_notification(
                    tx.user_id,
                    f"Pengiriman Memerlukan Penanganan ({tx.invoice_number})",
                    "Pengiriman otomatis ke game mengalami kendala. Tim admin kami akan segera memproses ulang atau membantu Anda.",
                    "warning",
                )
        else:
            tx.payment_status = "Diproses"
            tx.delivery_status = "Sedang Diproses"

        db.session.commit()
        if status_norm == "sukses":
            NotificationService().notify_order_completed(tx)

        return {
            "invoice_number": tx.invoice_number,
            "payment_status": tx.payment_status,
            "delivery_status": tx.delivery_status,
            "sn": tx.supplier_sn,
        }

    @staticmethod
    def _normalize_brand(text: str) -> str:
        return re.sub(r"[^a-z0-9]", "", (text or "").lower())

    @classmethod
    def _match_game_by_brand(cls, brand: str, games: list[Game]) -> Game | None:
        brand_norm = cls._normalize_brand(brand)
        if not brand_norm:
            return None

        # Prioritas 1: cocok lewat kamus alias -> slug game
        alias_slug = cls.BRAND_SLUG_ALIASES.get(brand_norm)
        if alias_slug:
            for game in games:
                if (game.slug or "").strip().lower() == alias_slug:
                    return game

        # Prioritas 2: cocok persis dengan nama atau slug game
        for game in games:
            if brand_norm in (cls._normalize_brand(game.name), cls._normalize_brand(game.slug)):
                return game

        # Prioritas 3: nama game mengandung brand atau sebaliknya
        if len(brand_norm) >= 4:
            for game in games:
                game_norm = cls._normalize_brand(game.name)
                if len(game_norm) >= 4 and (brand_norm in game_norm or game_norm in brand_norm):
                    return game
        return None

    @staticmethod
    def _calculate_selling_price(
        cost: int, margin_percent: float = 5.0, margin_flat: int = 0, rounding: int = 500
    ) -> int:
        raw_sell = cost * (1.0 + (margin_percent / 100.0)) + margin_flat
        step = rounding if rounding in (100, 500, 1000) else 100
        return int(math.ceil(raw_sell / step) * step)

    @staticmethod
    def _parse_product_display(product_name: str, brand: str) -> tuple[str, str, str]:
        cleaned = (product_name or "").strip()
        brand_clean = (brand or "").strip()

        if brand_clean and cleaned.lower().startswith(brand_clean.lower()):
            stripped = cleaned[len(brand_clean) :].lstrip(" -:|/")
            if stripped:
                cleaned = stripped

        match = re.match(r"^(\d+(?:[.,]\d+)?)\s*(.+)?$", cleaned)
        if match:
            nominal = match.group(1)[:60]
            unit = (match.group(2) or "Item").strip()[:40]
            return cleaned[:120], nominal, unit

        return cleaned[:120], cleaned[:60], ""

    def sync_prices(
        self,
        margin_percent: float = 5.0,
        margin_flat: int = 0,
        rounding: int = 500,
        update_selling_price: bool = False,
        auto_import: bool = False,
        game_id: int | None = None,
    ) -> dict:
        res = self.adapter.fetch_price_list()
        if not res.get("ok"):
            return res

        items = res.get("items", [])
        sku_map = {}
        for item in items:
            sku = (item.get("buyer_sku_code") or "").strip().upper()
            if sku:
                sku_map[sku] = item

        # 1. Update produk yang SKU-nya sudah ada di database
        updated_count = 0
        deactivated_count = 0
        prod_query = Product.query.filter(Product.sku_code.isnot(None))
        if game_id:
            prod_query = prod_query.filter(Product.game_id == game_id)

        existing_products = prod_query.all()
        existing_skus = {
            (p.sku_code or "").strip().upper()
            for p in Product.query.filter(Product.sku_code.isnot(None)).all()
            if (p.sku_code or "").strip()
        }

        for prod in existing_products:
            sku_key = (prod.sku_code or "").strip().upper()
            if sku_key not in sku_map:
                continue

            df_item = sku_map[sku_key]
            cost = int(df_item.get("price") or 0)
            is_online = bool(df_item.get("buyer_product_status", True)) and bool(
                df_item.get("seller_product_status", True)
            )

            if cost > 0:
                prod.cost_price = cost
                if update_selling_price:
                    prod.price = self._calculate_selling_price(
                        cost, margin_percent=margin_percent, margin_flat=margin_flat, rounding=rounding
                    )

            if not is_online and prod.is_active:
                prod.is_active = False
                deactivated_count += 1

            updated_count += 1

        # 2. Auto-import produk kategori Games/Voucher baru untuk game yang sudah terdaftar
        created_count = 0
        if auto_import:
            target_games = (
                Game.query.filter_by(id=game_id).all()
                if game_id
                else Game.query.order_by(Game.name.asc()).all()
            )
            for item in items:
                category = (item.get("category") or "").strip().lower()
                if category not in self.ALLOWED_SYNC_CATEGORIES:
                    continue

                raw_sku = (item.get("buyer_sku_code") or "").strip()
                sku_key = raw_sku.upper()
                if not sku_key or sku_key in existing_skus:
                    continue

                cost = int(item.get("price") or 0)
                is_online = bool(item.get("buyer_product_status", True)) and bool(
                    item.get("seller_product_status", True)
                )
                if cost <= 0 or not is_online:
                    continue

                brand = (item.get("brand") or "").strip()
                matched_game = self._match_game_by_brand(brand, target_games)
                if not matched_game:
                    continue

                display_name, nominal, unit = self._parse_product_display(
                    item.get("product_name") or raw_sku, brand
                )
                sell_price = self._calculate_selling_price(
                    cost, margin_percent=margin_percent, margin_flat=margin_flat, rounding=rounding
                )

                new_prod = Product(
                    game_id=matched_game.id,
                    name=display_name,
                    nominal=nominal,
                    unit=unit,
                    price=sell_price,
                    cost_price=cost,
                    sku_code=raw_sku,
                    is_active=True,
                    sort_order=0,
                )
                db.session.add(new_prod)
                existing_skus.add(sku_key)
                created_count += 1

        db.session.commit()
        return {
            "ok": True,
            "updated": updated_count,
            "created": created_count,
            "deactivated": deactivated_count,
            "message": (
                f"Sync Digiflazz selesai (total {len(items)} SKU dari Digiflazz): "
                f"{updated_count} diperbarui, {created_count} ditambahkan, "
                f"{deactivated_count} gangguan dinonaktifkan."
            ),
        }

    def check_balance(self) -> dict:
        return self.adapter.check_balance()
