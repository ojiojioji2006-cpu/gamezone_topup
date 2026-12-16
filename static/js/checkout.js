/* ==========================================================================
   GAMEZONE TOPUP — Interaksi Cek Nickname, Detail Top-Up & Checkout
   ========================================================================== */

(function () {
    "use strict";

    function getCsrfToken() {
        const meta = document.querySelector('meta[name="csrf-token"]');
        return meta ? meta.getAttribute("content") : "";
    }

    async function validateVoucherOnServer(voucherCode, productId) {
        const response = await fetch("/api/validate-voucher", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": getCsrfToken(),
            },
            body: JSON.stringify({
                voucher_code: voucherCode,
                product_id: Number(productId),
            }),
        });
        return await response.json();
    }

    async function checkNicknameOnServer(gameId, userId, serverId) {
        const response = await fetch("/api/check-nickname", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": getCsrfToken(),
            },
            body: JSON.stringify({
                game_id: Number(gameId),
                game_user_id: userId,
                game_server_id: serverId,
            }),
        });
        return await response.json();
    }

    document.addEventListener("DOMContentLoaded", function () {
        // ==================================================================
        // A. HALAMAN DETAIL GAME (/topup/<slug>)
        // ==================================================================
        const detailForm = document.getElementById("topupDetailForm");
        if (detailForm) {
            const userIdInput = document.getElementById("game_user_id");
            const serverIdInput = document.getElementById("game_server_id");
            const nicknameHidden = document.getElementById("game_nickname");
            const checkNickBtn = document.getElementById("checkNicknameBtn");
            const nickResultEl = document.getElementById("nicknameResult");
            const voucherInput = document.getElementById("voucher_code");
            const applyBtn = document.getElementById("applyVoucherBtn");
            const feedbackEl = document.getElementById("voucherFeedback");

            const summaryName = document.getElementById("summaryProductName");
            const summaryUserId = document.getElementById("summaryUserId");
            const summaryServerId = document.getElementById("summaryServerId");
            const summaryNickname = document.getElementById("summaryNickname");
            const summarySubtotal = document.getElementById("summarySubtotal");
            const summaryDiscount = document.getElementById("summaryDiscount");
            const summaryTotal = document.getElementById("summaryTotal");

            let currentDiscount = 0;

            function getSelectedProduct() {
                const checked = detailForm.querySelector('input[name="product_id"]:checked');
                if (!checked) return { id: null, name: "-", price: 0 };
                return {
                    id: checked.value,
                    name: checked.getAttribute("data-product-name") || "-",
                    price: parseInt(checked.getAttribute("data-product-price"), 10) || 0,
                };
            }

            function updateDetailSummary() {
                const prod = getSelectedProduct();
                const finalTotal = Math.max(0, prod.price - currentDiscount);

                if (summaryName) summaryName.textContent = prod.name;
                if (summarySubtotal) summarySubtotal.textContent = window.formatRupiah(prod.price);
                if (summaryDiscount) summaryDiscount.textContent = "- " + window.formatRupiah(currentDiscount);
                if (summaryTotal) summaryTotal.textContent = window.formatRupiah(finalTotal);
            }

            function resetNicknamePreview() {
                if (nicknameHidden) nicknameHidden.value = "";
                if (summaryNickname) summaryNickname.textContent = "-";
                if (nickResultEl) {
                    nickResultEl.textContent = "";
                    nickResultEl.className = "nickname-result";
                }
            }

            if (userIdInput && summaryUserId) {
                userIdInput.addEventListener("input", function () {
                    summaryUserId.textContent = userIdInput.value.trim() || "-";
                    resetNicknamePreview();
                });
            }

            if (serverIdInput && summaryServerId) {
                serverIdInput.addEventListener("input", function () {
                    summaryServerId.textContent = serverIdInput.value.trim() || "-";
                    resetNicknamePreview();
                });
            }

            // Tombol Cek Nickname Otomatis
            if (checkNickBtn && userIdInput) {
                checkNickBtn.addEventListener("click", async function () {
                    const gameId = checkNickBtn.getAttribute("data-game-id");
                    const uid = userIdInput.value.trim();
                    const sid = serverIdInput ? serverIdInput.value.trim() : "";

                    if (!uid) {
                        window.showToast("Masukkan User ID terlebih dahulu.", "warning");
                        userIdInput.focus();
                        return;
                    }
                    if (serverIdInput && serverIdInput.required && !sid) {
                        window.showToast("Masukkan Server / Zone ID terlebih dahulu.", "warning");
                        serverIdInput.focus();
                        return;
                    }

                    checkNickBtn.classList.add("is-loading");
                    try {
                        const res = await checkNicknameOnServer(gameId, uid, sid);
                        if (res.found) {
                            if (nicknameHidden) nicknameHidden.value = res.nickname || "";
                            if (summaryNickname) summaryNickname.textContent = res.nickname || "-";
                            if (nickResultEl) {
                                nickResultEl.innerHTML =
                                    "<strong>Nickname: " + res.nickname + "</strong> — " + (res.message || "");
                                nickResultEl.className = "nickname-result is-found";
                            }
                            window.showToast("Akun ditemukan: " + res.nickname, "success");
                        } else {
                            resetNicknamePreview();
                            if (nickResultEl) {
                                nickResultEl.textContent = res.message || "Akun tidak ditemukan.";
                                nickResultEl.className = "nickname-result is-error";
                            }
                        }
                    } catch (err) {
                        resetNicknamePreview();
                        if (nickResultEl) {
                            nickResultEl.textContent = "Gagal mengecek nickname ke server.";
                            nickResultEl.className = "nickname-result is-error";
                        }
                    } finally {
                        checkNickBtn.classList.remove("is-loading");
                    }
                });
            }

            detailForm.querySelectorAll('input[name="product_id"]').forEach(function (radio) {
                radio.addEventListener("change", function () {
                    currentDiscount = 0;
                    if (feedbackEl) {
                        feedbackEl.textContent = "";
                        feedbackEl.className = "voucher-feedback";
                    }
                    updateDetailSummary();
                    if (voucherInput && voucherInput.value.trim()) {
                        triggerDetailVoucherCheck();
                    }
                });
            });

            async function triggerDetailVoucherCheck() {
                const prod = getSelectedProduct();
                const code = (voucherInput.value || "").trim().toUpperCase();
                voucherInput.value = code;

                if (!prod.id) {
                    window.showToast("Pilih nominal produk terlebih dahulu.", "warning");
                    return;
                }
                if (!code) {
                    currentDiscount = 0;
                    feedbackEl.textContent = "";
                    feedbackEl.className = "voucher-feedback";
                    updateDetailSummary();
                    return;
                }

                applyBtn.classList.add("is-loading");
                try {
                    const result = await validateVoucherOnServer(code, prod.id);
                    if (result.valid) {
                        currentDiscount = Number(result.discount) || 0;
                        feedbackEl.textContent =
                            result.message + " (Hemat " + window.formatRupiah(currentDiscount) + ")";
                        feedbackEl.className = "voucher-feedback is-valid";
                    } else {
                        currentDiscount = 0;
                        feedbackEl.textContent = result.message || "Kode voucher tidak valid.";
                        feedbackEl.className = "voucher-feedback is-error";
                    }
                    updateDetailSummary();
                } catch (err) {
                    currentDiscount = 0;
                    feedbackEl.textContent = "Gagal memverifikasi kode voucher ke server.";
                    feedbackEl.className = "voucher-feedback is-error";
                    updateDetailSummary();
                } finally {
                    applyBtn.classList.remove("is-loading");
                }
            }

            if (applyBtn && voucherInput) {
                applyBtn.addEventListener("click", triggerDetailVoucherCheck);
            }

            updateDetailSummary();
        }

        // ==================================================================
        // B. HALAMAN CHECKOUT (/checkout)
        // ==================================================================
        const checkoutSummaryCard = document.getElementById("checkoutSummaryCard");
        const checkoutForm = document.getElementById("checkoutFinalForm");
        if (checkoutSummaryCard && checkoutForm) {
            const productIdInput = document.getElementById("checkoutProductId");
            const voucherInput = document.getElementById("checkout_voucher_code");
            const applyBtn = document.getElementById("checkoutApplyVoucherBtn");
            const feedbackEl = document.getElementById("checkoutVoucherFeedback");

            const coSubtotal = document.getElementById("coSubtotal");
            const coDiscount = document.getElementById("coDiscount");
            const coFee = document.getElementById("coFee");
            const coTotal = document.getElementById("coTotal");

            let subtotal = parseInt(checkoutSummaryCard.getAttribute("data-subtotal"), 10) || 0;
            let discount = parseInt(checkoutSummaryCard.getAttribute("data-discount"), 10) || 0;
            let fee = parseInt(checkoutSummaryCard.getAttribute("data-fee"), 10) || 0;

            function renderCheckoutTotals() {
                const total = Math.max(0, subtotal - discount + fee);
                if (coSubtotal) coSubtotal.textContent = window.formatRupiah(subtotal);
                if (coDiscount) coDiscount.textContent = "- " + window.formatRupiah(discount);
                if (coFee) coFee.textContent = window.formatRupiah(fee);
                if (coTotal) coTotal.textContent = window.formatRupiah(total);
            }

            checkoutForm.querySelectorAll('input[name="payment_method"]').forEach(function (radio) {
                radio.addEventListener("change", function () {
                    fee = parseInt(radio.getAttribute("data-fee"), 10) || 0;
                    renderCheckoutTotals();
                });
            });

            if (applyBtn && voucherInput && productIdInput) {
                applyBtn.addEventListener("click", async function () {
                    const code = (voucherInput.value || "").trim().toUpperCase();
                    voucherInput.value = code;

                    if (!code) {
                        discount = 0;
                        feedbackEl.textContent = "Voucher dihapus.";
                        feedbackEl.className = "voucher-feedback";
                        renderCheckoutTotals();
                        return;
                    }

                    applyBtn.classList.add("is-loading");
                    try {
                        const result = await validateVoucherOnServer(code, productIdInput.value);
                        if (result.valid) {
                            discount = Number(result.discount) || 0;
                            feedbackEl.textContent =
                                "Voucher " + result.code + " aktif — Potongan " + window.formatRupiah(discount);
                            feedbackEl.className = "voucher-feedback is-valid";
                            window.showToast("Voucher berhasil diterapkan!", "success");
                        } else {
                            discount = 0;
                            feedbackEl.textContent = result.message || "Kode voucher tidak valid.";
                            feedbackEl.className = "voucher-feedback is-error";
                            window.showToast(result.message || "Voucher tidak valid.", "warning");
                        }
                        renderCheckoutTotals();
                    } catch (err) {
                        discount = 0;
                        feedbackEl.textContent = "Gagal menghubungi server validasi voucher.";
                        feedbackEl.className = "voucher-feedback is-error";
                        renderCheckoutTotals();
                    } finally {
                        applyBtn.classList.remove("is-loading");
                    }
                });
            }

            renderCheckoutTotals();
        }
    });
})();