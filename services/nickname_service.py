import hashlib
import socket
from abc import ABC, abstractmethod
import requests
import urllib3.util.connection as urllib3_cn
from flask import current_app


# Paksa koneksi keluar menggunakan IPv4 agar tidak loncat ke IPv6 dinamis / SSL timeout
def _force_ipv4():
    return socket.AF_INET


urllib3_cn.allowed_gai_family = _force_ipv4


# Mapping slug game lokal -> kode game pada Apigames
APIGAMES_CODE_MAP = {
    "mobile-legends": "mobilelegend",
    "free-fire": "freefire",
    "pubg-mobile": "pubg",
    "genshin-impact": "genshin",
    "honkai-star-rail": "honkai_star_rail",
    "valorant": "valorant",
    "call-of-duty-mobile": "callofduty",
    "arena-of-valor": "aov",
    "point-blank": "pointblank",
}


class BaseNicknameAdapter(ABC):
    @abstractmethod
    def lookup(self, game_slug: str, user_id: str, server_id: str = "") -> dict:
        pass


class MockNicknameAdapter(BaseNicknameAdapter):
    """Mode simulasi lokal agar fitur cek nickname langsung bisa dites sebelum isi API Key."""

    SAMPLE_NAMES = {
        "mobile-legends": ["KZ_Shadow", "AceLegendID", "SniperBanda", "VexanaPro"],
        "free-fire": ["FF_Reaper99", "BooyahKing", "GarudaShot", "HeadshotID"],
        "pubg-mobile": ["ChickenDinnerID", "M416Master", "TacticalAce"],
        "genshin-impact": ["Traveler_ID", "ArchonRaiden", "KazuhaWind"],
        "valorant": ["JettAce", "RadiantID", "OmenShadow"],
    }

    def lookup(self, game_slug: str, user_id: str, server_id: str = "") -> dict:
        clean_id = (user_id or "").strip()
        if len(clean_id) < 4:
            return {
                "found": False,
                "nickname": None,
                "provider": "mock",
                "message": "User ID terlalu pendek. Masukkan minimal 4 karakter.",
            }

        # Buat nickname konsisten berdasarkan hash User ID agar terasa nyata saat dites
        digest = int(hashlib.md5(f"{game_slug}:{clean_id}:{server_id}".encode()).hexdigest()[:8], 16)
        pool = self.SAMPLE_NAMES.get(game_slug, ["GamerZoneID", "ProPlayerID", "AceGamer"])
        picked = pool[digest % len(pool)]
        suffix = clean_id[-3:] if len(clean_id) >= 3 else clean_id
        nickname = f"{picked}_{suffix}"

        return {
            "found": True,
            "nickname": nickname,
            "provider": "mock",
            "message": "Akun ditemukan (Mode Simulasi Lokal — ganti NICKNAME_PROVIDER=apigames di .env untuk live).",
        }


class ApigamesNicknameAdapter(BaseNicknameAdapter):
    """Adapter live ke API Cek Username Apigames (https://v1.apigames.id)."""

    def __init__(self, merchant_id: str, secret_key: str):
        self.merchant_id = (merchant_id or "").strip()
        self.secret_key = (secret_key or "").strip()

    def lookup(self, game_slug: str, user_id: str, server_id: str = "") -> dict:
        game_code = APIGAMES_CODE_MAP.get(game_slug)
        if not game_code:
            return {
                "found": False,
                "nickname": None,
                "provider": "apigames",
                "message": "Cek nickname otomatis belum didukung untuk game ini, namun Anda tetap bisa melanjutkan checkout.",
            }

        if not self.merchant_id or not self.secret_key:
            return {
                "found": False,
                "nickname": None,
                "provider": "apigames",
                "message": "Kredensial APIGAMES belum diatur di file .env.",
            }

        clean_user_id = (user_id or "").strip()
        clean_server_id = (server_id or "").strip()
        combined_user_id = f"{clean_user_id}{clean_server_id}" if clean_server_id else clean_user_id

        signature = hashlib.md5(f"{self.merchant_id}{self.secret_key}".encode()).hexdigest()
        url = f"https://v1.apigames.id/merchant/{self.merchant_id}/cek-username/{game_code}"
        params = {
            "user_id": combined_user_id,
            "signature": signature,
        }
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0",
        }

        try:
            resp = requests.get(url, params=params, headers=headers, timeout=15)
            payload = resp.json()
            data = payload.get("data") or {}
            if payload.get("status") == 1 and data.get("is_valid"):
                return {
                    "found": True,
                    "nickname": data.get("username") or "Akun Terverifikasi",
                    "provider": "apigames",
                    "message": "Akun game berhasil diverifikasi.",
                }
            print(f"[APIGames] Lookup gagal (HTTP {resp.status_code}): {payload}")
            return {
                "found": False,
                "nickname": None,
                "provider": "apigames",
                "message": payload.get("error_msg") or "Akun game tidak ditemukan. Periksa kembali ID Anda.",
            }
        except (requests.RequestException, ValueError) as exc:
            print(f"[APIGames] Request error: {exc}")
            return {
                "found": False,
                "nickname": None,
                "provider": "apigames",
                "message": "Server pengecekan akun sedang sibuk. Silakan coba lagi atau lanjutkan manual.",
            }


class NicknameService:
    def __init__(self):
        provider = current_app.config.get("NICKNAME_PROVIDER", "mock")
        if provider == "apigames":
            self.adapter = ApigamesNicknameAdapter(
                current_app.config.get("APIGAMES_MERCHANT_ID", ""),
                current_app.config.get("APIGAMES_SECRET_KEY", ""),
            )
        else:
            self.adapter = MockNicknameAdapter()

    def check(self, game_slug: str, user_id: str, server_id: str = "") -> dict:
        return self.adapter.lookup(game_slug, user_id, server_id)