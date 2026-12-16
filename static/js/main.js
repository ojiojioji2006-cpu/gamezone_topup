/* ==========================================================================
   GAMEZONE TOPUP — Global UI Interactions
   ========================================================================== */

(function () {
    "use strict";

    window.formatRupiah = function (num) {
        const value = Math.max(0, Math.round(Number(num) || 0));
        return "Rp " + value.toString().replace(/\B(?=(\d{3})+(?!\d))/g, ".");
    };

    window.showToast = function (message, type = "info") {
        let container = document.getElementById("toastContainer");
        if (!container) {
            container = document.createElement("div");
            container.id = "toastContainer";
            container.className = "toast-container";
            document.body.appendChild(container);
        }

        const toast = document.createElement("div");
        toast.className = "toast toast-" + type;
        toast.setAttribute("role", "alert");

        const content = document.createElement("div");
        content.className = "toast-content";
        content.textContent = message;

        const closeBtn = document.createElement("button");
        closeBtn.type = "button";
        closeBtn.className = "toast-close";
        closeBtn.setAttribute("aria-label", "Tutup");
        closeBtn.innerHTML = "&times;";

        toast.appendChild(content);
        toast.appendChild(closeBtn);
        container.appendChild(toast);

        setTimeout(function () {
            if (toast.parentNode) {
                toast.style.opacity = "0";
                toast.style.transform = "translateX(20px)";
                toast.style.transition = "all 0.25s ease";
                setTimeout(function () {
                    toast.remove();
                }, 260);
            }
        }, 4500);
    };

    function fallbackCopy(text, callback) {
        const ta = document.createElement("textarea");
        ta.value = text;
        ta.style.position = "fixed";
        ta.style.left = "-9999px";
        document.body.appendChild(ta);
        ta.select();
        try {
            document.execCommand("copy");
            callback();
        } catch (e) {
            window.showToast("Gagal menyalin teks secara otomatis.", "warning");
        }
        document.body.removeChild(ta);
    }

    // Event delegation global agar tombol tetap bekerja di seluruh halaman
    document.addEventListener("click", function (e) {
        // 1. Tutup popup toast
        const closeToastBtn = e.target.closest(".toast-close");
        if (closeToastBtn) {
            const toast = closeToastBtn.closest(".toast");
            if (toast) toast.remove();
            return;
        }

        // 2. Toggle Lihat / Tutup password
        const pwBtn = e.target.closest("[data-toggle-password]");
        if (pwBtn) {
            const targetSelector = pwBtn.getAttribute("data-toggle-password");
            const input = document.querySelector(targetSelector);
            if (!input) return;

            if (input.type === "password") {
                input.type = "text";
                pwBtn.textContent = "Tutup";
            } else {
                input.type = "password";
                pwBtn.textContent = "Lihat";
            }
            return;
        }

        // 3. Accordion FAQ
        const faqBtn = e.target.closest(".faq-question");
        if (faqBtn) {
            const item = faqBtn.closest(".faq-item");
            if (item) item.classList.toggle("open");
            return;
        }

        // 4. Tombol Salin (voucher, invoice, rekening, nominal)
        const copyBtn = e.target.closest("[data-copy]");
        if (copyBtn) {
            const text = copyBtn.getAttribute("data-copy") || "";
            if (!text) return;

            const onSuccess = function () {
                const original = copyBtn.textContent;
                copyBtn.textContent = "Tersalin";
                window.showToast("Berhasil disalin: " + text, "success");
                setTimeout(function () {
                    copyBtn.textContent = original;
                }, 1800);
            };

            if (navigator.clipboard && window.isSecureContext) {
                navigator.clipboard.writeText(text).then(onSuccess).catch(function () {
                    fallbackCopy(text, onSuccess);
                });
            } else {
                fallbackCopy(text, onSuccess);
            }
        }
    });

    document.addEventListener("DOMContentLoaded", function () {
        // Auto-dismiss untuk flash toasts dari Flask
        document.querySelectorAll("#toastContainer .toast").forEach(function (toast) {
            setTimeout(function () {
                if (toast.parentNode) {
                    toast.style.opacity = "0";
                    toast.style.transition = "opacity 0.3s ease";
                    setTimeout(function () {
                        toast.remove();
                    }, 300);
                }
            }, 5500);
        });

        // Toggle Mobile Drawer Navbar
        const mobileToggle = document.getElementById("mobileMenuToggle");
        const mobileDrawer = document.getElementById("mobileDrawer");
        if (mobileToggle && mobileDrawer) {
            mobileToggle.addEventListener("click", function () {
                mobileDrawer.classList.toggle("open");
            });
        }

        // Countdown Timer Pembayaran
        const countdownBanner = document.querySelector("[data-countdown]");
        const countdownDisplay = document.getElementById("countdownDisplay");
        if (countdownBanner && countdownDisplay) {
            let remaining = parseInt(countdownBanner.getAttribute("data-countdown"), 10) || 0;

            function renderCountdown() {
                if (remaining <= 0) {
                    countdownDisplay.textContent = "00:00:00 (Kedaluwarsa)";
                    return;
                }
                const hrs = Math.floor(remaining / 3600);
                const mins = Math.floor((remaining % 3600) / 60);
                const secs = remaining % 60;
                countdownDisplay.textContent =
                    String(hrs).padStart(2, "0") + ":" +
                    String(mins).padStart(2, "0") + ":" +
                    String(secs).padStart(2, "0");
            }

            renderCountdown();
            const timerId = setInterval(function () {
                remaining -= 1;
                renderCountdown();
                if (remaining <= 0) clearInterval(timerId);
            }, 1000);
        }

        // Modal Konfirmasi Global
        const confirmModal = document.getElementById("confirmModal");
        const confirmMsg = document.getElementById("confirmModalMessage");
        const confirmAccept = document.getElementById("confirmModalAccept");
        let pendingForm = null;

        function closeAllModals() {
            document.querySelectorAll(".modal-backdrop.open").forEach(function (modal) {
                modal.classList.remove("open");
                modal.setAttribute("aria-hidden", "true");
            });
            pendingForm = null;
        }

        document.querySelectorAll("[data-modal-close]").forEach(function (btn) {
            btn.addEventListener("click", closeAllModals);
        });

        document.querySelectorAll(".modal-backdrop").forEach(function (backdrop) {
            backdrop.addEventListener("click", function (e) {
                if (e.target === backdrop) closeAllModals();
            });
        });

        document.addEventListener("keydown", function (e) {
            if (e.key === "Escape") closeAllModals();
        });

        document.querySelectorAll("form[data-confirm]").forEach(function (form) {
            form.addEventListener("submit", function (e) {
                if (form.dataset.confirmed === "true") return;
                e.preventDefault();
                pendingForm = form;
                if (confirmMsg) {
                    confirmMsg.textContent =
                        form.getAttribute("data-confirm") || "Lanjutkan tindakan ini?";
                }
                if (confirmModal) {
                    confirmModal.classList.add("open");
                    confirmModal.setAttribute("aria-hidden", "false");
                }
            });
        });

        if (confirmAccept) {
            confirmAccept.addEventListener("click", function () {
                if (pendingForm) {
                    const targetForm = pendingForm;
                    targetForm.dataset.confirmed = "true";
                    closeAllModals();
                    targetForm.submit();
                }
            });
        }

        // Loading state tombol submit form POST biasa
        document.querySelectorAll("form").forEach(function (form) {
            if (form.hasAttribute("data-confirm") || form.method.toLowerCase() === "get") {
                return;
            }
            form.addEventListener("submit", function () {
                const submitBtn = form.querySelector('button[type="submit"]');
                if (submitBtn && !submitBtn.disabled) {
                    submitBtn.classList.add("is-loading");
                }
            });
        });
    });
})();